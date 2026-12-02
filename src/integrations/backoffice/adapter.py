# -*- coding: utf-8 -*-
"""Chuẩn hoá ``data`` thô của API Back-office sang schema nội bộ DSA.

Normalize raw back-office ``data`` into DSA schemas (``src/schemas/backoffice.py``).

Ánh xạ mã do BE xác nhận (2026-11-19):

- ``custType``: 1 cá nhân trong nước, 2 tổ chức trong nước, 3 cá nhân nước
  ngoài, 4 tổ chức nước ngoài
- ``accountType``: 1 tài khoản thường, 6 tài khoản margin
- ``status``: 1 đang hoạt động, khác 1 là không hoạt động
- ``countryCode``: ``000`` là Việt Nam

Thay đổi trường BE đã triển khai (adapter vẫn đọc trường cũ để tương thích):

- Vị thế: ``pendReceiveQty`` → ``pendingReceiveQtyT1`` (mua T1) và
  ``pendingReceiveQtyT2`` (mua T2); bổ sung ``exchange``, ``pendingSellQty``.
- Tiền: ``pendingReceiveCashDetail`` (một con số) → ``pendingReceiveCashT1`` và
  ``pendingReceiveCashT2``.
- Vị thế có ``marketPrice = 0`` bị bỏ qua.

Ngày về cụ thể của T1/T2 chưa được BE xác nhận nên ``settle_date`` để ``None``.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import ValidationError

from .errors import BackofficeSchemaError
from .parsing import (
    has_any,
    mask_identifier,
    parse_date,
    parse_datetime,
    pick,
    to_decimal,
    to_int,
    to_text,
)
from src.schemas.backoffice import (
    BackofficeBalance,
    BackofficeMargin,
    BackofficePosition,
    BackofficePositions,
    BackofficeSubAccount,
    BackofficeWatchlist,
    CustomerTokenVerification,
    PendingReceiveCash,
    PendingReceiveQty,
)

logger = logging.getLogger(__name__)

ZERO = Decimal("0")

# custType → (loại khách, cư trú)
CUSTOMER_TYPE_MAP: Dict[int, Tuple[str, str]] = {
    1: ("individual", "domestic"),
    2: ("institution", "domestic"),
    3: ("individual", "foreign"),
    4: ("institution", "foreign"),
}
SUB_ACCOUNT_TYPE_MAP: Dict[int, str] = {1: "normal", 6: "margin"}
ACTIVE_STATUS_CODE = 1
VIETNAM_COUNTRY_CODE = "000"

# Tên trường BE trả thật (kiểm 02/12/2026) đứng đầu; các cách viết sau là tên BE từng
# thông báo trước khi triển khai, giữ lại để tương thích.
# Real BE field name first (verified 2026-12-02); later spellings kept for compatibility.
_PENDING_QTY_T1_FIELDS = ("pendingReceiveQtyT1", "pendingReceiveQty01", "pendingReceiveQty_01", "pending_receive_qty_01", "pendReceiveQty01")
_PENDING_QTY_T2_FIELDS = ("pendingReceiveQtyT2", "pendingReceiveQty02", "pendingReceiveQty_02", "pending_receive_qty_02", "pendReceiveQty02")
_PENDING_QTY_LEGACY_FIELDS = ("pendReceiveQty", "pendingReceiveQty")
_PENDING_SELL_FIELDS = ("pendingSellQty", "pending_sell_qty", "pendSellQty")
_PENDING_CASH_T1_FIELDS = ("pendingReceiveCashT1", "pending_receive_cash_t1")
_PENDING_CASH_T2_FIELDS = ("pendingReceiveCashT2", "pending_receive_cash_t2")
_PENDING_CASH_LEGACY_FIELDS = ("pendingReceiveCashDetail", "pendingReceiveCash")


def _require_list(data: Any, what: str) -> List[Any]:
    if data is None:
        return []
    if not isinstance(data, list):
        raise BackofficeSchemaError(f"{what}: data phải là danh sách")
    return data


def _require_dict(data: Any, what: str) -> Mapping[str, Any]:
    if not isinstance(data, dict):
        raise BackofficeSchemaError(f"{what}: data phải là object")
    return data


def _dec(raw: Mapping[str, Any], *names: str, default: Optional[Decimal] = None) -> Optional[Decimal]:
    value = to_decimal(pick(raw, *names))
    return default if value is None else value


def _required_dec(raw: Mapping[str, Any], what: str, *names: str) -> Decimal:
    value = _dec(raw, *names)
    if value is None:
        raise BackofficeSchemaError(f"{what}: thiếu hoặc sai kiểu trường {names[0]}")
    return value


# ------------------------------------------------------------------ tiểu khoản


def normalize_sub_account(raw: Mapping[str, Any]) -> BackofficeSubAccount:
    """Chuẩn hoá một phần tử của ``/Account/GetAccountList``."""
    customer_code = to_text(pick(raw, "custCode"))
    sub_account = to_text(pick(raw, "accountNo"))
    if not customer_code or not sub_account:
        raise BackofficeSchemaError("GetAccountList: thiếu custCode hoặc accountNo")

    account_type_code = to_int(pick(raw, "accountType"))
    sub_account_type = SUB_ACCOUNT_TYPE_MAP.get(account_type_code, "unknown") if account_type_code is not None else "unknown"
    cust_type_code = to_int(pick(raw, "custType"))
    customer_kind, residency = CUSTOMER_TYPE_MAP.get(cust_type_code, ("unknown", "unknown")) \
        if cust_type_code is not None else ("unknown", "unknown")
    status_code = to_int(pick(raw, "status"))

    if sub_account_type == "unknown" or customer_kind == "unknown":
        # Không đoán: giữ mã gốc, đánh dấu unknown để nơi dùng tự quyết định.
        logger.warning(
            "[backoffice] Mã chưa có trong bảng ánh xạ: accountType=%s custType=%s (tiểu khoản %s)",
            account_type_code, cust_type_code, mask_identifier(sub_account),
        )

    try:
        return BackofficeSubAccount(
            customer_code=customer_code,
            sub_account=sub_account,
            sub_account_type=sub_account_type,
            sub_account_type_code=account_type_code,
            sub_account_name=to_text(pick(raw, "accountTypeName")),
            customer_kind=customer_kind,
            residency=residency,
            customer_type_code=cust_type_code,
            status="active" if status_code == ACTIVE_STATUS_CODE else "inactive",
            status_code=status_code,
            country_code=to_text(pick(raw, "countryCode")),
            opened_date=parse_date(pick(raw, "openedDate")),
            display_name=to_text(pick(raw, "custName")),
            fund_account_no=to_text(pick(raw, "fundAccNo")),
        )
    except ValidationError as exc:
        raise BackofficeSchemaError(f"GetAccountList: dữ liệu không hợp lệ ({exc.error_count()} lỗi)") from None


def normalize_sub_accounts(data: Any) -> List[BackofficeSubAccount]:
    return [normalize_sub_account(_require_dict(item, "GetAccountList")) for item in _require_list(data, "GetAccountList")]


def is_vietnam_country(country_code: Optional[str]) -> Optional[bool]:
    """``True`` nếu là Việt Nam, ``False`` nếu nước khác, ``None`` nếu BE chưa trả."""
    if country_code is None:
        return None
    return country_code == VIETNAM_COUNTRY_CODE


# --------------------------------------------------------------------- vị thế


def _pending_receive_qty(raw: Mapping[str, Any]) -> Tuple[Decimal, List[PendingReceiveQty]]:
    if has_any(raw, *_PENDING_QTY_T1_FIELDS, *_PENDING_QTY_T2_FIELDS):
        t1 = _dec(raw, *_PENDING_QTY_T1_FIELDS, default=ZERO)
        t2 = _dec(raw, *_PENDING_QTY_T2_FIELDS, default=ZERO)
        detail = [
            PendingReceiveQty(bucket=bucket, qty=qty)
            for bucket, qty in (("T1", t1), ("T2", t2))
            if qty
        ]
        return t1 + t2, detail
    # Trường cũ: chỉ có tổng, không biết chia theo T1/T2.
    return _dec(raw, *_PENDING_QTY_LEGACY_FIELDS, default=ZERO), []


def normalize_position(raw: Mapping[str, Any], *, sub_account: str) -> Optional[BackofficePosition]:
    """Chuẩn hoá một vị thế; trả ``None`` nếu ``marketPrice = 0`` (BE: bỏ qua)."""
    symbol = (to_text(pick(raw, "symbol")) or "").upper()
    if not symbol:
        raise BackofficeSchemaError("Positions: thiếu symbol")
    market_price = _required_dec(raw, "Positions", "marketPrice")
    if market_price <= ZERO:
        return None

    pending_qty, pending_detail = _pending_receive_qty(raw)
    try:
        return BackofficePosition(
            sub_account=to_text(pick(raw, "accountNo")) or sub_account,
            symbol=symbol,
            exchange=(to_text(pick(raw, "exchange")) or "").upper() or None,
            total_qty=_required_dec(raw, "Positions", "totalQty"),
            available_qty=_required_dec(raw, "Positions", "availableQty"),
            pending_receive_qty=pending_qty,
            pending_receive_detail=pending_detail,
            right_qty=_dec(raw, "rightQty", default=ZERO),
            blocked_qty=_dec(raw, "blockQty", "blockedQty", default=ZERO),
            pending_sell_qty=_dec(raw, *_PENDING_SELL_FIELDS),
            avg_cost=_required_dec(raw, "Positions", "avgCost"),
            cost_value=_dec(raw, "costValue"),
            market_price=market_price,
            market_value=_dec(raw, "marketValue"),
            unrealized_pnl=_dec(raw, "unrealized", "unrealizedPnl"),
            is_marginable=bool(pick(raw, "isMarginable")),
            margin_ratio=_dec(raw, "marginRatio"),
            cost_method_code=to_int(pick(raw, "costMethod")),
            as_of=parse_datetime(pick(raw, "asOf")),
        )
    except ValidationError as exc:
        raise BackofficeSchemaError(f"Positions: dữ liệu không hợp lệ ({exc.error_count()} lỗi)") from None


def normalize_positions(data: Any, *, sub_account: str) -> BackofficePositions:
    """Chuẩn hoá ``/Account/Positions``; ghi nhận các mã bị bỏ qua do giá = 0."""
    positions: List[BackofficePosition] = []
    skipped: List[str] = []
    for item in _require_list(data, "Positions"):
        raw = _require_dict(item, "Positions")
        position = normalize_position(raw, sub_account=sub_account)
        if position is None:
            skipped.append((to_text(pick(raw, "symbol")) or "").upper())
        else:
            positions.append(position)
    if skipped:
        logger.info(
            "[backoffice] Bỏ qua %d vị thế có marketPrice = 0 (tiểu khoản %s)",
            len(skipped), mask_identifier(sub_account),
        )
    as_of_values = [p.as_of for p in positions if p.as_of is not None]
    return BackofficePositions(
        sub_account=sub_account,
        positions=positions,
        skipped_zero_price_symbols=skipped,
        as_of=max(as_of_values) if as_of_values else None,
    )


# ------------------------------------------------------------------------ tiền


def _pending_receive_cash(raw: Mapping[str, Any]) -> Tuple[Optional[Decimal], List[PendingReceiveCash]]:
    if has_any(raw, *_PENDING_CASH_T1_FIELDS, *_PENDING_CASH_T2_FIELDS):
        t1 = _dec(raw, *_PENDING_CASH_T1_FIELDS, default=ZERO)
        t2 = _dec(raw, *_PENDING_CASH_T2_FIELDS, default=ZERO)
        detail = [
            PendingReceiveCash(bucket=bucket, amount=amount)
            for bucket, amount in (("T1", t1), ("T2", t2))
            if amount
        ]
        return t1 + t2, detail
    # Trường cũ pendingReceiveCashDetail là một con số tổng, không phải mảng.
    return _dec(raw, *_PENDING_CASH_LEGACY_FIELDS), []


def normalize_balance(data: Any, *, sub_account: str) -> BackofficeBalance:
    """Chuẩn hoá ``/Account/Balance``. ``advance_available`` luôn ``None`` (BE chưa có)."""
    raw = _require_dict(data, "Balance")
    pending_cash, pending_detail = _pending_receive_cash(raw)
    try:
        return BackofficeBalance(
            sub_account=to_text(pick(raw, "accountNo")) or sub_account,
            cash_balance=_required_dec(raw, "Balance", "cashBalance"),
            available_cash=_required_dec(raw, "Balance", "availableCash"),
            pending_receive_cash=pending_cash,
            pending_receive_cash_detail=pending_detail,
            blocked_cash=_dec(raw, "blockedCash", default=ZERO),
            dividend_receivable=_dec(raw, "dividendReceivable", default=ZERO),
            buying_power=_required_dec(raw, "Balance", "buyingPower"),
            fee_payable=_dec(raw, "feePayable"),
            total_asset=_required_dec(raw, "Balance", "totalAsset"),
            net_asset_value=_required_dec(raw, "Balance", "netAssetValue"),
            advance_available=None,
            as_of=parse_datetime(pick(raw, "asOf")),
        )
    except ValidationError as exc:
        raise BackofficeSchemaError(f"Balance: dữ liệu không hợp lệ ({exc.error_count()} lỗi)") from None


# ---------------------------------------------------------------------- margin

MARGIN_STATUSES = frozenset({"normal", "warning", "call", "force_sell"})


def normalize_margin(data: Any) -> BackofficeMargin:
    """Chuẩn hoá một object margin (``/Account/Margin`` hoặc phần tử của ``MarginBatch``)."""
    raw = _require_dict(data, "Margin")
    sub_account = to_text(pick(raw, "accountNo"))
    if not sub_account:
        raise BackofficeSchemaError("Margin: thiếu accountNo")
    status = (to_text(pick(raw, "marginStatus")) or "").strip().lower()
    if status not in MARGIN_STATUSES:
        logger.warning("[backoffice] marginStatus lạ cho tiểu khoản %s, đánh dấu unknown",
                       mask_identifier(sub_account))
        status = "unknown"
    try:
        return BackofficeMargin(
            sub_account=sub_account,
            current_ratio=_required_dec(raw, "Margin", "currentRatio"),
            maintenance_ratio=_required_dec(raw, "Margin", "maintenanceRatio"),
            call_ratio=_required_dec(raw, "Margin", "callRatio"),
            force_sell_ratio=_required_dec(raw, "Margin", "forceSellRatio"),
            margin_status=status,
            loan_principal=_required_dec(raw, "Margin", "loanPrincipal"),
            accrued_interest=_dec(raw, "accruedInterest"),
            credit_limit=_dec(raw, "creditLimit"),
            credit_available=_dec(raw, "creditAvailable"),
            call_amount=_dec(raw, "callAmount"),
            sell_to_restore_amount=_dec(raw, "sellToRestoreAmount"),
            as_of=parse_datetime(pick(raw, "asOf")),
        )
    except ValidationError as exc:
        raise BackofficeSchemaError(f"Margin: dữ liệu không hợp lệ ({exc.error_count()} lỗi)") from None


def normalize_margins(data: Any) -> List[BackofficeMargin]:
    """Chuẩn hoá ``/Account/MarginBatch`` (mảng object margin)."""
    return [normalize_margin(item) for item in _require_list(data, "MarginBatch")]


# ------------------------------------------------------------ verifyToken

def normalize_token_verification(data: Any) -> CustomerTokenVerification:
    """Chuẩn hoá ``data`` của ``verifyToken``: ``{"userId", "expiresAt"}`` (kiểm 02/12/2026).

    ``null`` (BE trước 02/12/2026) → model rỗng; nơi gọi tự xử lý khi thiếu trường.
    """
    if data is None:
        return CustomerTokenVerification()
    if not isinstance(data, Mapping):
        raise BackofficeSchemaError("verifyToken: data không phải object")
    return CustomerTokenVerification(
        user_id=to_text(pick(data, "userId")),
        expires_at=parse_datetime(pick(data, "expiresAt")),
    )


# ------------------------------------------------------------------- watchlist


def _normalize_symbols(symbols: Any) -> List[str]:
    if not isinstance(symbols, Sequence) or isinstance(symbols, (str, bytes)):
        return []
    seen: Dict[str, None] = {}
    for item in symbols:
        text = (to_text(item) or "").upper()
        if text:
            seen.setdefault(text, None)
    return list(seen)


def normalize_watchlists(data: Any) -> List[BackofficeWatchlist]:
    """Chuẩn hoá ``/Account/GetWatchLists`` (watchlist theo khách)."""
    result: List[BackofficeWatchlist] = []
    for item in _require_list(data, "GetWatchLists"):
        raw = _require_dict(item, "GetWatchLists")
        watchlist_id = to_text(pick(raw, "watchlistId"))
        if not watchlist_id:
            raise BackofficeSchemaError("GetWatchLists: thiếu watchlistId")
        result.append(
            BackofficeWatchlist(
                watchlist_id=watchlist_id,
                name=to_text(pick(raw, "name")) or "",
                symbols=_normalize_symbols(pick(raw, "symbols")),
                updated_at=parse_datetime(pick(raw, "updatedAt")),
            )
        )
    return result
