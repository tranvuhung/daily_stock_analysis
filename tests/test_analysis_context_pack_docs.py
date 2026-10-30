# -*- coding: utf-8 -*-
"""Contract checks for the AnalysisContextPack P0/P1 contract doc."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = PROJECT_ROOT / "docs" / "analysis-context-pack.md"
FULL_GUIDE_EN_PATH = PROJECT_ROOT / "docs" / "full-guide_EN.md"


def _read_doc() -> str:
    return DOC_PATH.read_text(encoding="utf-8")


def _section(doc: str, heading: str) -> str:
    marker = f"## {heading}"
    assert marker in doc
    return doc.split(marker, 1)[1].split("\n## ", 1)[0]


def test_analysis_context_pack_doc_has_required_sections() -> None:
    doc = _read_doc()

    for heading in (
        "## Thuật ngữ và ranh giới",
        "## Phạm vi và phi mục tiêu của P0",
        "## Hợp đồng nội bộ P1",
        "## Hợp đồng Builder P2",
        "## P3 Runtime Consumption",
        "## P4: bản ghi lịch sử, trạng thái tác vụ và khả năng hiển thị trên Web",
        "## P5: chấm điểm chất lượng dữ liệu và giới hạn dữ liệu trong Prompt",
        "## P6: tài liệu, di chuyển và rollback",
        "## Trạng thái chất lượng trường",
        "## Ánh xạ trạng thái hiện có",
        "## Kiểm kê bảy đường",
        "## Mốc mã nguồn",
        "## Ranh giới tương thích và bảo mật",
    ):
        assert heading in doc


def test_analysis_context_pack_doc_disambiguates_context_surfaces() -> None:
    section = _section(_read_doc(), "Thuật ngữ và ranh giới")

    for token in (
        "`storage.get_analysis_context()`",
        "`enhanced_context`",
        "`analysis_history.context_snapshot`",
        "Agent executor message context",
        "Agent orchestrator `AgentContext`",
        "`AGENT_ARCH=single`",
        "`AGENT_ARCH=multi`",
    ):
        assert token in section


def test_analysis_context_pack_doc_defines_p0_quality_states() -> None:
    section = _section(_read_doc(), "Trạng thái chất lượng trường")

    for state in (
        "`available`",
        "`missing`",
        "`not_supported`",
        "`fallback`",
        "`stale`",
        "`estimated`",
        "`partial`",
        "`fetch_failed`",
    ):
        assert state in section
    assert "được P0 cố định bảy từ trước" in section
    assert "P5 bổ sung `fetch_failed` trong cùng umbrella 1.0" in section


def test_analysis_context_pack_doc_covers_seven_paths() -> None:
    section = _section(_read_doc(), "Kiểm kê bảy đường")

    for heading in (
        "### Phân tích thông thường",
        "### Agent",
        "### Cảnh báo",
        "### Danh mục",
        "### Backtest",
        "### Lịch sử",
        "### Thông báo",
    ):
        assert heading in section


def test_analysis_context_pack_doc_records_agent_context_visibility() -> None:
    section = _section(_read_doc(), "Kiểm kê bảy đường")

    for token in (
        "`initial_context`",
        "`fundamental_context`",
        "không chèn tường minh `fundamental_context` hay `trend_result`",
        "pre-fetched data",
        "không chèn sẵn `fundamental_context`",
    ):
        assert token in section


def test_analysis_context_pack_doc_records_non_goals_and_safety_boundaries() -> None:
    doc = _read_doc()

    for token in (
        "P1 đã thêm schema nội bộ `AnalysisContextPack`",
        "không thêm builder",
        "không nối vào runtime",
        "không công khai pack đầy đủ",
        "không pack hoá `market_review`",
        "`market_light`",
        "P5 đã bổ sung trạng thái này trong cùng umbrella 1.0",
        "`analysis_history.context_snapshot.enhanced_context.date`",
        "Pack đầy đủ không mặc định công khai",
        "API key",
        "token",
        "cookie",
        "webhook URL đầy đủ",
        "mật khẩu email",
    ):
        assert token in doc


def test_analysis_context_pack_doc_defines_p1_schema_contract() -> None:
    section = _section(_read_doc(), "Hợp đồng nội bộ P1")

    for token in (
        "`src/schemas/analysis_context_pack.py`",
        "`PACK_VERSION = \"1.0\"`",
        "`ContextFieldStatus`",
        "`AnalysisSubject`",
        "`AnalysisContextItem`",
        "`AnalysisContextBlock`",
        "`DataQuality`",
        "`AnalysisContextPack`",
        "`MarketPhaseContext.to_dict()`",
    ):
        assert token in section


def test_analysis_context_pack_doc_records_p1_block_catalog() -> None:
    section = _section(_read_doc(), "Hợp đồng nội bộ P1")

    for token in (
        "P1 Block Catalog",
        "`quote`",
        "`daily_bars`",
        "`technical`",
        "`fundamentals`",
        "`news`",
        "`portfolio`",
        "`chip` / `capital_flow`",
        "`events` / `market_context`",
        "cũng không thêm lặp block `identity`",
    ):
        assert token in section


def test_analysis_context_pack_doc_records_p1_time_and_status_semantics() -> None:
    section = _section(_read_doc(), "Hợp đồng nội bộ P1")

    for token in (
        "`AnalysisContextPack.created_at` dùng `datetime`",
        "`model_dump(mode=\"json\")` xuất thành chuỗi ISO 8601",
        "`AnalysisContextItem.timestamp`",
        "`AnalysisContextBlock.timestamp`",
        "Optional[str]",
        "kiểm tra định dạng này khi khởi tạo",
        "date-only",
        "`block.status` biểu thị khả năng dùng được của cả khối",
        "`item.status` biểu thị chất lượng cấp trường",
        "không triển khai suy ra tự động tổng hợp từ `item.status` lên `block.status`",
    ):
        assert token in section


def test_analysis_context_pack_doc_records_p1_redaction_contract() -> None:
    section = _section(_read_doc(), "Hợp đồng nội bộ P1")

    for token in (
        "`AnalysisContextPack.to_safe_dict()`",
        "`redact_sensitive_mapping()`",
        "`api_key`",
        "`access_token`",
        "`authorization_header`",
        "`webhook_url`",
        "`license_key`",
        "[REDACTED]",
        "`data_api`",
        "không quét giá trị chuỗi thông thường",
        "không che giấu URL bằng regex",
    ):
        assert token in section


def test_analysis_context_pack_doc_keeps_later_phases_out_of_p1() -> None:
    section = _section(_read_doc(), "Hợp đồng nội bộ P1")

    for token in (
        "không điền dữ liệu runtime",
        "không thêm fetcher",
        "không thay đổi Prompt",
        "không ghi vào history/task/report metadata",
        "không lộ pack đầy đủ ra API, Web, Bot, Desktop hay thông báo",
        "builder P2",
        "runtime P3",
    ):
        assert token in section


def test_analysis_context_pack_doc_defines_p2_builder_boundaries() -> None:
    section = _section(_read_doc(), "Hợp đồng Builder P2")

    for token in (
        "`AnalysisContextBuilder`",
        "assembler",
        "artifact pipeline đã fetch",
        "zero-fetch",
        "`PipelineAnalysisArtifacts`",
        "`code`, `stock_name`, `market`",
        "`price_stale`",
        "`quote_stale`",
        "`intraday_realtime_overlay`",
        "`fetch_failed`",
        "runtime ở P3",
        "không thay đổi Prompt",
        "không ghi vào history/task/report metadata",
    ):
        assert token in section


def test_analysis_context_pack_docs_record_issue_1386_p3_quality_boundaries() -> None:
    section = _section(_read_doc(), "Hợp đồng Builder P2")

    for token in (
        "`fetched_at`",
        "`provider_timestamp`",
        "`is_stale`",
        "`stale_seconds`",
        "`fallback_from`",
        "`STALE > FALLBACK > AVAILABLE`",
        "Builder chỉ ánh xạ artifact upstream, không chấm điểm chất lượng",
        "`is_partial_bar`, `is_estimated`, `estimated_fields`",
        "`daily_bars` không mang partial/estimated",
    ):
        assert token in section

    full_guide_en = FULL_GUIDE_EN_PATH.read_text(encoding="utf-8")
    assert "Intraday Data Packet and Realtime Quality Control (Issue #1386 P3)" in full_guide_en
    assert "source` keeps the actual successful provider token" in full_guide_en


def test_analysis_context_pack_doc_defines_p3_runtime_consumption_boundaries() -> None:
    section = _section(_read_doc(), "P3 Runtime Consumption")

    for token in (
        "`StockAnalysisPipeline` là bên sản xuất duy nhất của summary",
        "`PipelineAnalysisArtifacts` -> `AnalysisContextBuilder.build()`",
        "`format_analysis_context_pack_prompt_section()`",
        "`analysis_context_pack_summary`",
        "thông tin cơ bản -> khối render `market_phase_context` của #1386 -> `analysis_context_pack_summary`",
        "raw payload như `news.content`, `trend_result`, `chip`, `fundamental_context`",
        "`AgentExecutor._build_user_message()`",
        "`AgentOrchestrator._build_context()`",
        "`ctx.meta[\"analysis_context_pack_summary\"]`",
        "cấm ghi vào `ctx.data`",
        "`BaseAgent._build_messages()`",
        "`_inject_cached_data()`",
        "block `news` là `missing` là trạng thái dự kiến của P3 hiện tại",
        "`analysis_history.context_snapshot`",
        "`analysis_context_pack`",
        "`analysis_context_pack_summary`",
        "dùng lại pack cache ở cấp công cụ Agent",
        "P4 trên nền đó thêm overview ít nhạy cảm",
        "P5 tiếp tục dùng lại đường tiêu thụ summary",
    ):
        assert token in section

    assert "P3-min" not in section


def test_analysis_context_pack_doc_defines_p4_visibility_contract() -> None:
    section = _section(_read_doc(), "P4: bản ghi lịch sử, trạng thái tác vụ và khả năng hiển thị trên Web")

    for token in (
        "`analysis_context_pack_overview`",
        "renderer chuyên dụng",
        "`AnalysisContextPack.to_safe_dict()`",
        "`report.details.analysis_context_pack_overview`",
        "`analysisContextPackOverview`",
        "`GET /api/v1/history/{record_id}`",
        "`POST /api/v1/analysis/analyze` đồng bộ",
        "overview phụ thuộc vào `analysis_history.context_snapshot` đã được lưu",
        "`GET /api/v1/analysis/status/{task_id}` ở trạng thái completed",
        "`sanitize_context_snapshot_for_api()`",
        "`extract_analysis_context_pack_overview()`",
        "`items.value`",
        "`trend_result`",
        "`fundamental_context`",
        "`SAVE_CONTEXT_SNAPSHOT=false`",
        "không lưu toàn bộ `analysis_history.context_snapshot`",
        "`market_phase_summary`",
        "`enhanced_context`",
        "`AnalysisContextSummary`",
        "vị trí sau các mốc giá chiến lược và tin tức, trước chẩn đoán vận hành",
        "mặc định thu gọn",
        "số đếm các trạng thái khác khác 0",
        "không bao phủ tóm tắt chất lượng dữ liệu AnalysisContextPack của TaskPanel ở trạng thái pending/processing",
        "không sửa tóm tắt thông báo",
        "điểm/mức chất lượng",
        "trạng thái `fetch_failed`",
    ):
        assert token in section

    assert "sau chẩn đoán vận hành, trước các mốc giá chiến lược" not in section


def test_analysis_context_pack_doc_defines_p5_data_quality_contract() -> None:
    section = _section(_read_doc(), "P5: chấm điểm chất lượng dữ liệu và giới hạn dữ liệu trong Prompt")

    for token in (
        "`PACK_VERSION`",
        "`fetch_failed`",
        "`fundamental_context.status == \"failed\"`",
        "`overall_score`",
        "`level`",
        "`block_scores`",
        "`limitations`",
        "`quote=25`",
        "`fetch_failed=25`",
        "`## Data Limitations`",
        "`confidence_level` của JSON cuối cùng không được là `High`",
        "`phase × degraded data`",
        "fail-open",
        "không thay thế quy tắc confidence/safety của P5",
        "`analysis_context_pack_overview.data_quality`",
        "`details.context_snapshot`",
        "không thêm fetcher",
        "không thay đổi JSON schema đầu ra của LLM",
        "`dashboard.phase_decision`",
    ):
        assert token in section


def test_analysis_context_pack_doc_defines_p6_migration_and_rollback_contract() -> None:
    section = _section(_read_doc(), "P6: tài liệu, di chuyển và rollback")

    for token in (
        "Bốn bề mặt dữ liệu",
        "Pack đầy đủ nội bộ",
        "`analysis_context_pack_summary`",
        "`analysis_context_pack_overview`",
        "`analysis_history.context_snapshot`",
        "Ma trận khả năng hiển thị của tóm tắt",
        "`SAVE_CONTEXT_SNAPSHOT=true`",
        "`SAVE_CONTEXT_SNAPSHOT=false`",
        "`--no-context-snapshot`",
        "không lưu toàn bộ `analysis_history.context_snapshot`",
        "lịch sử lần này đã lưu `analysis_history.context_snapshot`",
        "`enhanced_context`",
        "`market_phase_summary`",
        "`diagnostics`",
        "`realtime_quote_raw`",
        "không ảnh hưởng việc xây `AnalysisContextPack` của lần đó",
        "không ảnh hưởng `result.diagnostic_context_snapshot` trong bộ nhớ",
        "Hiện không tồn tại",
        "Công tắc tổng của pack ở runtime",
        "Rollback phát hành hoặc code",
        "secret",
        "token",
        "webhook",
    ):
        assert token in section


def test_analysis_context_pack_doc_maps_existing_status_terms() -> None:
    section = _section(_read_doc(), "Ánh xạ trạng thái hiện có")

    for token in (
        "`degraded`",
        "`insufficient_data`",
        "`partial_failed`",
        "`data_missing`",
        "`price_stale`",
        "`data_quality=ok/partial/unavailable`",
        "Không ánh xạ",
    ):
        assert token in section


def test_analysis_context_pack_doc_lists_source_anchors() -> None:
    section = _section(_read_doc(), "Mốc mã nguồn")

    for path in (
        "src/core/pipeline.py",
        "src/storage.py",
        "src/analyzer.py",
        "src/agent/orchestrator.py",
        "src/agent/executor.py",
        "src/agent/tools/data_tools.py",
        "src/services/alert_worker.py",
        "src/services/portfolio_service.py",
        "src/services/backtest_service.py",
        "src/repositories/backtest_repo.py",
        "src/services/history_service.py",
        "api/v1/endpoints/history.py",
        "api/v1/endpoints/analysis.py",
        "api/v1/schemas/history.py",
        "api/v1/schemas/portfolio.py",
        "src/notification.py",
        "docs/alerts.md",
        "docs/notifications.md",
    ):
        assert path in section


def test_analysis_context_pack_doc_updates_indexes_and_changelog() -> None:
    index = (PROJECT_ROOT / "docs" / "INDEX.md").read_text(encoding="utf-8")
    index_en = (PROJECT_ROOT / "docs" / "INDEX_EN.md").read_text(encoding="utf-8")
    changelog = (PROJECT_ROOT / "docs" / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "(analysis-context-pack.md)" in index
    assert (
        "[Analysis Context Pack Contract, Runtime Consumption, And Visibility](analysis-context-pack.md) "
        "<sub><sub>![P6 Badge](https://img.shields.io/badge/P6-orange?style=flat)</sub></sub> "
        "(Chinese-only)"
    ) in index_en
    assert "P1/P2 internal contracts, P3 prompt-summary consumption, P4 history/API/Web low-sensitivity visibility, P5 data-quality scoring, and P6 migration/rollback notes" in index_en
    assert "#1386 market-phase analysis, migration, and rollback entry points" in index_en
    assert "Thêm bản kiểm kê ngữ cảnh AnalysisContextPack P0" in changelog
    assert "Thêm hợp đồng nội bộ AnalysisContextPack P1 và test tuần tự hoá có che nhạy cảm" in changelog
    assert "Thêm builder AnalysisContextPack P2" in changelog
    assert "Prompt runtime của phân tích thông thường và Agent được tích hợp tóm tắt ít nhạy cảm của AnalysisContextPack" in changelog
    assert "Overview ít nhạy cảm của AnalysisContextPack P4 được tích hợp vào chi tiết lịch sử" in changelog
    assert "AnalysisContextPack P5 thêm chấm điểm chất lượng dữ liệu" in changelog
    assert "Nêu rõ tài liệu, ranh giới di chuyển và rollback của AnalysisContextPack P6" in changelog
    assert "lối vào, di chuyển, rollback và mô tả hiển thị cho người dùng của phân tích trước phiên/trong phiên/sau phiên #1386 P7" in changelog
    assert "#1386 P5 thêm hàng rào quyết định trong phiên `dashboard.phase_decision` cho báo cáo phân tích cổ phiếu" in changelog
    assert "Tối ưu phân cấp thông tin ở trang chi tiết báo cáo Web" in changelog


def test_full_guides_cover_issue_1386_p7_user_migration_closeout() -> None:
    guide_en = (PROJECT_ROOT / "docs" / "full-guide_EN.md").read_text(encoding="utf-8")

    for token in (
        "Documentation, Configuration, And Migration Notes (Issue #1386 P7)",
        "pre-market / intraday / post-market analysis",
        "opening plan and watch conditions",
        "Intraday / lunch break / near close",
        "live state, risk, and opportunity alerts",
        "`analysis_phase=auto|premarket|intraday|postmarket`",
        "final report phase remains `report.meta.market_phase_summary.phase`",
        "Web main analysis / re-analysis / portfolio manual analysis",
        "no phase override selector",
        "the in-progress task panel shows the requested phase",
        "the final report page shows the final phase label",
        "Bot / CLI / schedule / default GitHub Actions",
        "Only consume public `market_phase_summary` and low-sensitivity `analysis_context_pack_overview`",
        "do not expose the full pack, prompt summary, news body text, or sensitive portfolio details",
        "Older callers that omit `analysis_phase` remain compatible",
        "Backtest queries support `analysis_phase=premarket|intraday|postmarket|unknown`",
        "`SAVE_CONTEXT_SNAPSHOT=false`",
        "does not disable current-run `AnalysisContextPack` construction",
        "low-sensitivity `analysis_context_pack_summary`",
        "`analysis_phase=postmarket`",
        "requires a release rollback or code rollback",
    ):
        assert token in guide_en


def test_full_guides_clarify_pack_summary_does_not_replace_legacy_payload_channels() -> None:
    guide_en = (PROJECT_ROOT / "docs" / "full-guide_EN.md").read_text(encoding="utf-8")


    assert "in this new pack-summary section" in guide_en
    assert "not full `news.content`" in guide_en
    assert "Existing `news_context`, Agent pre-fetched JSON, and `enhanced_context` raw-payload channels keep their pre-P3 behavior" in guide_en
    assert "`report.details.analysis_context_pack_overview`" in guide_en
    assert "completed `/api/v1/analysis/status/{task_id}`" in guide_en
    assert "The Web report page renders a collapsed data-block summary after Strategy and News" in guide_en
    assert "available/missing counts, non-zero other status counts, and trigger source" in guide_en
    assert "the Web report page shows the data-block summary collapsed after Strategy and News" in guide_en
    assert "API `details.context_snapshot` strips the top-level `analysis_context_pack_overview`" in guide_en
    assert "sync analysis responses also extract the overview from the just-persisted `analysis_history.context_snapshot`" in guide_en
    assert "new records do not guarantee this field when `SAVE_CONTEXT_SNAPSHOT=false`" in guide_en
    assert "AnalysisContextPack Data Quality Scoring and Prompt Limitations (Issue #1389 P5)" in guide_en
    assert "Intraday Decision Guardrails and Quality Checks (Issue #1386 P5)" in guide_en
    assert "`dashboard.phase_decision`" in guide_en
    assert "`fetch_failed`" in guide_en
    assert "adds quality score/level to the header" in guide_en
    assert "`report.meta.market_phase_summary`" in guide_en
    assert "API `details.context_snapshot` strips the top-level `market_phase_summary`" in guide_en
    assert "AnalysisContextPack Documentation, Migration, and Rollback (Issue #1389 P6)" in guide_en
    assert "`SAVE_CONTEXT_SNAPSHOT` is an existing environment variable" in guide_en
    assert "the full `analysis_history.context_snapshot` is not persisted" in guide_en
    assert "does not disable current-run `AnalysisContextPack` construction" in guide_en
    assert "There is no runtime pack master switch" in guide_en
