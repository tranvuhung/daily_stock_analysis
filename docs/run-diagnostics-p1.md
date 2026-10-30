# Chẩn đoán lượt chạy và độ tin cậy dữ liệu 1.0 (Phase 1)

Tài liệu này ghi lại phạm vi triển khai runtime tối thiểu của #1391 Phase 1: thống nhất `trace_id`, và ghi lại các lần thử provider có cấu trúc cho nhóm chuỗi dữ liệu chính đầu tiên.

## Phạm vi vòng này

- Khi tạo tác vụ bất đồng bộ API / Web, `TaskInfo` dùng `task_id` làm `trace_id` mặc định.
- Danh sách tác vụ, trạng thái tác vụ và sự kiện SSE được thêm trường `trace_id`; client cũ có thể bỏ qua trường này.
- Phân tích đồng bộ dùng `query_id` của lượt đó làm `trace_id` mặc định.
- Khi pipeline chạy, dựng một ngữ cảnh chẩn đoán gọn nhẹ, xuyên suốt khâu chuẩn bị nến ngày và phân tích từng mã.
- `data_provider/base.py` ghi sự kiện kiểu `ProviderRun` cho các chuỗi sau:
  - `daily_data`
  - `realtime_quote`
- Bản ghi chẩn đoán được ghi vào ngữ cảnh trong bộ nhớ, lưu cùng `context_snapshot.diagnostics` của phân tích; bản ghi lịch sử cũ thiếu trường này vẫn giữ tương thích.

## Trường `ProviderRun`

Trường của phiên bản đầu giữ tối thiểu:

- `trace_id`
- `data_type`
- `provider`
- `operation`
- `success`
- `latency_ms`
- `error_type`
- `error_message_sanitized`
- `fallback_to`
- `record_count`
- `created_at`

Tóm tắt lỗi được che dữ liệu nhạy cảm cơ bản, tránh xuất ra token, API key, Authorization, Cookie, webhook URL chứa tham số nhạy cảm v.v.

## Ranh giới ổn định

- Ghi chẩn đoán thất bại chỉ ghi warning, không ảnh hưởng phân tích chính, fallback nguồn dữ liệu hay việc lưu lịch sử.
- Vòng này không thêm mục cấu hình, không thay đổi thứ tự ưu tiên nguồn dữ liệu, không thay đổi chiến lược fallback.
- Vòng này không thêm thành phần hiển thị Web; `trace_id` và provider runs trước tiên đi vào API/SSE/snapshot lịch sử, để Phase 2/3 sau này dùng lại cho tổng hợp và hiển thị.

## Đề xuất kiểm chứng

```bash
python -m pytest tests/test_run_diagnostics_p1.py tests/test_analysis_api_contract.py::AnalysisApiContractTestCase::test_get_analysis_status_normalizes_completed_queue_result_contract
python -m py_compile src/services/run_diagnostics.py src/services/task_queue.py src/services/analysis_service.py src/core/pipeline.py data_provider/base.py api/v1/schemas/analysis.py api/v1/endpoints/analysis.py
```
