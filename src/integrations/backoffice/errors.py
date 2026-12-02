# -*- coding: utf-8 -*-
"""Exception của client Core Back-office.

Back-office client exceptions.

API BE trả HTTP 200 kể cả khi lỗi nghiệp vụ, kèm ``{"success": false,
"errorCode": "..."}``. Client đổi mã lỗi sang các exception dưới đây để nơi gọi
xử lý theo loại, không phải so chuỗi mã lỗi.

Mã lỗi đã gặp khi test (2026-11-18):

- ``000``: thành công
- ``8003``: không có quyền truy cập tài nguyên
- ``8006``: chưa rõ nghĩa (gặp với tiểu khoản margin trước khi BE sửa)
- ``E996``: tham số sai (sai định dạng ngày, khoảng ngày > 365 ngày)
- ``E991``: số tài khoản không hợp lệ cho API margin (tiểu khoản thường, margin
  không hoạt động, hoặc BE chưa có dữ liệu margin)
- ``E999``: lỗi hệ thống phía BE
"""

from __future__ import annotations

from typing import Optional

SUCCESS_CODE = "000"
PERMISSION_DENIED_CODE = "8003"
INVALID_PARAMETER_CODE = "E996"
INVALID_ACCOUNT_CODE = "E991"
SYSTEM_ERROR_CODE = "E999"


class BackofficeError(Exception):
    """Lỗi gốc của tích hợp back-office.

    Base error. ``retryable`` cho biết lỗi có thể hết khi gọi lại.
    """

    retryable: bool = False

    def __init__(
        self,
        message: str,
        *,
        endpoint: Optional[str] = None,
        error_code: Optional[str] = None,
        http_status: Optional[int] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.endpoint = endpoint
        self.error_code = error_code
        self.http_status = http_status
        self.correlation_id = correlation_id

    def __str__(self) -> str:
        parts = [self.message]
        if self.endpoint:
            parts.append(f"endpoint={self.endpoint}")
        if self.error_code:
            parts.append(f"error_code={self.error_code}")
        if self.http_status is not None:
            parts.append(f"http_status={self.http_status}")
        if self.correlation_id:
            parts.append(f"correlation_id={self.correlation_id}")
        return " | ".join(parts)


class BackofficeNotConfiguredError(BackofficeError):
    """Thiếu cấu hình BACKOFFICE_* nên tích hợp đang tắt."""


class BackofficeAuthError(BackofficeError):
    """Không lấy được token service account, hoặc BE từ chối token (HTTP 401)."""


class BackofficeCustomerTokenError(BackofficeError):
    """Token iTrade của khách bị BE từ chối ở ``verifyToken`` (HTTP 401: thiếu, sai, hết hạn).

    Khác ``BackofficeAuthError`` (token service account của DSA): API theo khách trả 401.
    """


class BackofficePermissionError(BackofficeError):
    """BE từ chối quyền với khách / tiểu khoản (mã 8003)."""


class BackofficeValidationError(BackofficeError):
    """Tham số không hợp lệ: DSA tự kiểm tra trước khi gọi, hoặc BE trả E996."""


class BackofficeUpstreamError(BackofficeError):
    """Lỗi hệ thống / mạng phía BE (E999, HTTP 5xx, timeout); có thể thử lại."""

    retryable = True


class BackofficeRateLimitError(BackofficeError):
    """BE trả HTTP 429."""


class BackofficeInvalidAccountError(BackofficeError):
    """BE trả E991 "Số tài khoản không hợp lệ" (API margin): tiểu khoản không có dữ liệu margin."""


class BackofficeBusinessError(BackofficeError):
    """Mã lỗi nghiệp vụ chưa được phân loại (ví dụ 8006)."""


class BackofficeSchemaError(BackofficeError):
    """Response không đúng cấu trúc mong đợi (không phải JSON, thiếu trường bắt buộc)."""


def error_for_code(
    error_code: Optional[str],
    message: str,
    **context: object,
) -> BackofficeError:
    """Ánh xạ ``errorCode`` của BE sang exception tương ứng.

    Map a BE ``errorCode`` to the matching exception class.
    """
    code = (error_code or "").strip()
    if code == PERMISSION_DENIED_CODE:
        cls = BackofficePermissionError
    elif code == INVALID_PARAMETER_CODE:
        cls = BackofficeValidationError
    elif code == SYSTEM_ERROR_CODE:
        cls = BackofficeUpstreamError
    elif code == INVALID_ACCOUNT_CODE:
        cls = BackofficeInvalidAccountError
    else:
        cls = BackofficeBusinessError
    return cls(message, error_code=code or None, **context)  # type: ignore[arg-type]
