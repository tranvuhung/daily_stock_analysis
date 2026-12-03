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

Nội dung AI (watchlist, báo cáo theo mã) luôn kèm ``disclaimer``. Khách xem báo cáo không
kích hoạt phân tích mới, không gọi LLM.
"""

from __future__ import annotations

import logging
import time
from datetime import date
from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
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
from src.services.customer_analysis_service import CustomerAnalysisService, disclaimer_payload, personal_view
from src.services.customer_portfolio_service import CustomerPortfolioService, NotMarginAccountError

logger = logging.getLogger(__name__)
access_logger = logging.getLogger("dsa.customer_access")

_SERVICE_STATE_ATTR = "customer_portfolio_service"
_ANALYSIS_STATE_ATTR = "customer_analysis_service"


class _AccessLogRoute(APIRoute):
    """Ghi log truy cập (định danh đã che, endpoint, HTTP status, thời gian) cho audit."""

    def get_route_handler(self) -> Callable[[Request], Any]:
        handler = super().get_route_handler()

        async def logged(request: Request) -> Response:
            started = time.monotonic()
            status = 500
            try:
                response = await handler(request)
                status = response.status_code
                return response
            except StarletteHTTPException as exc:
                status = exc.status_code
                raise
            finally:
                access_logger.info(
                    "[dsa] %s %s user=%s account=%s status=%d %.0fms",
                    request.method,
                    request.url.path,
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


# ------------------------------------------------------------------ endpoint


@router.get("/accounts", response_model=AccountsResponse, summary="Danh sách tiểu khoản của khách")
def list_accounts(ctx: CustomerContext = Depends(require_customer_context)) -> Dict[str, Any]:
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
    ctx: CustomerContext = Depends(require_customer_context),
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
    ctx: CustomerContext = Depends(require_customer_context),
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
    ctx: CustomerContext = Depends(require_customer_context),
    service: CustomerPortfolioService = Depends(get_customer_portfolio_service),
    analysis: CustomerAnalysisService = Depends(get_customer_analysis_service),
) -> Dict[str, Any]:
    watchlists = _call_be(lambda: service.list_watchlists(ctx))
    summaries: Dict[str, Optional[Dict[str, Any]]] = {}
    limitations = []
    try:
        for item in watchlists:
            for symbol in item.symbols:
                if symbol not in summaries:
                    summaries[symbol] = analysis.latest_summary(symbol) if is_vn_stock_code(symbol) else None
    except Exception as exc:  # noqa: BLE001 - watchlist vẫn trả được khi kho báo cáo lỗi
        logger.warning("[dsa] Không đọc được báo cáo AI cho watchlist: %s", type(exc).__name__)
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
    symbol: str = Path(..., description="Mã cổ phiếu, ví dụ HPG"),
    on_date: Optional[date] = Query(default=None, alias="date", description="Xem báo cáo của ngày này (YYYY-MM-DD)"),
    ctx: CustomerContext = Depends(require_customer_context),
    service: CustomerPortfolioService = Depends(get_customer_portfolio_service),
    analysis: CustomerAnalysisService = Depends(get_customer_analysis_service),
) -> Dict[str, Any]:
    code = symbol.strip().upper()
    if not is_vn_stock_code(code):
        raise HTTPException(
            status_code=400,
            detail=error_body("not_analyzable", "DSA chỉ có báo cáo AI cho mã cổ phiếu"),
        )
    try:
        report = analysis.report(code, on_date)
    except Exception as exc:  # noqa: BLE001 - lỗi kho báo cáo → 503, không lộ chi tiết
        logger.warning("[dsa] Không đọc được báo cáo AI: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail=error_body("analysis_unavailable", "Chưa đọc được báo cáo AI, vui lòng thử lại sau"),
        ) from None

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
    return {
        "symbol": code,
        "account_no": ctx.account_no,
        "report": report,
        "personal": personal,
        "disclaimer": disclaimer_payload(),
        "limitations": limitations,
    }


# ------------------------------------------------------------------ nội bộ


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
