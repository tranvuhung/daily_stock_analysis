# -*- coding: utf-8 -*-
"""Schema response của API theo khách ``/dsa/v1/*``.

Response schemas for the per-customer ``/dsa/v1/*`` API.

- Tiền, khối lượng, tỷ lệ trả dạng **chuỗi thập phân** (``"-100001.00"``) để không
  mất chính xác qua JSON; phía iTrade tự định dạng.
- ``None`` nghĩa là BE chưa có dữ liệu, không hiểu là 0.
- Không có tên khách, số lưu ký, token.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

DataSource = Literal["live"]


class SubAccountItem(BaseModel):
    account_no: str = Field(description="Tiểu khoản; gửi lại ở header X-TVSI-Account-No khi đổi tiểu khoản")
    type: Literal["normal", "margin", "unknown"] = Field(description="normal = thường (1), margin = ký quỹ (6)")
    active: bool = Field(description="Tiểu khoản đang hoạt động; không hoạt động thì không xem được danh mục")
    is_current: bool = Field(description="Tiểu khoản trong header của request này")


class AccountsResponse(BaseModel):
    user_id: str
    accounts: List[SubAccountItem]


class PendingQtyItem(BaseModel):
    bucket: str = Field(description="Đợt chờ về: T1 / T2 / unknown")
    qty: str
    settle_date: Optional[str] = None


class PendingCashItem(BaseModel):
    bucket: str = Field(description="Đợt chờ về: T1 / T2 / unknown")
    amount: str
    settle_date: Optional[str] = None


class PositionItem(BaseModel):
    symbol: str
    exchange: Optional[str] = None
    total_qty: str
    available_qty: str
    pending_receive_qty: str
    pending_receive_detail: List[PendingQtyItem] = Field(default_factory=list)
    right_qty: str
    blocked_qty: str
    pending_sell_qty: Optional[str] = None
    avg_cost: str
    cost_value: Optional[str] = None
    market_price: str
    market_value: Optional[str] = None
    unrealized_pnl: Optional[str] = Field(default=None, description="Lãi / lỗ chưa thực hiện theo core")
    is_marginable: bool
    margin_ratio: Optional[str] = None
    as_of: Optional[str] = None
    analyzable: bool = Field(description="Là cổ phiếu (3 ký tự) nên DSA có báo cáo AI; chứng quyền / CCQ = false")


class BalanceInfo(BaseModel):
    cash_balance: str
    available_cash: str
    pending_receive_cash: Optional[str] = None
    pending_receive_cash_detail: List[PendingCashItem] = Field(default_factory=list)
    blocked_cash: str
    dividend_receivable: str
    buying_power: str
    fee_payable: Optional[str] = None
    total_asset: str
    net_asset_value: str
    advance_available: Optional[str] = Field(default=None, description="BE chưa trả; luôn null")
    as_of: Optional[str] = None


class PortfolioResponse(BaseModel):
    account_no: str
    source: DataSource = "live"
    as_of: Optional[str] = Field(default=None, description="Thời điểm core tính vị thế (ISO 8601, +07:00)")
    balance: BalanceInfo
    positions: List[PositionItem]
    skipped_zero_price_symbols: List[str] = Field(
        default_factory=list, description="Mã bị BE bỏ vì giá thị trường = 0")
    limitations: List[str] = Field(default_factory=list, description="Giới hạn dữ liệu, ví dụ zero_price_skipped")


class MarginResponse(BaseModel):
    account_no: str
    source: DataSource = "live"
    as_of: Optional[str] = None
    margin_status: Literal["normal", "warning", "call", "force_sell", "unknown"]
    current_ratio: str = Field(description="Rtt hiện tại; càng thấp càng rủi ro, có thể âm")
    maintenance_ratio: str
    call_ratio: str
    force_sell_ratio: str
    loan_principal: str
    accrued_interest: Optional[str] = None
    credit_limit: Optional[str] = None
    credit_available: Optional[str] = None
    call_amount: Optional[str] = None
    sell_to_restore_amount: Optional[str] = None


class WatchlistSymbol(BaseModel):
    symbol: str
    analyzable: bool = Field(description="Là cổ phiếu nên DSA có báo cáo AI")


class WatchlistItem(BaseModel):
    watchlist_id: str
    name: str
    updated_at: Optional[str] = None
    symbols: List[WatchlistSymbol]


class WatchlistsResponse(BaseModel):
    user_id: str
    source: DataSource = "live"
    watchlists: List[WatchlistItem]
