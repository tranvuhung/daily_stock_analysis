# AnalysisContextPack: kiểm kê P0, hợp đồng P1/P2, P3 Runtime Consumption, khả năng hiển thị P4, chất lượng dữ liệu P5, liên kết P6 của #1386 và di chuyển/rollback P6 của #1389

> Ghi chú (VN-only): phân bố chip (`chip_distribution`) và dòng tiền A-share đã bị gỡ; các trường/khối `chip` / `capital_flow` nhắc tới bên dưới chỉ còn là mô tả lịch sử và luôn vắng mặt với mã Việt Nam.

Trang này là tài liệu chuyên đề của Issue #1389, dùng để ghi lại nguồn thực tế, đường tiêu thụ, ranh giới trạng thái trường của ngữ cảnh phân tích DSA hiện tại, cùng hợp đồng nội bộ, builder, tiêu thụ ở runtime, khả năng hiển thị ít nhạy cảm, chấm điểm chất lượng dữ liệu, liên kết cảnh báo/danh mục/lịch sử/backtest, ranh giới di chuyển và rollback của `AnalysisContextPack`. P0 phụ trách kiểm kê hiện trạng và ranh giới hợp đồng; P1 chỉ thêm schema/envelope nội bộ, block catalog, quy ước kiểu và tuần tự hoá có che giấu dữ liệu; P2 chỉ lắp ráp pack từ các artifact sẵn có của pipeline; P3 chỉ đưa tóm tắt ít nhạy cảm vào phân tích thông thường và Prompt khởi đầu của Agent; P4 chỉ đưa overview ít nhạy cảm vào chi tiết lịch sử, phản hồi phân tích đồng bộ, completed task status và trang báo cáo Web; P5 trong cùng `PACK_VERSION = "1.0"` bổ sung chấm điểm chất lượng dữ liệu, trạng thái `fetch_failed`, giới hạn dữ liệu trong Prompt và hiển thị overview ít nhạy cảm; P6 của #1386 dùng lại cùng overview công khai để liên kết cảnh báo, danh mục, lịch sử, backtest và thông báo, đồng thời thêm block phụ trợ tuỳ chọn `portfolio` khi phân tích danh mục thủ công; P6 của #1389 chỉ bổ sung tài liệu, khả năng hiển thị cấu hình, hướng dẫn di chuyển và rollback, không thêm pack runtime, pack feature flag, DB migration hay phiên bản schema.

## Thuật ngữ và ranh giới

Repo hiện tại có nhiều bề mặt dữ liệu tên là context / snapshot, P0 phải phân định trước, tránh viết nhầm cấu trúc runtime hiện có thành pack tương lai.

| Thuật ngữ | Ý nghĩa hiện tại | Bên tiêu thụ chính hiện tại | Ranh giới P0 |
| --- | --- | --- | --- |
| `storage.get_analysis_context()` | Ngữ cảnh kỹ thuật rút gọn trong `src/storage.py`, sinh từ OHLCV hai ngày gần nhất trong cơ sở dữ liệu, gồm `today`, `yesterday`, `volume_change_ratio`, `price_change_ratio`, `ma_status`, v.v. Cách triển khai hiện tại nhận `target_date`, nhưng thực tế vẫn lấy dữ liệu hai ngày mới nhất. | Luồng chính phân tích thông thường, công cụ Agent `get_analysis_context` | Ghi nhận là nguồn đầu vào kỹ thuật lịch sử, không đồng nhất trực tiếp với pack tương lai. |
| `enhanced_context` | Ngữ cảnh prompt trong phân tích thông thường, do `src/core/pipeline.py` tăng cường dựa trên ngữ cảnh rút gọn từ DB, giá realtime, chip, xu hướng, cơ bản và thông tin ngôn ngữ. | Render prompt của `src/analyzer.py`, `_build_context_snapshot()` | Ghi nhận bề mặt đầu vào prompt hiện tại; P0 không đổi tên trường hay cấu trúc. |
| `analysis_history.context_snapshot` | Snapshot được lưu vào bảng lịch sử sau khi phân tích xong. Phân tích thông thường thường gồm `enhanced_context`, `news_content`, `realtime_quote_raw`, `chip_distribution_raw`; đường Agent lưu `initial_context`. | Chi tiết lịch sử, phản hồi analysis/status đồng bộ, backtest, một phần hiển thị fallback dữ liệu cơ bản | Ghi nhận là bề mặt tiêu thụ đã lưu trữ; phải giữ tương thích `context_snapshot.enhanced_context.date`. |
| Agent executor message context | Ngữ cảnh mà `AgentExecutor._build_user_message()` chèn vào tin nhắn người dùng lượt đầu, áp dụng cho đường `AGENT_ARCH=single`, hiện gồm mã cổ phiếu, loại báo cáo, ngôn ngữ đầu ra, `realtime_quote`, `chip_distribution`, `news_context`. | Tin nhắn LLM lượt đầu của single Agent | Ghi nhận các trường hiển thị ở lượt đầu hiện tại; P0 không bổ sung chèn runtime. |
| Agent orchestrator `AgentContext` | Ngữ cảnh dùng chung đa Agent do `AgentOrchestrator._build_context()` ghi, áp dụng cho đường `AGENT_ARCH=multi`, có thể chèn sẵn `realtime_quote`, `daily_history`, `chip_distribution`, `trend_result`, `news_context`. | Chuỗi đa Agent Technical / Intel / Risk / Decision | Ghi nhận là bề mặt dữ liệu dùng chung nội bộ của orchestrator; không chèn sẵn `fundamental_context`, việc `trend_result` có tồn tại hay không tuỳ vào caller có truyền vào hay không. |

## Phạm vi và phi mục tiêu của P0

Mục tiêu của P0 là để P1/P2/P3 sau này có thể thiết kế `AnalysisContextPack` dựa trên ranh giới thực tế của repo, thay vì cải tạo runtime trước.

- P0 bao phủ kiểm kê ngữ cảnh của bảy đường: phân tích thông thường, Agent, cảnh báo, danh mục, backtest, lịch sử, thông báo.
- P0 cố định bộ từ trạng thái chất lượng trường; P1 đã thêm schema nội bộ `AnalysisContextPack`, nhưng vẫn không thêm builder, không nối vào runtime, không công khai pack đầy đủ.
- P0 không thêm builder, không thêm mục cấu hình, không thêm trường cơ sở dữ liệu, không thay đổi payload API, báo cáo, lịch sử hay thông báo.
- P0 không nối vào runtime, không sửa logic phân tích, Agent, cảnh báo, danh mục, backtest hay thông báo trong `src/`.
- P0 không pack hoá `market_review`, `market_light` hay snapshot chuyên đề đèn giao thông thị trường; chúng chỉ được ghi nhận như `report_kind` khác trong snapshot lịch sử / ranh giới tiêu thụ chuyên đề.
- P0 lúc đó không đưa `fetch_failed` vào bộ từ trạng thái chất lượng trường; P5 đã bổ sung trạng thái này trong cùng umbrella 1.0, dùng để phân biệt rõ "không hỗ trợ" và "lần lấy dữ liệu này thất bại".
- P0 không viết thêm chi tiết triển khai vào README; trang này là tài liệu chuyên đề, được tìm thấy qua lối vào `docs/INDEX.md` / `docs/INDEX_EN.md`.

## Hợp đồng nội bộ P1

P1 triển khai `src/schemas/analysis_context_pack.py`, chỉ định nghĩa schema/envelope nội bộ, để builder P2 và tiêu thụ runtime P3 dùng lại cùng một cấu trúc. P1 không điền dữ liệu runtime, không thêm fetcher, không thay đổi Prompt, không ghi vào history/task/report metadata, cũng không lộ pack đầy đủ ra API, Web, Bot, Desktop hay thông báo.

Schema P1 gồm:

- `PACK_VERSION = "1.0"`, và đánh dấu phiên bản hợp đồng qua `AnalysisContextPack.pack_version`.
- `ContextFieldStatus`: bản đầu của P1 chỉ cho phép `available`, `missing`, `not_supported`, `fallback`, `stale`, `estimated`, `partial`; P5 đã bổ sung `fetch_failed`, biểu thị trường hoặc khối dữ liệu đã lấy thất bại rõ ràng ở lần này, không có nghĩa toàn bộ lần phân tích thất bại.
- `AnalysisSubject`: slot định danh cấp cao nhất, chỉ gồm `code`, `stock_name`, `market`; `exchange`, `currency`, `industry` để dành cho mở rộng sau, builder P2 không mở rộng schema P1, cũng không thêm lặp block `identity`.
- `AnalysisContextItem`: mục đầu vào cấp trường, gồm `status`, `value`, `source`, `timestamp`, `fallback_from`, `missing_reason`, `warnings`, `metadata`.
- `AnalysisContextBlock`: nhóm cấp khối dữ liệu, gồm `status`, `items`, `source`, `timestamp`, `warnings`, `metadata`, trong đó `items` là `Dict[str, AnalysisContextItem]`.
- `DataQuality`: P1 chỉ giữ container `warnings` và `metadata`; P5 đã bổ sung `overall_score`, `level`, `block_scores`, `limitations`, vẫn giữ ít nhạy cảm, không mang raw payload.
- `AnalysisContextPack`: envelope cấp cao nhất, gồm `pack_version`, `subject`, `phase`, `blocks`, `data_quality`, `metadata`, `created_at`.

Quy ước trường thời gian:

- `AnalysisContextPack.created_at` dùng `datetime`, được `model_dump(mode="json")` xuất thành chuỗi ISO 8601.
- `AnalysisContextItem.timestamp` và `AnalysisContextBlock.timestamp` dùng `Optional[str]`, quy ước là chuỗi datetime ISO 8601; schema P1 kiểm tra định dạng này khi khởi tạo, chỉ có ngày (date-only), thời gian bằng ngôn ngữ tự nhiên hoặc ngày phân tách bằng dấu gạch chéo sẽ bị từ chối; builder P2 khi dùng lại timestamp của artifact hiện có thì không ép chuyển đổi lần hai.

Ngữ nghĩa trạng thái:

- `block.status` biểu thị khả năng dùng được của cả khối.
- `item.status` biểu thị chất lượng cấp trường.
- P1 không triển khai suy ra tự động tổng hợp từ `item.status` lên `block.status`.

P1 Block Catalog:

| block key | Ngữ nghĩa P1 | Ranh giới P1 |
| --- | --- | --- |
| `quote` | Đầu vào liên quan tới giá realtime và báo giá | Chỉ định nghĩa vị trí có thể biểu đạt, không lấy hay điền dữ liệu. |
| `daily_bars` | Cửa sổ nến ngày đầy đủ và ngày của nến ngày đầy đủ gần nhất | P1 không phán đoán partial bar. |
| `technical` | Chỉ báo kỹ thuật, cấu trúc giá-khối lượng và mô hình | P1 không sinh chỉ báo. |
| `fundamentals` | Định giá, tăng trưởng, lợi nhuận, báo cáo tài chính và lợi ích cổ đông | P1 không thêm fetcher dữ liệu cơ bản. |
| `news` | Đầu vào tin tức, công bố thông tin, dư luận và sự kiện xúc tác | P1 không thay đổi tìm kiếm tin tức. |
| `portfolio` | Có nắm giữ hay không, tóm tắt tài khoản, giá vốn, số lượng, tỷ trọng vị thế và tóm tắt stale | P1 không đưa vào lịch sử giao dịch, dòng tiền mặt hay dữ liệu riêng tư đầy đủ của tài khoản. |
| `chip` / `capital_flow` | Chip, dòng tiền và hành vi dòng tiền lớn | Khoá mở rộng sau này, P1 chỉ cho phép biểu đạt trong hợp đồng. |
| `events` / `market_context` | Sự kiện rủi ro, độ rộng thị trường, chỉ số, ngành và môi trường điểm nóng | Khoá mở rộng sau này, không coi `market_review` / `market_light` là pack đơn mã của bản đầu. |

Trường `phase` chỉ nhận sản phẩm `MarketPhaseContext.to_dict()` của #1386, giữ `Dict[str, Any]`, không định nghĩa lại phase enum hay sub-model của phase.

Ranh giới che giấu dữ liệu:

- `AnalysisContextPack.to_safe_dict()` chạy `model_dump(mode="json")` trước, rồi gọi `redact_sensitive_mapping()`.
- `redact_sensitive_mapping()` chỉ che giấu đệ quy dict/list dựa trên key, khi khớp các key hoặc cụm nhạy cảm như `api_key`, `access_token`, `refresh_token`, `authorization_header`, `webhook_url`, `password`, `cookie`, `secret`, `token`, `sendkey`, `license_key` thì thay giá trị bằng `[REDACTED]`.
- P1 không quét giá trị chuỗi thông thường, không che giấu URL bằng regex, không coi `data_api` hay `api` / `key` trần là trúng khoá nhạy cảm, tránh mở rộng hợp đồng này thành một secrets engine tổng quát.

## Hợp đồng Builder P2

P2 thêm `AnalysisContextBuilder`, nhưng bản đầu chỉ làm assembler: lắp ráp `AnalysisContextPack` nội bộ từ các artifact mà pipeline phân tích thông thường đã có. Mục nghiệm thu "dùng lại nguồn dữ liệu hiện có" trong Issue được diễn giải trong slice này là dùng lại các artifact pipeline đã fetch như `realtime_quote`, `base_context`, `enhanced_context`, `trend_result`, `chip_data`, `fundamental_context`, `news_context`; bản thân builder là zero-fetch, không gọi DB, fetcher, SearchService, công cụ Agent hay provider cụ thể nào.

Hợp đồng đầu vào P2 dùng `PipelineAnalysisArtifacts`: `code`, `stock_name`, `market`, `phase`, `base_context`, `enhanced_context`, `realtime_quote`, `trend_result`, `chip_data`, `fundamental_context`, `news_context`, `news_result_count`, `metadata`. `build()` đơn mã và `build_batch()` hàng loạt dùng chung cấu trúc này, tránh phải đổi chữ ký lần nữa khi nối runtime ở P3.

Ranh giới lắp ráp block của P2:

- `subject` vẫn chỉ ghi ba trường `code`, `stock_name`, `market`, không mở rộng `AnalysisSubject`.
- `phase` chỉ nhận sản phẩm `MarketPhaseContext.to_dict()` được truyền vào, không suy ngược từ `enhanced_context`.
- `quote` được lắp từ `realtime_quote`; thiếu thì là `missing`; `source=fallback` hoặc `fallback_from` tường minh được ánh xạ thành `fallback`, nhưng `source` giữ nguồn thành công thực tế; `fallback_from` chỉ được điền khi artifact/metadata cung cấp tường minh, nếu không chỉ ghi warning code ổn định, không giả tạo chuỗi provider.
- `quote` truyền thẳng `fetched_at`, `provider_timestamp`, `is_stale`, `stale_seconds`, `fallback_from` của P3 #1386. Thứ tự ưu tiên trạng thái cố định là `STALE > FALLBACK > AVAILABLE`: các marker tường minh như `is_stale=True`, `price_stale`, `quote_stale`, `quote_stale_seconds` được đánh dấu `stale`; `stale_seconds` kèm `is_stale=False` chỉ là metadata, không tự suy ra stale. Builder chỉ ánh xạ artifact upstream, không chấm điểm chất lượng.
- `daily_bars` chỉ biểu đạt cửa sổ nến ngày đầy đủ, ưu tiên đọc `base_context.today`, `base_context.yesterday`, `base_context.date`, `base_context.data_missing`; date-only đặt vào `value` hoặc `metadata`, không ghi vào `timestamp`.
- `is_partial_bar`, `is_estimated`, `estimated_fields` trên `enhanced_context.today` được ưu tiên đưa vào `technical`; khi thiếu vẫn tương thích heuristic cũ là `enhanced_context.today.data_source` có dạng `realtime:*`. partial/estimated chỉ đi vào `technical`, `daily_bars` không mang partial/estimated, warning dùng `intraday_realtime_overlay`.
- `technical` ưu tiên dùng lại `trend_result.to_dict()`; không có trend artifact thì là `missing`.
- `chip` dùng lại `chip_data.to_dict()`; không có chip artifact thì mặc định `missing`, chỉ khi metadata/artifact đầu vào ghi rõ not_supported mới đánh dấu `not_supported`.
- `fundamentals` chỉ đọc tham số `fundamental_context`; `ok` ánh xạ thành `available`, `not_supported` ánh xạ thành `not_supported`, `partial` ánh xạ thành `partial`, sau P5 `failed` ánh xạ thành `fetch_failed` + reason code ổn định `fundamental_pipeline_failed`; không ghi nguyên văn `errors[]`.
- `news` là chuỗi khác khoảng trắng thì `available`, rỗng/khoảng trắng hoặc thiếu thì `missing`; `news_result_count` ghi vào pack metadata.

P2 không lắp `portfolio`, `events`, `market_context`, cũng không tách `capital_flow` thành block độc lập; bản đầu chỉ giữ nó trong coverage/source chain metadata của fundamentals. P2 lúc đó cũng không thay đổi Prompt, không để phân tích thông thường hay runtime Agent tiêu thụ pack, không ghi vào history/task/report metadata, không lộ pack đầy đủ ra API/Web/Bot/Desktop/thông báo; P5 chỉ bổ sung trên builder hiện có phần chấm điểm ít nhạy cảm, phân loại chi tiết `fetch_failed` và giới hạn Prompt, không thêm fetcher.

## P3 Runtime Consumption

P3 nối tiêu thụ runtime sau `AnalysisContextBuilder` của P2, nhưng bề mặt tiêu thụ giới hạn ở `analysis_context_pack_summary` ít nhạy cảm. `StockAnalysisPipeline` là bên sản xuất duy nhất của summary: trong đường phân tích thông thường và đường Agent, nó hoàn tất `PipelineAnalysisArtifacts` -> `AnalysisContextBuilder.build()` -> `format_analysis_context_pack_prompt_section()`, các bên downstream analyzer, single-agent, multi-agent chỉ nhận chuỗi summary, không tự xây pack đầy đủ, cũng không đọc giá trị gốc của block item trong `AnalysisContextPack.to_safe_dict()`.

Thứ tự Prompt của phân tích thông thường cố định là: thông tin cơ bản -> khối render `market_phase_context` của #1386 -> `analysis_context_pack_summary` -> các khối sẵn có như kỹ thuật, giá realtime, tin tức. `analysis_context_pack_summary` chỉ gồm subject, `pack_version`, `status` / `source` / `warnings` / `missing_reason` của block, `metadata.news_result_count`, `data_quality.warnings` và giới hạn dữ liệu ít nhạy cảm của P5, không được xuất raw payload như `news.content`, `trend_result`, `chip`, `fundamental_context`.

Đường Agent cũng chỉ truyền summary. `AgentExecutor._build_user_message()` chèn summary sau đoạn market phase, trước pre-fetched JSON; `AgentOrchestrator._build_context()` chỉ đặt summary vào `ctx.meta["analysis_context_pack_summary"]`, cấm ghi vào `ctx.data`; `BaseAgent._build_messages()` chèn summary sau user message của market phase, trước `_inject_cached_data()`. Đường Agent sau bước prefetch `_ensure_agent_history()` sẽ đọc `storage.get_analysis_context()` một lần làm nguồn trạng thái ít nhạy cảm cho `daily_bars`, chỉ khi đọc thất bại hoặc không có ngữ cảnh khả dụng mới đánh dấu `daily_bars_missing`, lần đọc này fail-open và không ghi raw payload nến ngày vào runtime context của Agent. Lượt đầu của Agent không dùng lại tìm kiếm tin tức của phân tích thông thường, nên block `news` là `missing` là trạng thái dự kiến của P3 hiện tại.

P3 lúc đó không lưu trữ pack đầy đủ, không thêm trường API/Web/Bot/Desktop, không thay đổi JSON schema của báo cáo, không ghi summary vào `analysis_history.context_snapshot`, task status hay report metadata; history snapshot và diagnostic snapshot sẽ loại bỏ các runtime prompt key như `market_phase_context`, `analysis_context_pack`, `analysis_context_pack_summary`. P4 trên nền đó thêm overview ít nhạy cảm, khả năng hiển thị chỉ bao phủ chi tiết lịch sử, phản hồi phân tích đồng bộ, completed task status và trang báo cáo Web; P5 tiếp tục dùng lại đường tiêu thụ summary, không đổi JSON schema đầu ra của LLM. Việc dùng lại pack cache ở cấp công cụ Agent vẫn là việc sau này.

## #1381 Daily Market Context

#1381 thêm một kênh tóm tắt môi trường thị trường hằng ngày cỡ nhỏ bên ngoài AnalysisContextPack, tránh pack hoá trực tiếp `market_review` / `market_light`. `DAILY_MARKET_CONTEXT_ENABLED` mặc định bật; khi `MARKET_REVIEW_ENABLED=true` và `DAILY_MARKET_CONTEXT_ENABLED=true`, `StockAnalysisPipeline` sẽ nạp ngữ cảnh thị trường trong ngày theo thị trường của cổ phiếu (`cn` / `hk` / `us`): ưu tiên dùng lại bản ghi cùng ngày cùng thị trường trong `analysis_history(code=MARKET, report_type=market_review)`; chỉ khi không có bản ghi cùng ngày mới gọi `run_market_review(..., return_structured=True, send_notification=False)` để sinh ngữ cảnh cho lần này, đồng thời dùng cache trong tiến trình để tránh cùng một Pipeline sinh lặp, và trên các đường chạy đồng thời của CLI/tác vụ định kỳ thì tuần tự hoá việc sinh bằng market review lock. `DAILY_MARKET_CONTEXT_ENABLED=false` chỉ tắt việc chèn tóm tắt ít nhạy cảm và guardrail thận trọng vào phân tích cổ phiếu, không tắt bản thân tổng kết thị trường.

**Background:** `#1381` tập trung vào việc dùng lại ngữ cảnh thị trường trong ngày và kiểm soát quay lui cho phân tích đơn mã, không thay đổi kiến trúc giai đoạn trong phiên, báo cáo ngày hay mô hình hoá trạng thái hiện có. Đoạn này nhất quán với mục #1381 trong [Unreleased] của `docs/CHANGELOG.md`, có thể dùng làm ranh giới hội tụ cho mô tả thay đổi của đợt này.
**Scope (phạm vi triển khai của đợt này):** `#1381` chỉ bao phủ việc chèn ngữ cảnh thị trường ở runtime backend, kiểm soát dùng lại theo ngày hiện tại/ngày giao dịch mục tiêu và guardrail thận trọng; không gồm API độc lập, hiển thị riêng kết quả giai đoạn trên Web, lưu trữ có cấu trúc báo cáo ngày bốn giai đoạn hay bảng trạng thái báo cáo ngày mới. Các lối vào chính liên quan là `main.py` (lập lịch và `--no-market-review`), `src/core/pipeline.py`, `src/core/market_review.py`, `src/services/daily_market_context.py`, `src/analyzer.py`, `src/analysis_context_pack_overview.py`, `src/agent/executor.py`, `src/agent/orchestrator.py`, `src/agent/agents/base_agent.py`, `src/daily_market_context_guardrail.py`; phía Web chỉ đồng bộ văn bản/trợ giúp của mục cài đặt `DAILY_MARKET_CONTEXT_ENABLED`, không thêm hiển thị kết quả giai đoạn.
**Ranh giới khép vòng nghiệm thu:** PR này chỉ tương ứng mục tiêu con về nối runtime và guardrail của `#1381`; trừ khi API độc lập, hiển thị giai đoạn trên Web, lưu trữ báo cáo ngày bốn giai đoạn và bảng trạng thái báo cáo ngày đã được triển khai và kiểm chứng trong các thay đổi sau, không được đánh dấu Issue #1381 là nghiệm thu hoàn tất.
**Acceptance Criteria (ranh giới nghiệm thu):** đợt này chỉ nghiệm thu theo runtime và lối vào cấu hình, không bao gồm nghiệm thu hiển thị giai đoạn độc lập trên API/Web UI trong quá trình PR. Đường nghiệm thu hiện giới hạn ở `tests/test_main_schedule_mode.py`, `tests/test_pipeline_daily_market_context.py`, `tests/test_daily_market_context.py`, `tests/test_daily_market_context_guardrail.py`, `tests/test_agent_executor.py`, `tests/test_config_env_compat.py`, `tests/test_config_registry.py` và `apps/dsa-web/tests/system_config_i18n.test.ts`. Các điểm bao phủ trọng tâm là: `--no-market-review` cấm kích hoạt sinh tổng kết thị trường, `DAILY_MARKET_CONTEXT_ENABLED=false` tắt chèn ngữ cảnh cổ phiếu nhưng giữ tổng kết thị trường, một lần schedule dùng lại cùng `target_date`, nạp ngữ cảnh đa thị trường (`cn,us`), `daily_market_context` chỉ được chèn một lần trong cùng luồng chính của một lần phân tích, phân tích thông thường và đường Agent áp dụng guardrail và không làm lộ `market_review_payload` gốc.
**Compatibility/Risk (tương thích và rủi ro):** `#1381` không thay đổi `provider/model/base_url`, model mặc định hay ngữ nghĩa dọn dẹp/điền ngược/di chuyển cấu hình; không thêm thay đổi cơ sở dữ liệu hay bảng cấu hình runtime. `main.py::_bootstrap_environment`, `src/core/pipeline.py`, `src/analyzer.py`, `src/agent/executor.py`, `src/agent/orchestrator.py`, `src/agent/agents/base_agent.py`, `src/services/daily_market_context.py`, `src/daily_market_context_guardrail.py` chỉ tiêu thụ ngữ cảnh LLM và tổng kết thị trường trên chuỗi đọc sẵn có, không thêm nhánh lưu hay ghi ngược `SystemConfig`. Căn cứ tương thích chính thức tiếp tục dùng `LiteLLM OpenAI-compatible` và `OpenAI Chat Completion` (xem phần "Bằng chứng tương thích và ranh giới kiểm chứng" bên dưới); cách rollback là rollback phát hành thông thường (revert các commit liên quan), nếu cần có thể kết hợp khởi động lại và dọn các mục ghi đè cùng tên từ `env_file` / `--env-file` / biến môi trường cấp tiến trình, để khôi phục cấu hình đã lưu trước đó của người dùng.
**Bằng chứng tương thích và ranh giới kiểm chứng:** đợt này chỉ dùng lại chuỗi cấu hình LLM sẵn có để đọc cấu hình, không thêm nhánh ghi `.env`, không thêm lối vào di chuyển/dọn dẹp/ghi ngược cấu hình. Căn cứ chính thức tiếp tục dùng: `LiteLLM OpenAI-compatible` <https://docs.litellm.ai/docs/providers/openai_compatible>, `OpenAI Chat Completion` <https://platform.openai.com/docs/api-reference/chat/create>; ràng buộc phiên bản xem cửa sổ hiện tại trong `requirements.txt` (`litellm`, `openai`). Đường code có thể truy vết: `main.py::_bootstrap_environment`, `src/analyzer.py::_init_litellm`, `src/agent/agents/base_agent.py::_get_analyzer_config` (chỉ đọc), `src/agent/executor.py`, `src/agent/orchestrator.py`, `src/core/pipeline.py`, `src/services/daily_market_context.py`, `src/daily_market_context_guardrail.py`. Các điểm kiểm chứng hồi quy là `tests/test_config_env_compat.py`, `tests/test_config_registry.py`, `tests/test_system_config_service.py`, `tests/test_system_config_api.py`, `tests/test_llm_channel_config.py`, `tests/test_market_review_runtime.py`.

Phân tích thông thường và phân tích Agent chỉ nhận các trường ít nhạy cảm: `daily_market_context` (region, trade_date, summary, risk_tags, source, position_cap tuỳ chọn) và đoạn Prompt `daily_market_context_summary`, không truyền `market_review_payload` đầy đủ, tin tức gốc, khoá bí mật hay cấu hình thông báo. Prompt của phân tích thông thường chèn tóm tắt thị trường sau đoạn giai đoạn thị trường, trước dữ liệu kỹ thuật; đường single Agent và đa Agent chèn cùng tóm tắt đó sau market phase, trước dữ liệu pre-fetched. Chat tự do với Agent chỉ chèn khi bên gọi đã cung cấp `daily_market_context` / `daily_market_context_summary`, không tự động kích hoạt tổng kết thị trường cho mỗi lần chat.

Hậu xử lý kết quả thêm guardrail môi trường thị trường thận trọng: khi tóm tắt hoặc nhãn cho thấy `high_risk`, `market_cooling`, `conservative`, `low_position_cap`, và đang ở ngữ cảnh thận trọng/rủi ro cao, quyết định `buy` do mô hình đưa ra (gồm các khuyến nghị kiểu mua như "mua ngay/mua đuổi/gia tăng vị thế mạnh tay") sẽ được làm mềm thành quan sát hoặc vị thế nhỏ chờ xác nhận, và hạ độ tin cậy cao xuống trung bình. Guardrail này chỉ sửa `AnalysisResult` của lần đó và phần giải thích giới hạn ít nhạy cảm trong dashboard, không thêm bảng cơ sở dữ liệu hay trường API. Cách rollback là revert service, việc chèn Prompt và code guardrail liên quan của #1381, các bản ghi lịch sử tổng kết thị trường hiện có vẫn giữ tương thích.

## P4: bản ghi lịch sử, trạng thái tác vụ và khả năng hiển thị trên Web

P4 chiếu `AnalysisContextPack` mà P3 đã xây thành `analysis_context_pack_overview` công khai ít nhạy cảm. Overview này được sinh bởi renderer chuyên dụng, API công khai không được trả về trực tiếp `AnalysisContextPack.to_safe_dict()` hay bản dump pack đầy đủ. Renderer chỉ xuất các trường whitelist: `pack_version`, `created_at`, `subject.code` / `stock_name` / `market`, `key` / `label` / `status` / `source` / `warnings` / `missing_reasons` của khối dữ liệu, `counts` đếm theo block status, `data_quality.warnings` cấp cao nhất và `metadata.trigger_source` / `metadata.news_result_count`. P5 bổ sung đối tượng ít nhạy cảm `data_quality` trên cùng overview, không lặp lại `warnings` cấp cao nhất.

Overview không xuất raw payload `blocks.*.items`, `items.value`, `news.content`, `trend_result`, `chip`, `fundamental_context`, cũng không xuất các key hay giá trị nhạy cảm như `api_key`, `token`, `cookie`, `webhook_url`, `password`, `secret`, `authorization`, `sendkey`, `license_key`.

Bề mặt lưu trữ của P4 chỉ ghi `analysis_context_pack_overview` vào cấp cao nhất của `analysis_history.context_snapshot`. Các trường prompt runtime vẫn bị loại khỏi `enhanced_context` và history snapshot: `market_phase_context`, `analysis_context_pack`, `analysis_context_pack_summary` không đi vào chi tiết lịch sử công khai hay trạng thái tác vụ. Khi `SAVE_CONTEXT_SNAPSHOT=false` thì không lưu toàn bộ `analysis_history.context_snapshot`, do đó cũng không lưu overview, `market_phase_summary`, `enhanced_context` hay các trường raw snapshot; bản ghi cũ hoặc bản ghi thiếu overview tiếp tục trả về trường rỗng, không ảnh hưởng việc đọc chi tiết lịch sử.

Trường API công khai cố định là `report.details.analysis_context_pack_overview`, phía Web đọc `analysisContextPackOverview` sau khi chuyển camelCase sâu. Các bề mặt nối gồm:

- `GET /api/v1/history/{record_id}` chi tiết lịch sử.
- `AnalysisResultResponse.report.details` trả về từ `POST /api/v1/analysis/analyze` đồng bộ, nhưng overview phụ thuộc vào `analysis_history.context_snapshot` đã được lưu; khi `SAVE_CONTEXT_SNAPSHOT=false`, bản ghi mới không đảm bảo trả về overview.
- `GET /api/v1/analysis/status/{task_id}` ở trạng thái completed, gồm enrichment của hàng đợi trong bộ nhớ và DB completed fallback.

`details.context_snapshot` mà API trả cho Web sẽ được `sanitize_context_snapshot_for_api()` loại bỏ `analysis_context_pack_overview` cấp cao nhất, tránh panel raw snapshot hiển thị trùng hoặc bị coi là bản xuất ngữ cảnh đầy đủ; overview chỉ được lấy riêng qua `extract_analysis_context_pack_overview()`. Đường Agent và đường phân tích thông thường ghi cùng một hình dạng overview, khi Agent không có số lượng tin tức thì `metadata.news_result_count` có thể rỗng.

Hiển thị Web của P4 chỉ render `AnalysisContextSummary` ở trang chi tiết báo cáo, vị trí sau các mốc giá chiến lược và tin tức, trước chẩn đoán vận hành; khu vực này mặc định thu gọn, phần đầu khi thu gọn hiển thị số khả dụng, số thiếu, số đếm các trạng thái khác khác 0 và nguồn kích hoạt, sau khi mở rộng mỗi khối dữ liệu chỉ hiển thị trạng thái, nguồn, cảnh báo và giải thích. Khi nguồn rỗng hiển thị "Không ghi nhận nguồn đầu vào"; dòng giải thích dịch các nguyên nhân thiếu đã biết thành nguyên nhân, ảnh hưởng tới lần phân tích này và gợi ý xử lý ngắn gọn, đồng thời giữ mã chẩn đoán trong ngoặc, với nguyên nhân chưa biết thì đưa gợi ý chung theo trạng thái block. Các trạng thái hạ cấp không có nguyên nhân thiếu như `fallback`, `stale`, `estimated`, `partial` cũng được giải thích trên cùng dòng giải thích, không thêm trường xử lý, phạm vi hay bằng chứng. Tin tức liên quan trên trang báo cáo được nạp qua endpoint độc lập, việc có hay không không thể suy ra từ `metadata.news_result_count` của overview; khu vực tin tức chỉ giải thích bản thân nó là tin tức bổ sung của trang báo cáo, khối dữ liệu đầu vào chỉ giải thích tin tức có đi vào lần phân tích LLM này hay không, tránh gộp hai phạm vi dữ liệu thành cùng một tập kết quả. Khu vực mở rộng vẫn hiển thị số đếm trạng thái và số kết quả tin tức. Sau P5, phần đầu khi thu gọn còn hiển thị điểm/mức chất lượng, sau khi mở rộng hiển thị `limitations` và trạng thái `fetch_failed`. Khi không có overview thì không render placeholder. Trong P4b của #1386, Web hiển thị nhãn giai đoạn `report.meta.market_phase_summary` trên cùng trang chi tiết báo cáo, và tiếp tục dùng lại tóm tắt chất lượng dữ liệu ít nhạy cảm này; không mở rộng bề mặt công khai của pack đầy đủ, Prompt summary, raw payload hay các trường nội bộ của snapshot. P4/P5 không bao phủ tóm tắt chất lượng dữ liệu AnalysisContextPack của TaskPanel ở trạng thái pending/processing hay khả năng hiển thị overview đang chạy qua SSE, không sửa tóm tắt thông báo, hiển thị riêng của Bot/Desktop hay overview của `market_review`.

## P5: chấm điểm chất lượng dữ liệu và giới hạn dữ liệu trong Prompt

P5, với tiền đề không nâng `PACK_VERSION`, không thêm fetcher, không thêm mục cấu hình, không di chuyển lịch sử, bổ sung ba việc: chấm điểm chất lượng dữ liệu nội bộ ít nhạy cảm, khối giới hạn dữ liệu trong Prompt dùng chung cho mọi mô hình, và mở rộng khả năng hiển thị ít nhạy cảm của `analysis_context_pack_overview` hiện có. P5 của #1389 vẫn không thay đổi JSON schema đầu ra của LLM, cũng không ép ghi lại ở hậu xử lý; P5 của #1386 sẽ tiêu thụ chất lượng đầu vào ít nhạy cảm ở đây, và xuất các trường hành động trong phiên cùng kết quả guardrail chất lượng trong `dashboard.phase_decision` của báo cáo.

Hợp đồng trạng thái thêm `fetch_failed`, dùng cho "trường hoặc khối dữ liệu hiện tại đã lấy thất bại rõ ràng ở lần này". Bản đầu chỉ dùng khi artifact hiện có thất bại rõ ràng, ví dụ `fundamental_context.status == "failed"`; tin tức rỗng, chưa cấu hình tìm kiếm, không có artifact quote realtime hoặc thiếu chip vẫn giữ ngữ nghĩa `missing` / `not_supported` sẵn có, tránh báo nhầm năng lực chưa bật thành lấy dữ liệu thất bại. `fetch_failed` không có nghĩa toàn bộ lần phân tích thất bại.

`DataQuality` bổ sung các trường ít nhạy cảm sau, và giữ `warnings` / `metadata` cũ:

- `overall_score: Optional[int]`: tổng điểm 0-100.
- `level: Optional["good"|"usable"|"limited"|"poor"]`: `>=85 good`, `>=70 usable`, `>=55 limited`, còn lại `poor`.
- `block_scores: Dict[str, int]`: điểm trạng thái của sáu khối cố định.
- `limitations: List[str]`: tối đa 5 dòng giải thích giới hạn ổn định, dùng dạng `block: status`.

Chấm điểm chỉ tính sáu khối cố định, không chuẩn hoá lại khi thiếu khối phụ trợ, block mới thêm trong tương lai không tự động ảnh hưởng tổng điểm. Trọng số cố định là `quote=25`, `daily_bars=25`, `technical=25`, `news=10`, `fundamentals=10`, `chip=5`; điểm trạng thái cố định là `available=100`, `partial=75`, `estimated=75`, `not_supported=70`, `fallback=65`, `stale=50`, `missing=35`, `fetch_failed=25`. Công thức tổng điểm là `round(sum(block_score * weight) / 100)`.

`limitations` ưu tiên liệt kê `stale`, `fallback`, `missing`, `fetch_failed`, `partial`, `estimated` của các khối cốt lõi `quote` / `daily_bars` / `technical`; tiếp theo liệt kê `fetch_failed`, `fallback`, `stale` của các khối phụ trợ `news` / `fundamentals` / `chip`. Khối phụ trợ chỉ đơn thuần thiếu thì không vào danh sách giới hạn, tránh diễn giải việc thiếu tin tức, chưa cấu hình tìm kiếm hay năng lực không hỗ trợ thành tin tốt/tin xấu.

Giới hạn dữ liệu trong Prompt chỉ được render trong `format_analysis_context_pack_prompt_section()`, ngay sau pack summary, vì vậy phân tích thông thường, single Agent và multi-agent dùng lại cùng một đường tiêu thụ. Tiêu đề khối trong Prompt luôn là `## Data Limitations` (tiếng Anh, cho mọi ngôn ngữ báo cáo); nhãn hiển thị trong báo cáo tiếng Việt là "Hạn chế dữ liệu". Chỉ khi có score thật mới xuất dòng điểm. Nếu `quote`, `daily_bars` hoặc `technical` ở trạng thái stale/fallback/missing/fetch_failed/partial/estimated, Prompt yêu cầu rõ `confidence_level` của JSON cuối cùng không được là `High` (Cao). Prompt tiếp tục chỉ dùng status/source/warnings/missing_reason/điểm ít nhạy cảm, không xuất raw payload, nội dung tin tức, giá trị gốc của xu hướng, secret, token hay webhook.

P2-full của #1386 bổ sung, sau score/limitations của P5 và trước confidence/safety, ràng buộc chéo tối thiểu `phase × degraded data`: khi `AnalysisContextPack.phase` đến từ `MarketPhaseContext` hợp lệ, và `quote`, `daily_bars` hoặc `technical` có trạng thái degraded, Prompt chỉ bổ sung việc chất lượng dữ liệu giới hạn phán đoán trong phiên, kế hoạch mở cửa hay phân tích thận trọng ra sao ở giai đoạn hiện tại; nó không thay thế quy tắc confidence/safety của P5, cũng không nhắc lại văn bản phase-only của `market_phase_context`. Khi `pack.phase` thiếu, không phải dict hoặc chứa phase không hợp lệ thì fail-open, chỉ giữ giới hạn dữ liệu chung của P5.

Overview chỉ mở rộng bề mặt công khai hiện có: whitelist của `analysis_context_pack_overview.data_quality` gồm `overall_score`, `level`, `block_scores`, `limitations`, không công khai lặp `warnings`. `render_analysis_context_pack_overview()` và `extract_analysis_context_pack_overview()` / persisted sanitizer đều làm sạch đối tượng này; overview cũ thiếu `data_quality` vẫn đọc bình thường. `details.context_snapshot` tiếp tục loại bỏ `analysis_context_pack_overview` cấp cao nhất, không công khai pack đầy đủ.

## P6: liên kết cảnh báo, danh mục, lịch sử và backtest

P6 của #1386 không thêm phiên bản pack, cũng không lộ pack đầy đủ ra thêm bề mặt công khai nào. Nó chỉ dùng lại `analysis_context_pack_overview` đã định nghĩa ở P4/P5 và `market_phase_summary` đã định nghĩa ở #1386:

- Bản ghi kích hoạt cảnh báo vẫn ghi vào trường văn bản `alert_triggers.diagnostics` hiện có; khi diagnostics có thể JSON hoá, worker sẽ gộp `analysis_visibility.analysis_context_pack_overview`, nguồn chỉ cho phép overview mà evaluator đã mang theo hoặc snapshot lịch sử trong 30 ngày gần nhất. Diagnostics thuần văn bản cũ không bị ghi đè, trường dẫn xuất của API rỗng và source là `legacy_text`.
- Phân tích danh mục thủ công xây `portfolio_context` ít nhạy cảm qua API và truyền vào pipeline; builder sẽ thêm block tuỳ chọn `portfolio` vào pack. Block này chỉ gồm ID/name tài khoản, symbol, market, currency, quantity, avg cost, total cost, unrealized PnL, price source/provider/date/stale/available và cost method, không gồm lịch sử giao dịch, dòng tiền mặt, nội dung tin tức, Prompt, khoá bí mật hay webhook.
- Block `portfolio` là khối phụ trợ, `metadata={"auxiliary": true, "quality_weighted": false}`, không thay đổi trọng số, tổng điểm hay quy ước limitations của sáu khối cố định `quote`, `daily_bars`, `technical`, `news`, `fundamentals`, `chip` của P5.
- `portfolio_context` chỉ được truyền bên trong quá trình thực thi tác vụ; `TaskInfo.to_dict()`, danh sách tác vụ, payload SSE `task_created/task_started/task_completed/task_failed/task_progress` không lộ đối tượng này.
- Danh sách lịch sử, lịch sử đơn mã, StockBar và kết quả backtest chỉ đọc `market_phase_summary` công khai ở cấp cao nhất của `context_snapshot`; bản ghi cũ, `SAVE_CONTEXT_SNAPSHOT=false` hoặc phân tích cú pháp thất bại trả về `null` / `unknown`, không thất bại.
- Bộ lọc phase của backtest chỉ chia bucket dựa trên summary công khai: `premarket` giữ premarket, `intraday|lunch_break|closing_auction` gộp vào intraday, `postmarket` giữ postmarket, `non_trading|missing|invalid` gộp vào unknown. Khi lọc theo phase, repository đọc hàng loạt kết quả và snapshot theo điều kiện SQL trước, tầng service chia bucket rồi mới phân trang và thống kê, tránh lọc tạm thời sau khi tầng API đã phân trang.
- Tóm tắt thông báo chỉ tiêu thụ `market_phase_summary` và `analysis_context_pack_overview.data_quality`, xuất giai đoạn, trigger source, warning partial-bar, mức chất lượng và hai limitations đầu; không xuất raw pack, chuỗi Prompt `analysis_context_pack_summary`, nội dung tin tức hay chi tiết nhạy cảm của danh mục.

## P6: tài liệu, di chuyển và rollback

P6 không thay đổi hành vi runtime của P1-P5, chỉ viết thành tài liệu ổn định các ranh giới hợp đồng, khả năng hiển thị, cấu hình, di chuyển và rollback đã triển khai. Nó không thêm feature flag bật/tắt pack, không nâng `PACK_VERSION = "1.0"`, không thêm tham số API, không thay đổi JSON schema của báo cáo, cũng không làm migration cơ sở dữ liệu.

Bốn bề mặt dữ liệu phải được hiểu tách biệt:

| Bề mặt dữ liệu | Vị trí | Khả năng hiển thị | Ranh giới P6 |
| --- | --- | --- | --- |
| Pack đầy đủ nội bộ | Sản phẩm của `AnalysisContextPack` / `AnalysisContextBuilder` | Chỉ dùng trong runtime nội bộ | Không làm API công khai, không ghi vào lịch sử, không cam kết wire contract ổn định ra bên ngoài. |
| Tóm tắt LLM ít nhạy cảm | `analysis_context_pack_summary` | Prompt của phân tích thông thường, single Agent, multi-agent | Chỉ gồm subject, pack version, block status/source/warnings/missing reason, số kết quả tin tức và giới hạn dữ liệu; không gồm `items.value`, nội dung tin tức, raw payload xu hướng/chip/cơ bản, secret, token hay webhook. |
| Overview công khai ít nhạy cảm | `report.details.analysis_context_pack_overview` | Chi tiết lịch sử, phản hồi phân tích đồng bộ, completed task status, trang báo cáo Web | Chỉ xuất trường whitelist và điểm ít nhạy cảm `data_quality`; không xuất pack đầy đủ, Prompt summary hay raw payload. |
| Snapshot ngữ cảnh lịch sử | `analysis_history.context_snapshot` | Sau khi lưu, phục vụ đọc lịch sử/API/Web/chẩn đoán | `details.context_snapshot` qua `sanitize_context_snapshot_for_api()` loại bỏ `analysis_context_pack_overview` và `market_phase_summary`, tránh panel raw công khai lặp các tóm tắt ổn định. |

Ma trận khả năng hiển thị của tóm tắt:

| Bề mặt tiêu thụ | Nội dung được lộ | Nội dung không lộ |
| --- | --- | --- |
| LLM Prompt | Tóm tắt trạng thái ít nhạy cảm `analysis_context_pack_summary` và giới hạn dữ liệu | Pack đầy đủ, `items.value`, nội dung tin tức, raw payload xu hướng/chip/cơ bản, secret/token/webhook |
| `GET /api/v1/history/{record_id}` | `report.details.analysis_context_pack_overview` | Pack đầy đủ, Prompt summary, bản trùng raw `analysis_context_pack_overview` |
| `POST /api/v1/analysis/analyze` đồng bộ | `report.details.analysis_context_pack_overview`, với tiền đề lịch sử lần này đã lưu `analysis_history.context_snapshot` | Pack đầy đủ, Prompt summary |
| `GET /api/v1/analysis/status/{task_id}` completed | `status.result.report.details.analysis_context_pack_overview` | Pack đầy đủ, Prompt summary |
| Trang báo cáo Web | `AnalysisContextSummary` mặc định thu gọn, hiển thị trạng thái block, nguồn, cảnh báo, giải thích gồm ảnh hưởng/gợi ý/mã chẩn đoán, điểm chất lượng và giới hạn | Pack đầy đủ, raw payload, Prompt summary, trạng thái kết quả tin tức do trang báo cáo nạp độc lập |
| raw `details.context_snapshot` | Snapshot lịch sử sau khi loại bỏ | `analysis_context_pack_overview`, `market_phase_summary` cấp cao nhất |
| Hiển thị riêng của thông báo, Bot, Desktop | P6 không thêm hiển thị riêng | Pack đầy đủ, Prompt summary, raw payload |

Tập đầy đủ trạng thái chất lượng trường giữ là `available`, `missing`, `not_supported`, `fallback`, `stale`, `estimated`, `partial`, `fetch_failed`. Các trạng thái này giải thích chất lượng dữ liệu đầu vào, không biểu thị bản thân tác vụ phân tích, cảnh báo, backtest hay việc gửi thông báo thành công hay thất bại.

Ranh giới che giấu dữ liệu:

- `AnalysisContextPack` đầy đủ không đi vào API công khai, Web, thông báo, Bot hay hiển thị riêng của Desktop.
- `AnalysisContextPack.to_safe_dict()` chỉ là helper tuần tự hoá an toàn nội bộ; overview công khai vẫn phải được chiếu qua `render_analysis_context_pack_overview()`.
- Cả `analysis_context_pack_summary` lẫn overview đều không được xuất `items.value`, nội dung tin tức, raw payload `trend_result`, `chip`, `fundamental_context`, API key, token, cookie, webhook URL đầy đủ, mật khẩu email, secret, authorization, sendkey hay license key.
- Khi đọc lại overview đã lưu phải đi qua `extract_analysis_context_pack_overview()` / persisted sanitizer; panel minh bạch của API phải tiếp tục dùng `sanitize_context_snapshot_for_api()` để loại bỏ các tóm tắt ổn định ở cấp cao nhất.

Ranh giới di chuyển:

- P6 không làm DB migration; bản ghi lịch sử cũ thiếu `analysis_context_pack_overview` hoặc `data_quality` thì trả về trường rỗng, báo cáo vẫn đọc bình thường.
- `SAVE_CONTEXT_SNAPSHOT=true` là hành vi mặc định, tiếp tục lưu `analysis_history.context_snapshot` làm nguồn minh bạch lịch sử và chẩn đoán.
- `SAVE_CONTEXT_SNAPSHOT=false` hoặc CLI `--no-context-snapshot` sẽ ngừng lưu toàn bộ `analysis_history.context_snapshot`; nói cách khác, lịch sử mới không lưu toàn bộ `analysis_history.context_snapshot`, bao gồm `enhanced_context`, `market_phase_summary`, `analysis_context_pack_overview`, `diagnostics`, `realtime_quote_raw` và các trường raw snapshot khác.
- Tắt lưu trữ không ảnh hưởng việc xây `AnalysisContextPack` của lần đó, việc chèn `analysis_context_pack_summary` vào Prompt, cũng không ảnh hưởng `result.diagnostic_context_snapshot` trong bộ nhớ.

Cách rollback:

| Biện pháp | Tác dụng | Không làm được gì |
| --- | --- | --- |
| Rollback phát hành hoặc code các thay đổi liên quan P3-P5 | Gỡ bỏ việc nối pack prompt summary, overview và chất lượng dữ liệu | - |
| `SAVE_CONTEXT_SNAPSHOT=false` hoặc `--no-context-snapshot` | Ngừng lưu `context_snapshot` lịch sử mới, do đó không còn công khai overview / phase summary / raw snapshot từ lịch sử mới | Không thể tắt việc xây pack của lần đó hay summary ít nhạy cảm trong LLM Prompt |
| Công tắc tổng của pack ở runtime | Hiện không tồn tại | Không thể tắt việc nối pack P3-P5 chỉ bằng một env; cần rollback code hoặc thiết kế riêng sau này |

## Trạng thái chất lượng trường

Trạng thái chất lượng trường của pack tương lai được P0 cố định bảy từ trước; P5 bổ sung `fetch_failed` trong cùng umbrella 1.0. Chúng mô tả chất lượng của trường hoặc khối dữ liệu, không mô tả quy trình nghiệp vụ có thành công hay không.

| Trạng thái | Ý nghĩa | Ví dụ ranh giới |
| --- | --- | --- |
| `available` | Trường tồn tại, nguồn và timestamp giải thích được, đường hiện tại dùng bình thường được. | Giá realtime trả về giá và nguồn; cửa sổ nến K lịch sử đáp ứng nhu cầu tính toán. |
| `missing` | Đường hiện tại cần trường này, nhưng thực tế không lấy được hoặc rỗng. | DB không có nến ngày gần nhất, phân tích thông thường đi vào kết quả `data_missing`. |
| `not_supported` | Thị trường, nguồn dữ liệu hoặc đường hiện tại không hỗ trợ trường này, không nên báo nhầm là lỗi. | Một số thị trường không có phân bố chip hay dòng tiền. |
| `fallback` | Nguồn ưu tiên không dùng được, đã dùng nguồn dự phòng hoặc đường cũ. | Giá danh mục fallback từ giá realtime sang giá đóng cửa lịch sử. |
| `stale` | Trường tồn tại, nhưng độ mới về thời gian không đủ. | `price_stale` / `fx_stale` trong định giá danh mục. |
| `estimated` | Trường là giá trị ước tính, không nên coi là sự thật đầy đủ. | Trong phiên dùng giá realtime bù bar hôm nay rồi sinh ước tính kỹ thuật. |
| `partial` | Khối dữ liệu dùng được một phần, thiếu một phần. | Đèn giao thông thị trường `data_quality=partial` hoặc công cụ trả về `partial_cache`. |
| `fetch_failed` | Đường hiện tại xác nhận đã thử lấy dữ liệu, nhưng lần lấy này thất bại. | `fundamental_context.status == "failed"` được ánh xạ thành block cơ bản lấy dữ liệu thất bại. |

## Ánh xạ trạng thái hiện có

Repo hiện có khá nhiều từ trạng thái. P0 chỉ xác lập quan hệ ánh xạ hoặc không ánh xạ, tránh sau này trộn trạng thái kết quả nghiệp vụ vào enum chất lượng trường.

| Từ hoặc trường hiện có | Vị trí hiện tại | Quan hệ đề xuất | Giải thích |
| --- | --- | --- | --- |
| `data_missing` | Kết quả thiếu dữ liệu lịch sử của phân tích thông thường | Có thể ánh xạ sang `missing` | Đây là thiếu đầu vào cốt lõi, không phải trạng thái nghiệp vụ thành công. |
| `cache_hit` / `partial_cache` | Công cụ dữ liệu lịch sử của Agent | `partial_cache` có thể ánh xạ sang `partial` | `cache_hit` là metadata nguồn/bộ nhớ đệm, không phải trạng thái chất lượng. |
| `source` / `data_source` / `realtime_source` | Nguồn dữ liệu, cảnh báo, snapshot ngữ cảnh | Không ánh xạ | Đây là metadata nguồn, nên được lưu song song với trạng thái chất lượng trường. |
| `price_source=missing` | Snapshot danh mục | Có thể ánh xạ sang `missing` | Biểu thị giá định giá không khả dụng. |
| `price_stale` / `fx_stale` | Snapshot danh mục | Có thể ánh xạ sang `stale` | Giữ trường gốc làm metadata nghiệp vụ. |
| `triggered` / `skipped` / `degraded` / `failed` | Đánh giá và ghi nhận cảnh báo | Không ánh xạ | Đây là kết quả đánh giá quy tắc hoặc ghi nhận, không phải trạng thái chất lượng cấp trường. |
| `insufficient_data` / `completed` / `error` | Dịch vụ backtest | Không ánh xạ | Đây là trạng thái thực thi backtest; có thể giải thích nguyên nhân kích hoạt trong tóm tắt pack. |
| `sent` / `no_channel` / `partial_failed` / `all_failed` | Gửi thông báo | Không ánh xạ | Đây là kết quả gửi thông báo, không thể suy ngược chất lượng đầu vào phân tích. |
| `data_quality=ok/partial/unavailable` | Đèn giao thông thị trường | `partial` có thể ánh xạ, `unavailable` tuỳ tình huống trường mà ánh xạ sang `missing` hoặc `not_supported` | P0 không đưa đèn giao thông thị trường vào pack đơn mã bản đầu. |
| `fetch_failed` | Phân loại chi tiết chất lượng dữ liệu | P5 ánh xạ sang `fetch_failed` | Chỉ dùng khi artifact hiện có thất bại rõ ràng, không có nghĩa toàn bộ lần phân tích thất bại. |

## Kiểm kê bảy đường

### Phân tích thông thường

Luồng chính của phân tích thông thường lắp ráp đầu vào trong `src/core/pipeline.py`: trước tiên đọc `storage.get_analysis_context()`, sau đó tuỳ khả dụng bổ sung giá realtime, chip, phân tích xu hướng, tin tức, dữ liệu cơ bản và ngôn ngữ báo cáo, cuối cùng giao cho `src/analyzer.py` render prompt. Điểm trùng lặp hiện tại chủ yếu là trường realtime đồng thời tồn tại trong `enhanced_context.realtime`, `realtime_quote_raw` và report meta; về đặt tên có nhiều trường nguồn như `source`, `data_source`, `realtime_source`.

Pack bản đầu có thể trích từ đường phân tích thông thường định danh cốt lõi đơn mã, giá, nến ngày, kỹ thuật, tin tức, cơ bản và tóm tắt chất lượng dữ liệu; P0 không thay đổi `_enhance_context()`, `_build_context_snapshot()` hay analyzer prompt.

### Agent

Agent có ba lớp bề mặt dữ liệu cần ghi nhận tách biệt. Đường Agent trong `src/core/pipeline.py` xây `initial_context`, cố định gồm `fundamental_context`, và thêm `trend_result` khi khả dụng, cuối cùng được lưu làm `context_snapshot` của đường Agent. `AgentExecutor._build_user_message()` chỉ áp dụng cho `AGENT_ARCH=single`, tin nhắn lượt đầu chỉ chèn tường minh các ngữ cảnh đã lấy như `realtime_quote`, `chip_distribution`, `news_context`, không chèn tường minh `fundamental_context` hay `trend_result`. `AgentOrchestrator._build_context()` áp dụng cho `AGENT_ARCH=multi`, có thể chèn sẵn `realtime_quote`, `daily_history`, `chip_distribution`, `trend_result`, `news_context`, các trường đi vào `AgentContext` này sẽ được chèn vào tin nhắn của stage agent dưới dạng pre-fetched data; nhưng orchestrator không chèn sẵn `fundamental_context`. `trend_result` không mặc nhiên tồn tại, tuỳ vào caller có truyền vào hay không.

Công cụ Agent còn gọi độc lập các công cụ như `get_realtime_quote`, `get_daily_history`, `get_chip_distribution`, `get_analysis_context`, `get_stock_info`, dễ sinh request trùng với bước lấy trước của phân tích thông thường. Việc sinh pack hiện tại chỉ dùng lại trạng thái khả dụng nến ngày của `storage.get_analysis_context()` sau khi Agent prefetch lịch sử, không dùng lại hay lộ pack cache đầy đủ cấp công cụ; P5 mới quyết định có làm chấm điểm chất lượng dữ liệu sâu hơn và dùng lại cache công cụ hay không.

### Cảnh báo

Luồng cảnh báo trong `src/services/alert_worker.py` đánh giá quy tắc, ghi lịch sử kích hoạt và phân phối thông báo, ngữ nghĩa trường cụ thể xem [Trung tâm cảnh báo realtime](alerts.md). Các trạng thái cảnh báo như `triggered`, `skipped`, `degraded`, `failed` là trạng thái đánh giá quy tắc hoặc ghi nhận, không được ghi trực tiếp vào enum chất lượng trường.

Pack bản đầu không coi việc đánh giá quy tắc cảnh báo là khối dữ liệu đầu vào; cảnh báo sau này chỉ tiêu thụ tóm tắt chất lượng trường của pack, ví dụ giá cốt lõi có fallback, có stale, có partial hay không.

### Danh mục

Snapshot danh mục tổng hợp tài khoản, vị thế, giá vốn, giá, tỷ giá và đầu vào rủi ro trong `src/services/portfolio_service.py`, cấu trúc đầu ra API nằm ở `api/v1/schemas/portfolio.py`. Hiện đã có các trường như `price_source`, `price_provider`, `price_date`, `price_stale`, `price_available`, `fx_stale`.

Pack bản đầu có thể ghi "có nắm giữ hay không, tóm tắt tài khoản, giá vốn, số lượng, tỷ trọng vị thế, lãi/lỗ chưa thực hiện, tóm tắt stale của giá/tỷ giá", nhưng không đưa vào lịch sử giao dịch, dòng tiền mặt, sự kiện doanh nghiệp hay dữ liệu riêng tư đầy đủ của tài khoản.

### Backtest

Dịch vụ backtest tiêu thụ bản ghi phân tích lịch sử và dữ liệu nến ngày trong `src/services/backtest_service.py` và `src/repositories/backtest_repo.py`. `parse_analysis_date_from_snapshot()` hiện có dựa vào `analysis_history.context_snapshot.enhanced_context.date` để phân tích ngày phân tích.

P0 phải đánh dấu `enhanced_context.date` là ranh giới tương thích. Pack sau này có thể thêm trường ngày rõ ràng hơn, nhưng không được xoá hay đổi tên vị trí ngày trong snapshot lịch sử hiện tại mà không có di chuyển.

### Lịch sử

Chi tiết lịch sử trả về các trường như `raw_result`, `news_content`, `context_snapshot` trong `src/services/history_service.py`, `api/v1/endpoints/history.py`, `api/v1/schemas/history.py`. Phản hồi analysis/status đồng bộ cũng đọc `context_snapshot.enhanced_context`, `realtime_quote_raw` và fallback dữ liệu cơ bản trong `api/v1/endpoints/analysis.py`.

P0 chỉ ghi nhận bề mặt tiêu thụ lịch sử. Pack đầy đủ không nên mặc định công khai ra chi tiết lịch sử hay API công khai; nếu P4 sau này cần hiển thị, nên ưu tiên lộ tóm tắt, nguồn và giải thích hạ cấp.

### Thông báo

Luồng thông báo trong `src/notification.py` tiêu thụ các đầu ra như `AnalysisResult`, dashboard, market snapshot, data_sources, và ghi các trạng thái gửi như `sent`, `no_channel`, `partial_failed`, `all_failed`; cấu hình kênh và ranh giới xem [Đường cơ sở năng lực thông báo](notifications.md).

Thông báo không phải tầng dữ liệu sự thật, không được ghi nhầm lỗi gửi thành lỗi chất lượng đầu vào. Sau này chỉ nên tiêu thụ tóm tắt pack khi cần, ví dụ "giá realtime đã bị hạ cấp", "thiếu dữ liệu cơ bản", "nguồn tin tức không đủ".

## Mốc mã nguồn

| Miền | Mốc |
| --- | --- |
| Phân tích thông thường | `src/core/pipeline.py`, `src/storage.py`, `src/analyzer.py` |
| Agent | `src/agent/orchestrator.py`, `src/agent/executor.py`, `src/agent/tools/data_tools.py` |
| Cảnh báo | `src/services/alert_worker.py`, `docs/alerts.md` |
| Danh mục | `src/services/portfolio_service.py`, `api/v1/schemas/portfolio.py` |
| Backtest | `src/services/backtest_service.py`, `src/repositories/backtest_repo.py` |
| Lịch sử | `src/services/history_service.py`, `api/v1/endpoints/history.py`, `api/v1/endpoints/analysis.py`, `api/v1/schemas/history.py` |
| Thông báo | `src/notification.py`, `docs/notifications.md` |

## Ranh giới tương thích và bảo mật

- `analysis_history.context_snapshot.enhanced_context.date` là điểm tương thích phân tích ngày backtest hiện tại, P1/P2 không được phá vỡ khi không có di chuyển.
- Pack đầy đủ không mặc định công khai ra lịch sử, API, Web hay thông báo; P4/P5 chỉ công khai tóm tắt ít nhạy cảm `analysis_context_pack_overview`, nguồn, fallback, stale, missing reason, block status count và điểm ít nhạy cảm `data_quality`.
- Pack, log, snapshot lịch sử và phản hồi API không được ghi API key, token, cookie, webhook URL đầy đủ, mật khẩu email, biến môi trường riêng tư hay khoá bí mật khác.
- Metadata chất lượng như `source`, `timestamp`, `fallback`, `stale`, `partial` chỉ dùng để giải thích giới hạn đầu vào, không dùng để chặn phân tích; trừ khi đường cốt lõi hiện có vốn đã là fail-fast.
- Nhận biết phase trước phiên / trong phiên của #1386 là bối cảnh quan trọng cho các trường `phase` / `data_quality` sau này; P0 chỉ ghi nhận quan hệ, không nối vào runtime.
