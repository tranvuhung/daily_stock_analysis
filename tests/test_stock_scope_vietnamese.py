# -*- coding: utf-8 -*-
"""Nhận diện ý định chuyển mã / so sánh cho câu hỏi tiếng Việt và tiếng Anh."""

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent.stock_scope import resolve_stock_scope  # noqa: E402

_CTX = {"stock_code": "HAG", "stock_name": "Hoàng Anh Gia Lai"}


@pytest.mark.parametrize(
    "message",
    [
        "Phân tích mã LAS",
        "Xem LAS thế nào",
        "LAS có nên mua không?",
        "Đánh giá LAS",
        "Analyze LAS",
        # Mã viết thường chỉ được nhận khi có ý định chuyển mã và có trong stock index.
        # Lowercase tickers count only with switch intent and when present in the stock index.
        "phân tích las",
    ],
)
def test_vietnamese_and_english_switch_moves_scope_to_new_stock(message: str) -> None:
    scope = resolve_stock_scope(message, _CTX).stock_scope

    assert scope.mode == "switch"
    assert scope.expected_stock_code == "LAS"
    assert scope.allowed_stock_codes == {"LAS"}


@pytest.mark.parametrize(
    "message",
    ["So sánh HAG và LAS", "HAG với LAS mã nào tốt hơn", "Compare HAG and LAS", "so sánh hag và las"],
)
def test_vietnamese_and_english_compare_allows_both_stocks(message: str) -> None:
    scope = resolve_stock_scope(message, _CTX).stock_scope

    assert scope.mode == "compare"
    assert scope.allowed_stock_codes == {"HAG", "LAS"}


@pytest.mark.parametrize(
    "message",
    [
        "Phân tích tiếp",
        "Hỗ trợ của HAG ở đâu?",
        # Từ tiếng Việt thường ("xem", "ra", "sao", "đang", "mua") không phải ticker.
        # Plain Vietnamese words must not be mistaken for tickers.
        "xem ra sao",
        "đang xem thế nào",
        "có nên mua không",
    ],
)
def test_follow_ups_without_new_ticker_keep_current_stock(message: str) -> None:
    scope = resolve_stock_scope(message, _CTX).stock_scope

    assert scope.mode == "maintain"
    assert scope.allowed_stock_codes == {"HAG"}


def test_lowercase_index_ticker_is_extracted_with_switch_intent() -> None:
    # "phân tích hpg" -> HPG: mã viết thường có trong stock index.
    # Lowercase ticker present in the bundled stock index is extracted.
    scope = resolve_stock_scope("phân tích hpg", _CTX).stock_scope

    assert scope.mode == "switch"
    assert scope.expected_stock_code == "HPG"


# ---------------------------------------------------------------------------
# Chuyển mã ngầm: câu hỏi chỉ nêu một mã mới thì chuyển, không cần từ khoá.
# Implicit switch: a message naming one new indexed ticker switches scope.
# ---------------------------------------------------------------------------

_BSR = {"stock_code": "BSR", "stock_name": "Lọc hóa dầu Bình Sơn"}


@pytest.mark.parametrize(
    "message",
    [
        # Câu gốc của lỗi: dạng danh từ "analysis" không có trong từ khoá cũ.
        # The reported message: the noun "analysis" was missing from the keywords.
        "Give an in-depth analysis of NLG",
        "Tell me about NLG",
        "What about NLG",
        "NLG thì sao?",
        "NLG?",
        "Còn NLG?",
    ],
)
def test_single_new_ticker_switches_without_keyword(message: str) -> None:
    resolution = resolve_stock_scope(message, _BSR)

    assert resolution.stock_scope.mode == "switch"
    assert resolution.stock_scope.expected_stock_code == "NLG"
    assert resolution.stock_scope.allowed_stock_codes == {"NLG"}
    assert resolution.effective_context["stock_code"] == "NLG"
    assert resolution.effective_context["stock_name"] == ""


@pytest.mark.parametrize(
    "message",
    [
        "Cắt lỗ ở đâu?",
        "RSI hiện tại?",
        "ROE của BSR bao nhiêu?",
        # Mã có thật nhưng trùng thuật ngữ: không tự chuyển khi không có từ khoá.
        # Real tickers that double as jargon are not switched to implicitly.
        "CEO của công ty là ai?",
        "CPI tháng này tăng mạnh",
        # Không có trong stock index: không chuyển dù có "thì sao".
        # Not in the stock index: never switched to.
        "GDP tăng thì sao",
        # Nhắc cả mã hiện tại mà không có từ khoá chuyển mã: giữ mã hiện tại.
        # Mentions the current ticker too, without a switch keyword: keep it.
        "BSR có tương quan với NLG không",
    ],
)
def test_follow_ups_keep_current_stock(message: str) -> None:
    resolution = resolve_stock_scope(message, _BSR)

    assert resolution.stock_scope.mode == "maintain"
    assert resolution.stock_scope.expected_stock_code == "BSR"
    assert resolution.effective_context["stock_code"] == "BSR"


def test_explicit_keyword_still_switches_to_ambiguous_ticker() -> None:
    resolution = resolve_stock_scope("Phân tích VND", _BSR)

    assert resolution.stock_scope.mode == "switch"
    assert resolution.stock_scope.expected_stock_code == "VND"


@pytest.mark.parametrize("message", ["So sánh BSR với NLG", "BSR vs NLG", "NLG và BSR khác nhau"])
def test_compare_with_new_ticker_keeps_current_stock(message: str) -> None:
    resolution = resolve_stock_scope(message, _BSR)

    assert resolution.stock_scope.mode == "compare"
    assert resolution.stock_scope.allowed_stock_codes == {"BSR", "NLG"}
    assert resolution.effective_context["stock_code"] == "BSR"


def test_first_turn_with_single_ticker_adopts_it() -> None:
    from src.agent.stock_scope import resolve_active_stock_code

    message = "Give an in-depth analysis of BSR"
    resolution = resolve_stock_scope(message, None)

    assert resolution.stock_scope.mode == "switch"
    assert resolution.effective_context["stock_code"] == "BSR"
    assert resolve_active_stock_code(message, resolution) == "BSR"


def test_first_turn_without_or_with_many_tickers_stays_unscoped() -> None:
    from src.agent.stock_scope import resolve_active_stock_code

    for message in ("Thị trường hôm nay thế nào?", "So sánh BSR và NLG"):
        resolution = resolve_stock_scope(message, None)
        assert resolution.stock_scope is None
        assert resolve_active_stock_code(message, resolution) == ""


def test_replay_active_stock_code_follows_the_session() -> None:
    from src.agent.stock_scope import replay_active_stock_code

    assert replay_active_stock_code([
        "Give an in-depth analysis of BSR",
        "Give an in-depth analysis of NLG",
        "có nên mua NLG bây giờ?",
        "So sánh NLG với BSR",
        "Cắt lỗ ở đâu?",
    ]) == "NLG"
    assert replay_active_stock_code(["Thị trường hôm nay thế nào?"]) == ""
    assert replay_active_stock_code([]) == ""
