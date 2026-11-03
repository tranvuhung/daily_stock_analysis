# -*- coding: utf-8 -*-
"""_truncate_text không được cắt giữa câu/giữa từ (hồi quy HCM #194 "duy tr…").

_truncate_text must not split a sentence or a word (regression for HCM #194).
"""

from tests.litellm_stub import ensure_litellm_stub

ensure_litellm_stub()

from src.agent.orchestrator import _truncate_text  # noqa: E402


def test_short_text_is_unchanged():
    assert _truncate_text("  Giá hồi phục.  ", 50) == "Giá hồi phục."


def test_cuts_at_last_sentence_boundary_without_ellipsis():
    text = "Câu thứ nhất khá dài để giữ lại. Câu thứ hai cũng khá dài. Câu thứ ba sẽ bị cắt bỏ hẳn."
    result = _truncate_text(text, 70)
    assert result == "Câu thứ nhất khá dài để giữ lại. Câu thứ hai cũng khá dài."
    assert len(result) <= 70


def test_thousand_separator_and_decimal_are_not_boundaries():
    text = "Giá đóng cửa 23.600 VNĐ tăng 1,94% so với phiên trước và vượt MA20 rất rõ ràng hôm nay"
    result = _truncate_text(text, 40)
    assert "23.600" in result
    assert result.endswith("…")
    assert len(result) <= 40
    # Không đứt giữa từ: phần trước "…" là một từ trọn vẹn của văn bản gốc.
    # No mid-word cut: the part before "…" ends on a whole word.
    assert text.startswith(result[:-1])
    assert text[len(result) - 1] == " "


def test_falls_back_to_word_boundary_when_no_sentence_end():
    text = "khuyến nghị duy trì trạng thái quan sát và chờ tín hiệu xác nhận rõ hơn trong tuần"
    result = _truncate_text(text, 30)
    assert result.endswith("…")
    assert len(result) <= 30
    assert text[len(result) - 1] == " "


def test_early_sentence_boundary_is_ignored_to_avoid_losing_too_much():
    text = "Ngắn. " + "nội dung dài liên tục không có dấu chấm câu " * 5
    result = _truncate_text(text, 100)
    assert result != "Ngắn."
    assert result.endswith("…")
    assert len(result) <= 100


def test_text_without_whitespace_is_hard_cut():
    assert _truncate_text("A" * 20, 10) == "A" * 9 + "…"
