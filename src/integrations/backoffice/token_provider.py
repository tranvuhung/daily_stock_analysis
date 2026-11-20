# -*- coding: utf-8 -*-
"""Cấp và cache token service account (OAuth2 ``client_credentials``).

Service-account token provider with caching and early refresh.

Token BE (đã kiểm chứng 2026-11-18): ``POST /connect/token``, form-urlencoded,
trả ``access_token``, ``token_type=Bearer``, ``expires_in=1800``, ``scope=dsa.read``.

- Token được cache, làm mới trước khi hết hạn ``refresh_margin_seconds`` giây.
- Có khóa để nhiều luồng không cùng xin token một lúc.
- Secret và token không bao giờ được ghi log hay đưa vào thông điệp lỗi.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

import requests

from .errors import BackofficeAuthError

logger = logging.getLogger(__name__)

DEFAULT_REFRESH_MARGIN_SECONDS = 60.0
# Thời hạn dự phòng nếu BE không trả expires_in.
FALLBACK_EXPIRES_IN_SECONDS = 300.0


class ServiceTokenProvider:
    """Lấy token ``client_credentials`` và cache tới gần lúc hết hạn."""

    def __init__(
        self,
        token_url: str,
        client_id: str,
        client_secret: str,
        *,
        session: Optional[requests.Session] = None,
        timeout: float = 10.0,
        refresh_margin_seconds: float = DEFAULT_REFRESH_MARGIN_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not token_url or not client_id or not client_secret:
            raise BackofficeAuthError("Thiếu token_url, client_id hoặc client_secret")
        self._token_url = token_url
        self._client_id = client_id
        self._client_secret = client_secret
        self._session = session or requests.Session()
        self._timeout = timeout
        self._refresh_margin = max(0.0, refresh_margin_seconds)
        self._clock = clock
        self._lock = threading.Lock()
        self._token: Optional[str] = None
        self._refresh_at: float = 0.0

    def __repr__(self) -> str:  # không lộ secret / never expose the secret
        return f"ServiceTokenProvider(token_url={self._token_url!r}, client_id={self._client_id!r})"

    def get_token(self) -> str:
        """Trả token còn hạn; tự xin token mới khi sắp hết hạn."""
        with self._lock:
            if self._token is not None and self._clock() < self._refresh_at:
                return self._token
            return self._fetch_locked()

    def invalidate(self) -> None:
        """Bỏ token đang cache (dùng khi BE trả 401)."""
        with self._lock:
            self._token = None
            self._refresh_at = 0.0

    def _fetch_locked(self) -> str:
        started = self._clock()
        try:
            response = self._session.post(
                self._token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                },
                headers={"Accept": "application/json"},
                timeout=self._timeout,
            )
        except requests.RequestException as exc:
            # Chỉ ghi loại lỗi, không ghi request (có secret trong body).
            raise BackofficeAuthError(
                f"Không kết nối được token endpoint: {type(exc).__name__}",
                endpoint="/connect/token",
            ) from None

        if response.status_code != 200:
            raise BackofficeAuthError(
                "Token endpoint từ chối cấp token",
                endpoint="/connect/token",
                http_status=response.status_code,
            )
        try:
            payload = response.json()
        except ValueError:
            raise BackofficeAuthError(
                "Token endpoint trả về không phải JSON", endpoint="/connect/token"
            ) from None

        token = payload.get("access_token") if isinstance(payload, dict) else None
        if not isinstance(token, str) or not token:
            raise BackofficeAuthError("Response token thiếu access_token", endpoint="/connect/token")

        try:
            expires_in = float(payload.get("expires_in") or FALLBACK_EXPIRES_IN_SECONDS)
        except (TypeError, ValueError):
            expires_in = FALLBACK_EXPIRES_IN_SECONDS
        # Token sống ngắn hơn margin thì làm mới ở nửa vòng đời.
        margin = self._refresh_margin if expires_in > self._refresh_margin * 2 else expires_in / 2
        self._token = token
        self._refresh_at = started + expires_in - margin
        logger.info(
            "[backoffice] Đã lấy token service account (hết hạn sau %.0f giây, scope=%s)",
            expires_in,
            payload.get("scope"),
        )
        return token
