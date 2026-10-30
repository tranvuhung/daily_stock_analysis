# Hướng dẫn cài đặt và cấu hình client cho người mới

Tài liệu này dành cho người dùng không biết lập trình, chỉ muốn tải client về và dùng ngay. Mục tiêu rất đơn giản: tải client, điền một khóa dịch vụ mô hình (Key), điền mã cổ phiếu, rồi tạo báo cáo phân tích đầu tiên.

> Dự án này tạo ra báo cáo phân tích hỗ trợ, không cấu thành khuyến nghị đầu tư. Khi giao dịch thật, hãy tự đánh giá rủi ro.

## Chuẩn bị trước

1. Máy tính Windows hoặc macOS.
2. Một khóa dịch vụ mô hình (Key), khuyến nghị chọn một trong các lựa chọn dưới đây:
   - [Anspire Open](https://open.anspire.cn/?share_code=QFBC0FYC): hỗ trợ các mô hình phổ biến trên thế giới, một Key có thể dùng đồng thời cho mô hình và tìm kiếm tin tức, cấu hình lần đầu đỡ tốn công nhất.
   - [AIHubMix](https://inferera.com/?aff=CfMq): hỗ trợ các mô hình phổ biến trên thế giới, phù hợp với người muốn chuyển đổi nhiều mô hình trên cùng một nền tảng.
3. Mã cổ phiếu Việt Nam muốn phân tích, ví dụ `HPG,FPT,VCB`.

## 1. Tải client

Mở trang phát hành:

<https://github.com/ZhuLinsen/daily_stock_analysis/releases/latest>

Tải trong mục `Assets` (tệp đính kèm) ở phía dưới trang:

| Máy tính | Tải tệp nào |
| --- | --- |
| Windows | `daily-stock-analysis-windows-installer-<phiên-bản>.exe` |
| Windows không muốn cài đặt | `daily-stock-analysis-windows-noinstall-<phiên-bản>.zip` |
| macOS chip Apple | `daily-stock-analysis-macos-arm64-<phiên-bản>.dmg` |
| macOS chip Intel | `daily-stock-analysis-macos-x64-<phiên-bản>.dmg` |

Không cần tải `latest.yml`, `*.blockmap`, chúng không phải là gói cài đặt client.

Không biết máy Mac dùng chip gì: nhấn biểu tượng Apple ở góc trên bên trái -> Giới thiệu về máy Mac này (About This Mac), nếu thấy M1/M2/M3/M4 thì chọn `arm64`, nếu thấy Intel thì chọn `x64`.

## 2. Cài đặt và mở

- Gói cài đặt Windows: nhấp đúp `.exe`, cài theo hướng dẫn, thư mục cài đặt để mặc định là được.
- Gói không cần cài đặt cho Windows: giải nén `.zip`, nhấp đúp `Daily Stock Analysis.exe`.
- macOS: nhấp đúp `.dmg`, kéo ứng dụng vào `Applications`. DMG hiện tại chưa được ký và công chứng (notarize) bằng Apple Developer, Gatekeeper vẫn có thể chặn khởi động; chỉ thử cho phép mở trong "Quyền riêng tư & Bảo mật" (Privacy & Security) đối với tệp đính kèm chính thức trên GitHub Releases, giới hạn đầy đủ và cách xử lý xem `docs/desktop-package.md`.

Người dùng macOS nên xuất một bản sao lưu cấu hình trong phần cài đặt của client trước khi nâng cấp.

## 3. Cấu hình mô hình AI

Mở client, vào:

`Cài đặt hệ thống -> Mô hình AI`

Chỉ cần chọn một trong các phương án dưới đây.

> Quan trọng: mỗi lần sửa xong cài đặt đều phải nhấn nút lưu trên trang; sau khi thấy thông báo lưu thành công mới chuyển trang hoặc quay về trang chủ.

### Phương án A: Anspire Open

1. Mở [Anspire Open](https://open.anspire.cn/?share_code=QFBC0FYC), đăng ký / đăng nhập rồi tạo API Key.
2. Quay lại client, trong phần thêm nhanh kênh chọn `Anspire Open`.
3. Dán API Key.
4. Tên mô hình chọn mô hình đã kích hoạt trong bảng điều khiển; nếu không chắc thì chọn mô hình được bảng điều khiển khuyến nghị hoặc mô hình nhẹ trước.
5. Nhấn lưu; sau khi thấy lưu thành công thì nhấn kiểm tra kết nối.

### Phương án B: AIHubMix

1. Mở [AIHubMix](https://inferera.com/?aff=CfMq), đăng ký / đăng nhập rồi tạo API Key.
2. Quay lại client, trong phần thêm nhanh kênh chọn `AIHubmix (aggregator)`.
3. Dán API Key.
4. Tên mô hình chọn mô hình đã kích hoạt trong bảng điều khiển; nếu không chắc thì chọn mô hình được bảng điều khiển khuyến nghị trước.
5. Nhấn lưu; sau khi thấy lưu thành công thì nhấn kiểm tra kết nối.

Thấy kiểm tra thành công thì tiếp tục bước tiếp theo.

## 4. Điền danh sách cổ phiếu theo dõi

Vào:

`Cài đặt hệ thống -> Cài đặt cơ bản`

Tìm `Stock List` (danh sách cổ phiếu theo dõi), điền:

`HPG,FPT,VCB`

Nhiều cổ phiếu ngăn cách bằng dấu phẩy kiểu Anh. Chỉ hỗ trợ thị trường Việt Nam (HOSE / HNX / UPCoM), các cách viết thường gặp:

- Cổ phiếu: `HPG`, `FPT`, `VCB`, `VNM` (cũng có thể viết `HPG.VN`)
- ETF / chứng chỉ quỹ: `FUEVN100`, `E1VFVN30`
- Chỉ số: `VNINDEX`, `VN30`

Điền xong nhấn lưu, thấy lưu thành công rồi mới quay về trang chủ.

## 5. Nên cấu hình nguồn tin tức

Nguồn tin tức không bắt buộc nhưng nên cấu hình. Nó ảnh hưởng đến tin tức gần đây, công bố thông tin, yếu tố sự kiện, chủ đề nóng và cảnh báo rủi ro.

Vào:

`Cài đặt hệ thống -> Nguồn dữ liệu`

Chọn theo dịch vụ mô hình bạn dùng:

1. Dùng Anspire Open: tìm `Anspire API Keys`, điền cùng một Anspire Key, lưu thành công là xong.
2. Dùng AIHubMix: nên đăng ký thêm Key của [SerpAPI](https://serpapi.com/github-daily-stock-analysis) hoặc [Tavily](https://tavily.com/), điền vào `SerpAPI API Keys` hoặc `Tavily API Keys`, lưu thành công là xong.

Nếu muốn dùng thử trước cũng có thể bỏ qua nguồn tin tức, client vẫn tạo được phân tích cơ bản.

## 6. Bắt đầu phân tích

Quay về trang chủ:

1. Nhập mã cổ phiếu, ví dụ `HPG`.
2. Nhấn phân tích.
3. Chờ tác vụ chuyển từ đang xếp hàng, đang phân tích sang phân tích hoàn tất.
4. Xem báo cáo trong lịch sử.

## Câu hỏi thường gặp

### Trang tải về có nhiều tệp, nên tải tệp nào?

Người dùng Windows thông thường tải gói cài đặt `.exe`. Không tải `latest.yml` hoặc `*.blockmap`.

### Đã điền API Key mà vẫn không dùng được?

Kiểm tra các mục sau:

1. Key đã được sao chép đầy đủ chưa, có khoảng trắng thừa không.
2. Tài khoản nền tảng còn số dư hoặc hạn mức không.
3. Mô hình hiện tại đã được kích hoạt chưa.
4. Kiểm tra kết nối có báo mô hình không tồn tại, không đủ quyền hoặc không đủ số dư không.

### Cấu hình bị rối thì làm sao?

Xuất bản sao lưu cấu hình trong phần cài đặt của client. Khi có sự cố, có thể nhập lại bản sao lưu trước đó, hoặc chỉ giữ lại ba mục sau rồi cấu hình lại: mô hình AI, danh sách cổ phiếu theo dõi, nguồn tin tức.
