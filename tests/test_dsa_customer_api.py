# -*- coding: utf-8 -*-
"""Test API theo khách ``/dsa/v1/*`` (giai đoạn 1, kế hoạch ``ke-hoach-api-web-theo-khach.md``).

Offline hoàn toàn: BE giả qua ``FakeSession``. Dữ liệu ẩn danh (000001 / 0000011 / 0000016).
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.customer_auth import get_customer_authenticator, require_customer_context
from api.dsa.router import get_customer_portfolio_service, router as dsa_router
from api.middlewares.error_handler import add_error_handlers
from src.services.customer_portfolio_service import CustomerPortfolioService
from tests.test_backoffice_client import FakeResponse, fixture_text, make_client, ok
from tests.test_backoffice_customer_auth import (
    ACCOUNT_LIST,
    CUSTOMER_TOKEN,
    VERIFY,
    FakeClock,
    headers,
    make_authenticator,
)

POSITIONS = "/Account/Positions"
BALANCE = "/Account/Balance"
MARGIN = "/Account/Margin"
WATCHLISTS = "/Account/GetWatchLists"


def account_list_with_active_margin() -> FakeResponse:
    body = json.loads(fixture_text("account_list.json"))
    for item in body["data"]:
        item["status"] = 1
    return FakeResponse(200, json.dumps(body, ensure_ascii=False))


@pytest.fixture
def session():
    from tests.test_backoffice_client import FakeSession

    s = FakeSession()
    s.add("/connect/token", FakeResponse(200, fixture_text("token.json")))
    s.add(ACCOUNT_LIST, ok("account_list.json"))
    s.add(VERIFY, ok("verify_token_ok.json"))
    s.add(POSITIONS, ok("positions.json"))
    s.add(BALANCE, ok("balance.json"))
    s.add(MARGIN, ok("margin.json"))
    s.add(WATCHLISTS, ok("watchlists.json"))
    return s


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def client(session, clock):
    app = FastAPI()
    add_error_handlers(app)
    app.include_router(dsa_router, prefix="/dsa/v1")
    authenticator = make_authenticator(session, clock)
    service = CustomerPortfolioService(make_client(session, []), clock=clock)
    app.dependency_overrides[get_customer_authenticator] = lambda: authenticator
    app.dependency_overrides[get_customer_portfolio_service] = lambda: service
    return TestClient(app)


# ------------------------------------------------------------- /accounts


def test_accounts_lists_sub_accounts_without_extra_be_call(client, session):
    response = client.get("/dsa/v1/accounts", headers=headers())
    assert response.status_code == 200
    assert response.json() == {
        "user_id": "000001",
        "accounts": [
            {"account_no": "0000011", "type": "normal", "active": True, "is_current": True},
            {"account_no": "0000016", "type": "margin", "active": False, "is_current": False},
        ],
    }
    assert session.get_calls(POSITIONS) == [] and session.get_calls(BALANCE) == []
    assert "Khách Hàng Mẫu" not in response.text and "044C000001" not in response.text


# ------------------------------------------------------------ /portfolio


def test_portfolio_returns_core_numbers_as_decimal_strings(client):
    response = client.get("/dsa/v1/portfolio", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["account_no"] == "0000011"
    assert body["source"] == "live"
    assert body["balance"]["available_cash"] == "-100001.00"
    assert body["balance"]["advance_available"] is None
    assert "sub_account" not in body["balance"]
    by_symbol = {item["symbol"]: item for item in body["positions"]}
    assert set(by_symbol) == {"HPG", "FPT"}
    assert by_symbol["HPG"]["total_qty"] == "5000.0"
    assert by_symbol["HPG"]["analyzable"] is True
    assert by_symbol["FPT"]["unrealized_pnl"] == "-21500000.0"
    assert body["skipped_zero_price_symbols"] == ["HO4"]
    assert body["limitations"] == ["zero_price_skipped"]


def test_portfolio_is_cached_30_seconds_per_account(client, session, clock):
    for _ in range(2):
        assert client.get("/dsa/v1/portfolio", headers=headers()).status_code == 200
    assert len(session.get_calls(BALANCE)) == 1
    clock.now += 31
    assert client.get("/dsa/v1/portfolio", headers=headers()).status_code == 200
    assert len(session.get_calls(BALANCE)) == 2


def test_portfolio_inactive_account_is_403_without_data_call(client, session):
    response = client.get("/dsa/v1/portfolio", headers=headers(account_no="0000016"))
    assert response.status_code == 403
    assert response.json()["error"] == "account_inactive"
    assert session.get_calls(POSITIONS) == []


@pytest.mark.parametrize("failure", [
    requests.ConnectionError("down"),
    FakeResponse(200, fixture_text("error_permission.json")),
    FakeResponse(200, fixture_text("error_system.json")),
])
def test_portfolio_be_failure_is_503_and_not_cached(client, session, failure):
    session.routes[BALANCE] = [failure]
    response = client.get("/dsa/v1/portfolio", headers=headers())
    assert response.status_code == 503
    assert response.json()["error"] == "backoffice_unavailable"
    session.routes[BALANCE] = [ok("balance.json")]
    assert client.get("/dsa/v1/portfolio", headers=headers()).status_code == 200


# --------------------------------------------------------------- /margin


def test_margin_for_active_margin_account(client, session):
    session.routes[ACCOUNT_LIST] = [account_list_with_active_margin()]
    response = client.get("/dsa/v1/margin", headers=headers(account_no="0000016"))
    assert response.status_code == 200
    body = response.json()
    assert body["account_no"] == "0000016"
    assert body["margin_status"] == "normal"
    assert body["current_ratio"] == "0.62"
    assert "sub_account" not in body


def test_margin_on_normal_account_is_400_without_be_call(client, session):
    response = client.get("/dsa/v1/margin", headers=headers(account_no="0000011"))
    assert response.status_code == 400
    assert response.json()["error"] == "not_margin_account"
    assert session.get_calls(MARGIN) == []


def test_margin_e991_is_404(client, session):
    session.routes[ACCOUNT_LIST] = [account_list_with_active_margin()]
    session.routes[MARGIN] = [ok("error_invalid_account.json")]
    response = client.get("/dsa/v1/margin", headers=headers(account_no="0000016"))
    assert response.status_code == 404
    assert response.json()["error"] == "margin_unavailable"


def test_margin_inactive_account_is_403(client, session):
    response = client.get("/dsa/v1/margin", headers=headers(account_no="0000016"))
    assert response.status_code == 403
    assert session.get_calls(MARGIN) == []


# ----------------------------------------------------------- /watchlists


def test_watchlists_mark_only_stocks_analyzable(client):
    response = client.get("/dsa/v1/watchlists", headers=headers())
    assert response.status_code == 200
    first = response.json()["watchlists"][0]
    flags = {item["symbol"]: item["analyzable"] for item in first["symbols"]}
    assert flags["ACB"] is True and flags["HCM"] is True
    assert flags["E1VFVN30"] is False and flags["FUEVN100"] is False


def test_watchlists_cached_per_user_across_sub_accounts(client, session):
    session.routes[ACCOUNT_LIST] = [account_list_with_active_margin()]
    assert client.get("/dsa/v1/watchlists", headers=headers(account_no="0000011")).status_code == 200
    assert client.get("/dsa/v1/watchlists", headers=headers(account_no="0000016")).status_code == 200
    assert len(session.get_calls(WATCHLISTS)) == 1


# ------------------------------------------------------- xác thực chung


@pytest.mark.parametrize("path", ["/dsa/v1/accounts", "/dsa/v1/portfolio", "/dsa/v1/margin", "/dsa/v1/watchlists"])
def test_every_endpoint_requires_customer_token(client, session, path):
    response = client.get(path, headers=headers(token=None))
    assert response.status_code == 401
    assert session.calls == []


def test_account_number_of_another_customer_is_400_without_be_call(client, session):
    # AccountNo phải bắt đầu bằng UserId: tiểu khoản của khách khác bị chặn trước khi gọi BE.
    response = client.get("/dsa/v1/portfolio", headers=headers(account_no="0000021"))
    assert response.status_code == 400
    assert session.calls == []


def test_token_of_another_customer_is_403_without_data_call(client, session):
    # BE xác nhận token thuộc khách khác UserId trong header → từ chối.
    body = json.loads(fixture_text("verify_token_ok.json"))
    body["data"]["userId"] = "000002"
    session.routes[VERIFY] = [FakeResponse(200, json.dumps(body))]
    response = client.get("/dsa/v1/portfolio", headers=headers())
    assert response.status_code == 403
    assert session.get_calls(POSITIONS) == [] and session.get_calls(BALANCE) == []


def test_be_rejects_token_is_403_without_data_call(client, session):
    session.routes[VERIFY] = [ok("error_permission.json")]
    response = client.get("/dsa/v1/portfolio", headers=headers())
    assert response.status_code == 403
    assert session.get_calls(POSITIONS) == [] and session.get_calls(BALANCE) == []


def test_every_dsa_route_requires_customer_context():
    """Route mới dưới /dsa quên xác thực khách → test đỏ."""

    def calls(dependant):
        yield dependant.call
        for sub in dependant.dependencies:
            yield from calls(sub)

    routes = [route for route in dsa_router.routes if hasattr(route, "dependant")]
    assert routes
    for route in routes:
        assert require_customer_context in set(calls(route.dependant)), route.path


def test_access_log_masks_identity_and_never_logs_token(client, caplog):
    with caplog.at_level(logging.DEBUG):
        client.get("/dsa/v1/portfolio", headers=headers())
        client.get("/dsa/v1/portfolio", headers=headers(token=None))
    access = [r.getMessage() for r in caplog.records if r.name == "dsa.customer_access"]
    assert len(access) == 2
    assert "status=200" in access[0] and "status=401" in access[1]
    assert all("00***01" in line and "00***11" in line for line in access)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert CUSTOMER_TOKEN not in text and "000001" not in text and "0000011" not in text


# --------------------------------------------- app thật: quản trị + SPA


def test_dsa_bypasses_admin_login_but_admin_api_stays_blocked(session, clock):
    from api.app import create_app

    with tempfile.TemporaryDirectory() as temp_dir:
        static_dir = Path(temp_dir)
        (static_dir / "index.html").write_text("<!doctype html><div id=\"root\"></div>", encoding="utf-8")
        app = create_app(static_dir=static_dir)
        authenticator = make_authenticator(session, clock)
        app.dependency_overrides[get_customer_authenticator] = lambda: authenticator
        with patch("api.middlewares.auth.is_auth_enabled", return_value=True):
            client = TestClient(app)
            assert client.get("/dsa/v1/accounts", headers=headers()).status_code == 200
            assert client.get("/api/v1/history", headers=headers()).status_code == 401
            missing = client.get("/dsa/v1/khong-ton-tai", headers=headers())
    # Đường /dsa không tồn tại trả 404 JSON, không rơi vào index.html của SPA.
    assert missing.status_code == 404
    assert "application/json" in missing.headers["content-type"]
