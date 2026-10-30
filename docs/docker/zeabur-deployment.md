# Hướng dẫn triển khai Zeabur

Hướng dẫn này trình bày chi tiết cách triển khai hệ thống phân tích thông minh danh mục cổ phiếu theo dõi của thị trường Việt Nam trên Zeabur, bao gồm WebUI và tính năng bot Discord.

## Mục lục

- [1. Chuẩn bị trước khi triển khai](#1-chuẩn-bị-trước-khi-triển-khai)
- [2. Triển khai trên Zeabur](#2-triển-khai-trên-zeabur)
- [3. Cấu hình lệnh khởi động](#3-cấu-hình-lệnh-khởi-động)
- [4. Triển khai bot Discord](#4-triển-khai-bot-discord)
- [5. Cấu hình biến môi trường](#5-cấu-hình-biến-môi-trường)
- [6. Cấu hình mount](#6-cấu-hình-mount)
- [7. Kiểm tra sức khỏe](#7-kiểm-tra-sức-khỏe)
- [8. Câu hỏi thường gặp](#8-câu-hỏi-thường-gặp)

## 1. Chuẩn bị trước khi triển khai

### 1.1 Điều kiện cần

- Tài khoản Zeabur
- Tài khoản GitHub (dùng để kết nối repository)
- Tài khoản nhà phát triển Discord (nếu cần triển khai bot)
- Các API key liên quan (như Gemini API Key, API Key của dịch vụ tìm kiếm, v.v.)

### 1.2 Chuẩn bị repository

Đảm bảo repository của bạn có các file sau:

- `.github/workflows/docker-publish.yml` (đã được tạo tự động)
- `docker/Dockerfile` (đã có sẵn)
- Mã nguồn đầy đủ của dự án

## 2. Triển khai trên Zeabur

### 2.1 Kết nối repository GitHub

1. Đăng nhập Zeabur Console
2. Bấm «Tạo dự án mới»
3. Chọn «Nhập từ GitHub»
4. Chọn repository và nhánh của bạn (khuyến nghị dùng `main` )
5. Bấm «Nhập»

### 2.2 Cấu hình quy tắc build

Zeabur sẽ tự động phát hiện file `.github/workflows/docker-publish.yml` và dùng GitHub Actions để build image.

Nếu không tự động phát hiện được, bạn có thể cấu hình thủ công:

1. Trên trang dự án, bấm «Quy tắc build»
2. Chọn «Dockerfile»
3. Điền đường dẫn Dockerfile: `docker/Dockerfile`
4. Bấm «Lưu»

### 2.3 Khởi động dịch vụ

1. Chờ build image hoàn tất
2. Bấm «Khởi động dịch vụ»
3. Sau khi dịch vụ khởi động, bạn có thể lấy địa chỉ truy cập ở tab «Truy cập»

### 2.4 Build frontend và tài nguyên tĩnh

FastAPI sẽ tự động phục vụ tài nguyên frontend trong thư mục `static/`. Vị trí đầu ra khi đóng gói frontend do
`apps/dsa-web/vite.config.ts` quyết định, mặc định xuất ra `static/` ở thư mục gốc dự án.

Dockerfile đã dùng build nhiều giai đoạn (multi-stage), frontend sẽ được đóng gói tự động khi build image.
Nếu cần ghi đè tài nguyên tĩnh mặc định, có thể build thủ công trên máy chủ host rồi mount vào `/app/static` trong container.

### 2.5 Khuyến nghị cấu hình tài nguyên

Dịch vụ Zeabur nên bắt đầu từ `1G` bộ nhớ; `512M` chỉ phù hợp với Web/API nhẹ, một mã cổ phiếu, kịch bản tải đồng thời thấp, và nên đặt `MAX_WORKERS=1`.

- Tối thiểu có thể thử: `512M`, không chạy đồng thời nhiều tác vụ nặng.
- Khuyến nghị: `1G`, phù hợp phân tích thông thường với một dịch vụ.
- Tải cao: `2G+`, phù hợp khi chạy đồng thời Web/API cùng phân tích định kỳ, nhiều mã cổ phiếu, tổng kết thị trường, mở rộng tin tức hoặc báo cáo dạng ảnh.

Nếu chỉ có thể dùng `512M`, hãy tránh triển khai đồng thời tổ hợp nhiều dịch vụ tương đương `server + analyzer`, và tắt các tính năng không cần thiết như tổng kết thị trường, mở rộng tin tức và báo cáo dạng ảnh.

## 3. Cấu hình lệnh khởi động

### 3.1 Các chế độ khởi động được hỗ trợ

Hệ thống hỗ trợ nhiều chế độ khởi động, bạn có thể cấu hình lệnh khởi động khác nhau tùy nhu cầu:

| Chế độ | Lệnh khởi động | Mô tả |
|------|----------|------|
| Chế độ tác vụ định kỳ (mặc định) | `python main.py --schedule` | Thực hiện phân tích cổ phiếu theo lịch |
| Chế độ FastAPI | `python main.py --serve` | Khởi động FastAPI và thực hiện phân tích |
| Chế độ chỉ FastAPI | `python main.py --serve-only` | Chỉ khởi động FastAPI, không thực hiện phân tích |
| Chỉ tổng kết thị trường | `python main.py --market-review` | Chỉ thực hiện phân tích tổng kết thị trường |

### 3.2 Cấu hình lệnh khởi động

1. Trong Zeabur Console, vào trang dịch vụ
2. Bấm «Cài đặt»
3. Tìm mục cấu hình «Lệnh khởi động»
4. Nhập lệnh khởi động bạn cần, ví dụ:
    - Khởi động FastAPI: `python main.py --serve`
    - Chỉ khởi động FastAPI: `python main.py --serve-only --host 0.0.0.0 --port 8000`
    - Khởi động tác vụ định kỳ: `python main.py --schedule`
5. Bấm «Lưu»
6. Khởi động lại dịch vụ

## 4. Triển khai bot Discord

### 4.1 Công tác chuẩn bị

1. Tạo ứng dụng và bot Discord
   - Truy cập [Discord Developer Portal](https://discord.com/developers/applications)
   - Bấm «New Application» để tạo ứng dụng mới
   - Ở tab «Bot», bấm «Add Bot» để tạo bot
   - Sao chép Token của bot

2. Cấu hình quyền cho bot
   - Ở tab «Bot», cuộn xuống «Privileged Gateway Intents»
   - Bật «Server Members Intent» và «Message Content Intent»
   - Trong «OAuth2» → «URL Generator», chọn phạm vi «bot»
   - Chọn các quyền cần thiết (như «Send Messages», «Read Messages/View Channels», v.v.)
   - Sao chép liên kết mời được tạo ra và thêm bot vào server của bạn

### 4.2 Cấu hình biến môi trường

Trong mục cấu hình «Biến môi trường» của Zeabur Console, thêm các biến sau:

| Tên biến | Mô tả | Giá trị ví dụ |
|--------|------|--------|
| `DISCORD_BOT_TOKEN` | Token của bot Discord | `MTAxMjM0NTY3ODkwMTEyMzQ1Ng.GhIjKl.MnOpQrStUvWxYz1234567890` |
| `DISCORD_MAIN_CHANNEL_ID` | ID kênh chính | `123456789012345678` |
| `DISCORD_WEBHOOK_URL` | Discord Webhook URL (tùy chọn) | `https://discord.com/api/webhooks/...` |

### 4.3 Khởi động bot

Tính năng bot mặc định được bật qua cấu hình, không cần lệnh khởi động đặc biệt. Đảm bảo file cấu hình của bạn có cấu hình liên quan đến bot, hoặc thiết lập qua biến môi trường.

## 5. Cấu hình biến môi trường

### 5.1 Biến môi trường cơ bản

| Tên biến | Mô tả | Giá trị mặc định |
|--------|------|--------|
| `PYTHONUNBUFFERED` | Bật đầu ra không đệm của Python | `1` |
| `LOG_DIR` | Thư mục log | `/app/logs` |
| `DATABASE_PATH` | Đường dẫn cơ sở dữ liệu | `/app/data/stock_analysis.db` |

### 5.2 Cấu hình dịch vụ API

| Tên biến | Mô tả | Giá trị mặc định |
|--------|------|--------|
| `API_HOST` | Địa chỉ lắng nghe của dịch vụ API | `0.0.0.0` |
| `API_PORT` | Cổng dịch vụ API | `8000` |

> Các biến môi trường cũ `WEBUI_HOST`/`WEBUI_PORT`/`WEBUI_ENABLED` vẫn tương thích và sẽ được tự động chuyển tiếp sang dịch vụ API.

### 5.3 Cấu hình liên quan đến phân tích

| Tên biến | Mô tả |
|--------|------|
| `ANSPIRE_API_KEYS` | API key của Anspire Open (dùng chung cho LLM và tìm kiếm, khuyến nghị) |
| `AIHUBMIX_KEY` | API key của AIHubMix (một Key dùng nhiều mô hình, khuyến nghị) |
| `GEMINI_API_KEY` | API key của Gemini |
| `OPENAI_API_KEY` | API key tương thích OpenAI |
| `SERPAPI_API_KEYS` | Key của SerpAPI (khuyến nghị) |
| `TAVILY_API_KEYS` | API key của Tavily (phân tách bằng dấu phẩy) |
| `BRAVE_API_KEYS` | API key của Brave Search (phân tách bằng dấu phẩy) |
| `SEARXNG_BASE_URLS` | Địa chỉ instance SearXNG (phân tách bằng dấu phẩy, fallback không giới hạn hạn mức, cần bật format: json trong settings.yml); khi để trống, chỉ dùng `searx.space` sau khi bật rõ ràng tính năng phát hiện instance công khai |
| `SEARXNG_PUBLIC_INSTANCES_ENABLED` | Có tự động lấy instance công khai từ `searx.space` khi `SEARXNG_BASE_URLS` trống hay không (mặc định `false`) |

### 5.4 Cách cấu hình

Trong Zeabur Console:

1. Vào trang dịch vụ
2. Bấm «Biến môi trường»
3. Bấm «Thêm biến môi trường»
4. Nhập tên biến và giá trị
5. Bấm «Lưu»
6. Khởi động lại dịch vụ

## 6. Cấu hình mount

### 6.1 Các thư mục mount được hỗ trợ

| Thư mục | Mô tả |
|------|------|
| `/app/data` | Cơ sở dữ liệu và file dữ liệu |
| `/app/logs` | File log |
| `/app/reports` | Báo cáo phân tích |

### 6.2 Cấu hình mount

1. Trong Zeabur Console, vào trang dịch vụ
2. Bấm «Lưu trữ»
3. Bấm «Thêm volume lưu trữ»
4. Chọn «Lưu trữ bền vững»
5. Cấu hình đường dẫn mount:
   - Đường dẫn volume: `/app/data`
   - Đường dẫn trong container: `/app/data`
6. Bấm «Lưu»
7. Lặp lại các bước trên cho các thư mục khác cần mount

### 6.3 Lưu ý

- Sau khi mount, dữ liệu sẽ được lưu bền vững, không bị mất khi container khởi động lại
- Nên mount ít nhất thư mục `/app/data` để lưu cơ sở dữ liệu

## 7. Kiểm tra sức khỏe

Hệ thống có sẵn cơ chế kiểm tra sức khỏe (health check), mặc định kiểm tra:

- Chế độ WebUI: kiểm tra endpoint `http://localhost:8000/health`
- Chế độ FastAPI: kiểm tra endpoint `http://localhost:8000/api/health`
- Chế độ không phải dịch vụ: luôn trả về trạng thái khỏe mạnh

Cấu hình kiểm tra sức khỏe như sau:

```dockerfile
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || curl -f http://localhost:8000/health \
    || python -c "import sys; sys.exit(0)"
```

## 8. Câu hỏi thường gặp

### 8.1 Không truy cập được dịch vụ API

- Kiểm tra lệnh khởi động có chứa tham số `--serve` hoặc `--serve-only` không
- Kiểm tra tab «Truy cập» đã cấu hình tên miền chưa
- Kiểm tra cài đặt tường lửa

### 8.2 Bot không phản hồi

- Kiểm tra Token của bot Discord có đúng không
- Kiểm tra bot đã được thêm vào server chưa
- Kiểm tra bot có đủ quyền không
- Kiểm tra file log xem có thông báo lỗi không

### 8.3 Tác vụ phân tích không chạy

- Kiểm tra cấu hình tác vụ định kỳ có đúng không
- Kiểm tra API key có hợp lệ không
- Kiểm tra file log xem có thông báo lỗi không

### 8.4 Mất dữ liệu

- Đảm bảo đã mount thư mục `/app/data`
- Kiểm tra cấu hình volume lưu trữ có đúng không

## 9. Cấu hình nâng cao

### 9.1 Triển khai nhiều instance

Bạn có thể triển khai nhiều instance trên Zeabur cho các chức năng khác nhau:

1. Một instance cho dịch vụ API (`python main.py --serve-only`)
2. Một instance cho tác vụ định kỳ (`python main.py --schedule`)
3. Một instance cho bot (`python main.py --discord-bot`)

Đảm bảo chúng dùng chung một volume lưu trữ `/app/data` để chia sẻ cơ sở dữ liệu.

### 9.2 Tên miền tùy chỉnh

Ở tab «Truy cập» trong Zeabur Console, bạn có thể:

1. Dùng tên miền được tạo tự động
2. Gắn tên miền tùy chỉnh
3. Cấu hình HTTPS

## 10. Cập nhật triển khai

### 10.1 Cập nhật tự động

Khi bạn push mã mới lên repository:

1. GitHub Actions sẽ tự động build image mới
2. Zeabur sẽ phát hiện image mới
3. Bạn có thể chọn «Triển khai tự động» hoặc kích hoạt triển khai thủ công

### 10.2 Cập nhật thủ công

1. Trong Zeabur Console, vào trang dịch vụ
2. Bấm «Lịch sử triển khai»
3. Chọn «Triển khai lại»
4. Hoặc bấm «Cập nhật image»

## 11. Giám sát và log

### 11.1 Xem log

Trong Zeabur Console, vào trang dịch vụ, bấm tab «Log» để xem log thời gian thực và log lịch sử.

### 11.2 Chỉ số giám sát

Zeabur cung cấp các chỉ số giám sát cơ bản:

- Mức sử dụng CPU
- Mức sử dụng bộ nhớ
- Lưu lượng mạng
- Mức sử dụng ổ đĩa

Xem chỉ số chi tiết ở tab «Giám sát».

## 12. Xử lý sự cố

### 12.1 Xem log chi tiết

```bash
# Vào container
zeabur exec <tên-dịch-vụ> bash

# Xem file log
cat /app/logs/stock_analysis_20260125.log
```

### 12.2 Kiểm tra cấu hình

```bash
# Vào container
zeabur exec <tên-dịch-vụ> bash

# Kiểm tra biến môi trường
printenv | grep -i discord
printenv | grep -i webui
```

### 12.3 Kiểm tra kết nối

```bash
# Kiểm tra kết nối mạng
zeabur exec <tên-dịch-vụ> curl -I https://api.discord.com

# Kiểm tra kết nối API
zeabur exec <tên-dịch-vụ> python -c "import requests; print(requests.get('https://api.discord.com').status_code)"
```

## 13. Thực hành tốt nhất

1. **Dùng lưu trữ bền vững**: luôn mount thư mục `/app/data` để lưu cơ sở dữ liệu
2. **Cấu hình kiểm tra sức khỏe hợp lý**: điều chỉnh tham số kiểm tra sức khỏe theo tình hình thực tế
3. **Dùng biến môi trường để quản lý thông tin nhạy cảm**: không hardcode API key vào mã nguồn
4. **Sao lưu dữ liệu định kỳ**: định kỳ tải nội dung thư mục `/app/data` về để sao lưu
5. **Dùng chế độ khởi động phù hợp**: chọn lệnh khởi động phù hợp theo nhu cầu
6. **Giám sát trạng thái dịch vụ**: định kỳ kiểm tra trạng thái và log của dịch vụ
7. **Cấu hình bộ nhớ theo tải**: phân tích đầy đủ khuyến nghị bắt đầu từ `1G`; môi trường cấu hình thấp `512M` nên đặt `MAX_WORKERS=1`, kịch bản tải cao dùng `2G+`

## 14. Liên hệ

Nếu có vấn đề, vui lòng liên hệ người bảo trì dự án hoặc đặt câu hỏi trên GitHub Issues.
