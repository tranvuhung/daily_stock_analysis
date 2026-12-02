# -*- coding: utf-8 -*-
"""Đồng bộ dữ liệu Core Back-office TVSI vào DSA (Bước 3 kế hoạch P0).

Back-office sync service: positions and balances into read-only portfolio
accounts, plus the per-customer symbol universe (watchlist ∪ positions).

- Chỉ đồng bộ khách đã đăng ký trong bảng ``backoffice_customers``.
- Mọi lời gọi theo tiểu khoản đi qua ``CustomerContextResolver`` (Bước 2).
- Số liệu lấy đúng từ core, không tính lại; trường core thiếu thì ghi hạn chế
  (limitation) thay vì tự suy ra im lặng.
- Lỗi của một khách không làm dừng các khách khác.
- Tiểu khoản margin đang hoạt động: lấy margin (Bước 3c) ghi vào payload snapshot;
  lỗi margin của một tiểu khoản chỉ gắn hạn chế ``margin_data_unavailable``.
- Watchlist của khách lưu vào bảng ``watchlists`` (Bước 3d); BE lỗi thì giữ bản đã lưu.
- Tập mã phân tích chỉ gồm cổ phiếu (Bước 3e); chứng quyền, chứng chỉ quỹ vẫn đồng bộ
  vào danh mục nhưng không đưa vào phân tích.
- Payload snapshot không chứa tên khách, số lưu ký hay số tiểu khoản (có thể tới LLM).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from data_provider.base import is_vn_stock_code
from src.integrations.backoffice import (
    BackofficeClient,
    BackofficeError,
    CustomerContext,
    CustomerContextResolver,
)
from src.integrations.backoffice.parsing import VN_TZ, mask_identifier
from src.repositories.backoffice_repo import BackofficeCustomerRepository
from src.repositories.portfolio_repo import PortfolioRepository
from src.repositories.watchlist_repo import WatchlistRepository
from src.storage import PORTFOLIO_SOURCE_BACKOFFICE
from src.schemas.backoffice import (
    BackofficeBalance,
    BackofficeMargin,
    BackofficePosition,
    BackofficePositions,
    BackofficeSubAccount,
)

logger = logging.getLogger(__name__)

# Số core không phụ thuộc phương pháp giá vốn: ghi cùng số cho cả hai để mọi nơi đọc đều thấy.
COST_METHODS = ("fifo", "avg")
SUB_ACCOUNT_LABELS = {"normal": "Thường", "margin": "Margin"}

LIMITATION_REALIZED_PNL = "realized_pnl_unavailable"
LIMITATION_DERIVED_VALUE = "core_value_missing_derived"
LIMITATION_ZERO_PRICE_SKIPPED = "zero_price_positions_skipped"
# Tiểu khoản margin không lấy được dữ liệu margin (BE lỗi, E991...).
# Margin sub-account whose margin data could not be fetched.
LIMITATION_MARGIN_UNAVAILABLE = "margin_data_unavailable"
# Core trả marginStatus ngoài normal / warning / call / force_sell.
LIMITATION_MARGIN_STATUS_UNKNOWN = "margin_status_unknown"


@dataclass
class CustomerSyncResult:
    """Kết quả đồng bộ một khách (định danh đã che)."""

    customer: str
    ok: bool
    synced_sub_accounts: List[str] = field(default_factory=list)
    deactivated_sub_accounts: List[str] = field(default_factory=list)
    # Chỉ cổ phiếu; mã bị loại (chứng quyền, chứng chỉ quỹ...) nằm ở ``excluded_symbols``.
    symbols: List[str] = field(default_factory=list)
    excluded_symbols: List[str] = field(default_factory=list)
    # True khi BE lỗi lúc lấy watchlist và tập mã dùng watchlist đã lưu lần trước.
    watchlist_stale: bool = False
    # Tiểu khoản margin (đã che) không lấy được dữ liệu margin trong lượt này.
    margin_unavailable_sub_accounts: List[str] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class SyncSummary:
    """Tổng hợp một lượt đồng bộ."""

    results: List[CustomerSyncResult] = field(default_factory=list)

    @property
    def ok_count(self) -> int:
        return sum(1 for item in self.results if item.ok)

    @property
    def failed_count(self) -> int:
        return sum(1 for item in self.results if not item.ok)

    @property
    def symbols(self) -> List[str]:
        """Tập mã cần phân tích của mọi khách đồng bộ thành công (mỗi mã một lần)."""
        merged: Set[str] = set()
        for item in self.results:
            if item.ok:
                merged.update(item.symbols)
        return sorted(merged)


class BackofficeSyncService:
    """Đồng bộ khách đăng ký: tiểu khoản → danh mục chỉ đọc; watchlist ∪ vị thế → tập mã."""

    def __init__(
        self,
        client: BackofficeClient,
        *,
        resolver: Optional[CustomerContextResolver] = None,
        customer_repo: Optional[BackofficeCustomerRepository] = None,
        portfolio_repo: Optional[PortfolioRepository] = None,
        watchlist_repo: Optional[WatchlistRepository] = None,
        today: Callable[[], date] = lambda: datetime.now(VN_TZ).date(),
    ) -> None:
        self._client = client
        self._resolver = resolver or CustomerContextResolver(client)
        self._customers = customer_repo or BackofficeCustomerRepository()
        self._portfolio = portfolio_repo or PortfolioRepository()
        self._watchlists = watchlist_repo or WatchlistRepository()
        self._today = today

    @classmethod
    def from_config(cls, config: Any = None, **kwargs: Any) -> "BackofficeSyncService":
        return cls(BackofficeClient.from_config(config), **kwargs)

    # ------------------------------------------------------------------ đăng ký

    def register_customer(self, user_id: str, account_no: str) -> CustomerContext:
        """Đăng ký khách sau khi xác minh tiểu khoản với BE (sai thì không ghi gì)."""
        ctx = self._resolver.resolve(user_id, account_no)
        self._customers.upsert(user_id=ctx.user_id, account_no=ctx.account_no, enabled=True)
        logger.info("[backoffice] Đã đăng ký khách %s", mask_identifier(ctx.user_id))
        return ctx

    def disable_customer(self, user_id: str) -> bool:
        return self._customers.set_enabled(user_id.strip(), False)

    # ------------------------------------------------------------------ đồng bộ

    def sync_all(self) -> SyncSummary:
        """Đồng bộ mọi khách đang bật; lỗi một khách không chặn khách khác."""
        summary = SyncSummary()
        for customer in self._customers.list_customers(enabled_only=True):
            summary.results.append(self._sync_registered(customer.user_id, customer.account_no))
        logger.info(
            "[backoffice] Đồng bộ xong: %d khách thành công, %d lỗi, %d mã cần phân tích",
            summary.ok_count,
            summary.failed_count,
            len(summary.symbols),
        )
        return summary

    def sync_customer(self, user_id: str, account_no: str) -> CustomerSyncResult:
        """Đồng bộ một khách; ném lỗi Back-office cho nơi gọi tự xử lý."""
        ctx = self._resolver.resolve(user_id, account_no)
        result = CustomerSyncResult(customer=mask_identifier(ctx.user_id), ok=True)
        symbols: Set[str] = set()
        margins = self._fetch_margins(ctx)

        for sub in ctx.sub_accounts:
            if not sub.is_active:
                if self._deactivate_if_known(ctx, sub):
                    result.deactivated_sub_accounts.append(mask_identifier(sub.sub_account))
                continue
            positions = self._client.get_positions(ctx.user_id, sub.sub_account)
            balance = self._client.get_balance(ctx.user_id, sub.sub_account)
            margin = margins.get(sub.sub_account)
            if sub.sub_account_type == "margin" and margin is None:
                result.margin_unavailable_sub_accounts.append(mask_identifier(sub.sub_account))
            self._store_sub_account(ctx, sub, positions, balance, margin)
            symbols.update(item.symbol for item in positions.positions)
            result.synced_sub_accounts.append(mask_identifier(sub.sub_account))

        result.watchlist_stale = not self._sync_watchlists(ctx)
        symbols.update(self._watchlists.list_symbols(ctx.user_id, source=PORTFOLIO_SOURCE_BACKOFFICE))

        result.symbols, result.excluded_symbols = split_stock_symbols(symbols)
        if result.excluded_symbols:
            logger.info("[backoffice] Khách %s: loại %d mã không phải cổ phiếu khỏi phân tích",
                        mask_identifier(ctx.user_id), len(result.excluded_symbols))
        return result

    def _fetch_margins(self, ctx: CustomerContext) -> Dict[str, BackofficeMargin]:
        """Margin của các tiểu khoản margin đang hoạt động, ghép theo số tiểu khoản.

        Chỉ hỏi tiểu khoản ``accountType=6``, ``status=1``. Nhiều tiểu khoản → ``MarginBatch``;
        batch lỗi (BE hỏng cả lô khi một tiểu khoản lỗi) → gọi lại từng tiểu khoản. Tiểu khoản
        vẫn lỗi thì vắng trong kết quả; không làm hỏng lần đồng bộ.
        """
        wanted = [sub.sub_account for sub in ctx.sub_accounts
                  if sub.is_active and sub.sub_account_type == "margin"]
        if not wanted:
            return {}
        if len(wanted) > 1:
            try:
                found = {m.sub_account: m for m in self._client.get_margin_batch(wanted)}
                if all(account in found for account in wanted):
                    return {account: found[account] for account in wanted}
                logger.warning("[backoffice] Khách %s: MarginBatch thiếu tiểu khoản, gọi lại từng tiểu khoản",
                               mask_identifier(ctx.user_id))
            except BackofficeError as exc:
                logger.warning("[backoffice] Khách %s: MarginBatch lỗi (%s), gọi lại từng tiểu khoản",
                               mask_identifier(ctx.user_id), type(exc).__name__)
        margins: Dict[str, BackofficeMargin] = {}
        for account in wanted:
            try:
                margin = self._client.get_margin(ctx.user_id, account)
            except BackofficeError as exc:
                logger.warning("[backoffice] Tiểu khoản %s: không lấy được margin (%s: %s)",
                               mask_identifier(account), type(exc).__name__, exc)
                continue
            if margin.sub_account != account:
                logger.warning("[backoffice] Tiểu khoản %s: BE trả margin của tiểu khoản khác, bỏ qua",
                               mask_identifier(account))
                continue
            margins[account] = margin
        return margins

    def _sync_watchlists(self, ctx: CustomerContext) -> bool:
        """Lưu watchlist BE vào bảng ``watchlists``; BE lỗi thì giữ bản cũ và trả ``False``.

        Watchlist gắn theo khách (UserId), gọi một lần với tiểu khoản đã xác minh.
        """
        try:
            watchlists = self._client.list_watchlists(ctx.user_id, ctx.account_no)
        except BackofficeError as exc:
            logger.warning("[backoffice] Khách %s: lấy watchlist lỗi (%s: %s), dùng watchlist đã lưu",
                           mask_identifier(ctx.user_id), type(exc).__name__, exc)
            return False
        self._watchlists.replace_backoffice_watchlists(ctx.user_id, watchlists)
        return True

    def _sync_registered(self, user_id: str, account_no: str) -> CustomerSyncResult:
        try:
            result = self.sync_customer(user_id, account_no)
        except BackofficeError as exc:
            # Chỉ ghi loại lỗi + mã BE + correlation id; thông điệp không chứa PII.
            error = f"{type(exc).__name__}: {exc}"
            logger.warning("[backoffice] Đồng bộ khách %s lỗi: %s", mask_identifier(user_id), error)
            self._customers.record_sync_result(user_id, ok=False, error=error)
            return CustomerSyncResult(customer=mask_identifier(user_id), ok=False, error=error)
        except Exception as exc:  # lỗi ngoài dự kiến (DB...): không dừng cả lượt
            error = f"{type(exc).__name__}"
            logger.exception("[backoffice] Đồng bộ khách %s lỗi ngoài dự kiến", mask_identifier(user_id))
            self._customers.record_sync_result(user_id, ok=False, error=error)
            return CustomerSyncResult(customer=mask_identifier(user_id), ok=False, error=error)
        self._customers.record_sync_result(user_id, ok=True)
        return result

    # ------------------------------------------------------------------ ghi danh mục

    def _store_sub_account(
        self,
        ctx: CustomerContext,
        sub: BackofficeSubAccount,
        positions: BackofficePositions,
        balance: BackofficeBalance,
        margin: Optional[BackofficeMargin] = None,
    ) -> None:
        account = self._portfolio.upsert_backoffice_account(
            owner_id=ctx.user_id,
            external_account_no=sub.sub_account,
            account_type=sub.sub_account_type,
            name=f"TVSI {SUB_ACCOUNT_LABELS.get(sub.sub_account_type, 'Tiểu khoản')}",
            is_active=True,
        )
        snapshot = build_snapshot(sub, positions, balance, fallback_date=self._today(), margin=margin)
        for cost_method in COST_METHODS:
            self._portfolio.replace_positions_lots_and_snapshot(
                account_id=account.id,
                snapshot_date=snapshot["snapshot_date"],
                cost_method=cost_method,
                base_currency="VND",
                total_cash=snapshot["total_cash"],
                total_market_value=snapshot["total_market_value"],
                total_equity=snapshot["total_equity"],
                unrealized_pnl=snapshot["unrealized_pnl"],
                realized_pnl=0.0,
                fee_total=0.0,
                tax_total=0.0,
                fx_stale=False,
                payload=json.dumps(snapshot["payload"], ensure_ascii=False),
                positions=snapshot["positions"],
                lots=[],
                valuation_currency="VND",
            )

    def _deactivate_if_known(self, ctx: CustomerContext, sub: BackofficeSubAccount) -> bool:
        """Tiểu khoản ngừng hoạt động: chỉ cập nhật nếu DSA đã từng đồng bộ nó."""
        known = [
            row
            for row in self._portfolio.list_accounts(include_inactive=True, include_backoffice=True,
                                                     owner_id=ctx.user_id)
            if row.external_account_no == sub.sub_account
        ]
        if not known:
            return False
        self._portfolio.upsert_backoffice_account(
            owner_id=ctx.user_id,
            external_account_no=sub.sub_account,
            account_type=sub.sub_account_type,
            name=known[0].name,
            is_active=False,
        )
        return True


# ---------------------------------------------------------------------- ánh xạ


def _f(value: Optional[Decimal]) -> float:
    return float(value) if value is not None else 0.0


def _position_row(position: BackofficePosition) -> Dict[str, Any]:
    """Một dòng vị thế cùng dạng với replay (``PortfolioService._build_positions``)."""
    limitations: List[str] = []
    qty = position.total_qty
    total_cost = position.cost_value
    market_value = position.market_value
    unrealized = position.unrealized_pnl
    if total_cost is None:
        total_cost = qty * position.avg_cost
        limitations.append(LIMITATION_DERIVED_VALUE)
    if market_value is None:
        market_value = qty * position.market_price
        limitations.append(LIMITATION_DERIVED_VALUE)
    if unrealized is None:
        unrealized = market_value - total_cost
        limitations.append(LIMITATION_DERIVED_VALUE)
    unrealized_pct = float(unrealized / total_cost * 100) if total_cost else None
    as_of = position.as_of.astimezone(VN_TZ).date().isoformat() if position.as_of else None
    limitations = list(dict.fromkeys(limitations))
    return {
        "symbol": position.symbol,
        "market": "vn",
        "currency": "VND",
        "quantity": _f(qty),
        "avg_cost": _f(position.avg_cost),
        "total_cost": _f(total_cost),
        "last_price": _f(position.market_price),
        "market_value_base": _f(market_value),
        "unrealized_pnl_base": _f(unrealized),
        "unrealized_pnl_pct": round(unrealized_pct, 8) if unrealized_pct is not None else None,
        "valuation_currency": "VND",
        "price_source": PORTFOLIO_SOURCE_BACKOFFICE,
        "price_provider": "tvsi_core",
        "price_date": as_of,
        "price_stale": False,
        "price_available": True,
        "data_quality": "partial" if limitations else "ok",
        "limitations": limitations,
        # Trường riêng của core (bổ sung, không thay trường cũ).
        "exchange": position.exchange,
        "available_qty": _f(position.available_qty),
        "pending_receive_qty": _f(position.pending_receive_qty),
        "pending_receive_detail": [item.to_llm_dict() for item in position.pending_receive_detail],
        "right_qty": _f(position.right_qty),
        "blocked_qty": _f(position.blocked_qty),
        "pending_sell_qty": None if position.pending_sell_qty is None else _f(position.pending_sell_qty),
        "is_marginable": position.is_marginable,
        "margin_ratio": None if position.margin_ratio is None else _f(position.margin_ratio),
    }


def build_snapshot(
    sub: BackofficeSubAccount,
    positions: BackofficePositions,
    balance: BackofficeBalance,
    *,
    fallback_date: date,
    margin: Optional[BackofficeMargin] = None,
) -> Dict[str, Any]:
    """Chuyển số core sang snapshot DSA.

    - ``total_cash`` = ``cashBalance``; ``total_equity`` = ``netAssetValue`` (số của core).
    - ``total_market_value`` / ``unrealized_pnl`` = tổng giá trị core của từng vị thế.
    - Lãi lỗ đã thực hiện, phí, thuế: core chưa cung cấp → 0 kèm hạn chế.
    - Tiểu khoản margin: ``payload.backoffice.margin`` là số margin của core (không có số
      tiểu khoản); thiếu thì ``None`` kèm hạn chế ``margin_data_unavailable``.
    """
    rows = [_position_row(item) for item in positions.positions]
    as_of = balance.as_of or positions.as_of
    snapshot_date = as_of.astimezone(VN_TZ).date() if as_of else fallback_date

    limitations: List[str] = [LIMITATION_REALIZED_PNL]
    margin_view: Optional[Dict[str, Any]] = None
    if sub.sub_account_type == "margin":
        if margin is None:
            limitations.append(LIMITATION_MARGIN_UNAVAILABLE)
        else:
            margin_view = margin.to_llm_dict()
            margin_view.pop("sub_account", None)  # không đưa số tiểu khoản vào payload
            if margin.margin_status == "unknown":
                limitations.append(LIMITATION_MARGIN_STATUS_UNKNOWN)
    if positions.skipped_zero_price_symbols:
        limitations.append(LIMITATION_ZERO_PRICE_SKIPPED)
    for row in rows:
        limitations.extend(row["limitations"])
    limitations = list(dict.fromkeys(limitations))

    balance_view = balance.to_llm_dict()
    balance_view.pop("sub_account", None)  # không đưa số tiểu khoản vào payload
    payload = {
        "positions": rows,
        "limitations": limitations,
        "backoffice": {
            "sub_account_type": sub.sub_account_type,
            "balance": balance_view,
            "margin": margin_view,
            "skipped_zero_price_symbols": list(positions.skipped_zero_price_symbols),
            "synced_at": datetime.now(VN_TZ).isoformat(),
        },
    }
    return {
        "snapshot_date": snapshot_date,
        "total_cash": _f(balance.cash_balance),
        "total_market_value": sum(row["market_value_base"] for row in rows),
        "total_equity": _f(balance.net_asset_value),
        "unrealized_pnl": sum(row["unrealized_pnl_base"] for row in rows),
        "positions": rows,
        "payload": payload,
    }


# ---------------------------------------------------------------- lượt hằng ngày


def run_daily_sync(config: Any, *, service: Optional["BackofficeSyncService"] = None) -> Optional[SyncSummary]:
    """Đồng bộ mọi khách đang bật trước lượt phân tích theo lịch (Bước 3b).

    Run the scheduled sync. Returns ``None`` when disabled or not configured.
    Không bao giờ ném lỗi: phân tích chính không được dừng vì Back-office.
    Never raises, so the main analysis keeps running when the back office fails.
    """
    from src.integrations.backoffice import is_backoffice_configured

    if not getattr(config, "backoffice_daily_sync_enabled", False):
        return None
    if service is None and not is_backoffice_configured(config):
        logger.warning("BACKOFFICE_DAILY_SYNC_ENABLED bật nhưng thiếu cấu hình Back-office; bỏ qua đồng bộ")
        return None
    try:
        summary = (service or BackofficeSyncService.from_config(config)).sync_all()
    except Exception as exc:  # noqa: BLE001 - lỗi đồng bộ không được làm dừng phân tích
        logger.error("Đồng bộ Back-office thất bại, tiếp tục phân tích: %s", type(exc).__name__)
        return None
    logger.info(
        "Đồng bộ Back-office: %d khách thành công, %d lỗi, %d mã",
        summary.ok_count, summary.failed_count, len(summary.symbols),
    )
    return summary


def split_stock_symbols(symbols: Iterable[str]) -> Tuple[List[str], List[str]]:
    """Tách mã cổ phiếu (được phân tích) và mã khác (chứng quyền, chứng chỉ quỹ...).

    Split into (stocks, excluded). Quyết định 02/12/2026: không phân tích chứng quyền,
    chứng chỉ quỹ; nhận diện theo hình dạng mã cổ phiếu Việt Nam (3 ký tự).
    """
    cleaned = {s.strip().upper() for s in symbols if s and s.strip()}
    stocks = sorted(s for s in cleaned if is_vn_stock_code(s))
    excluded = sorted(cleaned - set(stocks))
    return stocks, excluded


def merge_customer_symbols(
    base_codes: List[str],
    customer_symbols: List[str],
    *,
    analyzed_since: Callable[[List[str]], Set[str]],
) -> List[str]:
    """Gộp mã của khách vào danh sách phân tích, mỗi mã một lần (Bước 3b).

    Merge customer symbols after ``base_codes`` (STOCK_LIST keeps its order and
    is never filtered). A customer-only symbol already analysed today is skipped
    so each symbol runs at most once per day across scheduled runs.
    """
    merged = list(dict.fromkeys(code.strip().upper() for code in base_codes if code and code.strip()))
    seen = set(merged)
    extra = [code for code in dict.fromkeys(s.strip().upper() for s in customer_symbols if s and s.strip())
             if code not in seen]
    if not extra:
        return merged
    done = analyzed_since(extra)
    added = [code for code in extra if code not in done]
    logger.info("Gộp %d mã của khách vào lượt phân tích (bỏ %d mã đã phân tích hôm nay)",
                len(added), len(extra) - len(added))
    return merged + added


def main(argv: Optional[List[str]] = None) -> int:
    """CLI vận hành: đăng ký / tắt khách và chạy một lượt đồng bộ.

    Operator CLI::

        python -m src.services.backoffice_sync_service register <UserId> <AccountNo>
        python -m src.services.backoffice_sync_service disable <UserId>
        python -m src.services.backoffice_sync_service sync
    """
    import argparse

    parser = argparse.ArgumentParser(description="Đồng bộ dữ liệu Core Back-office TVSI")
    sub = parser.add_subparsers(dest="command", required=True)
    register = sub.add_parser("register", help="Đăng ký khách (xác minh với BE trước khi lưu)")
    register.add_argument("user_id")
    register.add_argument("account_no")
    disable = sub.add_parser("disable", help="Tắt đồng bộ một khách")
    disable.add_argument("user_id")
    sub.add_parser("sync", help="Đồng bộ mọi khách đang bật")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    service = BackofficeSyncService.from_config()
    try:
        if args.command == "register":
            service.register_customer(args.user_id, args.account_no)
            print(f"Đã đăng ký khách {mask_identifier(args.user_id)}")
        elif args.command == "disable":
            found = service.disable_customer(args.user_id)
            print("Đã tắt" if found else "Không tìm thấy khách")
            return 0 if found else 1
        else:
            summary = service.sync_all()
            for item in summary.results:
                status = "OK " if item.ok else "LỖI"
                print(f"{status} {item.customer} tiểu khoản={item.synced_sub_accounts} "
                      f"ngừng={item.deactivated_sub_accounts} số mã={len(item.symbols)} "
                      f"loại={len(item.excluded_symbols)} "
                      f"margin_thiếu={item.margin_unavailable_sub_accounts}"
                      f"{' watchlist=cũ' if item.watchlist_stale else ''} {item.error or ''}")
            print(f"Tổng: {summary.ok_count} thành công, {summary.failed_count} lỗi, {len(summary.symbols)} mã")
            return 0 if summary.failed_count == 0 else 1
    except BackofficeError as exc:
        print(f"Lỗi Back-office: {type(exc).__name__}: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
