# -*- coding: utf-8 -*-
"""Test API theo khách ``/dsa/v1/*`` (giai đoạn 1, kế hoạch ``ke-hoach-api-web-theo-khach.md``).

Offline hoàn toàn: BE giả qua ``FakeSession``. Dữ liệu ẩn danh (000001 / 0000011 / 0000016).
"""

from __future__ import annotations

import json
import logging
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.customer_auth import get_customer_authenticator, require_customer_context
from api.dsa.router import (
    get_ai_content_audit_service,
    get_customer_analysis_service,
    get_customer_portfolio_service,
    get_customer_registration_service,
    require_registered_customer,
    router as dsa_router,
)
from api.middlewares.error_handler import add_error_handlers
from src.services.ai_content_audit_service import content_hash
from src.services.customer_analysis_service import ReportSource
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


class FakeAnalysis:
    """Kho báo cáo AI giả: không đụng DB thật."""

    def __init__(self) -> None:
        self.reports = {
            "HPG": {
                "analyzed_at": "2026-12-02T15:30:00+07:00", "report_type": "full", "sentiment_score": 62,
                "sentiment_label": "Tích cực", "action": "hold", "action_label": "Nắm giữ",
                "operation_advice": "Nắm giữ", "trend_prediction": "Đi ngang", "stock_name": "Hòa Phát",
                "analysis_summary": "Tóm tắt", "markdown": "# HPG",
                "price_levels": {"ideal_buy": "26000", "secondary_buy": None, "stop_loss": "24390",
                                 "take_profit": "30000"},
            },
        }
        self.calls = []
        self.fail = False

    def source(self, symbol):
        return ReportSource(record_id=100 + len(symbol) + ord(symbol[0]), symbol=symbol,
                            analyzed_at=datetime(2026, 12, 2, 15, 30), model="gemini/gemini-test",
                            input_hash="a" * 64)

    def find_summary(self, symbol):
        self.calls.append(("summary", symbol))
        if self.fail:
            raise RuntimeError("db down")
        report = self.reports.get(symbol)
        if report is None:
            return None
        return ({k: report[k] for k in ("analyzed_at", "report_type", "sentiment_score", "sentiment_label",
                                        "action", "action_label", "operation_advice", "trend_prediction")},
                self.source(symbol))

    def find_report(self, symbol, on_date=None):
        self.calls.append(("report", symbol, on_date))
        if self.fail:
            raise RuntimeError("db down")
        report = self.reports.get(symbol)
        return None if report is None else (report, self.source(symbol))


class FakeAudit:
    """Lưu vết giả: giữ các lần ghi trong bộ nhớ."""

    def __init__(self) -> None:
        self.records = []
        self.fail = False

    def record(self, ctx, **kwargs):
        if self.fail:
            raise RuntimeError("db down")
        items = list(kwargs.pop("items"))
        self.records.append(dict(kwargs, user_id=ctx.user_id, account_no=ctx.account_no, items=items))
        return len(items)


@pytest.fixture
def audit():
    return FakeAudit()


@pytest.fixture
def analysis():
    return FakeAnalysis()


class FakeRegistration:
    """Đăng ký giả: mặc định khách đã đồng ý (các test dữ liệu không cần DB)."""

    def __init__(self, registered: bool = True) -> None:
        self.registered = registered
        self.fail = False

    def is_registered(self, ctx):
        if self.fail:
            raise RuntimeError("db down")
        return self.registered


@pytest.fixture
def registration():
    return FakeRegistration()


@pytest.fixture
def client(session, clock, analysis, registration, audit):
    app = FastAPI()
    add_error_handlers(app)
    app.include_router(dsa_router, prefix="/dsa/v1")
    authenticator = make_authenticator(session, clock)
    service = CustomerPortfolioService(make_client(session, []), clock=clock)
    app.dependency_overrides[get_customer_authenticator] = lambda: authenticator
    app.dependency_overrides[get_customer_portfolio_service] = lambda: service
    app.dependency_overrides[get_customer_analysis_service] = lambda: analysis
    app.dependency_overrides[get_customer_registration_service] = lambda: registration
    app.dependency_overrides[get_ai_content_audit_service] = lambda: audit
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


def test_watchlists_include_latest_analysis_and_disclaimer(client, analysis):
    analysis.reports["ACB"] = dict(analysis.reports["HPG"], sentiment_score=70)
    body = client.get("/dsa/v1/watchlists", headers=headers()).json()
    symbols = {item["symbol"]: item for item in body["watchlists"][0]["symbols"]}
    assert symbols["ACB"]["latest_analysis"]["sentiment_score"] == 70
    assert symbols["TCB"]["latest_analysis"] is None
    assert symbols["E1VFVN30"]["latest_analysis"] is None
    # Mã không phải cổ phiếu không bị tra kho báo cáo; mỗi mã tra một lần.
    looked_up = [call[1] for call in analysis.calls]
    assert "E1VFVN30" not in looked_up and len(looked_up) == len(set(looked_up))
    assert body["disclaimer"]["version"].startswith("draft-")
    assert "không phải là lời khuyên đầu tư" in body["disclaimer"]["text"]
    assert body["limitations"] == []


def test_watchlists_still_returned_when_report_store_fails(client, analysis):
    analysis.fail = True
    response = client.get("/dsa/v1/watchlists", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["limitations"] == ["analysis_unavailable"]
    assert all(s["latest_analysis"] is None for w in body["watchlists"] for s in w["symbols"])


# ------------------------------------------------- /symbols/{symbol}/analysis


def test_symbol_analysis_with_personal_view_for_held_symbol(client, analysis):
    response = client.get("/dsa/v1/symbols/hpg/analysis", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "HPG" and body["account_no"] == "0000011"
    assert body["report"]["markdown"] == "# HPG"
    assert body["report"]["price_levels"]["stop_loss"] == "24390"
    # positions.json: HPG giá vốn 25350, giá thị trường 27100.
    assert body["personal"] == {
        "held_qty": "5000.0", "available_qty": "3000.0", "avg_cost": "25350.0", "market_price": "27100.0",
        "unrealized_pnl": "8750000.0", "pnl_pct": "6.90", "distance_to_stop_loss_pct": "10.00",
    }
    assert body["disclaimer"]["text"]
    assert analysis.calls == [("report", "HPG", None)]


def test_symbol_analysis_not_held_and_no_report(client, analysis):
    body = client.get("/dsa/v1/symbols/ACB/analysis", headers=headers()).json()
    assert body["report"] is None and body["personal"] is None
    assert body["disclaimer"]["text"]


def test_symbol_analysis_passes_date(client, analysis):
    client.get("/dsa/v1/symbols/HPG/analysis?date=2026-11-25", headers=headers())
    assert analysis.calls[-1][2].isoformat() == "2026-11-25"
    assert client.get("/dsa/v1/symbols/HPG/analysis?date=25-11-2026", headers=headers()).status_code == 422


@pytest.mark.parametrize("symbol", ["E1VFVN30", "FUEVN100", "VN30F2412"])
def test_symbol_analysis_rejects_non_stock(client, analysis, session, symbol):
    response = client.get(f"/dsa/v1/symbols/{symbol}/analysis", headers=headers())
    assert response.status_code == 400
    assert response.json()["error"] == "not_analyzable"
    assert analysis.calls == [] and session.get_calls(POSITIONS) == []


def test_symbol_analysis_report_store_failure_is_503(client, analysis):
    analysis.fail = True
    response = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    assert response.status_code == 503
    assert response.json()["error"] == "analysis_unavailable"


def test_symbol_analysis_keeps_report_when_positions_fail(client, session):
    session.routes[POSITIONS] = [requests.ConnectionError("down")]
    response = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["report"] is not None and body["personal"] is None
    assert body["limitations"] == ["personal_unavailable"]


def test_symbol_analysis_inactive_account_skips_positions(client, session):
    response = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers(account_no="0000016"))
    assert response.status_code == 200
    assert response.json()["personal"] is None
    assert session.get_calls(POSITIONS) == []


# ------------------------------------------------- lưu vết nội dung AI (4.3)


def test_symbol_report_is_audited_with_exact_delivered_content(client, audit):
    response = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    assert response.status_code == 200
    rid = response.headers["X-Request-Id"]
    assert len(rid) == 32
    [entry] = audit.records
    assert entry["request_id"] == rid and entry["endpoint"] == "symbol_analysis"
    assert entry["content_type"] == "symbol_report"
    assert (entry["user_id"], entry["account_no"]) == ("000001", "0000011")
    assert entry["disclaimer_version"] == response.json()["disclaimer"]["version"]
    [(payload, source)] = entry["items"]
    assert source.symbol == "HPG"
    # Nội dung ghi vết đúng bằng phần "report" đã trả cho khách.
    assert content_hash(payload) == content_hash(response.json()["report"])


def test_symbol_without_report_is_not_audited(client, audit):
    assert client.get("/dsa/v1/symbols/ACB/analysis", headers=headers()).json()["report"] is None
    assert audit.records == []


@pytest.mark.parametrize("path,kwargs", [
    ("/dsa/v1/symbols/E1VFVN30/analysis", {}),
    ("/dsa/v1/symbols/HPG/analysis", {"token": None}),
])
def test_errors_are_not_audited_but_carry_request_id(client, audit, path, kwargs):
    response = client.get(path, headers=headers(**kwargs))
    assert response.status_code in (400, 401)
    assert len(response.headers["X-Request-Id"]) == 32
    assert audit.records == []


def test_unregistered_customer_is_not_audited(client, audit, registration):
    registration.registered = False
    assert client.get("/dsa/v1/symbols/HPG/analysis", headers=headers()).status_code == 403
    assert audit.records == []


def test_symbol_report_audit_failure_is_503_without_content(client, audit):
    audit.fail = True
    response = client.get("/dsa/v1/symbols/HPG/analysis", headers=headers())
    assert response.status_code == 503
    assert response.json()["error"] == "analysis_unavailable"
    assert "report" not in response.json()


def test_watchlists_audit_one_row_per_delivered_summary(client, analysis, audit):
    analysis.reports["ACB"] = dict(analysis.reports["HPG"], sentiment_score=70)
    response = client.get("/dsa/v1/watchlists", headers=headers())
    body = response.json()
    [entry] = audit.records
    assert entry["request_id"] == response.headers["X-Request-Id"]
    assert entry["endpoint"] == "watchlists" and entry["content_type"] == "analysis_summary"
    delivered = {s["symbol"]: s["latest_analysis"] for w in body["watchlists"] for s in w["symbols"]
                 if s["latest_analysis"] is not None}
    assert [source.symbol for _, source in entry["items"]] == list(delivered)
    for payload, source in entry["items"]:
        assert content_hash(payload) == content_hash(delivered[source.symbol])


def test_watchlists_audit_failure_drops_summaries(client, analysis, audit):
    analysis.reports["ACB"] = dict(analysis.reports["HPG"])
    audit.fail = True
    response = client.get("/dsa/v1/watchlists", headers=headers())
    assert response.status_code == 200
    body = response.json()
    assert body["limitations"] == ["analysis_unavailable"]
    assert all(s["latest_analysis"] is None for w in body["watchlists"] for s in w["symbols"])
    assert body["watchlists"][0]["symbols"]


def test_every_ai_route_uses_audit():
    """Route trả nội dung AI (có disclaimer) phải phụ thuộc service lưu vết."""
    def calls(dependant):
        for dep in dependant.dependencies:
            yield dep.call
            yield from calls(dep)

    ai_routes = [route for route in dsa_router.routes
                 if hasattr(route, "dependant") and route.response_model is not None
                 and "disclaimer" in route.response_model.model_fields]
    assert {route.path for route in ai_routes} == {"/watchlists", "/symbols/{symbol}/analysis"}
    for route in ai_routes:
        assert get_ai_content_audit_service in set(calls(route.dependant)), route.path


def test_access_log_carries_request_id(client, caplog):
    with caplog.at_level(logging.INFO):
        response = client.get("/dsa/v1/portfolio", headers=headers())
    [line] = [r.getMessage() for r in caplog.records if r.name == "dsa.customer_access"]
    assert f"rid={response.headers['X-Request-Id']}" in line


# ------------------------------------------------------- xác thực chung


@pytest.mark.parametrize("path", ["/dsa/v1/accounts", "/dsa/v1/portfolio", "/dsa/v1/margin", "/dsa/v1/watchlists",
                                  "/dsa/v1/symbols/HPG/analysis"])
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


DATA_PATHS = ["/dsa/v1/accounts", "/dsa/v1/portfolio", "/dsa/v1/margin", "/dsa/v1/watchlists",
              "/dsa/v1/symbols/HPG/analysis"]


@pytest.mark.parametrize("path", DATA_PATHS)
def test_unregistered_customer_cannot_view_data(client, session, registration, path):
    registration.registered = False
    response = client.get(path, headers=headers(account_no="0000011"))
    assert response.status_code == 403
    assert response.json()["error"] == "registration_required"
    assert session.get_calls(POSITIONS) == [] and session.get_calls(BALANCE) == []
    assert session.get_calls(WATCHLISTS) == []


def test_registration_check_failure_is_503_fail_closed(client, registration):
    registration.fail = True
    response = client.get("/dsa/v1/portfolio", headers=headers())
    assert response.status_code == 503
    assert response.json()["error"] == "registration_unavailable"


def test_every_data_route_requires_registration():
    """Route dữ liệu mới quên kiểm đăng ký → test đỏ. Chỉ /registration được miễn."""

    def calls(dependant):
        yield dependant.call
        for sub in dependant.dependencies:
            yield from calls(sub)

    routes = [route for route in dsa_router.routes if hasattr(route, "dependant")]
    data_routes = [route for route in routes if not route.path.startswith("/registration")]
    assert len(data_routes) == 5
    for route in data_routes:
        assert require_registered_customer in set(calls(route.dependant)), route.path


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
        app.dependency_overrides[get_customer_registration_service] = lambda: FakeRegistration()
        with patch("api.middlewares.auth.is_auth_enabled", return_value=True):
            client = TestClient(app)
            assert client.get("/dsa/v1/accounts", headers=headers()).status_code == 200
            assert client.get("/api/v1/history", headers=headers()).status_code == 401
            missing = client.get("/dsa/v1/khong-ton-tai", headers=headers())
    # Đường /dsa không tồn tại trả 404 JSON, không rơi vào index.html của SPA.
    assert missing.status_code == 404
    assert "application/json" in missing.headers["content-type"]


def test_dsa_schema_names_do_not_collide_in_openapi():
    """Schema /dsa trùng tên schema khác làm OpenAPI đổi tên component (hợp đồng với iTrade bị lệch)."""
    from api.app import create_app

    names = create_app().openapi()["components"]["schemas"]
    assert [name for name in names if "__" in name] == []
    assert "SymbolAnalysisResponse" in names and "SymbolAnalysisReport" in names
