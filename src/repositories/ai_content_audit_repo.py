# -*- coding: utf-8 -*-
"""Truy cập bảng ``ai_content_audit`` (lưu vết nội dung AI giao cho khách).

DB access for the append-only AI content audit. Chỉ có ghi thêm và đọc; không có sửa / xoá.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional

from sqlalchemy import select

from src.storage import AiContentAudit, DatabaseManager


@dataclass(frozen=True)
class AuditRow:
    """Một dòng lưu vết (không gắn session DB)."""

    request_id: str
    user_id: str
    account_no: Optional[str]
    channel: str
    endpoint: str
    content_type: str
    symbol: Optional[str]
    content_ref: Optional[int]
    analyzed_at: Optional[datetime]
    model: Optional[str]
    input_hash: Optional[str]
    content_hash: str
    disclaimer_version: str
    delivered_at: datetime
    id: Optional[int] = None


_COLUMNS = (
    "request_id", "user_id", "account_no", "channel", "endpoint", "content_type", "symbol",
    "content_ref", "analyzed_at", "model", "input_hash", "content_hash", "disclaimer_version", "delivered_at",
)


class AiContentAuditRepository:
    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self.db = db or DatabaseManager.get_instance()

    def record_many(self, rows: Iterable[AuditRow]) -> int:
        """Ghi các dòng trong một transaction; lỗi thì không ghi dòng nào."""
        items = [AiContentAudit(**{name: getattr(row, name) for name in _COLUMNS}) for row in rows]
        if not items:
            return 0
        with self.db.get_session() as session:
            session.add_all(items)
            session.commit()
        return len(items)

    def query(
        self,
        *,
        user_id: Optional[str] = None,
        symbol: Optional[str] = None,
        request_id: Optional[str] = None,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: int = 1000,
    ) -> List[AuditRow]:
        """Tra cứu theo khách / mã / request / khoảng thời gian (``end`` không tính), mới nhất trước."""
        stmt = select(AiContentAudit)
        if user_id:
            stmt = stmt.where(AiContentAudit.user_id == user_id)
        if symbol:
            stmt = stmt.where(AiContentAudit.symbol == symbol.strip().upper())
        if request_id:
            stmt = stmt.where(AiContentAudit.request_id == request_id)
        if start:
            stmt = stmt.where(AiContentAudit.delivered_at >= start)
        if end:
            stmt = stmt.where(AiContentAudit.delivered_at < end)
        stmt = stmt.order_by(AiContentAudit.delivered_at.desc(), AiContentAudit.id.desc()).limit(max(1, limit))
        with self.db.get_session() as session:
            return [
                AuditRow(id=r.id, **{name: getattr(r, name) for name in _COLUMNS})
                for r in session.execute(stmt).scalars()
            ]
