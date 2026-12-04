# -*- coding: utf-8 -*-
"""Test lưu vết nội dung AI giao cho khách (việc 4.3) trên DB SQLite tạm.

Đi qua router thật với ``CustomerAnalysisService`` và ``AiContentAuditService`` thật
(chỉ giả BE), để kiểm đúng lớp rủi ro: nội dung đã trả == nội dung đã ghi vết.
Dữ liệu ẩn danh (000001 / 0000011).
"""

from __future__ import annotations

import json
from datetime import date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.customer_auth import get_customer_authenticator
from api.dsa.router import (
    get_ai_content_audit_service,
    get_customer_analysis_service,
    get_customer_portfolio_service,
    get_customer_registration_service,
    router as dsa_router,
)
from api.middlewares.error_handler import add_error_handlers
from src.repositories.ai_content_audit_repo import AiContentAuditRepository
from src.services import ai_content_audit_service as audit_module
from src.services.ai_content_audit_service import AiContentAuditService, content_hash
from src.services.customer_analysis_service import CUSTOMER_DISCLAIMER_VERSION, CustomerAnalysisService
from src.services.customer_portfolio_service import CustomerPortfolioService
from src.storage import AnalysisHistory, DatabaseManager
from tests.test_backoffice_client import FakeResponse, FakeSession, fixture_text, make_client, ok
from tests.test_backoffice_customer_auth import CUSTOMER_TOKEN, FakeClock, headers, make_authenticator

TODAY = date(2026, 12, 3)
SNAPSHOT = json.dumps({"price": 27100, "news": ["tin thử"]}, ensure_ascii=False)


@pytest.fixture
def db(tmp_path):
    DatabaseManager.reset_instance()
    manager = DatabaseManager(db_url=f"sqlite:///{tmp_path / 'audit.db'}")
    yield manager
    DatabaseManager.reset_instance()


def add_record(db, code, created_at, *, snapshot=SNAPSHOT, model="gemini/gemini-test"):
    with db.session_scope() as session:
        row = AnalysisHistory(
            query_id=f"q-{code}-{created_at:%Y%m%d%H%M}", code=code, name="Mã thử", report_type="full",
            sentiment_score=60, operation_advice="Nắm giữ", trend_prediction="Đi ngang",
            analysis_summary="Tóm tắt thử", ideal_buy=26000.0, stop_loss=24390.0, take_profit=30000.0,
            raw_result=json.dumps({"model_used": model}) if model else None,
            context_snapshot=snapshot, created_at=created_at,
        )
        session.add(row)
        session.flush()
        return int(row.id)


@pytest.fixture
def repo(db):
    return AiContentAuditRepository(db)


@pytest.fixture
def client(db, repo):
    session = FakeSession()
    session.add("/connect/token", FakeResponse(200, fixture_text("token.json")))
    session.add("/Account/GetAccountList", ok("account_list.json"))
    session.add("/connect/verifyToken", ok("verify_token_ok.json"))
    session.add("/Account/Positions", ok("positions.json"))
    session.add("/Account/GetWatchLists", ok("watchlists.json"))
    clock = FakeClock()

    class Registered:
        def is_registered(self, ctx):
            return True

    app = FastAPI()
    add_error_handlers(app)
    app.include_router(dsa_router, prefix="/dsa/v1")
    authenticator = make_authenticator(session, clock)
    portfolio = CustomerPortfolioService(make_client(session, []), clock=clock)
    analysis = CustomerAnalysisService(db, today=lambda: TODAY)
    audit = AiContentAuditService(repo)
    app.dependency_overrides[get_customer_authenticator] = lambda: authenticator
    app.dependency_overrides[get_customer_portfolio_service] = lambda: portfolio
    app.dependency_overrides[get_customer_analysis_service] = lambda: analysis
    app.dependency_overrides[get_customer_registration_service] = lambda: Registered()
    app.dependency_overrides[get_ai_content_audit_service] = lambda: audit
    return TestClient(app)


def test_symbol_report_audit_row_matches_delivered_report(client, db, repo):
    record_id = add_record(db, "HPG", datetime(2026, 12, 2, 15, 30))
    response = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    assert response.status_code == 200
    [row] = repo.query(user_id="000001")
    assert row.request_id == response.headers["X-Request-Id"]
    assert (row.user_id, row.account_no, row.channel) == ("000001", "0000011", "dsa_api_v1")
    assert (row.endpoint, row.content_type, row.symbol) == ("symbol_analysis", "symbol_report", "HPG")
    assert row.content_ref == record_id
    assert row.analyzed_at == datetime(2026, 12, 2, 15, 30)
    assert row.model == "gemini/gemini-test"
    assert len(row.input_hash) == 64 and row.input_hash != row.content_hash
    assert row.disclaimer_version == CUSTOMER_DISCLAIMER_VERSION
    assert row.content_hash == content_hash(response.json()["report"])


def test_watchlist_audits_only_symbols_with_reports(client, db, repo):
    add_record(db, "ACB", datetime(2026, 12, 2, 15, 30))
    response = client.get("/dsa/v1/watchlists", headers=headers())
    assert response.status_code == 200
    rows = repo.query(request_id=response.headers["X-Request-Id"])
    delivered = {s["symbol"]: s["latest_analysis"] for w in response.json()["watchlists"] for s in w["symbols"]
                 if s["latest_analysis"] is not None}
    assert set(delivered) == {"ACB"}
    assert [(r.symbol, r.content_type) for r in rows] == [("ACB", "analysis_summary")]
    assert rows[0].content_hash == content_hash(delivered["ACB"])


def test_legacy_record_without_snapshot_or_model_still_audited(client, db, repo):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 30), snapshot=None, model=None)
    assert client.get("/dsa/v1/symbols/HPG/analysis", headers=headers()).status_code == 200
    [row] = repo.query(symbol="hpg")
    assert row.model is None and row.input_hash is None and row.content_hash


def test_audit_storage_failure_blocks_report(client, db, monkeypatch):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 30))

    def broken(self, rows):
        raise RuntimeError("disk full")

    monkeypatch.setattr(AiContentAuditRepository, "record_many", broken)
    response = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    assert response.status_code == 503 and response.json()["error"] == "analysis_unavailable"


def test_each_view_is_a_new_row(client, db, repo):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 30))
    ids = {client.get("/dsa/v1/symbols/HPG/analysis", headers=headers()).headers["X-Request-Id"] for _ in range(2)}
    rows = repo.query(user_id="000001")
    assert len(rows) == 2 and {r.request_id for r in rows} == ids
    assert len({r.content_hash for r in rows}) == 1


def test_audit_never_logs_token_or_full_identity(client, db, caplog):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 30))
    with caplog.at_level("DEBUG"):
        client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert CUSTOMER_TOKEN not in text and "0000011" not in text


def test_content_hash_is_canonical():
    assert content_hash({"b": 1, "a": "Nắm giữ"}) == content_hash({"a": "Nắm giữ", "b": 1})
    assert content_hash({"a": 1}) != content_hash({"a": 2})


def test_repository_query_filters(repo, db, client):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 30))
    add_record(db, "ACB", datetime(2026, 12, 2, 15, 30))
    client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    client.get("/dsa/v1/symbols/ACB/analysis", headers=headers())
    assert [r.symbol for r in repo.query(user_id="000001")] == ["ACB", "HPG"]
    assert [r.symbol for r in repo.query(symbol="HPG")] == ["HPG"]
    assert repo.query(user_id="000002") == []
    assert repo.query(start=datetime(2100, 1, 1)) == []


def test_cli_lists_and_exports_csv(client, db, tmp_path, capsys):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 30))
    rid = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers()).headers["X-Request-Id"]
    assert audit_module.main(["list", "--user", "000001"]) == 0
    out = capsys.readouterr().out
    assert rid in out and "symbol_report" in out
    target = tmp_path / "audit.csv"
    assert audit_module.main(["list", "--request-id", rid, "--csv", str(target)]) == 0
    lines = target.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2 and lines[0].startswith("request_id,")
    today = date.today().isoformat()
    assert audit_module.main(["list", "--from", today, "--to", today]) == 0
    assert rid in capsys.readouterr().out


def test_cli_requires_a_filter():
    with pytest.raises(SystemExit):
        audit_module.main(["list"])
