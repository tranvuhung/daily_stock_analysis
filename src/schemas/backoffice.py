# -*- coding: utf-8 -*-
"""Schema chuẩn hoá dữ liệu Core Back-office TVSI cho DSA.

Normalized schemas for TVSI core back-office data consumed by DSA.

Các model này là hợp đồng nội bộ của DSA, độc lập với tên trường camelCase của
API BE. Adapter ``src/integrations/backoffice/adapter.py`` chịu trách nhiệm
chuyển response thô sang các model này.

- Tiền và khối lượng dùng ``Decimal`` (API trả số thập phân như ``-100001.00``).
- Trường chứa dữ liệu cá nhân (PII) được liệt kê trong ``PII_FIELDS`` của từng
  model; ``to_llm_dict()`` luôn loại bỏ chúng trước khi dữ liệu đi tới LLM.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, ClassVar, Dict, FrozenSet, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

SubAccountType = Literal["normal", "margin", "unknown"]
SubAccountStatus = Literal["active", "inactive"]
CustomerKind = Literal["individual", "institution", "unknown"]
Residency = Literal["domestic", "foreign", "unknown"]
# Nhóm chờ về theo BE: T1 / T2. Ngày về cụ thể chờ BE xác nhận nên để None.
# Settlement bucket per BE (T1 / T2); the concrete date awaits BE confirmation.
SettlementBucket = Literal["T1", "T2", "unknown"]
# Trạng thái margin của core; giá trị lạ → "unknown". Rtt càng thấp càng rủi ro.
MarginStatus = Literal["normal", "warning", "call", "force_sell", "unknown"]


class _BackofficeModel(BaseModel):
    """Model gốc: bất biến, có hàm xuất dữ liệu an toàn cho LLM.

    Base model: immutable, with an LLM-safe export that strips PII fields.
    """

    model_config = ConfigDict(frozen=True)

    PII_FIELDS: ClassVar[FrozenSet[str]] = frozenset()

    def to_llm_dict(self) -> Dict[str, Any]:
        """Xuất dict JSON-safe đã bỏ PII (kể cả trong model lồng nhau).

        Export a JSON-safe dict with PII removed, including nested models.
        """
        return _strip_pii(self)


def _strip_pii(value: Any) -> Any:
    if isinstance(value, _BackofficeModel):
        result: Dict[str, Any] = {}
        for name in type(value).model_fields:
            if name in type(value).PII_FIELDS:
                continue
            result[name] = _strip_pii(getattr(value, name))
        return result
    if isinstance(value, list):
        return [_strip_pii(item) for item in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


class BackofficeSubAccount(_BackofficeModel):
    """Một tiểu khoản của khách (từ ``/Account/GetAccountList``)."""

    PII_FIELDS: ClassVar[FrozenSet[str]] = frozenset({"display_name", "fund_account_no"})

    customer_code: str = Field(description="Mã khách 6 số (UserId), ví dụ 000001")
    sub_account: str = Field(description="Tiểu khoản (AccountNo) = mã khách + hậu tố")
    sub_account_type: SubAccountType
    sub_account_type_code: Optional[int] = None
    sub_account_name: Optional[str] = None
    customer_kind: CustomerKind = "unknown"
    residency: Residency = "unknown"
    customer_type_code: Optional[int] = None
    status: SubAccountStatus
    status_code: Optional[int] = None
    # "000" = Việt Nam theo BE; None = BE chưa trả, không suy ra từ customer_type.
    country_code: Optional[str] = None
    opened_date: Optional[date] = None
    # PII: chỉ hiển thị trên giao diện, không gửi LLM, không ghi log.
    display_name: Optional[str] = Field(default=None, repr=False)
    fund_account_no: Optional[str] = Field(default=None, repr=False)

    @property
    def is_active(self) -> bool:
        return self.status == "active"


class PendingReceiveQty(_BackofficeModel):
    """Khối lượng chứng khoán mua chờ về theo nhóm T1/T2."""

    bucket: SettlementBucket
    qty: Decimal
    settle_date: Optional[date] = None


class BackofficePosition(_BackofficeModel):
    """Vị thế một mã trong tiểu khoản (từ ``/Account/Positions``)."""

    sub_account: str
    symbol: str
    exchange: Optional[str] = None
    total_qty: Decimal
    available_qty: Decimal
    pending_receive_qty: Decimal = Decimal("0")
    pending_receive_detail: List[PendingReceiveQty] = Field(default_factory=list)
    right_qty: Decimal = Decimal("0")
    blocked_qty: Decimal = Decimal("0")
    # BE bổ sung sau; None = chưa có dữ liệu (khác 0).
    pending_sell_qty: Optional[Decimal] = None
    avg_cost: Decimal
    cost_value: Optional[Decimal] = None
    market_price: Decimal
    market_value: Optional[Decimal] = None
    unrealized_pnl: Optional[Decimal] = None
    is_marginable: bool = False
    margin_ratio: Optional[Decimal] = None
    cost_method_code: Optional[int] = None
    as_of: Optional[datetime] = None


class BackofficePositions(_BackofficeModel):
    """Danh sách vị thế của một tiểu khoản sau chuẩn hoá."""

    sub_account: str
    positions: List[BackofficePosition] = Field(default_factory=list)
    # Mã bị bỏ qua vì marketPrice = 0 (theo xác nhận của BE).
    skipped_zero_price_symbols: List[str] = Field(default_factory=list)
    as_of: Optional[datetime] = None


class PendingReceiveCash(_BackofficeModel):
    """Tiền bán chờ về theo nhóm T1/T2."""

    bucket: SettlementBucket
    amount: Decimal
    settle_date: Optional[date] = None


class BackofficeBalance(_BackofficeModel):
    """Tiền và sức mua của tiểu khoản (từ ``/Account/Balance``)."""

    sub_account: str
    cash_balance: Decimal
    available_cash: Decimal
    # None = BE chưa trả trường nào về tiền chờ về.
    pending_receive_cash: Optional[Decimal] = None
    pending_receive_cash_detail: List[PendingReceiveCash] = Field(default_factory=list)
    blocked_cash: Decimal = Decimal("0")
    dividend_receivable: Decimal = Decimal("0")
    buying_power: Decimal
    fee_payable: Optional[Decimal] = None
    total_asset: Decimal
    net_asset_value: Decimal
    # BE hiện chưa lấy được; luôn None tới khi BE bổ sung (không hiểu là 0).
    advance_available: Optional[Decimal] = None
    as_of: Optional[datetime] = None


class BackofficeMargin(_BackofficeModel):
    """Margin của tiểu khoản hậu tố 6 (từ ``/Account/Margin`` / ``MarginBatch``).

    Số lấy nguyên từ core, DSA không tính lại. Ngưỡng khác nhau giữa các tiểu khoản.
    ``current_ratio`` (Rtt) càng thấp càng rủi ro, có thể âm khi dư nợ lớn hơn tài sản;
    không dư nợ thì bằng 1. Core không có hạn nộp tiền call và chi tiết từng món vay.
    """

    sub_account: str
    current_ratio: Decimal
    maintenance_ratio: Decimal
    call_ratio: Decimal
    force_sell_ratio: Decimal
    margin_status: MarginStatus
    loan_principal: Decimal
    accrued_interest: Optional[Decimal] = None
    credit_limit: Optional[Decimal] = None
    credit_available: Optional[Decimal] = None
    call_amount: Optional[Decimal] = None
    sell_to_restore_amount: Optional[Decimal] = None
    as_of: Optional[datetime] = None


class BackofficeWatchlist(_BackofficeModel):
    """Watchlist của khách; gắn theo UserId, không theo tiểu khoản."""

    watchlist_id: str
    name: str
    symbols: List[str] = Field(default_factory=list)
    updated_at: Optional[datetime] = None


class CustomerTokenVerification(_BackofficeModel):
    """Kết quả ``/connect/verifyToken`` đã thành công (``success:true``).

    Từ 02/12/2026 BE trả ``data = {"userId", "expiresAt"}`` (hạn token, giờ +07:00).
    Hai trường để ``None`` khi BE không trả.
    """

    user_id: Optional[str] = None
    expires_at: Optional[datetime] = None
