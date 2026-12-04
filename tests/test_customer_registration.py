# -*- coding: utf-8 -*-
"""Test đăng ký khách qua popup đồng ý (``/dsa/v1/registration``) trên DB SQLite tạm.

Quyết định 03/12/2026: chưa đăng ký / từ chối ⇒ không xem được dữ liệu; đồng ý ⇒ lưu
dữ liệu danh mục (đồng bộ) và phân tích mã của khách. Dữ liệu ẩn danh (000001).
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from api.customer_auth import get_customer_authenticator
from api.dsa.router import get_customer_portfolio_service, get_customer_registration_service, router as dsa_router
from api.middlewares.error_handler import add_error_handlers
from src.repositories.backoffice_repo import BackofficeCustomerRepository
from src.services.customer_portfolio_service import CustomerPortfolioService
from src.services.customer_registration_service import (
    CUSTOMER_CONSENT_TEXT,
    CUSTOMER_CONSENT_VERSION,
    CustomerRegistrationService,
)
from src.storage import BackofficeCustomerConsent, DatabaseManager
from tests.test_backoffice_client import FakeResponse, FakeSession, fixture_text, make_client, ok
from tests.test_backoffice_customer_auth import CUSTOMER_TOKEN, FakeClock, headers, make_authenticator

ACCOUNT_LIST = "/Account/GetAccountList"
POSITIONS = "/Account/Positions"


@pytest.fixture
def db(tmp_path):
    DatabaseManager.reset_instance()
    manager = DatabaseManager(db_url=f"sqlite:///{tmp_path / 'registration.db'}")
    yield manager
    DatabaseManager.reset_instance()


@pytest.fixture
def repo(db):
    return BackofficeCustomerRepository(db)


@pytest.fixture
def session():
    s = FakeSession()
    s.add("/connect/token", FakeResponse(200, fixture_text("token.json")))
    s.add(ACCOUNT_LIST, ok("account_list.json"))
    s.add("/connect/verifyToken", ok("verify_token_ok.json"))
    s.add(POSITIONS, ok("positions.json"))
    s.add("/Account/Balance", ok("balance.json"))
    return s


@pytest.fixture
def client(session, repo):
    clock = FakeClock()
    app = FastAPI()
    add_error_handlers(app)
    app.include_router(dsa_router, prefix="/dsa/v1")
    authenticator = make_authenticator(session, clock)
    portfolio = CustomerPortfolioService(make_client(session, []), clock=clock)
    registration = CustomerRegistrationService(repo)
    app.dependency_overrides[get_customer_authenticator] = lambda: authenticator
    app.dependency_overrides[get_customer_portfolio_service] = lambda: portfolio
    app.dependency_overrides[get_customer_registration_service] = lambda: registration
    return TestClient(app)


def decide(client, decision, version=CUSTOMER_CONSENT_VERSION, account_no="0000011"):
    return client.post("/dsa/v1/registration", headers=headers(account_no=account_no),
                       json={"decision": decision, "consent_version": version})


def consent_rows(db):
    with db.get_session() as s:
        return [(r.user_id, r.decision, r.consent_version, r.source)
                for r in s.execute(select(BackofficeCustomerConsent).order_by(BackofficeCustomerConsent.id))
                .scalars()]


def test_new_customer_is_not_registered_and_gets_consent_text(client):
    response = client.get("/dsa/v1/registration", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == "000001"
    assert body["registered"] is False and body["last_decision"] is None and body["decided_at"] is None
    assert body["consent"] == {"text": CUSTOMER_CONSENT_TEXT, "version": CUSTOMER_CONSENT_VERSION}


def test_unregistered_customer_is_blocked_from_data(client, session):
    response = client.get("/dsa/v1/portfolio", headers=headers())
    assert response.status_code == 403
    assert response.json()["error"] == "registration_required"
    assert session.get_calls(POSITIONS) == []


def test_accept_registers_customer_for_sync_and_unlocks_data(client, repo, db):
    response = decide(client, "accept", account_no="0000016")
    assert response.status_code == 200
    body = response.json()
    assert body["registered"] is True and body["last_decision"] == "accept"
    assert body["accepted_consent_version"] == CUSTOMER_CONSENT_VERSION and body["decided_at"]
    # Đồng bộ dùng tiểu khoản thường (hậu tố 1) để gọi GetAccountList, dù khách đăng ký từ tiểu khoản margin.
    customers = repo.list_customers(enabled_only=True)
    assert [(c.user_id, c.account_no) for c in customers] == [("000001", "0000011")]
    assert consent_rows(db) == [("000001", "accept", CUSTOMER_CONSENT_VERSION, "api")]
    assert client.get("/dsa/v1/portfolio", headers=headers()).status_code == 200


def test_decline_without_registration_only_logs_and_stays_blocked(client, repo, db):
    response = decide(client, "decline")
    assert response.status_code == 200
    assert response.json()["registered"] is False and response.json()["last_decision"] == "decline"
    assert repo.list_customers(enabled_only=False) == []
    assert consent_rows(db) == [("000001", "decline", CUSTOMER_CONSENT_VERSION, "api")]
    assert client.get("/dsa/v1/accounts", headers=headers()).status_code == 403


def test_revoke_after_accept_stops_sync_and_blocks_data(client, repo, db):
    decide(client, "accept")
    response = decide(client, "decline", version="any-old-version")
    assert response.json()["registered"] is False
    assert repo.list_customers(enabled_only=True) == []
    assert len(repo.list_customers(enabled_only=False)) == 1  # dữ liệu đăng ký còn, chỉ tắt đồng bộ
    assert [row[1] for row in consent_rows(db)] == ["accept", "decline"]
    assert client.get("/dsa/v1/portfolio", headers=headers()).status_code == 403
    # Đồng ý lại thì mở lại.
    assert decide(client, "accept").json()["registered"] is True
    assert client.get("/dsa/v1/portfolio", headers=headers()).status_code == 200


def test_accept_with_outdated_consent_version_is_409_and_not_recorded(client, repo, db):
    response = decide(client, "accept", version="draft-2020-01-01")
    assert response.status_code == 409
    assert response.json()["error"] == "consent_version_mismatch"
    assert consent_rows(db) == [] and repo.list_customers(enabled_only=False) == []


@pytest.mark.parametrize("body", [
    {"decision": "maybe", "consent_version": CUSTOMER_CONSENT_VERSION},
    {"decision": "accept"},
    {"decision": "accept", "consent_version": ""},
    {},
])
def test_invalid_registration_body_is_422(client, db, body):
    response = client.post("/dsa/v1/registration", headers=headers(), json=body)
    assert response.status_code == 422
    assert consent_rows(db) == []


def test_registration_requires_customer_token(client, db, session):
    assert client.get("/dsa/v1/registration", headers=headers(token=None)).status_code == 401
    response = client.post("/dsa/v1/registration", headers=headers(token=None),
                           json={"decision": "accept", "consent_version": CUSTOMER_CONSENT_VERSION})
    assert response.status_code == 401
    assert consent_rows(db) == [] and session.calls == []


def test_registration_uses_verified_identity_not_body(client, repo):
    # Body không có định danh; khách luôn là UserId đã xác thực qua token.
    response = client.post("/dsa/v1/registration", headers=headers(),
                           json={"decision": "accept", "consent_version": CUSTOMER_CONSENT_VERSION,
                                 "user_id": "000002"})
    assert response.status_code == 200 and response.json()["user_id"] == "000001"
    assert [c.user_id for c in repo.list_customers()] == ["000001"]


def test_cli_registered_customer_still_needs_popup_consent(client, repo):
    """Khách đăng ký bằng lệnh vận hành (không có đồng ý) vẫn phải đồng ý qua popup."""
    repo.upsert(user_id="000001", account_no="0000011", enabled=True)
    assert client.get("/dsa/v1/registration", headers=headers()).json()["registered"] is False
    assert client.get("/dsa/v1/portfolio", headers=headers()).status_code == 403


def test_registration_log_never_contains_token(client, caplog):
    with caplog.at_level("DEBUG"):
        decide(client, "accept")
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert CUSTOMER_TOKEN not in text and "000001" not in text


def test_consent_text_describes_storage_analysis_and_revocation():
    assert "lưu trữ dữ liệu danh mục" in CUSTOMER_CONSENT_TEXT
    assert "phân tích" in CUSTOMER_CONSENT_TEXT
    assert "rút lại sự đồng ý" in CUSTOMER_CONSENT_TEXT
    assert CUSTOMER_CONSENT_VERSION.startswith("draft-")
