# -*- coding: utf-8 -*-
"""Hàm tiện ích parse / định dạng dữ liệu của API Back-office.

Parsing and formatting helpers for back-office API values.

API dùng nhiều định dạng thời gian khác nhau (đã kiểm chứng 2026-11-18):

- ``asOf``: ISO 8601 có múi giờ, phần lẻ giây 7 chữ số
  (``2026-11-18T14:48:28.6693091+07:00``)
- ``openedDate``: ``yyyy-MM-dd``
- Ngày trong quyền (``xDate``, ``closedDate``): ``dd/MM/yyyy``
- Tham số truy vấn ``FromDate``/``ToDate``: ``dd/MM/yyyy``, tối đa 365 ngày
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Optional

from .errors import BackofficeValidationError

VN_TZ = timezone(timedelta(hours=7))
QUERY_DATE_FORMAT = "%d/%m/%Y"
MAX_DATE_RANGE_DAYS = 365

_USER_ID_RE = re.compile(r"^\d{6}$")
_ACCOUNT_NO_RE = re.compile(r"^\d{7}$")
# Quy tắc tài khoản TVSI: AccountNo = UserId (6 số) + 1 hậu tố.
# Chỉ có 2 hậu tố: 1 = tài khoản thường (tiền mặt), 6 = tài khoản margin.
# TVSI account rule: AccountNo = UserId + one suffix digit, only 1 (cash) or 6 (margin).
ACCOUNT_SUFFIX_NORMAL = "1"
ACCOUNT_SUFFIX_MARGIN = "6"
ACCOUNT_SUFFIXES = frozenset({ACCOUNT_SUFFIX_NORMAL, ACCOUNT_SUFFIX_MARGIN})
_FRACTION_RE = re.compile(r"(\.\d{6})\d+")


def to_decimal(value: Any) -> Optional[Decimal]:
    """Chuyển giá trị số của API sang ``Decimal``; rỗng / sai kiểu → ``None``."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # float đi qua str để tránh sai số nhị phân (0.1 → 0.1, không phải 0.1000000000000000055...)
        return Decimal(str(value))
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return Decimal(text)
        except InvalidOperation:
            return None
    return None


def to_int(value: Any) -> Optional[int]:
    """Chuyển mã số (custType, accountType, status...) sang ``int``."""
    number = to_decimal(value)
    if number is None or number != number.to_integral_value():
        return None
    return int(number)


def to_text(value: Any) -> Optional[str]:
    """Chuỗi đã strip; rỗng → ``None``."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def parse_datetime(value: Any) -> Optional[datetime]:
    """Parse thời gian ISO 8601; thiếu múi giờ thì coi là giờ Việt Nam (+07:00)."""
    text = to_text(value)
    if text is None:
        return None
    text = _FRACTION_RE.sub(r"\1", text)
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        parsed_date = parse_date(text)
        if parsed_date is None:
            return None
        parsed = datetime(parsed_date.year, parsed_date.month, parsed_date.day)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=VN_TZ)
    return parsed


def parse_date(value: Any) -> Optional[date]:
    """Parse ngày dạng ``yyyy-MM-dd``, ``dd/MM/yyyy`` hoặc ISO datetime."""
    text = to_text(value)
    if text is None:
        return None
    for fmt in ("%Y-%m-%d", QUERY_DATE_FORMAT):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    if "T" in text:
        try:
            return datetime.fromisoformat(_FRACTION_RE.sub(r"\1", text.replace("Z", "+00:00"))).date()
        except ValueError:
            return None
    return None


def format_query_date(value: date) -> str:
    """Định dạng ngày cho tham số truy vấn BE (``dd/MM/yyyy``)."""
    return value.strftime(QUERY_DATE_FORMAT)


def validate_date_range(from_date: date, to_date: date) -> None:
    """Kiểm tra khoảng ngày trước khi gọi BE (BE trả E996 nếu > 365 ngày)."""
    if from_date > to_date:
        raise BackofficeValidationError("from_date phải nhỏ hơn hoặc bằng to_date")
    if (to_date - from_date).days > MAX_DATE_RANGE_DAYS:
        raise BackofficeValidationError(
            f"Khoảng ngày tối đa {MAX_DATE_RANGE_DAYS} ngày; hãy chia nhỏ khoảng truy vấn"
        )


def validate_user_id(user_id: str) -> str:
    """UserId là mã khách 6 chữ số (ví dụ ``000001``)."""
    text = (user_id or "").strip()
    if not _USER_ID_RE.match(text):
        raise BackofficeValidationError("UserId phải gồm đúng 6 chữ số")
    return text


def validate_account_no(user_id: str, account_no: str) -> str:
    """AccountNo = UserId + 1 chữ số hậu tố, chỉ là 1 (thường) hoặc 6 (margin)."""
    text = (account_no or "").strip()
    if not _ACCOUNT_NO_RE.match(text) or not text.startswith(user_id):
        raise BackofficeValidationError("AccountNo phải gồm 7 chữ số và bắt đầu bằng UserId")
    if text[-1] not in ACCOUNT_SUFFIXES:
        raise BackofficeValidationError("AccountNo chỉ kết thúc bằng 1 (thường) hoặc 6 (margin)")
    return text


def mask_identifier(value: Optional[str]) -> str:
    """Che mã khách / tiểu khoản khi ghi log: ``0000011`` → ``00***11``."""
    text = (value or "").strip()
    if len(text) <= 4:
        return "***"
    return f"{text[:2]}***{text[-2:]}"


def pick(raw: Mapping[str, Any], *names: str) -> Any:
    """Lấy giá trị của tên trường đầu tiên có mặt (hỗ trợ BE đổi tên trường)."""
    for name in names:
        if name in raw and raw[name] is not None:
            return raw[name]
    return None


def has_any(raw: Mapping[str, Any], *names: str) -> bool:
    """Có ít nhất một tên trường xuất hiện (giá trị khác ``None``)."""
    return any(name in raw and raw[name] is not None for name in names)
