# -*- coding: utf-8 -*-
"""Client API Core Back-office: token, gọi lại, đổi mã lỗi, chuẩn hoá P0.

Mock chỉ đặt ở biên HTTP (``requests.Session``); token provider, chính sách gọi
lại, đổi mã lỗi, parse JSON Decimal và adapter đều chạy code thật. Fixtures là
response thật đã ẩn danh (``tests/fixtures/backoffice/``).
Mocks sit at the HTTP boundary only; everything else runs real code.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import pytest
import requests

from src.integrations.backoffice import (
    BackofficeAuthError,
    BackofficeBusinessError,
    BackofficeClient,
    BackofficeNotConfiguredError,
    BackofficePermissionError,
    BackofficeRateLimitError,
    BackofficeSchemaError,
    BackofficeSettings,
    BackofficeUpstreamError,
    BackofficeValidationError,
    ServiceTokenProvider,
    is_backoffice_configured,
)

FIXTURES = Path(__file__).parent / "fixtures" / "backoffice"
SECRET = "test-secret-do-not-log"
BASE_URL = "http://backoffice.test"


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeResponse:
    def __init__(self, status_code: int = 200, body: str = "", headers: Optional[Dict[str, str]] = None):
        self.status_code = status_code
        self.content = body.encode("utf-8")
        self.headers = headers or {}

    def json(self) -> Any:
        return json.loads(self.content.decode("utf-8"))


class FakeSession:
    """Session giả: hàng đợi response theo đường dẫn, ghi lại mọi request."""

    def __init__(self) -> None:
        self.routes: Dict[str, List[Any]] = {}
        self.calls: List[Dict[str, Any]] = []

    def add(self, path: str, *responses: Any) -> None:
        self.routes.setdefault(path, []).extend(responses)

    def _dispatch(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        path = urlparse(url).path
        self.calls.append({"method": method, "path": path, **kwargs})
        queue = self.routes.get(path)
        if not queue:
            raise AssertionError(f"Không có response giả cho {method} {path}")
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        return item

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._dispatch("POST", url, **kwargs)

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        return self._dispatch("GET", url, **kwargs)

    def get_calls(self, path: str) -> List[Dict[str, Any]]:
        return [c for c in self.calls if c["method"] == "GET" and c["path"] == path]


def ok(name: str, correlation_id: str = "corr-1") -> FakeResponse:
    return FakeResponse(200, fixture_text(name), {"X-Correlation-ID": correlation_id})


@pytest.fixture
def session() -> FakeSession:
    s = FakeSession()
    s.add("/connect/token", FakeResponse(200, fixture_text("token.json")))
    return s


@pytest.fixture
def sleeps() -> List[float]:
    return []


def make_client(session: FakeSession, sleeps: List[float], **overrides: Any) -> BackofficeClient:
    settings = BackofficeSettings(
        base_url=BASE_URL,
        client_id="dsa-partner",
        client_secret=SECRET,
        timeout_seconds=overrides.pop("timeout_seconds", 10.0),
        slow_timeout_seconds=overrides.pop("slow_timeout_seconds", 30.0),
        max_retries=overrides.pop("max_retries", 2),
    )
    return BackofficeClient(settings, session=session, sleep=sleeps.append, **overrides)


# ----------------------------------------------------------------- cấu hình


def test_not_configured_raises_and_flag_is_false():
    empty = SimpleNamespace(backoffice_base_url="", backoffice_client_id="x", backoffice_client_secret="y")
    assert is_backoffice_configured(empty) is False
    with pytest.raises(BackofficeNotConfiguredError):
        BackofficeClient.from_config(empty)


def test_configured_flag_and_settings_repr_hides_secret():
    cfg = SimpleNamespace(
        backoffice_base_url=BASE_URL + "/", backoffice_client_id="dsa-partner", backoffice_client_secret=SECRET,
        backoffice_timeout_seconds=5, backoffice_slow_timeout_seconds=20, backoffice_max_retries=1,
    )
    assert is_backoffice_configured(cfg) is True
    settings = BackofficeSettings.from_config(cfg)
    assert settings.base_url == BASE_URL  # bỏ dấu / cuối
    assert SECRET not in repr(settings)


def test_config_reads_backoffice_env(monkeypatch):
    from src.config import Config

    monkeypatch.setenv("BACKOFFICE_BASE_URL", BASE_URL + "/")
    monkeypatch.setenv("BACKOFFICE_CLIENT_ID", "dsa-partner")
    monkeypatch.setenv("BACKOFFICE_CLIENT_SECRET", SECRET)
    monkeypatch.setenv("BACKOFFICE_MAX_RETRIES", "99")
    config = Config._load_from_env()
    assert config.backoffice_base_url == BASE_URL
    assert config.backoffice_client_secret == SECRET
    assert config.backoffice_max_retries == 5  # bị chặn ở mức tối đa
    assert config.backoffice_timeout_seconds == 10.0


# ------------------------------------------------------------- token provider


def test_token_cached_and_refreshed_before_expiry():
    s = FakeSession()
    s.add("/connect/token", FakeResponse(200, json.dumps({"access_token": "t1", "expires_in": 1800})),
          FakeResponse(200, json.dumps({"access_token": "t2", "expires_in": 1800})))
    now = [1000.0]
    provider = ServiceTokenProvider(BASE_URL + "/connect/token", "dsa-partner", SECRET,
                                    session=s, clock=lambda: now[0])
    assert provider.get_token() == "t1"
    now[0] += 1700  # còn 100 giây > margin 60 → vẫn dùng token cũ
    assert provider.get_token() == "t1"
    now[0] += 50  # còn 50 giây < margin → làm mới
    assert provider.get_token() == "t2"
    posts = [c for c in s.calls if c["method"] == "POST"]
    assert len(posts) == 2
    assert posts[0]["data"]["grant_type"] == "client_credentials"


def test_token_invalidate_forces_new_token():
    s = FakeSession()
    s.add("/connect/token", FakeResponse(200, json.dumps({"access_token": "t1", "expires_in": 1800})),
          FakeResponse(200, json.dumps({"access_token": "t2", "expires_in": 1800})))
    provider = ServiceTokenProvider(BASE_URL + "/connect/token", "dsa-partner", SECRET, session=s)
    assert provider.get_token() == "t1"
    provider.invalidate()
    assert provider.get_token() == "t2"


def test_token_failure_does_not_leak_secret():
    s = FakeSession()
    s.add("/connect/token", FakeResponse(400, '{"error":"invalid_client"}'))
    provider = ServiceTokenProvider(BASE_URL + "/connect/token", "dsa-partner", SECRET, session=s)
    with pytest.raises(BackofficeAuthError) as info:
        provider.get_token()
    assert info.value.http_status == 400
    assert SECRET not in str(info.value)
    assert SECRET not in repr(provider)


def test_token_network_error_does_not_leak_secret():
    s = FakeSession()
    s.add("/connect/token", requests.ConnectionError(f"boom data={SECRET}"))
    provider = ServiceTokenProvider(BASE_URL + "/connect/token", "dsa-partner", SECRET, session=s)
    with pytest.raises(BackofficeAuthError) as info:
        provider.get_token()
    assert SECRET not in str(info.value)
    assert info.value.__cause__ is None


# -------------------------------------------------------------------- P0 OK


def test_list_sub_accounts_maps_codes_and_sends_headers(session, sleeps):
    session.add("/Account/GetAccountList", ok("account_list.json"))
    client = make_client(session, sleeps)

    accounts = client.list_sub_accounts("000001", "0000011")

    normal, margin = accounts
    assert (normal.sub_account_type, normal.status, normal.customer_kind, normal.residency) == (
        "normal", "active", "individual", "domestic")
    assert (margin.sub_account_type, margin.status, margin.status_code) == ("margin", "inactive", 0)
    assert normal.country_code is None and margin.country_code == "000"
    assert normal.opened_date == date(2007, 3, 1)

    call = session.get_calls("/Account/GetAccountList")[0]
    assert call["params"] == {"UserId": "000001", "AccountNo": "0000011"}
    assert call["headers"]["Authorization"] == "Bearer header.payload.signature"
    assert call["headers"]["X-Request-Id"]
    assert call["timeout"] == 30.0  # API chậm → timeout dài


def test_sub_account_llm_dict_strips_pii(session, sleeps):
    session.add("/Account/GetAccountList", ok("account_list.json"))
    account = make_client(session, sleeps).list_sub_accounts("000001", "0000011")[0]
    assert account.display_name == "Khách Hàng Mẫu"
    payload = account.to_llm_dict()
    assert "display_name" not in payload and "fund_account_no" not in payload
    text = json.dumps(payload, ensure_ascii=False)
    assert "Khách Hàng Mẫu" not in text and "044C000001" not in text
    assert "Khách Hàng Mẫu" not in repr(account)


def test_get_positions_skips_zero_price_and_keeps_decimal(session, sleeps):
    session.add("/Account/Positions", ok("positions.json"))
    result = make_client(session, sleeps).get_positions("000001", "0000011")

    assert [p.symbol for p in result.positions] == ["HPG", "FPT"]
    assert result.skipped_zero_price_symbols == ["HO4"]
    hpg = result.positions[0]
    assert hpg.avg_cost == Decimal("25350.0") and isinstance(hpg.avg_cost, Decimal)
    assert hpg.pending_receive_qty == Decimal("2000")
    assert hpg.pending_receive_detail == []  # trường cũ không chia T1/T2
    assert hpg.pending_sell_qty is None and hpg.exchange is None
    assert hpg.as_of is not None and hpg.as_of.utcoffset() == timedelta(hours=7)
    assert session.get_calls("/Account/Positions")[0]["timeout"] == 10.0


def test_get_balance_legacy_pending_cash_and_exact_decimals(session, sleeps):
    session.add("/Account/Balance", ok("balance.json"))
    balance = make_client(session, sleeps).get_balance("000001", "0000011")

    assert balance.available_cash == Decimal("-100001.00")
    assert balance.net_asset_value == Decimal("284000000.0000")
    assert balance.pending_receive_cash == Decimal("3000000.00")
    assert balance.pending_receive_cash_detail == []
    assert balance.advance_available is None
    assert session.get_calls("/Account/Balance")[0]["timeout"] == 30.0


def test_list_watchlists_normalizes_symbols(session, sleeps):
    session.add("/Account/GetWatchLists", ok("watchlists.json"))
    first, second = make_client(session, sleeps).list_watchlists("000001", "0000011")
    assert first.symbols == ["ACB", "E1VFVN30", "FUEVN100", "HAG", "HCM", "TCB"]
    assert second.symbols == [] and second.watchlist_id == "8470"


# ------------------------------------------------------------ kiểm tra đầu vào


@pytest.mark.parametrize("user_id, account_no", [
    ("00001", "0000011"),      # UserId thiếu chữ số
    ("000001", "0000026"),     # AccountNo không thuộc UserId
    ("000001", "00000111"),    # AccountNo quá dài
    ("000001", "0000019"),     # hậu tố chỉ được là 1 hoặc 6
    ("abc468", "abc4681"),
])
def test_invalid_identity_rejected_before_http(session, sleeps, user_id, account_no):
    with pytest.raises(BackofficeValidationError):
        make_client(session, sleeps).get_balance(user_id, account_no)
    assert session.calls == []


def test_paged_api_formats_dates_and_enforces_365_days(session, sleeps):
    session.add("/Order/GetTradeHistory", ok("paged_empty.json"))
    client = make_client(session, sleeps)

    data = client.get_trade_history_raw("000001", "0000011", date(2025, 11, 18), date(2026, 11, 18), page_size=20)
    assert data["totalCount"] == 0
    params = session.get_calls("/Order/GetTradeHistory")[0]["params"]
    assert params["FromDate"] == "18/11/2025" and params["ToDate"] == "18/11/2026"
    assert (params["PageIndex"], params["PageSize"]) == (1, 20)

    with pytest.raises(BackofficeValidationError):
        client.get_trade_history_raw("000001", "0000011", date(2025, 11, 17), date(2026, 11, 18))
    with pytest.raises(BackofficeValidationError):
        client.get_trade_history_raw("000001", "0000011", date(2026, 11, 19), date(2026, 11, 18))
    assert len(session.get_calls("/Order/GetTradeHistory")) == 1


def test_margin_stock_info_sends_boolean_flag(session, sleeps):
    session.add("/Margin/GetMarginStockInfo", FakeResponse(200, '{"success":true,"errorCode":"000","data":[]}'))
    assert make_client(session, sleeps).get_margin_stock_info_raw("000001", "0000016", has_limit_price=True) == []
    assert session.get_calls("/Margin/GetMarginStockInfo")[0]["params"]["IsHasLimitPrice"] == "true"


# --------------------------------------------------------- mã lỗi và gọi lại


def test_permission_error_not_retried(session, sleeps):
    session.add("/Account/Balance", FakeResponse(200, fixture_text("error_permission.json"), {"X-Correlation-ID": "c-8003"}))
    with pytest.raises(BackofficePermissionError) as info:
        make_client(session, sleeps).get_balance("000001", "0000011")
    assert info.value.error_code == "8003"
    assert info.value.correlation_id == "c-8003"
    assert len(session.get_calls("/Account/Balance")) == 1
    assert sleeps == []


def test_invalid_param_from_be_maps_to_validation_error(session, sleeps):
    session.add("/Account/NavHistory", FakeResponse(200, fixture_text("error_invalid_param.json")))
    with pytest.raises(BackofficeValidationError) as info:
        make_client(session, sleeps).get_nav_history_raw("000001", "0000011", date(2026, 1, 1), date(2026, 2, 1))
    assert info.value.error_code == "E996"
    assert sleeps == []


# ------------------------------------------------------------------ margin


def test_get_margin_returns_core_values(session, sleeps):
    session.add("/Account/Margin", ok("margin.json"))
    margin = make_client(session, sleeps).get_margin("000001", "0000016")
    assert margin.sub_account == "0000016" and margin.margin_status == "normal"
    assert margin.current_ratio == Decimal("0.62") and margin.loan_principal == Decimal("120000000.0")
    assert session.get_calls("/Account/Margin")[0]["params"] == {"UserId": "000001", "AccountNo": "0000016"}


def test_margin_invalid_account_maps_to_dedicated_error(session, sleeps):
    from src.integrations.backoffice import BackofficeInvalidAccountError

    session.add("/Account/Margin", FakeResponse(200, fixture_text("error_invalid_account.json")))
    with pytest.raises(BackofficeInvalidAccountError) as info:
        make_client(session, sleeps).get_margin("000001", "0000016")
    assert info.value.error_code == "E991"
    assert len(session.get_calls("/Account/Margin")) == 1 and sleeps == []   # không thử lại


def test_margin_rejects_normal_sub_account_without_calling_be(session, sleeps):
    client = make_client(session, sleeps)
    with pytest.raises(BackofficeValidationError):
        client.get_margin("000001", "0000011")
    with pytest.raises(BackofficeValidationError):
        client.get_margin_batch(["0000016", "0000011"])
    assert [c for c in session.calls if c["path"].startswith("/Account/Margin")] == []


def test_margin_batch_posts_account_list(session, sleeps):
    body = json.loads(fixture_text("margin.json"))
    second = dict(body["data"], accountNo="0000026", marginStatus="call")
    batch = json.dumps({**body, "data": [body["data"], second]}, ensure_ascii=False)
    session.add("/Account/MarginBatch", FakeResponse(200, batch))
    result = make_client(session, sleeps).get_margin_batch(["0000016", "0000026"])
    assert [(m.sub_account, m.margin_status) for m in result] == [("0000016", "normal"), ("0000026", "call")]
    call = [c for c in session.calls if c["path"] == "/Account/MarginBatch"][0]
    assert call["method"] == "POST" and call["json"] == {"accountNos": ["0000016", "0000026"]}
    assert call["headers"]["Authorization"].startswith("Bearer ")


def test_unknown_business_code_kept(session, sleeps):
    session.add("/Account/Balance", FakeResponse(200, '{"success":false,"errorCode":"8006","message":"","data":null}'))
    with pytest.raises(BackofficeBusinessError) as info:
        make_client(session, sleeps).get_balance("000001", "0000016")
    assert info.value.error_code == "8006"
    assert info.value.message == "BE trả lỗi nghiệp vụ"


def test_system_error_retried_then_succeeds(session, sleeps):
    session.add("/Account/Balance", FakeResponse(200, fixture_text("error_system.json")), ok("balance.json"))
    balance = make_client(session, sleeps).get_balance("000001", "0000011")
    assert balance.total_asset == Decimal("284000000.00")
    assert len(session.get_calls("/Account/Balance")) == 2
    assert sleeps == [0.5]


def test_system_error_gives_up_after_max_retries(session, sleeps):
    session.add("/Account/Balance", FakeResponse(200, fixture_text("error_system.json")))
    with pytest.raises(BackofficeUpstreamError):
        make_client(session, sleeps, max_retries=2).get_balance("000001", "0000011")
    assert len(session.get_calls("/Account/Balance")) == 3
    assert sleeps == [0.5, 1.0]


@pytest.mark.parametrize("failure", [
    FakeResponse(503, "Service Unavailable"),
    requests.Timeout("timed out"),
    requests.ConnectionError("refused"),
])
def test_transient_failures_retried(session, sleeps, failure):
    session.add("/Account/Positions", failure, ok("positions.json"))
    result = make_client(session, sleeps).get_positions("000001", "0000011")
    assert len(result.positions) == 2
    assert len(session.get_calls("/Account/Positions")) == 2


def test_http_401_refreshes_token_once(session, sleeps):
    session.routes["/connect/token"] = [
        FakeResponse(200, json.dumps({"access_token": "old", "expires_in": 1800})),
        FakeResponse(200, json.dumps({"access_token": "new", "expires_in": 1800})),
    ]
    session.add("/Account/Positions", FakeResponse(401, ""), ok("positions.json"))
    make_client(session, sleeps).get_positions("000001", "0000011")
    auths = [c["headers"]["Authorization"] for c in session.get_calls("/Account/Positions")]
    assert auths == ["Bearer old", "Bearer new"]
    assert sleeps == []


def test_http_401_twice_raises_auth_error(session, sleeps):
    session.add("/Account/Positions", FakeResponse(401, ""))
    with pytest.raises(BackofficeAuthError):
        make_client(session, sleeps).get_positions("000001", "0000011")
    assert len(session.get_calls("/Account/Positions")) == 2


def test_rate_limit_and_non_json(session, sleeps):
    session.add("/Account/Balance", FakeResponse(429, ""))
    session.add("/Account/Positions", FakeResponse(200, "<html>gateway</html>"))
    client = make_client(session, sleeps)
    with pytest.raises(BackofficeRateLimitError):
        client.get_balance("000001", "0000011")
    with pytest.raises(BackofficeSchemaError):
        client.get_positions("000001", "0000011")
    assert sleeps == []


def test_wrong_data_shape_raises_schema_error(session, sleeps):
    session.add("/Account/Positions", FakeResponse(200, '{"success":true,"errorCode":"000","data":{"x":1}}'))
    with pytest.raises(BackofficeSchemaError):
        make_client(session, sleeps).get_positions("000001", "0000011")


def test_logs_contain_no_secret_token_or_customer_name(session, sleeps, caplog):
    session.add("/Account/GetAccountList", ok("account_list.json"))
    session.add("/Account/Balance", FakeResponse(200, fixture_text("error_permission.json")))
    client = make_client(session, sleeps)
    with caplog.at_level(logging.DEBUG, logger="src.integrations.backoffice"):
        client.list_sub_accounts("000001", "0000011")
        with pytest.raises(BackofficePermissionError):
            client.get_balance("000001", "0000011")
    text = caplog.text
    for forbidden in (SECRET, "header.payload.signature", "Khách Hàng Mẫu", "044C000001", "0000011"):
        assert forbidden not in text
    assert "00***11" in text  # tiểu khoản đã được che


# --------------------------------------------------------------- mạng thật


@pytest.mark.network
def test_live_backoffice_p0_smoke():
    """Gọi BE thật; cần BACKOFFICE_* và BACKOFFICE_TEST_USER_ID / BACKOFFICE_TEST_ACCOUNT_NO."""
    user_id = os.getenv("BACKOFFICE_TEST_USER_ID")
    account_no = os.getenv("BACKOFFICE_TEST_ACCOUNT_NO")
    if not (user_id and account_no and os.getenv("BACKOFFICE_BASE_URL")):
        pytest.skip("Chưa cấu hình BACKOFFICE_BASE_URL / BACKOFFICE_TEST_USER_ID / BACKOFFICE_TEST_ACCOUNT_NO")
    from src.config import Config

    client = BackofficeClient.from_config(Config._load_from_env())
    accounts = client.list_sub_accounts(user_id, account_no)
    assert any(a.sub_account == account_no for a in accounts)
    client.get_positions(user_id, account_no)
    client.get_balance(user_id, account_no)
    client.list_watchlists(user_id, account_no)
