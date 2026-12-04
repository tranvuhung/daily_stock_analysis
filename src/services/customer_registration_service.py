# -*- coding: utf-8 -*-
"""Đăng ký sử dụng tính năng DSA theo khách (popup đồng ý / từ chối trên iTrade).

Customer registration for the DSA feature, driven by a consent popup in iTrade.
Quyết định 03/12/2026 (``danh-gia-ke-hoach-backoffice-p0.md`` mục 3.1):

- Mỗi lần khách vào tính năng, frontend hỏi trạng thái; chưa đăng ký ⇒ hiện popup.
- Đồng ý ⇒ DSA lưu dữ liệu danh mục (đồng bộ từ hệ thống lõi) **và** đưa mã của khách
  vào lượt phân tích AI hằng ngày.
- Từ chối (hoặc chưa đăng ký) ⇒ khách **không** xem được dữ liệu của tính năng.
- Khách rút lại đồng ý bất cứ lúc nào ⇒ ngừng đồng bộ (dữ liệu đã lưu chưa bị xoá).

Mọi quyết định được ghi vào nhật ký ``backoffice_customer_consents`` kèm phiên bản
nội dung chấp thuận đã hiển thị.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from src.integrations.backoffice import CustomerContext
from src.integrations.backoffice.parsing import mask_identifier
from src.repositories.backoffice_repo import (
    CONSENT_ACCEPT,
    CONSENT_DECLINE,
    BackofficeCustomerRepository,
    RegistrationState,
)

logger = logging.getLogger(__name__)

# BẢN NHÁP chờ bộ phận Pháp chế duyệt. Khi có bản chính thức: thay nội dung và đổi version;
# khách đã đồng ý bản cũ vẫn được coi là đã đăng ký (không bắt đồng ý lại).
# DRAFT pending Legal review.
CUSTOMER_CONSENT_VERSION = "draft-2026-12-03"
CUSTOMER_CONSENT_TEXT = (
    "Để sử dụng tính năng Trợ lý phân tích DSA, Quý khách đồng ý để Công ty Cổ phần Chứng khoán Tân Việt (TVSI): "
    "(1) lưu trữ dữ liệu danh mục của Quý khách lấy từ hệ thống lõi của TVSI, gồm danh sách tiểu khoản, "
    "vị thế chứng khoán, số dư tiền, tình trạng ký quỹ (margin) và danh sách mã theo dõi (watchlist), "
    "được cập nhật định kỳ; "
    "(2) sử dụng các mã chứng khoán Quý khách đang nắm giữ hoặc theo dõi để hệ thống trí tuệ nhân tạo (AI) "
    "tạo báo cáo phân tích. "
    "Tên, số tài khoản và thông tin định danh của Quý khách không được gửi tới mô hình AI. "
    "Dữ liệu chỉ dùng để cung cấp tính năng này cho Quý khách. "
    "Quý khách có thể rút lại sự đồng ý bất cứ lúc nào trong phần cài đặt của tính năng; "
    "khi đó TVSI ngừng cập nhật dữ liệu danh mục của Quý khách cho tính năng này. "
    "Nội dung phân tích AI chỉ mang tính tham khảo, không phải lời khuyên đầu tư."
)


class ConsentVersionMismatchError(ValueError):
    """Khách đồng ý trên nội dung không còn là bản hiện hành (frontend hiển thị bản cũ)."""


def consent_payload() -> Dict[str, str]:
    return {"text": CUSTOMER_CONSENT_TEXT, "version": CUSTOMER_CONSENT_VERSION}


class CustomerRegistrationService:
    """Đọc / ghi trạng thái đăng ký của khách đã xác thực."""

    def __init__(self, repo: Optional[BackofficeCustomerRepository] = None) -> None:
        self._repo = repo or BackofficeCustomerRepository()

    def state(self, ctx: CustomerContext) -> RegistrationState:
        return self._repo.registration_state(ctx.user_id)

    def is_registered(self, ctx: CustomerContext) -> bool:
        return self.state(ctx).registered

    def decide(self, ctx: CustomerContext, decision: str, consent_version: str) -> RegistrationState:
        """Ghi đồng ý / từ chối. Đồng ý phải đúng phiên bản nội dung hiện hành.

        Từ chối thì không kiểm phiên bản: khách luôn được từ chối / rút lại đồng ý.
        """
        if decision == CONSENT_ACCEPT and consent_version != CUSTOMER_CONSENT_VERSION:
            raise ConsentVersionMismatchError("Nội dung chấp thuận đã thay đổi, vui lòng tải lại")
        state = self._repo.record_decision(
            user_id=ctx.user_id,
            account_no=_account_for_account_list(ctx),
            decision=decision,
            consent_version=consent_version or CUSTOMER_CONSENT_VERSION,
        )
        logger.info("[dsa] Khách %s %s đăng ký (phiên bản %s)", mask_identifier(ctx.user_id),
                    "đồng ý" if decision == CONSENT_ACCEPT else "từ chối", consent_version)
        return state


def state_payload(state: RegistrationState) -> Dict[str, Any]:
    return {
        "user_id": state.user_id,
        "registered": state.registered,
        "last_decision": state.last_decision,
        "decided_at": state.decided_at.astimezone().isoformat() if state.decided_at else None,
        "accepted_consent_version": state.consent_version if state.last_decision == CONSENT_ACCEPT else None,
        "consent": consent_payload(),
    }


def _account_for_account_list(ctx: CustomerContext) -> str:
    """Tiểu khoản lưu để đồng bộ gọi ``GetAccountList``: ưu tiên tiểu khoản thường (hậu tố 1)."""
    for item in ctx.sub_accounts:
        if item.sub_account_type == "normal":
            return item.sub_account
    return ctx.account_no


__all__ = [
    "CONSENT_ACCEPT",
    "CONSENT_DECLINE",
    "CUSTOMER_CONSENT_TEXT",
    "CUSTOMER_CONSENT_VERSION",
    "ConsentVersionMismatchError",
    "CustomerRegistrationService",
    "consent_payload",
    "state_payload",
]
