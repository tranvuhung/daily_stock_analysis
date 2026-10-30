# -*- coding: utf-8 -*-
"""Contract checks for the alert-center documentation."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = PROJECT_ROOT / "docs" / "alerts.md"


def _read_doc() -> str:
    return DOC_PATH.read_text(encoding="utf-8")


def test_alerts_doc_exists_and_links_p0_scope() -> None:
    doc = _read_doc()

    assert "Issue #1202" in doc
    assert "AGENT_EVENT_ALERT_RULES_JSON" in doc
    assert "EventMonitor" in doc
    assert "P1 Alert API MVP" in doc
    assert "P0 không làm" in doc


def test_alerts_doc_covers_legacy_runtime_rules() -> None:
    doc = _read_doc()

    for token in ("price_cross", "price_change_percent", "volume_spike"):
        assert token in doc
    for token in ("sentiment_shift", "risk_flag", "custom"):
        assert token in doc


def test_alerts_doc_defines_required_contract_entities() -> None:
    doc = _read_doc()

    required_sections = (
        "### `alert_rule`",
        "### `alert_trigger`",
        "### `alert_notification`",
        "### `alert_cooldown`",
    )
    for section in required_sections:
        assert section in doc

    required_fields = (
        "target_scope",
        "parameters",
        "cooldown_policy",
        "notification_policy",
        "observed_value",
        "data_timestamp",
        "trigger_id",
        "latency_ms",
        "cooldown_until",
    )
    for field_name in required_fields:
        assert field_name in doc


def test_alerts_doc_covers_storage_evaluation_and_rollback() -> None:
    doc = _read_doc()

    assert (PROJECT_ROOT / "src" / "storage.py").is_file()

    for token in (
        "## Đánh giá phương án lưu trữ",
        "src/storage.py",
        "src/repositories/",
        "src/services/",
        "data/stock_analysis.db",
        "Khởi tạo idempotent",
        "Hướng dẫn rollback",
    ):
        assert token in doc


def test_alerts_doc_keeps_p0_non_goals_explicit() -> None:
    doc = _read_doc()

    for token in (
        "Giai đoạn P0 không thêm `api/v1/schemas/alerts.py`",
        "Giai đoạn P0 không thêm trang, route hay mục sidebar Trung tâm cảnh báo trên Web",
        "Giai đoạn P0 không thêm bảng cơ sở dữ liệu",
        "Giai đoạn P0 không triển khai ghi lịch sử kích hoạt",
        "Giai đoạn P0 không tự động di chuyển, xoá hay ghi đè `AGENT_EVENT_ALERT_RULES_JSON`",
        "Giai đoạn P0 không viết lại `NotificationService`",
    ):
        assert token in doc


def test_alerts_doc_defines_p1_api_mvp_scope() -> None:
    doc = _read_doc()

    for token in (
        "api/v1/endpoints/alerts.py",
        "api/v1/schemas/alerts.py",
        "GET /api/v1/alerts/rules",
        "POST /api/v1/alerts/rules",
        "GET /api/v1/alerts/rules/{rule_id}",
        "PATCH /api/v1/alerts/rules/{rule_id}",
        "DELETE /api/v1/alerts/rules/{rule_id}",
        "POST /api/v1/alerts/rules/{rule_id}/enable",
        "POST /api/v1/alerts/rules/{rule_id}/disable",
        "POST /api/v1/alerts/rules/{rule_id}/test",
        "GET /api/v1/alerts/triggers",
        "GET /api/v1/alerts/notifications",
        "price_cross",
        "price_change_percent",
        "volume_spike",
        "unsupported",
        "che dữ liệu nhạy cảm",
        "trường dự trữ",
        "không thực thi ngữ nghĩa cooldown hay thông báo tuỳ chỉnh",
    ):
        assert token in doc


def test_alerts_doc_keeps_p1_non_goals_explicit() -> None:
    doc = _read_doc()

    for token in (
        "Không thêm trang, route hay mục sidebar Trung tâm cảnh báo trên Web",
        "Không để worker schedule nạp active rules lưu bền vững",
        "Không triển khai ghi `alert_trigger` / `alert_notification` thật",
        "Không triển khai ngữ nghĩa thực thi `alert_cooldown`",
        "Không triển khai rule cảnh báo MACD, KDJ, CCI, RSI",
        "không tự động di chuyển, xoá, ghi đè hay sửa cấu hình legacy",
    ):
        assert token in doc


def test_alerts_doc_defines_p2_worker_scope() -> None:
    doc = _read_doc()

    for token in (
        "## P2 Worker đánh giá cảnh báo",
        "src/services/alert_worker.py",
        "agent_event_monitor",
        "active rules đã lưu bền vững",
        "JSON legacy",
        "`triggered`, `skipped`, `degraded`, `failed`",
        "không ghi `alert_notifications`",
        "không thực thi `cooldown_policy`",
    ):
        assert token in doc


def test_alerts_doc_describes_p1_rollback_for_created_tables() -> None:
    doc = _read_doc()

    for token in (
        "P1 thêm code Alert API",
        "các bảng SQLite `alert_rules` / `alert_triggers` / `alert_notifications`",
        "Base.metadata.create_all()",
        "các bảng SQLite cùng dữ liệu đã được tạo bởi `Base.metadata.create_all()` sẽ không tự động bị xoá",
        "xoá thủ công các bảng liên quan",
    ):
        assert token in doc


def test_alerts_doc_defines_p4_notification_and_cooldown_scope() -> None:
    doc = _read_doc()

    for token in (
        "## P4 Kết quả thông báo và cooldown lưu bền vững",
        "`alert_cooldowns`",
        "`alert_notifications`",
        "`rule_id + target + data_source + data_timestamp`",
        "khử trùng theo cùng một điểm dữ liệu",
        "khi thiếu `data_timestamp` thì không khử trùng",
        "`__cooldown__`",
        "`__cooldown_read_failed__`",
        "`__noise_suppressed__`",
        "notification_noise.py",
        "Đường xử lý bình thường của rule lưu bền vững trong DB dùng `alert_cooldowns`",
        "đọc trạng thái cooldown lưu bền vững thất bại",
        "Rule legacy `AGENT_EVENT_ALERT_RULES_JSON` tiếp tục dùng fingerprint trong process của worker",
        "không ghi hay kéo dài `alert_cooldowns`",
        "Cách rollback tối thiểu là revert PR P4",
    ):
        assert token in doc


def test_alerts_doc_defines_p5_indicator_scope() -> None:
    doc = _read_doc()

    for token in (
        "## P5 Rule chỉ báo kỹ thuật",
        "ma_price_cross",
        "rsi_threshold",
        "macd_cross",
        "kdj_cross",
        "cci_threshold",
        "compute_required_bars",
        "requested_days",
        "required_bars > 365",
        "hai nến ngày đã đóng gần nhất",
        "prev <= threshold < current",
        "Wilder",
        "SMMA",
        "alpha=1/period",
        "EMA(fast_period)",
        "alpha=1/k_period",
        "0.015 * mean_deviation",
        "heuristic theo múi giờ local của server",
        "16:00",
        "không xác định được ngày đều bị loại bỏ một cách thận trọng",
        "đường JSON legacy",
        "Không mở rộng `AlertType` legacy hay `_RUNTIME_SUPPORTED_ALERT_TYPES` của `src/agent/events.py`",
        "HTTP 400 + `validation_error`",
        "HTTP 400 + `unsupported_alert_type`",
        "Không hỗ trợ histogram MACD mở rộng/thu hẹp",
        "Không hỗ trợ rule vùng quá mua/quá bán của KDJ",
        "Không hỗ trợ giao cắt hai đường MA với nhau",
        "Không hỗ trợ dữ liệu phút",
        "revert PR P5",
        "skip `alert_type` unsupported",
    ):
        assert token in doc


def test_alerts_doc_defines_p6_portfolio_and_watchlist_scope() -> None:
    doc = _read_doc()

    for token in (
        "## P6 Liên kết danh mục và cổ phiếu theo dõi",
        "Ma trận scope/type của P6",
        "`watchlist`",
        "`portfolio_holdings`",
        "`portfolio_account`",
        "`portfolio_stop_loss`",
        "`portfolio_concentration`",
        "`portfolio_drawdown`",
        "`portfolio_price_stale`",
        "Target Identity Contract",
        "`effective_target`",
        "`RuntimeAlertRule.key`",
        "`{parent_key}|{effective_target}`",
        "dry-run",
        "`degraded_count`",
        "soft cap",
        "cooldown_active",
        "tóm tắt của rule cha",
        "Legacy `AGENT_EVENT_ALERT_RULES_JSON` không hỗ trợ mở rộng watchlist, portfolio",
        "mức tập trung cấp ngành (sector)",
        "PR P6",
    ):
        assert token in doc


def test_alerts_doc_defines_p7_market_light_scope() -> None:
    doc = _read_doc()

    for token in (
        "## P7 Cảnh báo có cấu trúc đèn tín hiệu thị trường",
        "MarketLightSnapshot",
        "`target_scope=market`",
        "`market_light_status`",
        "`market_light_score_drop`",
        "`statuses=[\"red\",\"yellow\"]`",
        "`min_drop > 0`",
        "`cn` / `hk` / `us`",
        "ràng buộc hai chiều",
        "`context_snapshot.market_light_snapshots`",
        "`data_quality=unavailable`",
        "`partial_comparison=true`",
        "`missing_dimensions`",
        "canonical scorer",
        "thin wrapper",
        "`load_previous_snapshot(region, before_trade_date)`",
        "`snapshot.trade_date` lớn nhất",
        "backfill của ngày giao dịch cũ",
        "`TRADING_DAY_CHECK_ENABLED`",
        "`data_source=market_light`",
        "Legacy `AGENT_EVENT_ALERT_RULES_JSON` không hỗ trợ market rule",
        "revert PR P7",
    ):
        assert token in doc


def test_alerts_doc_covers_issue_1386_p7_user_visibility_boundary() -> None:
    doc = _read_doc()
    p7_section = doc.split("Ranh giới người dùng của #1386 P7: ", 1)[1].split(
        "\n\nRollback liên kết này",
        1,
    )[0]

    for token in (
        "tóm tắt giai đoạn và chất lượng dữ liệu đã có thể công khai tại thời điểm kích hoạt",
        "không tự động khởi chạy phân tích LLM nhẹ trong phiên",
        "không thêm bảng cảnh báo, loại rule, biến môi trường hay migration",
        "API phân tích / điểm vào phân tích thủ công trên Web",
        "thông báo cảnh báo chỉ giữ nhãn giai đoạn, trigger source, partial-bar warning, mức chất lượng dữ liệu và hai limitations đầu tiên",
    ):
        assert token in p7_section


def test_alerts_doc_defines_p8_user_and_deployment_boundaries() -> None:
    doc = _read_doc()

    for token in (
        "## P8 Cấu hình người dùng và ranh giới triển khai",
        "`AGENT_EVENT_MONITOR_ENABLED`",
        "`AGENT_EVENT_MONITOR_INTERVAL_MINUTES`",
        "`NOTIFICATION_ALERT_CHANNELS`",
        "`route_type=alert`",
        "Rule lưu bền vững qua Alert API / Web Trung tâm cảnh báo",
        "legacy `AGENT_EVENT_ALERT_RULES_JSON`",
        "chỉ tương thích ba loại rule cơ bản `price_cross`, `price_change_percent`, `volume_spike` của `single_symbol`",
        "chỉ báo kỹ thuật P5, watchlist/portfolio P6 hay market light P7",
        "docker/Dockerfile",
        "`python main.py --schedule`",
        "giữ volume cơ sở dữ liệu `data/`",
        ".github/workflows/00-daily-analysis.yml",
        "workflow phân tích một lần",
        "không chạy alert worker nền `--schedule`",
        "không ánh xạ các biến `AGENT_EVENT_*`",
        "`/alerts`",
        "Desktop không thêm giao diện quản lý cảnh báo native",
        "`triggered`, `skipped`, `degraded`, `failed`",
        "`rule_id + target + data_source + data_timestamp`",
        "Rollback P8 chỉ cần revert các thay đổi về tài liệu, hướng dẫn cấu hình và văn bản trên Web",
    ):
        assert token in doc


def test_changelog_mentions_alert_p6_release_note() -> None:
    changelog = (PROJECT_ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "P6" in changelog
    assert "danh sách theo dõi" in changelog
    assert "danh mục" in changelog
    assert "quy tắc liên kết danh sách theo dõi / danh mục / tài khoản" in changelog


def test_changelog_mentions_alert_p8_docs_closeout() -> None:
    changelog = (PROJECT_ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "Bổ sung tài liệu trung tâm cảnh báo P8 và mô tả thu gọn cấu hình" in changelog
    assert "GitHub Actions và Desktop" in changelog


def test_changelog_unreleased_keeps_flat_entries() -> None:
    changelog = (PROJECT_ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")
    unreleased = changelog.split("## [Unreleased]", 1)[1].split("\n## [", 1)[0]

    assert "\n### " not in unreleased
