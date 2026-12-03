# -*- coding: utf-8 -*-
"""Test ``CustomerAnalysisService`` (giai đoạn 3 API theo khách) trên DB SQLite tạm."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

import pytest

from src.schemas.backoffice import BackofficePosition
from src.services.customer_analysis_service import (
    CUSTOMER_DISCLAIMER,
    CustomerAnalysisService,
    disclaimer_payload,
    personal_view,
)
from src.storage import AnalysisHistory, DatabaseManager

TODAY = date(2026, 12, 3)


@pytest.fixture
def db(tmp_path):
    DatabaseManager.reset_instance()
    manager = DatabaseManager(db_url=f"sqlite:///{tmp_path / 'customer_analysis.db'}")
    yield manager
    DatabaseManager.reset_instance()


def add_record(db, code, created_at, *, score=60, stop_loss=24390.0, report_type="full"):
    with db.session_scope() as session:
        row = AnalysisHistory(
            query_id=f"q-{code}-{created_at:%Y%m%d%H%M}",
            code=code,
            name="Mã thử",
            report_type=report_type,
            sentiment_score=score,
            operation_advice="Nắm giữ",
            trend_prediction="Đi ngang",
            analysis_summary="Tóm tắt thử",
            ideal_buy=26000.0,
            secondary_buy=None,
            stop_loss=stop_loss,
            take_profit=30000.0,
            created_at=created_at,
        )
        session.add(row)
        session.flush()
        return int(row.id)


def make_service(db):
    return CustomerAnalysisService(db, today=lambda: TODAY)


def test_latest_summary_picks_newest_record(db):
    add_record(db, "HPG", datetime(2026, 11, 20, 15, 0), score=40)
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 0), score=65)
    summary = make_service(db).latest_summary("hpg")
    assert summary["sentiment_score"] == 65
    assert summary["operation_advice"] == "Nắm giữ"
    assert summary["analyzed_at"].startswith("2026-12-02T15:00:00")
    assert "raw_result" not in summary and "context_snapshot" not in summary


def test_report_older_than_window_is_treated_as_missing(db):
    add_record(db, "HPG", datetime(2026, 10, 1, 15, 0))
    assert make_service(db).latest_summary("HPG") is None
    assert make_service(db).report("HPG") is None


def test_report_for_specific_date(db):
    add_record(db, "HPG", datetime(2026, 11, 25, 15, 0), score=41)
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 0), score=65)
    assert make_service(db).report("HPG", date(2026, 11, 25))["sentiment_score"] == 41
    assert make_service(db).report("HPG", date(2026, 11, 26)) is None


def test_report_reads_legacy_vn_suffix_code(db):
    add_record(db, "FPT.VN", datetime(2026, 12, 1, 15, 0), score=55)
    assert make_service(db).latest_summary("FPT")["sentiment_score"] == 55


def test_report_price_levels_use_numeric_columns(db):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 0))
    report = make_service(db).report("HPG")
    assert report["price_levels"] == {
        "ideal_buy": "26000.0", "secondary_buy": None, "stop_loss": "24390.0", "take_profit": "30000.0",
    }
    assert report["analysis_summary"] == "Tóm tắt thử"
    # Bản ghi không có raw_result: không dựng được Markdown nhưng phần còn lại vẫn trả.
    assert report["markdown"] is None


def test_market_review_rows_are_not_reports(db):
    add_record(db, "HPG", datetime(2026, 12, 2, 15, 0), report_type="market_review")
    assert make_service(db).latest_summary("HPG") is None


def position(**overrides):
    data = dict(sub_account="0000011", symbol="HPG", total_qty=Decimal("5000"), available_qty=Decimal("3000"),
                avg_cost=Decimal("25350"), market_price=Decimal("27100"), unrealized_pnl=Decimal("8750000"))
    data.update(overrides)
    return BackofficePosition(**data)


def test_personal_view_computes_pnl_and_stop_loss_distance():
    view = personal_view(position(), "24390")
    assert view["pnl_pct"] == "6.90"
    assert view["distance_to_stop_loss_pct"] == "10.00"


def test_personal_view_negative_when_price_below_stop_loss():
    assert personal_view(position(market_price=Decimal("24000")), "24390")["distance_to_stop_loss_pct"] == "-1.63"


@pytest.mark.parametrize("stop", [None, "", "25.000-25.500", "abc", "0", "-5"])
def test_personal_view_without_usable_stop_loss(stop):
    assert personal_view(position(), stop)["distance_to_stop_loss_pct"] is None


def test_personal_view_none_when_not_held_and_zero_cost_safe():
    assert personal_view(None, "24390") is None
    assert personal_view(position(avg_cost=Decimal("0")), None)["pnl_pct"] is None


def test_disclaimer_is_draft_and_says_not_advice():
    payload = disclaimer_payload()
    assert payload["text"] == CUSTOMER_DISCLAIMER
    assert payload["version"].startswith("draft-")
    assert "không phải là lời khuyên đầu tư" in CUSTOMER_DISCLAIMER
    assert "tự chịu trách nhiệm" in CUSTOMER_DISCLAIMER
