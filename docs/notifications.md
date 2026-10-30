# Baseline năng lực thông báo

> Phạm vi hiện tại: các kênh WeChat Work / Feishu / DingTalk / PushPlus / ServerChan3 / AstrBot đã bị gỡ; biến môi trường cũ của chúng bị bỏ qua. Các kênh còn lại: Telegram, Email, Pushover, ntfy, Gotify, Custom Webhook, Discord, Slack.

Tài liệu này ghi lại trạng thái cuối P0-P7 của năng lực thông báo: kênh, cấu hình key, ánh xạ GitHub Actions, metadata cài đặt Web, cách chẩn đoán qua CLI, kiểm tra một chạm trên Web, ngữ nghĩa template Body của Custom Webhook, chiến lược định tuyến thông báo, cơ chế giảm nhiễu, cô lập lỗi báo cáo tổng hợp, ntfy / Gotify là kênh hạng nhất, đánh giá WebPush / Apprise, cùng hướng dẫn cấu hình theo kịch bản local / Docker / GitHub Actions / Desktop. P0 chỉ làm baseline và chẩn đoán chỉ đọc; P1 thêm kiểm tra gửi thật từng kênh trên Web; P2 sản phẩm hoá template Body sẵn có; P3 thêm định tuyến report / alert / system_error; P4 thêm giảm nhiễu trong tiến trình; P5 tăng cường chẩn đoán kiểm tra và cô lập lỗi theo từng kênh cho báo cáo tổng hợp; P6-A thêm ntfy; P6-C thêm Gotify; P6-D chỉ đánh giá WebPush / Apprise; P7 hoàn thiện tài liệu và tự động hoá bảng đối chiếu env của Actions, không thêm dependency runtime, entry point cấu hình, template theo từng URL, lưu trữ bền vững xuyên tiến trình, bản tóm tắt hằng ngày thật hay vòng lặp retry.

## Baseline kênh

| Kênh | Loại | Minimal key | Advanced key | Ghi chú |
| --- | --- | --- | --- | --- |
| Telegram | Cấu hình tĩnh | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | `TELEGRAM_MESSAGE_THREAD_ID` | token và chat id phải cùng tồn tại |
| Email | Cấu hình tĩnh | `EMAIL_SENDER`, `EMAIL_PASSWORD` | `EMAIL_RECEIVERS`, `EMAIL_SENDER_NAME` | Khi `EMAIL_RECEIVERS` để trống thì gửi cho chính mình |
| Pushover | Cấu hình tĩnh | `PUSHOVER_USER_KEY`, `PUSHOVER_API_TOKEN` | - | Hai key phải cùng tồn tại |
| ntfy | Cấu hình tĩnh | `NTFY_URL` | `NTFY_TOKEN`, `WEBHOOK_VERIFY_SSL` | `NTFY_URL` phải chứa topic path, ví dụ `https://ntfy.sh/my-topic` |
| Gotify | Cấu hình tĩnh | `GOTIFY_URL`, `GOTIFY_TOKEN` | `WEBHOOK_VERIFY_SSL` | `GOTIFY_URL` là server base URL, không chứa `/message`; token được gửi qua Header `X-Gotify-Key` |
| Custom Webhook | Cấu hình tĩnh | `CUSTOM_WEBHOOK_URLS` | `CUSTOM_WEBHOOK_BEARER_TOKEN`, `CUSTOM_WEBHOOK_BODY_TEMPLATE`, `WEBHOOK_VERIFY_SSL` | Hỗ trợ nhiều URL, phân tách bằng dấu phẩy |
| Discord | Cấu hình tĩnh | `DISCORD_WEBHOOK_URL` hoặc `DISCORD_BOT_TOKEN` + `DISCORD_MAIN_CHANNEL_ID` | `DISCORD_INTERACTIONS_PUBLIC_KEY` | Cả Webhook và Bot đều có thể bật để gửi |
| Slack | Cấu hình tĩnh | `SLACK_WEBHOOK_URL` hoặc `SLACK_BOT_TOKEN` + `SLACK_CHANNEL_ID` | - | Bot được ưu tiên để gửi văn bản và hình ảnh vào cùng kênh |
| `UNKNOWN` | Enum dự phòng | - | - | Chỉ làm dự phòng cho kênh không xác định, không được bật bằng biến môi trường tĩnh |
| Phiên Telegram | Ngữ cảnh runtime | - | - | Trích từ ngữ cảnh tin nhắn nguồn, kết quả lệnh tương tác chỉ quay về phiên nguồn |

Việc gửi báo cáo dài qua Discord tái sử dụng luồng chia đoạn sẵn có: mỗi `content` lúc chạy sẽ không vượt giới hạn 2000 ký tự của Discord, cả Webhook và Bot API đều gửi từng đoạn và chờ ngắn giữa các đoạn; khi gặp 429 sẽ retry có giới hạn theo `retry_after` hoặc `Retry-After` mà Discord trả về, tránh việc bị giới hạn tốc độ giữa chừng và chỉ nhận được nửa đầu báo cáo.

## Phân tầng Minimal / Advanced

- Minimal key: cấu hình tối thiểu đủ để bật một kênh thông báo.
- Advanced key: chỉ ảnh hưởng đến xác thực, bảo mật, định dạng, thread, nhóm, kiểm tra chứng chỉ hoặc hành vi hiển thị, không thể tự mình bật kênh.
- `NOTIFICATION_*_CHANNELS` của P3 thuộc Advanced key: chỉ thu hẹp các kênh đã bật, không tự mình bật kênh.
- `NOTIFICATION_DEDUP_TTL_SECONDS`, `NOTIFICATION_COOLDOWN_SECONDS`, `NOTIFICATION_QUIET_HOURS`, `NOTIFICATION_TIMEZONE`, `NOTIFICATION_MIN_SEVERITY`, `NOTIFICATION_DAILY_DIGEST_ENABLED` của P4 thuộc Advanced key: chỉ ảnh hưởng đến chiến lược gửi của các kênh tĩnh đã bật, không tự mình bật kênh.
- `REPORT_SHOW_LLM_MODEL` là công tắc hiển thị của báo cáo: mặc định `true` sẽ hiển thị mô hình LLM dùng cho lần phân tích này ở cuối báo cáo thông báo, đặt `false` thì ẩn. Tham số này chỉ ảnh hưởng đến việc render báo cáo, không thay đổi provider/model/Base URL lúc chạy, routing LiteLLM, logic lưu, migrate hay dọn dẹp mô hình; cách rollback là đổi lại `true` hoặc xoá biến này.
- `WEBHOOK_VERIFY_SSL` là công tắc kiểm tra chứng chỉ dùng chung cho các request thông báo HTTPS kiểu webhook có đọc cấu hình này.
- WebPush, Apprise, định tuyến chi tiết hơn, giảm nhiễu xuyên tiến trình và bản tóm tắt hằng ngày thật tạm thời chưa đưa vào triển khai runtime; nếu sau này đưa vào cấu hình liên quan, cần cập nhật tài liệu này, `.env.example`, metadata Web và test regression trước.
- Bark giữ baseline custom webhook, không thêm cấu hình hạng nhất `BARK_*`.

## Render báo cáo và chia đoạn

Entry point, nguồn nội dung và bố cục tổng thể của báo cáo thông báo mặc định hiện tại giữ nguyên. Giai đoạn này chỉ hội tụ hướng kỹ thuật cho việc render thông báo: đúc kết hồ sơ năng lực kênh, cấu trúc tin nhắn trước khi gửi và năng lực chia đoạn có nhận biết cấu trúc, tránh việc sau này mở rộng theo kênh lại tiếp tục chồng logic song song trong từng sender.

Đường gửi mặc định giữ hành vi sender sẵn có, không nối vào renderer mới: Telegram tiếp tục dùng chuyển đổi tương thích ban đầu, Slack tiếp tục dùng logic chia đoạn ban đầu, tránh thay đổi bố cục báo cáo đang hiển thị thực tế. Hồ sơ năng lực kênh, PreparedMessage, renderer preset và chia đoạn có nhận biết cấu trúc mới thêm chỉ làm nền tảng cho mở rộng sau này; nếu cần bật renderer chuyên dụng cho Telegram, Slack và các kênh khác, cần đưa vào dần thông qua cấu hình tường minh, kiểm chứng gửi thật và test regression.

Ghi chú loại trừ về tương thích:
- Vòng này không thay đổi đường gửi của `src/notification_sender/slack_sender.py`, `src/notification_sender/telegram_sender.py`.
- `model_used` chỉ hiển thị ở cuối phần render báo cáo, không tham gia lựa chọn, lưu, dọn dẹp hay migrate provider/model/base_url lúc chạy. Nếu một lần quét CI bắt gặp từ khoá kiểu "migrate tương thích provider/API", phạm vi trúng nên được quy về trước hết là ví dụ `model_used` trong test fixture và fixture snapshot báo cáo (`tests/fixtures/notification_reports/*.md`), cùng logic công tắc chỉ hiển thị `report_show_llm_model` trong `src/notification.py`.
- `REPORT_SHOW_LLM_MODEL` và `report_renderer_enabled` đều là công tắc chiến lược hiển thị/hạ cấp: tắt chỉ ảnh hưởng đến cấu trúc hiển thị của báo cáo, không kích hoạt migrate cấu hình hay fallback tham số runtime; cách rollback là khôi phục `true` (hoặc gỡ mục đó) hoặc khôi phục cấu hình mặc định.

> Ghi chú (VN-only): khối "ngành / concept liên quan" (`belong_boards`, `sector_rankings`, `concept_rankings`) chỉ có ở A-share và đã bị gỡ khỏi báo cáo; báo cáo mã Việt Nam không còn hiển thị bảng ngành.

## Ánh xạ GitHub Actions

`.github/workflows/00-daily-analysis.yml` có sẵn trong repo chỉ nhập tường minh các tên biến cố định. P0/P3/P4/P6 đã đưa các key thông báo như template Body, mục bảo mật, định tuyến, giảm nhiễu, ntfy và Gotify vào workflow mặc định. Bảng dưới đây được `scripts/generate_notification_actions_env_table.py` sinh ra từ `env:` của workflow và metadata chẩn đoán thông báo, tránh để bảng đối chiếu viết tay tiếp tục lệch khỏi ánh xạ Actions thật.

<!-- notification-actions-env-table:start -->

| Key | Tier | Channel / feature | Actions source | Default |
| --- | --- | --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | minimal | telegram | Secret | - |
| `TELEGRAM_CHAT_ID` | minimal | telegram | Secret | - |
| `TELEGRAM_MESSAGE_THREAD_ID` | advanced | telegram | Secret | - |
| `EMAIL_SENDER` | minimal | email | Variable or Secret | - |
| `EMAIL_PASSWORD` | minimal | email | Secret | - |
| `EMAIL_RECEIVERS` | advanced | email | Variable or Secret | - |
| `EMAIL_SENDER_NAME` | advanced | email | Variable or Secret | `daily_stock_analysis` |
| `PUSHOVER_USER_KEY` | minimal | pushover | Secret | - |
| `PUSHOVER_API_TOKEN` | minimal | pushover | Secret | - |
| `NTFY_URL` | minimal | ntfy | Secret | - |
| `NTFY_TOKEN` | advanced | ntfy | Secret | - |
| `GOTIFY_URL` | minimal | gotify | Secret | - |
| `GOTIFY_TOKEN` | minimal | gotify | Secret | - |
| `CUSTOM_WEBHOOK_URLS` | minimal | custom | Secret | - |
| `CUSTOM_WEBHOOK_BEARER_TOKEN` | advanced | custom | Secret | - |
| `CUSTOM_WEBHOOK_BODY_TEMPLATE` | advanced | custom | Variable or Secret | - |
| `WEBHOOK_VERIFY_SSL` | advanced | ntfy, gotify, custom | Variable or Secret | `true` |
| `DISCORD_WEBHOOK_URL` | minimal | discord | Secret | - |
| `DISCORD_BOT_TOKEN` | minimal | discord | Secret | - |
| `DISCORD_MAIN_CHANNEL_ID` | minimal | discord | Secret | - |
| `SLACK_WEBHOOK_URL` | minimal | slack | Secret | - |
| `SLACK_BOT_TOKEN` | minimal | slack | Secret | - |
| `SLACK_CHANNEL_ID` | minimal | slack | Secret | - |
| `NOTIFICATION_REPORT_CHANNELS` | advanced | routing | Variable or Secret | - |
| `NOTIFICATION_ALERT_CHANNELS` | advanced | routing | Variable or Secret | - |
| `NOTIFICATION_SYSTEM_ERROR_CHANNELS` | advanced | routing | Variable or Secret | - |
| `NOTIFICATION_DEDUP_TTL_SECONDS` | advanced | noise | Variable or Secret | `0` |
| `NOTIFICATION_COOLDOWN_SECONDS` | advanced | noise | Variable or Secret | `0` |
| `NOTIFICATION_QUIET_HOURS` | advanced | noise | Variable or Secret | - |
| `NOTIFICATION_TIMEZONE` | advanced | noise | Variable or Secret | - |
| `NOTIFICATION_MIN_SEVERITY` | advanced | noise | Variable or Secret | - |
| `NOTIFICATION_DAILY_DIGEST_ENABLED` | advanced | noise | Variable or Secret | `false` |

<!-- notification-actions-env-table:end -->

Workflow mặc định vẫn không ánh xạ `MARKDOWN_TO_IMAGE_CHANNELS` và `MERGE_EMAIL_NOTIFICATION`. Chúng là công tắc hình thức gửi hoặc hành vi gộp, không phải thông tin xác thực kênh; tự động bắt đầu đọc Secret/Variable cùng tên trong Actions sẽ gây ra thay đổi hành vi ngoài ý muốn.

## Template ảnh báo cáo để chia sẻ

Sau khi cấu hình `MARKDOWN_TO_IMAGE_CHANNELS`, phân tích từng mã, báo cáo tổng hợp và tổng kết thị trường sẽ dùng theo định tuyến thông báo sẵn có, và áp template chia sẻ mang thương hiệu rộng 1080px ở bước chuyển sang ảnh. Mỗi mã đơn lẻ sinh thẻ quyết định theo thứ tự "kết luận — vùng giá — kỹ thuật — rủi ro — vị thế", thị trường chung sinh thẻ tổng kết theo thứ tự "tín hiệu — chỉ số — độ rộng — nhóm ngành mạnh/yếu — quan sát dòng tiền — theo dõi trọng điểm — chiến lược — rủi ro"; báo cáo nhiều mã giữ bố cục tổng hợp. Phần chân hiển thị địa chỉ repo GitHub, vùng tài khoản Xiaohongshu tuỳ chọn, và cảnh báo rủi ro "Nội dung do AI tạo, chỉ phục vụ nghiên cứu, không phải khuyến nghị đầu tư. Thị trường luôn có rủi ro.".

- URL, nickname và đường dẫn mã QR Xiaohongshu có thể được ghi đè bằng cấu hình `SHARE_IMAGE_XIAOHONGSHU_*`; bên dưới mã QR chỉ hiển thị nickname, không hiển thị ID số. Khi để trống tất cả thì hiển thị mã QR tích hợp sẵn và nickname `@霸天土小豆`. Mã QR được nhúng vào HTML khi chuyển sang ảnh, không phụ thuộc dịch vụ ảnh bên ngoài hay mạng lúc chạy.
- Template chỉ hiển thị điểm 0–100, hành động tám trạng thái và các vùng giá `battle_plan.sniper_points` sẵn có trong báo cáo; điểm mua lý tưởng/thứ cấp, mức cắt lỗ và mức mục tiêu dùng thẻ giao dịch độ tương phản cao chuyên dụng, không sinh thêm điểm số hay tỷ lệ mua/bán.
- Trường có cấu trúc, hành vi khi thiếu giá trị, ánh xạ từng mã/thị trường chung và ví dụ xem trước cục bộ xem [Template ảnh chia sẻ và điền dữ liệu](share-images.md).
- `wkhtmltoimage`, `markdown-to-file` và `playwright` dùng chung một HTML poster; hành vi sẵn có của `MD2IMG_ENGINE`, `MARKDOWN_TO_IMAGE_MAX_CHARS` và việc fallback về văn bản khi chuyển đổi thất bại giữ nguyên. Chế độ Playwright cần cài dependency Web trước và chạy `npx playwright install chromium`.
- Template sinh ảnh dài theo độ dài nội dung, không cắt báo cáo để vừa khung hình cố định. Khi nội dung vượt `MARKDOWN_TO_IMAGE_MAX_CHARS` vẫn bỏ qua bước chuyển sang ảnh.
- GitHub Actions mặc định vẫn không ánh xạ `MARKDOWN_TO_IMAGE_CHANNELS`; nếu cần bật trong workflow của fork, cần bổ sung tường minh ánh xạ biến môi trường và cài công cụ chuyển ảnh đã chọn.

## Chẩn đoán qua CLI

```bash
python main.py --check-notify
```

Lệnh này chỉ đọc cấu hình, không gửi thông báo, không ghi vào `.env`. Nó chạy ngay sau khi nạp cấu hình và khởi tạo log, xong thì thoát luôn, không đi vào Web, lập lịch, tổng kết thị trường hay luồng phân tích mặc định.

- Mã trả về `0`: không có chẩn đoán mức error.
- Mã trả về `1`: có error, ví dụ 0 kênh thông báo tĩnh được cấu hình, hoặc cặp key chỉ cấu hình một nửa.

## Kiểm tra một chạm trên Web

Mục «Thông báo» trên trang cài đặt Web cung cấp entry point kiểm tra từng kênh. Kiểm tra sẽ dùng giá trị nháp trên trang hiện tại để tổng hợp cấu hình tạm, gửi một thông báo kiểm tra thật, nhưng không lưu `.env`, cũng không sửa cấu hình toàn cục lúc chạy.

- Phạm vi kiểm tra: 14 kênh thông báo tĩnh, không gồm `UNKNOWN` và kênh ngữ cảnh runtime.
- Kênh thông thường: trả về kết quả gửi một lần, thời gian và mã lỗi chung.
- Custom Webhook: trả về attempts theo thứ tự URL, hiển thị thành công/thất bại, trạng thái HTTP, thời gian và mã lỗi của từng URL; khi nhiều URL thành công một phần, message cấp ngoài cùng sẽ ghi số thành công / tổng số.
- Kết quả trả về sẽ che token, secret, password, Bearer, query webhook đầy đủ và path token nghi ngờ.
- Thiếu cấu hình hoặc gửi thất bại trả về `success=false`, không ảnh hưởng đến cấu hình đã lưu và luồng phân tích mặc định.

## Template Body của Custom Webhook

`CUSTOM_WEBHOOK_BODY_TEMPLATE` là template JSON body toàn cục của Custom Webhook. Sau khi cấu hình, nó có hiệu lực trước việc tự nhận diện theo URL, do đó sẽ ghi đè payload tự động của Bark, Slack, Discord, v.v. Khi chưa cấu hình vẫn dùng cách tự nhận diện URL ban đầu; nếu sau khi render không phải JSON object hợp lệ sẽ ghi lỗi và fallback về payload mặc định, không làm gián đoạn luồng thông báo chính.

Các placeholder có thể dùng:

- `$content_json`: nội dung thông báo đã escape JSON, khuyến nghị dùng mặc định.
- `$title_json`: tiêu đề thông báo đã escape JSON, khuyến nghị dùng mặc định.
- `$content` / `$title`: chuỗi gốc, không escape JSON. Khi nội dung chứa dấu ngoặc kép, dấu gạch chéo ngược hoặc xuống dòng có thể khiến JSON không hợp lệ và kích hoạt fallback.

Trong triển khai Docker Compose, khi trang cài đặt Web lưu template này vào `.env` sẽ tự động ghi placeholder của ứng dụng thành `$$content_json`, `$$title_json`, `$$content`, `$$title`, tránh việc Compose coi chúng là biến môi trường của máy chủ và khai triển thành rỗng; lúc chạy ứng dụng sẽ khôi phục về placeholder một dấu `$`. Nếu tự sửa `.env` mà Docker dùng, cũng hãy lưu theo dạng `$$content_json`.

Tính năng này chỉ ảnh hưởng đến việc render body thông báo, không liên quan đến ngữ nghĩa lưu, migrate hay dọn dẹp LLM `provider` / `model` / `base URL` / routing LiteLLM; nếu một lần quét có cấu trúc trúng ngữ nghĩa tương thích provider/API, phạm vi trúng nên quy về phần giải thích tách biệt hiển thị mô hình báo cáo và cấu hình thông báo trong file này, chứ không phải bản thân luồng sửa webhook lần này.

Ví dụ webhook chung:

```env
CUSTOM_WEBHOOK_BODY_TEMPLATE={"title":$title_json,"content":$content_json}
```

Khi dùng Bark qua custom webhook, đặt thẳng endpoint Bark vào `CUSTOM_WEBHOOK_URLS`, không cần thêm cấu hình `BARK_*`. Khi chưa cấu hình template toàn cục, hệ thống sẽ tự sinh `title` / `body` / `group` theo `api.day.app`; nếu cấu hình template toàn cục, cần tự viết body Bark:

```env
CUSTOM_WEBHOOK_URLS=https://api.day.app/YOUR_BARK_KEY
```

```env
CUSTOM_WEBHOOK_BODY_TEMPLATE={"title":$title_json,"body":$content_json,"group":"stock"}
```

Đẩy tới endpoint chỉ nhận trường `content` (ví dụ bot tự host) qua `CUSTOM_WEBHOOK_URLS` thì dùng template:

```env
CUSTOM_WEBHOOK_BODY_TEMPLATE={"content":$content_json}
```

ntfy đã là kênh thông báo hạng nhất, ưu tiên dùng `NTFY_URL` và `NTFY_TOKEN` tuỳ chọn. `NTFY_URL` biểu thị topic endpoint đầy đủ, ví dụ `https://ntfy.sh/my-topic` hoặc `https://self-hosted:port/my-topic`; hệ thống sẽ phân tích path segment cuối cùng làm topic, và gửi JSON publish tới server root:

```env
NTFY_URL=https://ntfy.sh/my-topic
NTFY_TOKEN=
```

Gotify đã là kênh thông báo hạng nhất, ưu tiên dùng `GOTIFY_URL` và `GOTIFY_TOKEN`. `GOTIFY_URL` biểu thị Gotify server base URL, có thể chứa path prefix của reverse proxy, nhưng không chứa `/message`; khi gửi hệ thống sẽ nối API cố định `/message`, và gửi application token qua Header `X-Gotify-Key`. `NTFY_URL` là topic endpoint đầy đủ, còn `GOTIFY_URL` là server base URL, đây là lựa chọn có chủ ý do khác biệt trong thiết kế API của hai dịch vụ:

```env
GOTIFY_URL=https://gotify.example
GOTIFY_TOKEN=app-token
```

```env
# Ví dụ path prefix của reverse proxy; request thực tế sẽ gửi tới https://example.com/gotify/message
GOTIFY_URL=https://example.com/gotify
GOTIFY_TOKEN=app-token
```

NapCat / OneBot HTTP API cần điều chỉnh theo endpoint thực tế và loại đích. Dưới đây chỉ là ví dụ hình dạng body thường gặp, `user_id`, `group_id`, đường dẫn URL và cách xác thực đều căn cứ vào cấu hình NapCat của bạn:

```env
# Chat riêng: CUSTOM_WEBHOOK_URLS=http://127.0.0.1:3000/send_private_msg
CUSTOM_WEBHOOK_BODY_TEMPLATE={"user_id":123456,"message":$content_json}
```

```env
# Chat nhóm: CUSTOM_WEBHOOK_URLS=http://127.0.0.1:3000/send_group_msg
CUSTOM_WEBHOOK_BODY_TEMPLATE={"group_id":123456789,"message":$content_json}
```

## Chiến lược định tuyến thông báo

P3 thêm ba loại cấu hình định tuyến thông báo:

| Loại định tuyến | Cấu hình key | Nguồn phát hiện tại |
| --- | --- | --- |
| `report` | `NOTIFICATION_REPORT_CHANNELS` | Thông báo từng mã, báo cáo ngày tổng hợp, tổng kết thị trường, thông báo gộp |
| `alert` | `NOTIFICATION_ALERT_CHANNELS` | Thông báo do EventMonitor kích hoạt |
| `system_error` | `NOTIFICATION_SYSTEM_ERROR_CHANNELS` | Năng lực dự trữ; hiện không thêm nguồn phát lỗi hệ thống tự động |

Giá trị cấu hình là các enum kênh phân tách bằng dấu phẩy: `wechat,dingtalk,feishu,telegram,email,pushover,ntfy,gotify,pushplus,serverchan3,custom,discord,slack,astrbot`.

- Để trống hoặc không cấu hình: giữ hành vi cũ, gửi tới tất cả kênh tĩnh đã cấu hình.
- Không rỗng: chỉ gửi tới giao của danh sách định tuyến và các kênh đã cấu hình; khi giao rỗng sẽ không fallback về tất cả kênh.
- `send_to_context()` không chịu giới hạn định tuyến, ngữ cảnh phiên bot vẫn nhận được phản hồi của tác vụ được kích hoạt.
- Lệnh tương tác (phiên Telegram, v.v.) mang ngữ cảnh nguồn sẽ bỏ qua các kênh thông báo tĩnh; tác vụ `SCHEDULE`, CLI, API hoặc không có ngữ cảnh nguồn vẫn gửi theo định tuyến report.
- Lọc định tuyến diễn ra trước khi chuyển Markdown sang ảnh, `MARKDOWN_TO_IMAGE_CHANNELS` chỉ có hiệu lực với tập con kênh sau định tuyến.
- `MERGE_EMAIL_NOTIFICATION` không cần cấu hình thêm; chỉ cần `email` vẫn nằm trong các kênh sau định tuyến report, hành vi gộp email sẵn có giữ nguyên.
- `--check-notify` sẽ báo giá trị kênh không xác định là error, và báo đích định tuyến hợp lệ nhưng chưa bật là warning.

## Cô lập lỗi báo cáo tổng hợp

P5 tăng cường ranh giới lỗi của đường thông báo báo cáo tổng hợp: `_send_notifications()` gửi riêng tới từng kênh thông báo tĩnh sau khi lọc định tuyến report. Một kênh ném ngoại lệ sẽ được ghi log và coi là kênh đó thất bại, nhưng không bỏ qua các kênh tiếp theo, cũng không làm gián đoạn luồng phân tích chính.

- Email được cô lập riêng theo receiver group; khi một nhóm người nhận thất bại, các nhóm tiếp theo vẫn tiếp tục gửi.
- Khi bất kỳ kênh tĩnh nào gửi thành công, reservation giảm nhiễu của P4 sẽ được ghi thành bản ghi chính thức; khi tất cả kênh tĩnh thất bại hoặc ném ngoại lệ, reservation sẽ được giải phóng.
- `send_to_context()` vẫn độc lập với route của kênh tĩnh và bản ghi giảm nhiễu, dùng để trả lời ngữ cảnh phiên Bot đã kích hoạt tác vụ.

Bản tóm tắt tín hiệu quyết định của #1390 P6 dùng chung ranh giới cô lập lỗi này: thông báo báo cáo phân tích và thông báo cảnh báo chỉ nối thêm bản tóm tắt `decision_signal_summary` ít nhạy cảm (hành động, khung thời gian, báo cáo nguồn, độ tin cậy/điểm, vùng mua/cắt lỗ/mục tiêu, lý do, điều kiện theo dõi, điều kiện vô hiệu, rủi ro, chất xúc tác, hạn hiệu lực và câu miễn trừ đầu tư; chi tiết xem `docs/decision-signals.md`), không xuất `metadata`, `evidence`, raw diagnostics hay webhook/token của signal. Gửi thông báo cảnh báo thất bại chỉ ghi lại lần thử thông báo hoặc dispatch fallback, không rollback trigger hay DecisionSignal đã được ghi.

Trường tóm tắt thông báo DecisionSignal, ranh giới thông tin nhạy cảm, hướng dẫn migrate và rollback xem [Chuyên đề tín hiệu quyết định DecisionSignal](decision-signals.md).

## Cơ chế giảm nhiễu thông báo

P4 thêm giảm nhiễu trong tiến trình, chỉ ảnh hưởng đến kênh cấu hình tĩnh, không ảnh hưởng đến phản hồi phiên do bot kích hoạt của `send_to_context()`. Mặc định mọi cấu hình đều tắt, khi không đặt thì giữ hành vi cũ.

| Cấu hình key | Giá trị mặc định | Ghi chú |
| --- | --- | --- |
| `NOTIFICATION_DEDUP_TTL_SECONDS` | `0` | Cùng một dedup key ổn định chỉ gửi một lần trong TTL; `0` là tắt |
| `NOTIFICATION_COOLDOWN_SECONDS` | `0` | Giới hạn tần suất cùng một cooldown key trong cửa sổ; `0` là tắt |
| `NOTIFICATION_QUIET_HOURS` | Rỗng | Khung giờ yên lặng, định dạng `HH:MM-HH:MM`, hỗ trợ vắt qua nửa đêm |
| `NOTIFICATION_TIMEZONE` | Rỗng | Múi giờ của khung giờ yên lặng, ví dụ `Asia/Shanghai`; để trống thì dùng múi giờ cục bộ của runtime Python (thường do `TZ` của tiến trình hoặc múi giờ hệ thống quyết định) |
| `NOTIFICATION_MIN_SEVERITY` | Rỗng | `info`, `warning`, `error`, `critical`; để trống thì không lọc |
| `NOTIFICATION_DAILY_DIGEST_ENABLED` | `false` | Cấu hình dự trữ; hiện không gửi bản tóm tắt hằng ngày hay lưu trữ nội dung tóm tắt |

Giá trị mặc định của mức nghiêm trọng:

- `report`: `info`
- `alert`: `warning`
- `system_error`: `error`
- Định tuyến không xác định hoặc chưa đặt: `info`

Ranh giới triển khai:

- Trạng thái dedup / cooldown là dict trong tiến trình Python hiện tại, áp dụng cho `main.py` đơn tiến trình và `--serve` một worker.
- Trong kịch bản `uvicorn --workers N`, nhiều container hoặc nhiều máy, trạng thái không được chia sẻ, giảm nhiễu chỉ có hiệu lực gần đúng theo từng worker.
- Đường báo cáo từng mã và báo cáo tổng hợp của pipeline dùng key ổn định, tránh việc thời gian sinh trong báo cáo thay đổi làm vô hiệu hoá dedup; các thông báo report khác không truyền tường minh `dedup_key` sẽ dedup theo hash nội dung.
- Các lời gọi không truyền tường minh `cooldown_key` sẽ dùng chung slot cooldown mặc định theo định tuyến và mức nghiêm trọng, ví dụ các thông báo thông thường report / info sẽ dùng chung một slot.
- Các lần gửi đồng thời cùng key trong cùng tiến trình sẽ chiếm trước một slot in-flight có vòng đời ngắn, tránh gửi trùng đột biến; khi tất cả kênh tĩnh thất bại sẽ giải phóng slot này, không ghi vào trạng thái dedup / cooldown chính thức.
- Khi đánh giá giảm nhiễu gặp ngoại lệ thì fail-open: ghi log và tiếp tục gửi tới kênh tĩnh.
- Khi `NOTIFICATION_TIMEZONE` để trống thì dùng múi giờ cục bộ runtime mà `datetime.now().astimezone()` phân giải được; trong kịch bản Actions / Docker nên cấu hình tường minh `NOTIFICATION_TIMEZONE` để tránh mơ hồ về múi giờ.

## Đánh giá WebPush / Apprise

P6-D chỉ làm đánh giá thiết kế, không thêm dependency, cấu hình `.env` hay đường thông báo runtime. Kết luận là cả hai đều không phù hợp để trộn trực tiếp vào PR triển khai kênh trong vòng này.

Nếu sau này triển khai WebPush, cần thiết kế riêng trước vòng đời đăng ký và ranh giới bảo mật:

- Cần Web frontend đăng ký Service Worker; Service Worker / `PushManager.subscribe()` phụ thuộc secure context, môi trường production thường bắt buộc đi qua HTTPS, phát triển cục bộ có thể dùng localhost.
- Cần cặp khoá công khai/bí mật VAPID; khi đăng ký phải gửi public key xuống, phía server khi gửi phải giữ private key và bảo vệ tốt chiến lược xoay vòng khoá.
- Cần tương tác cấp quyền trình duyệt, việc đăng ký phải do thao tác của người dùng kích hoạt, không được âm thầm bật ở nền.
- `PushSubscription` chứa endpoint và khoá mã hoá, endpoint là capability URL, nên xử lý như secret và che khi hiển thị.
- Cần lưu trữ bền vững đăng ký, xử lý đăng ký hết hiệu lực và huỷ liên kết thiết bị; mô hình cấu hình `.env` / đơn tiến trình hiện tại không phù hợp để nhét trực tiếp nhiều đăng ký người dùng/thiết bị.
- API gửi, xoá, cập nhật đăng ký cần có xác thực và chống CSRF, không thể chỉ dựa vào việc ẩn entry point ở frontend.

Nếu sau này đưa Apprise vào, nên đánh giá trước dưới dạng dependency tuỳ chọn, thay vì dependency mặc định:

- Apprise là thư viện thông báo đa dụng, phạm vi bao phủ rộng, nhưng sẽ trùng lặp với các kênh hạng nhất hiện có như Telegram, Discord, Slack, ntfy, Gotify, Pushover.
- Cần đánh giá dung lượng dependency, đường cài đặt thất bại, phình image Docker, cache dependency của GitHub Actions và chiến lược extras tuỳ chọn.
- Việc truyền secret không được lộ trực tiếp URL Apprise đầy đủ; cần thống nhất che thông tin nhạy cảm, che đích kiểm tra trên Web và lọc log lỗi.
- Gửi thất bại nên được cô lập trong kênh Apprise, không được ảnh hưởng đến ngữ nghĩa cô lập lỗi của các kênh hiện có.
- Nếu áp dụng Apprise, nên thêm trước một experimental channel riêng hoặc CLI-only spike, rồi mới quyết định có đưa vào trang cài đặt Web và env của Actions hay không.

## Cấu hình cục bộ

Chạy cục bộ ưu tiên dùng `.env` ở thư mục gốc dự án. Sao chép `.env.example` rồi điền ít nhất một minimal key là bật được kênh thông báo tĩnh tương ứng; advanced key chỉ thay đổi hành vi xác thực, bảo mật, định dạng, định tuyến hoặc giảm nhiễu, không tự mình bật kênh.

```bash
python main.py --check-notify
```

`--check-notify` là chẩn đoán chỉ đọc: không gửi thông báo, không ghi `.env`, không đi vào luồng phân tích. Sau khi cấu hình WebUI xong, cũng có thể dùng kiểm tra từng kênh trên trang cài đặt hệ thống để gửi tin nhắn kiểm tra thật; kiểm tra này chỉ dùng cấu hình tạm từ bản nháp trên trang, không lưu `.env`.

## Docker

Kịch bản Docker có thể đưa các biến môi trường liên quan đến thông báo vào qua `--env-file .env` / `env_file` của Compose. Đừng bind mount `.env` của máy chủ dưới dạng một file đơn để ghi đè `/app/.env` trong container, nếu không khi trang cài đặt Web lưu cấu hình có thể gặp vấn đề thay thế nguyên tử hoặc quyền do giới hạn mount point của Docker. Trang cài đặt Web bản mới sẽ hiển thị biến môi trường cùng tên được inject lúc khởi động làm giá trị dự phòng khi `.env` đang hoạt động thiếu một số key; nếu cần cấu hình thông báo đã lưu qua WebUI tiếp tục được giữ sau khi dựng lại container, hãy trỏ `ENV_FILE` tới file trên volume dữ liệu ghi được như `/app/data/runtime.env`, đồng thời cập nhật hoặc gỡ giá trị cũ cùng tên trong môi trường khởi động, tránh bị ghi đè sau khi khởi động lại.

Với khung giờ yên lặng của giảm nhiễu, nên cấu hình tường minh `NOTIFICATION_TIMEZONE`, tránh việc múi giờ mặc định của container không như mong đợi. Webhook nội bộ dùng chứng chỉ tự ký có thể tạm dùng `WEBHOOK_VERIFY_SSL=false`, nhưng đừng tắt kiểm tra chứng chỉ trên đường truyền công cộng.

## GitHub Actions

`00-daily-analysis.yml` mặc định chỉ đọc các Secret / Variable được ánh xạ tường minh trong bảng. Sau khi thêm repository Secret hoặc Variable, chỉ khi tên biến đã xuất hiện trong `env:` của workflow thì mới vào được tiến trình chạy; các biến đánh số tuỳ ý kiểu `STOCK_GROUP_N` / `EMAIL_GROUP_N` sẽ không được tự động nhập.

Secret phù hợp với các mục nhạy cảm như token, password, webhook URL; Variable phù hợp với cấu hình hành vi không nhạy cảm như `EMAIL_SENDER_NAME`, định tuyến, cửa sổ giảm nhiễu và múi giờ. `MARKDOWN_TO_IMAGE_CHANNELS` và `MERGE_EMAIL_NOTIFICATION` mặc định không được ánh xạ; nếu cần dùng trong fork của mình, nên sửa tường minh workflow và bổ sung test tương ứng.

## Desktop

Bản desktop tái sử dụng cấu hình thông báo và entry point kiểm tra từng kênh của trang cài đặt Web. Kiểm tra thông báo sẽ gửi tin nhắn kiểm tra thật, nhưng chỉ dùng giá trị nháp của trang hiện tại, không tự động lưu; khi cần lưu bền vững vẫn phải nhấn lưu cấu hình.

Bản desktop có thể khôi phục `.env` qua xuất / nhập cấu hình. Khi rollback một kênh thông báo, chỉ cần xoá trắng minimal key của kênh đó rồi lưu; advanced key còn sót lại sẽ không tự mình bật kênh, nhưng nên dọn dẹp đồng thời để giảm nhiễu khi xử lý sự cố sau này.

## Cách rollback

- Local / Docker: khôi phục `.env` cũ, hoặc xoá minimal key của kênh tương ứng rồi khởi động lại tiến trình.
- GitHub Actions: xoá trắng hoặc xoá Secret / Variable tương ứng; key chưa ánh xạ sẽ không vào tiến trình chạy của workflow.
- Desktop: dùng bản sao lưu cấu hình để nhập `.env` cũ, hoặc xoá trắng cấu hình kênh tương ứng trên trang cài đặt rồi lưu.
- Lùi phiên bản: các key `NTFY_*`, `GOTIFY_*`, định tuyến và giảm nhiễu mới thêm ở P6/P7 sẽ bị bỏ qua ở phiên bản cũ; để tránh gây hiểu nhầm, nên đồng thời gỡ chúng khỏi `.env` hoặc cấu hình Actions.
