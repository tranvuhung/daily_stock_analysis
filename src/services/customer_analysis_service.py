# -*- coding: utf-8 -*-
"""Báo cáo AI theo mã cho API theo khách ``/dsa/v1/*`` (giai đoạn 3).

Per-symbol AI reports for the per-customer API. Kế hoạch: ``ke-hoach-api-web-theo-khach.md`` mục 3.4, 3.5.

- Chỉ đọc báo cáo đã có trong ``analysis_history`` (dữ liệu chung cho mọi khách).
  Khách xem **không** kích hoạt phân tích mới, không gọi LLM.
- "Báo cáo mới nhất" chỉ lấy trong ``DEFAULT_LATEST_WINDOW_DAYS`` ngày gần nhất;
  báo cáo cũ hơn coi như chưa có, để khách không đọc nhầm nhận định đã lỗi thời.
- Phần cá nhân hóa (giá vốn, lãi / lỗ, khoảng cách tới giá cắt lỗ) tính từ số của
  core; nơi gọi truyền vị thế vào, service không tự gọi BE.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Callable, Dict, Optional, Tuple

from src.schemas.backoffice import BackofficePosition
from src.services.history_service import HistoryService
from src.storage import DatabaseManager

logger = logging.getLogger(__name__)

DEFAULT_LATEST_WINDOW_DAYS = 30

# BẢN NHÁP chờ bộ phận Pháp chế duyệt. Khi có bản chính thức: thay nội dung và đổi version.
# DRAFT pending Legal review. Replace the text and bump the version when approved.
CUSTOMER_DISCLAIMER_VERSION = "draft-2026-12-03"
CUSTOMER_DISCLAIMER = (
    "Nội dung phân tích do hệ thống trí tuệ nhân tạo (AI) của Công ty Cổ phần Chứng khoán Tân Việt (TVSI) "
    "tự động tạo ra từ dữ liệu thị trường, tin tức và thông tin công khai tại thời điểm phân tích, "
    "chỉ nhằm mục đích tham khảo. "
    "Nội dung này không phải là lời khuyên đầu tư hay khuyến nghị mua, bán, nắm giữ bất kỳ chứng khoán nào, "
    "và không được xây dựng theo mục tiêu đầu tư, tình hình tài chính hay mức độ chấp nhận rủi ro của Quý khách. "
    "Kết quả phân tích có thể chưa đầy đủ, chưa chính xác hoặc đã khác với diễn biến thị trường hiện tại; "
    "các mức giá tham khảo (vùng mua, cắt lỗ, chốt lời) không phải là cam kết. "
    "Kết quả trong quá khứ không bảo đảm kết quả trong tương lai. "
    "Quý khách tự chịu trách nhiệm đối với quyết định đầu tư của mình; TVSI không chịu trách nhiệm "
    "về bất kỳ tổn thất nào phát sinh từ việc sử dụng nội dung này. "
    "Số liệu danh mục của Quý khách hiển thị theo dữ liệu hệ thống lõi tại thời điểm truy vấn."
)

# Trường tóm tắt báo cáo dùng cho watchlist (mục 3.4) và đầu báo cáo đầy đủ (mục 3.5).
_SUMMARY_FIELDS = (
    "sentiment_score",
    "sentiment_label",
    "action",
    "action_label",
    "operation_advice",
    "trend_prediction",
)
_PRICE_FIELDS = ("ideal_buy", "secondary_buy", "stop_loss", "take_profit")


def disclaimer_payload() -> Dict[str, str]:
    return {"text": CUSTOMER_DISCLAIMER, "version": CUSTOMER_DISCLAIMER_VERSION}


@dataclass(frozen=True)
class ReportSource:
    """Nguồn của một nội dung AI (dùng cho lưu vết, **không** trả cho khách).

    Source metadata of a stored AI report, for the audit trail only.
    """

    record_id: int
    symbol: str
    analyzed_at: Optional[datetime]
    model: Optional[str]
    # SHA-256 của context_snapshot (đầu vào của AI); None nếu bản ghi không có.
    input_hash: Optional[str]


class CustomerAnalysisService:
    """Đọc báo cáo AI đã lưu và ghép phần cá nhân hóa theo vị thế của khách."""

    def __init__(
        self,
        db: Optional[DatabaseManager] = None,
        history: Optional[HistoryService] = None,
        *,
        latest_window_days: int = DEFAULT_LATEST_WINDOW_DAYS,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._db = db or DatabaseManager.get_instance()
        self._history = history or HistoryService(self._db)
        self._window_days = max(1, latest_window_days)
        self._today = today

    def latest_summary(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Tóm tắt báo cáo mới nhất (trong cửa sổ ngày), ``None`` nếu chưa có."""
        found = self.find_summary(symbol)
        return None if found is None else found[0]

    def report(self, symbol: str, on_date: Optional[date] = None) -> Optional[Dict[str, Any]]:
        """Báo cáo đầy đủ (mới nhất, hoặc mới nhất trong ngày ``on_date``); ``None`` nếu chưa có."""
        found = self.find_report(symbol, on_date)
        return None if found is None else found[0]

    def find_summary(self, symbol: str) -> Optional[Tuple[Dict[str, Any], ReportSource]]:
        """Như ``latest_summary`` nhưng kèm nguồn báo cáo để lưu vết."""
        found = self._detail(symbol, None)
        if found is None:
            return None
        record, detail = found
        return _summary(detail), _source(record, detail)

    def find_report(
        self, symbol: str, on_date: Optional[date] = None
    ) -> Optional[Tuple[Dict[str, Any], ReportSource]]:
        """Như ``report`` nhưng kèm nguồn báo cáo để lưu vết."""
        found = self._detail(symbol, on_date)
        if found is None:
            return None
        record, detail = found
        result = _summary(detail)
        result["stock_name"] = detail.get("stock_name")
        result["analysis_summary"] = detail.get("analysis_summary")
        # Lấy cột số trong DB (VND), không lấy chuỗi hiển thị ("43.500", "25.000-25.500").
        result["price_levels"] = {field: _price_text(getattr(record, field, None)) for field in _PRICE_FIELDS}
        result["markdown"] = self._markdown(detail["id"])
        return result, _source(record, detail)

    # ------------------------------------------------------------ nội bộ

    def _detail(self, symbol: str, on_date: Optional[date]) -> Optional[Tuple[Any, Dict[str, Any]]]:
        code = (symbol or "").strip().upper()
        if not code:
            return None
        if on_date is not None:
            start, end = on_date, on_date
        else:
            end = self._today()
            start = end - timedelta(days=self._window_days)
        # Bản ghi cũ có thể lưu dạng ``HPG.VN``. Mã cổ phiếu khác mã tổng quan thị trường nên
        # không lẫn bản ghi ``market_review``.
        records, _ = self._db.get_analysis_history_paginated(
            code=[code, f"{code}.VN"], start_date=start, end_date=end, limit=1
        )
        if not records or records[0].report_type == "market_review":
            return None
        detail = self._history.get_history_detail_by_id(records[0].id)
        return None if detail is None else (records[0], detail)

    def _markdown(self, record_id: int) -> Optional[str]:
        try:
            return self._history.get_markdown_report(str(record_id))
        except Exception as exc:  # noqa: BLE001 - thiếu bản Markdown không làm hỏng phần còn lại
            logger.warning("[dsa] Không dựng được Markdown cho báo cáo %s: %s", record_id, type(exc).__name__)
            return None


def personal_view(position: Optional[BackofficePosition], stop_loss: Any) -> Optional[Dict[str, Any]]:
    """Phần cá nhân hóa khi khách đang nắm mã ở tiểu khoản trong header; không nắm → ``None``.

    - ``pnl_pct`` = (giá thị trường − giá vốn) / giá vốn × 100, theo số của core.
    - ``distance_to_stop_loss_pct`` = (giá thị trường − giá cắt lỗ của báo cáo) / giá thị trường × 100;
      âm nghĩa là giá đã thấp hơn điểm cắt lỗ. Báo cáo không có giá cắt lỗ dạng số → ``None``.
    """
    if position is None:
        return None
    price = position.market_price
    cost = position.avg_cost
    stop = _to_decimal(stop_loss)
    return {
        "held_qty": str(position.total_qty),
        "available_qty": str(position.available_qty),
        "avg_cost": str(cost),
        "market_price": str(price),
        "unrealized_pnl": None if position.unrealized_pnl is None else str(position.unrealized_pnl),
        "pnl_pct": _pct(price - cost, cost),
        "distance_to_stop_loss_pct": None if stop is None else _pct(price - stop, price),
    }


def _source(record: Any, detail: Dict[str, Any]) -> ReportSource:
    snapshot = getattr(record, "context_snapshot", None)
    created = getattr(record, "created_at", None)
    return ReportSource(
        record_id=int(getattr(record, "id", None) or detail["id"]),
        symbol=(getattr(record, "code", None) or "").split(".")[0].upper(),
        analyzed_at=created if isinstance(created, datetime) else None,
        model=detail.get("model_used") or None,
        input_hash=hashlib.sha256(snapshot.encode("utf-8")).hexdigest() if snapshot else None,
    )


def _summary(detail: Dict[str, Any]) -> Dict[str, Any]:
    result = {"analyzed_at": detail.get("created_at"), "report_type": detail.get("report_type")}
    result.update({field: detail.get(field) for field in _SUMMARY_FIELDS})
    return result


def _price_text(value: Any) -> Optional[str]:
    number = _to_decimal(value)
    return None if number is None else str(number)


def _pct(numerator: Decimal, denominator: Decimal) -> Optional[str]:
    if not denominator:
        return None
    return str((numerator / denominator * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _to_decimal(value: Any) -> Optional[Decimal]:
    """Giá phải là một số dương; giá trị khác → ``None``."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() and number > 0 else None
