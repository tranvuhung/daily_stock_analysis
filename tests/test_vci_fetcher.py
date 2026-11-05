# -*- coding: utf-8 -*-
"""VciFetcher：越南日线与代码表。

Mock 只打在 HTTP 边界（``requests.Session``），归一化、清洗和指标计算都跑真实
代码路径，避免测试绕过真正有风险的那一层。
"""

import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pandas as pd

from data_provider import vci_fetcher as module
from data_provider.vci_fetcher import VciFetcher

# 取自真实接口响应（HPG，2026-09-15 ~ 2026-09-17）。
# t 是 epoch 秒的字符串，accumulatedValue 的单位是百万越南盾。
_REAL_PAYLOAD = [
    {
        "symbol": "HPG",
        "o": [21000, 21200, 20800],
        "h": [21200, 21250, 21200],
        "l": [21000, 20950, 20750],
        "c": [21200, 20950, 21100],
        "v": [11937200, 12277500, 1943100],
        "t": ["1789430400", "1789516800", "1789603200"],
        "accumulatedVolume": [11937200, 12277500, 1943100],
        "accumulatedValue": [251826.29, 258430.505, 40646.78],
    }
]


def _response(payload, status=200):
    response = MagicMock()
    response.status_code = status
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


class VciDailyDataTestCase(unittest.TestCase):
    def setUp(self):
        module.reset_symbols_cache()
        self.fetcher = VciFetcher(min_interval=0.0)

    def test_normalizes_parallel_arrays_into_standard_columns(self):
        with patch.object(
            self.fetcher._session, "post", return_value=_response(_REAL_PAYLOAD)
        ):
            df = self.fetcher.get_daily_data("HPG", start_date="2026-09-01", end_date="2026-09-17")

        self.assertEqual(len(df), 3)
        self.assertEqual(list(df["close"]), [21200, 20950, 21100])
        self.assertEqual(
            [str(value.date()) for value in df["date"]],
            ["2026-09-15", "2026-09-16", "2026-09-17"],
        )

    def test_amount_is_converted_from_million_vnd_to_vnd(self):
        # accumulatedValue 是百万盾；不换算的话 amount 会比真实成交额小 100 万倍
        with patch.object(
            self.fetcher._session, "post", return_value=_response(_REAL_PAYLOAD)
        ):
            df = self.fetcher.get_daily_data("HPG", start_date="2026-09-01", end_date="2026-09-17")

        self.assertAlmostEqual(df["amount"].iloc[0], 251826.29 * 1_000_000, places=2)
        # 成交额量级应当与 成交量 × 价格 相符（同一数量级内）
        implied = df["volume"].iloc[0] * df["close"].iloc[0]
        self.assertLess(abs(df["amount"].iloc[0] - implied) / implied, 0.1)

    def test_empty_series_raises_so_manager_can_fall_back(self):
        from data_provider.base import DataFetchError

        with patch.object(self.fetcher._session, "post", return_value=_response([])):
            with self.assertRaises(DataFetchError):
                self.fetcher.get_daily_data("HPG", start_date="2026-09-01", end_date="2026-09-17")

    def test_error_envelope_is_surfaced(self):
        from data_provider.base import DataFetchError

        payload = {"error": True, "message": "Invalid params", "code": 400}
        with patch.object(self.fetcher._session, "post", return_value=_response(payload)):
            with self.assertRaises(DataFetchError):
                self.fetcher.get_daily_data("HPG", start_date="2026-09-01", end_date="2026-09-17")

    def test_request_asks_for_a_single_symbol_only(self):
        # 已实测：传多个 symbol 时接口返回 []，所以每次只能查一个
        with patch.object(
            self.fetcher._session, "post", return_value=_response(_REAL_PAYLOAD)
        ) as post:
            self.fetcher.get_daily_data("HPG", start_date="2026-09-01", end_date="2026-09-17")

        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["symbols"], ["HPG"])
        self.assertEqual(payload["timeFrame"], "ONE_DAY")
        self.assertGreater(payload["countBack"], 0)

    def test_start_date_trims_rows_returned_by_count_back(self):
        # countBack 只能"往回数 N 根"，无法表达起始日，因此要在客户端裁剪
        with patch.object(
            self.fetcher._session, "post", return_value=_response(_REAL_PAYLOAD)
        ):
            df = self.fetcher.get_daily_data(
                "HPG", start_date="2026-09-16", end_date="2026-09-17"
            )
        self.assertEqual(len(df), 2)
        self.assertEqual(str(df["date"].iloc[0].date()), "2026-09-16")


class VciSymbolTestCase(unittest.TestCase):
    def setUp(self):
        module.reset_symbols_cache()
        self.fetcher = VciFetcher(min_interval=0.0)

    def test_index_symbols_keep_provider_casing(self):
        # 已实测：HNXINDEX 返回空，HNXIndex 才有数据
        self.assertEqual(VciFetcher.to_provider_symbol("hnxindex"), "HNXIndex")
        self.assertEqual(VciFetcher.to_provider_symbol("HNXINDEX"), "HNXIndex")
        # Mã chuẩn UPCOMINDEX; VCI gọi chỉ số UPCoM là HNXUpcomIndex.
        self.assertEqual(VciFetcher.to_provider_symbol("upcom"), "HNXUpcomIndex")
        self.assertEqual(VciFetcher.to_provider_symbol("UPCOMINDEX"), "HNXUpcomIndex")
        self.assertEqual(VciFetcher.to_provider_symbol("vnindex"), "VNINDEX")

    def test_dot_vn_suffix_is_stripped(self):
        self.assertEqual(VciFetcher.to_provider_symbol("HPG.VN"), "HPG")
        self.assertEqual(VciFetcher.to_provider_symbol("hpg"), "HPG")

    def test_stock_name_prefers_vietnamese_short_name(self):
        records = [
            {
                "symbol": "HPG",
                "board": "HSX",
                "organShortName": "Hòa Phát",
                "organName": "Công ty Cổ phần Tập đoàn Hòa Phát",
                "enOrganName": "Hoa Phat Group Joint Stock Company",
            }
        ]
        with patch.object(self.fetcher._session, "get", return_value=_response(records)):
            self.assertEqual(self.fetcher.get_stock_name("HPG"), "Hòa Phát")

    def test_symbol_table_is_cached_across_calls(self):
        records = [{"symbol": "HPG", "organShortName": "Hòa Phát"}]
        with patch.object(
            self.fetcher._session, "get", return_value=_response(records)
        ) as get:
            self.fetcher.get_stock_name("HPG")
            self.fetcher.get_stock_name("HPG")
        self.assertEqual(get.call_count, 1)

    def test_unknown_symbol_returns_none_instead_of_raising(self):
        with patch.object(self.fetcher._session, "get", return_value=_response([])):
            self.assertIsNone(self.fetcher.get_stock_name("ZZZ"))

    def test_symbol_table_failure_is_fail_open(self):
        with patch.object(
            self.fetcher._session, "get", side_effect=RuntimeError("upstream down")
        ):
            self.assertIsNone(self.fetcher.get_stock_name("HPG"))
            self.assertEqual(self.fetcher.get_symbol_records(), [])

    def test_index_name_does_not_require_symbol_table(self):
        with patch.object(
            self.fetcher._session, "get", side_effect=AssertionError("不应发起请求")
        ):
            self.assertEqual(self.fetcher.get_stock_name("VNINDEX"), "VNINDEX")


class VciIndexRealtimeTestCase(unittest.TestCase):
    """指数实时行情由最新日线推导。

    SSI 的全市场快照按交易所返回成分股，不含 VNINDEX / VN30，因此指数在实时
    链路上没有来源，``/stocks/{code}/quote`` 会 404。这里覆盖 VCI 的兜底。
    """

    def setUp(self):
        module.reset_symbols_cache()
        self.fetcher = VciFetcher(min_interval=0.0)

    def _index_payload(self):
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        return [
            {
                "symbol": "VNINDEX",
                "o": [1810.0, 1822.0],
                "h": [1816.0, 1840.0],
                "l": [1805.0, 1820.0],
                "c": [1822.0, 1838.69],
                "v": [500000000, 520000000],
                # Timestamp tính lùi từ hôm nay để nến luôn nằm trong khoảng ngày được lọc
                "t": [
                    str(int((today - timedelta(days=1)).timestamp())),
                    str(int(today.timestamp())),
                ],
                "accumulatedValue": [20000.0, 21000.0],
            }
        ]

    def test_index_quote_is_derived_from_latest_daily_bar(self):
        with patch.object(
            self.fetcher._session, "post", return_value=_response(self._index_payload())
        ):
            quote = self.fetcher.get_realtime_quote("VNINDEX")

        self.assertIsNotNone(quote)
        self.assertEqual(quote.code, "VNINDEX")
        self.assertEqual(quote.market, "vn")
        self.assertEqual(quote.price, 1838.69)
        self.assertEqual(quote.pre_close, 1822.0)
        self.assertAlmostEqual(quote.change_pct, 0.92, places=2)
        # 由日线推导，必须带上该日线的时间戳，交给上层判定 is_stale，
        # 不能把隔夜数据当成实时行情。
        self.assertTrue(quote.provider_timestamp)

    def test_index_alias_is_accepted(self):
        with patch.object(
            self.fetcher._session, "post", return_value=_response(self._index_payload())
        ):
            self.assertIsNotNone(self.fetcher.get_realtime_quote("vnindex"))

    def test_non_index_codes_are_left_to_ssi(self):
        with patch.object(
            self.fetcher._session, "post", side_effect=AssertionError("不应发起请求")
        ):
            self.assertIsNone(self.fetcher.get_realtime_quote("HPG"))

    def test_empty_series_returns_none_instead_of_raising(self):
        with patch.object(self.fetcher._session, "post", return_value=_response([])):
            self.assertIsNone(self.fetcher.get_realtime_quote("VNINDEX"))


class VciNormalizeEdgeCaseTestCase(unittest.TestCase):
    def test_empty_frame_returns_standard_columns(self):
        from data_provider.base import STANDARD_COLUMNS

        fetcher = VciFetcher(min_interval=0.0)
        out = fetcher._normalize_data(pd.DataFrame(), "HPG")
        self.assertTrue(out.empty)
        self.assertEqual(list(out.columns), STANDARD_COLUMNS)


# ----------------------------------------------------------------------
# BCTC Vietcap IQ / Vietcap IQ financial statements
# Số lấy từ response thật (FPT, TCB; tỷ đồng nhân 1e9), rút gọn còn các mã đang dùng.
# Values from real responses (FPT, TCB), trimmed to the codes in use.
# ----------------------------------------------------------------------
_BN = 1e9


def _is_row(year, quarter, revenue, gross, npat, parent, eps, public="2026-10-29T00:00:00", **extra):
    row = {
        "organCode": "FPT", "ticker": "FPT", "yearReport": year, "lengthReport": quarter,
        "publicDate": public, "isa3": revenue * _BN, "isa5": gross * _BN,
        "isa16": npat * 1.2 * _BN, "isa20": npat * _BN, "isa22": parent * _BN, "isa23": eps,
        # Mẫu DN thường vẫn có mã ngân hàng/bảo hiểm = 0 / Other templates' codes are 0
        "isb27": 0, "isb38": 0, "isi64": 0, "iss42": 0,
    }
    row.update(extra)
    return row


_FPT_STATEMENTS = {
    "INCOME_STATEMENT": {
        "quarters": [
            _is_row(2025, 3, 17204, 6517, 2900, 2435, 1429.0),
            _is_row(2026, 3, 13754, 4264, 2729, 2723, 1174.0),
        ],
        "years": [
            _is_row(2024, 5, 62849, 23698, 9427, 7857, 4292.0),
            _is_row(2025, 5, 70113, 25889, 11232, 9376, 5216.0),
        ],
    },
    "BALANCE_SHEET": {
        "quarters": [
            {"yearReport": 2026, "lengthReport": 3, "bsa53": 75329 * _BN, "bsa54": 31290 * _BN, "bsa78": 44039 * _BN},
        ],
        "years": [
            {"yearReport": 2025, "lengthReport": 5, "bsa53": 88142 * _BN, "bsa54": 44394 * _BN, "bsa78": 43748 * _BN},
        ],
    },
    "CASH_FLOW": {
        "quarters": [{"yearReport": 2026, "lengthReport": 3, "cfa18": 2098 * _BN, "cfa26": -1771 * _BN, "cfa34": -1806 * _BN}],
        "years": [{"yearReport": 2025, "lengthReport": 5, "cfa18": 10136 * _BN}],
    },
}
_FPT_STATISTICS = [
    {"yearReport": 2026, "quarter": 3, "roe": 0.2601821724, "roa": 0.1346453811},
    {"yearReport": 2025, "quarter": 5, "roe": 0.2829, "roa": 0.14},
]


def _iq_router(statements, statistics, fail=()):
    """``session.get`` giả theo URL; section trong ``fail`` trả HTTP lỗi."""

    def _get(url, timeout=None):
        for section in ("INCOME_STATEMENT", "BALANCE_SHEET", "CASH_FLOW"):
            if f"section={section}" in url:
                if section in fail:
                    raise module.requests.HTTPError(f"{section} 500")
                return _response({"successful": True, "data": statements[section]})
        if url.endswith("/statistics-financial"):
            if "STATISTICS" in fail:
                raise module.requests.HTTPError("statistics 500")
            return _response({"successful": True, "data": statistics})
        raise AssertionError(f"unexpected url {url}")

    return _get


def _q(year, quarter, revenue_yoy, profit_yoy, total_assets):
    return {"year": year, "quarter": quarter, "period": f"{year}-Q{quarter}",
            "revenue_yoy": revenue_yoy, "net_profit_parent_yoy": profit_yoy,
            "total_assets": total_assets, "yoy_warning": None}


def _flagged(periods):
    return [p["period"] for p in periods if p.get("yoy_warning")]


class VciScopeChangeFlagTestCase(unittest.TestCase):
    """Cờ nghi đổi phạm vi hợp nhất / Suspected consolidation-scope change flag."""

    def test_fpt_like_divestment_flags_quarters_after_break_and_that_year(self) -> None:
        # Số thật FPT: Q1/2026 YoY doanh thu 14.87 -> -22.28, tổng tài sản -22%.
        # Real FPT pattern: revenue YoY 14.87 -> -22.28 while total assets drop 22%.
        quarters = [
            _q(2026, 3, -20.05, 11.84, 75.3), _q(2026, 2, -17.06, 13.74, 74.0),
            _q(2026, 1, -22.28, 14.40, 70.0), _q(2025, 4, 14.87, 19.80, 90.0),
            _q(2025, 3, 8.19, 16.56, 86.0),
        ]
        years = [{"year": 2025, "period": "2025"}, {"year": 2026, "period": "2026"}]

        module._flag_scope_change(quarters, years)

        self.assertEqual(_flagged(quarters), ["2026-Q3", "2026-Q2", "2026-Q1"])
        self.assertEqual(_flagged(years), ["2026"])
        self.assertEqual(quarters[0]["yoy_warning"], module.YOY_SCOPE_CHANGE_WARNING)

    def test_cyclical_swing_without_asset_shift_is_not_flagged(self) -> None:
        # Mã chu kỳ: YoY nhảy mạnh nhưng tổng tài sản chỉ đổi vài %.
        # Cyclical: big YoY swing while total assets barely move.
        quarters = [_q(2025, 2, -9.21, 28.24, 105.8), _q(2025, 1, 22.0, 15.0, 100.0)]

        module._flag_scope_change(quarters, [])

        self.assertEqual(_flagged(quarters), [])

    def test_asset_move_opposite_to_jump_is_not_a_break(self) -> None:
        quarters = [_q(2024, 3, -25.0, 10.0, 115.4), _q(2024, 2, 14.8, 12.0, 100.0)]

        module._flag_scope_change(quarters, [])

        self.assertEqual(_flagged(quarters), [])

    def test_break_without_revenue_profit_divergence_is_not_flagged(self) -> None:
        # Doanh thu và lợi nhuận cùng giảm: suy giảm thật, không gắn cờ.
        # Revenue and profit both fall: a real downturn, not flagged.
        quarters = [_q(2026, 1, -22.0, -30.0, 70.0), _q(2025, 4, 15.0, 10.0, 90.0)]

        module._flag_scope_change(quarters, [])

        self.assertEqual(_flagged(quarters), [])

    def test_flag_stops_once_base_period_is_after_the_break(self) -> None:
        # Từ quý thứ 5 sau điểm gãy, gốc so sánh đã cùng phạm vi.
        # From the 5th quarter after the break the base is like-for-like.
        quarters = [
            _q(2027, 1, -18.0, 12.0, 74.0), _q(2026, 4, -19.0, 12.0, 73.0),
            _q(2026, 3, -20.0, 12.0, 72.0), _q(2026, 2, -20.0, 12.0, 71.0),
            _q(2026, 1, -22.0, 14.0, 70.0), _q(2025, 4, 15.0, 19.0, 90.0),
        ]

        module._flag_scope_change(quarters, [])

        self.assertEqual(_flagged(quarters), ["2026-Q4", "2026-Q3", "2026-Q2", "2026-Q1"])

    def test_missing_values_do_not_raise(self) -> None:
        quarters = [_q(2026, 1, None, 14.0, 70.0), _q(2025, 4, 15.0, None, None)]

        module._flag_scope_change(quarters, [])

        self.assertEqual(_flagged(quarters), [])


class VciFinancialNormalizeTestCase(unittest.TestCase):
    def test_corporate_latest_quarter_fields_and_units(self):
        payload = module.normalize_vci_financials("FPT", _FPT_STATEMENTS, _FPT_STATISTICS)

        self.assertEqual(payload["template"], "corporate")
        self.assertEqual(payload["currency"], "VND")
        latest = payload["quarters"][0]
        self.assertEqual(latest["period"], "2026-Q3")
        self.assertEqual(latest["report_date"], "2026-09-30")
        self.assertEqual(latest["public_date"], "2026-10-29")
        self.assertEqual(latest["revenue"], 13754 * _BN)
        self.assertEqual(latest["net_profit_parent"], 2723 * _BN)
        self.assertEqual(latest["operating_cash_flow"], 2098 * _BN)
        self.assertEqual(latest["total_assets"], 75329 * _BN)
        self.assertEqual(latest["equity"], 44039 * _BN)
        # Tỷ lệ theo đơn vị % / Ratios in percent units
        self.assertEqual(latest["roe"], 26.02)
        self.assertEqual(latest["gross_margin"], 31.0)
        self.assertEqual(latest["liabilities_to_equity"], 0.71)
        # Quý so cùng quý năm trước: 13754 / 17204 - 1 / Quarter vs same quarter last year
        self.assertEqual(latest["revenue_yoy"], -20.05)
        self.assertEqual(latest["net_profit_parent_yoy"], 11.83)

    def test_years_are_newest_first_with_prior_year_growth(self):
        payload = module.normalize_vci_financials("FPT", _FPT_STATEMENTS, _FPT_STATISTICS)

        self.assertEqual([p["period"] for p in payload["years"]], ["2025", "2024"])
        self.assertEqual(payload["years"][0]["report_date"], "2025-12-31")
        self.assertEqual(payload["years"][0]["revenue_yoy"], 11.56)
        # Năm đầu chuỗi không có kỳ so sánh / No base period for the oldest year
        self.assertIsNone(payload["years"][1]["revenue_yoy"])

    def test_bank_template_uses_total_operating_income_and_bank_ratios(self):
        bank_row = _is_row(2026, 3, 0, 0, 8337, 7943, 0.0, isb27=11700 * _BN, isb38=16588 * _BN)
        statements = {"INCOME_STATEMENT": {"quarters": [bank_row], "years": []}}
        statistics = [{
            "yearReport": 2026, "quarter": 3, "roe": 0.1522, "netInterestMargin": 0.036482293,
            "npl": 0.0127212867, "casaRatio": 0.3253, "cir": -0.3192267289,
            "loansLossReservesToNPLs": -1.0709637921, "car": 0,
        }]

        latest = module.normalize_vci_financials("TCB", statements, statistics)["quarters"][0]

        self.assertEqual(latest["revenue"], 16588 * _BN)
        self.assertIsNone(latest["gross_profit"])
        self.assertIsNone(latest["gross_margin"])
        # EPS quý = 0 nghĩa là không công bố / Quarterly EPS of 0 means not reported
        self.assertIsNone(latest["basic_eps"])
        ratios = latest["bank_ratios"]
        self.assertEqual(ratios["nim"], 3.65)
        # Dấu âm theo quy ước hạch toán -> trị tuyệt đối / Accounting sign -> absolute
        self.assertEqual(ratios["cost_to_income"], 31.92)
        self.assertEqual(ratios["npl_coverage"], 107.1)
        # CAR = 0 là thiếu số, không đưa vào / A zero CAR means missing
        self.assertNotIn("car", ratios)

    def test_insurer_with_other_income_is_not_detected_as_bank(self):
        # Mẫu bảo hiểm cũng có isb34 (thu nhập khác) / Insurers also carry isb34
        row = _is_row(2026, 3, 0, 0, 835, 824, 1110.0, isb34=590 * _BN, isi64=9856 * _BN)
        statements = {"INCOME_STATEMENT": {"quarters": [row], "years": []}}

        payload = module.normalize_vci_financials("BVH", statements, None)

        self.assertEqual(payload["template"], "insurance")
        self.assertEqual(payload["quarters"][0]["revenue"], 9856 * _BN)
        self.assertIn("STATISTICS", payload["missing_sections"])

    def test_growth_is_none_when_base_period_is_not_positive(self):
        self.assertIsNone(module._growth_pct(100.0, -50.0))
        self.assertIsNone(module._growth_pct(100.0, 0.0))
        self.assertIsNone(module._growth_pct(None, 10.0))

    def test_no_income_statement_periods_returns_none(self):
        statements = {"INCOME_STATEMENT": {"quarters": [], "years": []}}
        self.assertIsNone(module.normalize_vci_financials("E1VFVN30", statements, None))


class VciFinancialReportTestCase(unittest.TestCase):
    def setUp(self):
        module.reset_financials_cache()
        self.fetcher = VciFetcher(min_interval=0.0)
        self.env = patch.dict("os.environ", {"VCI_FINANCIALS_ENABLED": "true"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(module.reset_financials_cache)

    def test_fetches_three_sections_and_statistics_then_caches(self):
        with patch.object(
            self.fetcher._session, "get", side_effect=_iq_router(_FPT_STATEMENTS, _FPT_STATISTICS)
        ) as mocked:
            first = self.fetcher.get_financial_report("FPT")
            second = self.fetcher.get_financial_report("fpt.vn")

        self.assertEqual(mocked.call_count, 4)
        self.assertIs(first, second)
        self.assertEqual(first["quarters"][0]["period"], "2026-Q3")
        self.assertEqual(first["missing_sections"], [])
        urls = [call.args[0] for call in mocked.call_args_list]
        self.assertTrue(all(url.startswith(module.VCI_IQ_BASE_URL) and "/company/FPT/" in url for url in urls))

    def test_secondary_section_failure_is_fail_open(self):
        with patch.object(
            self.fetcher._session, "get",
            side_effect=_iq_router(_FPT_STATEMENTS, _FPT_STATISTICS, fail=("CASH_FLOW", "STATISTICS")),
        ):
            payload = self.fetcher.get_financial_report("FPT")

        self.assertEqual(payload["missing_sections"], ["CASH_FLOW", "STATISTICS"])
        latest = payload["quarters"][0]
        self.assertEqual(latest["revenue"], 13754 * _BN)
        self.assertIsNone(latest["operating_cash_flow"])
        self.assertIsNone(latest["roe"])

    def test_income_statement_failure_returns_none_and_is_cached_briefly(self):
        with patch.object(
            self.fetcher._session, "get",
            side_effect=_iq_router(_FPT_STATEMENTS, _FPT_STATISTICS, fail=("INCOME_STATEMENT",)),
        ) as mocked:
            self.assertIsNone(self.fetcher.get_financial_report("FPT"))
            self.assertIsNone(self.fetcher.get_financial_report("FPT"))

        # Lần hai trúng cache lỗi, không gọi lại / The second call hits the failure cache
        self.assertEqual(mocked.call_count, 1)

    def test_disabled_flag_and_index_codes_skip_network(self):
        with patch.object(self.fetcher._session, "get") as mocked:
            self.assertIsNone(self.fetcher.get_financial_report("VNINDEX"))
            with patch.dict("os.environ", {"VCI_FINANCIALS_ENABLED": "false"}):
                self.assertIsNone(self.fetcher.get_financial_report("FPT"))
        mocked.assert_not_called()

    def test_unsuccessful_envelope_is_treated_as_failure(self):
        with patch.object(
            self.fetcher._session, "get",
            return_value=_response({"successful": False, "msg": "not found", "data": None}),
        ):
            self.assertIsNone(self.fetcher.get_financial_report("XXXX"))


if __name__ == "__main__":
    unittest.main()
