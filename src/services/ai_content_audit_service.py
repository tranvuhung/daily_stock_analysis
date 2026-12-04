# -*- coding: utf-8 -*-
"""Lưu vết nội dung AI giao cho khách (mục 0.6 kế hoạch tổng; việc 4.3).

Audit trail of AI content delivered to customers.

Quyết định 04/12/2026 (A1–A5):

- A1: ghi lưu vết lỗi ⇒ **không** giao nội dung AI (fail-closed); nơi gọi quyết định cách báo lỗi.
- A2: lưu ``content_ref`` (``analysis_history.id``) + ``content_hash``, không lưu toàn văn.
- A3: chưa tự xoá; thời hạn lưu chờ Pháp chế / Tuân thủ chốt.
- A4: tra cứu bằng lệnh CLI, xuất CSV (không mở API quản trị).
- A5: mỗi request có ``request_id``, trả về header ``X-Request-Id``.

``content_hash`` = SHA-256 của JSON chuẩn hoá (khoá sắp xếp, UTF-8, không khoảng trắng)
của đúng phần nội dung AI trả cho khách — xem ``content_hash()``.

Tra cứu / Lookup::

    python -m src.services.ai_content_audit_service list --user <UserId> [--symbol HPG] [--from 2026-12-01] [--to 2026-12-31]
    python -m src.services.ai_content_audit_service list --request-id <X-Request-Id> --csv out.csv
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import sys
from dataclasses import asdict
from datetime import date, datetime, timedelta
from typing import Any, Iterable, List, Optional, Tuple

from src.integrations.backoffice import CustomerContext
from src.repositories.ai_content_audit_repo import AiContentAuditRepository, AuditRow
from src.services.customer_analysis_service import ReportSource

logger = logging.getLogger(__name__)

CHANNEL_DSA_API_V1 = "dsa_api_v1"
ENDPOINT_SYMBOL_ANALYSIS = "symbol_analysis"
ENDPOINT_WATCHLISTS = "watchlists"
CONTENT_SYMBOL_REPORT = "symbol_report"
CONTENT_ANALYSIS_SUMMARY = "analysis_summary"


def content_hash(payload: Any) -> str:
    """SHA-256 của nội dung đã giao (JSON chuẩn hoá) để đối chiếu về sau."""
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class AiContentAuditService:
    """Dựng và ghi các dòng lưu vết cho một lần giao nội dung AI."""

    def __init__(self, repo: Optional[AiContentAuditRepository] = None) -> None:
        self._repo = repo or AiContentAuditRepository()

    def record(
        self,
        ctx: CustomerContext,
        *,
        request_id: str,
        endpoint: str,
        content_type: str,
        items: Iterable[Tuple[Any, ReportSource]],
        disclaimer_version: str,
        channel: str = CHANNEL_DSA_API_V1,
    ) -> int:
        """Ghi mỗi ``(payload, nguồn)`` một dòng, trong một transaction. Lỗi ⇒ ném ra (fail-closed)."""
        now = datetime.now()
        rows = [
            AuditRow(
                request_id=request_id,
                user_id=ctx.user_id,
                account_no=ctx.account_no,
                channel=channel,
                endpoint=endpoint,
                content_type=content_type,
                symbol=source.symbol,
                content_ref=source.record_id,
                analyzed_at=source.analyzed_at,
                model=source.model,
                input_hash=source.input_hash,
                content_hash=content_hash(payload),
                disclaimer_version=disclaimer_version,
                delivered_at=now,
            )
            for payload, source in items
        ]
        return self._repo.record_many(rows)

    def query(self, **filters: Any) -> List[AuditRow]:
        return self._repo.query(**filters)


# ------------------------------------------------------------------ CLI


def _parse_day(value: Optional[str]) -> Optional[datetime]:
    return None if not value else datetime.combine(date.fromisoformat(value), datetime.min.time())


def main(argv: Optional[List[str]] = None) -> int:
    """Tra cứu lưu vết cho Tuân thủ (chỉ đọc)."""
    import argparse

    parser = argparse.ArgumentParser(description="Tra cứu lưu vết nội dung AI giao cho khách")
    sub = parser.add_subparsers(dest="command", required=True)
    lister = sub.add_parser("list", help="Liệt kê lưu vết, mới nhất trước")
    lister.add_argument("--user", dest="user_id", help="UserId (6 số)")
    lister.add_argument("--symbol")
    lister.add_argument("--request-id")
    lister.add_argument("--from", dest="start", help="Từ ngày (YYYY-MM-DD)")
    lister.add_argument("--to", dest="end", help="Đến hết ngày (YYYY-MM-DD)")
    lister.add_argument("--limit", type=int, default=1000)
    lister.add_argument("--csv", dest="csv_path", help="Ghi ra file CSV thay vì in ra màn hình")
    args = parser.parse_args(argv)

    if not (args.user_id or args.symbol or args.request_id or args.start):
        parser.error("cần ít nhất một điều kiện: --user, --symbol, --request-id hoặc --from")
    try:
        start = _parse_day(args.start)
        end = _parse_day(args.end)
    except ValueError:
        parser.error("ngày phải theo dạng YYYY-MM-DD")
    rows = AiContentAuditService().query(
        user_id=args.user_id,
        symbol=args.symbol,
        request_id=args.request_id,
        start=start,
        end=end + timedelta(days=1) if end else None,
        limit=args.limit,
    )
    records = [asdict(row) for row in rows]
    fields = list(AuditRow.__dataclass_fields__)
    if args.csv_path:
        with open(args.csv_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(records)
        print(f"Đã ghi {len(records)} dòng vào {args.csv_path}")
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)
    return 0


if __name__ == "__main__":
    sys.exit(main())
