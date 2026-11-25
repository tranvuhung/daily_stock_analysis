# -*- coding: utf-8 -*-
"""Đồng bộ Back-office → danh mục chỉ đọc + tập mã cần phân tích (Bước 3a).

Chạy trên SQLite thật, client thật, chỉ giả lớp HTTP. Nghiệm thu: số trong DSA
khớp 100% với response BE (fixtures) sau mỗi lần đồng bộ.
Real SQLite + real client; only the HTTP session is faked.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import List

import pytest

from src.config import Config
from src.repositories.backoffice_repo import BackofficeCustomerRepository
from src.repositories.portfolio_repo import PortfolioRepository
from src.services.backoffice_sync_service import BackofficeSyncService
from src.services.portfolio_service import PortfolioReadOnlyAccountError, PortfolioService
from src.storage import DatabaseManager, PortfolioDailySnapshot
from src.integrations.backoffice import BackofficeValidationError
from tests.test_backoffice_client import FakeResponse, FakeSession, fixture_text, make_client, ok

ACCOUNT_LIST = "/Account/GetAccountList"


@pytest.fixture
def db(tmp_path: Path, monkeypatch):
    env_path = tmp_path / ".env"
    db_path = tmp_path / "backoffice_sync.db"
    env_path.write_text(f"STOCK_LIST=HPG\nADMIN_AUTH_ENABLED=false\nDATABASE_PATH={db_path}\n", encoding="utf-8")
    monkeypatch.setenv("ENV_FILE", str(env_path))
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    Config.reset_instance()
    DatabaseManager.reset_instance()
    manager = DatabaseManager.get_instance()
    yield manager
    DatabaseManager.reset_instance()
    Config.reset_instance()


@pytest.fixture
def session() -> FakeSession:
    s = FakeSession()
    s.add("/connect/token", FakeResponse(200, fixture_text("token.json")))
    s.add(ACCOUNT_LIST, ok("account_list.json"))
    s.add("/Account/Positions", ok("positions.json"))
    s.add("/Account/Balance", ok("balance.json"))
    s.add("/Account/GetWatchLists", ok("watchlists.json"))
    return s


def make_service(session: FakeSession) -> BackofficeSyncService:
    sleeps: List[float] = []
    return BackofficeSyncService(make_client(session, sleeps))


def backoffice_accounts():
    return PortfolioRepository().list_accounts(include_inactive=True, include_backoffice=True)


def test_register_verifies_with_be_before_storing(db, session):
    service = make_service(session)
    with pytest.raises(BackofficeValidationError):
        service.register_customer("000001", "0000019")
    assert BackofficeCustomerRepository().list_customers(enabled_only=False) == []

    service.register_customer("000001", "0000011")
    rows = BackofficeCustomerRepository().list_customers()
    assert [(r.user_id, r.account_no, r.enabled) for r in rows] == [("000001", "0000011", True)]


def test_sync_matches_core_numbers_exactly(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    summary = service.sync_all()

    assert (summary.ok_count, summary.failed_count) == (1, 0)
    # Chỉ tiểu khoản đang hoạt động (0000011) được tạo; 0000016 không hoạt động và chưa từng đồng bộ.
    accounts = backoffice_accounts()
    assert [(a.external_account_no, a.account_type, a.owner_id, a.is_active) for a in accounts] == [
        ("0000011", "normal", "000001", True)]

    portfolio = PortfolioService()
    for method in ("fifo", "avg"):
        snap = portfolio.get_portfolio_snapshot(account_id=accounts[0].id, cost_method=method)
        account = snap["accounts"][0]
        assert account["source"] == "backoffice" and account["account_type"] == "normal"
        assert account["as_of"] == "2026-11-18"
        assert account["total_cash"] == 50_000_000.0
        assert account["total_equity"] == 284_000_000.0       # netAssetValue của core
        assert account["total_market_value"] == 135_500_000.0 + 98_500_000.0
        assert account["unrealized_pnl"] == 8_750_000.0 - 21_500_000.0
        positions = {p["symbol"]: p for p in account["positions"]}
        assert set(positions) == {"HPG", "FPT"}                # HO4 giá 0 bị bỏ qua
        hpg = positions["HPG"]
        assert (hpg["quantity"], hpg["avg_cost"], hpg["total_cost"], hpg["last_price"],
                hpg["market_value_base"], hpg["unrealized_pnl_base"]) == (
            5000.0, 25350.0, 126_750_000.0, 27100.0, 135_500_000.0, 8_750_000.0)
        assert hpg["price_source"] == "backoffice" and hpg["available_qty"] == 3000.0
        assert "realized_pnl_unavailable" in account["limitations"]
        assert "zero_price_positions_skipped" in account["limitations"]
        assert account["backoffice"]["balance"]["available_cash"] == "-100001.00"


def test_symbols_are_watchlist_union_positions(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    summary = service.sync_all()
    assert summary.symbols == sorted({"HPG", "FPT", "ACB", "E1VFVN30", "FUEVN100", "HAG", "HCM", "TCB"})
    assert "HO4" not in summary.symbols


def test_payload_contains_no_pii_or_account_number(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()
    with db.get_session() as s:
        payloads = [row.payload for row in s.query(PortfolioDailySnapshot).all()]
    assert payloads
    for payload in payloads:
        assert "0000011" not in payload and "Khách Hàng Mẫu" not in payload and "044C000001" not in payload


def test_backoffice_accounts_excluded_from_aggregates(db, session):
    manual = PortfolioService().create_account(name="Tay", broker=None, market="vn", base_currency="VND")
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()

    portfolio = PortfolioService()
    assert [a["id"] for a in portfolio.list_accounts()] == [manual["id"]]
    assert len(portfolio.list_accounts(include_backoffice=True)) == 2
    aggregate = portfolio.get_portfolio_snapshot()
    assert [a["account_id"] for a in aggregate["accounts"]] == [manual["id"]]
    assert aggregate["total_cash"] == 0.0


def test_backoffice_account_is_read_only(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()
    account_id = backoffice_accounts()[0].id
    portfolio = PortfolioService()

    with pytest.raises(PortfolioReadOnlyAccountError):
        portfolio.record_trade(account_id=account_id, symbol="HPG", trade_date=None, side="buy",
                               quantity=100, price=27000)
    with pytest.raises(PortfolioReadOnlyAccountError):
        portfolio.record_cash_ledger(account_id=account_id, event_date=None, direction="in", amount=1)
    with pytest.raises(PortfolioReadOnlyAccountError):
        portfolio.update_account(account_id, owner_id="000002")
    assert portfolio.update_account(account_id, name="TVSI chính")["name"] == "TVSI chính"
    # Đọc snapshot không replay nên không xóa vị thế đã đồng bộ.
    portfolio.get_portfolio_snapshot(account_id=account_id)
    assert len(portfolio.get_portfolio_snapshot(account_id=account_id)["accounts"][0]["positions"]) == 2


def test_sub_account_turning_inactive_is_deactivated(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()
    body = json.loads(fixture_text("account_list.json"))
    body["data"][0]["status"] = 0
    service._resolver.invalidate()
    session.routes[ACCOUNT_LIST] = [FakeResponse(200, json.dumps(body, ensure_ascii=False))]

    result = service.sync_all().results[0]
    assert result.ok and result.deactivated_sub_accounts == ["00***11"]
    assert [a.is_active for a in backoffice_accounts()] == [False]


def test_one_customer_error_does_not_stop_others(db, session):
    repo = BackofficeCustomerRepository()
    repo.upsert(user_id="000002", account_no="0000021")   # khách lỗi (BE trả 8003)
    repo.upsert(user_id="000001", account_no="0000011")
    session.routes[ACCOUNT_LIST] = [
        FakeResponse(200, fixture_text("error_permission.json")),
        ok("account_list.json"),
    ]
    summary = make_service(session).sync_all()
    assert [(r.customer, r.ok) for r in summary.results] == [("00***02", False), ("00***01", True)]
    rows = {r.user_id: r for r in repo.list_customers()}
    assert rows["000002"].last_sync_status == "error" and "8003" in rows["000002"].last_sync_error
    assert "000002" not in rows["000002"].last_sync_error
    assert rows["000001"].last_sync_status == "ok"


def test_disabled_customer_is_skipped(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    assert service.disable_customer("000001") is True
    assert service.sync_all().results == []


def test_sqlite_migration_adds_source_columns_to_existing_db(tmp_path, monkeypatch):
    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE portfolio_accounts (id INTEGER PRIMARY KEY, owner_id VARCHAR(64), name VARCHAR(64) NOT NULL,"
        " broker VARCHAR(64), market VARCHAR(8) NOT NULL, base_currency VARCHAR(8) NOT NULL,"
        " is_active BOOLEAN NOT NULL, created_at DATETIME, updated_at DATETIME)"
    )
    conn.execute("INSERT INTO portfolio_accounts (name, market, base_currency, is_active) VALUES ('Cu', 'vn', 'VND', 1)")
    conn.commit()
    conn.close()

    env_path = tmp_path / ".env"
    env_path.write_text(f"ADMIN_AUTH_ENABLED=false\nDATABASE_PATH={db_path}\n", encoding="utf-8")
    monkeypatch.setenv("ENV_FILE", str(env_path))
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    Config.reset_instance()
    DatabaseManager.reset_instance()
    try:
        DatabaseManager.get_instance()
        rows = PortfolioService().list_accounts()
        assert [(r["name"], r["source"], r["external_account_no"]) for r in rows] == [("Cu", "manual", None)]
    finally:
        DatabaseManager.reset_instance()
        Config.reset_instance()
        os.environ.pop("ENV_FILE", None)


def test_cli_register_and_sync(db, session, monkeypatch, capsys):
    from src.services import backoffice_sync_service as module

    monkeypatch.setattr(module.BackofficeSyncService, "from_config", classmethod(lambda cls: make_service(session)))
    assert module.main(["register", "000001", "0000011"]) == 0
    assert module.main(["sync"]) == 0
    out = capsys.readouterr().out
    assert "1 thành công, 0 lỗi" in out and "0000011" not in out
    assert module.main(["register", "000001", "0000019"]) == 1


def test_api_write_endpoints_return_409_for_backoffice_account(db, session, tmp_path):
    """Đi qua route FastAPI thật: mọi đường ghi tay vào tài khoản backoffice trả 409."""
    from fastapi.testclient import TestClient

    import src.auth as auth
    from api.app import create_app

    auth._auth_enabled = None
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()
    account_id = backoffice_accounts()[0].id
    client = TestClient(create_app(static_dir=tmp_path / "empty-static"))

    responses = [
        client.post("/api/v1/portfolio/trades", json={
            "account_id": account_id, "symbol": "HPG", "trade_date": "2026-11-18", "side": "buy",
            "quantity": 100, "price": 27000}),
        client.post("/api/v1/portfolio/cash-ledger", json={
            "account_id": account_id, "event_date": "2026-11-18", "direction": "in", "amount": 1000}),
        client.post("/api/v1/portfolio/corporate-actions", json={
            "account_id": account_id, "symbol": "HPG", "effective_date": "2026-11-18",
            "action_type": "cash_dividend", "cash_dividend_per_share": 500}),
        client.put(f"/api/v1/portfolio/accounts/{account_id}", json={"owner_id": "000002"}),
        client.post("/api/v1/portfolio/imports/csv/commit",
                    data={"account_id": str(account_id), "broker": "generic", "dry_run": "true"},
                    files={"file": ("t.csv", b"date,symbol,side,quantity,price\n2026-11-18,HPG,buy,100,27000\n")}),
    ]
    for response in responses:
        assert response.status_code == 409, (response.request.url, response.text)
        assert response.json()["error"] == "account_read_only"
    # Danh sách tài khoản trên Web mặc định không có tài khoản của khách.
    assert client.get("/api/v1/portfolio/accounts").json()["accounts"] == []
