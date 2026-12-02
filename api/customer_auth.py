# -*- coding: utf-8 -*-
"""Dependency FastAPI cho API theo khách (Bước 2b tích hợp Back-office).

FastAPI dependency for per-customer APIs. App/Web gửi:

- ``Authorization: Bearer <token iTrade của khách>``
- ``X-TVSI-User-Id: <UserId 6 số>``
- ``X-TVSI-Account-No: <AccountNo 7 số, hậu tố 1 hoặc 6>``

Định danh đi qua header, không qua URL, để không lọt vào access log.

Ánh xạ lỗi (fail-closed, không bao giờ coi lỗi BE là xác thực thành công):

| Tình huống | HTTP |
|---|---|
| Thiếu / sai token, BE trả 401 ở ``verifyToken`` | 401 + ``WWW-Authenticate: Bearer`` |
| Sai định dạng ``UserId`` / ``AccountNo`` (không gọi BE) | 400 |
| BE từ chối token (``success:false``), tiểu khoản không thuộc khách | 403 |
| Tích hợp chưa cấu hình, lỗi mạng / BE | 503 |

Dùng / Usage::

    @router.get("/customer/portfolio")
    def portfolio(ctx: CustomerContext = Depends(require_customer_context)):
        ...
"""

from __future__ import annotations

import logging
import threading
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request

from api.v1.errors import error_body
from src.integrations.backoffice import (
    BackofficeClient,
    BackofficeCustomerTokenError,
    BackofficeError,
    BackofficeNotConfiguredError,
    BackofficePermissionError,
    BackofficeValidationError,
    CustomerContext,
)
from src.integrations.backoffice.customer_auth import CustomerAuthenticator

logger = logging.getLogger(__name__)

USER_ID_HEADER = "X-TVSI-User-Id"
ACCOUNT_NO_HEADER = "X-TVSI-Account-No"

_STATE_ATTR = "backoffice_customer_authenticator"
_state_lock = threading.Lock()


def get_customer_authenticator(request: Request) -> CustomerAuthenticator:
    """Một ``CustomerAuthenticator`` dùng chung cho cả app (giữ cache giữa các request)."""
    authenticator = getattr(request.app.state, _STATE_ATTR, None)
    if authenticator is not None:
        return authenticator
    with _state_lock:
        authenticator = getattr(request.app.state, _STATE_ATTR, None)
        if authenticator is None:
            try:
                authenticator = CustomerAuthenticator(BackofficeClient.from_config())
            except BackofficeNotConfiguredError:
                raise _unavailable() from None
            setattr(request.app.state, _STATE_ATTR, authenticator)
    return authenticator


def require_customer_context(
    authorization: Optional[str] = Header(default=None),
    user_id: Optional[str] = Header(default=None, alias=USER_ID_HEADER),
    account_no: Optional[str] = Header(default=None, alias=ACCOUNT_NO_HEADER),
    authenticator: CustomerAuthenticator = Depends(get_customer_authenticator),
) -> CustomerContext:
    """Trả ``CustomerContext`` đã xác thực, hoặc ném ``HTTPException`` theo bảng ở đầu module.

    Hàm đồng bộ (gọi BE qua ``requests``): FastAPI chạy nó trong threadpool.
    """
    token = _bearer_token(authorization)
    if token is None:
        raise _unauthorized("Thiếu token của khách")
    try:
        return authenticator.authenticate(user_id or "", account_no or "", token)
    except BackofficeCustomerTokenError:
        raise _unauthorized("Token của khách không hợp lệ hoặc đã hết hạn") from None
    except BackofficeValidationError:
        raise HTTPException(
            status_code=400,
            detail=error_body("invalid_customer", "UserId hoặc AccountNo không đúng định dạng"),
        ) from None
    except BackofficePermissionError:
        raise HTTPException(
            status_code=403,
            detail=error_body("forbidden", "Không có quyền truy cập tiểu khoản này"),
        ) from None
    except BackofficeError as exc:
        logger.warning("[backoffice] Không xác thực được khách do lỗi BE: %s", exc)
        raise _unavailable() from None


def _bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    scheme, _, credentials = authorization.strip().partition(" ")
    if scheme.lower() != "bearer":
        return None
    credentials = credentials.strip()
    return credentials or None


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=error_body("unauthorized", message),
        headers={"WWW-Authenticate": "Bearer"},
    )


def _unavailable() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail=error_body("backoffice_unavailable", "Chưa xác thực được với hệ thống lõi, vui lòng thử lại sau"),
    )
