# -*- coding: utf-8 -*-
"""Truy cập bảng ``backoffice_customers`` (khách đăng ký đồng bộ Back-office).

DB access for customers registered for back-office sync.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from sqlalchemy import desc, select

from src.storage import BackofficeCustomer, BackofficeCustomerConsent, DatabaseManager

# Độ dài tối đa cột last_sync_error.
_MAX_ERROR_LENGTH = 255


CONSENT_ACCEPT = "accept"
CONSENT_DECLINE = "decline"


@dataclass(frozen=True)
class RegistrationState:
    """Trạng thái đăng ký của một khách (không gắn session DB)."""

    user_id: str
    enabled: bool
    last_decision: Optional[str]
    consent_version: Optional[str]
    decided_at: Optional[datetime]

    @property
    def registered(self) -> bool:
        """Đã đồng ý qua popup và đang được đồng bộ."""
        return self.enabled and self.last_decision == CONSENT_ACCEPT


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

    # ------------------------------------------------------------ đồng ý đăng ký

    def registration_state(self, user_id: str) -> RegistrationState:
        with self.db.get_session() as session:
            return self._state(session, user_id)

    def record_decision(
        self,
        *,
        user_id: str,
        account_no: str,
        decision: str,
        consent_version: str,
        source: str = "api",
    ) -> RegistrationState:
        """Ghi quyết định của khách và bật / tắt đồng bộ trong cùng một transaction.

        - ``accept``: đăng ký (hoặc bật lại) khách với ``account_no`` dùng để gọi ``GetAccountList``.
        - ``decline``: khách đã đăng ký thì tắt đồng bộ; chưa đăng ký thì chỉ ghi nhật ký.
        Không xoá dữ liệu đã đồng bộ.
        """
        if decision not in (CONSENT_ACCEPT, CONSENT_DECLINE):
            raise ValueError(f"decision không hợp lệ: {decision!r}")
        now = datetime.now()
        with self.db.get_session() as session:
            session.add(BackofficeCustomerConsent(
                user_id=user_id, decision=decision, consent_version=consent_version,
                source=source, created_at=now,
            ))
            row = session.execute(
                select(BackofficeCustomer).where(BackofficeCustomer.user_id == user_id).limit(1)
            ).scalar_one_or_none()
            if decision == CONSENT_ACCEPT:
                if row is None:
                    row = BackofficeCustomer(user_id=user_id)
                    session.add(row)
                row.account_no = account_no
                row.enabled = True
                row.updated_at = now
            elif row is not None:
                row.enabled = False
                row.updated_at = now
            session.commit()
            return self._state(session, user_id)

    @staticmethod
    def _state(session, user_id: str) -> RegistrationState:
        customer = session.execute(
            select(BackofficeCustomer).where(BackofficeCustomer.user_id == user_id).limit(1)
        ).scalar_one_or_none()
        consent = session.execute(
            select(BackofficeCustomerConsent)
            .where(BackofficeCustomerConsent.user_id == user_id)
            .order_by(desc(BackofficeCustomerConsent.created_at), desc(BackofficeCustomerConsent.id))
            .limit(1)
        ).scalar_one_or_none()
        return RegistrationState(
            user_id=user_id,
            enabled=bool(customer is not None and customer.enabled),
            last_decision=None if consent is None else consent.decision,
            consent_version=None if consent is None else consent.consent_version,
            decided_at=None if consent is None else consent.created_at,
        )
