# -*- coding: utf-8 -*-
"""
===================================
Nguồn dữ liệu FireAnt - thị trường Việt Nam (tuỳ chọn, mặc định tắt)
===================================

API ``restv2.fireant.vn`` là API nội bộ của web FireAnt. Mọi request cần header
``Authorization: Bearer <token khách>``; token này nhúng cứng trong bundle JS của web
(``/_next/static/chunks/pages/_app-<hash>.js``), không gắn tài khoản nào. Đây **không**
phải API key được cấp, nên nguồn mặc định tắt và chỉ chạy khi đặt
``FIREANT_ENABLED=true``. FireAnt có thể đổi/thu hồi token hoặc chặn bất kỳ lúc nào.

FireAnt's internal web API. Requests need the web app's guest bearer token, which is
embedded in the JS bundle. It is not an issued API key, so the source is opt-in.

Endpoint đang dùng (chỉ GET):

- ``/symbols/{s}/historical-quotes``: nến ngày + khối ngoại, tự doanh, cung cầu theo phiên
- ``/symbols/{s}/fundamental``: số CP, CP tự do chuyển nhượng, vốn hoá, P/E, EPS, beta,
  đỉnh/đáy 52 tuần, tỷ lệ sở hữu
- ``/symbols/{s}/financial-indicators``: P/B, ROE... kèm bình quân ngành
- ``/symbols/{s}/financial-data?type=Q|Y&count=``: BCTC (~200-450 chỉ tiêu mỗi kỳ)
- ``/events/search?symbol=&type=0``: cổ tức tiền, cổ phiếu, phát hành thêm
- ``/symbols/{s}/holder-transactions``: giao dịch cổ đông nội bộ / cổ đông lớn

Hành vi đã kiểm chứng (2026-11-05):

1. **Token**: JWT ``client_id=fireant.tradestation``, không có ``sub``, hết hạn
   17/11/2029; ``/api/auth/session`` trả ``{}``. Không cần ``Origin``/``Referer``. Token
   có cả quyền ghi (``orders-write``, ``posts-write``) nên module chỉ gửi GET.
2. **Giá chưa điều chỉnh** kèm ``adjRatio``: giá đã điều chỉnh = giá × ``unit`` /
   ``adjRatio``. ``unit`` = 1000 với cổ phiếu/ETF (giá tính bằng nghìn đồng), 1 với chỉ
   số. Đối chiếu VCI 274 phiên (TCB qua đợt thưởng 50%, PVS, E1VFVN30, HNXIndex,
   UPCoM-Index): close trùng 100%, kể cả qua ngày GDKHQ cổ tức tiền.
3. **Khối lượng/giá trị**: cổ phiếu ``volume`` của VCI = ``dealVolume`` (khớp lệnh, số
   gốc chưa điều chỉnh), ``amount`` = ``totalValue − putthroughValue``. Chỉ số thì VCI
   dùng tổng (``totalVolume``/``totalValue``).
4. **Chỉ số**: ``VNINDEX``, ``VN30``, ``HNXIndex``, ``HNX30``, ``UPINDEX`` (UPCoM-Index;
   ``UPCOMINDEX`` trả rỗng). ``VN100`` không có.
5. **Sự kiện**: ``recordDate`` là ngày GDKHQ (TCB thưởng 50% có ``recordDate`` 29/10/2026,
   đúng phiên ``adjRatio`` đổi), ``registrationDate`` là ngày ĐKCC. ``type`` 1 = cổ tức
   tiền, 2 = cổ tức cổ phiếu, 3 = phát hành thêm. Số tiền/tỷ lệ chỉ có trong ``title``.
6. **holder-transactions**: ``type`` 0 = mua, 1 = bán (đối chiếu FiinTrade TCB).
7. **Lỗi dữ liệu đã biết**: sau đợt thưởng, ``financial-indicators`` dùng EPS/BVPS trước
   thưởng chia giá sau thưởng (TCB P/E 5,42 thay vì 8,13); ``profile`` chậm cập nhật số
   CP; ETF không có NAV và số chứng chỉ quỹ cố định; tự doanh mã UPCoM nhiều phiên 0.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import random
import re
import time
from datetime import date, datetime, timedelta, timezone
from threading import RLock
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from .base import (
    BaseFetcher,
    DataFetchError,
    DataSourceUnavailableError,
    STANDARD_COLUMNS,
    is_vn_fund_code,
    is_vn_index_code,
)

logger = logging.getLogger(__name__)

FIREANT_BASE_URL = os.getenv("FIREANT_BASE_URL", "https://restv2.fireant.vn").rstrip("/")
FIREANT_WEB_URL = os.getenv("FIREANT_WEB_URL", "https://fireant.vn").rstrip("/")

_DEFAULT_TIMEOUT = 20.0
_MIN_INTERVAL_SECONDS = 0.3
_JITTER_SECONDS = 0.2
_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

# Lấy token khách: trang mã bất kỳ -> bundle _app -> JWT.
# Guest token discovery: any symbol page -> _app bundle -> JWT.
_TOKEN_PAGE_PATH = "/ma-chung-khoan/FPT"
_BUNDLE_RE = re.compile(r"/_next/static/chunks/pages/_app-[0-9a-f]+\.js")
_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{50,}\.[A-Za-z0-9_-]{20,}")
_REQUIRED_SCOPE = "symbols-read"
# Làm mới trước khi hết hạn 1 ngày; lấy lỗi thì 5 phút sau mới thử lại.
_TOKEN_EXPIRY_MARGIN = 24 * 3600.0
_TOKEN_RETRY_SECONDS = 300.0

# Mã chỉ số nội bộ (VN_INDEX_SYMBOLS) -> mã FireAnt. VN100 không có trên FireAnt.
# Internal index codes -> FireAnt symbols; VN100 is not available.
_FIREANT_INDEX_SYMBOLS = {
    "VNINDEX": "VNINDEX",
    "VN30": "VN30",
    "HNXINDEX": "HNXIndex",
    "HNX30": "HNX30",
    "UPCOMINDEX": "UPINDEX",
    "UPCOM": "UPINDEX",
}

# Dòng tiền theo ngày: số phiên đưa ra và các mốc cộng dồn.
# Daily flow: sessions returned and rolling sums.
_FLOW_SESSIONS = 20
_FLOW_SUM_WINDOWS = (5, 10, 20)
# Kỳ theo số phiên khi tự tính từ chuỗi ngày (thay cho số theo kỳ của FiinTrade).
_FLOW_PERIOD_SESSIONS = (("today", 1), ("one_week", 5), ("one_month", 20))
_FLOW_CACHE_TTL = 300.0

# BCTC / sự kiện / định giá ít đổi trong ngày: cache theo mã.
_FUNDAMENTAL_CACHE_TTL = 6 * 3600.0
_FAILURE_CACHE_TTL = 300.0
_FINANCIAL_QUARTERS_FETCHED = 12  # dư 4 quý để có YoY cho 8 quý giữ lại
_FINANCIAL_YEARS_FETCHED = 6
_FINANCIAL_QUARTERS_KEPT = 8
_FINANCIAL_YEARS_KEPT = 5
_EVENTS_LOOKBACK_DAYS = 730
_HOLDER_TRANSACTIONS_LIMIT = 30
_PAR_VALUE = 10000.0
# P/E của financial-indicators lệch quá ngưỡng này so với fundamental thì coi là sai
# (EPS trước thưởng chia giá sau thưởng) và bỏ P/B cùng nguồn.
_PE_SANITY_TOLERANCE = 0.2

_QUARTER_END = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
_TEMPLATE_BY_COMPANY_TYPE = {
    "general": "corporate",
    "bank": "bank",
    "securities": "securities",
    "insurance": "insurance",
}
# Doanh thu theo mẫu biểu, cùng quy ước với Vietcap IQ (docs/vn-data-coverage.md 1.5).
_TEMPLATE_REVENUE_FIELD = {
    "corporate": "NetSale",
    "securities": "NetSale",
    "bank": "TotalOperatingIncome",
    "insurance": "NetSale",  # = NetRevenuesOfInsuranceActivity
}
_TEMPLATE_GROSS_PROFIT = {"corporate", "securities"}
_COMMON_FIELDS = {
    "profit_before_tax": "ProfitBeforeTax",
    "net_profit": "ProfitAfterTax",
    "net_profit_parent": "ParentCompanyShareholderProfitAfterTax",
    "basic_eps": "BasicEPS",
    "total_assets": "TotalAsset",
    # TotalDebt của FireAnt là tổng nợ phải trả (TotalAsset = TotalDebt + VCSH).
    "total_liabilities": "TotalDebt",
    "equity": "TotalStockHolderEquity",
    "operating_cash_flow": "CashflowFromOperatingActivity",
    "investing_cash_flow": "CashflowFromInvestingActivity",
    "financing_cash_flow": "CashflowFromFinancingActivity",
}
# Chỉ số ngân hàng (tỷ lệ 0.0107 -> 1.07%). CASA không có trên FireAnt.
_BANK_RATIO_FIELDS = {
    "nim": "NIM",
    "npl_ratio": "NPLToLoan",
    "ldr": "LDR",
    "cost_to_income": "CIR",
    "npl_coverage": "LoanlossReservesToNPL",
    "car": "CAR",
}

_CASH_PER_SHARE_RE = re.compile(r"([\d.,]+)\s*đ\s*/\s*CP", re.IGNORECASE)
_RATIO_RE = re.compile(r"tỷ lệ\s*([\d.,]+)\s*:\s*([\d.,]+)", re.IGNORECASE)

_last_request_at = 0.0
_request_lock = RLock()
_token_cache: Dict[str, Any] = {"token": None, "exp": 0.0, "failed_at": 0.0, "origin": None}
_token_lock = RLock()
_data_cache: Dict[str, Dict[str, Any]] = {}
_data_lock = RLock()


class FireAntTokenError(DataSourceUnavailableError):
    """Không lấy được token khách FireAnt. / The FireAnt guest token is unavailable."""


def reset_fireant_caches() -> None:
    """Xoá cache token và dữ liệu (dùng cho test). / Clear token and data caches (tests)."""

    with _token_lock:
        _token_cache.update({"token": None, "exp": 0.0, "failed_at": 0.0, "origin": None})
    with _data_lock:
        _data_cache.clear()


def _parse_env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not str(raw).strip():
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        logger.warning("%s=%r không phải số hợp lệ, quay về mặc định %s", name, raw, default)
        return default


def _to_float(value: Any) -> Optional[float]:
    """Ép về float hữu hạn; None/NaN/không hợp lệ trả None."""

    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _pct(value: Any) -> Optional[float]:
    number = _to_float(value)
    return round(number * 100, 2) if number is not None else None


def _to_billion(value: Optional[float]) -> Optional[float]:
    return round(value / 1e9, 2) if value is not None else None


def _date_part(value: Any) -> Optional[str]:
    text = str(value or "").strip()[:10]
    if len(text) != 10 or text.startswith("0001"):
        return None
    return text


def _parse_number(text: str) -> Optional[float]:
    """``1.000`` -> 1000, ``0,5`` -> 0.5 (định dạng số tiếng Việt)."""

    cleaned = text.strip()
    if "," in cleaned and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
    else:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    return _to_float(cleaned)


def decode_jwt_payload(token: str) -> Optional[Dict[str, Any]]:
    """Giải mã phần payload của JWT (không kiểm chữ ký). / Decode a JWT payload, unverified."""

    parts = (token or "").split(".")
    if len(parts) != 3:
        return None
    segment = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(segment.encode("ascii")))
    except (ValueError, UnicodeDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def select_guest_token(candidates: List[str], now: Optional[float] = None) -> Optional[Tuple[str, float]]:
    """Chọn JWT còn hạn, có ``client_id``; ưu tiên token có quyền ``symbols-read``.

    Pick a valid JWT (not expired, has ``client_id``), preferring ``symbols-read`` scope.
    Returns ``(token, exp)`` or ``None``.
    """

    now = time.time() if now is None else now
    best: Optional[Tuple[int, str, float]] = None
    for token in dict.fromkeys(candidates):
        payload = decode_jwt_payload(token)
        if not payload or not payload.get("client_id"):
            continue
        exp = _to_float(payload.get("exp"))
        if exp is None or exp <= now + _TOKEN_EXPIRY_MARGIN:
            continue
        scope = payload.get("scope") or []
        scopes = scope if isinstance(scope, list) else str(scope).split()
        rank = 1 if _REQUIRED_SCOPE in scopes else 0
        if best is None or rank > best[0]:
            best = (rank, token, exp)
    return (best[1], best[2]) if best else None


def is_fireant_enabled() -> bool:
    """FireAnt mặc định tắt; bật bằng ``FIREANT_ENABLED=true``. / Opt-in source."""

    from .source_flags import is_source_enabled

    return is_source_enabled("FIREANT_ENABLED")


class FireAntFetcher(BaseFetcher):
    """Nguồn FireAnt: nến ngày dự phòng, dòng tiền theo phiên, dự phòng phần cơ bản."""

    name = "FireAntFetcher"
    # Mặc định 3: sau SSI (1) và vnstock (2), trước Yahoo (4).
    # Defaults to 3: after SSI and vnstock, before Yahoo.
    priority = int(os.getenv("FIREANT_PRIORITY", "3"))
    # Mã không có trên FireAnt (vd. VN100) trả rỗng để manager sang nguồn kế tiếp.
    allow_empty_daily_data = True

    def __init__(
        self,
        timeout: Optional[float] = None,
        min_interval: Optional[float] = None,
        token: Optional[str] = None,
    ) -> None:
        self.timeout = timeout if timeout is not None else _parse_env_float(
            "FIREANT_CALL_TIMEOUT", _DEFAULT_TIMEOUT
        )
        self.min_interval = (
            min_interval
            if min_interval is not None
            else _parse_env_float("FIREANT_MIN_INTERVAL", _MIN_INTERVAL_SECONDS)
        )
        # Token ghi đè (FIREANT_TOKEN); trống thì tự lấy token khách từ bundle JS.
        # Optional override; when empty the guest token is discovered from the bundle.
        self._token_override = (token if token is not None else os.getenv("FIREANT_TOKEN", "")).strip()
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": _UA, "Accept": "application/json"})

    # ------------------------------------------------------------------
    # Khả dụng / availability
    # ------------------------------------------------------------------
    def is_available_for_request(self, capability: str = "") -> bool:
        """FireAnt không có giá trong phiên, tên/bảng mã; token lỗi thì tạm ngừng.

        No intraday quote, stock name or listing; paused while the token is failing.
        """
        if capability in ("realtime_quote", "stock_name", "stock_list"):
            return False
        if self._token_override:
            return True
        with _token_lock:
            if _token_cache.get("token") and float(_token_cache.get("exp") or 0) > time.time():
                return True
            failed_at = float(_token_cache.get("failed_at") or 0)
        return time.time() - failed_at >= _TOKEN_RETRY_SECONDS

    # ------------------------------------------------------------------
    # Token khách / guest token
    # ------------------------------------------------------------------
    def _discover_token(self) -> Tuple[str, float]:
        """Tải trang mã -> tìm bundle ``_app`` -> lấy JWT. Không log token.

        Fetch a symbol page, locate the ``_app`` bundle and extract the guest JWT.
        """
        page = self._session.get(f"{FIREANT_WEB_URL}{_TOKEN_PAGE_PATH}", timeout=self.timeout)
        page.raise_for_status()
        bundles = list(dict.fromkeys(_BUNDLE_RE.findall(page.text)))
        if not bundles:
            raise FireAntTokenError(f"[{self.name}] Không tìm thấy bundle _app trong trang web FireAnt")
        candidates: List[str] = []
        for bundle in bundles[:3]:
            script = self._session.get(f"{FIREANT_WEB_URL}{bundle}", timeout=self.timeout)
            script.raise_for_status()
            candidates.extend(_JWT_RE.findall(script.text))
        selected = select_guest_token(candidates)
        if selected is None:
            raise FireAntTokenError(
                f"[{self.name}] Bundle FireAnt không có JWT hợp lệ (tìm thấy {len(candidates)} chuỗi JWT)"
            )
        return selected

    def _get_token(self, force_refresh: bool = False) -> str:
        if self._token_override and not force_refresh:
            return self._token_override
        with _token_lock:
            token = _token_cache.get("token")
            if token and not force_refresh and float(_token_cache.get("exp") or 0) > time.time():
                return token
            if not force_refresh and time.time() - float(_token_cache.get("failed_at") or 0) < _TOKEN_RETRY_SECONDS:
                raise FireAntTokenError(f"[{self.name}] Token khách đang lỗi, chờ thử lại")
            try:
                token, exp = self._discover_token()
            except Exception as exc:
                _token_cache.update({"token": None, "exp": 0.0, "failed_at": time.time()})
                logger.warning("[%s] Lấy token khách FireAnt thất bại: %s", self.name, exc)
                if isinstance(exc, FireAntTokenError):
                    raise
                raise FireAntTokenError(f"[{self.name}] Lấy token khách thất bại: {exc}") from exc
            payload = decode_jwt_payload(token) or {}
            _token_cache.update({"token": token, "exp": exp - _TOKEN_EXPIRY_MARGIN, "failed_at": 0.0})
            logger.info(
                "[%s] Đã lấy token khách (client_id=%s, hết hạn %s)",
                self.name,
                payload.get("client_id"),
                datetime.fromtimestamp(exp, tz=timezone.utc).strftime("%Y-%m-%d"),
            )
            return token

    def _invalidate_token(self) -> None:
        with _token_lock:
            _token_cache.update({"token": None, "exp": 0.0})

    # ------------------------------------------------------------------
    # HTTP (chỉ GET) / HTTP (GET only)
    # ------------------------------------------------------------------
    def _enforce_rate_limit(self) -> None:
        global _last_request_at
        with _request_lock:
            elapsed = time.monotonic() - _last_request_at
            wait = self.min_interval - elapsed
            if wait > 0:
                time.sleep(wait + random.uniform(0, _JITTER_SECONDS))
            _last_request_at = time.monotonic()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout)),
        reraise=True,
    )
    def _request(self, path: str, params: Optional[Dict[str, Any]], token: str) -> requests.Response:
        self._enforce_rate_limit()
        return self._session.get(
            f"{FIREANT_BASE_URL}{path}",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=self.timeout,
        )

    def _get_json(self, path: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Điểm gọi mạng duy nhất tới ``restv2``; chỉ GET (token có quyền ghi).

        ``401`` thì lấy lại token đúng một lần rồi thử lại; vẫn ``401`` thì báo nguồn
        không khả dụng để manager chuyển nguồn.
        The only network call to ``restv2``; GET only. A 401 refreshes the token once.
        """
        response = self._request(path, params, self._get_token())
        if response.status_code == 401:
            self._invalidate_token()
            response = self._request(path, params, self._get_token(force_refresh=True))
            if response.status_code == 401:
                with _token_lock:
                    _token_cache.update({"token": None, "exp": 0.0, "failed_at": time.time()})
                raise FireAntTokenError(f"[{self.name}] FireAnt từ chối token (401) sau khi làm mới")
        response.raise_for_status()
        return response.json()

    def _cached(self, key: str, ttl: float, loader) -> Any:
        """Cache theo khoá; lỗi được cache 5 phút (lưu ngoại lệ, ném lại)."""

        with _data_lock:
            cached = _data_cache.get(key)
            if cached:
                age = time.time() - float(cached["ts"])
                if cached.get("error") is not None and age < _FAILURE_CACHE_TTL:
                    raise cached["error"]
                if cached.get("error") is None and age < ttl:
                    return cached["data"]
        try:
            data = loader()
        except Exception as exc:
            with _data_lock:
                _data_cache[key] = {"ts": time.time(), "error": exc}
            raise
        with _data_lock:
            _data_cache[key] = {"ts": time.time(), "data": data, "error": None}
        return data

    # ------------------------------------------------------------------
    # Mã / symbols
    # ------------------------------------------------------------------
    @staticmethod
    def to_provider_symbol(stock_code: str) -> Tuple[Optional[str], bool]:
        """``(mã FireAnt, là chỉ số)``; chỉ số chưa hỗ trợ (VN100) trả ``None``."""

        normalized = (stock_code or "").strip().upper()
        if normalized.endswith(".VN"):
            normalized = normalized[:-3]
        if is_vn_index_code(normalized):
            return _FIREANT_INDEX_SYMBOLS.get(normalized), True
        return (normalized or None), False

    # ------------------------------------------------------------------
    # Nến ngày / daily bars
    # ------------------------------------------------------------------
    def _historical_quotes(self, symbol: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d")
            end = datetime.strptime(end_date, "%Y-%m-%d")
            limit = max(10, min(10000, (end - start).days + 10))
        except (TypeError, ValueError):
            limit = 400
        data = self._get_json(
            f"/symbols/{symbol}/historical-quotes",
            {"startDate": start_date, "endDate": end_date, "offset": 0, "limit": limit},
        )
        if not isinstance(data, list):
            raise DataFetchError(f"[{self.name}] historical-quotes trả cấu trúc không mong đợi: {type(data).__name__}")
        return [row for row in data if isinstance(row, dict) and row.get("date")]

    def _fetch_raw_data(self, stock_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        symbol, is_index = self.to_provider_symbol(stock_code)
        if symbol is None:
            logger.info("[%s] %s không có trên FireAnt, chuyển nguồn kế tiếp", self.name, stock_code)
            return pd.DataFrame()
        rows = self._historical_quotes(symbol, start_date, end_date)
        if not rows:
            return pd.DataFrame()
        raw = pd.DataFrame(rows)
        dates = raw["date"].astype(str).str[:10]
        raw = raw[(dates >= start_date) & (dates <= end_date)].copy()
        raw["_is_index"] = is_index
        return raw.reset_index(drop=True)

    def _normalize_data(self, df: pd.DataFrame, stock_code: str) -> pd.DataFrame:
        if df is None or df.empty:
            return pd.DataFrame(columns=STANDARD_COLUMNS)
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"].astype(str).str[:10])
        df = df.sort_values("date").reset_index(drop=True)
        is_index = bool(df["_is_index"].iloc[0]) if "_is_index" in df.columns else False

        def _col(name: str) -> pd.Series:
            if name not in df.columns:
                return pd.Series([float("nan")] * len(df))
            return pd.to_numeric(df[name], errors="coerce")

        unit = _col("unit").fillna(1.0 if is_index else 1000.0)
        adj = _col("adjRatio")
        adj = adj.where(adj > 0, 1.0).fillna(1.0)
        factor = unit / adj

        out = pd.DataFrame()
        out["date"] = df["date"]
        # Giá chưa điều chỉnh × unit / adjRatio = giá đã điều chỉnh, cùng cơ sở với VCI.
        # Raw price × unit / adjRatio = adjusted price (same basis as VCI).
        out["open"] = (_col("priceOpen") * factor).round(2)
        out["high"] = (_col("priceHigh") * factor).round(2)
        out["low"] = (_col("priceLow") * factor).round(2)
        out["close"] = (_col("priceClose") * factor).round(2)
        if is_index:
            # Chỉ số: VCI dùng tổng khớp lệnh + thoả thuận.
            out["volume"] = _col("totalVolume")
            out["amount"] = _col("totalValue")
        else:
            # Cổ phiếu/ETF: VCI dùng khớp lệnh (KL gốc, chưa điều chỉnh).
            out["volume"] = _col("dealVolume")
            out["amount"] = _col("totalValue") - _col("putthroughValue").fillna(0.0)
        out["pct_chg"] = (out["close"].pct_change() * 100).round(2)
        return out[STANDARD_COLUMNS]

    # ------------------------------------------------------------------
    # Dòng tiền theo phiên / per-session money flow
    # ------------------------------------------------------------------
    @staticmethod
    def build_daily_flow(rows: List[Dict[str, Any]], is_upcom: bool = False) -> Optional[Dict[str, Any]]:
        """Chuỗi khối ngoại / tự doanh / cung cầu theo phiên (tỷ đồng), mới nhất trước.

        ``null`` giữ nguyên (tự doanh phiên mới nhất thường chưa công bố). Mã UPCoM có tự
        doanh 0 ở nhiều phiên, chưa phân biệt "không giao dịch" với "không có số", nên
        đánh dấu ``prop_coverage = "uncertain"`` và không cộng dồn tự doanh.
        Per-session foreign / proprietary / order-book flow, newest first.
        """

        ordered = sorted(
            (row for row in rows if isinstance(row, dict) and _date_part(row.get("date"))),
            key=lambda row: str(row.get("date")),
            reverse=True,
        )[:_FLOW_SESSIONS]
        if not ordered:
            return None
        sessions: List[Dict[str, Any]] = []
        for row in ordered:
            unit = _to_float(row.get("unit")) or 1000.0
            adj = _to_float(row.get("adjRatio")) or 1.0
            close = _to_float(row.get("priceClose"))
            buy_value = _to_float(row.get("buyForeignValue"))
            sell_value = _to_float(row.get("sellForeignValue"))
            buy_qty = _to_float(row.get("buyForeignQuantity"))
            sell_qty = _to_float(row.get("sellForeignQuantity"))
            buy_orders = _to_float(row.get("buyCount"))
            sell_orders = _to_float(row.get("sellCount"))
            sessions.append({
                "date": _date_part(row.get("date")),
                "close": round(close * unit / adj, 2) if close is not None and adj else None,
                "foreign_buy_value": _to_billion(buy_value),
                "foreign_sell_value": _to_billion(sell_value),
                "foreign_net_value": (
                    _to_billion(buy_value - sell_value)
                    if buy_value is not None and sell_value is not None
                    else None
                ),
                "foreign_net_volume": (
                    round(buy_qty - sell_qty) if buy_qty is not None and sell_qty is not None else None
                ),
                "foreign_room": _to_float(row.get("currentForeignRoom")),
                "prop_net_value": _to_billion(_to_float(row.get("propTradingNetValue"))),
                "prop_net_deal_value": _to_billion(_to_float(row.get("propTradingNetDealValue"))),
                "prop_net_putthrough_value": _to_billion(_to_float(row.get("propTradingNetPTValue"))),
                # buyCount = 0 trong phiên có khớp lệnh là dữ liệu thiếu, không phải 0 lệnh.
                "buy_orders": int(buy_orders) if buy_orders else None,
                "sell_orders": int(sell_orders) if sell_orders else None,
                "buy_order_volume": _to_float(row.get("buyQuantity")) if buy_orders else None,
                "sell_order_volume": _to_float(row.get("sellQuantity")) if sell_orders else None,
            })

        def _window_sum(key: str, size: int) -> Optional[float]:
            values = [s.get(key) for s in sessions[:size]]
            if len(values) < size or any(v is None for v in values):
                return None
            return round(sum(values), 2)

        sums: Dict[str, Optional[float]] = {}
        for size in _FLOW_SUM_WINDOWS:
            sums[f"foreign_net_{size}d"] = _window_sum("foreign_net_value", size)
            if not is_upcom:
                sums[f"prop_net_{size}d"] = _window_sum("prop_net_value", size)
        result: Dict[str, Any] = {
            "source": "fireant",
            "unit": "VND bn",
            "sessions": sessions,
            "sums": sums,
        }
        if is_upcom:
            result["prop_coverage"] = "uncertain"
        return result

    @staticmethod
    def _flow_periods(sessions: List[Dict[str, Any]], key: str, buy_key: Optional[str], sell_key: Optional[str]) -> Dict[str, Any]:
        """Kỳ hôm nay / 1 tuần (5 phiên) / 1 tháng (20 phiên) từ chuỗi ngày, kèm from/to."""

        periods: Dict[str, Any] = {}
        for name, size in _FLOW_PERIOD_SESSIONS:
            window = [s for s in sessions[:size] if s.get(key) is not None]
            if len(window) < size:
                continue
            block: Dict[str, Any] = {
                "from": window[-1]["date"],
                "to": window[0]["date"],
                "net": round(sum(s[key] for s in window), 2),
            }
            if buy_key and sell_key:
                block["buy"] = round(sum(s.get(buy_key) or 0.0 for s in window), 2)
                block["sell"] = round(sum(s.get(sell_key) or 0.0 for s in window), 2)
            periods[name] = block
        return periods

    def get_stock_money_flow_daily(self, stock_code: str) -> Optional[Dict[str, Any]]:
        """Chuỗi dòng tiền theo phiên của một mã; chỉ số trả ``None``."""

        symbol, is_index = self.to_provider_symbol(stock_code)
        if symbol is None or is_index:
            return None

        def _load() -> Optional[Dict[str, Any]]:
            end = date.today()
            start = end - timedelta(days=_FLOW_SESSIONS * 2 + 15)
            rows = self._historical_quotes(symbol, start.isoformat(), end.isoformat())
            return self.build_daily_flow(rows, is_upcom=self._is_upcom(symbol))

        return self._cached(f"flow:{symbol}", _FLOW_CACHE_TTL, _load)

    def _is_upcom(self, symbol: str) -> bool:
        try:
            profile = self._cached(f"profile:{symbol}", _FUNDAMENTAL_CACHE_TTL, lambda: self._get_json(f"/symbols/{symbol}/profile"))
        except Exception:
            return False
        return isinstance(profile, dict) and str(profile.get("exchange") or "").upper() == "UPCOM"

    def get_stock_money_flow(self, stock_code: str) -> Optional[Dict[str, Any]]:
        """Dòng tiền theo kỳ tự tính từ chuỗi ngày (dùng khi không có FiinTrade).

        Kỳ là số phiên (1 / 5 / 20), không phải tuần/tháng lịch; ``period_source`` ghi rõ.
        Period flows derived from the daily series (fallback when FiinTrade is absent).
        """

        daily = self.get_stock_money_flow_daily(stock_code)
        if not daily:
            return None
        sessions = daily["sessions"]
        symbol, _ = self.to_provider_symbol(stock_code)
        result: Dict[str, Any] = {
            "stock_code": symbol,
            "unit": "VND bn",
            "period_source": "fireant_daily",
        }
        foreign = self._flow_periods(sessions, "foreign_net_value", "foreign_buy_value", "foreign_sell_value")
        if foreign:
            result["foreign"] = foreign
        if daily.get("prop_coverage") != "uncertain":
            proprietary = self._flow_periods(sessions, "prop_net_value", None, None)
            if proprietary:
                result["proprietary"] = proprietary
        result["daily"] = daily
        return result

    # ------------------------------------------------------------------
    # Định giá / valuation
    # ------------------------------------------------------------------
    def get_valuation(self, stock_code: str) -> Optional[Dict[str, Any]]:
        """Định giá từ ``fundamental`` (+ P/B, ROE từ ``financial-indicators``).

        Cùng đơn vị với quote FiinTrade: vốn hoá VND, ROE và sở hữu nước ngoài theo %.
        P/B bị bỏ khi P/E cùng nguồn lệch > 20% so với ``fundamental`` (lỗi sau thưởng).
        Valuation in the same units as the FiinTrade quote.
        """

        symbol, is_index = self.to_provider_symbol(stock_code)
        if symbol is None or is_index:
            return None
        fundamental = self._cached(
            f"fundamental:{symbol}", _FUNDAMENTAL_CACHE_TTL, lambda: self._get_json(f"/symbols/{symbol}/fundamental")
        )
        if not isinstance(fundamental, dict):
            return None
        market_cap = _to_float(fundamental.get("marketCap"))
        shares = _to_float(fundamental.get("sharesOutstanding"))
        free_shares = _to_float(fundamental.get("freeShares"))
        pe = _to_float(fundamental.get("pe"))
        result: Dict[str, Any] = {
            "pe_ratio": round(pe, 2) if pe is not None else None,
            "pb_ratio": None,
            "total_mv": market_cap,
            "circ_mv": (
                round(market_cap * free_shares / shares)
                if market_cap and free_shares and shares
                else None
            ),
            "eps_ttm": round(_to_float(fundamental.get("eps")), 0) if _to_float(fundamental.get("eps")) is not None else None,
            "beta": round(_to_float(fundamental.get("beta")), 2) if _to_float(fundamental.get("beta")) is not None else None,
            "foreign_ownership_pct": _pct(fundamental.get("foreignOwnership")),
            "shares_outstanding": shares,
            "free_shares": free_shares,
            "high_52w": _to_float(fundamental.get("high52Week")),
            "low_52w": _to_float(fundamental.get("low52Week")),
        }
        try:
            indicators = self._cached(
                f"indicators:{symbol}",
                _FUNDAMENTAL_CACHE_TTL,
                lambda: self._get_json(f"/symbols/{symbol}/financial-indicators"),
            )
        except Exception as exc:
            logger.debug("[%s] %s financial-indicators lỗi: %s", self.name, symbol, exc)
            indicators = None
        by_name = {
            str(item.get("shortName") or item.get("name") or ""): _to_float(item.get("value"))
            for item in indicators or []
            if isinstance(item, dict)
        }
        roe = by_name.get("ROE")
        if roe is not None:
            result["roe"] = round(roe, 2)
        indicator_pe = by_name.get("P/E")
        pb = by_name.get("P/B")
        if pb is not None and pe and indicator_pe and abs(indicator_pe - pe) / pe <= _PE_SANITY_TOLERANCE:
            result["pb_ratio"] = round(pb, 2)
        if all(result.get(key) is None for key in ("pe_ratio", "pb_ratio", "total_mv")):
            return None
        return result

    # ------------------------------------------------------------------
    # Sự kiện / corporate events
    # ------------------------------------------------------------------
    def get_corporate_events(
        self,
        stock_code: str,
        lookback_days: int = _EVENTS_LOOKBACK_DAYS,
        today: Optional[date] = None,
    ) -> Optional[Dict[str, List[Dict[str, Any]]]]:
        """Cổ tức, phát hành, giao dịch nội bộ theo cùng schema với FiinTrade.

        FireAnt không có ngày công bố KQKD nên ``earnings_releases`` rỗng. Chỉ số trả None.
        Same schema as ``FiinTradeFetcher.get_corporate_events``.
        """

        symbol, is_index = self.to_provider_symbol(stock_code)
        if symbol is None or is_index:
            return None
        today = today or date.today()
        start = (today - timedelta(days=lookback_days)).isoformat()
        # Sự kiện tương lai đã công bố (vd. thưởng cổ phiếu chưa tới GDKHQ) cũng lấy về.
        end = (today + timedelta(days=365)).isoformat()

        def _load() -> Dict[str, List[Dict[str, Any]]]:
            events = self._get_json(
                "/events/search",
                {"symbol": symbol, "orderBy": 1, "type": 0, "startDate": start, "endDate": end, "offset": 0, "limit": 100},
            )
            # Với ETF, "giao dịch cổ đông" là lệnh tạo lập / mua lại của thành viên lập quỹ,
            # không phải giao dịch nội bộ: bỏ để không làm sai khối institution.
            # For ETFs these are creation/redemption trades by APs, not insider trades.
            transactions = [] if is_vn_fund_code(symbol) else self._get_json(
                f"/symbols/{symbol}/holder-transactions",
                {"startDate": "", "endDate": "", "executedOnly": "false", "offset": 0, "limit": _HOLDER_TRANSACTIONS_LIMIT},
            )
            return self.normalize_events(events or [], transactions or [])

        return self._cached(f"events:{symbol}:{today.isoformat()}", _FUNDAMENTAL_CACHE_TTL, _load)

    @staticmethod
    def normalize_events(events: List[Any], transactions: List[Any]) -> Dict[str, List[Dict[str, Any]]]:
        dividends: List[Dict[str, Any]] = []
        issuances: List[Dict[str, Any]] = []
        insiders: List[Dict[str, Any]] = []
        for item in events:
            if not isinstance(item, dict):
                continue
            kind = item.get("type")
            title = str(item.get("title") or "")
            ex_date = _date_part(item.get("recordDate"))
            record_date = _date_part(item.get("registrationDate"))
            if kind == 1:
                match = _CASH_PER_SHARE_RE.search(title)
                cash = _parse_number(match.group(1)) if match else None
                dividends.append({
                    "ex_date": ex_date,
                    "record_date": record_date,
                    "payment_date": _date_part(item.get("executionDate")),
                    "public_date": None,
                    "cash_per_share": cash,
                    "rate_of_par": round(cash / _PAR_VALUE, 4) if cash else None,
                    "title": title,
                })
            elif kind in (2, 3):
                match = _RATIO_RE.search(title)
                ratio = None
                if match:
                    base, extra = _parse_number(match.group(1)), _parse_number(match.group(2))
                    ratio = round(extra / base, 6) if base and extra is not None else None
                issuances.append({
                    "method": "Trả cổ tức bằng cổ phiếu" if kind == 2 else "Phát hành thêm",
                    "method_en": "Stock dividend" if kind == 2 else "Rights issue",
                    "ex_date": ex_date,
                    "record_date": record_date,
                    "execution_date": _date_part(item.get("executionDate")),
                    "public_date": None,
                    "volume": None,
                    "ratio": ratio,
                    "status": None,
                    "title": title,
                })
        for item in transactions:
            if not isinstance(item, dict):
                continue
            kind = item.get("type")
            insiders.append({
                "name": str(item.get("name") or "").strip(),
                "position": item.get("position"),
                "action": "buy" if kind == 0 else ("sell" if kind == 1 else str(kind)),
                "shares_registered": _to_float(item.get("registeredVolume")),
                "shares_executed": _to_float(item.get("executionVolume")),
                "status": None,
                # FireAnt không có ngày công bố: dùng ngày thực hiện (hoặc ngày kết thúc đăng ký).
                "public_date": _date_part(item.get("executionDate")) or _date_part(item.get("endDate")),
            })

        def _newest_first(rows: List[Dict[str, Any]], key: str) -> List[Dict[str, Any]]:
            return sorted(rows, key=lambda row: row.get(key) or "", reverse=True)

        return {
            "dividends": _newest_first(dividends, "ex_date"),
            "share_issuances": _newest_first(issuances, "ex_date"),
            "insider_transactions": _newest_first(insiders, "public_date"),
            "earnings_releases": [],
        }

    # ------------------------------------------------------------------
    # BCTC / financial statements
    # ------------------------------------------------------------------
    def get_financial_report(self, stock_code: str) -> Optional[Dict[str, Any]]:
        """BCTC chuẩn hoá cùng schema với ``VciFetcher.get_financial_report``.

        ETF và chỉ số không có BCTC: trả ``None``.
        Normalised statements, same schema as the Vietcap IQ payload.
        """

        symbol, is_index = self.to_provider_symbol(stock_code)
        if symbol is None or is_index:
            return None

        def _load() -> Optional[Dict[str, Any]]:
            quarters = self._get_json(
                f"/symbols/{symbol}/financial-data", {"type": "Q", "count": _FINANCIAL_QUARTERS_FETCHED}
            )
            years = self._get_json(
                f"/symbols/{symbol}/financial-data", {"type": "Y", "count": _FINANCIAL_YEARS_FETCHED}
            )
            return normalize_fireant_financials(symbol, quarters or [], years or [])

        return self._cached(f"financials:{symbol}", _FUNDAMENTAL_CACHE_TTL, _load)


def _build_period(row: Dict[str, Any], template: str) -> Optional[Dict[str, Any]]:
    values = row.get("financialValues")
    if not isinstance(values, dict):
        return None
    try:
        year = int(row.get("year"))
        quarter = int(row.get("quarter") or 0)
    except (TypeError, ValueError):
        return None
    is_year = quarter not in _QUARTER_END
    period: Dict[str, Any] = {
        "period": str(year) if is_year else f"{year}-Q{quarter}",
        "period_type": "year" if is_year else "quarter",
        "year": year,
        "quarter": None if is_year else quarter,
        "report_date": f"{year}-12-31" if is_year else f"{year}-{_QUARTER_END[quarter]}",
        # FireAnt không có ngày công bố BCTC / No publication date on FireAnt
        "public_date": None,
        "revenue": _to_float(values.get(_TEMPLATE_REVENUE_FIELD[template])),
        "gross_profit": _to_float(values.get("GrossProfit")) if template in _TEMPLATE_GROSS_PROFIT else None,
    }
    for name, field in _COMMON_FIELDS.items():
        period[name] = _to_float(values.get(field))
    # EPS quý của FireAnt là EPS 4 quý gần nhất, không phải EPS riêng của quý: bỏ để
    # không lẫn với EPS quý của Vietcap IQ. / Quarterly BasicEPS is trailing, drop it.
    if not is_year or period["basic_eps"] == 0:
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
    period["roe"] = _pct(values.get("ROE"))
    period["roa"] = _pct(values.get("ROA"))
    if template == "bank":
        bank = {name: _pct(values.get(field)) for name, field in _BANK_RATIO_FIELDS.items()}
        period["bank_ratios"] = {k: v for k, v in bank.items() if v}
    return period


def normalize_fireant_financials(
    symbol: str,
    quarter_rows: List[Any],
    year_rows: List[Any],
) -> Optional[Dict[str, Any]]:
    """Chuẩn hoá ``financial-data`` (quý + năm) về schema của ``normalize_vci_financials``.

    Trả ``None`` khi không có kỳ nào (ETF). Kỳ mới nhất trước; YoY so cùng kỳ năm trước;
    gắn ``yoy_warning`` bằng đúng quy tắc của Vietcap IQ.
    Normalise FireAnt financial-data to the Vietcap IQ schema.
    """

    from .vci_fetcher import _flag_scope_change, _growth_pct

    rows = [r for r in list(quarter_rows) + list(year_rows) if isinstance(r, dict)]
    if not rows:
        return None
    latest = max(rows, key=lambda r: (int(r.get("year") or 0), int(r.get("quarter") or 0) or 5))
    company_type = str(latest.get("companyType") or "").strip().lower()
    template = _TEMPLATE_BY_COMPANY_TYPE.get(company_type, "corporate")

    def _periods(source: List[Any]) -> List[Dict[str, Any]]:
        built: Dict[tuple, Dict[str, Any]] = {}
        for row in source:
            if not isinstance(row, dict):
                continue
            period = _build_period(row, template)
            if period is not None:
                built[(period["year"], period["quarter"] or 5)] = period
        ordered = [built[key] for key in sorted(built, reverse=True)]
        for period in ordered:
            prior = built.get((period["year"] - 1, period["quarter"] or 5))
            period["revenue_yoy"] = _growth_pct(period["revenue"], prior["revenue"] if prior else None)
            period["net_profit_parent_yoy"] = _growth_pct(
                period["net_profit_parent"], prior["net_profit_parent"] if prior else None
            )
            period["yoy_warning"] = None
        return ordered

    all_quarters = _periods(quarter_rows)
    all_years = _periods(year_rows)
    if not all_quarters and not all_years:
        return None
    _flag_scope_change(all_quarters, all_years)
    return {
        "symbol": symbol,
        "source": "fireant",
        "currency": "VND",
        "template": template,
        "quarters": all_quarters[:_FINANCIAL_QUARTERS_KEPT],
        "years": all_years[:_FINANCIAL_YEARS_KEPT],
        "missing_sections": [],
    }
