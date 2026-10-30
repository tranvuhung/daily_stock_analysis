# Hướng dẫn bảo trì trợ giúp cấu hình trên trang cài đặt

Trợ giúp cấu hình trên trang cài đặt dùng để đưa phần giải thích then chốt của các mục cấu hình vào ngay trong WebUI, giảm việc người dùng phải chuyển qua lại giữa trang cài đặt và tài liệu. Trang vẫn giữ mô tả ngắn, còn giải thích chi tiết được mở qua help icon cạnh tiêu đề của mục cấu hình.

Tài liệu này chỉ mô tả quy tắc bảo trì của hệ thống trợ giúp, không thay thế tài liệu cấu hình đầy đủ. Ngữ nghĩa cấu hình, giá trị mặc định, thứ tự ưu tiên lúc chạy và chi tiết xử lý sự cố vẫn lấy `.env.example`, `docs/full-guide_EN.md` và các tài liệu chuyên đề tương ứng làm nguồn sự thật.

## Cấu trúc dữ liệu

Registry cấu hình ở backend trong `src/core/config_registry.py` bổ sung metadata trợ giúp cho các trường:

- `help_key`: key ổn định cho nội dung trợ giúp đa ngôn ngữ ở frontend.
- `examples`: ví dụ cấu hình có thể hiển thị trực tiếp. Trường nhạy cảm chỉ được dùng placeholder, ví dụ `sk-xxxx`, `your_token`.
- `docs`: liên kết tài liệu liên quan, ưu tiên trỏ tới tài liệu chuyên đề hoặc hướng dẫn đầy đủ đã có trong repo.
- `warning_codes`: code nhắc nhở ổn định dành cho frontend hoặc mở rộng kiểm tra sau này.

Nội dung dài ở frontend được bảo trì trong `apps/dsa-web/src/locales/settingsHelp.ts`:

- Có hai bộ nội dung: tiếng Việt (`settingsHelpViVN`) và tiếng Anh (`settingsHelpEnUS`), giữ cùng cấu trúc key.
- Locale bắt đầu bằng `vi` dùng bản tiếng Việt; các locale khác dùng bản tiếng Anh. Key chưa có bản tiếng Việt sẽ fallback về bản tiếng Anh.
- Nội dung nên giải thích mục đích, ý nghĩa giá trị, phạm vi ảnh hưởng, lưu ý và tài liệu liên quan, không nên sao chép toàn bộ tài liệu chuyên đề.

## Ngôn ngữ WebUI (không phải mục cấu hình)

Dự án bổ sung khả năng ngôn ngữ giao diện WebUI độc lập (`vi` / `en`), dùng cho văn bản trang tĩnh, điều hướng và các control chung. Trạng thái này tách biệt với `REPORT_LANGUAGE`, không thay đổi ngữ nghĩa ngôn ngữ báo cáo.

- Key trạng thái: `dsa.uiLanguage` (`localStorage`, lưu bền ở phía trình duyệt).
- Thứ tự ưu tiên khi khởi tạo: giá trị hợp lệ trong `localStorage` được ưu tiên, tiếp theo là nhận diện ngôn ngữ trình duyệt (`vi-*` / `en-*`), cuối cùng fallback về `en`.
- Công tắc ngôn ngữ này không thuộc trường cấu hình `.env`, không xuất hiện trong danh sách trường có thể cấu hình của `system/config`.
- Khi chuyển giao diện sẽ đồng bộ `document.documentElement.lang` (`vi` hoặc `en`) để hỗ trợ khả năng truy cập và ngữ nghĩa trợ năng.

## Phạm vi bao phủ

PR1 bao phủ hạ tầng và nhóm mục cấu hình tiêu biểu đầu tiên:

- `STOCK_LIST`
- `LITELLM_MODEL`
- `LLM_CHANNELS`
- `FEISHU_WEBHOOK_URL`
- `WEBUI_HOST`

PR2 tiếp tục bao phủ các mục cấu hình dùng thường xuyên, dễ điền sai:

- Runtime mô hình AI: mô hình chính của Agent, mô hình fallback, định tuyến YAML nâng cao, temperature, API Key của provider, Base URL OpenAI-compatible.
- Các trường bên trong trình chỉnh sửa LLM Channels: tên kênh, giao thức, Base URL, API Key, danh sách mô hình, phát hiện khả năng lúc chạy, mô hình chính, mô hình chính của Agent, fallback, Vision và temperature.
- Nguồn dữ liệu và tìm kiếm: thứ tự ưu tiên giá realtime, chỉ báo kỹ thuật realtime, API Key tìm kiếm, SearXNG, cửa sổ tin tức.
- Thông báo: Webhook, Telegram, email, các nền tảng chat như Discord/Slack, đầu ra báo cáo, kiểm tra SSL của Webhook.
- WebUI / auth / schedule / proxy: Host, Port, bảo vệ đăng nhập, reverse proxy tin cậy, tác vụ định kỳ, kiểm tra ngày giao dịch, proxy mạng.

PR3 registered-field slice / bổ sung theo giai đoạn: tập trung bổ sung Help cho các trường thực sự hiển thị/có thể cấu hình trên trang cài đặt Web, gồm các trường đang hiển thị trên thẻ cấu hình chung và các trường AI legacy hiển thị theo điều kiện:

- Cấu hình Agent (22 trường): cách sinh câu trả lời hỏi đáp cổ phiếu, chế độ Agent, số bước suy luận tối đa, danh sách chiến lược, thư mục chiến lược, định tuyến ngôn ngữ tự nhiên, kiến trúc, chế độ orchestrator, timeout, phủ quyết rủi ro, ngân sách/timeout Deep Research, bộ nhớ, tự động tính trọng số chiến lược, định tuyến chiến lược, nén ngữ cảnh hội thoại hiển thị trong hỏi đáp cổ phiếu, công tắc/khoảng thời gian giám sát sự kiện, JSON quy tắc cảnh báo. Người dùng thông thường chỉ thấy bộ chọn `AGENT_BACKEND` mới; `AGENT_GENERATION_BACKEND` cũ chỉ được giữ lại để tương thích cấu hình.
- Cấu hình backtest (5 trường): công tắc backtest, cửa sổ đánh giá, tuổi tối thiểu của bản ghi, phiên bản engine, dải lợi nhuận trung tính.
- Cấu hình báo cáo (9 trường): chỉ đẩy bản tóm tắt, hiển thị tên mô hình, thư mục mẫu, engine render, kiểm tra tính đầy đủ/thử lại, so sánh tín hiệu lịch sử, đẩy theo từng cổ phiếu, gộp email.
- Cấu hình định tuyến thông báo (9 trường): định tuyến kênh cho báo cáo/cảnh báo/lỗi hệ thống, chống trùng lặp/thời gian chờ (cooldown), khung giờ im lặng/múi giờ, mức tối thiểu, tóm tắt hằng ngày (dự phòng).
- Runtime hệ thống (7 trường): mức log, chế độ debug, số tác vụ đồng thời tối đa, khoảng cách giữa các lần phân tích, công tắc/thị trường/bảng màu của phân tích thị trường chung.
- Cấu hình AI legacy và Anspire: nhiều Key riêng cho provider, tên mô hình, temperature, mô hình Vision, max tokens và các trường của cổng LLM Anspire.
- Nguồn dữ liệu và tìm kiếm: thứ tự ưu tiên VCI / SSI / vnstock, SerpAPI, Brave, instance công khai của SearXNG, ngưỡng BIAS.
- Các trường nâng cao của thông báo: Telegram topic, các trường nâng cao của Discord/Slack, Pushover, ntfy, Gotify và các trường mẫu nâng cao/xác thực của Webhook tùy chỉnh.

Sau khi khép lại Issue #1512, trang cài đặt Web chỉ hiển thị các trường chính thức trong registry cấu hình ở backend. Các key `.env` chưa đăng ký không còn được hiển thị như mục cài đặt có thể chỉnh sửa thông thường, tránh để raw key, `Auto-inferred field metadata.` và các mục cấu hình không có nút help lọt vào giao diện tiếng Trung; các key này vẫn có thể được giữ và bảo trì qua tệp `.env` hoặc chức năng nhập/xuất.

Ngoại lệ: các key chi tiết kênh động do `LLM_CHANNELS` khai báo (ví dụ `LLM_DEEPSEEK_API_KEY`, `LLM_MY_PROXY_MODELS`) vẫn được giữ trong response của API cấu hình để trình chỉnh sửa «Truy cập mô hình AI» đọc và lưu; chúng không được hiển thị như thẻ cấu hình thông thường, cũng không dùng lại ngữ nghĩa ẩn vận hành của `WEB_SETTINGS_HIDDEN_FROM_UI`.

Các biến `.env` ít dùng/thuộc vận hành tạm chưa được đưa vào hiển thị trên trang cài đặt Web gồm `DATABASE_PATH`, `SQLITE_*`, `USE_PROXY`, `PROXY_HOST`, `PROXY_PORT`, ... Nếu sau này cần chỉnh sửa các trường này trên Web, phải đăng ký chính thức trong `src/core/config_registry.py` và bổ sung đầy đủ metadata help trước, thay vì dựa vào suy luận tự động.

### Ranh giới bao phủ

- Nhóm `settings.llm_channel.*` trong `settingsHelp.ts` là phần giải thích các trường bên trong trình chỉnh sửa kênh LLM, chỉ dùng để render ở frontend, không tương ứng với mục cấu hình riêng lẻ trong `.env`; đây là thiết kế "mở rộng tích hợp sẵn" có chủ đích trong PR2, nhằm nâng cao tính dễ dùng của trình chỉnh sửa.
- Các nội dung help còn lại đều phải ánh xạ được từ `help_key` của một trường trong `src/core/config_registry.py` sang metadata đã đăng ký ở backend, thuận tiện cho việc bảo trì thống nhất cùng nguồn tài liệu và `warning_codes`.

## Thứ tự ưu tiên của nguồn sự thật

Khi thêm hoặc sửa nội dung trợ giúp, ưu tiên đối chiếu với các vị trí sau:

1. `.env.example`: tên key cấu hình, giá trị mặc định, định dạng ví dụ và placeholder cho giá trị nhạy cảm.
2. `docs/full-guide_EN.md`: giải thích cấu hình chính, điểm vào khi chạy và bối cảnh triển khai.
3. `docs/LLM_CONFIG_GUIDE.md`, `docs/llm-providers.md`: thứ tự ưu tiên LLM, Channels, provider/model, ranh giới tương thích và hướng dẫn xử lý sự cố.
4. Tài liệu chuyên đề: ví dụ `docs/bot/discord-bot-config.md`, `docs/deploy-webui-cloud.md`, `docs/desktop-package.md`, `docs/market-support.md`.
5. Mã cài đặt và kiểm thử: khi tài liệu và mã không nhất quán, lấy phần thực thi được làm chuẩn trước, rồi sửa đồng bộ tài liệu.

## Ranh giới bảo trì

- Nội dung trợ giúp không được thay đổi ngữ nghĩa lưu cấu hình, kiểm tra hợp lệ, thứ tự ưu tiên lúc chạy, ghi ngược `.env` hay ghi đè bằng biến môi trường.
- Không hiển thị khóa thật, tài khoản, token, giá trị Webhook đầy đủ hay đường dẫn tuyệt đối trên máy cục bộ.
- Nếu ví dụ liên quan đến LLM ghi tiền tố provider, tên mô hình hay Base URL cụ thể, phải truy ngược được về tài liệu hiện có trong repo hoặc nguồn chính thức; nếu không thì phải dùng placeholder hoặc liên kết tới nguồn sự thật.
- Không cam kết riêng trong trợ giúp cài đặt về tính khả dụng của mô hình/API bên thứ ba, cửa sổ tương thích LiteLLM hay quy tắc fallback của provider; khi cần thay đổi phải cập nhật đồng bộ tài liệu chuyên đề và phần giải thích tương thích trong PR.
- Nội dung song ngữ Trung - Anh phải giữ cùng phạm vi ngữ nghĩa. Nếu chỉ cập nhật một ngôn ngữ, cần ghi rõ lý do trong phần mô tả bàn giao.
- Mô tả ngắn ở màn hình đầu giữ ngắn gọn, giải thích chi tiết đặt trong help dialog, tránh trùng lặp giữa hover tooltip và mô tả ngắn hiển thị thường trực.

## Ngữ nghĩa khởi động lại

Việc lưu trên trang cài đặt thường chỉ ghi vào `.env` và kích hoạt làm mới cấu hình có thể tải lại lúc chạy. Nội dung trợ giúp và `warning_codes` phải phân biệt rõ các trường hợp sau:

- `WEBUI_HOST`, `WEBUI_PORT`: địa chỉ lắng nghe và cổng chỉ được bind khi tiến trình khởi động, sau khi lưu phải khởi động lại tiến trình hiện tại, Docker container hoặc trình quản lý dịch vụ mới có hiệu lực.
- `RUN_IMMEDIATELY`: cấu hình chạy một lần lúc khởi động ở chế độ không phải schedule, sau khi lưu sẽ không khiến tiến trình WebUI/API đang chạy kích hoạt phân tích ngay.
- Trang cài đặt Web không trực tiếp hiển thị các key nội bộ như `SCHEDULE_TIME` / `SCHEDULE_TIMES` / `SCHEDULE_RUN_IMMEDIATELY`; người dùng duy trì trạng thái bật, nhiều thời điểm thực thi và chạy ngay một lần qua thẻ «Tác vụ định kỳ».
- `SCHEDULE_ENABLED`: các tiến trình chạy dài của WebUI/API/Desktop (bao gồm `python main.py --serve --schedule`) sẽ khởi động hoặc dừng runtime scheduler theo giá trị mới sau khi lưu; khi khởi động lại tiến trình `--serve-only` hoặc Desktop cũng sẽ khôi phục các daily jobs đã bật, nhưng không vì thế mà chạy phân tích ngay. Chế độ schedule thuần CLI (`python main.py --schedule`) vẫn chạy theo tham số và cấu hình lúc khởi động.
- `SCHEDULE_TIME`, `SCHEDULE_TIMES`: không bắt buộc khởi động lại. Khi `SCHEDULE_TIMES` rỗng thì dùng `SCHEDULE_TIME`; scheduler đang chạy sẽ dựng lại daily jobs theo thời gian mới.
- `SCHEDULE_RUN_IMMEDIATELY`: hành vi khởi động ở chế độ schedule, sau khi lưu sẽ không khiến tiến trình hiện tại chạy phân tích ngay một lần; để chạy thủ công hãy dùng run-now API của runtime scheduler.
- Run-now API của runtime scheduler chỉ chấp nhận request khi không có tác vụ phân tích nào đang chạy; nếu đã có phân tích đang thực thi sẽ trả về trạng thái bận, trang cài đặt Web sẽ nhắc thử lại sau.
