# -*- coding: utf-8 -*-
"""Portfolio CSV import service with extensible parser registry."""

from __future__ import annotations

import hashlib
import io
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from data_provider.base import canonical_stock_code
from src.repositories.portfolio_repo import PortfolioRepository
from src.services.portfolio_service import (
    PortfolioBusyError,
    PortfolioConflictError,
    PortfolioOversellError,
    PortfolioReadOnlyAccountError,
    PortfolioService,
)

logger = logging.getLogger(__name__)

# Số kiểu VN "25.300" / "1.000.000" (dấu chấm phân cách nghìn) và kiểu quốc tế "25,300".
# Nhóm đầu không bắt đầu bằng 0 để "0.025" vẫn là số thập phân.
_DOT_THOUSANDS_RE = re.compile(r"^-?[1-9]\d{0,2}(\.\d{3})+$")
_COMMA_THOUSANDS_RE = re.compile(r"^-?[1-9]\d{0,2}(,\d{3})+$")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}")

@dataclass(frozen=True)
class CsvParserSpec:
    """CSV parser specification for one broker."""

    broker: str
    aliases: Tuple[str, ...]
    display_name: str
    column_hints: Dict[str, Tuple[str, ...]]


# Parser CSV mặc định: định dạng chung với tiêu đề cột tiếng Việt / tiếng Anh, phù hợp
# file xuất lệnh khớp của các công ty chứng khoán Việt Nam.
# Default generic CSV parser with Vietnamese / English column headers.
DEFAULT_PARSER_SPECS: Tuple[CsvParserSpec, ...] = (
    CsvParserSpec(
        broker="generic",
        aliases=("vn", "default"),
        display_name="CSV chung (VN)",
        column_hints={
            "trade_date": ("Ngày giao dịch", "Ngày khớp", "Ngày", "trade_date", "date"),
            "symbol": ("Mã CK", "Mã chứng khoán", "Mã", "symbol", "code", "ticker"),
            "side": ("Loại lệnh", "Mua/Bán", "Chiều", "side", "action"),
            "quantity": ("Khối lượng khớp", "KL khớp", "Khối lượng", "quantity", "qty"),
            "price": ("Giá khớp", "Giá", "price"),
            "trade_uid": ("Số hiệu lệnh", "Mã lệnh", "Số lệnh", "trade_uid", "order_id"),
        },
    ),
)


class PortfolioImportService:
    """Parse broker CSV and commit normalized trade records with dedup."""
    _shared_parser_registry: Dict[str, CsvParserSpec] = {}
    _shared_broker_alias_map: Dict[str, str] = {}
    _shared_registry_initialized: bool = False

    def __init__(
        self,
        *,
        portfolio_service: Optional[PortfolioService] = None,
        repo: Optional[PortfolioRepository] = None,
    ):
        self.portfolio_service = portfolio_service or PortfolioService()
        self.repo = repo or PortfolioRepository()
        self._parser_registry = self.__class__._shared_parser_registry
        self._broker_alias_map = self.__class__._shared_broker_alias_map
        if not self.__class__._shared_registry_initialized:
            self._init_default_parsers()
            self.__class__._shared_registry_initialized = True

    def _init_default_parsers(self) -> None:
        for spec in DEFAULT_PARSER_SPECS:
            self.register_parser(spec)

    def register_parser(self, spec: CsvParserSpec) -> None:
        """Register or replace one broker parser spec."""
        broker = (spec.broker or "").strip().lower()
        if not broker:
            raise ValueError("broker is required")
        new_aliases = tuple(sorted({alias.strip().lower() for alias in spec.aliases if alias}))
        for alias in new_aliases:
            if alias == broker:
                raise ValueError(f"alias '{alias}' cannot be the same as broker id")
            existing_target = self._broker_alias_map.get(alias)
            if existing_target and existing_target != broker:
                raise ValueError(
                    f"alias '{alias}' already registered by broker '{existing_target}'"
                )
        for alias, target in list(self._broker_alias_map.items()):
            if target == broker and alias not in new_aliases:
                self._broker_alias_map.pop(alias, None)
        self._parser_registry[broker] = CsvParserSpec(
            broker=broker,
            aliases=new_aliases,
            display_name=spec.display_name or broker,
            column_hints=dict(spec.column_hints or {}),
        )
        for alias in self._parser_registry[broker].aliases:
            self._broker_alias_map[alias] = broker

    def list_supported_brokers(self) -> List[Dict[str, Any]]:
        """List canonical broker ids and aliases for frontend selector."""
        items: List[Dict[str, Any]] = []
        for broker in sorted(self._parser_registry.keys()):
            aliases = sorted(alias for alias, target in self._broker_alias_map.items() if target == broker)
            items.append(
                {
                    "broker": broker,
                    "aliases": aliases,
                    "display_name": self._parser_registry[broker].display_name,
                }
            )
        return items

    def parse_trade_csv(
        self,
        *,
        broker: str,
        content: bytes,
    ) -> Dict[str, Any]:
        broker_norm = self._normalize_broker(broker)
        parser_spec = self._parser_registry[broker_norm]
        df = self._read_csv(content)

        records: List[Dict[str, Any]] = []
        skipped = 0
        errors: List[str] = []

        for idx, row in df.iterrows():
            normalized = self._normalize_trade_row(row=row, parser_spec=parser_spec)
            if normalized is None:
                skipped += 1
                continue
            try:
                # Keep a stable line-level marker so repeated imports of the same
                # file remain idempotent, while identical split fills on separate
                # CSV lines do not collapse into one dedup key.
                normalized["_source_line_number"] = int(idx) + 2
                normalized["dedup_hash"] = self._build_dedup_hash(normalized)
                records.append(normalized)
            except Exception as exc:  # pragma: no cover - defensive path
                skipped += 1
                errors.append(f"row={idx + 1}: {exc}")

        return {
            "broker": broker_norm,
            "record_count": len(records),
            "skipped_count": skipped,
            "error_count": len(errors),
            "records": records,
            "errors": errors[:20],
        }

    def commit_trade_records(
        self,
        *,
        account_id: int,
        broker: str,
        records: List[Dict[str, Any]],
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        broker_norm = self._normalize_broker(broker)
        # Tài khoản đồng bộ từ Back-office chỉ đọc: từ chối cả lượt (kể cả dry_run), không
        # để lỗi rơi vào nhánh "trùng" của từng dòng. Reject read-only accounts up front.
        if self.portfolio_service.is_backoffice_account(account_id):
            raise PortfolioReadOnlyAccountError(
                "Tài khoản đồng bộ từ Back-office chỉ đọc; không import giao dịch"
            )

        inserted_count = 0
        duplicate_count = 0
        failed_count = 0
        errors: List[str] = []
        seen_trade_uids: set[str] = set()
        seen_dedup_hashes: set[str] = set()

        # Ghi theo thứ tự ngày tăng dần, cùng ngày thì mua trước bán, để file xếp mới-nhất-trước
        # không bị từ chối vì bán vượt. Sắp xếp ổn định, preview vẫn giữ thứ tự file.
        # Commit in date order (buys before sells on the same day) so newest-first exports work.
        ordered = sorted(enumerate(records), key=lambda item: self._commit_sort_key(item[1]))

        for i, record in ordered:
            line = record.get("_source_line_number") or record.get("source_line_number") or f"idx{i}"
            try:
                trade_uid = (record.get("trade_uid") or "").strip() or None
                dedup_hash = (record.get("dedup_hash") or "").strip()
                if not dedup_hash:
                    dedup_hash = self._build_dedup_hash(record)

                if trade_uid and self.repo.has_trade_uid(account_id, trade_uid):
                    duplicate_count += 1
                    continue
                dedup_hash_to_use: Optional[str] = dedup_hash or None
                if dedup_hash_to_use and self.repo.has_trade_dedup_hash(account_id, dedup_hash_to_use):
                    duplicate_count += 1
                    continue

                if dry_run:
                    if trade_uid and trade_uid in seen_trade_uids:
                        duplicate_count += 1
                        continue
                    if dedup_hash_to_use and dedup_hash_to_use in seen_dedup_hashes:
                        duplicate_count += 1
                        continue
                    inserted_count += 1
                    if trade_uid:
                        seen_trade_uids.add(trade_uid)
                    if dedup_hash_to_use:
                        seen_dedup_hashes.add(dedup_hash_to_use)
                    continue

                trade_date_value = record.get("trade_date")
                if isinstance(trade_date_value, date):
                    trade_date_obj = trade_date_value
                else:
                    trade_date_obj = date.fromisoformat(str(trade_date_value))

                self.portfolio_service.record_trade(
                    account_id=account_id,
                    symbol=str(record["symbol"]),
                    trade_date=trade_date_obj,
                    side=str(record["side"]),
                    quantity=float(record["quantity"]),
                    price=float(record["price"]),
                    fee=float(record.get("fee", 0.0) or 0.0),
                    tax=float(record.get("tax", 0.0) or 0.0),
                    market=record.get("market"),
                    currency=record.get("currency"),
                    trade_uid=trade_uid,
                    dedup_hash=dedup_hash_to_use,
                    note=(record.get("note") or "").strip() or f"csv_import:{broker_norm}",
                )
                inserted_count += 1
            except PortfolioConflictError:
                duplicate_count += 1
            except PortfolioOversellError as exc:
                failed_count += 1
                errors.append(f"line={line}: {exc}")
            except PortfolioBusyError as exc:
                failed_count += 1
                errors.append(f"line={line}: portfolio_busy: {exc}")
            except Exception as exc:
                failed_count += 1
                errors.append(f"line={line}: {exc}")

        return {
            "account_id": account_id,
            "record_count": len(records),
            "inserted_count": inserted_count,
            "duplicate_count": duplicate_count,
            "failed_count": failed_count,
            "dry_run": bool(dry_run),
            "errors": errors[:20],
        }

    @staticmethod
    def _commit_sort_key(record: Dict[str, Any]) -> Tuple[date, int]:
        value = record.get("trade_date")
        try:
            trade_day = value if isinstance(value, date) else date.fromisoformat(str(value))
        except (TypeError, ValueError):
            # Ngày lỗi: đưa xuống cuối, record_trade sẽ báo lỗi cụ thể.
            # Unparseable dates go last; record_trade reports the error.
            trade_day = date.max
        side = str(record.get("side") or "").strip().lower()
        return trade_day, 0 if side == "buy" else 1

    def _normalize_broker(self, value: str) -> str:
        broker = (value or "").strip().lower()
        broker = self._broker_alias_map.get(broker, broker)
        if broker not in self._parser_registry:
            supported = ", ".join(sorted(self._parser_registry.keys()))
            raise ValueError(f"broker must be one of: {supported}")
        return broker

    @staticmethod
    def _read_csv(content: bytes) -> pd.DataFrame:
        """Đọc CSV xuất từ CTCK VN: UTF-16 (có BOM, thường phân cách tab), UTF-8 hoặc cp1258.

        Reads broker exports in UTF-16 (BOM, usually tab-separated), UTF-8 or cp1258.
        Fails loudly instead of guessing when no encoding fits.
        """
        if content.startswith((b"\xff\xfe", b"\xfe\xff")):
            df = pd.read_csv(
                io.BytesIO(content),
                encoding="utf-16",
                sep=None,
                engine="python",
                dtype=str,
                keep_default_na=False,
            )
        else:
            df = None
            for encoding in ("utf-8-sig", "cp1258"):
                try:
                    df = pd.read_csv(
                        io.BytesIO(content),
                        encoding=encoding,
                        dtype=str,
                        keep_default_na=False,
                    )
                    break
                except UnicodeDecodeError:
                    continue
            if df is None:
                raise ValueError("Không đọc được file CSV: cần mã hoá UTF-8, UTF-16 hoặc cp1258")
        # cp1258 có thể sinh dấu tổ hợp (NFD); chuẩn hoá NFC để khớp tên cột tiếng Việt.
        # cp1258 may yield decomposed diacritics; normalise headers to NFC.
        df.columns = [unicodedata.normalize("NFC", str(col)).strip() for col in df.columns]
        return df

    def _normalize_trade_row(
        self,
        *,
        row: Any,
        parser_spec: CsvParserSpec,
    ) -> Optional[Dict[str, Any]]:
        broker_hints = parser_spec.column_hints

        trade_date_raw = self._pick(
            row,
            *(broker_hints.get("trade_date") or ()),
        )
        trade_date_obj = self._parse_date(trade_date_raw)
        if trade_date_obj is None:
            return None

        symbol_raw = self._pick(
            row,
            *(broker_hints.get("symbol") or ()),
        )
        symbol = canonical_stock_code(str(symbol_raw or "").strip())
        if not symbol:
            return None

        side_raw = self._pick(
            row,
            *(broker_hints.get("side") or ()),
        )
        side = self._normalize_side(side_raw)
        if side is None:
            return None

        quantity = self._parse_float(
            self._pick(row, *(broker_hints.get("quantity") or ()))
        )
        price = self._parse_float(
            self._pick(row, *(broker_hints.get("price") or ()))
        )
        if quantity is None or quantity <= 0 or price is None or price <= 0:
            return None

        fee = 0.0
        for col in ("Phí giao dịch", "Phí", "fee", "commission"):
            value = self._parse_float(self._pick(row, col))
            if value is not None:
                fee += value

        tax = 0.0
        for col in ("Thuế", "Thuế TNCN", "tax"):
            value = self._parse_float(self._pick(row, col))
            if value is not None:
                tax += value

        trade_uid = self._pick(
            row,
            *(broker_hints.get("trade_uid") or ()),
        )
        currency = self._pick(row, "Tiền tệ", "currency")

        return {
            "trade_date": trade_date_obj,
            "symbol": symbol,
            "side": side,
            "quantity": float(quantity),
            "price": float(price),
            "fee": float(fee),
            "tax": float(tax),
            "trade_uid": (str(trade_uid).strip() if trade_uid is not None else None) or None,
            "currency": (str(currency).strip().upper() if currency is not None else None) or None,
        }

    @staticmethod
    def _pick(row: Any, *candidates: str) -> Any:
        for name in candidates:
            if name in row.index:
                value = row.get(name)
                if value is not None and str(value).strip() != "" and str(value).strip().lower() != "nan":
                    return value
        return None

    @staticmethod
    def _parse_float(value: Any) -> Optional[float]:
        """Parse số theo quy ước VN và quốc tế.

        - có cả "." và ",": ký tự xuất hiện sau cùng là dấu thập phân ("1.234,5" -> 1234.5);
        - chỉ có "." dạng nhóm 3 chữ số ("25.300", "1.000.000"): "." là dấu nghìn;
        - chỉ có "," dạng nhóm 3 chữ số ("25,300"): "," là dấu nghìn;
        - một dấu "," còn lại là dấu thập phân ("25,3" -> 25.3).

        Locale-aware number parsing for Vietnamese (dot thousands, comma decimal) and
        international formats.
        """
        if value is None:
            return None
        text = str(value).strip().replace(" ", "").replace("\u00a0", "")
        if not text or text.lower() == "nan":
            return None
        has_dot = "." in text
        has_comma = "," in text
        if has_dot and has_comma:
            if text.rfind(",") > text.rfind("."):
                text = text.replace(".", "").replace(",", ".")
            else:
                text = text.replace(",", "")
        elif has_dot:
            if _DOT_THOUSANDS_RE.match(text):
                text = text.replace(".", "")
        elif has_comma:
            if _COMMA_THOUSANDS_RE.match(text):
                text = text.replace(",", "")
            elif text.count(",") == 1:
                text = text.replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _parse_date(value: Any) -> Optional[date]:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() == "nan":
            return None
        # ISO (yyyy-mm-dd) giữ nguyên; định dạng khác theo quy ước VN ngày trước tháng (dd/mm/yyyy).
        # ISO stays as is; other formats are day-first as in Vietnamese exports.
        if _ISO_DATE_RE.match(text):
            parsed = pd.to_datetime(text, errors="coerce")
        else:
            parsed = pd.to_datetime(text, dayfirst=True, errors="coerce")
        if pd.isna(parsed):
            return None
        return parsed.date()

    @staticmethod
    def _normalize_side(value: Any) -> Optional[str]:
        text = unicodedata.normalize("NFC", str(value or "")).strip().lower()
        if not text:
            return None
        compact = text.replace(" ", "")
        # Quy ước file lệnh VN: "M" = Mua, "B" = Bán (không dùng "b" = buy kiểu tiếng Anh).
        # Vietnamese convention: "M" = buy (Mua), "B" = sell (Bán).
        buy_exact = {"buy", "m", "mua", "lệnhmua"}
        sell_exact = {"sell", "s", "b", "bán", "ban", "lệnhbán"}
        if compact in buy_exact:
            return "buy"
        if compact in sell_exact:
            return "sell"
        if compact.startswith("mua"):
            return "buy"
        if compact.startswith("bán") or compact.startswith("ban"):
            return "sell"
        return None

    @staticmethod
    def _build_dedup_hash(record: Dict[str, Any]) -> str:
        payload = "|".join(
            [
                str(record.get("trade_date") or ""),
                str(record.get("symbol") or ""),
                str(record.get("side") or ""),
                f"{float(record.get('quantity', 0.0)):.8f}",
                f"{float(record.get('price', 0.0)):.8f}",
                f"{float(record.get('fee', 0.0)):.8f}",
                f"{float(record.get('tax', 0.0)):.8f}",
                str(record.get("currency") or ""),
                str(record.get("_source_line_number") or record.get("source_line_number") or ""),
            ]
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
