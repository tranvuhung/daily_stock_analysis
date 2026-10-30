---
name: daily-stock-analysis
description: Gọi API daily_stock_analysis để phân tích cổ phiếu. Dùng khi người dùng nói "分析 HPG", "analyze FPT", "phân tích VCB" hoặc muốn tổng kết thị trường. Ưu tiên dùng mã cổ phiếu.
---

# daily_stock_analysis

Skill này dành cho Grok Bot (AI teammate ra mắt 2026-08-11). Gọi DSA đã triển khai qua HTTP, đừng cấu hình Bot thành LiteLLM provider.

Cần biến môi trường `DSA_BASE_URL` (địa chỉ gốc của DSA API, không có dấu gạch chéo ở cuối).

## Khi nào sử dụng

- Phân tích một hoặc nhiều mã cổ phiếu
- Truy vấn DecisionSignal mới nhất của một mã (Routine bản tin sáng / theo dõi trong phiên)
- Tổng kết thị trường

## Quy trình làm việc

1. Trích xuất mã cổ phiếu Việt Nam: `HPG`, `FPT.VN`, chỉ số `VNINDEX` (chỉ hỗ trợ thị trường Việt Nam). Khi chỉ có tên công ty, trước tiên nhắc người dùng cung cấp mã, hoặc dùng ánh xạ phổ biến (Hòa Phát → `HPG`).
2. Khi cần phân tích đầy đủ thì POST `{DSA_BASE_URL}/api/v1/analysis/analyze`. **Với Routine hoặc phân tích dự kiến vượt HTTP timeout của Bot, dùng bất đồng bộ ngay từ đầu**, đừng gọi đồng bộ trước rồi mới gửi lại bất đồng bộ: sau khi đồng bộ timeout, `_handle_sync_analysis` phía server vẫn tiếp tục chạy và không vào `TaskQueue`; gửi thêm `async_mode: true` sẽ vượt qua cơ chế khử trùng lặp của hàng đợi, gây tính phí và thông báo trùng lặp.

```json
{
  "stock_code": "<code>",
  "report_type": "detailed",
  "force_refresh": true,
  "async_mode": true
}
```

Sau khi nhận 202 + `task_id`, polling `GET {DSA_BASE_URL}/api/v1/analysis/status/{task_id}` cho tới khi `status: completed`. Báo cáo hoàn chỉnh nằm ở `result.report`, đừng đọc `report` ở gốc response.

Chỉ dùng `async_mode: false` khi HTTP timeout của Bot ≥300 giây và người dùng đang chờ một kết quả đồng bộ duy nhất. Sau khi đồng bộ timeout, đừng chuyển sang gửi lại bất đồng bộ; trước tiên kiểm tra xem mã đó đã có tác vụ đang chạy chưa (409 / status), hoặc đọc DecisionSignal mới nhất.

3. Khi chỉ cần khuyến nghị mới nhất, không cần chạy lại phân tích: `GET {DSA_BASE_URL}/api/v1/decision-signals/latest/{stock_code}`.
4. Tổng kết thị trường: `POST {DSA_BASE_URL}/api/v1/analysis/market-review` luôn trả về 202 + `task_id`, không phải nội dung tổng kết. Polling cùng endpoint status, khi hoàn tất thì đọc `market_review_report` hoặc `market_review_payload` ở cấp trên cùng (không nằm trong `result.report`).
5. Khi kiểm tra sức khoẻ thất bại, trước tiên `GET {DSA_BASE_URL}/api/health`.

## Cách trình bày kết quả

- Phân tích đồng bộ: `report.summary.operation_advice`, `trend_prediction`, `analysis_summary`
- Phân tích bất đồng bộ: `result.report.summary.operation_advice`, `result.report.summary.trend_prediction`, `result.report.summary.analysis_summary`
- Hành động có cấu trúc: `action` / `action_label` (`buy|add|hold|reduce|sell|watch|avoid|alert`); khi bất đồng bộ thì nằm trong `result.report.summary`
- Kế hoạch: đồng bộ `report.strategy.ideal_buy` / `stop_loss` / `take_profit`; bất đồng bộ `result.report.strategy.*`
- Tổng kết thị trường: `market_review_report` (văn bản) hoặc `market_review_payload` (có cấu trúc)
- Thiếu trường thì fallback về `operation_advice`; thống kê ba trạng thái cũ vẫn xem `decision_type`
- DecisionSignal chỉ hiển thị khuyến nghị, không đặt lệnh, không điều chỉnh danh mục

## Lỗi

| Trạng thái | Xử lý |
| --- | --- |
| Kết nối thất bại | Kiểm tra DSA có đang chạy không, `DSA_BASE_URL` có đúng không |
| 400 | Kiểm tra `stock_code` |
| 409 | Mã này đang được phân tích, tra status của `existing_task_id` đã có; đừng mở thêm một lượt phân tích khác |
| 500 | Xem log của DSA; xác nhận `LITELLM_MODEL` và Key tương ứng (gồm `XAI_API_KEY` tuỳ chọn) |

Nếu `ADMIN_AUTH_ENABLED=true`, API hiện chỉ chấp nhận Cookie, không chấp nhận Bearer. Đừng dùng `XAI_API_KEY` làm khoá cho DSA API.
