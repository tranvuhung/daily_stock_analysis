# -*- coding: utf-8 -*-
"""HTTP client cho API Core Back-office TVSI (luồng nền, service account).

HTTP client for the TVSI core back-office API (background flow).

Quy ước API (đã kiểm chứng trên môi trường BE ngày 2026-11-18):

- API là ``GET``, định danh bằng query ``UserId`` (mã khách 6 số) và
  ``AccountNo`` (UserId + hậu tố: 1 = thường, 6 = margin). Riêng
  ``/Account/MarginBatch`` là ``POST`` body ``{"accountNos": [...]}`` (vẫn chỉ đọc).
- Response luôn là ``{"success", "errorCode", "message", "data"}`` với HTTP 200,
  kể cả khi lỗi nghiệp vụ; client phải đọc ``success`` / ``errorCode``.
- Response có header ``X-Correlation-ID`` để BE tra log.
- API lịch sử nhận ``FromDate``/``ToDate`` dạng ``dd/MM/yyyy``, tối đa 365 ngày,
  phân trang ``PageIndex``/``PageSize``.

Chính sách gọi lại: chỉ thử lại khi lỗi mạng, timeout, HTTP 5xx hoặc ``E999``.
HTTP 401 → bỏ token cache và thử lại đúng một lần với token mới.
Mọi API đều chỉ đọc nên gọi lại không gây tác dụng phụ.

Riêng ``/connect/verifyToken`` gọi bằng token iTrade của khách (luồng theo khách):
HTTP 401 ở đây là token của khách sai, không làm mới token service account.

P0 (tiểu khoản, vị thế, tiền, watchlist, margin) trả về model đã chuẩn hoá trong
``src/schemas/backoffice.py``. P1 (lệnh, lịch sử, quyền, mã cho vay) tạm trả
``data`` thô; chuẩn hoá ở Bước 4 của kế hoạch tích hợp.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import requests

from . import adapter
from .errors import (
    BackofficeAuthError,
    BackofficeCustomerTokenError,
    BackofficeError,
    BackofficeNotConfiguredError,
    BackofficePermissionError,
    BackofficeRateLimitError,
    BackofficeSchemaError,
    BackofficeUpstreamError,
    BackofficeValidationError,
    error_for_code,
)
from .parsing import (
    format_query_date,
    mask_identifier,
    validate_account_no,
    validate_date_range,
    validate_user_id,
)
from .token_provider import ServiceTokenProvider
from src.schemas.backoffice import (
    BackofficeBalance,
    BackofficeMargin,
    BackofficePositions,
    BackofficeSubAccount,
    BackofficeWatchlist,
    CustomerTokenVerification,
)

logger = logging.getLogger(__name__)

TOKEN_PATH = "/connect/token"


class Endpoint:
    """Đường dẫn API BE (theo Swagger ``TVSI.DSA.API`` v1.0)."""

    ACCOUNT_LIST = "/Account/GetAccountList"
    BALANCE = "/Account/Balance"
    POSITIONS = "/Account/Positions"
    WATCHLISTS = "/Account/GetWatchLists"
    MARGIN = "/Account/Margin"
    MARGIN_BATCH = "/Account/MarginBatch"
    VERIFY_TOKEN = "/connect/verifyToken"
    NAV_HISTORY = "/Account/NavHistory"
    MARGIN_STOCK_INFO = "/Margin/GetMarginStockInfo"
    ORDERS = "/Order/GetListOrder"
    TRADE_HISTORY = "/Order/GetTradeHistory"
    RIGHTS = "/Right/GetRightInfoByAccount"
    CASH_TRANSACTIONS = "/TransHist/GetCashTransaction"
    STOCK_TRANSFERS = "/TransHist/GetStockTransDetail"


# API đã đo được chậm (Balance 8,2 giây; GetAccountList 5,6 giây; GetStockTransDetail 3,1 giây)
# dùng timeout dài hơn. / Endpoints observed to be slow get the longer timeout.
SLOW_ENDPOINTS = frozenset({Endpoint.BALANCE, Endpoint.ACCOUNT_LIST, Endpoint.STOCK_TRANSFERS})


@dataclass(frozen=True)
class BackofficeSettings:
    """Cấu hình kết nối back-office (đọc từ ``Config``)."""

    base_url: str
    client_id: str
    client_secret: str
    timeout_seconds: float = 10.0
    slow_timeout_seconds: float = 30.0
    max_retries: int = 2

    def __repr__(self) -> str:  # không lộ secret / never expose the secret
        return (
            f"BackofficeSettings(base_url={self.base_url!r}, client_id={self.client_id!r}, "
            f"timeout_seconds={self.timeout_seconds}, slow_timeout_seconds={self.slow_timeout_seconds}, "
            f"max_retries={self.max_retries})"
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.base_url and self.client_id and self.client_secret)

    @classmethod
    def from_config(cls, config: Any) -> "BackofficeSettings":
        return cls(
            base_url=(getattr(config, "backoffice_base_url", "") or "").strip().rstrip("/"),
            client_id=(getattr(config, "backoffice_client_id", "") or "").strip(),
            client_secret=getattr(config, "backoffice_client_secret", "") or "",
            timeout_seconds=float(getattr(config, "backoffice_timeout_seconds", 10.0)),
            slow_timeout_seconds=float(getattr(config, "backoffice_slow_timeout_seconds", 30.0)),
            max_retries=int(getattr(config, "backoffice_max_retries", 2)),
        )


def _require_margin_account(account_no: str) -> str:
    """API margin chỉ dành cho tiểu khoản hậu tố 6; chặn trước, không gọi BE."""
    if not account_no.endswith("6"):
        raise BackofficeValidationError("API margin chỉ nhận tiểu khoản margin (hậu tố 6)")
    return account_no


def is_backoffice_configured(config: Any = None) -> bool:
    """Tích hợp chỉ bật khi đủ ``BACKOFFICE_BASE_URL``, ``CLIENT_ID``, ``CLIENT_SECRET``."""
    if config is None:
        from src.config import get_config

        config = get_config()
    return BackofficeSettings.from_config(config).is_configured


class BackofficeClient:
    """Client gọi API back-office bằng token service account."""

    def __init__(
        self,
        settings: BackofficeSettings,
        *,
        session: Optional[requests.Session] = None,
        token_provider: Optional[ServiceTokenProvider] = None,
        sleep: Callable[[float], None] = time.sleep,
        backoff_base_seconds: float = 0.5,
    ) -> None:
        if not settings.is_configured:
            raise BackofficeNotConfiguredError(
                "Chưa cấu hình BACKOFFICE_BASE_URL / BACKOFFICE_CLIENT_ID / BACKOFFICE_CLIENT_SECRET"
            )
        self._settings = settings
        self._session = session or requests.Session()
        self._token_provider = token_provider or ServiceTokenProvider(
            settings.base_url + TOKEN_PATH,
            settings.client_id,
            settings.client_secret,
            session=self._session,
            timeout=settings.timeout_seconds,
        )
        self._sleep = sleep
        self._backoff_base = max(0.0, backoff_base_seconds)

    @classmethod
    def from_config(cls, config: Any = None, **kwargs: Any) -> "BackofficeClient":
        if config is None:
            from src.config import get_config

            config = get_config()
        return cls(BackofficeSettings.from_config(config), **kwargs)

    # ------------------------------------------------------------------ P0

    def list_sub_accounts(self, user_id: str, account_no: str) -> List[BackofficeSubAccount]:
        """Danh sách tiểu khoản của khách (BE yêu cầu truyền kèm một AccountNo của khách)."""
        data = self._call(Endpoint.ACCOUNT_LIST, self._identity(user_id, account_no))
        return adapter.normalize_sub_accounts(data)

    def get_positions(self, user_id: str, account_no: str) -> BackofficePositions:
        """Vị thế của tiểu khoản; vị thế ``marketPrice = 0`` bị loại (theo BE)."""
        params = self._identity(user_id, account_no)
        data = self._call(Endpoint.POSITIONS, params)
        return adapter.normalize_positions(data, sub_account=params["AccountNo"])

    def get_balance(self, user_id: str, account_no: str) -> BackofficeBalance:
        """Tiền, sức mua, tổng tài sản, tài sản ròng của tiểu khoản."""
        params = self._identity(user_id, account_no)
        data = self._call(Endpoint.BALANCE, params)
        return adapter.normalize_balance(data, sub_account=params["AccountNo"])

    def list_watchlists(self, user_id: str, account_no: str) -> List[BackofficeWatchlist]:
        """Watchlist của khách (gắn theo UserId, không theo tiểu khoản)."""
        data = self._call(Endpoint.WATCHLISTS, self._identity(user_id, account_no))
        return adapter.normalize_watchlists(data)

    def get_margin(self, user_id: str, account_no: str) -> BackofficeMargin:
        """Margin của một tiểu khoản hậu tố 6; tiểu khoản không có margin → ``BackofficeInvalidAccountError``."""
        params = self._identity(user_id, account_no)
        _require_margin_account(params["AccountNo"])
        return adapter.normalize_margin(self._call(Endpoint.MARGIN, params))

    def get_margin_batch(self, account_nos: Sequence[str]) -> List[BackofficeMargin]:
        """Margin của nhiều tiểu khoản hậu tố 6 trong một lần gọi.

        BE hiện trả lỗi cho cả lô nếu một tiểu khoản lỗi (E991); nơi gọi tự quyết định
        gọi lại từng tiểu khoản. Kết quả cần ghép theo ``sub_account``, không theo vị trí.
        """
        accounts: List[str] = []
        for account_no in account_nos:
            text = (account_no or "").strip()
            accounts.append(_require_margin_account(validate_account_no(text[:6], text)))
        if not accounts:
            return []
        return adapter.normalize_margins(self._call(Endpoint.MARGIN_BATCH, {}, json_body={"accountNos": accounts}))

    # ------------------------------------------------------- token của khách

    def verify_customer_token(self, user_id: str, account_no: str, customer_token: str) -> CustomerTokenVerification:
        """Xác thực token iTrade của khách với ``GET /connect/verifyToken``.

        Verify a customer's iTrade token. Gọi bằng chính token của khách, không dùng
        token service account. BE xác nhận chỉ dựa vào ``success``, không phân nhánh
        theo mã lỗi.

        Raises:
            BackofficeValidationError: sai định dạng hoặc thiếu token (không gọi BE).
            BackofficeCustomerTokenError: BE trả HTTP 401 (token thiếu, sai, hết hạn).
            BackofficePermissionError: ``success:false`` (token không thuộc ``UserId``,
                tiểu khoản không thuộc khách...), hoặc ``data.UserId`` khác ``user_id``.
            BackofficeError: lỗi mạng / BE (thử lại theo chính sách, sau đó ném lên).
        """
        params = self._identity(user_id, account_no)
        token = (customer_token or "").strip()
        if not token:
            raise BackofficeValidationError("Thiếu token của khách")

        max_attempts = 1 + max(0, self._settings.max_retries)
        attempt = 0
        while True:
            attempt += 1
            try:
                payload, context = self._send(Endpoint.VERIFY_TOKEN, params, token)
                break
            except BackofficeAuthError as exc:
                # 401 ở đây là token của khách: không làm mới token service account.
                raise BackofficeCustomerTokenError(
                    "Token của khách không hợp lệ hoặc đã hết hạn",
                    endpoint=exc.endpoint, http_status=exc.http_status, correlation_id=exc.correlation_id,
                ) from None
            except BackofficeError as exc:
                if not exc.retryable or attempt >= max_attempts:
                    logger.warning(
                        "[backoffice] verifyToken thất bại (tài khoản %s, lần %d/%d): %s",
                        mask_identifier(params["AccountNo"]), attempt, max_attempts, exc,
                    )
                    raise
                self._sleep(self._backoff_base * (2 ** (attempt - 1)))

        if payload.get("success") is not True:
            error_code = payload.get("errorCode")
            raise BackofficePermissionError(
                "BE từ chối token của khách",
                error_code=None if error_code is None else str(error_code),
                **context,
            )
        verification = adapter.normalize_token_verification(payload.get("data"))
        if verification.user_id is not None and verification.user_id != params["UserId"]:
            raise BackofficePermissionError("Token thuộc khách khác UserId của request", **context)
        return verification

    # ------------------------------------------------------- P1 (data thô)

    def get_orders_raw(self, user_id: str, account_no: str) -> Any:
        """Sổ lệnh trong ngày (chưa chuẩn hoá)."""
        return self._call(Endpoint.ORDERS, self._identity(user_id, account_no))

    def get_rights_raw(self, user_id: str, account_no: str) -> Any:
        """Quyền mua / quyền cổ tức của tiểu khoản (chưa chuẩn hoá)."""
        return self._call(Endpoint.RIGHTS, self._identity(user_id, account_no))

    def get_margin_stock_info_raw(self, user_id: str, account_no: str, *, has_limit_price: bool = False) -> Any:
        """Danh mục mã cho vay ký quỹ (chưa chuẩn hoá)."""
        params = self._identity(user_id, account_no)
        params["IsHasLimitPrice"] = "true" if has_limit_price else "false"
        return self._call(Endpoint.MARGIN_STOCK_INFO, params)

    def get_nav_history_raw(self, user_id: str, account_no: str, from_date: date, to_date: date,
                            *, page_index: int = 1, page_size: int = 50) -> Any:
        """Lịch sử NAV theo ngày (chưa chuẩn hoá)."""
        return self._call_paged(Endpoint.NAV_HISTORY, user_id, account_no, from_date, to_date, page_index, page_size)

    def get_trade_history_raw(self, user_id: str, account_no: str, from_date: date, to_date: date,
                              *, page_index: int = 1, page_size: int = 50) -> Any:
        """Lịch sử giao dịch khớp (chưa chuẩn hoá)."""
        return self._call_paged(Endpoint.TRADE_HISTORY, user_id, account_no, from_date, to_date, page_index, page_size)

    def get_cash_transactions_raw(self, user_id: str, account_no: str, from_date: date, to_date: date,
                                  *, page_index: int = 1, page_size: int = 50) -> Any:
        """Lịch sử dòng tiền (chưa chuẩn hoá)."""
        return self._call_paged(
            Endpoint.CASH_TRANSACTIONS, user_id, account_no, from_date, to_date, page_index, page_size
        )

    def get_stock_transfers_raw(self, user_id: str, account_no: str, from_date: date, to_date: date,
                                *, page_index: int = 1, page_size: int = 50) -> Any:
        """Lịch sử chuyển khoản chứng khoán (chưa chuẩn hoá)."""
        return self._call_paged(
            Endpoint.STOCK_TRANSFERS, user_id, account_no, from_date, to_date, page_index, page_size
        )

    # ------------------------------------------------------------ nội bộ

    @staticmethod
    def _identity(user_id: str, account_no: str) -> Dict[str, str]:
        uid = validate_user_id(user_id)
        return {"UserId": uid, "AccountNo": validate_account_no(uid, account_no)}

    def _call_paged(self, endpoint: str, user_id: str, account_no: str, from_date: date, to_date: date,
                    page_index: int, page_size: int) -> Any:
        validate_date_range(from_date, to_date)
        params: Dict[str, Any] = self._identity(user_id, account_no)
        params.update({
            "FromDate": format_query_date(from_date),
            "ToDate": format_query_date(to_date),
            "PageIndex": max(1, int(page_index)),
            "PageSize": max(1, int(page_size)),
        })
        return self._call(endpoint, params)

    def _timeout_for(self, endpoint: str) -> float:
        if endpoint in SLOW_ENDPOINTS:
            return self._settings.slow_timeout_seconds
        return self._settings.timeout_seconds

    def _call(self, endpoint: str, params: Mapping[str, Any], *, json_body: Optional[Mapping[str, Any]] = None) -> Any:
        """Gọi API, thử lại theo chính sách, trả ``data`` của envelope.

        ``json_body`` khác ``None`` → gửi ``POST`` (API chỉ đọc, gọi lại an toàn).
        """
        max_attempts = 1 + max(0, self._settings.max_retries)
        token_refreshed = False
        attempt = 0
        account = mask_identifier(str(params.get("AccountNo", ""))) if params else "-"
        while True:
            attempt += 1
            try:
                return self._call_once(endpoint, params, json_body)
            except BackofficeAuthError as exc:
                # 401 từ API dữ liệu: token có thể bị thu hồi sớm → xin token mới một lần.
                if exc.http_status == 401 and not token_refreshed:
                    token_refreshed = True
                    self._token_provider.invalidate()
                    attempt -= 1
                    continue
                raise
            except BackofficeError as exc:
                if not exc.retryable or attempt >= max_attempts:
                    logger.warning(
                        "[backoffice] Gọi %s thất bại (tài khoản %s, lần %d/%d): %s",
                        endpoint, account, attempt, max_attempts, exc,
                    )
                    raise
                delay = self._backoff_base * (2 ** (attempt - 1))
                logger.info(
                    "[backoffice] %s lỗi tạm thời (%s), thử lại sau %.1f giây (lần %d/%d)",
                    endpoint, exc.error_code or exc.http_status or "network", delay, attempt, max_attempts,
                )
                self._sleep(delay)

    def _call_once(self, endpoint: str, params: Mapping[str, Any],
                   json_body: Optional[Mapping[str, Any]] = None) -> Any:
        token = self._token_provider.get_token()
        payload, context = self._send(endpoint, params, token, json_body)
        error_code = payload.get("errorCode")
        if payload.get("success") is not True:
            message = (payload.get("message") or "").strip() or "BE trả lỗi nghiệp vụ"
            raise error_for_code(None if error_code is None else str(error_code), message, **context)
        return payload.get("data")

    def _send(self, endpoint: str, params: Mapping[str, Any], bearer_token: str,
              json_body: Optional[Mapping[str, Any]] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Gửi một request, đổi lỗi HTTP sang exception, trả (envelope, ngữ cảnh lỗi).

        Send one request and return the parsed envelope. Không đọc ``success``:
        nơi gọi tự quyết định. Không bao giờ ghi ``bearer_token`` vào log.
        """
        request_id = str(uuid.uuid4())
        started = time.monotonic()
        headers = {
            "Authorization": f"Bearer {bearer_token}",
            "Accept": "application/json",
            "X-Request-Id": request_id,
        }
        try:
            if json_body is None:
                response = self._session.get(
                    self._settings.base_url + endpoint,
                    params=dict(params),
                    headers=headers,
                    timeout=self._timeout_for(endpoint),
                )
            else:
                response = self._session.post(
                    self._settings.base_url + endpoint,
                    json=dict(json_body),
                    headers=headers,
                    timeout=self._timeout_for(endpoint),
                )
        except requests.Timeout:
            raise BackofficeUpstreamError("BE không phản hồi trong thời gian chờ", endpoint=endpoint) from None
        except requests.RequestException as exc:
            raise BackofficeUpstreamError(
                f"Lỗi kết nối tới BE: {type(exc).__name__}", endpoint=endpoint
            ) from None

        elapsed_ms = int((time.monotonic() - started) * 1000)
        correlation_id = response.headers.get("X-Correlation-ID")
        context: Dict[str, Any] = {
            "endpoint": endpoint, "http_status": response.status_code, "correlation_id": correlation_id,
        }

        if response.status_code == 401:
            raise BackofficeAuthError("BE từ chối token (401)", **context)
        if response.status_code == 429:
            raise BackofficeRateLimitError("BE giới hạn tần suất gọi (429)", **context)
        if response.status_code >= 500:
            raise BackofficeUpstreamError("BE lỗi hệ thống (HTTP 5xx)", **context)
        if response.status_code != 200:
            raise BackofficeSchemaError("HTTP status không mong đợi", **context)

        try:
            # parse_float=Decimal giữ nguyên độ chính xác của số tiền.
            payload = json.loads(response.content.decode("utf-8-sig"), parse_float=Decimal)
        except (ValueError, UnicodeDecodeError):
            raise BackofficeSchemaError("Response không phải JSON", **context) from None
        if not isinstance(payload, dict) or "success" not in payload:
            raise BackofficeSchemaError("Response thiếu cấu trúc {success, errorCode, data}", **context)

        logger.debug(
            "[backoffice] %s HTTP 200 trong %d ms (request_id=%s, correlation_id=%s)",
            endpoint, elapsed_ms, request_id, correlation_id,
        )
        return payload, context
