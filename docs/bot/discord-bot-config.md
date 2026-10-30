# Cấu hình bot Discord

## Bot Discord
Để bot Discord nhận được tin nhắn, bạn cần tạo ứng dụng bot trên Discord Developer Portal
https://discord.com/developers/applications

Bot Discord hỗ trợ hai cách gửi tin nhắn:
1. **Chế độ Webhook**: cấu hình đơn giản, quyền hạn thấp, phù hợp với trường hợp chỉ cần gửi tin nhắn
2. **Chế độ Bot API**: quyền hạn cao, hỗ trợ nhận lệnh, cần cấu hình Bot Token và ID kênh

## Tạo bot Discord

### 1. Đăng nhập Discord Developer Portal
Truy cập https://discord.com/developers/applications và đăng nhập bằng tài khoản Discord của bạn

### 2. Tạo ứng dụng
Nhấn nút "New Application", nhập tên ứng dụng (ví dụ: VN Stock Analysis Bot), rồi nhấn "Create"

### 3. Cấu hình bot
Nhấn "Bot" ở thanh điều hướng bên trái, rồi nhấn nút "Add Bot" và xác nhận thêm

### 4. Lấy Bot Token
Trên trang Bot, nhấn nút "Reset Token", rồi sao chép Token vừa được tạo (đây là `DISCORD_BOT_TOKEN` của bạn)

### 5. Cấu hình quyền
Trong phần "Privileged Gateway Intents" của trang Bot, bật các tuỳ chọn sau:
- Presence Intent
- Server Members Intent
- Message Content Intent

### 6. Thêm vào máy chủ
1. Nhấn "OAuth2" > "URL Generator" ở thanh điều hướng bên trái
2. Trong "Scopes", chọn:
   - `bot`
   - `applications.commands`
3. Trong "Bot Permissions", chọn:
   - Send Messages
   - Embed Links
   - Attach Files
   - Read Message History
   - Use Slash Commands
4. Sao chép URL được tạo, mở trong trình duyệt và chọn máy chủ muốn thêm bot vào

### 7. Lấy ID kênh
1. Trong ứng dụng Discord, bật chế độ nhà phát triển: Cài đặt > Nâng cao > Chế độ nhà phát triển
2. Nhấp chuột phải vào kênh mà bạn muốn bot gửi tin nhắn, chọn "Copy ID" (đây là `DISCORD_MAIN_CHANNEL_ID` của bạn)

## Cấu hình biến môi trường

Thêm cấu hình sau vào file `.env` của bạn:

```env
# Cấu hình bot Discord
DISCORD_BOT_TOKEN=your-discord-bot-token
DISCORD_MAIN_CHANNEL_ID=your-channel-id
DISCORD_WEBHOOK_URL=your-webhook-url (tuỳ chọn)
DISCORD_INTERACTIONS_PUBLIC_KEY=your-public-key (chỉ cần khi nhận callback Interaction/Webhook chiều vào)
DISCORD_BOT_STATUS=VN Stock Analysis | /help
```

Nếu bạn đã cấu hình callback chiều vào Discord Interaction / Webhook, nhất định phải sao chép khoá công khai ở `General Information -> Public Key` trong Discord Developer Portal và điền vào `DISCORD_INTERACTIONS_PUBLIC_KEY`; hệ thống sẽ dùng khoá công khai này để xác minh chữ ký Ed25519 của mỗi request chiều vào, xác minh chữ ký thất bại thì request bị từ chối ngay.

## Cấu hình chế độ Webhook (tuỳ chọn)

Nếu bạn chỉ muốn gửi tin nhắn bằng chế độ Webhook mà không cần Bot Token, có thể cấu hình theo các bước sau:

1. Nhấp chuột phải vào kênh, chọn "Chỉnh sửa kênh"
2. Nhấn "Tích hợp" > "Webhooks" > "Webhook mới"
3. Cấu hình tên và ảnh đại diện cho Webhook
4. Sao chép Webhook URL (đây là `DISCORD_WEBHOOK_URL` của bạn)

## Các lệnh được hỗ trợ

Bot Discord hỗ trợ các lệnh Slash sau:

1. `/analyze <target> [full_report]` - Phân tích cổ phiếu, chỉ số đã đăng ký hoặc tên cổ phiếu được chỉ định
   - `target`: đối tượng phân tích, có thể là mã cổ phiếu Việt Nam (như `HPG`, `FPT.VN`) hoặc chỉ số (như `VNINDEX`, `VN30`)
   - `full_report`: tuỳ chọn, có tạo báo cáo đầy đủ hay không (bao gồm thị trường chung)

2. `/market_review` - Lấy báo cáo tổng kết thị trường

3. `/help` - Xem thông tin trợ giúp

> Giới hạn: `/analyze` hỗ trợ đầu vào là chỉ số đã đăng ký và tên cổ phiếu (tên cổ phiếu dùng lại bộ phân giải tên sẵn có rồi gửi legacy code); `/ask` và `/batch` tạm thời chưa hỗ trợ đầu vào là chỉ số.

## Kiểm thử bot

1. Đảm bảo bot đã được thêm thành công vào máy chủ của bạn
2. Gõ `/help` trong kênh, bot sẽ trả về thông tin trợ giúp
3. Gõ `/analyze HPG` để kiểm thử chức năng phân tích cổ phiếu (chỉ số như `/analyze VNINDEX` cũng dùng được)
4. Gõ `/market_review` để kiểm thử chức năng tổng kết thị trường

## Lưu ý

1. Đảm bảo bot có đủ quyền gửi tin nhắn và dùng lệnh Slash trong kênh
2. Định kỳ thay mới Bot Token để đảm bảo an toàn
3. Không chia sẻ Bot Token của bạn cho bất kỳ ai
4. Nếu bot không phản hồi, hãy kiểm tra:
   - Bot Token có đúng không
   - ID kênh có đúng không
   - Bot có đang trực tuyến không
   - Bot có quyền gửi tin nhắn không

## Xử lý sự cố

- **Bot không phản hồi lệnh**: kiểm tra Bot Token và ID kênh có đúng không, đảm bảo bot đã được thêm vào máy chủ
- **Lệnh Slash không hiển thị**: chờ một lúc (Discord cần đồng bộ lệnh), hoặc thêm lại bot
- **Gửi tin nhắn thất bại**: kiểm tra quyền của kênh, đảm bảo bot có quyền gửi tin nhắn

## Liên kết liên quan

- [Discord Developer Portal](https://discord.com/developers/applications)
- [Discord Bot Documentation](https://discordpy.readthedocs.io/en/stable/)
- [Discord Slash Commands](https://discord.com/developers/docs/interactions/application-commands)
