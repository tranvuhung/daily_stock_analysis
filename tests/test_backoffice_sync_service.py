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
    assert summary.symbols == sorted({"HPG", "FPT", "ACB", "HAG", "HCM", "TCB"})
    assert summary.results[0].excluded_symbols == ["E1VFVN30", "FUEVN100"]
    assert "HO4" not in summary.symbols


# ------------------------------------------- Bước 3e: chỉ phân tích cổ phiếu


def test_split_stock_symbols_keeps_only_stocks():
    from src.services.backoffice_sync_service import split_stock_symbols

    stocks, excluded = split_stock_symbols(
        ["hpg", " FPT ", "X77", "E1VFVN30", "FUEVN100", "FUCVREIT", "CHPG2401", "CFPT2301", "VN30F2410", "", "HPG"])
    assert stocks == ["FPT", "HPG", "X77"]
    assert excluded == ["CFPT2301", "CHPG2401", "E1VFVN30", "FUCVREIT", "FUEVN100", "VN30F2410"]


def test_warrant_and_fund_positions_stay_in_portfolio_but_not_in_analysis(db, session):
    positions = json.loads(fixture_text("positions.json"))
    warrant = dict(positions["data"][0], symbol="CHPG2401", totalQty=1000, availableQty=1000,
                   avgCost=1500, costValue=1_500_000, marketPrice=1800, marketValue=1_800_000, unrealized=300_000)
    fund = dict(positions["data"][0], symbol="FUEVFVND", totalQty=200, availableQty=200,
                avgCost=30000, costValue=6_000_000, marketPrice=31000, marketValue=6_200_000, unrealized=200_000)
    positions["data"] += [warrant, fund]
    session.routes["/Account/Positions"] = [FakeResponse(200, json.dumps(positions, ensure_ascii=False))]

    service = make_service(session)
    service.register_customer("000001", "0000011")
    result = service.sync_all().results[0]

    assert "CHPG2401" not in result.symbols and "FUEVFVND" not in result.symbols
    assert {"CHPG2401", "FUEVFVND", "E1VFVN30", "FUEVN100"} <= set(result.excluded_symbols)
    snap = PortfolioService().get_portfolio_snapshot(account_id=backoffice_accounts()[0].id)
    held = {p["symbol"] for p in snap["accounts"][0]["positions"]}
    assert held == {"HPG", "FPT", "CHPG2401", "FUEVFVND"}      # danh mục vẫn đủ vị thế


# ------------------------------------------- Bước 3d: lưu watchlist


def _stored_watchlists(user_id="000001"):
    from src.repositories.watchlist_repo import WatchlistRepository

    return WatchlistRepository().list_watchlists(user_id)


def test_watchlists_are_stored_and_match_be(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    result = service.sync_all().results[0]

    assert result.watchlist_stale is False
    stored = _stored_watchlists()
    assert [(w.external_watchlist_id, w.name, w.source, w.symbols) for w in stored] == [
        ("9", "Danh mục theo dõi", "backoffice", ["ACB", "E1VFVN30", "FUEVN100", "HAG", "HCM", "TCB"]),
        ("8470", "Test", "backoffice", []),
    ]
    with db.get_session() as s:
        from src.storage import Watchlist
        assert all(row.account_id is None for row in s.query(Watchlist).all())


def test_resync_replaces_watchlists_without_duplicates(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()
    service.sync_all()
    assert len(_stored_watchlists()) == 2

    # BE đổi mã của watchlist 9 và xóa watchlist 8470.
    body = {"success": True, "errorCode": "000", "message": "Thành công",
            "data": [{"watchlistId": "9", "name": "Đổi tên", "symbols": ["VNM", "HPG"], "updatedAt": None}]}
    session.routes["/Account/GetWatchLists"] = [FakeResponse(200, json.dumps(body, ensure_ascii=False))]
    result = service.sync_all().results[0]

    stored = _stored_watchlists()
    assert [(w.external_watchlist_id, w.name, w.symbols) for w in stored] == [("9", "Đổi tên", ["VNM", "HPG"])]
    assert "ACB" not in result.symbols and "VNM" in result.symbols
    with db.get_session() as s:
        from src.storage import WatchlistItem
        assert s.query(WatchlistItem).count() == 2


def test_watchlist_error_keeps_stored_watchlists(db, session):
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()

    session.routes["/Account/GetWatchLists"] = [FakeResponse(200, fixture_text("error_system.json"))]
    result = service.sync_all().results[0]

    assert result.ok and result.watchlist_stale is True
    assert len(_stored_watchlists()) == 2
    assert {"ACB", "HAG", "HCM", "TCB"} <= set(result.symbols)   # vẫn dùng watchlist đã lưu


def test_watchlists_are_kept_per_customer(db, session):
    from src.repositories.watchlist_repo import WatchlistRepository
    from src.schemas.backoffice import BackofficeWatchlist

    repo = WatchlistRepository()
    repo.replace_backoffice_watchlists("000001", [BackofficeWatchlist(watchlist_id="9", name="A", symbols=["HPG"])])
    repo.replace_backoffice_watchlists("000002", [BackofficeWatchlist(watchlist_id="9", name="B", symbols=["FPT"])])
    repo.replace_backoffice_watchlists("000001", [])
    assert repo.list_symbols("000001") == []
    assert repo.list_symbols("000002") == ["FPT"]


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


# ---------------------------------------------------------------- Bước 3b


def _enable_margin_sub_account(session: FakeSession) -> None:
    body = json.loads(fixture_text("account_list.json"))
    body["data"][1]["status"] = 1   # bật tiểu khoản margin 0000016
    session.routes[ACCOUNT_LIST] = [FakeResponse(200, json.dumps(body, ensure_ascii=False))]


def _margin_body(**overrides) -> str:
    body = json.loads(fixture_text("margin.json"))
    body["data"].update(overrides)
    return json.dumps(body, ensure_ascii=False)


def _snapshots_by_type():
    portfolio = PortfolioService()
    by_type = {a.account_type: a.id for a in backoffice_accounts()}
    return {kind: portfolio.get_portfolio_snapshot(account_id=account_id)["accounts"][0]
            for kind, account_id in by_type.items()}


def test_margin_sub_account_snapshot_flags_missing_margin_data(db, session):
    _enable_margin_sub_account(session)
    session.add("/Account/Margin", FakeResponse(200, fixture_text("error_invalid_account.json")))
    service = make_service(session)
    service.register_customer("000001", "0000011")
    result = service.sync_all().results[0]

    assert result.ok and result.margin_unavailable_sub_accounts == ["00***16"]
    snaps = _snapshots_by_type()
    assert "margin_data_unavailable" in snaps["margin"]["limitations"]
    assert snaps["margin"]["backoffice"]["margin"] is None
    assert "margin_data_unavailable" not in snaps["normal"]["limitations"]


# ------------------------------------------- Bước 3c: margin


def test_margin_numbers_are_stored_as_core_values(db, session):
    _enable_margin_sub_account(session)
    session.add("/Account/Margin", ok("margin.json"))
    service = make_service(session)
    service.register_customer("000001", "0000011")
    result = service.sync_all().results[0]

    assert result.margin_unavailable_sub_accounts == []
    # Chỉ hỏi margin cho tiểu khoản hậu tố 6, đúng UserId.
    assert [c["params"] for c in session.get_calls("/Account/Margin")] == [{"UserId": "000001", "AccountNo": "0000016"}]
    snaps = _snapshots_by_type()
    margin = snaps["margin"]["backoffice"]["margin"]
    assert margin == {
        "current_ratio": "0.62", "maintenance_ratio": "0.5", "call_ratio": "0.4", "force_sell_ratio": "0.35",
        "margin_status": "normal", "loan_principal": "120000000.0", "accrued_interest": "1500000.0",
        "credit_limit": "500000000.0", "credit_available": "380000000.0", "call_amount": "0",
        "sell_to_restore_amount": "0", "as_of": margin["as_of"],
    }
    assert "margin_data_unavailable" not in snaps["margin"]["limitations"]
    assert snaps["normal"]["backoffice"]["margin"] is None


@pytest.mark.parametrize("status", ["normal", "warning", "call", "force_sell"])
def test_margin_statuses_and_negative_ratio(db, session, status):
    _enable_margin_sub_account(session)
    session.add("/Account/Margin", FakeResponse(200, _margin_body(
        marginStatus=status, currentRatio=-0.3036, callRatio=0.35, forceSellRatio=0.3,
        callAmount=14566067425.0, sellToRestoreAmount=12485200650.0)))
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()

    margin = _snapshots_by_type()["margin"]["backoffice"]["margin"]
    assert margin["margin_status"] == status
    assert margin["current_ratio"] == "-0.3036"          # Rtt âm được giữ nguyên
    assert (margin["call_ratio"], margin["force_sell_ratio"]) == ("0.35", "0.3")   # ngưỡng theo tiểu khoản


def test_unknown_margin_status_is_flagged(db, session):
    _enable_margin_sub_account(session)
    session.add("/Account/Margin", FakeResponse(200, _margin_body(marginStatus="liquidating")))
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()

    snap = _snapshots_by_type()["margin"]
    assert snap["backoffice"]["margin"]["margin_status"] == "unknown"
    assert "margin_status_unknown" in snap["limitations"]


def test_margin_error_does_not_fail_customer_sync(db, session):
    _enable_margin_sub_account(session)
    session.add("/Account/Margin", FakeResponse(200, fixture_text("error_system.json")))
    service = make_service(session)
    service.register_customer("000001", "0000011")
    result = service.sync_all().results[0]

    assert result.ok and len(result.synced_sub_accounts) == 2
    assert result.margin_unavailable_sub_accounts == ["00***16"]


def test_margin_payload_has_no_account_number(db, session):
    _enable_margin_sub_account(session)
    session.add("/Account/Margin", ok("margin.json"))
    service = make_service(session)
    service.register_customer("000001", "0000011")
    service.sync_all()
    with db.get_session() as s:
        payloads = [row.payload for row in s.query(PortfolioDailySnapshot).all()]
    assert any('"margin": {' in p for p in payloads)
    assert all("0000016" not in p for p in payloads)


def test_fetch_margins_uses_batch_and_falls_back_per_account():
    """Nhiều tiểu khoản margin: dùng batch; batch lỗi cả lô → gọi từng tiểu khoản."""
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from src.integrations.backoffice import BackofficeInvalidAccountError
    from src.schemas.backoffice import BackofficeMargin

    def margin(account):
        return BackofficeMargin(sub_account=account, current_ratio=1, maintenance_ratio=0.5, call_ratio=0.4,
                                force_sell_ratio=0.35, margin_status="normal", loan_principal=0)

    subs = [SimpleNamespace(sub_account=a, is_active=True, sub_account_type=t)
            for a, t in [("0000011", "normal"), ("0000016", "margin"), ("0000026", "margin")]]
    ctx = SimpleNamespace(user_id="000001", sub_accounts=subs)
    client = MagicMock()
    service = BackofficeSyncService(client, resolver=MagicMock(), customer_repo=MagicMock(),
                                    portfolio_repo=MagicMock(), watchlist_repo=MagicMock())

    client.get_margin_batch.return_value = [margin("0000026"), margin("0000016")]
    assert set(service._fetch_margins(ctx)) == {"0000016", "0000026"}
    client.get_margin_batch.assert_called_once_with(["0000016", "0000026"])
    client.get_margin.assert_not_called()

    client.get_margin_batch.side_effect = BackofficeInvalidAccountError("x", error_code="E991")
    client.get_margin.side_effect = lambda uid, acc: (_ for _ in ()).throw(
        BackofficeInvalidAccountError("x", error_code="E991")) if acc == "0000026" else margin(acc)
    assert set(service._fetch_margins(ctx)) == {"0000016"}
    assert [c.args for c in client.get_margin.call_args_list] == [("000001", "0000016"), ("000001", "0000026")]


def daily_config(**overrides):
    values = {"backoffice_daily_sync_enabled": True, "backoffice_analyze_customer_symbols": True,
              "backoffice_base_url": "http://be.test", "backoffice_client_id": "dsa",
              "backoffice_client_secret": "secret"}
    values.update(overrides)
    return type("Cfg", (), values)()


def test_run_daily_sync_is_opt_in_and_never_raises(db, session):
    from src.services.backoffice_sync_service import run_daily_sync

    assert run_daily_sync(daily_config(backoffice_daily_sync_enabled=False)) is None
    assert run_daily_sync(daily_config(backoffice_base_url="")) is None   # thiếu cấu hình
    assert session.calls == []

    class Boom:
        def sync_all(self):
            raise RuntimeError("down")

    assert run_daily_sync(daily_config(), service=Boom()) is None

    service = make_service(session)
    service.register_customer("000001", "0000011")
    summary = run_daily_sync(daily_config(), service=service)
    assert summary.ok_count == 1 and "HPG" in summary.symbols


def test_merge_customer_symbols_once_per_day():
    from src.services.backoffice_sync_service import merge_customer_symbols

    asked = []

    def analyzed_since(extra):
        asked.append(list(extra))
        return {"ACB"}

    merged = merge_customer_symbols(["hpg", "FPT", "HPG"], ["FPT", "acb", "TCB", "TCB", ""],
                                    analyzed_since=analyzed_since)
    # STOCK_LIST giữ thứ tự và không bị lọc; mã khách trùng hoặc đã phân tích hôm nay bị bỏ.
    assert merged == ["HPG", "FPT", "TCB"]
    assert asked == [["ACB", "TCB"]]
    assert merge_customer_symbols(["HPG"], ["HPG"], analyzed_since=lambda _: pytest.fail("no query")) == ["HPG"]


def test_get_codes_analyzed_since_uses_real_history(db):
    from datetime import datetime, timedelta

    from src.storage import AnalysisHistory

    now = datetime.now()
    with db.get_session() as s:
        s.add(AnalysisHistory(code="ACB", created_at=now))
        s.add(AnalysisHistory(code="TCB", created_at=now - timedelta(days=2)))
        s.commit()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    assert db.get_codes_analyzed_since(["ACB", "TCB", "HPG"], today) == {"ACB"}
    assert db.get_codes_analyzed_since([], today) == set()


def test_main_applies_daily_sync_only_when_enabled(db, session, monkeypatch):
    import main as dsa_main
    from src.services import backoffice_sync_service as sync_module

    service = make_service(session)
    service.register_customer("000001", "0000011")
    real_run = sync_module.run_daily_sync
    monkeypatch.setattr(sync_module, "run_daily_sync", lambda cfg: real_run(cfg, service=service))

    off = daily_config(backoffice_daily_sync_enabled=False)
    assert dsa_main._apply_backoffice_daily_sync(off, ["HPG"]) == ["HPG"]
    assert session.get_calls("/Account/Positions") == []

    # Chỉ đồng bộ, không gộp mã: danh sách giữ nguyên nhưng snapshot đã ghi.
    sync_only = daily_config(backoffice_analyze_customer_symbols=False)
    assert dsa_main._apply_backoffice_daily_sync(sync_only, ["HPG"]) == ["HPG"]
    assert len(backoffice_accounts()) == 1

    merged = dsa_main._apply_backoffice_daily_sync(daily_config(), ["HPG"])
    # Chứng chỉ quỹ của khách (E1VFVN30, FUEVN100) không được gộp vào phân tích (Bước 3e).
    assert merged[0] == "HPG" and set(merged) == {"HPG", "FPT", "ACB", "HAG", "HCM", "TCB"}

    monkeypatch.setattr(sync_module, "run_daily_sync", lambda cfg: (_ for _ in ()).throw(RuntimeError("x")))
    assert dsa_main._apply_backoffice_daily_sync(daily_config(), ["HPG"]) == ["HPG"]


def test_run_full_analysis_feeds_customer_symbols_only_for_stock_list_runs(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock, patch

    import main as dsa_main

    config = SimpleNamespace(
        stock_list=["HPG"], refresh_stock_list=lambda: None, market_review_enabled=False,
        trading_day_check_enabled=False, single_stock_notify=False, merge_email_notification=False,
        daily_market_context_enabled=False, analysis_delay=0, backtest_enabled=False,
        database_path=str(tmp_path / "x.db"),
    )
    args = SimpleNamespace(no_market_review=True, dry_run=False, single_notify=False, no_notify=True,
                           no_context_snapshot=False, workers=1, force_run=False)
    pipeline = MagicMock()
    pipeline.run.return_value = []
    apply_sync = MagicMock(side_effect=lambda cfg, codes: codes + ["ACB"])
    monkeypatch.setattr(dsa_main, "_apply_backoffice_daily_sync", apply_sync)
    monkeypatch.setattr(dsa_main, "_run_auto_backtest", lambda cfg: None)

    with patch("src.core.pipeline.StockAnalysisPipeline", return_value=pipeline):
        dsa_main.run_full_analysis(config, args, None)          # lượt theo STOCK_LIST / lịch
        assert pipeline.run.call_args.kwargs["stock_codes"] == ["HPG", "ACB"]
        dsa_main.run_full_analysis(config, args, ["FPT"])       # --stocks tường minh: không gộp
        assert pipeline.run.call_args.kwargs["stock_codes"] == ["FPT"]
    assert apply_sync.call_count == 1
