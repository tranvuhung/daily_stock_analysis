# -*- coding: utf-8 -*-
"""Lớp ngữ cảnh khách: xác minh ``AccountNo`` thuộc ``UserId`` trước khi gọi BE.

Customer context layer: verify that an ``AccountNo`` belongs to a ``UserId``
before any per-account back-office call.

Quy ước (kế hoạch ``ke-hoach-tich-hop-backoffice-p0.md``, Bước 2):

- DSA nhận ``UserId`` và ``AccountNo`` từ ngữ cảnh App/Web; DSA không xử lý JWT.
- ``AccountNo`` chỉ hợp lệ khi nằm trong danh sách ``GetAccountList`` của
  ``UserId``. Danh sách được cache ngắn hạn theo ``UserId`` (watchlist và tiểu
  khoản đều gắn theo khách).
- Code nghiệp vụ nhận ``CustomerContext`` đã xác minh, không nhận cặp chuỗi
  ``user_id`` / ``account_no`` thô. LLM và tool chat không bao giờ được tự
  truyền ``AccountNo``: tool lấy ``CustomerContext`` từ phía server.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from .client import BackofficeClient
from .errors import BackofficePermissionError
from .parsing import mask_identifier, validate_account_no, validate_user_id
from src.schemas.backoffice import BackofficeSubAccount

logger = logging.getLogger(__name__)

DEFAULT_CACHE_TTL_SECONDS = 300.0
DEFAULT_CACHE_MAX_ENTRIES = 10_000

# Khóa riêng để chỉ resolver tạo được CustomerContext.
# Private sentinel so that only the resolver can build a CustomerContext.
_RESOLVER_TOKEN = object()


@dataclass(frozen=True)
class CustomerContext:
    """Khách và tiểu khoản đã được xác minh với BE.

    Verified customer and sub-account. Chỉ tạo qua ``CustomerContextResolver``.
    """

    user_id: str
    account_no: str
    sub_account: BackofficeSubAccount = field(repr=False)
    # Toàn bộ tiểu khoản của khách (dùng cho Tính năng 1: gộp vị thế các tiểu khoản).
    sub_accounts: Tuple[BackofficeSubAccount, ...] = field(repr=False)
    _token: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self._token is not _RESOLVER_TOKEN:
            raise TypeError("CustomerContext chỉ được tạo qua CustomerContextResolver")

    def __repr__(self) -> str:  # che định danh khi lỡ in ra log
        return (
            f"CustomerContext(user_id={mask_identifier(self.user_id)!r}, "
            f"account_no={mask_identifier(self.account_no)!r})"
        )

    @property
    def is_active(self) -> bool:
        return self.sub_account.is_active

    @property
    def active_sub_accounts(self) -> Tuple[BackofficeSubAccount, ...]:
        return tuple(item for item in self.sub_accounts if item.is_active)


class CustomerContextResolver:
    """Xác minh cặp ``UserId`` / ``AccountNo`` và cache danh sách tiểu khoản.

    Không cache kết quả lỗi: lỗi BE hoặc tiểu khoản lạ luôn được hỏi lại lần sau.
    """

    def __init__(
        self,
        client: BackofficeClient,
        *,
        cache_ttl_seconds: float = DEFAULT_CACHE_TTL_SECONDS,
        cache_max_entries: int = DEFAULT_CACHE_MAX_ENTRIES,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._ttl = max(0.0, cache_ttl_seconds)
        self._max_entries = max(1, cache_max_entries)
        self._clock = clock
        self._lock = threading.Lock()
        # user_id -> (hết hạn lúc, danh sách tiểu khoản)
        self._cache: "OrderedDict[str, Tuple[float, Tuple[BackofficeSubAccount, ...]]]" = OrderedDict()

    def resolve(self, user_id: str, account_no: str, *, require_active: bool = False) -> CustomerContext:
        """Trả ``CustomerContext`` nếu ``account_no`` thuộc ``user_id``.

        Raises:
            BackofficeValidationError: sai định dạng (không gọi BE).
            BackofficePermissionError: tiểu khoản không thuộc khách, hoặc không
                hoạt động khi ``require_active=True``.
            BackofficeError: lỗi khác từ BE (giữ nguyên loại của client).
        """
        user_id = validate_user_id(user_id)
        account_no = validate_account_no(user_id, account_no)

        sub_accounts = self._cached(user_id)
        if sub_accounts is None:
            sub_accounts = self._fetch(user_id, account_no)
        elif _find(sub_accounts, account_no) is None and sub_accounts:
            # Tiểu khoản chưa có trong cache (có thể vừa mở): hỏi lại BE bằng một
            # tiểu khoản đã xác minh, không gửi AccountNo lạ (BE trả 8006 khó hiểu).
            # Refresh using a verified sub-account instead of the unknown one.
            sub_accounts = self._fetch(user_id, sub_accounts[0].sub_account)

        matched = _find(sub_accounts, account_no)
        if matched is None or matched.customer_code != user_id:
            logger.warning(
                "[backoffice] Từ chối: tiểu khoản %s không thuộc khách %s",
                mask_identifier(account_no),
                mask_identifier(user_id),
            )
            raise BackofficePermissionError("AccountNo không thuộc UserId")
        if require_active and not matched.is_active:
            raise BackofficePermissionError("Tiểu khoản không ở trạng thái hoạt động")

        return CustomerContext(
            user_id=user_id,
            account_no=account_no,
            sub_account=matched,
            sub_accounts=sub_accounts,
            _token=_RESOLVER_TOKEN,
        )

    def invalidate(self, user_id: Optional[str] = None) -> None:
        """Xóa cache của một khách, hoặc toàn bộ khi ``user_id`` là ``None``."""
        with self._lock:
            if user_id is None:
                self._cache.clear()
            else:
                self._cache.pop(user_id.strip(), None)

    def _cached(self, user_id: str) -> Optional[Tuple[BackofficeSubAccount, ...]]:
        with self._lock:
            entry = self._cache.get(user_id)
            if entry is None:
                return None
            expires_at, sub_accounts = entry
            if self._clock() >= expires_at:
                del self._cache[user_id]
                return None
            self._cache.move_to_end(user_id)
            return sub_accounts

    def _fetch(self, user_id: str, account_no: str) -> Tuple[BackofficeSubAccount, ...]:
        # BE yêu cầu AccountNo ngay cả khi lấy danh sách; lỗi BE (8003...) đi thẳng lên.
        fetched: List[BackofficeSubAccount] = self._client.list_sub_accounts(user_id, account_no)
        # Chỉ giữ tiểu khoản đúng của khách, phòng BE trả lẫn dữ liệu.
        sub_accounts = tuple(item for item in fetched if item.customer_code == user_id)
        if self._ttl > 0:
            with self._lock:
                self._cache[user_id] = (self._clock() + self._ttl, sub_accounts)
                self._cache.move_to_end(user_id)
                while len(self._cache) > self._max_entries:
                    self._cache.popitem(last=False)
        return sub_accounts


def _find(sub_accounts: Tuple[BackofficeSubAccount, ...], account_no: str) -> Optional[BackofficeSubAccount]:
    for item in sub_accounts:
        if item.sub_account == account_no:
            return item
    return None
