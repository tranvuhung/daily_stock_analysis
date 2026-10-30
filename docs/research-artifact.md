# ResearchArtifact - sản phẩm nghiên cứu có cấu trúc

`ResearchArtifact` là phiên bản có cấu trúc của báo cáo, để Dashboard, trang nghiên cứu từng mã, trung tâm giám sát, danh sách theo dõi và Copilot sau này dùng lại cùng một kết luận nghiên cứu.

## Mục tiêu

Phiên bản đầu giải quyết ba vấn đề:

- Đúc kết kết luận của báo cáo thành `thesis`, thay vì chỉ dựa vào Markdown.
- Mỗi báo cáo có cấu trúc phải kèm `invalidation_conditions`, nêu rõ khi nào cần lật lại hoặc đánh giá lại.
- Các mục bằng chứng thống nhất kèm `freshness` và `quality_level`, để trang có thể hiển thị độ mới và độ tin cậy của dữ liệu.

## Trường

Cấu trúc cấp trên cùng:

- `schema_version`: cố định là `research-artifact-v1`.
- `artifact_id`: id ổn định của sản phẩm, ưu tiên dùng `report:<source_report_id>`; khi chưa được lưu trữ thì dùng `report:<stock_code>:<query_id>`, tránh va chạm khi nhiều mã trong phân tích hàng loạt dùng chung query id; khi không có query id thì fallback về `report:<stock_code>`.
- `source_report_id`: khoá chính của báo cáo lịch sử.
- `source_query_id`: query id của tác vụ phân tích.
- `created_at`: thời điểm tạo báo cáo.
- `subject`: đối tượng phân tích.
- `thesis`: quan điểm có cấu trúc.
- `evidence`: danh sách bằng chứng.
- `invalidation_conditions`: điều kiện mất hiệu lực, ít nhất một điều kiện.
- `next_actions`: hành động tiếp theo.
- `data_quality`: tóm tắt chất lượng đầu vào.
- `metadata`: trường mở rộng ít nhạy cảm.

## Thesis

`thesis` gồm:

- `direction`: `bullish` / `bearish` / `neutral` / `unknown`.
- `summary`: quan điểm cốt lõi.
- `confidence`: độ tin cậy quy đổi từ điểm tâm lý.
- `score`: điểm tâm lý gốc.
- `action` / `action_label`: hành động khuyến nghị có cấu trúc.
- `reasons`: lý do ủng hộ.
- `risks`: rủi ro chính.

## Evidence

`evidence` gồm:

- `source_type`: ví dụ `analysis_context`, `news`, `fundamental`, `market_structure`.
- `freshness`: `fresh` / `stale` / `unknown`.
- `quality_level`: `good` / `usable` / `limited` / `poor` / `unknown`.
- Các trường mở rộng ít nhạy cảm như `source`, `as_of`, `url`, `metadata`.

Adapter của phiên bản đầu sẽ trích xuất bằng chứng từ `analysis_context_pack_overview.blocks`, tóm tắt tin tức, báo cáo tài chính, cổ tức và cấu trúc thị trường.

## Invalidation

Mỗi `ResearchArtifact` phải chứa ít nhất một `invalidation_conditions`.

Nguồn mặc định của phiên bản đầu:

- `strategy.stop_loss` sinh điều kiện mất hiệu lực về giá.
- `strategy.take_profit` sinh điều kiện rà soát chốt lời.
- Giới hạn chất lượng dữ liệu sinh điều kiện mất hiệu lực `data_quality`.
- Công bố thiếu tin tức sinh điều kiện mất hiệu lực `evidence`.
- Nếu không có điều kiện tường minh, sinh điều kiện rà soát dự phòng `manual:thesis_reassessment`.

## Ranh giới tương thích

`AnalysisReport` thêm trường tuỳ chọn:

```text
structured_report?: ResearchArtifact | null
```

Báo cáo cũ có thể tiếp tục không trả về trường này; cả kiểu dữ liệu Web và schema backend đều xử lý nó như trường tuỳ chọn.

PR này chỉ định nghĩa schema, kiểu dữ liệu và helper fallback mang tính tất định, chưa nối helper vào chuỗi lưu trữ báo cáo hay chuỗi trả về chi tiết lịch sử; việc nối này được hoàn thành ở giai đoạn tiếp theo của #2278.

## Điểm vào triển khai

Backend:

- Schema: `api/v1/schemas/research_artifact.py`
- Helper: `src/services/research_artifact_service.py`
- Kiểm thử: `tests/test_research_artifact_service.py`

Web:

- Kiểu dữ liệu: `apps/dsa-web/src/types/researchArtifact.ts`
- `AnalysisReport.structuredReport`: điểm tiêu thụ tuỳ chọn

## Tích hợp tiếp theo

1. Chuỗi sinh báo cáo ghi `structured_report` khi lưu trữ.
2. Trang nghiên cứu từng mã đọc trực tiếp `thesis`, `evidence` và `invalidation_conditions`.
3. Trung tâm giám sát chuyển điều kiện mất hiệu lực thành quy tắc có thể chỉnh sửa.
4. What Changed của Dashboard có thể so sánh khác biệt thesis và evidence giữa hai `ResearchArtifact`.
