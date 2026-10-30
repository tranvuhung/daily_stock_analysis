# Chẩn đoán lượt chạy và độ tin cậy dữ liệu 1.0 (Phase 3)

Tài liệu này ghi lại phạm vi bàn giao của #1391 Phase 3: không thêm cấu hình mới, bổ sung khả năng quan sát chẩn đoán lượt chạy và ghi bù thông tin gỡ lỗi lịch sử vào snapshot ngữ cảnh ở backend, giúp môi trường tự triển khai nhanh chóng khoanh vùng bất thường.

## Phạm vi đợt này

- Chi tiết báo cáo lịch sử có thêm khu vực «Chẩn đoán lượt chạy / Độ tin cậy dữ liệu», mặc định thu gọn; sau #1523, tiêu đề hiển thị trên Web đổi thành «Chẩn đoán lượt chạy / Trạng thái chạy» (nhãn hiện tại: `CHẨN ĐOÁN LƯỢT CHẠY` / `Trạng thái chạy`), tiêu đề ở giai đoạn lịch sử giữ nguyên.
- Bảng tác vụ hiển thị thông tin trace (mặc định thu gọn) cho các tác vụ đang chạy, giúp đối chiếu với log backend, SSE và chẩn đoán của báo cáo lịch sử.
- Báo cáo lịch sử lấy tóm tắt chẩn đoán qua endpoint chỉ đọc:

```http
GET /api/v1/history/{record_id}/diagnostics
```

- Nếu response phân tích đồng bộ đã có sẵn `diagnostic_summary`, frontend hiển thị trực tiếp mà không gọi thêm endpoint lịch sử.
- Bảng chẩn đoán hỗ trợ sao chép `copy_text` đã che thông tin nhạy cảm do backend sinh ra, dùng cho issue hoặc gỡ lỗi triển khai.
- Sau khi lưu lịch sử, luồng phân tích ghi bổ sung chẩn đoán tác vụ/Provider/LLM/thông báo vào `context_snapshot.diagnostics`; endpoint chẩn đoán lịch sử tổng hợp thống nhất thành bản tóm tắt dễ đọc cho người dùng.
- Bảng luồng chạy ở trang chủ dùng lại cùng hợp đồng RunFlowSnapshot để hiển thị active task, completed report và tổng kết thị trường; active task nhận sự kiện tăng dần tùy chọn qua SSE của tác vụ để nối thêm luồng sự kiện theo thời gian thực, khi hoàn tất hoặc mất kết nối sẽ refetch snapshot để bảo đảm nhất quán cuối cùng.

## Cập nhật tăng dần theo thời gian thực của luồng chạy

Cập nhật tăng dần của luồng chạy không thêm SSE endpoint riêng mà tiếp tục dùng lại:

```http
GET /api/v1/analysis/tasks/stream
```

Hợp đồng tương thích:

- Loại sự kiện vẫn là `task_progress`.
- Các trường task payload hiện có giữ nguyên.
- Khi lần cập nhật tiến độ này đến từ chẩn đoán lượt chạy, có thể nối thêm trường `flow_event` (tùy chọn); client cũ chỉ cần bỏ qua trường này.
- `flow_event` dùng cùng cấu trúc sự kiện đã che thông tin nhạy cảm như `RunFlowSnapshot.events[]`: `id`, `timestamp`, `severity`, `type`, `node_id`, `title`, `message`, `metadata`.
- Active task có thể nối thêm các sự kiện thời gian thực `provider_run_started` / `llm_run_started`; các sự kiện này chỉ dùng để hiển thị thẻ running khi đang chạy, sau khi hoàn tất sẽ bị sự kiện kết quả `provider_run` / `llm_run` có cùng `node_id` ghi đè trạng thái; chẩn đoán lịch sử vẫn lấy kết quả cuối cùng làm chuẩn.
- TaskQueue ở backend chỉ giữ N sự kiện luồng chạy gần nhất cho mỗi active task, tránh bộ nhớ tăng vô hạn; lịch sử đầy đủ vẫn lấy `context_snapshot.diagnostics` và RunFlowSnapshot lịch sử làm chuẩn.

Ví dụ:

```json
{
  "task_id": "3f87...",
  "trace_id": "3f87...",
  "stock_code": "HPG",
  "status": "processing",
  "progress": 64,
  "message": "Hòa Phát: đang yêu cầu LLM sinh báo cáo",
  "flow_event": {
    "id": "flow_0002",
    "timestamp": "2026-06-08T22:30:24",
    "severity": "success",
    "type": "llm_run",
    "node_id": "llm_analysis_1",
    "title": "LLM succeeded",
    "message": "LLM deepseek-chat succeeded"
  }
}
```

Các hàm ghi chẩn đoán lượt chạy sẽ kích hoạt event sink theo kiểu fail-open sau khi provider, LLM, lưu lịch sử và ghi nhận thông báo đã ghi thành công chẩn đoán vào bộ nhớ. Sink lỗi chỉ ghi warning, không thay đổi việc đánh giá thành công/thất bại của phân tích, lưu trữ hay thông báo.

Tìm kiếm tin tức cũng được đưa vào cùng ngữ nghĩa chẩn đoán provider: `SearchService.search_stock_news()` ghi lại với `data_type=news_search` các lần thử, số kết quả sau lọc, cache hit và nguyên nhân lỗi của các search provider như Tavily, SearXNG, Bocha, Brave. Khi nhiều search provider được thử liên tiếp, sơ đồ chính của luồng chạy trên Web mặc định gộp thành một nút «Tin tức», thẻ hiển thị chuỗi provider và trạng thái, chi tiết nút hiển thị số lần thành công/thất bại, số lần fallback / retry; khi cần gỡ lỗi có thể mở rộng nút gộp này để xem từng lần thử provider.

Làn nguồn dữ liệu trong topo luồng chạy ưu tiên sắp xếp theo thời điểm bắt đầu của nút; nếu nút provider / LLM chỉ có thời điểm kết thúc và thời lượng, hệ thống suy ra `started_at` bằng `ended_at - duration_ms` và hiển thị thời điểm bắt đầu trên thẻ. Nút không có thời gian khả dụng giữ thứ tự hiển thị ban đầu làm phương án dự phòng. Sơ đồ chính thể hiện cấu trúc quy trình "đầu vào -> nguồn dữ liệu -> ContextPack -> LLM -> lưu/thông báo"; chi tiết gỡ lỗi đầy đủ được giữ trong luồng sự kiện, chi tiết nút và trạng thái mở rộng của nút gộp.

Sơ đồ chính của luồng chạy trên Web dùng mô hình hiển thị nội bộ của frontend, không thay đổi hợp đồng `RunFlowSnapshot` ở backend:

- Provider attempts được gộp theo `metadata.data_type` thành nút nguồn dữ liệu, ví dụ giá realtime, nến ngày, tin tức.
- Các nút `context_block_*` mặc định được thu gọn vào chi tiết `ContextPack`, tránh lẫn với provider attempts trong làn nguồn dữ liệu.
- Nhấn vào nút gộp để xem bảng attempts trong khu vực chi tiết; sau khi nhấn «Mở rộng các lượt thử», các nút provider con của nhóm gộp hiện tại sẽ quay lại topo.
- Luồng sự kiện vẫn hiển thị đầy đủ sự kiện; nút liên kết với sự kiện được ánh xạ sang nút đang hiển thị: khi thu gọn thì trỏ tới nút gộp, khi mở rộng thì trỏ tới attempt cụ thể.
- Đường nối topo dùng chiến lược nhiều điểm nối: luồng chính theo chiều ngang đi qua cổng trái/phải, quan hệ trên/dưới trong cùng làn đi từ đáy lên đỉnh, fallback / retry tiếp tục được thể hiện bằng nhãn chữ và nét đứt.

## API luồng chạy

```http
GET /api/v1/analysis/tasks/{task_id}/flow
GET /api/v1/history/{record_id}/flow
```

- Hai endpoint trả về cùng hợp đồng `RunFlowSnapshot`.
- Khi active task thiếu diagnostics thì trả về skeleton flow, không giả tạo sự kiện provider / LLM.
- Nếu active task đã có `flow_event` gần đây, snapshot sẽ trả về các sự kiện thật này và có thể bổ sung nút tạm thời dựa trên metadata nút trong sự kiện.
- Completed history ưu tiên dựng topo đầy đủ từ `context_snapshot.diagnostics` và `analysis_context_pack_overview`.
- Bản ghi lịch sử tổng kết thị trường dùng `code=MARKET`, `report_type=market_review`, cũng đi qua `/history/{record_id}/flow` và bảng luồng chạy trên Web, không có nhánh UI riêng.
- `cancel_requested` và `cancelled` là trạng thái luồng chạy hợp lệ; việc người dùng hủy không được ánh xạ thành `failed`.

## Giao diện luồng chạy

Giao diện luồng chạy là điểm vào gỡ lỗi trực quan đặt trên tóm tắt chẩn đoán lượt chạy, dùng để nối chuỗi xử lý tổng thể của một lần phân tích: từ kích hoạt, lấy dữ liệu, lắp ráp ContextPack, LLM sinh nội dung đến lưu/thông báo. Nó không thay thế `copy_text` của tóm tắt chẩn đoán, mà sắp xếp cùng một tập bằng chứng chẩn đoán đã che thông tin nhạy cảm thành nút, đường nối, sự kiện và chỉ số tóm tắt, giúp nhanh chóng khoanh vùng khâu bất thường hoặc bị hạ cấp ngay từ trang chủ Web.

Backend cung cấp hai endpoint snapshot chỉ đọc:

```http
GET /api/v1/analysis/tasks/{task_id}/flow
GET /api/v1/history/{record_id}/flow
```

- `tasks/{task_id}/flow` dành cho tác vụ đang hoạt động. Khi tác vụ vẫn còn trong hàng đợi bộ nhớ thì ưu tiên trả về snapshot tác vụ hiện tại; khi tác vụ đã hoàn tất thì có thể thử đọc chẩn đoán lịch sử theo cùng `task_id/query_id`. Khi thiếu chẩn đoán thì trả về skeleton flow, không giả tạo sự kiện provider, LLM hay thông báo.
- `history/{record_id}/flow` dành cho báo cáo lịch sử, hỗ trợ ID khóa chính của bản ghi lịch sử hoặc `query_id` có thể phân giải. Phân tích cổ phiếu thông thường và tổng kết thị trường `MARKET/market_review` dùng lại cùng hợp đồng `RunFlowSnapshot`.
- Khi kích hoạt phân tích cổ phiếu trên cùng trang, luồng cổ phiếu có thể sinh hoặc dùng lại ngữ cảnh thị trường trong ngày khi cần; đây không phải bước phân tích cổ phiếu độc lập mà là phần sinh bối cảnh cho Prompt. Backend lưu ngữ cảnh thị trường này với `market_context_*` query_id riêng và `scope=daily_market_context`, tránh dùng chung query_id với báo cáo cổ phiếu.
- Để tương thích với các chẩn đoán hỗn hợp đã ghi từ trước, khi đọc lịch sử luồng chạy sẽ lọc rủi ro thấp theo loại báo cáo: bản ghi `MARKET/market_review` ẩn các nút provider giá, nến ngày, kỹ thuật, cơ bản và phân bố chip của cổ phiếu; bản ghi cổ phiếu ẩn tìm kiếm tin tức thị trường trước lần lấy giá cổ phiếu đầu tiên, cũng như các nút lưu/thông báo của thị trường trước lần gọi LLM cổ phiếu đầu tiên.
- Khi thông báo bị bỏ qua hoặc chưa cấu hình thì cho phép `attempts=0`, luồng chạy hiển thị là skipped, không còn khiến `/flow` trả về 500 vì lỗi kiểm tra Pydantic.
- Tầng trên cùng của snapshot gồm `summary`, `lanes`, `nodes`, `edges`, `events` và `generated_at`. Trạng thái nút dùng `pending/running/success/failed/degraded/fallback/timeout/cancel_requested/cancelled/skipped/unknown`, trong đó các trạng thái do người dùng hủy không bị ánh xạ thành `failed`.
- Với lịch sử cũ, thiếu `context_snapshot.diagnostics` hoặc không đủ bằng chứng, backend trả về nút `unknown` hoặc skeleton; Web hiển thị theo trạng thái rỗng/không xác định, không ảnh hưởng việc đọc chi tiết báo cáo.

Điểm vào trên Web:

- Thẻ tác vụ đang hoạt động ở trang chủ có điểm vào luồng chạy, mở ngăn kéo rồi lấy snapshot tác vụ theo `task_id`.
- Tóm tắt báo cáo lịch sử và khu vực chẩn đoán lượt chạy có điểm vào luồng chạy, mở ngăn kéo rồi lấy snapshot lịch sử theo ID bản ghi lịch sử.
- Bảng hiển thị tóm tắt, topo cơ bản, luồng sự kiện và chi tiết nút; việc gộp topo phức tạp, sự kiện tăng dần theo thời gian thực và tinh chỉnh bố cục sẽ tiếp tục được hoàn thiện ở các giai đoạn sau.

Ranh giới che thông tin nhạy cảm và tương thích:

- Luồng chạy chỉ đọc thông tin tác vụ hiện có, kết quả lịch sử và các trường chẩn đoán ít nhạy cảm trong `context_snapshot.diagnostics`; không thêm mục cấu hình, không đổi cấu trúc cơ sở dữ liệu, không di chuyển lịch sử cũ.
- `model`, `provider`, `fallback_model` chỉ dùng để hiển thị thông tin lời gọi thực tế được chẩn đoán; không tham gia chọn mô hình, định tuyến request, phân giải Base URL hay lưu cấu hình.
- `metadata`, thông báo lỗi và đường dẫn cục bộ được backend cắt gọn và che thông tin nhạy cảm, tránh lộ API key, token, cookie, webhook, prompt/raw response, header proxy và đường dẫn tuyệt đối cục bộ.
- Khi rollback có thể gỡ điểm vào trên Web và đường truy vấn; các endpoint snapshot chỉ đọc mới thêm ở backend không thay đổi ngữ nghĩa thành công/thất bại của các endpoint phân tích, lịch sử, thông báo hay tóm tắt chẩn đoán hiện có.

## Nhãn trạng thái

Trạng thái tổng thể:

- `normal`: Bình thường
- `degraded`: Hạ cấp một phần
- `failed`: Thất bại
- `unknown`: Không xác định

Trạng thái thành phần:

- `ok`: Bình thường
- `degraded`: Đã hạ cấp sau lần thất bại gần nhất
- `failed`: Thất bại
- `unknown`: Không xác định
- `not_configured`: Chưa cấu hình
- `skipped`: Đã bỏ qua

## Ranh giới tương tác

- Khu vực chẩn đoán mặc định thu gọn, tránh chiếm chỗ của nội dung chính trong báo cáo.
- Màn hình đầu chỉ hiển thị trạng thái tổng thể, nguyên nhân chính và thông tin trace cần thiết.
- Trạng thái thành phần và các trường JSON nâng cao nằm trong khu vực mở rộng; các trường nâng cao được thu gọn thêm một cấp nữa để tránh quá tải thông tin.
- Với báo cáo cũ, endpoint lỗi hoặc không đủ bằng chứng thì hiển thị `unknown`, không ảnh hưởng việc đọc báo cáo.

## Ranh giới tương thích

- Đợt này không thêm mục cấu hình `.env`, không sửa cấu trúc cơ sở dữ liệu, không đưa vào di chuyển dữ liệu.
- Web chỉ sử dụng các trường tùy chọn đã được bổ sung ở Phase 1/2 và endpoint chẩn đoán chỉ đọc; backend bổ sung logic lưu bền và làm mới chẩn đoán trong `src/core/pipeline.py`, `src/services/run_diagnostics.py`, `src/storage.py` và `src/services/history_service.py`, đồng thời cung cấp endpoint đọc qua `api/v1/endpoints/history.py`.
- Phạm vi thay đổi backend gồm điều phối tác vụ, ghi bù sau khi lưu lịch sử, truy vấn chẩn đoán lịch sử và ghi nhận chẩn đoán kết quả thông báo; các luồng này chỉ nối thêm snapshot và tóm tắt chẩn đoán vào `context_snapshot.diagnostics`, không thay đổi luồng phân tích chính, ngữ nghĩa thành công/thất bại khi gửi thông báo hay các trường chính của báo cáo lịch sử.
- Văn bản sao chép do backend sinh ra và đã che thông tin nhạy cảm; frontend chỉ chịu trách nhiệm hiển thị và sao chép.
- Desktop dùng lại sản phẩm build của Web, không sửa riêng tiến trình chính Electron hay script đóng gói.
- Không điều chỉnh ngữ nghĩa tương thích của cấu hình runtime/mô hình/provider/base_url: ngoài luồng lưu bền chẩn đoán, không đổi thứ tự ưu tiên provider, định tuyến LiteLLM, logic dọn dẹp runtime và fallback cấu hình.
- Quy tắc tương thích với lịch sử cũ và cấu hình cũ không đổi: các trường tùy chọn mới trong truy vấn chẩn đoán lịch sử không ảnh hưởng việc phân tích response của các truy vấn lịch sử hiện có; cách hoàn tác là gỡ phần hiển thị của đợt này và các đường truy vấn frontend liên quan, hoặc khôi phục mô hình và cấu hình theo hướng dẫn hiện có.
- Chiến lược rollback: ưu tiên hoàn tác phần hiển thị và điểm vào truy vấn ở frontend; nếu cần cô lập hoàn toàn các luồng mới, có thể rollback PR của đợt này (sau khi hoàn tác, lịch sử vẫn giữ response ban đầu, endpoint chẩn đoán mới không còn được hiển thị trên Web).

### Làm rõ về kiểm tra có cấu trúc

Kiểm tra có cấu trúc trong lần review này đã báo trúng rủi ro tương thích mô hình/API bên ngoài và rủi ro di chuyển cấu hình runtime; sau khi rà soát lại, kết luận như sau:

- Tên mô hình/provider/Base URL: đợt này không thêm, không thay thế, không sắp xếp lại bất kỳ tên mô hình, provider, Base URL, channel hay giá trị mặc định fallback nào, cũng không thay đổi thứ tự ưu tiên phân giải của `LITELLM_MODEL`, `AGENT_LITELLM_MODEL`, `VISION_MODEL`, `LITELLM_FALLBACK_MODELS`, `OPENAI_*`, `GEMINI_*`, `ANTHROPIC_*`, `DEEPSEEK_*`.
- Giá trị mặc định của SDK/phụ thuộc: đợt này không sửa `requirements.txt`, ràng buộc phụ thuộc trong `package.json` hay tham số mặc định khi gọi LiteLLM/OpenAI-compatible; nguồn bên ngoài vẫn lấy tài liệu chính thức và mô tả phụ thuộc đang khóa đã ghi trong `docs/llm-providers.md` và `docs/LLM_CONFIG_GUIDE*.md` làm chuẩn.
- Dọn dẹp trước khi lưu/di chuyển cấu hình: đợt này không kích hoạt thay đổi chiến lược di chuyển, dọn dẹp, xóa hay ghi ngược đối với `.env`, channel trong trang cài đặt Web, thư mục dữ liệu người dùng của desktop, file cấu hình runtime của Docker hay cấu hình cũ trong lịch sử.
- Thay đổi runtime thực tế của đợt này chỉ ghi trace phân tích hiện có, kết quả provider/LLM/thông báo và tóm tắt lỗi đã che thông tin nhạy cảm vào `context_snapshot.diagnostics`, rồi hiển thị qua endpoint lịch sử chỉ đọc và bảng mặc định thu gọn trên Web; việc ghi chẩn đoán thất bại được xử lý theo kiểu fail-open, không thay đổi việc đánh giá thành công/thất bại của phân tích hay thông báo.
- Vì vậy lần này thuộc loại báo động nhầm của kiểm tra có cấu trúc / làm rõ tài liệu; không có nguồn chính thức mới, bước di chuyển cấu hình cũ hay đường fallback provider nào cần thực hiện. Nếu cần hoàn tác, chỉ cần gỡ phần hiển thị/điểm vào truy vấn chẩn đoán theo chiến lược rollback ở mục này; đường khôi phục mô hình và cấu hình runtime không đổi.

## Hồi quy tương thích và xác minh (bằng chứng then chốt trước khi merge PR)

- Phạm vi hồi quy backend:
  - `tests/test_pipeline_market_phase_context.py`
  - `tests/test_realtime_types.py`
  - `tests/test_scheduler_background.py`
  - `tests/test_analysis_api_contract.py` (tập con: hợp đồng đầu vào/đầu ra ngữ cảnh chẩn đoán / truy vấn trạng thái)
  - `tests/test_analysis_history.py` (tập con: API lịch sử và luồng lưu bền)
- Quan hệ bao phủ: hợp đồng API được bao phủ bởi `tests/test_analysis_api_contract.py` và `tests/test_analysis_history.py`; điều phối tác vụ, lưu lịch sử và `context_snapshot.diagnostics` được bao phủ bởi `tests/test_pipeline_market_phase_context.py`; đường thông báo được bảo đảm bằng hồi quy thông báo và kiểm tra import sẵn có trong `./scripts/ci_gate.sh`.
- Lệnh hồi quy (trước khi merge PR phải xác nhận tối thiểu là tất cả đều đạt):

```bash
./scripts/ci_gate.sh
python -m pytest tests/test_realtime_types.py tests/test_scheduler_background.py tests/test_pipeline_market_phase_context.py tests/test_analysis_api_contract.py tests/test_analysis_history.py
cd apps/dsa-web && npm run lint && npm run build
```

## Đề xuất xác minh

```bash
cd apps/dsa-web
npm run lint
npm run build
```

Có thể chạy thêm (không chặn):

```bash
cd apps/dsa-web
npm test -- --run src/components/report/__tests__/ReportDiagnostics.test.tsx src/components/tasks/__tests__/TaskPanel.test.tsx src/hooks/__tests__/useTaskStream.test.tsx
```

Có thể bổ sung kiểm tra bằng script tất định:

```bash
python -m py_compile api/v1/endpoints/analysis.py api/v1/endpoints/history.py api/v1/schemas/analysis.py api/v1/schemas/history.py src/core/pipeline.py src/services/run_diagnostics.py src/storage.py
```

## Rollback

Cách rollback tối thiểu: revert PR Phase 3. Vì đợt này chỉ tăng cường bằng trường tùy chọn và endpoint đọc, sau khi rollback snapshot lịch sử ở backend và dữ liệu đã lưu vẫn được giữ, Web không còn hiển thị bảng chẩn đoán và điểm vào chẩn đoán trace.
