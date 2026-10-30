# Hướng dẫn tích hợp Grok Bot

Tài liệu này mô tả cách [daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis) (DSA) kết nối với [Grok Bot](https://x.ai/bot) ra mắt ngày **2026-08-11** (sản phẩm AI teammate của xAI, không phải trò chuyện Grok thông thường).

Không thêm API, biến môi trường, provider hay nhánh runtime mới. Grok Bot chỉ dùng các hợp đồng REST / Skill hiện có.

## Trước hết, phân biệt hai hướng

| Hướng | Là gì | Cấu hình thế nào | Không phải là |
| --- | --- | --- | --- |
| **Grok làm mô hình phân tích** | LiteLLM kết nối trực tiếp `xai/*`, DSA dùng Grok để viết báo cáo | `XAI_API_KEY` + `LITELLM_MODEL=xai/<ID mô hình chính thức>`, xem [Hướng dẫn cấu hình LLM](LLM_CONFIG_GUIDE.md) | Không phải sản phẩm Grok Bot |
| **Grok Bot làm đồng đội** | Teammate có máy tính đám mây lâu dài, Skills, Routines, MCP/Connectors, computer use | Bot gọi HTTP API của DSA đã triển khai, hoặc chạy `python main.py` trên máy của nó | Đừng cấu hình Bot thành `LITELLM_MODEL` |

Có thể dùng đồng thời cả hai hướng: DSA dùng `xai/grok-*` để phân tích, rồi Grok Bot đọc báo cáo / `DecisionSignal`.

## Thứ tự kết nối khuyến nghị

1. Trước tiên để DSA API truy cập được lâu dài: `python main.py --serve-only` hoặc Docker. GitHub Actions chỉ chạy tác vụ định kỳ, không mở API lâu dài.
2. Đặt một Skill vào Grok Bot (có thể sửa trực tiếp ví dụ `SKILL.md` của [openclaw Skill](openclaw-skill-integration.md), hoặc dùng [`docs/examples/grok_bot/SKILL.md`](examples/grok_bot/SKILL.md)).
3. Khi cần theo dõi trong phiên / bản tin sáng, dùng Bot Routine để truy vấn `DecisionSignal`, thay vì chạy lại toàn bộ phân tích nhiều lần.
4. Chỉ khi Bot đã gọi HTTP ổn định, mới cân nhắc gắn cùng nhóm endpoint đó vào MCP Connector. Repo này **ở P0 không cung cấp MCP server**.

## Skill: kích hoạt phân tích từng mã

Cùng entry point chính với openclaw. Bot / Routine **mặc định `async_mode: true`**:

```http
POST {DSA_BASE_URL}/api/v1/analysis/analyze
Content-Type: application/json

{
  "stock_code": "HPG",
  "report_type": "detailed",
  "force_refresh": true,
  "async_mode": true
}
```

- Bất đồng bộ: trả về 202 + `task_id`, sau đó `GET /api/v1/analysis/status/{task_id}` cho tới khi `status: completed`. Báo cáo hoàn chỉnh nằm ở `result.report` (`TaskStatus.result` là `AnalysisResultResponse`), đừng đọc `report` ở gốc response.
- Đừng chuyển sang gửi lại bất đồng bộ sau khi đồng bộ bị timeout. Sau khi đồng bộ timeout, `_handle_sync_analysis` phía server vẫn tiếp tục chạy và không vào `TaskQueue`; gửi thêm `async_mode: true` sẽ vượt qua cơ chế khử trùng lặp của hàng đợi, gây tốn phí LLM và thông báo trùng lặp.
- Chỉ dùng `async_mode: false` khi HTTP timeout ≥300 giây và người dùng đang chờ một kết quả duy nhất. Báo cáo của response đồng bộ nằm ở `report` cấp gốc.
- Kiểm tra sức khoẻ: `GET /api/health`.
- Agent hỏi đáp cổ phiếu (cần `AGENT_MODE=true`): `POST /api/v1/agent/chat`.

Quy ước đọc kết quả (thống nhất với openclaw Skill, tránh trường song song):

- Văn bản tự do: `report.summary.operation_advice`, `trend_prediction`, `analysis_summary` (bất đồng bộ thì thêm tiền tố `result.`)
- Hành động có cấu trúc: tuỳ chọn `action` / `action_label` (tám trạng thái `buy|add|hold|reduce|sell|watch|avoid|alert`)
- Lịch sử cũ thiếu trường thì fallback về `operation_advice`; thống kê ba trạng thái cũ vẫn lấy `decision_type` làm chuẩn

Nội dung Grok Bot Skill xem tại [`docs/examples/grok_bot/SKILL.md`](examples/grok_bot/SKILL.md), cũng có thể dùng lại ví dụ [openclaw Skill](openclaw-skill-integration.md). Biến môi trường thống nhất là `DSA_BASE_URL`.

## Skill: tổng kết thị trường

`POST {DSA_BASE_URL}/api/v1/analysis/market-review` luôn trả về body chấp nhận 202 + `task_id`, không phải nội dung tổng kết. Request body có thể truyền `send_notification`, `region`.

Polling `GET /api/v1/analysis/status/{task_id}` cho tới khi `status: completed`, đọc `market_review_report` hoặc `market_review_payload` ở cấp trên cùng của `TaskStatus` (không nằm trong `result.report`).

## Routine: dùng DecisionSignal

Đừng để Routine chạy lại phân tích mỗi lần. Các endpoint truy vấn công khai:

| Mục đích | Endpoint |
| --- | --- |
| Tín hiệu active mới nhất của một mã | `GET /api/v1/decision-signals/latest/{stock_code}` |
| Lọc có phân trang | `GET /api/v1/decision-signals` |
| Thống kê hậu kiểm | `GET /api/v1/decision-signals/outcomes/stats` |
| Phản hồi hữu ích / vô ích | `GET/PUT /api/v1/decision-signals/{signal_id}/feedback` |

Trường và vòng đời xem [chuyên đề DecisionSignal](decision-signals.md). `DecisionSignal` chỉ ghi nhận khuyến nghị, không đặt lệnh hay điều chỉnh danh mục.

Khi cần cung cấp ngữ cảnh ít nhạy cảm cho Bot, dùng overview công khai của [AnalysisContextPack](analysis-context-pack.md), đừng nhét toàn bộ `context_snapshot` vào prompt của Skill.

## MCP / Connector / computer use

- **MCP**: chỉ cần đóng gói các REST ở bảng trên thành tool (`analyze_stock`, `get_latest_signal`, `market_review`). Repo này tạm thời không tích hợp sẵn MCP server, để tránh trôi lệch hai nguồn với hợp đồng FastAPI.
- **Connectors**: Grok Bot có thể đăng nhập email v.v.; các kênh thông báo của chính DSA vẫn dùng webhook đã có trong `.env`, không cần chuyển tiếp qua Bot.
- **Computer use**: chỉ khi máy tính đám mây của Bot đã clone và cấu hình xong `.env` thì mới phù hợp để chạy `python main.py --stocks HPG,FPT` hoặc `python main.py --market-review`. Mặc định vẫn khuyến nghị HTTP, thuận tiện cho xác thực, timeout và tác vụ bất đồng bộ.

## Xác thực

Mặc định DSA API không cần xác thực. Nếu `ADMIN_AUTH_ENABLED=true`, hiện chỉ hỗ trợ Cookie sau khi đăng nhập, **không hỗ trợ Bearer Token**. Nếu Grok Bot chỉ gửi được `Authorization: Bearer`, hãy giữ API không xác thực và giới hạn dải mạng lắng nghe, hoặc làm xác thực riêng ở tầng reverse proxy; đừng dùng `XAI_API_KEY` làm khoá xác thực cho DSA API.

## Những việc chủ động không làm

- Không đăng ký Grok Bot thành LiteLLM managed channel.
- Không thêm biến môi trường `GROK_BOT_*`.
- Không sao chép một bộ schema `DecisionSignal` / `AnalysisContextPack` song song.
- Trang này không cam kết rằng một mẫu `grok-*` nào đó chắc chắn dùng được trong ràng buộc `litellm` hiện tại. Mẫu mô hình lấy [tài liệu xAI](https://docs.x.ai/docs) làm chuẩn, và kiểm tra thực tế bằng `python scripts/check_env.py --llm`.

## Nghiệm thu tối thiểu

1. DSA: `python scripts/check_env.py --config`; nếu dùng mô hình xAI thì chạy thêm `python scripts/check_env.py --llm`.
2. `GET {DSA_BASE_URL}/api/health` thành công.
3. Bot Skill lấy được `operation_advice` hoặc `action` cho một mã thật (như `HPG` hoặc `FPT`) (đường bất đồng bộ đọc từ `result.report`).
4. Tổng kết thị trường lấy được `market_review_report` hoặc `market_review_payload` từ status, chứ không chỉ nhận 202 accepted.
5. Routine đọc được JSON của `GET /api/v1/decision-signals/latest/{stock_code}` mà không cần chạy lại phân tích.
