# -*- coding: utf-8 -*-
"""Báo cáo phân tích tiếng Việt không được còn chữ Hán/Hàn/Nhật trong các trường do LLM viết.

Vietnamese analysis reports must not keep leaked Han/Hangul/kana in LLM-written fields.
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent.output_language_guard import contains_foreign_script  # noqa: E402
from src.analyzer import AnalysisResult  # noqa: E402
from src.core.pipeline import StockAnalysisPipeline  # noqa: E402

_LEAK = "MACD cho tín hiệu Giao cắt tử thần (Death Cross) với đường 히스토그램 âm."


def _make_result(**overrides) -> AnalysisResult:
    fields = dict(
        code="TCB",
        name="Techcombank",
        sentiment_score=35,
        trend_prediction="Xu hướng giảm",
        operation_advice="Bán hạ tỷ trọng",
        report_language="vi",
        technical_analysis=_LEAK,
        dashboard={
            "core_conclusion": {"one_sentence": "Áp lực bán (空头排列) còn mạnh", "signal_type": "sell"},
            "battle_plan": {"sniper_points": {"stop_loss": 19800.0}},
        },
        key_points=["RSI quá bán", "ヒストグラム âm"],
        raw_response="raw 히스토그램",
    )
    fields.update(overrides)
    return AnalysisResult(**fields)


def test_vietnamese_report_fields_are_cleaned_including_nested_dashboard() -> None:
    result = _make_result()

    changed = StockAnalysisPipeline._enforce_result_output_language(result, "vi")

    assert set(changed) == {"technical_analysis", "dashboard", "key_points"}
    assert result.technical_analysis.endswith("với đường histogram âm.")
    assert result.dashboard["core_conclusion"]["one_sentence"] == "Áp lực bán còn mạnh"
    assert result.dashboard["core_conclusion"]["signal_type"] == "sell"
    assert result.dashboard["battle_plan"]["sniper_points"]["stop_loss"] == 19800.0
    assert result.key_points == ["RSI quá bán", "histogram âm"]
    for field_name in StockAnalysisPipeline._LANGUAGE_GUARDED_FIELDS:
        assert not contains_foreign_script(str(getattr(result, field_name, "") or ""))
    # raw_response là bản gốc để chẩn đoán, không nằm trong phạm vi làm sạch.
    # raw_response is the diagnostic original and is intentionally left untouched.
    assert result.raw_response == "raw 히스토그램"


def test_clean_report_and_non_vietnamese_report_are_untouched() -> None:
    clean = _make_result(technical_analysis="Sạch", dashboard={"a": "ổn"}, key_points="ổn")
    assert StockAnalysisPipeline._enforce_result_output_language(clean, "vi") == []
    assert clean.technical_analysis == "Sạch"

    english = _make_result(report_language="en")
    assert StockAnalysisPipeline._enforce_result_output_language(english, "vi") == []
    assert english.technical_analysis == _LEAK


def test_none_result_is_ignored() -> None:
    assert StockAnalysisPipeline._enforce_result_output_language(None, "vi") == []
