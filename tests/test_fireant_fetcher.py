# -*- coding: utf-8 -*-
"""Kiểm thử FireAntFetcher (offline, mock HTTP) và các đường dự phòng trong manager.

Offline tests for FireAntFetcher and the manager fallbacks that use it.
"""

import base64
import json
import logging
import time
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from data_provider.base import DataFetcherManager, should_persist_daily_data
from data_provider.fireant_fetcher import (
    FireAntFetcher,
    FireAntTokenError,
    normalize_fireant_financials,
    reset_fireant_caches,
    select_guest_token,
)


def _jwt(exp_offset: float = 365 * 86400, client_id="fireant.tradestation", scope=("symbols-read", "finance-read")):
    def _seg(obj):
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")

    payload = {"iss": "https://accounts.fireant.vn", "exp": time.time() + exp_offset, "scope": list(scope)}
    if client_id:
        payload["client_id"] = client_id
    return f"{_seg({'alg': 'RS256', 'typ': 'JWT'})}.{_seg(payload)}.{'s' * 40}"


def _response(status=200, payload=None, text=""):
    resp = MagicMock()
    resp.status_code = status
    resp.text = text
    resp.json.return_value = payload
    resp.raise_for_status.side_effect = None if status < 400 else RuntimeError(f"HTTP {status}")
    return resp


class _FakeWeb:
    """Giả lập web FireAnt: trang mã -> bundle -> JWT, và restv2 theo path."""

    def __init__(self, token, api=None, bundle_has_token=True):
        self.token = token
        self.api = api or {}
        self.bundle_has_token = bundle_has_token
        self.api_calls = []
        self.page_calls = 0

    def get(self, url, params=None, headers=None, timeout=None):
        if url.endswith("/ma-chung-khoan/FPT"):
            self.page_calls += 1
            return _response(text='<script src="/_next/static/chunks/pages/_app-abc123.js"></script>')
        if "/_app-" in url:
            body = f'var x="{self.token}";' if self.bundle_has_token else "no token here"
            return _response(text=body)
        path = url.split("restv2.fireant.vn", 1)[-1]
        self.api_calls.append((path, (headers or {}).get("Authorization")))
        handler = self.api.get(path)
        if callable(handler):
            return handler(headers)
        return _response(payload=handler if handler is not None else [])


def _fetcher(web: _FakeWeb) -> FireAntFetcher:
    fetcher = FireAntFetcher(timeout=1, min_interval=0, token="")
    fetcher._session = MagicMock()
    fetcher._session.get.side_effect = web.get
    fetcher._session.post.side_effect = AssertionError("FireAnt must only use GET")
    return fetcher


class TestGuestToken(unittest.TestCase):
    def setUp(self) -> None:
        reset_fireant_caches()

    def test_select_prefers_valid_symbols_read_token(self) -> None:
        expired = _jwt(exp_offset=-10)
        no_client = _jwt(client_id=None)
        other_scope = _jwt(scope=("posts-read",))
        good = _jwt()
        token, _exp = select_guest_token([expired, no_client, other_scope, good])
        self.assertEqual(token, good)
        self.assertIsNone(select_guest_token([expired, no_client]))

    def test_discovers_token_from_bundle_and_never_logs_it(self) -> None:
        token = _jwt()
        web = _FakeWeb(token, api={"/symbols/FPT/fundamental": {"pe": 9.7}})
        with self.assertLogs("data_provider.fireant_fetcher", level=logging.INFO) as logs:
            data = _fetcher(web)._get_json("/symbols/FPT/fundamental")
        self.assertEqual(data, {"pe": 9.7})
        self.assertEqual(web.api_calls[0][1], f"Bearer {token}")
        self.assertFalse(any(token in record.getMessage() for record in logs.records))

    def test_401_refreshes_token_exactly_once(self) -> None:
        token = _jwt()
        attempts = []

        def _handler(headers):
            attempts.append(headers["Authorization"])
            return _response(status=401) if len(attempts) == 1 else _response(payload={"ok": True})

        web = _FakeWeb(token, api={"/symbols/TCB/fundamental": _handler})
        self.assertEqual(_fetcher(web)._get_json("/symbols/TCB/fundamental"), {"ok": True})
        self.assertEqual(len(attempts), 2)
        self.assertEqual(web.page_calls, 2)

    def test_repeated_401_marks_source_unavailable(self) -> None:
        web = _FakeWeb(_jwt(), api={"/symbols/TCB/fundamental": lambda h: _response(status=401)})
        fetcher = _fetcher(web)
        with self.assertRaises(FireAntTokenError):
            fetcher._get_json("/symbols/TCB/fundamental")
        self.assertFalse(fetcher.is_available_for_request("daily_data"))

    def test_missing_token_is_cached_as_failure(self) -> None:
        web = _FakeWeb(_jwt(), bundle_has_token=False)
        fetcher = _fetcher(web)
        with self.assertRaises(FireAntTokenError):
            fetcher._get_json("/symbols/FPT/fundamental")
        with self.assertRaises(FireAntTokenError):
            fetcher._get_json("/symbols/FPT/fundamental")
        self.assertEqual(web.page_calls, 1)
        self.assertFalse(fetcher.is_available_for_request("fundamental"))

    def test_token_override_skips_discovery(self) -> None:
        web = _FakeWeb(_jwt(), api={"/symbols/FPT/fundamental": {"pe": 1}})
        fetcher = _fetcher(web)
        fetcher._token_override = "manual-token"
        fetcher._get_json("/symbols/FPT/fundamental")
        self.assertEqual(web.page_calls, 0)
        self.assertEqual(web.api_calls[0][1], "Bearer manual-token")

    def test_no_intraday_capabilities(self) -> None:
        fetcher = FireAntFetcher(token="x")
        self.assertFalse(fetcher.is_available_for_request("realtime_quote"))
        self.assertFalse(fetcher.is_available_for_request("stock_name"))
        self.assertTrue(fetcher.is_available_for_request("daily_data"))


def _quote_row(day, close, adj=1.0, unit=1000.0, **extra):
    row = {
        "date": f"{day}T00:00:00", "priceOpen": close, "priceHigh": close, "priceLow": close,
        "priceClose": close, "dealVolume": 1000.0, "totalVolume": 1200.0,
        "totalValue": 5.0e9, "putthroughValue": 1.0e9, "adjRatio": adj, "unit": unit,
    }
    row.update(extra)
    return row


class TestDailyBars(unittest.TestCase):
    def test_adjusts_split_and_uses_matched_volume_and_value(self) -> None:
        fetcher = FireAntFetcher(token="x")
        rows = [
            # TCB quanh đợt thưởng 50% (GDKHQ 29/10/2026), API trả mới nhất trước.
            _quote_row("2026-10-29", 22.35, adj=1.0),
            _quote_row("2026-10-28", 33.50, adj=1.5),
        ]
        with patch.object(fetcher, "_historical_quotes", return_value=rows):
            df = fetcher.get_daily_data("TCB", start_date="2026-10-01", end_date="2026-10-31")
        self.assertEqual(list(df["close"]), [22333.33, 22350.0])
        self.assertEqual(list(df["volume"]), [1000.0, 1000.0])
        self.assertEqual(list(df["amount"]), [4.0e9, 4.0e9])
        self.assertAlmostEqual(df["pct_chg"].iloc[1], 0.07, places=2)

    def test_index_uses_points_and_total_value(self) -> None:
        fetcher = FireAntFetcher(token="x")
        rows = [_quote_row("2026-11-05", 1740.73, unit=1.0)]
        with patch.object(fetcher, "_historical_quotes", return_value=rows) as mocked:
            df = fetcher.get_daily_data("UPCOMINDEX", start_date="2026-11-01", end_date="2026-11-05")
        self.assertEqual(mocked.call_args[0][0], "UPINDEX")
        self.assertEqual(df["close"].iloc[0], 1740.73)
        self.assertEqual(df["volume"].iloc[0], 1200.0)
        self.assertEqual(df["amount"].iloc[0], 5.0e9)

    def test_unsupported_index_returns_empty_without_request(self) -> None:
        fetcher = FireAntFetcher(token="x")
        with patch.object(fetcher, "_historical_quotes") as mocked:
            df = fetcher.get_daily_data("VN100", start_date="2026-11-01", end_date="2026-11-05")
        mocked.assert_not_called()
        self.assertTrue(df.empty)

    def test_fireant_bars_are_not_persisted(self) -> None:
        self.assertFalse(should_persist_daily_data("FireAntFetcher", "TCB"))


class TestDailyFlow(unittest.TestCase):
    def _rows(self, count=20, prop=1.0e9, buy_count=10.0):
        start = date(2026, 11, 5)
        return [
            _quote_row(
                (start - timedelta(days=i)).isoformat(), 20.0,
                buyForeignValue=3.0e9, sellForeignValue=1.0e9,
                buyForeignQuantity=300.0, sellForeignQuantity=100.0,
                currentForeignRoom=5.0e6, propTradingNetValue=prop if i else None,
                buyCount=buy_count, sellCount=buy_count, buyQuantity=1.0e5, sellQuantity=2.0e5,
            )
            for i in range(count)
        ]

    def test_sessions_and_sums(self) -> None:
        flow = FireAntFetcher.build_daily_flow(self._rows())
        latest = flow["sessions"][0]
        self.assertEqual(latest["date"], "2026-11-05")
        self.assertEqual(latest["foreign_net_value"], 2.0)
        self.assertEqual(latest["foreign_net_volume"], 200)
        # Tự doanh phiên mới nhất chưa công bố: giữ None, không thành 0.
        self.assertIsNone(latest["prop_net_value"])
        self.assertEqual(flow["sums"]["foreign_net_5d"], 10.0)
        self.assertIsNone(flow["sums"]["prop_net_5d"])
        self.assertNotIn("prop_coverage", flow)

    def test_upcom_proprietary_marked_uncertain(self) -> None:
        flow = FireAntFetcher.build_daily_flow(self._rows(), is_upcom=True)
        self.assertEqual(flow["prop_coverage"], "uncertain")
        self.assertNotIn("prop_net_5d", flow["sums"])

    def test_zero_order_count_is_missing(self) -> None:
        flow = FireAntFetcher.build_daily_flow(self._rows(buy_count=0.0))
        self.assertIsNone(flow["sessions"][0]["buy_orders"])
        self.assertIsNone(flow["sessions"][0]["buy_order_volume"])

    def test_period_flows_derived_from_sessions(self) -> None:
        fetcher = FireAntFetcher(token="x")
        with patch.object(fetcher, "get_stock_money_flow_daily", return_value=FireAntFetcher.build_daily_flow(self._rows())):
            result = fetcher.get_stock_money_flow("TCB")
        self.assertEqual(result["period_source"], "fireant_daily")
        self.assertEqual(result["foreign"]["one_week"]["net"], 10.0)
        self.assertEqual(result["foreign"]["one_week"]["to"], "2026-11-05")
        self.assertIn("daily", result)


class TestEvents(unittest.TestCase):
    def test_normalizes_titles_dates_and_insider_side(self) -> None:
        events = [
            {"type": 1, "title": "Cổ tức đợt 1/2024 bằng tiền, tỷ lệ 1.055,1đ/CP",
             "recordDate": "2026-05-19T00:00:00", "registrationDate": "2026-05-20T00:00:00",
             "executionDate": "2026-06-10T00:00:00"},
            {"type": 2, "title": "Cổ tức năm 2025 bằng cổ phiếu, tỷ lệ 100:50",
             "recordDate": "2026-10-29T00:00:00", "registrationDate": "2026-10-30T00:00:00",
             "executionDate": "2027-01-30T00:00:00"},
        ]
        transactions = [
            {"name": "A", "type": 0, "registeredVolume": 800000.0, "executionVolume": 800000.0,
             "executionDate": "2025-10-31T00:00:00"},
            {"name": "B", "type": 1, "registeredVolume": 600000.0, "executionVolume": 520000.0,
             "executionDate": None, "endDate": "2025-09-16T00:00:00"},
        ]
        result = FireAntFetcher.normalize_events(events, transactions)
        dividend = result["dividends"][0]
        self.assertEqual(dividend["ex_date"], "2026-05-19")
        self.assertEqual(dividend["record_date"], "2026-05-20")
        self.assertEqual(dividend["cash_per_share"], 1055.1)
        self.assertEqual(result["share_issuances"][0]["ratio"], 0.5)
        self.assertEqual([r["action"] for r in result["insider_transactions"]], ["buy", "sell"])
        self.assertEqual(result["insider_transactions"][1]["public_date"], "2025-09-16")
        self.assertEqual(result["earnings_releases"], [])

    def test_etf_skips_holder_transactions(self) -> None:
        fetcher = FireAntFetcher(token="x")
        with patch.object(fetcher, "_get_json", return_value=[]) as mocked:
            fetcher.get_corporate_events("E1VFVN30")
        paths = [call.args[0] for call in mocked.call_args_list]
        self.assertEqual(paths, ["/events/search"])


def _fd_row(year, quarter, company_type="General", **values):
    base = {"NetSale": 100.0, "GrossProfit": 40.0, "ProfitAfterTax": 12.0,
            "ParentCompanyShareholderProfitAfterTax": 10.0, "BasicEPS": 5000.0,
            "TotalAsset": 300.0, "TotalDebt": 100.0, "TotalStockHolderEquity": 200.0,
            "CashflowFromOperatingActivity": 15.0, "ROE": 0.2, "ROA": 0.1}
    base.update(values)
    return {"year": year, "quarter": quarter, "companyType": company_type, "financialValues": base}


class TestFinancials(unittest.TestCase):
    def test_corporate_template_and_yoy(self) -> None:
        quarters = [_fd_row(2026, 3, NetSale=120.0, ParentCompanyShareholderProfitAfterTax=11.0), _fd_row(2025, 3)]
        years = [_fd_row(2025, 0)]
        result = normalize_fireant_financials("FPT", quarters, years)
        latest = result["quarters"][0]
        self.assertEqual(result["source"], "fireant")
        self.assertEqual(result["template"], "corporate")
        self.assertEqual(latest["period"], "2026-Q3")
        self.assertEqual(latest["revenue_yoy"], 20.0)
        self.assertEqual(latest["net_profit_parent_yoy"], 10.0)
        self.assertEqual(latest["roe"], 20.0)
        self.assertEqual(latest["liabilities_to_equity"], 0.5)
        # EPS quý của FireAnt là EPS 4 quý: bỏ. EPS năm thì giữ.
        self.assertIsNone(latest["basic_eps"])
        self.assertEqual(result["years"][0]["basic_eps"], 5000.0)

    def test_bank_template_uses_operating_income_and_ratios(self) -> None:
        row = _fd_row(2025, 0, company_type="Bank", TotalOperatingIncome=53.0, CAR=0.1461, NIM=0.038, NPLToLoan=0.0107)
        result = normalize_fireant_financials("TCB", [], [row])
        period = result["years"][0]
        self.assertEqual(result["template"], "bank")
        self.assertEqual(period["revenue"], 53.0)
        self.assertIsNone(period["gross_profit"])
        self.assertEqual(period["bank_ratios"]["car"], 14.61)
        self.assertEqual(period["bank_ratios"]["npl_ratio"], 1.07)

    def test_etf_without_statements_returns_none(self) -> None:
        self.assertIsNone(normalize_fireant_financials("E1VFVN30", [], []))


class TestValuation(unittest.TestCase):
    def test_pb_dropped_when_indicator_pe_is_inconsistent(self) -> None:
        fetcher = FireAntFetcher(token="x")
        fundamental = {"pe": 8.13, "eps": 2694.0, "marketCap": 2.0e14, "sharesOutstanding": 1.0e10,
                       "freeShares": 8.0e9, "beta": 0.81, "foreignOwnership": 0.2073}
        indicators = [{"shortName": "P/E", "value": 5.42}, {"shortName": "P/B", "value": 0.79},
                      {"shortName": "ROE", "value": 15.2}]

        def _get(path, params=None):
            return fundamental if path.endswith("/fundamental") else indicators

        with patch.object(fetcher, "_get_json", side_effect=_get):
            result = fetcher.get_valuation("TCB")
        self.assertEqual(result["pe_ratio"], 8.13)
        self.assertIsNone(result["pb_ratio"])
        self.assertEqual(result["circ_mv"], 1.6e14)
        self.assertEqual(result["foreign_ownership_pct"], 20.73)
        self.assertEqual(result["roe"], 15.2)


def _cfg():
    return SimpleNamespace(
        enable_fundamental_pipeline=True, fundamental_cache_ttl_seconds=0,
        fundamental_stage_timeout_seconds=1.5, fundamental_fetch_timeout_seconds=0.8,
        fundamental_retry_max=1, fundamental_cache_max_entries=16,
    )


class _FireAntStub:
    name = "FireAntFetcher"
    priority = 3

    def __init__(self, valuation=None, events=None, financials=None, daily=None, daily_error=None):
        self._valuation = valuation
        self._events = events
        self._financials = financials
        self._daily = daily
        self._daily_error = daily_error
        self.calls = []

    def get_valuation(self, code):
        self.calls.append("valuation")
        return self._valuation

    def get_corporate_events(self, code):
        self.calls.append("events")
        return self._events

    def get_financial_report(self, code):
        self.calls.append("financials")
        return self._financials

    def get_stock_money_flow(self, code):
        return None

    def get_stock_money_flow_daily(self, code):
        if self._daily_error:
            raise RuntimeError(self._daily_error)
        return self._daily


class _VciStub:
    name = "VciFetcher"
    priority = 0

    def __init__(self, financials=None):
        self._financials = financials

    def get_financial_report(self, code):
        return self._financials


class _FlowStub:
    name = "FiinTradeFetcher"
    priority = -1

    def get_stock_money_flow(self, code):
        return {"stock_code": code, "unit": "VND bn", "foreign": {"today": {"net": 1.0}}}


def _bank_financials(source="vci_iq", car=None):
    ratios = {"nim": 3.65}
    if car:
        ratios["car"] = car
    quarter = {"period": "2026-Q3", "period_type": "quarter", "year": 2026, "quarter": 3,
               "report_date": "2026-09-30", "revenue": 1.0e13, "net_profit_parent": 8.0e12,
               "bank_ratios": ratios}
    year = {"period": "2025", "period_type": "year", "year": 2025, "quarter": None,
            "report_date": "2025-12-31", "revenue": 5.0e13, "net_profit_parent": 2.5e13,
            "bank_ratios": {"nim": 3.8, "car": 14.61} if source == "fireant" else {"nim": 3.8}}
    return {"symbol": "TCB", "source": source, "currency": "VND", "template": "bank",
            "quarters": [quarter], "years": [year], "missing_sections": []}


class TestManagerFallbacks(unittest.TestCase):
    def _ctx(self, *fetchers, quote=None, env=None):
        manager = DataFetcherManager(fetchers=list(fetchers))
        with patch("src.config.get_config", return_value=_cfg()), \
                patch.dict("os.environ", env or {"VCI_FINANCIALS_ENABLED": "true"}), \
                patch.object(manager, "get_realtime_quote", return_value=quote):
            return manager.get_fundamental_context("TCB")

    def test_fireant_fills_missing_valuation_without_overriding(self) -> None:
        quote = SimpleNamespace(pe_ratio=None, pb_ratio=1.2, total_mv=None, circ_mv=None, price=21950.0)
        fireant = _FireAntStub(valuation={"pe_ratio": 8.1, "pb_ratio": 0.79, "total_mv": 2.3e14})
        ctx = self._ctx(fireant, quote=quote)
        data = ctx["valuation"]["data"]
        self.assertEqual(data["pe_ratio"], 8.1)
        self.assertEqual(data["pb_ratio"], 1.2)
        self.assertEqual(data["total_mv"], 2.3e14)
        providers = [item["provider"] for item in ctx["valuation"]["source_chain"]]
        self.assertEqual(providers, ["realtime_quote", "fireant_valuation"])

    def test_fireant_events_used_without_fiintrade(self) -> None:
        events = {"dividends": [{"ex_date": (date.today() - timedelta(days=30)).isoformat(),
                                 "record_date": None, "cash_per_share": 700.0}],
                  "share_issuances": [], "insider_transactions": [], "earnings_releases": []}
        quote = SimpleNamespace(pe_ratio=8.0, pb_ratio=1.0, total_mv=1.0e14, circ_mv=None, price=21950.0)
        ctx = self._ctx(_FireAntStub(events=events), quote=quote, env={"VCI_FINANCIALS_ENABLED": "false"})
        dividend = ctx["earnings"]["data"]["dividend"]
        self.assertEqual(dividend["ttm_cash_dividend_per_share"], 700.0)
        self.assertEqual(ctx["earnings"]["source_chain"][0]["provider"], "fireant_events")

    def test_fireant_financials_used_when_vci_has_none(self) -> None:
        quote = SimpleNamespace(pe_ratio=8.0, pb_ratio=1.0, total_mv=1.0e14, circ_mv=None, price=1.0)
        fireant = _FireAntStub(financials=_bank_financials(source="fireant"))
        ctx = self._ctx(_VciStub(financials=None), fireant, quote=quote)
        report = ctx["earnings"]["data"]["financial_report"]
        self.assertEqual(report["source"], "fireant")
        providers = [item["provider"] for item in ctx["growth"]["source_chain"]]
        self.assertEqual(providers, ["vci_financials", "fireant_financials"])

    def test_bank_car_backfilled_with_period(self) -> None:
        quote = SimpleNamespace(pe_ratio=8.0, pb_ratio=1.0, total_mv=1.0e14, circ_mv=None, price=1.0)
        vci_payload = _bank_financials()
        fireant = _FireAntStub(financials=_bank_financials(source="fireant"))
        ctx = self._ctx(_VciStub(financials=vci_payload), fireant, quote=quote)
        ratios = ctx["earnings"]["data"]["financial_report"]["bank_ratios"]
        self.assertEqual(ratios["car"], 14.61)
        self.assertEqual(ratios["car_period"], "2025")
        # Payload trong cache của VCI không bị sửa / The cached VCI payload is untouched.
        self.assertNotIn("car", vci_payload["quarters"][0]["bank_ratios"])

    def test_no_fireant_calls_when_valuation_complete_and_car_present(self) -> None:
        quote = SimpleNamespace(pe_ratio=8.0, pb_ratio=1.0, total_mv=1.0e14, circ_mv=None, price=1.0)
        fireant = _FireAntStub(events={"dividends": []})
        self._ctx(_VciStub(financials=_bank_financials(car=14.0)), fireant, quote=quote)
        self.assertEqual(fireant.calls, ["events"])

    def test_money_flow_gets_daily_series(self) -> None:
        manager = DataFetcherManager(fetchers=[_FlowStub(), _FireAntStub(daily={"sessions": [{"date": "2026-11-05"}]})])
        result = manager.get_stock_money_flow("TCB")
        self.assertEqual(result["foreign"], {"today": {"net": 1.0}})
        self.assertEqual(result["daily"]["sessions"][0]["date"], "2026-11-05")

    def test_money_flow_survives_fireant_failure(self) -> None:
        manager = DataFetcherManager(fetchers=[_FlowStub(), _FireAntStub(daily_error="boom")])
        result = manager.get_stock_money_flow("TCB")
        self.assertNotIn("daily", result)
        self.assertEqual(result["foreign"], {"today": {"net": 1.0}})


if __name__ == "__main__":
    unittest.main()
