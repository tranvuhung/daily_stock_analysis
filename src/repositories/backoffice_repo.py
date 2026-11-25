# -*- coding: utf-8 -*-
"""Truy cập bảng ``backoffice_customers`` (khách đăng ký đồng bộ Back-office).

DB access for customers registered for back-office sync.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import select

from src.storage import BackofficeCustomer, DatabaseManager

# Độ dài tối đa cột last_sync_error.
_MAX_ERROR_LENGTH = 255


class BackofficeCustomerRepository:
    """CRUD khách đăng ký; không chứa logic gọi BE."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or DatabaseManager.get_instance()

    def upsert(self, *, user_id: str, account_no: str, enabled: bool = True) -> BackofficeCustomer:
        """Đăng ký (hoặc cập nhật) khách theo ``user_id``."""
        with self.db.get_session() as session:
            row = session.execute(
                select(BackofficeCustomer).where(BackofficeCustomer.user_id == user_id).limit(1)
            ).scalar_one_or_none()
            if row is None:
                row = BackofficeCustomer(user_id=user_id)
                session.add(row)
            row.account_no = account_no
            row.enabled = enabled
            row.updated_at = datetime.now()
            session.commit()
            session.refresh(row)
            return row

    def set_enabled(self, user_id: str, enabled: bool) -> bool:
        with self.db.get_session() as session:
            row = session.execute(
                select(BackofficeCustomer).where(BackofficeCustomer.user_id == user_id).limit(1)
            ).scalar_one_or_none()
            if row is None:
                return False
            row.enabled = enabled
            row.updated_at = datetime.now()
            session.commit()
            return True

    def list_customers(self, *, enabled_only: bool = True) -> List[BackofficeCustomer]:
        with self.db.get_session() as session:
            query = select(BackofficeCustomer)
            if enabled_only:
                query = query.where(BackofficeCustomer.enabled.is_(True))
            return list(session.execute(query.order_by(BackofficeCustomer.id.asc())).scalars().all())

    def record_sync_result(self, user_id: str, *, ok: bool, error: Optional[str] = None) -> None:
        """Ghi kết quả lần đồng bộ gần nhất; ``error`` không được chứa PII."""
        with self.db.get_session() as session:
            row = session.execute(
                select(BackofficeCustomer).where(BackofficeCustomer.user_id == user_id).limit(1)
            ).scalar_one_or_none()
            if row is None:
                return
            row.last_synced_at = datetime.now()
            row.last_sync_status = "ok" if ok else "error"
            row.last_sync_error = None if ok else (error or "")[:_MAX_ERROR_LENGTH]
            session.commit()
