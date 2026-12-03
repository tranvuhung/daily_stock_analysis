# -*- coding: utf-8 -*-
"""Tích hợp API Core Back-office TVSI (chỉ đọc).

TVSI core back-office API integration (read-only).

Bật khi đủ ``BACKOFFICE_BASE_URL``, ``BACKOFFICE_CLIENT_ID``,
``BACKOFFICE_CLIENT_SECRET``; thiếu thì tích hợp tắt và không ảnh hưởng luồng
hiện tại. Chi tiết: ``docs/tvsi-integration/backoffice-integration.md``.
"""

from .client import BackofficeClient, BackofficeSettings, Endpoint, is_backoffice_configured
from .customer_auth import CustomerAuthenticator
from .customer_context import CustomerContext, CustomerContextResolver
from .errors import (
    BackofficeAuthError,
    BackofficeBusinessError,
    BackofficeCustomerTokenError,
    BackofficeError,
    BackofficeInvalidAccountError,
    BackofficeNotConfiguredError,
    BackofficePermissionError,
    BackofficeRateLimitError,
    BackofficeSchemaError,
    BackofficeUpstreamError,
    BackofficeValidationError,
)
from .token_provider import ServiceTokenProvider

__all__ = [
    "BackofficeAuthError",
    "BackofficeBusinessError",
    "BackofficeClient",
    "BackofficeCustomerTokenError",
    "BackofficeError",
    "BackofficeInvalidAccountError",
    "BackofficeNotConfiguredError",
    "BackofficePermissionError",
    "BackofficeRateLimitError",
    "BackofficeSchemaError",
    "BackofficeSettings",
    "BackofficeUpstreamError",
    "BackofficeValidationError",
    "CustomerAuthenticator",
    "CustomerContext",
    "CustomerContextResolver",
    "Endpoint",
    "ServiceTokenProvider",
    "is_backoffice_configured",
]
