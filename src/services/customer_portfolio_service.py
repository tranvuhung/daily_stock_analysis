# -*- coding: utf-8 -*-
"""Dữ liệu theo khách cho API ``/dsa/v1/*``: gọi BE trực tiếp, cache ngắn theo tiểu khoản.

Per-customer data for the ``/dsa/v1/*`` API: live back-office calls with a short
per-sub-account cache (quyết định D1 = A, kế hoạch ``ke-hoach-api-web-theo-khach.md``).

- Chỉ nhận ``CustomerContext`` đã xác thực (token khách + tiểu khoản thuộc khách),
  không nhận cặp chuỗi ``user_id`` / ``account_no`` thô.
- Cache kết quả thành công 30 giây: vị thế / tiền / margin theo ``AccountNo``,
  watchlist theo ``UserId``. Không cache lỗi. Lỗi BE ném nguyên loại để API tự ánh xạ.
- Số liệu giữ nguyên của core, không tính lại.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Any, Callable, List, Tuple

from src.integrations.backoffice import BackofficeClient, BackofficeValidationError, CustomerContext
from src.schemas.backoffice import (
    BackofficeBalance,
    BackofficeMargin,
    BackofficePositions,
    BackofficeWatchlist,
)

DEFAULT_DATA_CACHE_TTL_SECONDS = 30.0
DEFAULT_DATA_CACHE_MAX_ENTRIES = 10_000


class NotMarginAccountError(BackofficeValidationError):
    """Gọi margin với tiểu khoản không phải margin (không gọi BE)."""


class CustomerPortfolioService:
    """Đọc vị thế, tiền, margin, watchlist của khách đã xác thực."""

    def __init__(
        self,
        client: BackofficeClient,
        *,
        cache_ttl_seconds: float = DEFAULT_DATA_CACHE_TTL_SECONDS,
        cache_max_entries: int = DEFAULT_DATA_CACHE_MAX_ENTRIES,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._ttl = max(0.0, cache_ttl_seconds)
        self._max_entries = max(1, cache_max_entries)
        self._clock = clock
        self._lock = threading.Lock()
        # (loại dữ liệu, khóa) -> (hết hạn lúc, giá trị)
        self._cache: "OrderedDict[Tuple[str, str], Tuple[float, Any]]" = OrderedDict()

    def get_positions(self, ctx: CustomerContext) -> BackofficePositions:
        return self._cached(("positions", ctx.account_no),
                            lambda: self._client.get_positions(ctx.user_id, ctx.account_no))

    def get_balance(self, ctx: CustomerContext) -> BackofficeBalance:
        return self._cached(("balance", ctx.account_no),
                            lambda: self._client.get_balance(ctx.user_id, ctx.account_no))

    def get_margin(self, ctx: CustomerContext) -> BackofficeMargin:
        """Margin của tiểu khoản margin; tiểu khoản thường → ``NotMarginAccountError`` (không gọi BE).

        Phân loại theo ``accountType`` của ``GetAccountList``, không đoán theo hậu tố.
        """
        if ctx.sub_account.sub_account_type != "margin":
            raise NotMarginAccountError("Tiểu khoản không phải tiểu khoản margin")
        return self._cached(("margin", ctx.account_no),
                            lambda: self._client.get_margin(ctx.user_id, ctx.account_no))

    def list_watchlists(self, ctx: CustomerContext) -> List[BackofficeWatchlist]:
        # Watchlist gắn theo UserId: tiểu khoản nào của khách cũng dùng chung một bản cache.
        return self._cached(("watchlists", ctx.user_id),
                            lambda: self._client.list_watchlists(ctx.user_id, ctx.account_no))

    def invalidate(self) -> None:
        """Xóa toàn bộ cache dữ liệu."""
        with self._lock:
            self._cache.clear()

    # ------------------------------------------------------------ nội bộ

    def _cached(self, key: Tuple[str, str], load: Callable[[], Any]) -> Any:
        with self._lock:
            entry = self._cache.get(key)
            if entry is not None:
                if self._clock() < entry[0]:
                    self._cache.move_to_end(key)
                    return entry[1]
                del self._cache[key]
        # Gọi BE ngoài khóa để request của khách khác không phải chờ (Balance ~8 giây).
        value = load()
        if self._ttl > 0:
            with self._lock:
                self._cache[key] = (self._clock() + self._ttl, value)
                self._cache.move_to_end(key)
                while len(self._cache) > self._max_entries:
                    self._cache.popitem(last=False)
        return value
