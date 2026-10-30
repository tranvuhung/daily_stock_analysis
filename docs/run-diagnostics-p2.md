# Chẩn đoán lượt chạy và độ tin cậy dữ liệu 1.0 (Phase 2)

Tài liệu này ghi lại phạm vi triển khai backend của #1391 Phase 2: dựa trên `trace_id` và bản ghi provider run của Phase 1, sinh tóm tắt chẩn đoán lượt chạy mà người dùng đọc được, đồng thời cung cấp văn bản xử lý sự cố đã che dữ liệu nhạy cảm để sao chép.

## Phạm vi vòng này

- Thêm logic tổng hợp `RunDiagnosticSummary`, xuất ra trạng thái tổng thể:
  - `normal` / bình thường
  - `degraded` / hạ cấp một phần
  - `failed` / thất bại
  - `unknown` / không rõ
- Tóm tắt bao phủ các chuỗi xử lý chính sau:
  - Giá realtime
  - Dữ liệu nến ngày
  - Tìm kiếm tin tức
  - LLM
  - Thông báo
  - Lưu lịch sử
- Kết quả tác vụ đồng bộ / bất đồng bộ của `AnalysisService` được thêm trường tuỳ chọn `diagnostic_summary`.
- Thêm API chẩn đoán báo cáo lịch sử:

```http
GET /api/v1/history/{record_id}/diagnostics
```

`record_id` hỗ trợ ID khoá chính của bản ghi lịch sử hoặc `query_id`, trả về tóm tắt chẩn đoán và `copy_text`.

## Sao chép thông tin xử lý sự cố

`copy_text` là văn bản thuần dành cho issue / xử lý sự cố, gồm:

- `trace_id`
- `query_id`
- `stock_code`
- `trigger_source`
- `data_status` tổng thể
- Trạng thái ngắn gọn của giá realtime, nến ngày, tin tức, LLM, thông báo, lưu lịch sử
- Nguyên nhân chính

Trước khi sinh sẽ dùng lại quy tắc che dữ liệu nhạy cảm của chẩn đoán lượt chạy, tránh xuất ra token, API key, Authorization, Cookie, webhook URL, mật khẩu email, thông tin xác thực proxy và các thông tin nhạy cảm khác.

## Ranh giới tương thích

- Vòng này không thêm mục cấu hình, không thay đổi thứ tự ưu tiên nguồn dữ liệu, không thay đổi chiến lược fallback.
- Vòng này không thay đổi bất kỳ ngữ nghĩa LLM/provider/Base URL/di chuyển cấu hình nào, chỉ thêm trường chẩn đoán trong snapshot lịch sử và endpoint truy vấn.
- API chỉ thêm trường tuỳ chọn và endpoint chỉ đọc mới; client cũ có thể bỏ qua.
- Báo cáo cũ không có `context_snapshot.diagnostics` thì trả về `unknown`, không báo lỗi.
- Chẩn đoán thông báo được ghi trong ngữ cảnh tác vụ hiện tại; nếu báo cáo lịch sử lúc lưu chưa có bằng chứng thông báo, tóm tắt sẽ hiển thị kết quả thông báo là không rõ.
- Sinh tóm tắt chẩn đoán thất bại không được ảnh hưởng việc đọc báo cáo hay luồng phân tích chính.

### Làm rõ cảnh báo của kiểm tra có cấu trúc

- Nguồn của cảnh báo "rủi ro tương thích mô hình/provider/base URL" mà kiểm tra tự động phát hiện là: `src/agent/factory.py` thêm **chốt chặn an toàn kiểu số** (`_coerce_config_int`) cho `agent_max_steps` và `agent_orchestrator_timeout_s`, nên công cụ quét có thể nhận nhầm đây là đường cấu hình nhạy cảm; cảnh báo này do kiểm thử và cơ chế bảo vệ định tuyến kích hoạt, không phải thay đổi cấu hình runtime hay ngữ nghĩa tương thích.
- Khi cấu hình số có giá trị không hợp lệ, hệ thống ghi `warning` vào log `src.agent.factory` (ví dụ: `[AgentFactory] Invalid value for agent_max_steps...`), và fallback về giá trị mặc định; log dùng để định vị các vấn đề kiểu "tham số không có hiệu lực", độc lập với tính tương thích mô hình/provider/base URL.
- Vòng này xác nhận không có di chuyển / xoá trống / ghi đè ngầm:
  - `src/core/pipeline.py` và `src/services/analysis_service.py` chỉ thêm bản ghi chẩn đoán, không sửa bất kỳ trường `litellm_model`, `agent_litellm_model`, `openai_base_url` hay `LLM_*` của channel nào trong `Config`.
  - `_coerce_config_int` của `src/agent/factory.py` chỉ tính `max_steps` và `timeout_seconds` khi dựng tham số thực thi, và không ghi ngược vào đối tượng `config`; giá trị gốc của `litellm_model`, `agent_litellm_model`, `openai_base_url` được truyền nguyên vẹn qua chuỗi khởi tạo.
  - Vòng này không kích hoạt quy trình dọn dẹp runtime, ghi ngược lưu trữ hay di chuyển của `Config`, nên không tồn tại rủi ro cấu hình runtime bị ghi đè do ghi ngược.
- Kiểm chứng hồi quy: `tests/test_agent_pipeline.py::TestAgentConfig::test_build_agent_executor_does_not_mutate_llm_route_config` và `tests/test_agent_pipeline.py::TestAgentConfig::test_build_agent_executor_multi_arch_does_not_mutate_llm_route_config` khẳng định rõ các trường trên giữ nguyên giá trị sau `build_agent_executor`.
- Đường rollback: nếu cần khôi phục hành vi cũ, gỡ các commit liên quan của vòng này; hoặc gỡ các trường `diag_*` khỏi chuỗi giải tuần tự hoá của `context_snapshot`/`RunDiagnosticSummary`. Chuỗi chính và cấu hình mô hình/provider không cần di chuyển hay sửa thêm.

## Đề xuất kiểm chứng

```bash
python -m pytest tests/test_run_diagnostics_p2.py tests/test_run_diagnostics_p1.py
python -m py_compile src/services/run_diagnostics.py src/services/history_service.py api/v1/endpoints/history.py api/v1/schemas/history.py
```
