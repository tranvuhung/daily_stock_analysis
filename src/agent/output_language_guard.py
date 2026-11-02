# -*- coding: utf-8 -*-
"""Bảo đảm đầu ra tiếng Việt không còn chữ Hán, chữ Hàn hay kana tiếng Nhật.

Hệ thống chỉ xuất tiếng Việt hoặc tiếng Anh, nhưng model (nhất là model đa ngôn ngữ)
đôi khi vẫn chèn thuật ngữ tiếng Trung/Hàn/Nhật vào câu trả lời (vd. "đường 히스토그램 âm"),
hoặc dữ liệu cũ/nguồn bên ngoài còn lẫn chữ Hán. Module này phát hiện rò rỉ đó và làm sạch:

- Câu trả lời Hỏi đáp (``enforce_vietnamese_output``):
  1. Không có chữ ngoại lai → giữ nguyên.
  2. Có chữ ngoại lai → nhờ LLM dịch các đoạn đó sang tiếng Việt (một lần gọi).
  3. Luôn chạy bước làm sạch tất định: bỏ chú thích ngoại ngữ trong ngoặc, dịch thuật
     ngữ quen thuộc theo bảng từ vựng, rồi loại bỏ chữ ngoại lai còn sót. Bước này bảo đảm
     kết quả sạch kể cả khi LLM lỗi hoặc không có LLM (backend Codex).
- Báo cáo phân tích (``strip_foreign_script_in_payload``): chỉ chạy bước tất định trên mọi
  trường văn bản tự do, không gọi thêm LLM.

Ensures Vietnamese output contains no leaked Han, Hangul or Japanese kana: chat answers get an
optional LLM rewrite followed by a deterministic glossary + strip pass; analysis-report fields get
the deterministic pass only. The script ranges and the glossary exist only to detect and clean
leakage; Chinese, Korean and Japanese are not output languages.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional, Tuple

logger = logging.getLogger(__name__)

# Chữ Hán (CJK Unified Ideographs + Extension A + Compatibility Ideographs).
_HAN_CHARS = "㐀-䶿一-鿿豈-﫿"
# Chữ Hàn (Hangul Jamo, Compatibility Jamo, Jamo Extended-A/B, Hangul Syllables): model đa ngôn ngữ
# đôi khi "dịch" thuật ngữ sang tiếng Hàn (vd. "đường 히스토그램 âm").
# Hangul blocks: multilingual models sometimes code-switch a technical term into Korean.
_HANGUL_CHARS = "ᄀ-ᇿ㄰-㆏ꥠ-꥿가-힯ힰ-퟿"
# Kana tiếng Nhật (Hiragana, Katakana, Katakana Phonetic Extensions, Katakana nửa độ rộng).
# Japanese kana (Hiragana, Katakana, phonetic extensions, half-width Katakana).
_KANA_CHARS = "぀-ゟ゠-ヿㇰ-ㇿｦ-ﾟ"
# Mọi chữ viết ngoại lai không được xuất hiện trong đầu ra tiếng Việt.
# All foreign scripts that must not appear in Vietnamese output.
_FOREIGN_CHARS = _HAN_CHARS + _HANGUL_CHARS + _KANA_CHARS
_FOREIGN_RE = re.compile(f"[{_FOREIGN_CHARS}]")
# Dấu câu CJK đi kèm (、。〈〉《》「」『』【】〔〕 ...).
_CJK_PUNCT = "　-〿"
_FOREIGN_RUN_RE = re.compile(f"[{_FOREIGN_CHARS}][{_FOREIGN_CHARS}{_CJK_PUNCT}·]*")
# Ngoặc chỉ chứa chữ ngoại lai / dấu câu / khoảng trắng, thường là chú thích của từ tiếng Việt ngay trước.
# Parentheses holding only foreign script / punctuation: usually a gloss of the preceding Vietnamese word.
_FOREIGN_ONLY_PARENS_RE = re.compile(
    f"\\s*[（(][\\s{_FOREIGN_CHARS}{_CJK_PUNCT}·、，,/]*[{_FOREIGN_CHARS}]"
    f"[\\s{_FOREIGN_CHARS}{_CJK_PUNCT}·、，,/]*[）)]"
)

_FULLWIDTH_PUNCT = {
    "，": ", ",
    "。": ". ",
    "；": "; ",
    "：": ": ",
    "！": "! ",
    "？": "? ",
    "（": "(",
    "）": ")",
    "「": "\"",
    "」": "\"",
    "『": "\"",
    "』": "\"",
    "【": "[",
    "】": "]",
    "、": ", ",
    "～": "~",
}

# Bảng dịch thuật ngữ tiếng Trung hay bị rò rỉ sang tiếng Việt (chỉ dùng để làm sạch,
# không phải ngôn ngữ đầu ra). Khớp cụm dài trước.
# Chinese terms that commonly leak into answers, mapped to Vietnamese (cleanup only).
VI_GLOSSARY = {
    # TrendStatus
    "强势多头": "xu hướng tăng mạnh",
    "多头排列": "đường MA xếp tăng",
    "弱势多头": "xu hướng tăng yếu",
    "盘整": "tích luỹ đi ngang",
    "弱势空头": "xu hướng giảm yếu",
    "空头排列": "đường MA xếp giảm",
    "强势空头": "xu hướng giảm mạnh",
    # VolumeStatus
    "放量上涨": "tăng kèm khối lượng lớn",
    "放量下跌": "giảm kèm khối lượng lớn",
    "缩量上涨": "tăng với khối lượng thấp",
    "缩量回调": "điều chỉnh với khối lượng thấp",
    "缩量回踩": "điều chỉnh với khối lượng thấp",
    "量能正常": "khối lượng bình thường",
    "放量突破": "bứt phá kèm khối lượng lớn",
    "底部放量": "khối lượng tăng tại đáy",
    # BuySignal / khuyến nghị
    "强烈买入": "mua mạnh",
    "强烈卖出": "bán mạnh",
    "减仓/卖出": "giảm tỷ trọng/bán",
    "减仓": "giảm tỷ trọng",
    "加仓": "tăng tỷ trọng",
    "买入": "mua",
    "卖出": "bán",
    "持有": "nắm giữ",
    "观望": "quan sát",
    # MACDStatus
    "零轴上金叉": "giao cắt vàng trên trục 0",
    "上穿零轴": "cắt lên trục 0",
    "下穿零轴": "cắt xuống trục 0",
    "金叉": "giao cắt vàng",
    "死叉": "giao cắt tử thần",
    # RSIStatus
    "超买": "quá mua",
    "超卖": "quá bán",
    "强势买入": "vùng mua mạnh",
    "中性": "trung tính",
    "弱势": "yếu",
    # Chiến lược
    "默认多头趋势": "Xu hướng tăng (mặc định)",
    "均线金叉": "giao cắt vàng MA",
    "热点题材": "chủ đề nóng",
    "事件驱动": "theo sự kiện",
    "箱体震荡": "dao động hộp giá",
    "成长质量": "chất lượng tăng trưởng",
    "预期重估": "định giá lại kỳ vọng",
    "缠论": "lý thuyết Chan",
    "波浪理论": "lý thuyết sóng Elliott",
    "龙头策略": "cổ phiếu dẫn dắt",
    "情绪周期": "chu kỳ tâm lý",
    "一阳夹三阴": "mô hình một nến tăng kẹp ba nến giảm",
    # Thuật ngữ chung
    "筹码分布": "phân bổ khối lượng nắm giữ",
    "筹码": "khối lượng nắm giữ",
    "主力资金": "dòng tiền lớn",
    "主力": "dòng tiền lớn",
    "洗盘": "rũ bỏ",
    "支撑位": "vùng hỗ trợ",
    "压力位": "vùng kháng cự",
    "阻力位": "vùng kháng cự",
    "支撑": "hỗ trợ",
    "压力": "kháng cự",
    "阻力": "kháng cự",
    "回踩": "điều chỉnh về",
    "回调": "điều chỉnh",
    "突破": "bứt phá",
    "均线": "đường MA",
    "乖离率": "độ lệch giá so với MA",
    "成交量": "khối lượng giao dịch",
    "量能": "khối lượng",
    "放量": "khối lượng tăng",
    "缩量": "khối lượng giảm",
    "止损": "cắt lỗ",
    "止盈": "chốt lời",
    "仓位": "tỷ trọng",
    "多头": "xu hướng tăng",
    "空头": "xu hướng giảm",
    "趋势": "xu hướng",
    "风险": "rủi ro",
    # Thuật ngữ tiếng Hàn hay bị chèn khi model dịch chỉ báo kỹ thuật.
    # Korean technical terms that leak when the model translates indicator names.
    "히스토그램": "histogram",
    "골든크로스": "giao cắt vàng",
    "데드크로스": "giao cắt tử thần",
    "이동평균선": "đường MA",
    "이동평균": "đường MA",
    "거래량": "khối lượng giao dịch",
    "과매수": "quá mua",
    "과매도": "quá bán",
    "지지선": "đường hỗ trợ",
    "저항선": "đường kháng cự",
    "지지": "hỗ trợ",
    "저항": "kháng cự",
    "추세": "xu hướng",
    "손절": "cắt lỗ",
    "매수": "mua",
    "매도": "bán",
    # Thuật ngữ tiếng Nhật (katakana) tương ứng.
    # Matching Japanese (katakana) terms.
    "ヒストグラム": "histogram",
    "ゴールデンクロス": "giao cắt vàng",
    "デッドクロス": "giao cắt tử thần",
}
_GLOSSARY_RE = re.compile("|".join(re.escape(k) for k in sorted(VI_GLOSSARY, key=len, reverse=True)))

_REWRITE_SYSTEM_PROMPT = (
    "Bạn là biên tập viên tài chính. Văn bản người dùng gửi là câu trả lời phân tích cổ phiếu "
    "bằng tiếng Việt nhưng còn lẫn chữ tiếng Trung, tiếng Hàn hoặc tiếng Nhật. Hãy dịch MỌI đoạn đó "
    "sang tiếng Việt có dấu; nếu đoạn ngoại ngữ chỉ là chú thích trong ngoặc cho từ tiếng Việt đứng "
    "trước thì bỏ hẳn. Giữ nguyên toàn bộ nội dung khác, số liệu, mã cổ phiếu và định dạng Markdown. "
    "Kết quả không được chứa bất kỳ chữ Hán, chữ Hàn hay chữ Nhật nào. "
    "Chỉ trả về văn bản đã sửa, không giải thích."
)
# Giới hạn thời gian cho lượt dịch lại; quá hạn thì dùng bước làm sạch tất định.
# Time budget for the rewrite call; on timeout the deterministic pass still applies.
_REWRITE_TIMEOUT_SECONDS = 60.0


def contains_foreign_script(text: Optional[str]) -> bool:
    """Văn bản có chữ Hán, chữ Hàn hoặc kana tiếng Nhật không.

    Whether ``text`` contains any Han, Hangul or Japanese kana character.
    """
    return bool(text) and bool(_FOREIGN_RE.search(text))


# Tên cũ giữ lại cho caller hiện có; nay phát hiện mọi chữ viết ngoại lai, không chỉ chữ Hán.
# Legacy name kept for existing callers; it now detects every foreign script, not only Han.
contains_han = contains_foreign_script


def _glossary_replacement(match: "re.Match[str]", source: str) -> str:
    """Translate one glossary hit, adding spaces when it touches Latin words/digits."""
    translated = VI_GLOSSARY[match.group(0)]
    before = source[match.start() - 1:match.start()]
    after = source[match.end():match.end() + 1]
    if before and before.isalnum() and not _FOREIGN_RE.match(before):
        translated = " " + translated
    if after and after.isalnum() and not _FOREIGN_RE.match(after):
        translated = translated + " "
    return translated


_LINE_PREFIX_RE = re.compile(r"^(\s*(?:[-*+]|\d+[.)]|>)?\s*)(.*)$", re.DOTALL)


def _collapse_inner_spaces(line: str) -> str:
    match = _LINE_PREFIX_RE.match(line)
    if not match:
        return line
    prefix, body = match.groups()
    return prefix + re.sub(r"[ \t]{2,}", " ", body)


def strip_foreign_script_deterministic(text: str) -> str:
    """Làm sạch chữ Hán/Hàn/Nhật không cần LLM: bỏ chú thích trong ngoặc, dịch thuật ngữ quen, xoá phần còn lại.

    Remove foreign-script text without an LLM: drop foreign-only glosses, translate known terms,
    strip the rest.
    """
    if not contains_foreign_script(text):
        return text
    result = _FOREIGN_ONLY_PARENS_RE.sub("", text)
    result = _GLOSSARY_RE.sub(lambda m: _glossary_replacement(m, result), result)
    for src, dst in _FULLWIDTH_PUNCT.items():
        result = result.replace(src, dst)
    result = _FOREIGN_RUN_RE.sub("", result)
    # Dọn dấu thừa sau khi xoá: ngoặc/nháy/đậm rỗng, khoảng trắng kép, dấu câu dính khoảng trắng.
    result = re.sub(r"\(\s*\)|\[\s*\]|\"\s*\"|“\s*”|\*\*\s*\*\*", "", result)
    # Chỉ gộp khoảng trắng trong nội dung dòng; giữ thụt lề và ký hiệu danh sách Markdown.
    result = "\n".join(_collapse_inner_spaces(line) for line in result.split("\n"))
    result = re.sub(r"[ \t]+([,.;:!?])", r"\1", result)
    result = re.sub(r"[ \t]+\n", "\n", result)
    return result


# Tên cũ giữ lại cho caller hiện có. / Legacy name kept for existing callers.
strip_han_deterministic = strip_foreign_script_deterministic


def strip_foreign_script_in_payload(value: Any) -> Tuple[Any, int]:
    """Làm sạch tất định mọi chuỗi trong payload (dict/list/tuple lồng nhau); giữ nguyên key và kiểu khác.

    Trả về (bản đã làm sạch, số chuỗi bị sửa). Không gọi LLM: dùng cho các trường văn bản tự do của
    báo cáo phân tích, nơi một lần gọi LLM cho mỗi trường là quá đắt.

    Deterministically clean every string inside a nested payload; keys and non-string values are kept.
    Returns ``(cleaned, changed_string_count)``. No LLM call, so it is cheap enough for every
    narrative field of an analysis report.
    """
    if isinstance(value, str):
        if not contains_foreign_script(value):
            return value, 0
        return strip_foreign_script_deterministic(value), 1
    if isinstance(value, dict):
        changed = 0
        cleaned_dict = {}
        for key, item in value.items():
            cleaned_item, item_changed = strip_foreign_script_in_payload(item)
            cleaned_dict[key] = cleaned_item
            changed += item_changed
        return (cleaned_dict if changed else value), changed
    if isinstance(value, (list, tuple)):
        changed = 0
        cleaned_items = []
        for item in value:
            cleaned_item, item_changed = strip_foreign_script_in_payload(item)
            cleaned_items.append(cleaned_item)
            changed += item_changed
        if not changed:
            return value, 0
        return (type(value)(cleaned_items) if isinstance(value, tuple) else cleaned_items), changed
    return value, 0


def _rewrite_with_llm(text: str, llm_adapter: Any) -> Optional[str]:
    call_text = getattr(llm_adapter, "call_text", None)
    if not callable(call_text):
        return None
    try:
        response = call_text(
            [
                {"role": "system", "content": _REWRITE_SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0,
            timeout=_REWRITE_TIMEOUT_SECONDS,
        )
    except Exception as exc:  # noqa: BLE001 - lỗi dịch không được làm hỏng lượt chat
        logger.warning("Vietnamese output rewrite failed: %s", exc)
        return None
    if getattr(response, "provider", "") == "error":
        logger.warning("Vietnamese output rewrite failed: %s", getattr(response, "content", ""))
        return None
    rewritten = (getattr(response, "content", None) or "").strip()
    # Bản dịch quá ngắn nhiều khả năng bị cắt/tóm tắt → không dùng.
    if not rewritten or len(rewritten) < len(text.strip()) * 0.6:
        logger.warning("Vietnamese output rewrite rejected (len %d vs %d)", len(rewritten), len(text))
        return None
    return rewritten


def enforce_vietnamese_output(
    text: Optional[str],
    report_language: Optional[str],
    llm_adapter: Any = None,
) -> Optional[str]:
    """Return ``text`` with no Han, Hangul or kana characters when the report language is Vietnamese."""
    from src.report_language import normalize_report_language

    if not text or normalize_report_language(report_language or "vi") != "vi" or not contains_foreign_script(text):
        return text
    foreign_count = len(_FOREIGN_RE.findall(text))
    candidate = text
    if llm_adapter is not None:
        rewritten = _rewrite_with_llm(text, llm_adapter)
        if rewritten is not None:
            candidate = rewritten
    cleaned = strip_foreign_script_deterministic(candidate)
    logger.info(
        "Vietnamese output guard: removed %d foreign-script char(s) (llm_rewrite=%s)",
        foreign_count,
        candidate is not text,
    )
    return cleaned
