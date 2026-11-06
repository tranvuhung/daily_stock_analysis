# -*- coding: utf-8 -*-
"""Cờ bật/tắt chủ động cho từng nguồn dữ liệu Việt Nam.

Một chỗ duy nhất đọc các biến ``*_ENABLED`` của nguồn dữ liệu, để mọi fetcher và
``DataFetcherManager`` hiểu giá trị cờ giống nhau. Cờ được đọc lúc khởi tạo manager;
đổi cờ cần khởi động lại tiến trình.

Single place that parses the per-source ``*_ENABLED`` flags so every fetcher and the
manager interpret them the same way. Flags are read when the manager is built.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})
_FALSE_VALUES = frozenset({"0", "false", "no", "off"})

# Cờ của từng nguồn và giá trị mặc định (giữ đúng hành vi trước khi có cờ).
# Per-source flags and their defaults (defaults keep the pre-flag behaviour).
SOURCE_FLAG_DEFAULTS = {
    "FIINTRADE_ENABLED": True,  # vẫn cần FIINTRADE_ORIGIN mới chạy
    "VCI_ENABLED": True,
    "VCI_FINANCIALS_ENABLED": True,
    "SSI_ENABLED": True,
    "VNSTOCK_ENABLED": False,
    "FIREANT_ENABLED": False,
    "YFINANCE_ENABLED": True,
}

# Giá trị lạ chỉ cảnh báo một lần cho mỗi biến / Warn once per unparsable variable
_warned: set = set()


def is_source_enabled(env_name: str, default: bool | None = None) -> bool:
    """Đọc cờ bật/tắt của một nguồn.

    Nhận ``true/false/1/0/yes/no/on/off`` (không phân biệt hoa thường). Không đặt
    hoặc để trống thì dùng mặc định; giá trị lạ thì dùng mặc định và cảnh báo.

    Args:
        env_name: Tên biến môi trường, ví dụ ``VCI_ENABLED``.
        default: Mặc định khi không đặt; bỏ trống thì lấy từ ``SOURCE_FLAG_DEFAULTS``.
    """

    fallback = SOURCE_FLAG_DEFAULTS.get(env_name, False) if default is None else default
    raw = os.getenv(env_name)
    if raw is None:
        return fallback
    value = raw.strip().lower()
    if not value:
        return fallback
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    if env_name not in _warned:
        _warned.add(env_name)
        logger.warning(
            "[Cờ nguồn] %s=%r không hợp lệ (dùng true/false), lấy mặc định %s",
            env_name,
            raw,
            "true" if fallback else "false",
        )
    return fallback
