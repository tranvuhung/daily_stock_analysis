# -*- coding: utf-8 -*-
"""Lớp ngữ cảnh khách: ``AccountNo`` không thuộc ``UserId`` bị từ chối.

Customer context layer tests. Client thật chạy trên session HTTP giả, nên kiểm
tra được cả việc "không gọi BE" lẫn đường lỗi của client.
Real client over a fake HTTP session, so "no BE call" is asserted at the wire.
"""

from __future__ import annotations

import json
import logging
from typing import List

import pytest

from src.integrations.backoffice import (
    BackofficeBusinessError,
    BackofficePermissionError,
    BackofficeValidationError,
    CustomerContext,
    CustomerContextResolver,
)
from tests.test_backoffice_client import FakeResponse, FakeSession, fixture_text, make_client, ok

ACCOUNT_LIST = "/Account/GetAccountList"
POSITIONS = "/Account/Positions"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def session() -> FakeSession:
    s = FakeSession()
    s.add("/connect/token", FakeResponse(200, fixture_text("token.json")))
    s.add(ACCOUNT_LIST, ok("account_list.json"))
    return s


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def make_resolver(session: FakeSession, clock: FakeClock, **kwargs) -> CustomerContextResolver:
    sleeps: List[float] = []
    return CustomerContextResolver(make_client(session, sleeps), clock=clock, **kwargs)


def test_resolve_valid_account_returns_context(session, clock):
    ctx = make_resolver(session, clock).resolve("000001", "0000011")
    assert (ctx.user_id, ctx.account_no) == ("000001", "0000011")
    assert ctx.sub_account.sub_account_type == "normal" and ctx.is_active
    assert [a.sub_account for a in ctx.sub_accounts] == ["0000011", "0000016"]
    assert [a.sub_account for a in ctx.active_sub_accounts] == ["0000011"]
    call = session.get_calls(ACCOUNT_LIST)[0]
    assert call["params"] == {"UserId": "000001", "AccountNo": "0000011"}


@pytest.mark.parametrize("user_id, account_no", [
    ("000001", "0000026"),   # AccountNo của khách khác (không bắt đầu bằng UserId)
    ("000001", "00000111"),  # quá dài
    ("000001", "0000019"),   # hậu tố không phải 1 / 6
    ("000001", "0000010"),
    ("00001", "0000011"),    # UserId thiếu chữ số
    ("000001", ""),
])
def test_bad_or_foreign_account_rejected_before_calling_be(session, clock, user_id, account_no):
    resolver = make_resolver(session, clock)
    with pytest.raises(BackofficeValidationError):
        resolver.resolve(user_id, account_no)
    assert session.calls == []  # không xin token, không gọi API nào


def only_normal_account_list() -> FakeResponse:
    """Khách chỉ có tiểu khoản thường 0000011, không có margin 0000016."""
    body = json.loads(fixture_text("account_list.json"))
    body["data"] = [item for item in body["data"] if item["accountNo"] == "0000011"]
    return FakeResponse(200, json.dumps(body, ensure_ascii=False))


def test_missing_sub_account_rejected_from_cache_without_new_positions_call(session, clock):
    session.routes[ACCOUNT_LIST] = [only_normal_account_list()]
    resolver = make_resolver(session, clock)
    resolver.resolve("000001", "0000011")
    with pytest.raises(BackofficePermissionError, match="không thuộc"):
        resolver.resolve("000001", "0000016")
    # Tiểu khoản lạ: hỏi lại GetAccountList một lần bằng tiểu khoản đã xác minh,
    # không gửi AccountNo lạ lên BE và không gọi API dữ liệu nào.
    calls = session.get_calls(ACCOUNT_LIST)
    assert len(calls) == 2 and calls[1]["params"]["AccountNo"] == "0000011"
    assert all(c["params"]["AccountNo"] != "0000016" for c in session.calls if c.get("params"))
    assert session.get_calls(POSITIONS) == []


def test_be_returning_other_customers_account_is_rejected(session, clock):
    # BE trả lẫn tiểu khoản của khách khác: resolver không tin dữ liệu lệch UserId.
    body = fixture_text("account_list.json").replace('"custCode":"000001"', '"custCode":"000002"', 1)
    session.routes[ACCOUNT_LIST] = [FakeResponse(200, body)]
    with pytest.raises(BackofficePermissionError):
        make_resolver(session, clock).resolve("000001", "0000011")


def test_require_active_rejects_inactive_sub_account(session, clock):
    resolver = make_resolver(session, clock)
    assert resolver.resolve("000001", "0000016").is_active is False
    with pytest.raises(BackofficePermissionError, match="hoạt động"):
        resolver.resolve("000001", "0000016", require_active=True)


def test_cache_hit_then_expiry(session, clock):
    resolver = make_resolver(session, clock, cache_ttl_seconds=60)
    resolver.resolve("000001", "0000011")
    resolver.resolve("000001", "0000016")  # cùng khách: dùng cache
    assert len(session.get_calls(ACCOUNT_LIST)) == 1
    clock.now += 61
    resolver.resolve("000001", "0000011")
    assert len(session.get_calls(ACCOUNT_LIST)) == 2


def test_invalidate_and_zero_ttl_disable_cache(session, clock):
    resolver = make_resolver(session, clock)
    resolver.resolve("000001", "0000011")
    resolver.invalidate("000001")
    resolver.resolve("000001", "0000011")
    assert len(session.get_calls(ACCOUNT_LIST)) == 2

    no_cache = make_resolver(session, clock, cache_ttl_seconds=0)
    no_cache.resolve("000001", "0000011")
    no_cache.resolve("000001", "0000011")
    assert len(session.get_calls(ACCOUNT_LIST)) == 4


def test_cache_evicts_oldest_entry(session, clock):
    resolver = make_resolver(session, clock, cache_max_entries=1)
    resolver.resolve("000001", "0000011")
    resolver._cache["000009"] = (clock.now + 300, ())  # khách khác chiếm chỗ cache
    resolver._fetch("000001", "0000011")
    assert list(resolver._cache) == ["000001"]


def test_be_error_propagates_and_is_not_cached(session, clock):
    session.routes[ACCOUNT_LIST] = [
        FakeResponse(200, fixture_text("error_permission.json")),
        ok("account_list.json"),
    ]
    resolver = make_resolver(session, clock)
    with pytest.raises(BackofficePermissionError):
        resolver.resolve("000001", "0000011")
    assert resolver.resolve("000001", "0000011").account_no == "0000011"


def test_unknown_be_code_8006_propagates(session, clock):
    session.routes[ACCOUNT_LIST] = [FakeResponse(200, '{"success":false,"errorCode":"8006","message":"","data":null}')]
    with pytest.raises(BackofficeBusinessError) as excinfo:
        make_resolver(session, clock).resolve("000001", "0000011")
    assert excinfo.value.error_code == "8006"


def test_context_cannot_be_forged_and_repr_masks_ids(session, clock):
    ctx = make_resolver(session, clock).resolve("000001", "0000011")
    with pytest.raises(TypeError):
        CustomerContext(user_id="000001", account_no="0000011",
                        sub_account=ctx.sub_account, sub_accounts=ctx.sub_accounts)
    assert "0000011" not in repr(ctx) and "Khách Hàng Mẫu" not in repr(ctx)


def test_rejection_log_masks_identifiers(session, clock, caplog):
    session.routes[ACCOUNT_LIST] = [only_normal_account_list()]
    resolver = make_resolver(session, clock)
    resolver.resolve("000001", "0000011")
    caplog.set_level(logging.DEBUG)
    with pytest.raises(BackofficePermissionError):
        resolver.resolve("000001", "0000016")
    assert "0000016" not in caplog.text and "00***16" in caplog.text
