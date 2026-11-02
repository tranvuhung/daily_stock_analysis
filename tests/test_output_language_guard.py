# -*- coding: utf-8 -*-
"""Câu trả lời Hỏi đáp tiếng Việt không được còn chữ Hán."""

import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent.output_language_guard import (  # noqa: E402
    contains_han,
    enforce_vietnamese_output,
    strip_han_deterministic,
)

_SAMPLE = (
    "*   **Khối lượng:** tín hiệu **\"thu hẹp khối lượng\" (缩量回调)** gần đây.\n"
    "- Xu hướng: 多头排列，MACD 金叉。\n"
    "- Cấu trúc筹码 (chip) ổn định\n"
    "- Ghi chú: 这是一个测试句子"
)


class _Adapter:
    def __init__(self, content: str, provider: str = "gemini") -> None:
        self.response = SimpleNamespace(content=content, provider=provider)
        self.calls = []

    def call_text(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return self.response


def test_deterministic_pass_removes_all_han_and_keeps_markdown() -> None:
    cleaned = strip_han_deterministic(_SAMPLE)

    assert not contains_han(cleaned)
    assert cleaned.startswith("*   **Khối lượng:** tín hiệu **\"thu hẹp khối lượng\"** gần đây.")
    assert "đường MA xếp tăng, MACD giao cắt vàng." in cleaned
    assert "Cấu trúc khối lượng nắm giữ (chip) ổn định" in cleaned


def test_non_vietnamese_or_clean_text_is_untouched() -> None:
    adapter = _Adapter("unused")

    assert enforce_vietnamese_output(_SAMPLE, "en", adapter) == _SAMPLE
    assert enforce_vietnamese_output("Không có chữ Hán", "vi", adapter) == "Không có chữ Hán"
    assert adapter.calls == []


def test_llm_rewrite_is_used_then_cleaned() -> None:
    rewritten = _SAMPLE.replace("(缩量回调)", "").replace("多头排列，MACD 金叉。", "MA xếp tăng, MACD cắt lên.")
    adapter = _Adapter(rewritten)

    result = enforce_vietnamese_output(_SAMPLE, "vi", adapter)

    assert len(adapter.calls) == 1
    assert "MA xếp tăng, MACD cắt lên." in result
    assert not contains_han(result)


def test_rejected_or_failed_rewrite_falls_back_to_deterministic_pass() -> None:
    for adapter in (_Adapter("quá ngắn"), _Adapter("All LLM models failed", provider="error")):
        result = enforce_vietnamese_output(_SAMPLE, "vi", adapter)
        assert not contains_han(result)
        assert "đường MA xếp tăng" in result

    assert not contains_han(enforce_vietnamese_output(_SAMPLE, "vi", None))


# Mẫu thật: bản ghi TCB (analysis_history id 180) bị Gemini Flash chèn chữ Hàn vào technical_analysis.
# Real sample: TCB report where Gemini Flash code-switched "histogram" into Korean.
_KOREAN_SAMPLE = (
    "Tín hiệu kỹ thuật tổng thể ở mức tiêu cực (điểm xu hướng 36/100). MACD cho tín hiệu "
    "Giao cắt tử thần (Death Cross) với đường 히스토그램 âm."
)


def test_korean_and_japanese_leaks_are_detected_and_cleaned() -> None:
    from src.agent.output_language_guard import (
        contains_foreign_script,
        strip_foreign_script_deterministic,
    )

    assert contains_foreign_script(_KOREAN_SAMPLE)
    assert contains_foreign_script("ゴールデンクロス")
    assert not contains_foreign_script("Tiếng Việt có dấu: ạ, ữ, Đ, ơ")

    cleaned = strip_foreign_script_deterministic(_KOREAN_SAMPLE)
    assert cleaned.endswith("Giao cắt tử thần (Death Cross) với đường histogram âm.")
    assert not contains_foreign_script(cleaned)

    mixed = "Mức hỗ trợ (지지선) 20.000; ゴールデンクロス sắp tới, 알수없는단어 xong."
    cleaned_mixed = strip_foreign_script_deterministic(mixed)
    assert cleaned_mixed == "Mức hỗ trợ 20.000; giao cắt vàng sắp tới, xong."


def test_chat_guard_also_cleans_korean() -> None:
    assert not contains_han(enforce_vietnamese_output(_KOREAN_SAMPLE, "vi", None))


def test_payload_cleaner_walks_nested_structures_and_keeps_keys() -> None:
    from src.agent.output_language_guard import strip_foreign_script_in_payload

    payload = {
        "core_conclusion": {"one_sentence": _KOREAN_SAMPLE, "signal_type": "sell"},
        "key_points": ["ổn", "多头排列"],
        "score": 35,
        "pair": ("a", "ヒストグラム"),
    }
    cleaned, changed = strip_foreign_script_in_payload(payload)

    assert changed == 3
    assert set(cleaned) == set(payload)
    assert cleaned["core_conclusion"]["signal_type"] == "sell"
    assert "histogram" in cleaned["core_conclusion"]["one_sentence"]
    assert cleaned["key_points"] == ["ổn", "đường MA xếp tăng"]
    assert cleaned["score"] == 35
    assert cleaned["pair"] == ("a", "histogram")

    clean_payload = {"a": ["ổn"], "b": 1}
    same, unchanged = strip_foreign_script_in_payload(clean_payload)
    assert unchanged == 0 and same is clean_payload
