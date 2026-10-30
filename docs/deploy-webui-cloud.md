# Hướng dẫn truy cập giao diện Web trên máy chủ cloud

Nếu bạn đã triển khai dự án lên máy chủ cloud nhưng không biết phải nhập địa chỉ gì trên trình duyệt để mở giao diện quản trị Web, hướng dẫn này dành cho bạn.

> Thực ra chỉ có hai bước: cho dịch vụ lắng nghe từ mạng ngoài, rồi nhập địa chỉ trên trình duyệt.

---

## Mục lục

- [Cách 1: Triển khai trực tiếp (pip + python)](#cách-1-triển-khai-trực-tiếp-pip--python)
- [Cách 2: Docker Compose](#cách-2-docker-compose)
- [Cách mở giao diện trên trình duyệt](#cách-mở-giao-diện-trên-trình-duyệt)
- [Cách xác nhận Docker đã được dựng lại thành công](#cách-xác-nhận-docker-đã-được-dựng-lại-thành-công)
- [Không truy cập được? Kiểm tra mấy mục này trước](#không-truy-cập-được-kiểm-tra-mấy-mục-này-trước)
- [Tuỳ chọn: Reverse proxy Nginx (gắn tên miền / cổng 80)](#tuỳ-chọn-reverse-proxy-nginx-gắn-tên-miền--cổng-80)
- [Khuyến nghị bảo mật](#khuyến-nghị-bảo-mật)

---

## Cách 1: Triển khai trực tiếp (pip + python)

### Bước 1: Sửa địa chỉ lắng nghe trong .env

Mở `.env` bằng trình soạn thảo (ở thư mục gốc dự án, tức thư mục chứa `main.py`), tìm dòng này:

```env
WEBUI_HOST=127.0.0.1
```

Đổi `127.0.0.1` thành `0.0.0.0`:

```env
WEBUI_HOST=0.0.0.0
```

> `127.0.0.1` nghĩa là chỉ máy này truy cập được, `0.0.0.0` nghĩa là cho phép truy cập từ bất kỳ nguồn nào. Máy chủ cloud cần đổi `WEBUI_HOST` trong `.env` thành `0.0.0.0`, hoặc truyền tường minh `--host 0.0.0.0` trong lệnh khởi động, thì mới mở được giao diện từ mạng ngoài.

### Bước 2: Khởi động dịch vụ

Chạy tại thư mục gốc dự án:

```bash
# Chỉ khởi động giao diện Web (không tự động chạy phân tích)
python main.py --webui-only

# Hoặc: khởi động giao diện Web (chạy phân tích một lần khi khởi động; cần phân tích định kỳ hằng ngày thì thêm --schedule hoặc đặt SCHEDULE_ENABLED=true)
python main.py --webui
```

Khởi động thành công, terminal sẽ in ra nội dung tương tự:

```
Dịch vụ FastAPI đã khởi động: http://0.0.0.0:8000
```

Nếu muốn dịch vụ tiếp tục chạy sau khi thoát terminal, có thể dùng `nohup`:

```bash
nohup python main.py --webui-only > /dev/null 2>&1 &
```

> File log được chương trình tự động ghi vào thư mục `logs/`, xem bằng `tail -f logs/stock_analysis_*.log`.

### Đổi cổng (tuỳ chọn)

Cổng mặc định là 8000. Nếu muốn dùng cổng khác, đặt trong `.env`:

```env
WEBUI_PORT=8888
```

Sau đó khởi động lại dịch vụ.

---

## Cách 2: Docker Compose

### Bước 1: Xác nhận đã có cấu hình .env

`docker/docker-compose.yml` của dự án đã tự động đặt `WEBUI_HOST=0.0.0.0` bên trong container, bạn không cần sửa địa chỉ lắng nghe trong `.env` nữa, Docker sẽ tự xử lý.

`env_file: ../.env` trong Docker Compose chỉ inject `.env` vào container dưới dạng **biến môi trường khởi động**, không tạo `/app/.env` trong container, cũng không làm cho WebUI ghi ngược vào `.env` của máy chủ khi lưu cấu hình. WebUI bản mới sẽ hiển thị biến môi trường cùng tên được inject lúc khởi động làm giá trị dự phòng khi file `.env` đang hoạt động thiếu một số key, vì vậy trên trang có thể thấy cấu hình được inject khi Docker khởi động; nhưng "Xuất .env" vẫn chỉ xuất nội dung của file cấu hình đang hoạt động.

Nếu muốn cấu hình đã lưu trong WebUI tiếp tục được giữ sau khi xoá, dựng lại hoặc nâng cấp container, hãy đặt file cấu hình đang hoạt động vào volume dữ liệu đã được mount, ví dụ thêm vào `environment` của Compose:

```yaml
- ENV_FILE=/app/data/runtime.env
```

Đồng thời giữ mount `../data:/app/data`. Lưu ý: nếu `../.env` lúc khởi động, `docker run -e` hoặc `environment:` của Compose vẫn còn giữ giá trị cũ cùng tên, sau khi khởi động lại container các biến môi trường khởi động này vẫn có thể ghi đè giá trị đã lưu trong file runtime; để giá trị lưu từ WebUI nắm quyền, hãy cập nhật hoặc gỡ đồng thời cấu hình cùng tên trong môi trường khởi động.

### Bước 2: Khởi động dịch vụ

Chạy tại thư mục gốc dự án:

```bash
# Khởi động đồng thời phân tích định kỳ + giao diện Web (khuyến nghị)
docker-compose -f ./docker/docker-compose.yml up -d

# Hoặc chỉ khởi động dịch vụ giao diện Web
docker-compose -f ./docker/docker-compose.yml up -d server
```

Sau khi khởi động, xem trạng thái:

```bash
docker-compose -f ./docker/docker-compose.yml ps
```

Thấy trạng thái dịch vụ `server` là `running` nghĩa là giao diện Web đã chạy.

### Đổi cổng (tuỳ chọn)

Cổng mặc định là 8000. Nếu muốn dùng cổng khác, đặt trong `.env`:

```env
API_PORT=8888
```

Sau đó khởi động lại container:

```bash
docker-compose -f ./docker/docker-compose.yml down
docker-compose -f ./docker/docker-compose.yml up -d
```

---

## Cách mở giao diện trên trình duyệt

Sau khi dịch vụ khởi động, nhập vào thanh địa chỉ trình duyệt:

```
http://IP-công-khai-của-máy-chủ:8000
```

Ví dụ, nếu IP máy chủ của bạn là `1.2.3.4`, hãy nhập:

```
http://1.2.3.4:8000
```

Nếu tên miền của bạn đã trỏ về máy chủ này, cũng có thể truy cập trực tiếp bằng tên miền:

```
http://your-domain.com:8000
```

> **Tra IP công khai ở đâu?** Đăng nhập console máy chủ cloud của bạn (Alibaba Cloud/Tencent Cloud/AWS, v.v.), trong danh sách instance có thể thấy «IP công khai» hoặc «IP đàn hồi» (Elastic IP).

---

## Cách xác nhận Docker đã được dựng lại thành công

Trước tiên cần phân biệt hai việc:

1. **Phiên bản phát hành của Docker image**: xem image tag bạn dùng khi triển khai, ví dụ `ghcr.io/zhulinsen/daily_stock_analysis:v3.12.0`. Việc phát hành Docker của repo do `.github/workflows/docker-publish.yml` kích hoạt theo Git tag `v*.*.*`, vì vậy phiên bản Docker nên căn cứ vào image tag / GitHub Releases.
2. **Bản build frontend mà trang hiện tại đang tải**: xem thẻ thông tin phiên bản trong trang "Cài đặt hệ thống" của WebUI, dùng để xác nhận tài nguyên tĩnh mà trình duyệt nhận được đã được cập nhật chưa.

Nói cách khác, **thông tin phiên bản trong "Cài đặt hệ thống" phù hợp hơn để đánh giá frontend đã được build lại thành công chưa, không đồng nghĩa với phiên bản phát hành của Docker image**.

WebUI hiện hiển thị thẻ "Thông tin phiên bản" chỉ đọc trong trang "Cài đặt hệ thống", gồm:

- `Phiên bản WebUI`
- `Revision`
- `Thời điểm dựng`

Bản phát hành Docker / Desktop chính thức sẽ inject release tag làm `Phiên bản WebUI`, và hiển thị commit tương ứng
làm `Revision`. Khi build trực tiếp từ Git clone, WebUI sẽ dùng `git describe` và commit
hiện tại; nếu môi trường build không có cả thông tin phát hành lẫn metadata Git, phiên bản sẽ hiển thị rõ là
`development`, không còn lấy thời điểm build giả làm phiên bản phát hành nữa.

Sau khi chạy lại `docker-compose -f ./docker/docker-compose.yml up -d --build`, hoặc chạy lại riêng `npm run build` cho frontend, có thể làm mới trình duyệt và vào "Cài đặt hệ thống" để xác nhận "Revision" và "Thời điểm dựng" đã thay đổi chưa; hai mục này cùng nhau xác nhận tài nguyên tĩnh trình duyệt đang tải đến từ lần code và build nào.

Nếu bạn muốn xác nhận "rốt cuộc mình đang triển khai phiên bản chính thức nào", hãy ưu tiên các cách sau:

```yaml
# Cách 1: xem image tag trong docker-compose / script triển khai
image: ghcr.io/zhulinsen/daily_stock_analysis:v3.12.0
```

```bash
# Cách 2: xem lại lệnh pull của bạn
docker pull ghcr.io/zhulinsen/daily_stock_analysis:v3.12.0
```

Nếu bạn luôn dùng `latest`, nên đổi sang tag phiên bản tường minh; nếu không sẽ rất khó chỉ dựa vào thông tin trên trang trong container để biết mình có đang cập nhật lặp lại lên cùng một phiên bản hay không.

Khi xác nhận luồng đóng gói frontend cục bộ, nên chạy các lệnh sau làm vòng kiểm chứng tối thiểu:

```bash
cd apps/dsa-web
npm ci
npm run lint
npm run build
```

Trong đó sau khi `build` thành công, các tài nguyên `index.html`/JS/CSS sinh ra dưới `static` sẽ chứa phiên bản,
commit, thời điểm build của lần này, và sinh ra `build-info.json`. Khi khởi động sẽ so sánh bản tóm tắt mã nguồn trong file đó,
vì vậy kể cả khi `rsync -a` giữ lại timestamp cũ, vẫn nhận ra được mã nguồn và sản phẩm tĩnh không khớp để build lại.
Sau khi làm mới, sẽ thấy thay đổi trong thẻ "Thông tin phiên bản".

---

## Không truy cập được? Kiểm tra mấy mục này trước

### 1. Security group / tường lửa chưa mở cổng

Đây là nguyên nhân phổ biến nhất. Máy chủ cloud mặc định chỉ mở cổng 22 (SSH), cần tự mở cổng 8000 (hoặc cổng bạn đã đổi).

**Cách thao tác** (lấy Alibaba Cloud làm ví dụ):
1. Đăng nhập console Alibaba Cloud → máy chủ cloud ECS → tìm instance của bạn
2. Nhấn «Security group» → «Cấu hình quy tắc» → «Thêm quy tắc security group»
3. Hướng chọn «Inbound», phạm vi cổng điền `8000/8000`, đối tượng cấp quyền điền `0.0.0.0/0`, nhấn «Xác nhận»

Tencent Cloud, AWS và các nhà cung cấp cloud khác thao tác tương tự, tìm «Security group» hoặc «Quy tắc tường lửa», thêm một quy tắc inbound cho phép cổng TCP 8000 là được.

### 2. Tường lửa hệ thống của máy chủ đã chặn

Nếu hệ thống của bạn bật `ufw` hoặc `firewalld`, cũng cần mở cổng:

```bash
# Ubuntu / Debian（ufw）
sudo ufw allow 8000

# CentOS / RHEL（firewalld）
sudo firewall-cmd --permanent --add-port=8000/tcp
sudo firewall-cmd --reload
```

### 3. Khi triển khai trực tiếp chưa sửa WEBUI_HOST trong .env

Đây là nguyên nhân phổ biến thứ hai. Mặc định trong `.env` là `WEBUI_HOST=127.0.0.1`, như vậy dịch vụ chỉ lắng nghe trên máy này, từ mạng ngoài hoàn toàn không kết nối được.

Cách sửa: mở `.env`, đổi `WEBUI_HOST=127.0.0.1` thành `WEBUI_HOST=0.0.0.0`, rồi khởi động lại dịch vụ; cũng có thể thêm tường minh `--host 0.0.0.0` vào lệnh khởi động.

> Cách Docker không cần sửa mục này, có thể bỏ qua.

### 4. Số cổng không khớp

Kiểm tra cổng trong địa chỉ truy cập có trùng với cổng đặt trong `.env` / lệnh khởi động không.

- Triển khai trực tiếp: mặc định 8000, có thể sửa qua `WEBUI_PORT=xxxx`
- Docker: mặc định 8000, có thể sửa qua `API_PORT=xxxx`

### 5. Trang mở được, nhưng phần tử UI to bất thường / bố cục lộn xộn

**Triệu chứng**: trình duyệt truy cập được cổng 8000, trang có nội dung, nhưng chữ, nút, thẻ có kích thước to bất thường, không có bố cục và phối màu bình thường.

**Nguyên nhân gốc**: `static/index.html` tồn tại nhưng thiếu tài nguyên CSS/JS (`static/assets/` rỗng hoặc không tồn tại), trình duyệt tải được khung HTML nhưng không lấy được style và script, nên lùi về render HTML trần.

Trước tiên có thể dùng công cụ dành cho nhà phát triển của trình duyệt (F12 → tab Network) kiểm tra có lỗi **404** cho `/assets/index-*.js`, `/assets/index-*.css` không. Nếu có, sửa theo cách sau:

**Người dùng Docker**:

```bash
docker-compose -f ./docker/docker-compose.yml down
docker-compose -f ./docker/docker-compose.yml build --no-cache
docker-compose -f ./docker/docker-compose.yml up -d
```

Sau khi dựng lại xong, dùng `Ctrl+Shift+R` để buộc làm mới cache trình duyệt, rồi truy cập lại trang.

**Người dùng triển khai trực tiếp**: trước tiên đảm bảo đã cài Node.js 18+ (khuyến nghị 20+), sau đó build frontend thủ công:

```bash
cd apps/dsa-web
npm ci
npm run build
cd ../..
python main.py --webui-only
```

---

## Tuỳ chọn: Reverse proxy Nginx (gắn tên miền / cổng 80)

Nếu bạn có tên miền, hoặc không muốn địa chỉ phải kèm `:8000`, có thể dùng Nginx làm reverse proxy, chuyển tiếp lưu lượng cổng 80/443 tới dịch vụ backend.

### Cài đặt Nginx

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install -y nginx

# CentOS
sudo yum install -y nginx
```

### Ví dụ file cấu hình

Tạo file mới `/etc/nginx/conf.d/stock-analyzer.conf` với nội dung như sau (đổi `your-domain.com` thành tên miền hoặc IP của bạn):

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Hỗ trợ WebSocket (trang hội thoại Agent cần)
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### Bật cấu hình và khởi động lại Nginx

```bash
sudo nginx -t            # Kiểm tra cấu hình có lỗi cú pháp không
sudo systemctl reload nginx
```

Cấu hình thành công thì truy cập trực tiếp bằng `http://your-domain.com`, không cần kèm số cổng.

> **Lưu ý sau khi dùng Nginx**:
> - Nếu bạn bật xác thực đăng nhập Web (`ADMIN_AUTH_ENABLED=true`), nên bật đồng thời `TRUST_X_FORWARDED_FOR=true` trong `.env`, nếu không hệ thống có thể không nhận diện đúng IP thật. Tuỳ chọn này áp dụng cho triển khai **một lớp reverse proxy đáng tin cậy** (Nginx → App); nếu dùng proxy nhiều cấp hoặc CDN (CDN → Nginx → App), key giới hạn tốc độ đăng nhập có thể lùi về IP của proxy biên thay vì IP thật của client, cần đánh giá theo topology thực tế.
> - Nếu cần HTTPS, có thể dùng [Certbot](https://certbot.eff.org/) để tự động xin chứng chỉ Let's Encrypt miễn phí.

---

## Khuyến nghị bảo mật

Trước khi đưa giao diện Web ra mạng công cộng, đặc biệt khuyến nghị bật bảo vệ bằng mật khẩu đăng nhập:

Đặt trong `.env`:

```env
ADMIN_AUTH_ENABLED=true
```

Sau khi khởi động lại dịch vụ, lần đầu truy cập trang web sẽ yêu cầu đặt mật khẩu ban đầu. Sau khi đặt xong, mỗi lần mở trang cài đặt đều cần nhập mật khẩu, có thể ngăn người khác xem các cấu hình nhạy cảm như API Key.

> Nếu quên mật khẩu, có thể chạy trên máy chủ: `python -m src.auth reset_password`

---

Gặp vấn đề khác? Hoan nghênh [gửi Issue](https://github.com/ZhuLinsen/daily_stock_analysis/issues).
