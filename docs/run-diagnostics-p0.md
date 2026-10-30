# Chẩn đoán lượt chạy và độ tin cậy dữ liệu 1.0 (Phase 0)

Tài liệu này định nghĩa **Phase 0 (P0)** của #1391: không đưa vào trang mới, không thay đổi chiến lược phân tích toàn cục và ngữ nghĩa cốt lõi của fallback; trong tiền đề đó, thu hẹp ranh giới hợp đồng và giới hạn phạm vi sửa runtime của vòng này.

## Mục tiêu

- Cung cấp thuật ngữ thống nhất cho phần triển khai sau: `trace_id`, bản ghi chuỗi xử lý chính, tóm tắt chẩn đoán, thông tin xử lý sự cố đã che dữ liệu nhạy cảm.
- Làm rõ phạm vi giai đoạn đầu, tránh mở rộng yêu cầu thành "nền tảng quan sát hoàn chỉnh".
- Cố định baseline fail-open, an toàn và retention, giảm rủi ro hồi quy.

## Phạm vi tài liệu hiện tại (vòng này)

- Ghi chú (VN-only): phần sửa phân loại mã A-share cho `baostock_fetcher.py`, `pytdx_fetcher.py`, `tushare_fetcher.py` trong vòng P0 không còn hiệu lực vì các fetcher này đã bị xoá; hệ thống chỉ còn mã Việt Nam (xem [market-support.md](market-support.md)). Các hợp đồng `trace_id` / chẩn đoán bên dưới vẫn áp dụng.

## Ngoài mục tiêu

- Không làm hệ thống giám sát kiểu OpenTelemetry / APM / Grafana.
- Phiên bản đầu không hiển thị p95, chi tiết toàn bộ lượt gọi Provider, bảng điều khiển vận hành hoàn chỉnh.
- Không thay đổi thứ tự ưu tiên nguồn dữ liệu, chiến lược phân tích, chiến lược thông báo hiện có.
- Không thay đổi danh sách LLM provider, Base URL, tham số runtime của `llm_call`, ngữ nghĩa cấu hình `REPORT_*` và lộ trình di chuyển; thay đổi của vòng này giới hạn ở ranh giới trường chẩn đoán.

## Thuật ngữ và hợp đồng (bản nháp P0)

### 1) `trace_id`

- Ý nghĩa: ID liên kết thống nhất cho chuỗi xử lý của một lượt phân tích.
- Yêu cầu:
  - Mỗi tác vụ phân tích chỉ có một `trace_id`.
  - Có thể được sinh ở entry point, hoặc ánh xạ từ ID tác vụ sẵn có (ví dụ tác vụ Web).
  - Xuất hiện trong log / chẩn đoán có cấu trúc để liên kết khi xử lý sự cố.

### 2) `RunDiagnosticSummary`

- Ý nghĩa: tóm tắt chẩn đoán lượt chạy ngắn gọn cho người dùng xem.
- Trường đề xuất (phiên bản đầu giữ tối thiểu):
  - `trace_id`
  - `status`: `ok` / `degraded` / `failed`
  - `data_status`: đường dữ liệu chính có bị hạ cấp hay không
  - `notify_status`: tóm tắt kết quả thông báo
  - `error_hint`: nguyên nhân ngắn gọn đã che dữ liệu nhạy cảm
- Giải thích: đây là năng lực người dùng cảm nhận được, không đồng nghĩa với log sự kiện nội bộ đầy đủ.

### 3) Bản ghi chuỗi xử lý chính (tập tối thiểu)

Phiên bản đầu chỉ yêu cầu ghi kết quả của các nút chính sau (thành công / thất bại / hạ cấp + lý do ngắn gọn):

- `realtime_quote`
- `daily_data`
- `llm_call`
- `report_persist`
- `notification_dispatch`

> Giải thích: `news`, `fundamental`, `capital_flow` v.v. để cho phần mở rộng sau, không phải hạng mục chặn của phiên bản đầu.

## Ranh giới an toàn và ổn định (P0 bắt buộc tuân thủ)

### Fail-open

- Ghi bản ghi chẩn đoán thất bại không được chặn luồng phân tích chính.
- Kể cả khi ghi chẩn đoán thất bại, vẫn phải tiếp tục đưa ra kết quả phân tích (trừ khi chính luồng chính thất bại).

### Che dữ liệu nhạy cảm

- Thông tin xử lý sự cố được sao chép không được chứa khoá bí mật, token, webhook URL đầy đủ, định danh tài khoản người dùng.
- Thông báo lỗi chủ yếu là tóm tắt, tránh làm lộ nguyên văn nhạy cảm do bên thứ ba trả về.

### Retention

- Thời gian lưu giữ dữ liệu chẩn đoán phải có thể cấu hình hoặc có thể dọn dẹp thống nhất.
- Chiến lược mặc định ưu tiên thận trọng (ví dụ chỉ giữ trong khoảng thời gian cần thiết), tránh tăng trưởng vô hạn.

### Tương thích

- Trường mới nên ưu tiên thêm vào, không phá vỡ đường đọc API / Web / Desktop hiện có.
- Khi bản ghi lịch sử cũ thiếu trường mới thì phải fallback an toàn được.

## Danh sách bàn giao Phase 0

- [x] Làm rõ mục tiêu / ngoài mục tiêu, ngăn phạm vi vượt kiểm soát.
- [x] Định nghĩa hợp đồng tối thiểu của `trace_id` và `RunDiagnosticSummary`.
- [x] Làm rõ phạm vi bao phủ chuỗi xử lý chính của phiên bản đầu.
- [x] Cố định baseline fail-open, che dữ liệu nhạy cảm, retention, tương thích.

## Các giai đoạn tiếp theo (chỉ mô tả, không triển khai trong P0)

- Phase 1: xuyên suốt `trace_id` và triển khai ghi tối thiểu chuỗi xử lý chính.
- Phase 2: sinh và lưu trữ `RunDiagnosticSummary`, hỗ trợ sao chép thông tin xử lý sự cố đã che dữ liệu nhạy cảm.
- Phase 3: hiển thị tối thiểu phía Web (mặc định thu gọn), đồng thời bổ sung tài liệu và hướng dẫn rollback.
