# -*- coding: utf-8 -*-
"""Prompt: dữ liệu phiên Việt Nam và sự kiện doanh nghiệp (nguồn FiinTrade).

Các dòng mới chỉ xuất hiện khi có dữ liệu, để đường SSI (không có các trường này)
không bị thêm N/A vào prompt.
New rows appear only when the data exists, so the SSI path gains no N/A noise.
"""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

try:
    import litellm  # noqa: F401
except ModuleNotFoundError:
    from tests.litellm_stub import ensure_litellm_stub

    ensure_litellm_stub()

from src.analyzer import GeminiAnalyzer

_FAKE_CFG = SimpleNamespace(news_max_age_days=30, news_strategy_profile="medium")


def _analyzer() -> GeminiAnalyzer:
    with patch.object(GeminiAnalyzer, "_init_litellm", return_value=None):
        return GeminiAnalyzer()


def _prompt(context) -> str:
    analyzer = _analyzer()
    with patch("src.analyzer.get_config", return_value=_FAKE_CFG):
        return analyzer._format_prompt(context, "FPT", news_context="news")


class VnSessionPromptTestCase(unittest.TestCase):
    def test_session_rows_render_when_fiintrade_fields_present(self) -> None:
        context = {
            "code": "FPT",
            "stock_name": "FPT",
            "date": "2026-10-21",
            "today": {},
            "realtime": {
                "price": 57400.0,
                "pe_ratio": 10.78,
                "ref_price": 57400.0,
                "ceiling": 61400.0,
                "floor": 53400.0,
                "eps_ttm": 5323.8,
                "roe": 26.47,
                "beta": 0.67,
                "foreign_buy_value": 78.9e9,
                "foreign_sell_value": 252.06e9,
                "foreign_net_value": -173.16e9,
                "foreign_ownership_pct": 27.92,
                "foreign_room_remaining": 359826705.0,
                "put_through_volume": 1366085.0,
                "put_through_value": 83.04e9,
                "bid_ask_imbalance": 0.6,
                "avg_volume_1m": 6066277,
            },
        }
        prompt = _prompt(context)

        self.assertIn("### Vietnam Session Data", prompt)
        self.assertIn("| Ceiling / Floor | 61400.0 / 53400.0", prompt)
        self.assertIn("6.97% to ceiling", prompt)
        self.assertIn("| EPS (TTM) | 5324", prompt)
        self.assertIn("Foreign net (session) | -173.16", prompt)
        self.assertIn("Put-through (negotiated)", prompt)
        self.assertIn("| Top-3 bid share | 60.0%", prompt)

    def test_session_section_absent_for_ssi_only_quote(self) -> None:
        context = {
            "code": "FPT",
            "stock_name": "FPT",
            "date": "2026-10-21",
            "today": {},
            "realtime": {"price": 57400.0},
        }
        prompt = _prompt(context)

        self.assertIn("### Realtime Quote Extras", prompt)
        self.assertNotIn("### Vietnam Session Data", prompt)
        self.assertNotIn("### Corporate Events", prompt)

    def test_corporate_events_section(self) -> None:
        context = {
            "code": "FPT",
            "stock_name": "FPT",
            "date": "2026-10-21",
            "today": {},
            "fundamental_context": {
                "earnings": {
                    "data": {
                        "dividend": {"ttm_cash_dividend_per_share": 2000.0, "ttm_event_count": 2},
                        "share_issuances": [
                            {"method_en": "Bonus Issue", "ex_date": "2026-09-18", "volume": 171401226.0, "ratio": 0.1}
                        ],
                        "earnings_releases": [{"year": 2026, "quarter": 2, "public_date": "2026-08-22"}],
                    }
                },
                "institution": {
                    "data": {
                        "insider_window_days": 90,
                        "insider_transaction_count": 1,
                        "insider_net_shares": -2000.0,
                        "insider_transactions": [
                            {"public_date": "2026-10-10", "name": "Nguyễn Văn A", "action": "sell",
                             "shares_executed": 2000.0, "shares_registered": 5000.0}
                        ],
                    }
                },
            },
        }
        prompt = _prompt(context)

        self.assertIn("### Corporate Events", prompt)
        self.assertIn("1 disclosure(s); net executed shares -2,000", prompt)
        self.assertIn("Nguyễn Văn A sell executed 2,000 / registered 5,000", prompt)
        self.assertIn("Share issuance: Bonus Issue (ex-date 2026-09-18, 171,401,226 shares, ratio 10.00%)", prompt)
        self.assertIn("Latest earnings release: Q2/2026 published 2026-08-22", prompt)


def _financial_context(report, growth=None):
    return {
        "code": "FPT",
        "stock_name": "FPT",
        "date": "2026-11-05",
        "today": {},
        "fundamental_context": {
            "earnings": {"data": {"financial_report": report}},
            "growth": {"data": growth or {}},
        },
    }


class FinancialReportPromptTestCase(unittest.TestCase):
    """Bảng BCTC (Vietcap IQ) trong prompt / Financial statements table in the prompt."""

    def test_amounts_are_formatted_in_billions_with_period_and_growth(self) -> None:
        report = {
            "period": "2026-Q3", "report_date": "2026-09-30", "public_date": "2026-10-29",
            "revenue": 13754159003395.0, "net_profit_parent": 2723122579228.0,
            "operating_cash_flow": -2097643895402.0, "roe": 26.02, "template": "corporate",
            "total_assets": 7.5329e13, "equity": 4.4039e13,
            "financial_reports": [
                {"period": "2026-Q3", "revenue": 13754159003395.0, "revenue_yoy": -20.05,
                 "net_profit_parent": 2723122579228.0, "net_profit_parent_yoy": 11.84},
            ],
        }
        growth = {"revenue_yoy": -20.05, "net_profit_yoy": 11.84, "gross_margin": 31.0,
                  "liabilities_to_equity": 0.71, "yoy_basis": "same_quarter_prior_year"}

        prompt = _prompt(_financial_context(report, growth))

        self.assertIn("| Latest reporting period | 2026-Q3 (period end 2026-09-30, published 2026-10-29) |", prompt)
        self.assertIn("| Revenue | 13,754.2 bn VND |", prompt)
        # Giữ dấu âm của dòng tiền / Negative cash flow keeps its sign
        self.assertIn("| Operating cash flow | -2,097.6 bn VND |", prompt)
        self.assertIn("| ROE | 26.02% | TTM |", prompt)
        self.assertIn("| Revenue growth (YoY) | -20.05% | vs same quarter last year |", prompt)
        self.assertIn("| Gross margin | 31.0% |", prompt)
        self.assertIn("| Liabilities / equity | 0.71x |", prompt)
        self.assertIn("| 2026-Q3 | 13,754.2 bn VND | -20.05% | 2,723.1 bn VND | +11.84% |", prompt)
        # Không còn in số thô / Raw numbers are no longer printed
        self.assertNotIn("13754159003395", prompt)

    def test_scope_change_warning_adds_caveat_and_marks_history(self) -> None:
        report = {
            "period": "2026-Q3", "report_date": "2026-09-30", "revenue": 1.3754e13,
            "net_profit_parent": 2.723e12, "roe": 26.02, "template": "corporate",
            "financial_reports": [
                {"period": "2026-Q3", "revenue": 1.3754e13, "revenue_yoy": -20.05,
                 "net_profit_parent": 2.723e12, "net_profit_parent_yoy": 11.84,
                 "yoy_warning": "scope_change_suspected"},
                {"period": "2025-Q4", "revenue": 2.0225e13, "revenue_yoy": 14.87,
                 "net_profit_parent": 2.51e12, "net_profit_parent_yoy": 19.8, "yoy_warning": None},
            ],
        }
        growth = {"revenue_yoy": -20.05, "net_profit_yoy": 11.84, "yoy_basis": "same_quarter_prior_year",
                  "yoy_warning": "scope_change_suspected", "yoy_note": "Suspected consolidation-scope change"}

        prompt = _prompt(_financial_context(report, growth))

        self.assertIn(
            "| Revenue growth (YoY) | -20.05% | vs same quarter last year; ⚠️ not like-for-like, see note below |",
            prompt,
        )
        self.assertIn("| ⚠️ YoY caveat | Suspected consolidation-scope change | |", prompt)
        self.assertIn("| 2026-Q3 ⚠️ | 13,754.0 bn VND |", prompt)
        self.assertIn("| 2025-Q4 | 20,225.0 bn VND |", prompt)
        self.assertIn("⚠️ = YoY suspected not like-for-like", prompt)

    def test_bank_template_uses_operating_income_label_and_bank_metrics(self) -> None:
        report = {
            "period": "2026-Q3", "report_date": "2026-09-30", "revenue": 1.6588e13,
            "net_profit_parent": 7.943e12, "roe": 15.22, "template": "bank",
            "bank_ratios": {"nim": 3.65, "npl_ratio": 1.27, "casa_ratio": 32.53},
        }

        prompt = _prompt(_financial_context(report, {"revenue_yoy": 16.47}))

        self.assertIn("| Total operating income | 16,588.0 bn VND |", prompt)
        self.assertIn("| Total operating income growth (YoY) | +16.47% |", prompt)
        self.assertIn("| Bank metrics | NIM 3.65%, NPL 1.27%, CASA 32.53% | TTM |", prompt)
        self.assertNotIn("| Gross margin |", prompt)

    def test_missing_statements_keep_na_rows_and_no_optional_rows(self) -> None:
        prompt = _prompt(_financial_context({"report_date": "2025-12-31"}))

        self.assertIn("| Latest reporting period | 2025-12-31 |", prompt)
        self.assertIn("| Revenue | N/A |", prompt)
        self.assertNotIn("growth (YoY)", prompt)
        self.assertNotIn("Recent quarters", prompt)
        self.assertIn("Never make it up", prompt)


if __name__ == "__main__":
    unittest.main()
