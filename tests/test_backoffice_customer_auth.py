# -*- coding: utf-8 -*-
"""Bước 2b: xác thực token khách (``verifyToken``) và dependency FastAPI.

Client thật chạy trên session HTTP giả (mock chỉ ở biên HTTP), nên kiểm tra được
token nào được gửi, khi nào không gọi BE, và đường lỗi thật của client.
Real client over a fake HTTP session; the dependency is exercised via TestClient.
"""

from __future__ import annotations

import base64
import json
import logging
from typing import Dict, List, Optional

import pytest
import requests
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from api.customer_auth import ACCOUNT_NO_HEADER, USER_ID_HEADER, get_customer_authenticator, require_customer_context
from api.middlewares.error_handler import add_error_handlers
from src.integrations.backoffice import (
    BackofficeCustomerTokenError,
    BackofficePermissionError,
    BackofficeSchemaError,
    BackofficeUpstreamError,
    BackofficeValidationError,
    CustomerAuthenticator,
    CustomerContext,
    CustomerContextResolver,
)
from tests.test_backoffice_client import FakeResponse, FakeSession, fixture_text, make_client, ok

VERIFY = "/connect/verifyToken"
ACCOUNT_LIST = "/Account/GetAccountList"
TOKEN = "/connect/token"
CUSTOMER_TOKEN = "customer-itrade-token-do-not-log"


class FakeClock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def envelope(data: object) -> FakeResponse:
    return FakeResponse(200, json.dumps({"success": True, "errorCode": "000", "message": "", "data": data}))


def jwt_with_exp(exp: float) -> str:
    def seg(obj: Dict[str, object]) -> str:
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")

    return f"{seg({'alg': 'HS256'})}.{seg({'exp': exp, 'sub': 'x'})}.signature"


@pytest.fixture
def session() -> FakeSession:
    s = FakeSession()
    s.add(TOKEN, FakeResponse(200, fixture_text("token.json")))
    s.add(ACCOUNT_LIST, ok("account_list.json"))
    s.add(VERIFY, ok("verify_token_ok.json"))
    return s


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


def make_authenticator(session: FakeSession, clock: FakeClock, *, wall: float = 1796207277.0 - 3600,
                       **kwargs) -> CustomerAuthenticator:
    sleeps: List[float] = []
    client = make_client(session, sleeps)
    resolver = CustomerContextResolver(client, clock=clock)
    return CustomerAuthenticator(client, resolver, clock=clock, wall_clock=lambda: wall, **kwargs)


def verify_calls(session: FakeSession) -> List[Dict[str, object]]:
    return session.get_calls(VERIFY)


# --------------------------------------------------------------- client


def test_verify_uses_customer_token_not_service_token(session):
    result = make_client(session, []).verify_customer_token("000001", "0000016", CUSTOMER_TOKEN)
    assert result.user_id == "000001"
    assert result.expires_at.isoformat() == "2026-12-02T17:27:57+07:00"
    call = verify_calls(session)[0]
    assert call["params"] == {"UserId": "000001", "AccountNo": "0000016"}
    assert call["headers"]["Authorization"] == f"Bearer {CUSTOMER_TOKEN}"
    assert session.calls[0]["path"] == VERIFY  # không xin token service account


def test_verify_401_is_customer_token_error_without_service_token_refresh(session):
    session.routes[VERIFY] = [FakeResponse(401, "", {"WWW-Authenticate": 'Bearer error="invalid_token"'})]
    with pytest.raises(BackofficeCustomerTokenError) as info:
        make_client(session, []).verify_customer_token("000001", "0000011", CUSTOMER_TOKEN)
    assert info.value.http_status == 401
    assert len(verify_calls(session)) == 1
    assert session.calls == verify_calls(session)


@pytest.mark.parametrize("body", [
    fixture_text("error_permission.json"),                                 # 8003
    '{"success":false,"errorCode":"E999","message":""}',                   # mã khác: vẫn chỉ dựa vào success
    '{"success":false,"errorCode":null,"message":null,"data":null}',
])
def test_verify_success_false_is_permission_error_without_retry(session, body):
    session.routes[VERIFY] = [FakeResponse(200, body)]
    with pytest.raises(BackofficePermissionError):
        make_client(session, []).verify_customer_token("000001", "0000011", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 1


def test_verify_retries_network_then_raises_upstream(session):
    sleeps: List[float] = []
    session.routes[VERIFY] = [requests.ConnectionError("down")]
    with pytest.raises(BackofficeUpstreamError):
        make_client(session, sleeps, max_retries=2).verify_customer_token("000001", "0000011", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 3 and len(sleeps) == 2


def test_verify_data_user_id_mismatch_is_rejected(session):
    session.routes[VERIFY] = [envelope({"userId": "000002"})]
    with pytest.raises(BackofficePermissionError):
        make_client(session, []).verify_customer_token("000001", "0000011", CUSTOMER_TOKEN)


def test_verify_accepts_legacy_null_data(session):
    session.routes[VERIFY] = [envelope(None)]
    result = make_client(session, []).verify_customer_token("000001", "0000011", CUSTOMER_TOKEN)
    assert result.user_id is None and result.expires_at is None


def test_verify_non_object_data_is_schema_error(session):
    session.routes[VERIFY] = [envelope([1, 2])]
    with pytest.raises(BackofficeSchemaError):
        make_client(session, []).verify_customer_token("000001", "0000011", CUSTOMER_TOKEN)


@pytest.mark.parametrize("user_id, account_no, token", [
    ("000001", "0000026", CUSTOMER_TOKEN),  # tiểu khoản khách khác
    ("000001", "0000019", CUSTOMER_TOKEN),  # hậu tố sai (chỉ kiểm offline)
    ("00001", "0000011", CUSTOMER_TOKEN),
    ("000001", "0000011", "  "),            # thiếu token
])
def test_verify_rejects_bad_input_without_calling_be(session, user_id, account_no, token):
    with pytest.raises(BackofficeValidationError):
        make_client(session, []).verify_customer_token(user_id, account_no, token)
    assert session.calls == []


def test_verify_never_logs_customer_token(session, caplog):
    caplog.set_level(logging.DEBUG)
    session.routes[VERIFY] = [requests.ConnectionError("down")]
    with pytest.raises(BackofficeUpstreamError):
        make_client(session, [], max_retries=1).verify_customer_token("000001", "0000011", CUSTOMER_TOKEN)
    assert CUSTOMER_TOKEN not in caplog.text and "0000011" not in caplog.text


# -------------------------------------------------------- authenticator


def test_authenticate_returns_verified_context(session, clock):
    ctx = make_authenticator(session, clock).authenticate("000001", "0000011", CUSTOMER_TOKEN)
    assert isinstance(ctx, CustomerContext)
    assert (ctx.user_id, ctx.account_no) == ("000001", "0000011")
    assert len(verify_calls(session)) == 1
    # verifyToken trước, GetAccountList sau
    paths = [c["path"] for c in session.calls]
    assert paths.index(VERIFY) < paths.index(ACCOUNT_LIST)


def test_authenticate_caches_success_for_60_seconds(session, clock):
    auth = make_authenticator(session, clock)
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    clock.now += 59
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 1
    clock.now += 2
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 2


def test_cache_key_includes_token_and_account(session, clock):
    auth = make_authenticator(session, clock)
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    auth.authenticate("000001", "0000011", "another-token")
    session.add(ACCOUNT_LIST, ok("account_list.json"))
    auth.authenticate("000001", "0000016", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 3
    assert CUSTOMER_TOKEN not in repr(auth.__dict__)  # chỉ lưu băm, không lưu token thô


def test_failures_are_not_cached(session, clock):
    session.routes[VERIFY] = [FakeResponse(401, ""), ok("verify_token_ok.json")]
    auth = make_authenticator(session, clock)
    with pytest.raises(BackofficeCustomerTokenError):
        auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 2


def test_cache_ttl_capped_by_be_expiry(session, clock):
    # expiresAt của fixture = 2026-12-02T17:27:57+07:00; còn 10 giây theo đồng hồ giả.
    expires = 1796207277.0
    auth = make_authenticator(session, clock, wall=expires - 10)
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    clock.now += 11
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 2


def test_cache_ttl_capped_by_jwt_exp_when_data_is_null(session, clock):
    session.routes[VERIFY] = [envelope(None)]
    wall = 2_000_000_000.0
    token = jwt_with_exp(wall + 10)
    auth = make_authenticator(session, clock, wall=wall)
    auth.authenticate("000001", "0000011", token)
    clock.now += 11
    auth.authenticate("000001", "0000011", token)
    assert len(verify_calls(session)) == 2


def test_expired_token_by_be_expiry_is_not_cached(session, clock):
    session.routes[VERIFY] = [envelope({"userId": "000001", "expiresAt": "2020-01-01T00:00:00+07:00"})]
    auth = make_authenticator(session, clock)
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    auth.authenticate("000001", "0000011", CUSTOMER_TOKEN)
    assert len(verify_calls(session)) == 2


def test_account_not_owned_rejected_after_verify(session, clock):
    session.routes[ACCOUNT_LIST] = [FakeResponse(200, json.dumps({
        "success": True, "errorCode": "000", "message": "",
        "data": [json.loads(fixture_text("account_list.json"))["data"][0]],
    }))]
    with pytest.raises(BackofficePermissionError):
        make_authenticator(session, clock).authenticate("000001", "0000016", CUSTOMER_TOKEN)


def test_missing_token_or_bad_format_does_not_call_be(session, clock):
    auth = make_authenticator(session, clock)
    with pytest.raises(BackofficeCustomerTokenError):
        auth.authenticate("000001", "0000011", None)
    with pytest.raises(BackofficeValidationError):
        auth.authenticate("000001", "0000026", CUSTOMER_TOKEN)
    assert session.calls == []


# ------------------------------------------------------- FastAPI dependency


def make_app(authenticator: Optional[CustomerAuthenticator]) -> TestClient:
    app = FastAPI()
    add_error_handlers(app)

    @app.get("/customer/whoami")
    def whoami(ctx: CustomerContext = Depends(require_customer_context)):
        return {"user_id": ctx.user_id, "account_no": ctx.account_no}

    if authenticator is not None:
        app.dependency_overrides[get_customer_authenticator] = lambda: authenticator
    return TestClient(app)


def headers(token: Optional[str] = CUSTOMER_TOKEN, user_id: str = "000001", account_no: str = "0000011"):
    result = {USER_ID_HEADER: user_id, ACCOUNT_NO_HEADER: account_no}
    if token is not None:
        result["Authorization"] = f"Bearer {token}"
    return result


def test_dependency_success(session, clock):
    response = make_app(make_authenticator(session, clock)).get("/customer/whoami", headers=headers())
    assert response.status_code == 200
    assert response.json() == {"user_id": "000001", "account_no": "0000011"}


@pytest.mark.parametrize("auth_header", [None, "Basic abc", "Bearer ", "Bearer"])
def test_dependency_missing_token_is_401_without_be_call(session, clock, auth_header):
    request_headers = headers(token=None)
    if auth_header is not None:
        request_headers["Authorization"] = auth_header
    response = make_app(make_authenticator(session, clock)).get("/customer/whoami", headers=request_headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json()["error"] == "unauthorized"
    assert session.calls == []


def test_dependency_be_401_is_401(session, clock):
    session.routes[VERIFY] = [FakeResponse(401, "")]
    response = make_app(make_authenticator(session, clock)).get("/customer/whoami", headers=headers())
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_dependency_be_success_false_is_403(session, clock):
    session.routes[VERIFY] = [ok("error_permission.json")]
    response = make_app(make_authenticator(session, clock)).get("/customer/whoami", headers=headers())
    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"
    assert session.get_calls(ACCOUNT_LIST) == []  # không đi tiếp tới dữ liệu


@pytest.mark.parametrize("user_id, account_no", [("000001", "0000026"), ("00001", "0000011"), ("000001", "")])
def test_dependency_bad_format_is_400_without_be_call(session, clock, user_id, account_no):
    response = make_app(make_authenticator(session, clock)).get(
        "/customer/whoami", headers=headers(user_id=user_id, account_no=account_no))
    assert response.status_code == 400
    assert session.calls == []


def test_dependency_be_down_is_503_fail_closed(session, clock):
    session.routes[VERIFY] = [requests.ConnectionError("down")]
    response = make_app(make_authenticator(session, clock)).get("/customer/whoami", headers=headers())
    assert response.status_code == 503
    assert response.json()["error"] == "backoffice_unavailable"
    assert CUSTOMER_TOKEN not in response.text


def test_dependency_not_configured_is_503(monkeypatch):
    from api import customer_auth

    monkeypatch.setattr(customer_auth.BackofficeClient, "from_config",
                        classmethod(lambda cls, *a, **k: (_ for _ in ()).throw(
                            customer_auth.BackofficeNotConfiguredError("off"))))
    response = make_app(None).get("/customer/whoami", headers=headers())
    assert response.status_code == 503
