# -*- coding: utf-8 -*-
"""Xác thực khách cho API theo khách: ``verifyToken`` rồi đối chiếu tiểu khoản.

Customer authentication for per-customer APIs: verify the customer's iTrade token
with the back office, then confirm the ``AccountNo`` belongs to the ``UserId``.

Quy ước (kế hoạch ``ke-hoach-tich-hop-backoffice-p0.md``, Bước 2b):

1. Kiểm định dạng ``UserId`` / ``AccountNo`` trước, sai thì không gọi BE.
2. Gọi ``GET /connect/verifyToken`` bằng chính token của khách. DSA không tự
   giải mã hay kiểm chữ ký JWT; chỉ tin ``success`` của BE.
3. Đối chiếu ``AccountNo`` với ``GetAccountList`` qua ``CustomerContextResolver``.

Cache kết quả xác thực thành công trong thời gian ngắn (mặc định 60 giây, không
vượt hạn token). Khóa cache là SHA-256 của token + ``UserId`` + ``AccountNo``;
không lưu token thô. Không cache lỗi. Lỗi mạng / BE luôn ném lên (fail-closed).
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from datetime import datetime
from typing import Callable, Optional

from .client import BackofficeClient
from .customer_context import CustomerContext, CustomerContextResolver
from .errors import BackofficeCustomerTokenError
from .parsing import mask_identifier, validate_account_no, validate_user_id

logger = logging.getLogger(__name__)

DEFAULT_VERIFY_CACHE_TTL_SECONDS = 60.0
DEFAULT_VERIFY_CACHE_MAX_ENTRIES = 10_000


class CustomerAuthenticator:
    """Đổi (``UserId``, ``AccountNo``, token iTrade) thành ``CustomerContext`` đã xác minh."""

    def __init__(
        self,
        client: BackofficeClient,
        resolver: Optional[CustomerContextResolver] = None,
        *,
        cache_ttl_seconds: float = DEFAULT_VERIFY_CACHE_TTL_SECONDS,
        cache_max_entries: int = DEFAULT_VERIFY_CACHE_MAX_ENTRIES,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
    ) -> None:
        self._client = client
        self._resolver = resolver or CustomerContextResolver(client)
        self._ttl = max(0.0, cache_ttl_seconds)
        self._max_entries = max(1, cache_max_entries)
        self._clock = clock
        self._wall_clock = wall_clock
        self._lock = threading.Lock()
        # băm(token, UserId, AccountNo) -> hết hạn lúc (theo clock)
        self._verified: "OrderedDict[str, float]" = OrderedDict()

    def authenticate(
        self,
        user_id: str,
        account_no: str,
        customer_token: Optional[str],
        *,
        require_active: bool = False,
    ) -> CustomerContext:
        """Xác thực token rồi trả ``CustomerContext``.

        Raises:
            BackofficeValidationError: sai định dạng (không gọi BE).
            BackofficeCustomerTokenError: thiếu token (không gọi BE) hoặc BE trả 401.
            BackofficePermissionError: BE từ chối token, hoặc tiểu khoản không thuộc khách.
            BackofficeError: lỗi mạng / BE khác.
        """
        user_id = validate_user_id(user_id)
        account_no = validate_account_no(user_id, account_no)
        token = (customer_token or "").strip()
        if not token:
            raise BackofficeCustomerTokenError("Thiếu token của khách")

        key = _cache_key(token, user_id, account_no)
        if not self._is_cached(key):
            verification = self._client.verify_customer_token(user_id, account_no, token)
            self._remember(key, self._ttl_for(token, verification.expires_at))
            logger.debug("[backoffice] verifyToken OK cho tiểu khoản %s", mask_identifier(account_no))

        return self._resolver.resolve(user_id, account_no, require_active=require_active)

    def invalidate(self) -> None:
        """Xóa toàn bộ cache xác thực."""
        with self._lock:
            self._verified.clear()

    # ------------------------------------------------------------ nội bộ

    def _ttl_for(self, token: str, expires_at: Optional[datetime]) -> float:
        """TTL cache = min(TTL mặc định, thời gian còn lại của token)."""
        ttl = self._ttl
        if expires_at is not None:
            remaining = expires_at.timestamp() - self._wall_clock()
        else:
            # BE chưa trả hạn token: đọc ``exp`` của JWT chỉ để tính hạn, không để tin danh tính.
            exp = _unverified_jwt_exp(token)
            remaining = None if exp is None else exp - self._wall_clock()
        if remaining is not None:
            ttl = min(ttl, remaining)
        return ttl

    def _is_cached(self, key: str) -> bool:
        with self._lock:
            expires_at = self._verified.get(key)
            if expires_at is None:
                return False
            if self._clock() >= expires_at:
                del self._verified[key]
                return False
            self._verified.move_to_end(key)
            return True

    def _remember(self, key: str, ttl: float) -> None:
        if ttl <= 0:
            return
        with self._lock:
            self._verified[key] = self._clock() + ttl
            self._verified.move_to_end(key)
            while len(self._verified) > self._max_entries:
                self._verified.popitem(last=False)


def _cache_key(token: str, user_id: str, account_no: str) -> str:
    digest = hashlib.sha256()
    for part in (token, user_id, account_no):
        digest.update(part.encode("utf-8"))
        digest.update(b"\x00")
    return digest.hexdigest()


def _unverified_jwt_exp(token: str) -> Optional[float]:
    """Đọc claim ``exp`` của JWT mà không kiểm chữ ký; lỗi → ``None``."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        segment = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(segment.encode("ascii")))
    except (ValueError, UnicodeError):
        return None
    exp = claims.get("exp") if isinstance(claims, dict) else None
    if isinstance(exp, bool) or not isinstance(exp, (int, float)):
        return None
    return float(exp)
