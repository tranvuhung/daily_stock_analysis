# -*- coding: utf-8 -*-
"""
===================================
Nguồn dữ liệu VCI (Vietcap) - nến ngày và bảng mã thị trường Việt Nam
===================================

Các endpoint công khai, không cần API Key:

- ``POST /api/chart/OHLCChart/gap-chart`` nến ngày
- ``GET  /api/price/symbols/getAll``      bảng mã đầy đủ (kèm tên công ty tiếng
  Việt và sàn niêm yết)
- Vietcap IQ (``VCI_IQ_BASE_URL``): ``company/{symbol}/financial-statement?section=``
  ``INCOME_STATEMENT|BALANCE_SHEET|CASH_FLOW`` và ``company/{symbol}/statistics-financial``
  cho báo cáo tài chính (``get_financial_report``; tắt bằng ``VCI_FINANCIALS_ENABLED=false``)

Hành vi API đã kiểm chứng trực tiếp (thiết kế dựa trên đây, không phải suy đoán):

1. **Mỗi request chỉ tra được một mã.** Trường ``symbols`` trong body tuy là
   mảng, nhưng khi truyền nhiều mã thì server trả về mảng rỗng ``[]``. Vì vậy
   nguồn này không hiện thực ``prefetch_daily_klines``; việc prefetch hàng loạt
   do snapshot toàn thị trường của SSI đảm nhận.
2. **Mã chỉ số phân biệt hoa/thường.** ``HNXINDEX`` trả về rỗng, phải là
   ``HNXIndex`` mới có dữ liệu. Cách viết chính xác được lưu tại
   :data:`data_provider.base.VN_INDEX_SYMBOLS`.
3. **Response được nén gzip**, ``requests`` tự động giải nén.
4. Đơn vị của ``accumulatedValue`` là **triệu đồng**, phải nhân 1e6 mới khớp
   đơn vị của ``amount`` (VND) trong ``STANDARD_COLUMNS``.
5. ``countBack=300`` lấy được 300 phiên giao dịch, đủ độ sâu lịch sử cho phân
   tích hằng ngày.
"""

import logging
import os
import random
import time
from datetime import datetime, timezone
from threading import RLock
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .base import (
    BaseFetcher,
    DataFetchError,
    STANDARD_COLUMNS,
    get_vn_index_provider_symbol,
    is_vn_index_code,
)

logger = logging.getLogger(__name__)

VCI_BASE_URL = os.getenv("VCI_BASE_URL", "https://trading.vietcap.com.vn").rstrip("/")
_CHART_PATH = "/api/chart/OHLCChart/gap-chart"
_SYMBOLS_PATH = "/api/price/symbols/getAll"

# Báo cáo tài chính + chỉ số tài chính (Vietcap IQ), khác host với nến ngày.
# Financial statements + ratios (Vietcap IQ), a different host from the daily bars.
VCI_IQ_BASE_URL = os.getenv("VCI_IQ_BASE_URL", "https://iq.vietcap.com.vn").rstrip("/")
_IQ_COMPANY_PATH = "/api/iq-insight-service/v1/company/{symbol}"
_IQ_STATEMENT_SECTIONS = ("INCOME_STATEMENT", "BALANCE_SHEET", "CASH_FLOW")
# BCTC chỉ đổi theo quý: cache 6 giờ/mã để mỗi mã tốn tối đa 4 request mỗi buổi.
# Statements change quarterly: cache 6h per symbol (at most 4 requests per symbol).
_FINANCIALS_CACHE_TTL = 6 * 3600.0
# Lỗi (mạng / mã không có BCTC) cache ngắn để không gọi lại liên tục trong một lượt chạy.
# Failures are cached briefly so one run does not hammer the endpoint.
_FINANCIALS_FAILURE_TTL = 300.0
_FINANCIAL_QUARTERS_KEPT = 8
_FINANCIAL_YEARS_KEPT = 5
# Nghi đổi phạm vi hợp nhất (thoái/mua công ty con): số năm trước trong API là số đã
# công bố lúc đó, không phải số trình bày lại, nên YoY có thể sai nghĩa. Dấu hiệu:
# (1) điểm gãy: YoY doanh thu nhảy >= 25 điểm % giữa hai quý liền nhau VÀ tổng tài sản
#     đổi >= 15% so với quý trước, cùng chiều cú nhảy (mã chu kỳ thường chỉ dao động vài %);
# (2) YoY doanh thu và YoY LNST mẹ trái dấu, chênh >= 20 điểm %.
# Suspected consolidation-scope change: prior-year figures are as originally published,
# not restated. Signals: a break quarter (revenue YoY jumps >= 25pt and total assets move
# >= 15% QoQ in the same direction) plus revenue/profit YoY of opposite sign >= 20pt apart.
_SCOPE_BREAK_JUMP_PTS = 25.0
_SCOPE_BREAK_ASSET_CHANGE_PCT = 15.0
_SCOPE_BREAK_DIVERGENCE_PTS = 20.0
YOY_SCOPE_CHANGE_WARNING = "scope_change_suspected"

_DEFAULT_TIMEOUT = 20.0
# Bảng mã khoảng 165 KB và gần như không đổi, cache một ngày là đủ; 0 nghĩa là
# lần nào cũng tải lại.
_SYMBOLS_CACHE_TTL = 86400.0

# Đây là endpoint công khai do chính công ty chứng khoán vận hành, không công bố
# hạn mức. Theo đúng cách repo vẫn làm với các nguồn miễn phí: giữ khoảng cách
# tối thiểu giữa các request + jitter, tránh kích hoạt cơ chế chặn phía đối tác.
_MIN_INTERVAL_SECONDS = 0.6
_JITTER_SECONDS = 0.4

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

# Cache bảng mã ở cấp module, dùng chung giữa các instance manager (cùng cách làm
# với cache snapshot toàn thị trường của akshare/efinance).
_symbols_cache: Dict[str, Any] = {"data": None, "ts": 0.0}
_symbols_lock = RLock()
_last_request_at = 0.0
_request_lock = RLock()
# Cache BCTC theo mã: {symbol: (ts, payload|None)} / Per-symbol financials cache
_financials_cache: Dict[str, Any] = {}
_financials_lock = RLock()


def is_vci_financials_enabled() -> bool:
    """BCTC Vietcap IQ mặc định bật; đặt ``VCI_FINANCIALS_ENABLED=false`` để tắt hẳn.

    Tắt theo khi ``VCI_ENABLED=false`` vì BCTC dùng chung ``VciFetcher``.

    Vietcap IQ financial statements are on by default; ``VCI_FINANCIALS_ENABLED=false``
    turns them off (rollback switch). ``VCI_ENABLED=false`` turns them off too.
    """
    from .source_flags import is_source_enabled

    return is_source_enabled("VCI_ENABLED") and is_source_enabled("VCI_FINANCIALS_ENABLED")


# Các chỉ số chính dùng cho điểm lại thị trường Việt Nam: (mã VCI, tên hiển thị).
# Main indices used by the Vietnam market review: (VCI symbol, display name).
_VN_MAIN_INDICES = (
    ("VNINDEX", "VN-Index"),
    ("VN30", "VN30"),
    ("HNXIndex", "HNX-Index"),
    # Mã chuẩn; to_provider_symbol đổi sang ``HNXUpcomIndex`` khi gọi VCI.
    ("UPCOMINDEX", "UPCoM-Index"),
)


def _finite_or_none(value: Any) -> Optional[float]:
    """Ép về float hữu hạn; NaN/None/không hợp lệ trả về None."""

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


# ----------------------------------------------------------------------
# Chuẩn hoá BCTC Vietcap IQ / Vietcap IQ statement normalisation
#
# Mã khoản mục đã kiểm bằng endpoint ``financial-statement/metrics`` và đối chiếu số
# FPT 2024 với VCI/SSI/FiinX (trùng 100%). Lợi nhuận, EPS, tổng tài sản/nợ/VCSH và
# dòng tiền HĐKD dùng chung mã cho mọi mẫu biểu; chỉ "doanh thu" khác theo loại DN.
# Field codes verified via ``financial-statement/metrics``; only "revenue" differs
# between the corporate / bank / insurance templates.
# ----------------------------------------------------------------------
_COMMON_FIELDS = {
    "profit_before_tax": "isa16",           # Lãi/(lỗ) trước thuế
    "net_profit": "isa20",                  # Lãi/(lỗ) thuần sau thuế
    "net_profit_parent": "isa22",           # LNST của cổ đông công ty mẹ
    "basic_eps": "isa23",                   # Lãi cơ bản trên cổ phiếu (VND)
    "total_assets": "bsa53",                # Tổng cộng tài sản
    "total_liabilities": "bsa54",           # Nợ phải trả
    "equity": "bsa78",                      # Vốn chủ sở hữu
    "operating_cash_flow": "cfa18",         # LCTT thuần từ HĐKD
    "investing_cash_flow": "cfa26",         # LCTT thuần từ HĐ đầu tư
    "financing_cash_flow": "cfa34",         # LCTT thuần từ HĐ tài chính
}
# Doanh thu và lợi nhuận gộp theo mẫu biểu / Revenue & gross profit per template
_TEMPLATE_REVENUE_FIELD = {
    "corporate": "isa3",    # Doanh thu thuần
    "securities": "isa3",   # Doanh thu thuần (CTCK)
    "bank": "isb38",        # Tổng thu nhập hoạt động
    "insurance": "isi64",   # Doanh thu thuần từ hoạt động kinh doanh bảo hiểm
}
_TEMPLATE_GROSS_PROFIT_FIELD = {"corporate": "isa5", "securities": "isa5"}
# Chỉ số TTM từ ``statistics-financial`` (tỷ lệ 0.26 -> 26%). Các chỉ số chi phí của
# ngân hàng mang dấu âm theo quy ước hạch toán nên lấy trị tuyệt đối.
# TTM ratios from ``statistics-financial`` (fraction -> percent); bank cost ratios are
# signed by accounting convention, so their absolute value is used.
_RATIO_FIELDS = {"roe": "roe", "roa": "roa"}
_BANK_RATIO_FIELDS = {
    "nim": ("netInterestMargin", False),
    "npl_ratio": ("npl", False),
    "casa_ratio": ("casaRatio", False),
    "ldr": ("ldrLoanDepositRatio", False),
    "cost_to_income": ("cir", True),
    "npl_coverage": ("loansLossReservesToNPLs", True),
    "car": ("car", False),
}
_QUARTER_END = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}


def _detect_statement_template(row: Dict[str, Any]) -> str:
    """Nhận diện mẫu biểu qua mã có số liệu: ngân hàng có thu nhập lãi thuần (isb27) /
    tổng thu nhập hoạt động (isb38); isi = bảo hiểm; iss = chứng khoán; còn lại là DN
    thường. Không dùng cả tiền tố ``isb`` vì mẫu bảo hiểm cũng có isb34–36 (thu nhập khác).

    Detect the statement template. Banks are keyed on isb27/isb38 only, because the
    insurance template also carries isb34–36 (other income).
    """
    def _nonzero(key: str) -> bool:
        return _finite_or_none(row.get(key)) not in (None, 0.0)

    def _has(prefix: str) -> bool:
        return any(key.startswith(prefix) and _nonzero(key) for key in row)

    if _nonzero("isb27") or _nonzero("isb38"):
        return "bank"
    if _has("isi"):
        return "insurance"
    if _has("iss"):
        return "securities"
    return "corporate"


def _pct_or_none(value: Any, absolute: bool = False) -> Optional[float]:
    number = _finite_or_none(value)
    if number is None:
        return None
    if absolute:
        number = abs(number)
    return round(number * 100, 2)


def _growth_pct(current: Optional[float], previous: Optional[float]) -> Optional[float]:
    """% tăng trưởng; kỳ trước <= 0 thì không có nghĩa nên trả None.

    Growth in percent; undefined (None) when the base period is not positive.
    """
    if current is None or previous is None or previous <= 0:
        return None
    return round((current - previous) / previous * 100, 2)


def _flag_scope_change(quarters: List[Dict[str, Any]], years: List[Dict[str, Any]]) -> None:
    """Gắn ``yoy_warning`` cho kỳ có YoY nghi bị méo do đổi phạm vi hợp nhất.

    Kỳ quý bị gắn khi YoY doanh thu và LNST mẹ phân kỳ (trái dấu, chênh đủ lớn) và có
    một điểm gãy (YoY doanh thu nhảy kèm tổng tài sản đổi mạnh cùng chiều) trong vòng
    4 quý tính đến kỳ đó (gốc so sánh của kỳ
    nằm trước điểm gãy). Kỳ năm bị gắn khi có quý bị gắn trong năm đó. Chỉ gắn cờ,
    không sửa số.

    Flag periods whose YoY is likely distorted by a consolidation-scope change. Figures
    are left untouched; only ``yoy_warning`` is set.
    """
    by_key = {(p["year"], p["quarter"]): p for p in quarters if p.get("quarter")}

    def _index(key: tuple) -> int:
        return key[0] * 4 + key[1]

    break_indices = []
    for key, period in by_key.items():
        prev_key = (key[0], key[1] - 1) if key[1] > 1 else (key[0] - 1, 4)
        prev = by_key.get(prev_key)
        if prev is None:
            continue
        cur_yoy, prev_yoy = period.get("revenue_yoy"), prev.get("revenue_yoy")
        asset_change = _growth_pct(period.get("total_assets"), prev.get("total_assets"))
        if cur_yoy is None or prev_yoy is None or asset_change is None:
            continue
        jump = cur_yoy - prev_yoy
        if (
            abs(jump) >= _SCOPE_BREAK_JUMP_PTS
            and abs(asset_change) >= _SCOPE_BREAK_ASSET_CHANGE_PCT
            and jump * asset_change > 0
        ):
            break_indices.append(_index(key))

    flagged_years = set()
    for key, period in by_key.items():
        revenue_yoy = period.get("revenue_yoy")
        profit_yoy = period.get("net_profit_parent_yoy")
        if revenue_yoy is None or profit_yoy is None:
            continue
        diverges = revenue_yoy * profit_yoy < 0 and abs(revenue_yoy - profit_yoy) >= _SCOPE_BREAK_DIVERGENCE_PTS
        if diverges and any(0 <= _index(key) - idx <= 3 for idx in break_indices):
            period["yoy_warning"] = YOY_SCOPE_CHANGE_WARNING
            flagged_years.add(key[0])
    for period in years:
        if period.get("year") in flagged_years:
            period["yoy_warning"] = YOY_SCOPE_CHANGE_WARNING


def _period_key(row: Dict[str, Any]) -> Optional[tuple]:
    year = row.get("yearReport")
    length = row.get("lengthReport", row.get("quarter"))
    try:
        return int(year), int(length)
    except (TypeError, ValueError):
        return None


def _build_financial_period(
    key: tuple,
    template: str,
    income: Dict[str, Any],
    balance: Dict[str, Any],
    cash_flow: Dict[str, Any],
    ratios: Dict[str, Any],
) -> Dict[str, Any]:
    """Gộp một kỳ của 3 báo cáo + chỉ số thành bản ghi chuẩn (VND, % theo đơn vị %).

    Merge one period of the three statements + ratios into a normalised record.
    """
    year, length = key
    is_year = length not in _QUARTER_END
    merged = {**cash_flow, **balance, **income}
    period: Dict[str, Any] = {
        "period": str(year) if is_year else f"{year}-Q{length}",
        "period_type": "year" if is_year else "quarter",
        "year": year,
        "quarter": None if is_year else length,
        # Ngày kết thúc kỳ theo năm dương lịch / Calendar period end
        "report_date": f"{year}-12-31" if is_year else f"{year}-{_QUARTER_END[length]}",
        "public_date": str(income.get("publicDate") or "")[:10] or None,
        "revenue": _finite_or_none(merged.get(_TEMPLATE_REVENUE_FIELD[template])),
    }
    gross_field = _TEMPLATE_GROSS_PROFIT_FIELD.get(template)
    period["gross_profit"] = _finite_or_none(merged.get(gross_field)) if gross_field else None
    for name, field in _COMMON_FIELDS.items():
        period[name] = _finite_or_none(merged.get(field))
    # Nhiều DN (ngân hàng, CTCK) không công bố EPS theo quý: API để 0, coi là thiếu.
    # Many issuers do not report quarterly EPS; the API leaves 0, treat it as missing.
    if period["basic_eps"] == 0:
        period["basic_eps"] = None

    revenue = period["revenue"]
    period["gross_margin"] = (
        round(period["gross_profit"] / revenue * 100, 2)
        if period["gross_profit"] is not None and revenue and revenue > 0
        else None
    )
    period["net_margin"] = (
        round(period["net_profit"] / revenue * 100, 2)
        if period["net_profit"] is not None and revenue and revenue > 0
        else None
    )
    equity = period["equity"]
    period["liabilities_to_equity"] = (
        round(period["total_liabilities"] / equity, 2)
        if period["total_liabilities"] is not None and equity and equity > 0
        else None
    )
    for name, field in _RATIO_FIELDS.items():
        period[name] = _pct_or_none(ratios.get(field))
    if template == "bank":
        bank = {
            name: _pct_or_none(ratios.get(field), absolute=absolute)
            for name, (field, absolute) in _BANK_RATIO_FIELDS.items()
        }
        # 0 nghĩa là nguồn không có số (ví dụ CAR luôn 0), không phải tỷ lệ bằng 0.
        # A 0 means "not provided" (e.g. CAR is always 0), not a zero ratio.
        period["bank_ratios"] = {k: v for k, v in bank.items() if v}
    return period


def normalize_vci_financials(
    symbol: str,
    statements: Dict[str, Any],
    statistics: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """Chuẩn hoá payload ``financial-statement`` (3 section) + ``statistics-financial``.

    Trả ``None`` khi không có kỳ nào của báo cáo KQKD (mã không có BCTC, ví dụ ETF).
    Kỳ sắp xếp mới nhất trước; tăng trưởng so cùng kỳ năm trước.

    Normalise the three statement sections + ratios. Returns ``None`` when the income
    statement has no period. Periods are newest first; growth is year over year.
    """
    income_data = statements.get("INCOME_STATEMENT") or {}
    if not isinstance(income_data, dict):
        return None

    def _index(section: str, bucket: str) -> Dict[tuple, Dict[str, Any]]:
        data = statements.get(section) or {}
        rows = data.get(bucket) if isinstance(data, dict) else None
        out: Dict[tuple, Dict[str, Any]] = {}
        for row in rows or []:
            key = _period_key(row) if isinstance(row, dict) else None
            if key is not None:
                out[key] = row
        return out

    ratios_by_key: Dict[tuple, Dict[str, Any]] = {}
    for row in statistics or []:
        key = _period_key({"yearReport": row.get("yearReport"), "quarter": row.get("quarter")}) if isinstance(row, dict) else None
        if key is not None:
            ratios_by_key[key] = row

    quarters_income = _index("INCOME_STATEMENT", "quarters")
    years_income = _index("INCOME_STATEMENT", "years")
    if not quarters_income and not years_income:
        return None

    latest_row = quarters_income[max(quarters_income)] if quarters_income else years_income[max(years_income)]
    template = _detect_statement_template(latest_row)

    def _periods(bucket: str, income_rows: Dict[tuple, Dict[str, Any]]) -> List[Dict[str, Any]]:
        balance_rows = _index("BALANCE_SHEET", bucket)
        cash_rows = _index("CASH_FLOW", bucket)
        built = {
            key: _build_financial_period(
                key, template, row, balance_rows.get(key, {}), cash_rows.get(key, {}),
                ratios_by_key.get(key, {}),
            )
            for key, row in income_rows.items()
        }
        ordered = [built[key] for key in sorted(built, reverse=True)]
        for period in ordered:
            year, length = period["year"], period["quarter"] or 5
            prior = built.get((year - 1, length))
            period["revenue_yoy"] = _growth_pct(period["revenue"], prior["revenue"] if prior else None)
            period["net_profit_parent_yoy"] = _growth_pct(
                period["net_profit_parent"], prior["net_profit_parent"] if prior else None
            )
            period["yoy_warning"] = None
        return ordered

    # Dò điểm gãy trên toàn bộ chuỗi rồi mới cắt bớt, để quý cũ nhất được giữ vẫn có quý liền trước.
    # Detect breaks on the full series before trimming.
    all_quarters = _periods("quarters", quarters_income)
    all_years = _periods("years", years_income)
    _flag_scope_change(all_quarters, all_years)
    quarters = all_quarters[:_FINANCIAL_QUARTERS_KEPT]
    years = all_years[:_FINANCIAL_YEARS_KEPT]
    missing_sections = [
        section for section in _IQ_STATEMENT_SECTIONS
        if not isinstance(statements.get(section), dict)
    ]
    if statistics is None:
        missing_sections.append("STATISTICS")
    return {
        "symbol": symbol,
        "source": "vci_iq",
        "currency": "VND",
        "template": template,
        "quarters": quarters,
        "years": years,
        "missing_sections": missing_sections,
    }


def _parse_env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        logger.warning("%s=%r không phải số hợp lệ, quay về mặc định %s", name, raw, default)
        return default


class VciFetcher(BaseFetcher):
    """Nguồn dữ liệu nến ngày thị trường Việt Nam (API công khai của Vietcap)."""

    name = "VciFetcher"
    priority = int(os.getenv("VCI_PRIORITY", "0"))
    # Chỉ số vào ngày không giao dịch, hoặc mã mới niêm yết, có thể trả về mảng
    # rỗng. Để tầng trên tiếp tục fallback thay vì coi ngay là lỗi.
    allow_empty_daily_data = False

    def __init__(
        self,
        timeout: Optional[float] = None,
        min_interval: Optional[float] = None,
    ) -> None:
        self.timeout = timeout if timeout is not None else _parse_env_float(
            "VCI_CALL_TIMEOUT", _DEFAULT_TIMEOUT
        )
        self.min_interval = (
            min_interval
            if min_interval is not None
            else _parse_env_float("VCI_MIN_INTERVAL", _MIN_INTERVAL_SECONDS)
        )
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": _UA,
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
        )

    # ------------------------------------------------------------------
    # Điều tiết tần suất request
    # ------------------------------------------------------------------
    def _enforce_rate_limit(self) -> None:
        global _last_request_at
        with _request_lock:
            now = time.monotonic()
            elapsed = now - _last_request_at
            wait = self.min_interval - elapsed
            if wait > 0:
                time.sleep(wait + random.uniform(0, _JITTER_SECONDS))
            _last_request_at = time.monotonic()

    # ------------------------------------------------------------------
    # Mã nội bộ -> symbol của provider
    # ------------------------------------------------------------------
    @staticmethod
    def to_provider_symbol(stock_code: str) -> str:
        """Chuyển mã nội bộ sang cách viết mà VCI yêu cầu.

        ``HPG.VN`` -> ``HPG``; các chỉ số đã đăng ký được trả về theo đúng cách
        viết phân biệt hoa/thường.
        """

        normalized = (stock_code or "").strip().upper()
        if normalized.endswith(".VN"):
            normalized = normalized[:-3]

        index_symbol = get_vn_index_provider_symbol(normalized)
        if index_symbol:
            return index_symbol
        return normalized

    # ------------------------------------------------------------------
    # Nến ngày
    # ------------------------------------------------------------------
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((requests.RequestException, ConnectionError, TimeoutError)),
        reraise=True,
    )
    def _post_chart(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        self._enforce_rate_limit()
        response = self._session.post(
            f"{VCI_BASE_URL}{_CHART_PATH}", json=payload, timeout=self.timeout
        )
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and data.get("error"):
            raise DataFetchError(
                f"[{self.name}] VCI trả về lỗi: {data.get('message') or data}"
            )
        if not isinstance(data, list):
            raise DataFetchError(
                f"[{self.name}] VCI trả về cấu trúc không mong đợi: {type(data).__name__}"
            )
        return data

    @staticmethod
    def _estimate_count_back(start_date: str, end_date: str) -> int:
        """Ước lượng số nến ngày cần lấy ngược lại theo khoảng thời gian lịch.

        Việt Nam giao dịch 5 phiên/tuần, ở đây quy đổi theo tỷ lệ 5/7 rồi cộng
        thêm một khoảng đệm để phủ các kỳ nghỉ dài như Tết. Tầng trên vẫn cắt
        chính xác lại theo ``start_date``, nên thà lấy dư còn hơn thiếu.
        """

        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return 60

        calendar_days = max((end - start).days, 1)
        estimated = int(calendar_days * 5 / 7) + 15
        return max(20, min(estimated, 2000))

    def _fetch_raw_data(
        self, stock_code: str, start_date: str, end_date: str
    ) -> pd.DataFrame:
        symbol = self.to_provider_symbol(stock_code)
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except (TypeError, ValueError):
            end_dt = datetime.now()
        # Lấy mốc 23:59:59 của ngày đó để lệch múi giờ không cắt mất nến mới nhất.
        to_epoch = int(
            end_dt.replace(hour=23, minute=59, second=59, tzinfo=timezone.utc).timestamp()
        )

        payload = {
            "timeFrame": "ONE_DAY",
            "symbols": [symbol],
            "to": to_epoch,
            "countBack": self._estimate_count_back(start_date, end_date),
        }
        series = self._post_chart(payload)
        if not series:
            logger.info(
                "[%s] %s (symbol=%s) trả về kết quả rỗng: %s ~ %s",
                self.name,
                stock_code,
                symbol,
                start_date,
                end_date,
            )
            return pd.DataFrame()

        record = series[0]
        raw = pd.DataFrame(
            {
                "t": record.get("t") or [],
                "o": record.get("o") or [],
                "h": record.get("h") or [],
                "l": record.get("l") or [],
                "c": record.get("c") or [],
                "v": record.get("v") or [],
                "value": record.get("accumulatedValue")
                or [None] * len(record.get("t") or []),
            }
        )
        if raw.empty:
            return raw

        # Cắt theo start_date: countBack chỉ diễn tả "đếm ngược bao nhiêu nến",
        # không biểu diễn được ngày bắt đầu.
        try:
            start_ts = pd.Timestamp(start_date)
            dates = pd.to_datetime(pd.to_numeric(raw["t"]), unit="s")
            raw = raw[dates >= start_ts]
        except Exception as exc:  # pragma: no cover - cắt lỗi không nên làm hỏng cả luồng
            logger.debug("[%s] %s bỏ qua bước cắt theo ngày bắt đầu: %s", self.name, stock_code, exc)

        return raw.reset_index(drop=True)

    def _normalize_data(self, df: pd.DataFrame, stock_code: str) -> pd.DataFrame:
        if df is None or df.empty:
            return pd.DataFrame(columns=STANDARD_COLUMNS)

        out = pd.DataFrame()
        out["date"] = pd.to_datetime(pd.to_numeric(df["t"]), unit="s")
        out["open"] = pd.to_numeric(df["o"], errors="coerce")
        out["high"] = pd.to_numeric(df["h"], errors="coerce")
        out["low"] = pd.to_numeric(df["l"], errors="coerce")
        out["close"] = pd.to_numeric(df["c"], errors="coerce")
        out["volume"] = pd.to_numeric(df["v"], errors="coerce")
        # accumulatedValue có đơn vị triệu đồng, quy về VND để khớp STANDARD_COLUMNS
        out["amount"] = pd.to_numeric(df.get("value"), errors="coerce") * 1_000_000
        # API không trả % thay đổi, tự suy ra từ giá đóng cửa; nến đầu tiên không có
        # giá tham chiếu nên để trống, _clean_data sẽ xử lý
        out["pct_chg"] = out["close"].pct_change() * 100
        out["pct_chg"] = out["pct_chg"].round(2)
        return out[STANDARD_COLUMNS]

    # ------------------------------------------------------------------
    # Bảng mã / tên cổ phiếu
    # ------------------------------------------------------------------
    def _load_symbols(self) -> List[Dict[str, Any]]:
        with _symbols_lock:
            cached = _symbols_cache.get("data")
            ts = float(_symbols_cache.get("ts") or 0.0)
            if cached is not None and (time.time() - ts) < _SYMBOLS_CACHE_TTL:
                return cached

        self._enforce_rate_limit()
        response = self._session.get(
            f"{VCI_BASE_URL}{_SYMBOLS_PATH}", timeout=self.timeout
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list):
            raise DataFetchError(
                f"[{self.name}] bảng mã trả về cấu trúc không mong đợi: {type(data).__name__}"
            )

        with _symbols_lock:
            _symbols_cache["data"] = data
            _symbols_cache["ts"] = time.time()
        logger.info("[%s] Đã tải bảng mã Việt Nam: %d dòng", self.name, len(data))
        return data

    def get_symbol_records(self) -> List[Dict[str, Any]]:
        """Trả về bảng mã đầy đủ (gồm ``symbol`` / ``board`` / ``organName``).

        Dùng lại cho script sinh index autocomplete của frontend, để script không
        phải hiện thực lại logic tải dữ liệu một lần nữa.
        """

        try:
            return self._load_symbols()
        except Exception as exc:
            logger.warning("[%s] Tải bảng mã thất bại: %s", self.name, exc)
            return []

    def get_stock_name(self, stock_code: str) -> Optional[str]:
        """Trả về tên viết tắt tiếng Việt của công ty; thất bại trả None để tầng
        trên tiếp tục fallback."""

        symbol = self.to_provider_symbol(stock_code)
        if is_vn_index_code(stock_code):
            return symbol

        try:
            records = self._load_symbols()
        except Exception as exc:
            logger.warning("[%s] %s tra cứu tên thất bại: %s", self.name, stock_code, exc)
            return None

        for record in records:
            if str(record.get("symbol") or "").upper() == symbol:
                name = (
                    record.get("organShortName")
                    or record.get("organName")
                    or record.get("enOrganShortName")
                    or record.get("enOrganName")
                )
                return str(name).strip() or None
        return None

    # ------------------------------------------------------------------
    # Giá realtime của chỉ số (suy ra từ nến ngày mới nhất)
    # ------------------------------------------------------------------
    def get_realtime_quote(self, stock_code: str, **_: Any):
        """Chỉ cung cấp giá cho **các chỉ số Việt Nam đã đăng ký**, suy ra từ nến
        ngày mới nhất.

        Snapshot toàn thị trường của SSI trả về cổ phiếu thành phần theo từng sàn,
        không bao gồm các chỉ số như VNINDEX / VN30. Do đó chỉ số không có nguồn
        nào trên luồng realtime và ``/stocks/{code}/quote`` sẽ trả về 404. Ở đây
        ta bù bằng nến ngày mới nhất của VCI: trong phiên nến này cập nhật theo
        thị trường, sau khi đóng cửa chính là giá đóng cửa trong ngày.

        ``provider_timestamp`` được đặt bằng ngày của nến đó; tầng trên
        ``_enrich_realtime_quote`` dựa vào đây để đánh dấu ``is_stale`` theo
        ``REALTIME_CACHE_TTL``, nên dữ liệu qua đêm không bị nguỵ trang thành giá
        realtime. Cổ phiếu riêng lẻ vẫn đi qua snapshot SSI, không qua đây.
        """

        if not is_vn_index_code(stock_code):
            return None

        from .realtime_types import RealtimeSource, UnifiedRealtimeQuote

        symbol = self.to_provider_symbol(stock_code)
        try:
            df = self.get_daily_data(stock_code, days=5)
        except Exception as exc:
            logger.warning("[%s] %s lấy giá chỉ số thất bại: %s", self.name, stock_code, exc)
            return None

        if df is None or df.empty:
            return None

        last = df.iloc[-1]
        prev_close = float(df["close"].iloc[-2]) if len(df) > 1 else None
        close = float(last["close"])
        change_amount = round(close - prev_close, 2) if prev_close else None
        change_pct = (
            round((close - prev_close) / prev_close * 100, 2)
            if prev_close
            else None
        )

        quote = UnifiedRealtimeQuote(
            code=symbol,
            name=symbol,
            source=RealtimeSource.FALLBACK,
            market="vn",
            currency="VND",
            price=close,
            change_pct=change_pct,
            change_amount=change_amount,
            volume=int(last["volume"]) if last.get("volume") == last.get("volume") else None,
            amount=float(last["amount"]) if last.get("amount") == last.get("amount") else None,
            open_price=float(last["open"]),
            high=float(last["high"]),
            low=float(last["low"]),
            pre_close=prev_close,
        )
        bar_date = last["date"]
        try:
            quote.provider_timestamp = bar_date.to_pydatetime().replace(
                tzinfo=timezone.utc
            ).isoformat()
        except Exception:  # pragma: no cover - lỗi ngày tháng không nên chặn luồng giá
            pass
        return quote

    # ------------------------------------------------------------------
    # Chỉ số chính cho điểm lại thị trường
    # ------------------------------------------------------------------
    def get_main_indices(self, region: str = "cn") -> Optional[List[Dict[str, Any]]]:
        """Trả về các chỉ số chính của Việt Nam cho luồng điểm lại thị trường.

        Chỉ phục vụ ``region="vn"``; region khác trả ``None`` để
        ``DataFetcherManager`` chuyển sang nguồn kế tiếp. Mỗi chỉ số được dựng
        từ nến ngày mới nhất (giống ``get_realtime_quote``). Một chỉ số lỗi chỉ
        bị bỏ qua, không làm hỏng cả danh sách.

        Only serves ``region="vn"``. Each index is built from its latest daily
        bar; a failing index is skipped instead of failing the whole list.
        """

        if region != "vn":
            return None

        results: List[Dict[str, Any]] = []
        for code, name in _VN_MAIN_INDICES:
            try:
                df = self.get_daily_data(code, days=5)
            except Exception as exc:
                logger.warning("[%s] %s lấy dữ liệu chỉ số thất bại: %s", self.name, code, exc)
                continue
            if df is None or df.empty:
                continue

            last = df.iloc[-1]
            close = _finite_or_none(last.get("close"))
            if close is None:
                continue
            prev_close = _finite_or_none(df["close"].iloc[-2]) if len(df) > 1 else None
            high = _finite_or_none(last.get("high")) or close
            low = _finite_or_none(last.get("low")) or close
            change = round(close - prev_close, 2) if prev_close else 0.0
            change_pct = round(change / prev_close * 100, 2) if prev_close else 0.0
            amplitude = round((high - low) / prev_close * 100, 2) if prev_close else 0.0
            results.append(
                {
                    "code": code,
                    "name": name,
                    "current": close,
                    "change": change,
                    "change_pct": change_pct,
                    "open": _finite_or_none(last.get("open")) or close,
                    "high": high,
                    "low": low,
                    "prev_close": prev_close or 0.0,
                    "volume": _finite_or_none(last.get("volume")) or 0.0,
                    # Đơn vị VND (đã quy đổi trong _normalize_data)
                    "amount": _finite_or_none(last.get("amount")) or 0.0,
                    "amplitude": amplitude,
                }
            )
        return results or None

    # ------------------------------------------------------------------
    # Báo cáo tài chính (Vietcap IQ) / Financial statements
    # ------------------------------------------------------------------
    def _iq_get(self, symbol: str, suffix: str) -> Any:
        """GET một endpoint công ty của Vietcap IQ, trả ``data``; lỗi thì raise.

        Không dùng tenacity: tầng fundamentals đã có ngân sách thời gian + retry riêng.
        GET one Vietcap IQ company endpoint and return ``data``; raises on failure.
        """
        self._enforce_rate_limit()
        url = f"{VCI_IQ_BASE_URL}{_IQ_COMPANY_PATH.format(symbol=symbol)}/{suffix}"
        response = self._session.get(url, timeout=self.timeout)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or payload.get("successful") is False:
            raise DataFetchError(
                f"[{self.name}] Vietcap IQ trả về lỗi cho {symbol}/{suffix}: "
                f"{payload.get('msg') if isinstance(payload, dict) else type(payload).__name__}"
            )
        return payload.get("data")

    def get_financial_report(self, stock_code: str) -> Optional[Dict[str, Any]]:
        """BCTC chuẩn hoá (KQKD, cân đối, lưu chuyển tiền tệ + chỉ số TTM) của một mã.

        Gọi 3 section ``financial-statement`` và ``statistics-financial`` (4 request),
        cache 6 giờ. KQKD lỗi hoặc rỗng thì trả ``None``; các section khác lỗi thì vẫn
        trả phần còn lại và ghi vào ``missing_sections`` (fail-open). Chỉ số và mã không
        phải cổ phiếu trả ``None`` mà không gọi mạng.

        Normalised statements for one symbol (4 requests, cached 6h). ``None`` when the
        income statement is unavailable; other sections fail open.
        """
        if not is_vci_financials_enabled() or is_vn_index_code(stock_code):
            return None
        symbol = self.to_provider_symbol(stock_code)
        if not symbol:
            return None

        now = time.time()
        with _financials_lock:
            cached = _financials_cache.get(symbol)
        if cached is not None:
            ts, payload = cached
            ttl = _FINANCIALS_CACHE_TTL if payload is not None else _FINANCIALS_FAILURE_TTL
            if now - ts < ttl:
                return payload

        started = time.monotonic()
        statements: Dict[str, Any] = {}
        payload: Optional[Dict[str, Any]] = None
        try:
            for section in _IQ_STATEMENT_SECTIONS:
                try:
                    statements[section] = self._iq_get(symbol, f"financial-statement?section={section}")
                except Exception as exc:
                    if section == "INCOME_STATEMENT":
                        raise
                    logger.warning("[%s] %s thiếu %s: %s", self.name, symbol, section, exc)
            statistics: Optional[List[Dict[str, Any]]] = None
            try:
                data = self._iq_get(symbol, "statistics-financial")
                statistics = data if isinstance(data, list) else None
            except Exception as exc:
                logger.warning("[%s] %s thiếu chỉ số tài chính: %s", self.name, symbol, exc)
            payload = normalize_vci_financials(symbol, statements, statistics)
            if payload is not None:
                payload["as_of"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        except Exception as exc:
            logger.warning("[%s] %s lấy BCTC thất bại: %s", self.name, symbol, exc)
            payload = None

        logger.info(
            "[%s] [Financials] code=%s template=%s quarters=%s elapsed=%.2fs",
            self.name,
            symbol,
            payload.get("template") if payload else None,
            len(payload.get("quarters") or []) if payload else 0,
            time.monotonic() - started,
        )
        with _financials_lock:
            _financials_cache[symbol] = (time.time(), payload)
        return payload

    def close(self) -> None:
        try:
            self._session.close()
        except Exception:  # pragma: no cover
            pass


def reset_symbols_cache() -> None:
    """Xoá cache bảng mã (dùng cho test)."""

    with _symbols_lock:
        _symbols_cache["data"] = None
        _symbols_cache["ts"] = 0.0


def reset_financials_cache() -> None:
    """Xoá cache BCTC (dùng cho test). / Clear the financials cache (tests)."""

    with _financials_lock:
        _financials_cache.clear()
