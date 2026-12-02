# -*- coding: utf-8 -*-
"""Truy cập bảng ``watchlists`` / ``watchlist_items``.

DB access for customer watchlists. Hiện chỉ có watchlist nguồn Back-office (chỉ đọc,
đồng bộ từ ``GetWatchLists``); không có hàm sửa tay cho nguồn này.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Sequence

from sqlalchemy import and_, delete, select

from src.storage import PORTFOLIO_SOURCE_BACKOFFICE, DatabaseManager, Watchlist, WatchlistItem


@dataclass(frozen=True)
class StoredWatchlist:
    """Watchlist đã lưu (bản đọc, tách khỏi session)."""

    id: int
    owner_user_id: str
    name: str
    source: str
    external_watchlist_id: Optional[str]
    external_updated_at: Optional[datetime]
    symbols: List[str]


class WatchlistRepository:
    """CRUD watchlist; không chứa logic gọi BE."""

    def __init__(self, db_manager: Optional[DatabaseManager] = None):
        self.db = db_manager or DatabaseManager.get_instance()

    def replace_backoffice_watchlists(self, owner_user_id: str, watchlists: Sequence) -> None:
        """Thay toàn bộ watchlist nguồn Back-office của khách bằng dữ liệu BE (một transaction).

        Replace all back-office watchlists of a customer. ``watchlists`` là danh sách
        ``BackofficeWatchlist`` (``watchlist_id``, ``name``, ``symbols``, ``updated_at``).
        Watchlist BE không còn trả về thì bị xóa; đồng bộ lại không tạo bản trùng.
        """
        with self.db.get_session() as session:
            existing: Dict[str, Watchlist] = {
                row.external_watchlist_id: row
                for row in session.execute(
                    select(Watchlist).where(
                        and_(
                            Watchlist.owner_user_id == owner_user_id,
                            Watchlist.source == PORTFOLIO_SOURCE_BACKOFFICE,
                        )
                    )
                ).scalars()
            }
            incoming_ids = set()
            for item in watchlists:
                external_id = str(item.watchlist_id)
                incoming_ids.add(external_id)
                row = existing.get(external_id)
                if row is None:
                    row = Watchlist(
                        owner_user_id=owner_user_id,
                        source=PORTFOLIO_SOURCE_BACKOFFICE,
                        external_watchlist_id=external_id,
                    )
                    session.add(row)
                row.name = item.name or ""
                row.account_id = None
                row.external_updated_at = _naive(item.updated_at)
                row.updated_at = datetime.now()
                session.flush()
                session.execute(delete(WatchlistItem).where(WatchlistItem.watchlist_id == row.id))
                for symbol in dict.fromkeys(item.symbols):
                    session.add(WatchlistItem(watchlist_id=row.id, symbol=symbol))

            for external_id, row in existing.items():
                if external_id not in incoming_ids:
                    session.execute(delete(WatchlistItem).where(WatchlistItem.watchlist_id == row.id))
                    session.delete(row)
            session.commit()

    def list_watchlists(self, owner_user_id: str, *, source: Optional[str] = None) -> List[StoredWatchlist]:
        with self.db.get_session() as session:
            query = select(Watchlist).where(Watchlist.owner_user_id == owner_user_id)
            if source is not None:
                query = query.where(Watchlist.source == source)
            rows = list(session.execute(query.order_by(Watchlist.id.asc())).scalars())
            result: List[StoredWatchlist] = []
            for row in rows:
                symbols = list(
                    session.execute(
                        select(WatchlistItem.symbol)
                        .where(WatchlistItem.watchlist_id == row.id)
                        .order_by(WatchlistItem.id.asc())
                    ).scalars()
                )
                result.append(
                    StoredWatchlist(
                        id=row.id,
                        owner_user_id=row.owner_user_id,
                        name=row.name,
                        source=row.source,
                        external_watchlist_id=row.external_watchlist_id,
                        external_updated_at=row.external_updated_at,
                        symbols=symbols,
                    )
                )
            return result

    def list_symbols(self, owner_user_id: str, *, source: Optional[str] = None) -> List[str]:
        """Mọi mã trong các watchlist của khách (bỏ trùng, giữ thứ tự)."""
        symbols: List[str] = []
        for watchlist in self.list_watchlists(owner_user_id, source=source):
            symbols.extend(watchlist.symbols)
        return list(dict.fromkeys(symbols))


def _naive(value: Optional[datetime]) -> Optional[datetime]:
    """SQLite lưu DateTime không múi giờ: đổi về giờ địa phương của giá trị (bỏ tzinfo)."""
    if value is None:
        return None
    return value.replace(tzinfo=None)
