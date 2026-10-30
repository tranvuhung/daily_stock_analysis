# Hướng dẫn tích hợp openclaw Skill

Tài liệu này hướng dẫn cách gọi REST API của daily_stock_analysis thông qua [openclaw](https://github.com/openclaw/openclaw) Skill, để có thể kích hoạt phân tích cổ phiếu ngay trong hội thoại openclaw.

## Tổng quan

- **Cách tích hợp**: openclaw Skill gọi REST API của daily_stock_analysis (DSA) qua HTTP
- **Tình huống áp dụng**: đã triển khai dịch vụ DSA API và muốn kích hoạt phân tích trong hội thoại openclaw (ví dụ «phân tích giúp tôi HPG», «analyze FPT»)
- **Bên tiêu thụ cùng loại**: [Grok Bot](https://x.ai/bot) ra mắt ngày 2026-08-11 (Skills / Routines / MCP / computer use) dùng cùng một bộ hợp đồng REST, không tạo thêm API song song. Xem [Tích hợp Grok Bot](grok-bot-integration.md).

## Điều kiện tiên quyết

1. **daily_stock_analysis phải đang chạy**: chạy `python main.py --serve-only` hoặc triển khai bằng Docker để API luôn sẵn sàng
2. **openclaw cần có khả năng gọi HTTP**: ví dụ dùng `system.run` để chạy curl, hoặc công cụ HTTP tích hợp sẵn (như api-tester)
3. **Lưu ý**: GitHub Actions chỉ chạy tác vụ định kỳ, không mở API lâu dài; cần chạy DSA cục bộ hoặc bằng Docker

## Tham chiếu API chính

| Endpoint | Phương thức | Mục đích |
|------|------|------|
| `/api/v1/analysis/analyze` | POST | Kích hoạt phân tích (điểm vào chính) |
| `/api/v1/analysis/status/{task_id}` | GET | Trạng thái tác vụ bất đồng bộ |
| `/api/v1/agent/chat` | POST | Hỏi đáp cổ phiếu theo chiến lược Agent (cần `AGENT_MODE=true`) |
| `/api/health` | GET | Kiểm tra sức khỏe |

### Request body kích hoạt phân tích

```json
{
  "stock_code": "HPG",
  "report_type": "detailed",
  "force_refresh": true,
  "async_mode": false
}
```

- `stock_code`: mã cổ phiếu (bắt buộc)
- `report_type`: `simple` | `detailed` | `brief`
- `force_refresh`: kiểu boolean, có buộc làm mới hay không (bỏ qua cache)
- `async_mode`: kiểu boolean, `false` thì trả kết quả đồng bộ, `true` thì trả về 202 + `task_id` và cần polling

**Lưu ý**: `force_refresh`, `async_mode` là kiểu boolean, không phải chuỗi.

### Ví dụ response (chế độ đồng bộ)

```json
{
  "query_id": "abc123def456",
  "stock_code": "HPG",
  "stock_name": "Hòa Phát",
  "report": {
    "summary": {
      "analysis_summary": "...",
      "operation_advice": "持有",
      "action": "hold",
      "action_label": "持有",
      "trend_prediction": "看多",
      "sentiment_score": 75
    },
    "strategy": {
      "ideal_buy": "1850",
      "stop_loss": "1780",
      "take_profit": "1950"
    }
  },
  "created_at": "2026-03-13T10:00:00"
}
```

## Giới hạn và lưu ý quan trọng

- **Chỉ hỗ trợ mã cổ phiếu**: API không nhận tên công ty (ví dụ «Hòa Phát»); cần phân giải ở phía Skill hoặc nhắc người dùng cung cấp mã (như HPG, FPT)
- **Thời gian ở chế độ đồng bộ**: khi `async_mode: false`, mỗi lần phân tích mất khoảng 2–5 phút; cần bảo đảm timeout của openclaw hoặc HTTP client đủ dài
- **Chế độ bất đồng bộ**: `async_mode: true` trả về 202 + `task_id`, cần polling `GET /api/v1/analysis/status/{task_id}` cho đến khi `status: completed`

## Định dạng mã cổ phiếu

| Loại | Định dạng | Ví dụ |
|------|------|------|
| Cổ phiếu Việt Nam | 3 ký tự chữ/số (có thể thêm hậu tố `.VN` hoặc tiền tố viết thường `vn`) | `HPG`, `FPT`, `VCB`, `HPG.VN` |
| ETF / chứng chỉ quỹ | 8 ký tự, bắt đầu bằng `FU` hoặc `E1VF` | `FUEVN100`, `E1VFVN30` |
| Chỉ số Việt Nam | Tên cố định | `VNINDEX`, `VN30`, `HNXIndex` |

> Chỉ hỗ trợ thị trường Việt Nam; mã của thị trường khác (`600519`, `hk00700`, `AAPL`, ...) sẽ bị từ chối.

## Cách cấu hình

Cấu hình trong `~/.openclaw/openclaw.json`:

```json
{
  "skills": {
    "entries": {
      "daily-stock-analysis": {
        "enabled": true,
        "env": {
          "DSA_BASE_URL": "http://localhost:8000"
        }
      }
    }
  }
}
```

- Triển khai cục bộ: `http://localhost:8000` hoặc `http://127.0.0.1:8000`
- Triển khai từ xa: thay bằng URL thực tế
- **Khuyến nghị**: `DSA_BASE_URL` không nên kết thúc bằng `/`

## Định dạng response lỗi

| Mã trạng thái | Trường error | Mô tả |
|--------|-------------|------|
| 400 | `validation_error` | Lỗi tham số (ví dụ thiếu stock_code) |
| 409 | `duplicate_task` | Cổ phiếu này đang được phân tích, từ chối gửi trùng |
| 500 | `internal_error` / `analysis_failed` | Có lỗi xảy ra trong quá trình phân tích |

## Ví dụ SKILL.md đầy đủ

Lưu nội dung sau vào `~/.openclaw/skills/daily-stock-analysis/SKILL.md`:

```markdown
---
name: daily-stock-analysis
description: Gọi API daily_stock_analysis để phân tích cổ phiếu thông minh. Dùng khi người dùng hỏi «phân tích HPG», «analyze FPT», «phân tích VCB», v.v. Chỉ hỗ trợ mã cổ phiếu Việt Nam, không hỗ trợ tên công ty.
metadata:
  {"openclaw": {"requires": {"env": ["DSA_BASE_URL"]}, "primaryEnv": "DSA_BASE_URL"}}
---

## Điều kiện kích hoạt

Khi người dùng yêu cầu phân tích một cổ phiếu (ví dụ «phân tích HPG», «analyze FPT», «phân tích VCB»), dùng Skill này.

## Quy trình làm việc

1. **Trích xuất mã cổ phiếu**: nhận diện mã cổ phiếu trong tin nhắn của người dùng (ví dụ HPG, FPT, VCB). Nếu người dùng chỉ cung cấp tên công ty (ví dụ «Hòa Phát»), cần nhắc người dùng cung cấp mã cổ phiếu, hoặc dùng ánh xạ phổ biến (Hòa Phát→HPG).
2. **Gọi API**: gửi request POST tới `{DSA_BASE_URL}/api/v1/analysis/analyze`, request body:
   ```json
   {"stock_code": "<mã-đã-trích-xuất>", "report_type": "detailed", "force_refresh": true, "async_mode": false, "skills": ["bull_trend"]}
   ```
   > `skills` là mảng ID chiến lược tùy chọn; trường lịch sử `strategies` vẫn được giữ để tương thích, khuyến nghị ưu tiên dùng `skills`.
3. **Chờ response**: ở chế độ đồng bộ, phân tích mất khoảng 2–5 phút, hãy bảo đảm timeout của HTTP client đủ dài (khuyến nghị ≥300 giây).
4. **Phân tích kết quả**: lấy `operation_advice`, `trend_prediction`, `analysis_summary` từ `report.summary` của response, lấy `ideal_buy`, `stop_loss`, `take_profit` từ `report.strategy`, rồi trình bày cho người dùng dưới dạng ngắn gọn. Tích hợp bên ngoài có thể tiếp tục chỉ đọc văn bản tự do `operation_advice`; nếu cần hiển thị có cấu trúc, có thể ưu tiên đọc `action` / `action_label` tùy chọn (tám trạng thái: `buy|add|hold|reduce|sell|watch|avoid|alert`). Khi lịch sử cũ thiếu trường, có thể fallback về hiển thị văn bản `operation_advice`, nhưng fallback này không tương đương với API action ổn định; cách thống kê ba trạng thái cũ vẫn lấy `decision_type` làm chuẩn.
5. **Xử lý lỗi**:
   - Kết nối thất bại: nhắc kiểm tra DSA có đang chạy không, DSA_BASE_URL có đúng không
   - 400: kiểm tra định dạng stock_code
   - 409: cổ phiếu này đang được phân tích, có thể thử lại sau hoặc truy vấn trạng thái tác vụ
   - 500: nhắc xem log của DSA để tìm nguyên nhân

## Định dạng mã cổ phiếu

- Cổ phiếu Việt Nam: 3 ký tự chữ/số (HPG, FPT, VCB), có thể viết HPG.VN
- ETF / chứng chỉ quỹ: FUEVN100, E1VFVN30
- Chỉ số: VNINDEX, VN30, HNXIndex
```

## Hỏi đáp cổ phiếu theo chiến lược Agent (tùy chọn)

Nếu daily_stock_analysis đã bật `AGENT_MODE=true`, có thể gọi endpoint hỏi đáp cổ phiếu theo chiến lược Agent, hỗ trợ hội thoại nhiều lượt và nhiều chiến lược (lý thuyết Chan, giao cắt vàng đường trung bình, ...):

```bash
# Thay {DSA_BASE_URL} bằng địa chỉ API đã cấu hình thực tế (ví dụ http://localhost:8000)
curl -X POST {DSA_BASE_URL}/api/v1/agent/chat \
  -H 'Content-Type: application/json' \
  -d '{"message": "Phân tích HPG theo lý thuyết Chan", "session_id": "optional-session-id"}'
```

Response gồm `content` (kết luận phân tích) và `session_id` (dùng cho hội thoại nhiều lượt).

## Xử lý sự cố

| Hiện tượng | Nguyên nhân có thể | Đề xuất xử lý |
|------|----------|----------|
| Kết nối thất bại | DSA chưa chạy, sai cổng, tường lửa | Xác nhận `python main.py --serve-only` đã khởi động, kiểm tra `DSA_BASE_URL` |
| Lỗi 400 | stock_code sai định dạng hoặc bị thiếu | Kiểm tra định dạng mã (xem bảng ở trên), bảo đảm request body có `stock_code` |
| Lỗi 500 | Vấn đề về cấu hình AI, nguồn dữ liệu, mạng | Xem log của DSA, xác nhận đã cấu hình `LITELLM_MODEL` và Key tương ứng (như `GEMINI_API_KEY` / `XAI_API_KEY`) |
| Agent 400 | Chưa bật chế độ Agent | Đặt `AGENT_MODE=true` trong `.env` của DSA |
| Phân tích quá thời gian | Thời gian chờ ở chế độ đồng bộ quá dài | Tăng timeout của HTTP client, hoặc chuyển sang `async_mode: true` và polling trạng thái |

## Xác thực

Mặc định DSA API không cần xác thực. Nếu đã bật `ADMIN_AUTH_ENABLED=true` trong `.env`, khi Skill gọi API cần kèm Cookie nhận được sau khi đăng nhập; cách làm cụ thể tùy vào khả năng của công cụ HTTP trong openclaw (API hiện chỉ hỗ trợ xác thực bằng Cookie, không hỗ trợ Bearer Token).
