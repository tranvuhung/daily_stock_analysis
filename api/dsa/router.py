# -*- coding: utf-8 -*-
"""API theo khách ``/dsa/v1/*`` cho iTrade (chỉ đọc).

Per-customer read-only API for iTrade. Kế hoạch: ``ke-hoach-api-web-theo-khach.md``.

- Nằm ngoài ``/api/v1`` nên middleware đăng nhập quản trị không áp dụng; mọi route
  bắt buộc qua ``require_customer_context`` (gắn ở cấp router, kèm test quét router).
- Dữ liệu gọi BE trực tiếp, cache 30 giây theo tiểu khoản (``CustomerPortfolioService``).
- Mỗi request ghi một dòng log truy cập với ``UserId`` / ``AccountNo`` đã che.

Ánh xạ lỗi dữ liệu (lỗi xác thực xem ``api/customer_auth.py``):

| Tình huống | HTTP | ``error`` |
|---|---|---|
| Tiểu khoản không hoạt động (portfolio, margin) | 403 | ``account_inactive`` |
| Gọi margin với tiểu khoản thường | 400 | ``not_margin_account`` |
| BE trả E991 cho tiểu khoản margin | 404 | ``margin_unavailable`` |
| Lỗi BE / mạng / service account bị từ chối | 503 | ``backoffice_unavailable`` |
| Báo cáo AI cho mã không phải cổ phiếu | 400 | ``not_analyzable`` |
| Không đọc được kho báo cáo AI | 503 | ``analysis_unavailable`` |
| Khách chưa đăng ký / đã từ chối (mọi API dữ liệu) | 403 | ``registration_required`` |
| Đồng ý trên nội dung chấp thuận cũ | 409 | ``consent_version_mismatch`` |

Đăng ký (``/registration``): chỉ cần xác thực khách. Mọi API dữ liệu còn lại bắt buộc khách
đã đồng ý qua popup (``require_registered_customer``).

Nội dung AI (watchlist, báo cáo theo mã) luôn kèm ``disclaimer``. Khách xem báo cáo không
kích hoạt phân tích mới, không gọi LLM.

Lưu vết (việc 4.3): mỗi request có ``request_id`` (header ``X-Request-Id``, ghi cả vào log truy
cập). Mọi nội dung AI giao cho khách được ghi vào ``ai_content_audit`` **trước khi** trả về; ghi
lỗi thì không giao nội dung AI (fail-closed): báo cáo theo mã trả 503 ``analysis_unavailable``,
watchlist vẫn trả danh sách mã nhưng bỏ tóm tắt và thêm ``limitations: analysis_unavailable``.
"""

from __future__ import annotations

import logging
import time
import uuid
from datetime import date
from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query, Request
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from api.customer_auth import (
    ACCOUNT_NO_HEADER,
    USER_ID_HEADER,
    app_singleton,
    get_backoffice_client,
    require_customer_context,
)
from api.dsa.schemas import (
    AccountsResponse,
    MarginResponse,
    PortfolioResponse,
    RegistrationRequest,
    RegistrationResponse,
    SymbolAnalysisResponse,
    WatchlistsResponse,
)
from api.v1.errors import error_body
from data_provider.base import is_vn_stock_code
from src.integrations.backoffice import (
    BackofficeError,
    BackofficeInvalidAccountError,
    CustomerContext,
)
from src.integrations.backoffice.parsing import mask_identifier
from src.services.ai_content_audit_service import (
    CONTENT_ANALYSIS_SUMMARY,
    CONTENT_SYMBOL_REPORT,
    ENDPOINT_SYMBOL_ANALYSIS,
    ENDPOINT_WATCHLISTS,
    AiContentAuditService,
)
from src.services.customer_analysis_service import (
    CUSTOMER_DISCLAIMER_VERSION,
    CustomerAnalysisService,
    disclaimer_payload,
    personal_view,
)
from src.services.customer_portfolio_service import CustomerPortfolioService, NotMarginAccountError
from src.services.customer_registration_service import (
    ConsentVersionMismatchError,
    CustomerRegistrationService,
    state_payload,
)

logger = logging.getLogger(__name__)
access_logger = logging.getLogger("dsa.customer_access")

_SERVICE_STATE_ATTR = "customer_portfolio_service"
_ANALYSIS_STATE_ATTR = "customer_analysis_service"
_REGISTRATION_STATE_ATTR = "customer_registration_service"
_AUDIT_STATE_ATTR = "ai_content_audit_service"
REQUEST_ID_HEADER = "X-Request-Id"


class _AccessLogRoute(APIRoute):
    """Sinh ``request_id`` và ghi log truy cập (định danh đã che, endpoint, status, thời gian).

    ``request_id`` gắn vào ``request.state``, trả về header ``X-Request-Id`` (cả response lỗi
    HTTP) và nối log truy cập với bảng ``ai_content_audit``.
    """

    def get_route_handler(self) -> Callable[[Request], Any]:
        handler = super().get_route_handler()

        async def logged(request: Request) -> Response:
            started = time.monotonic()
            status = 500
            request_id = uuid.uuid4().hex
            request.state.request_id = request_id
            try:
                response = await handler(request)
                status = response.status_code
                response.headers[REQUEST_ID_HEADER] = request_id
                return response
            except StarletteHTTPException as exc:
                status = exc.status_code
                exc.headers = {**(exc.headers or {}), REQUEST_ID_HEADER: request_id}
                raise
            finally:
                access_logger.info(
                    "[dsa] %s %s rid=%s user=%s account=%s status=%d %.0fms",
                    request.method,
                    request.url.path,
                    request_id,
                    mask_identifier(request.headers.get(USER_ID_HEADER)),
                    mask_identifier(request.headers.get(ACCOUNT_NO_HEADER)),
                    status,
                    (time.monotonic() - started) * 1000,
                )

        return logged


router = APIRouter(
    route_class=_AccessLogRoute,
    # Chốt chặn: route mới thêm vào đây luôn phải qua xác thực khách.
    dependencies=[Depends(require_customer_context)],
    tags=["DSA khách hàng"],
)


def get_customer_portfolio_service(request: Request) -> CustomerPortfolioService:
    return app_singleton(
        request, _SERVICE_STATE_ATTR, lambda: CustomerPortfolioService(get_backoffice_client(request))
    )


def get_customer_analysis_service(request: Request) -> CustomerAnalysisService:
    return app_singleton(request, _ANALYSIS_STATE_ATTR, CustomerAnalysisService)


def get_customer_registration_service(request: Request) -> CustomerRegistrationService:
    return app_singleton(request, _REGISTRATION_STATE_ATTR, CustomerRegistrationService)


def get_ai_content_audit_service(request: Request) -> AiContentAuditService:
    return app_singleton(request, _AUDIT_STATE_ATTR, AiContentAuditService)


def require_registered_customer(
    ctx: CustomerContext = Depends(require_customer_context),
    registration: CustomerRegistrationService = Depends(get_customer_registration_service),
) -> CustomerContext:
    """Khách đã xác thực **và** đã đồng ý đăng ký; chưa đăng ký / đã từ chối ⇒ 403."""
    try:
        registered = registration.is_registered(ctx)
    except Exception as exc:  # noqa: BLE001 - lỗi DB: fail-closed, không coi là đã đăng ký
        logger.warning("[dsa] Không đọc được trạng thái đăng ký: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail=error_body("registration_unavailable", "Chưa kiểm tra được đăng ký, vui lòng thử lại sau"),
        ) from None
    if not registered:
        raise HTTPException(
            status_code=403,
            detail=error_body("registration_required", "Quý khách chưa đăng ký sử dụng tính năng này"),
        )
    return ctx


# ------------------------------------------------------------------ endpoint


@router.get("/registration", response_model=RegistrationResponse, summary="Trạng thái đăng ký của khách")
def get_registration(
    ctx: CustomerContext = Depends(require_customer_context),
    registration: CustomerRegistrationService = Depends(get_customer_registration_service),
) -> Dict[str, Any]:
    """Gọi mỗi lần khách vào tính năng; ``registered = false`` ⇒ hiện popup với ``consent.text``."""
    return state_payload(_registration_call(lambda: registration.state(ctx)))


@router.post("/registration", response_model=RegistrationResponse, summary="Khách đồng ý / từ chối đăng ký")
def post_registration(
    payload: RegistrationRequest = Body(...),
    ctx: CustomerContext = Depends(require_customer_context),
    registration: CustomerRegistrationService = Depends(get_customer_registration_service),
) -> Dict[str, Any]:
    """``accept`` ⇒ lưu dữ liệu danh mục và phân tích mã của khách; ``decline`` ⇒ không đăng ký / rút lại."""
    try:
        state = _registration_call(lambda: registration.decide(ctx, payload.decision, payload.consent_version))
    except ConsentVersionMismatchError:
        raise HTTPException(
            status_code=409,
            detail=error_body("consent_version_mismatch", "Nội dung chấp thuận đã thay đổi, vui lòng tải lại"),
        ) from None
    return state_payload(state)


@router.get("/accounts", response_model=AccountsResponse, summary="Danh sách tiểu khoản của khách")
def list_accounts(ctx: CustomerContext = Depends(require_registered_customer)) -> Dict[str, Any]:
    # Không gọi thêm BE: danh sách đã có trong CustomerContext (GetAccountList, cache 300 giây).
    return {
        "user_id": ctx.user_id,
        "accounts": [
            {
                "account_no": item.sub_account,
                "type": item.sub_account_type,
                "active": item.is_active,
                "is_current": item.sub_account == ctx.account_no,
            }
            for item in ctx.sub_accounts
        ],
    }


@router.get("/portfolio", response_model=PortfolioResponse, summary="Vị thế và tiền của tiểu khoản")
def get_portfolio(
    ctx: CustomerContext = Depends(require_registered_customer),
    service: CustomerPortfolioService = Depends(get_customer_portfolio_service),
) -> Dict[str, Any]:
    _require_active(ctx)
    positions, balance = _call_be(lambda: (service.get_positions(ctx), service.get_balance(ctx)))

    position_items = []
    for item in positions.positions:
        data = item.to_llm_dict()
        data.pop("sub_account", None)
        data.pop("cost_method_code", None)
        data["analyzable"] = is_vn_stock_code(item.symbol)
        position_items.append(data)
    balance_data = balance.to_llm_dict()
    balance_data.pop("sub_account", None)

    skipped = list(positions.skipped_zero_price_symbols)
    return {
        "account_no": ctx.account_no,
        "as_of": positions.as_of.isoformat() if positions.as_of else None,
        "balance": balance_data,
        "positions": position_items,
        "skipped_zero_price_symbols": skipped,
        "limitations": ["zero_price_skipped"] if skipped else [],
    }


@router.get("/margin", response_model=MarginResponse, summary="Tình trạng margin của tiểu khoản margin")
def get_margin(
    ctx: CustomerContext = Depends(require_registered_customer),
    service: CustomerPortfolioService = Depends(get_customer_portfolio_service),
) -> Dict[str, Any]:
    _require_active(ctx)
    try:
        margin = _call_be(lambda: service.get_margin(ctx))
    except NotMarginAccountError:
        raise HTTPException(
            status_code=400,
            detail=error_body("not_margin_account", "Tiểu khoản này không phải tiểu khoản margin"),
        ) from None
    data = margin.to_llm_dict()
    data.pop("sub_account", None)
    data["account_no"] = ctx.account_no
    return data


@router.get("/watchlists", response_model=WatchlistsResponse, summary="Watchlist của khách, kèm tóm tắt báo cáo AI")
def list_watchlists(
    request: Request,
    ctx: CustomerContext = Depends(require_registered_customer),
    service: CustomerPortfolioService = Depends(get_customer_portfolio_service),
    analysis: CustomerAnalysisService = Depends(get_customer_analysis_service),
    audit: AiContentAuditService = Depends(get_ai_content_audit_service),
) -> Dict[str, Any]:
    watchlists = _call_be(lambda: service.list_watchlists(ctx))
    summaries: Dict[str, Optional[Dict[str, Any]]] = {}
    limitations = []
    try:
        found = {}
        for item in watchlists:
            for symbol in item.symbols:
                if symbol not in found:
                    found[symbol] = analysis.find_summary(symbol) if is_vn_stock_code(symbol) else None
        delivered = [pair for pair in found.values() if pair is not None]
        # Ghi lưu vết trước khi giao; lỗi ⇒ không giao tóm tắt nào (fail-closed).
        audit.record(
            ctx,
            request_id=request.state.request_id,
            endpoint=ENDPOINT_WATCHLISTS,
            content_type=CONTENT_ANALYSIS_SUMMARY,
            items=delivered,
            disclaimer_version=CUSTOMER_DISCLAIMER_VERSION,
        )
        summaries = {symbol: (pair[0] if pair else None) for symbol, pair in found.items()}
    except Exception as exc:  # noqa: BLE001 - watchlist vẫn trả được khi kho báo cáo / lưu vết lỗi
        logger.warning("[dsa] Không đọc / lưu vết được báo cáo AI cho watchlist: %s", type(exc).__name__)
        summaries = {}
        limitations.append("analysis_unavailable")
    return {
        "user_id": ctx.user_id,
        "watchlists": [
            {
                "watchlist_id": item.watchlist_id,
                "name": item.name,
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
                "symbols": [
                    {
                        "symbol": symbol,
                        "analyzable": is_vn_stock_code(symbol),
                        "latest_analysis": summaries.get(symbol),
                    }
                    for symbol in item.symbols
                ],
            }
            for item in watchlists
        ],
        "disclaimer": disclaimer_payload(),
        "limitations": limitations,
    }


@router.get(
    "/symbols/{symbol}/analysis",
    response_model=SymbolAnalysisResponse,
    summary="Báo cáo AI của một mã, kèm lãi / lỗ của khách nếu đang nắm mã",
)
def get_symbol_analysis(
    request: Request,
    symbol: str = Path(..., description="Mã cổ phiếu, ví dụ HPG"),
    on_date: Optional[date] = Query(default=None, alias="date", description="Xem báo cáo của ngày này (YYYY-MM-DD)"),
    ctx: CustomerContext = Depends(require_registered_customer),
    service: CustomerPortfolioService = Depends(get_customer_portfolio_service),
    analysis: CustomerAnalysisService = Depends(get_customer_analysis_service),
    audit: AiContentAuditService = Depends(get_ai_content_audit_service),
) -> Dict[str, Any]:
    code = symbol.strip().upper()
    if not is_vn_stock_code(code):
        raise HTTPException(
            status_code=400,
            detail=error_body("not_analyzable", "DSA chỉ có báo cáo AI cho mã cổ phiếu"),
        )
    try:
        found = analysis.find_report(code, on_date)
    except Exception as exc:  # noqa: BLE001 - lỗi kho báo cáo → 503, không lộ chi tiết
        logger.warning("[dsa] Không đọc được báo cáo AI: %s", type(exc).__name__)
        raise _analysis_unavailable() from None
    report = found[0] if found else None

    personal = None
    limitations = []
    if ctx.is_active:
        try:
            positions = service.get_positions(ctx)
        except BackofficeError as exc:
            # Báo cáo là dữ liệu chung: vẫn trả, chỉ thiếu phần cá nhân hóa (ghi rõ trong limitations).
            logger.warning("[dsa] Không lấy được vị thế cho phần cá nhân hóa: %s", exc)
            limitations.append("personal_unavailable")
        else:
            held = next((item for item in positions.positions if item.symbol.upper() == code), None)
            stop_loss = (report or {}).get("price_levels", {}).get("stop_loss")
            personal = personal_view(held, stop_loss)
    if found is not None:
        # Ghi lưu vết sau khi dựng xong, trước khi trả; lỗi ⇒ 503, không giao báo cáo (fail-closed).
        try:
            audit.record(
                ctx,
                request_id=request.state.request_id,
                endpoint=ENDPOINT_SYMBOL_ANALYSIS,
                content_type=CONTENT_SYMBOL_REPORT,
                items=[found],
                disclaimer_version=CUSTOMER_DISCLAIMER_VERSION,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("[dsa] Không ghi được lưu vết nội dung AI: %s", type(exc).__name__)
            raise _analysis_unavailable() from None
    return {
        "symbol": code,
        "account_no": ctx.account_no,
        "report": report,
        "personal": personal,
        "disclaimer": disclaimer_payload(),
        "limitations": limitations,
    }


# ------------------------------------------------------------------ nội bộ


def _analysis_unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail=error_body("analysis_unavailable", "Chưa đọc được báo cáo AI, vui lòng thử lại sau"),
    )


def _registration_call(load: Callable[[], Any]) -> Any:
    """Đọc / ghi đăng ký; lỗi DB → 503 (không lộ chi tiết)."""
    try:
        return load()
    except ConsentVersionMismatchError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("[dsa] Lỗi lưu trữ đăng ký: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail=error_body("registration_unavailable", "Chưa xử lý được đăng ký, vui lòng thử lại sau"),
        ) from None


def _require_active(ctx: CustomerContext) -> None:
    if not ctx.is_active:
        raise HTTPException(
            status_code=403,
            detail=error_body("account_inactive", "Tiểu khoản không ở trạng thái hoạt động"),
        )


def _call_be(load: Callable[[], Any]) -> Any:
    """Gọi BE; lỗi → HTTPException (fail-closed, không trả số đoán)."""
    try:
        return load()
    except NotMarginAccountError:
        raise
    except BackofficeInvalidAccountError:
        raise HTTPException(
            status_code=404,
            detail=error_body("margin_unavailable", "Hệ thống lõi chưa có dữ liệu margin cho tiểu khoản này"),
        ) from None
    except BackofficeError as exc:
        # Gồm cả 8003 với service account: lỗi cấu hình phía DSA, không phải lỗi của khách.
        logger.warning("[dsa] Lỗi BE khi lấy dữ liệu khách: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=error_body("backoffice_unavailable", "Chưa lấy được dữ liệu từ hệ thống lõi, vui lòng thử lại sau"),
        ) from None
