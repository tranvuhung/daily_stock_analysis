# Đặc tả cho đội Frontend iTrade: giao diện DSA theo khách (API `/dsa/v1`)

| | |
|---|---|
| Phiên bản tài liệu | 1.0 (03/12/2026) |
| Phiên bản API | `v1` (commit `aa66a094`, `20937604`) |
| Đối tượng đọc | Đội Frontend / App iTrade |
| Phạm vi | Phương án D2 = b: DSA chỉ cung cấp API; iTrade tự dựng giao diện trong App / Web iTrade |
| Tài liệu kỹ thuật phía DSA | `docs/tvsi-integration/backoffice-integration.md` (mục "API theo khách `/dsa/v1/*`") |
| Đặc tả máy đọc được | `GET <DSA_BASE_URL>/openapi.json`, giao diện thử `GET <DSA_BASE_URL>/docs` (nhóm "DSA khách hàng") |

> Các giá trị trong ví dụ là dữ liệu mẫu ẩn danh (`UserId` 000001, tiểu khoản 0000011 / 0000016). Không phải dữ liệu khách thật.

---

## 0. Bắt đầu nhanh với máy dev (môi trường tạm, từ 03/12/2026)

Trong lúc chưa có môi trường UAT chính thức, DSA chạy API trên máy dev trong mạng nội bộ TVSI để đội frontend tích hợp.

| Mục | Giá trị |
|---|---|
| `<DSA_DEV_URL>` | Địa chỉ máy dev (`http://<IP>:<cổng>`), DSA gửi qua kênh nội bộ; không ghi vào tài liệu vì có thể đổi |
| Base URL | `<DSA_DEV_URL>/dsa/v1` |
| Tài liệu API, gọi thử trên trình duyệt | `<DSA_DEV_URL>/docs` |
| OpenAPI (sinh client / mock) | `<DSA_DEV_URL>/openapi.json` |
| Endpoint có sẵn | `/registration` (GET, POST), `/accounts`, `/portfolio`, `/margin`, `/watchlists`, `/symbols/{symbol}/analysis` (mục 6) |
| Dữ liệu | Hệ thống lõi **UAT** (gọi trực tiếp) và kho báo cáo AI của máy dev |
| Mạng | Chỉ truy cập được trong mạng nội bộ TVSI, giao thức HTTP (chưa có HTTPS) |
| CORS (gọi từ trình duyệt) | Cho phép origin `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:3000`, `http://127.0.0.1:3000`. Phương thức `GET`, `POST`. Origin khác: gửi DSA để thêm |

**Token để thử:** đăng nhập iTrade **UAT** bằng tài khoản test do DSA cung cấp riêng (không dùng tài khoản khách thật), lấy access token rồi gửi kèm 3 header ở mục 3.1. Token UAT sống khoảng 1 giờ; hết hạn ⇒ HTTP 401, đăng nhập lại để lấy token mới.

```bash
# Kiểm tra kết nối (không cần token): mong đợi HTTP 401 "Thiếu token của khách"
curl -s -w ' %{http_code}\n' "<DSA_DEV_URL>/dsa/v1/accounts" \
  -H "X-TVSI-User-Id: <UserId>" -H "X-TVSI-Account-No: <UserId>1"

# Gọi thật
curl -s "<DSA_DEV_URL>/dsa/v1/accounts" \
  -H "Authorization: Bearer <TOKEN_ITRADE_UAT>" \
  -H "X-TVSI-User-Id: <UserId>" -H "X-TVSI-Account-No: <UserId>1"
```

Ở trang `/docs`: mở endpoint → "Try it out" → điền 3 header → "Execute".

**Giới hạn của máy dev:**

- Không chạy 24/7: máy tắt, ngủ, đổi mạng thì API ngừng; **địa chỉ IP có thể đổi**. Không gọi được (lỗi kết nối, không phải HTTP 5xx) ⇒ báo DSA, không cần sửa code.
- Không phải môi trường hiệu năng: không dùng để đo tải.
- Kho báo cáo AI trên máy dev mới có báo cáo cho vài mã, nên phần lớn mã trả `report` / `latest_analysis` = `null` (bình thường, mục 4.6).
- Chỉ có API theo khách; không có API / giao diện quản trị DSA.
- Mỗi request được ghi log truy cập (định danh đã che, không có token) để DSA hỗ trợ dò lỗi: khi báo lỗi, gửi kèm **thời điểm gọi, endpoint, HTTP status, `error`**; không gửi token qua chat / email.
- Địa chỉ ở mục này chỉ dùng cho giai đoạn tích hợp; base URL UAT / Production chính thức sẽ cập nhật ở mục 4.1.

---

## 1. Mục tiêu và phạm vi

Khách TVSI đã đăng nhập iTrade xem được **dữ liệu của chính mình** cùng phân tích AI của DSA:

1. Danh sách tiểu khoản (thường / margin).
2. Danh mục của tiểu khoản: tiền, sức mua, tài sản, vị thế từng mã.
3. Tình trạng margin của tiểu khoản margin.
4. Watchlist, kèm tóm tắt báo cáo AI mới nhất của từng mã.
5. Báo cáo AI chi tiết của một mã, kèm lãi / lỗ của khách nếu đang nắm mã.

**Chỉ đọc dữ liệu giao dịch.** API không đặt lệnh, không sửa watchlist, không sửa danh mục. Thao tác ghi duy nhất là khách **đồng ý / từ chối đăng ký** tính năng (mục 6.0). Nút "Mua / Bán" (nếu có) phải dẫn sang màn hình đặt lệnh sẵn có của iTrade, không đi qua DSA.

### 1.1 Chưa có trong `v1` — không thiết kế màn hình cho các mục này

| Chức năng | Trạng thái | Ghi chú cho frontend |
|---|---|---|
| Thêm / xóa mã, tạo / đổi tên watchlist | Không có trong DSA | Dùng chức năng watchlist sẵn có của iTrade; DSA đọc lại từ hệ thống lõi (cache 30 giây) |
| Yêu cầu phân tích lại một mã ngay | Chưa có | Mã chưa có báo cáo chỉ hiện "Chưa có phân tích". Không làm nút "Phân tích ngay" |
| Đánh giá AI toàn danh mục (điểm sức khỏe, gợi ý tái cơ cấu) | Chưa có (Tính năng 2, sau P0) | |
| Chỉ số hiệu quả / rủi ro / phân bổ ngành (TWR, beta, VaR, so VN-Index) | Chưa có | Không vẽ biểu đồ hiệu quả theo thời gian |
| Lịch sử NAV, lịch sử lệnh, lịch sử tiền, quyền | Chưa có (API P1 của hệ thống lõi) | |
| Cộng gộp nhiều tiểu khoản | Chưa có | Mỗi màn hình hiển thị **một** tiểu khoản (mục 4.6) |
| Bản tóm tắt cuối ngày, cảnh báo margin qua thông báo đẩy | Chưa có (Tính năng 1, 5) | |
| Chat AI | Chưa có (Tính năng 3) | |
| Giao diện tiếng Anh | Chưa có | Nội dung AI, nhãn (`action_label`, `sentiment_label`), `message` lỗi và `disclaimer` chỉ có tiếng Việt |
| Màn hình môi giới (xem dữ liệu khách) | Chưa có | `v1` chỉ phục vụ khách (role `Customer`) |

### 1.2 Lấy từ iTrade, không lấy từ DSA

| Dữ liệu / chức năng | Lý do |
|---|---|
| **Giá realtime**, biến động trong phiên, giá trần / sàn / tham chiếu | DSA không cung cấp giá realtime. `market_price` trong `/portfolio` là giá hệ thống lõi dùng để định giá danh mục tại `as_of`, không phải giá khớp lệnh trực tiếp. Watchlist của DSA không có giá: lấy từ nguồn giá iTrade |
| Đặt lệnh, hủy lệnh, sổ lệnh | DSA chỉ đọc |
| Đăng nhập, làm mới token | Phiên iTrade |
| Tên công ty, logo mã | Dùng dữ liệu mã của iTrade; `stock_name` của DSA chỉ có khi có báo cáo |

---

## 2. Luồng tổng quát

```
Khách ──đăng nhập──▶ iTrade (cấp token iTrade)
   │
   └─▶ Màn hình DSA trong iTrade ──HTTPS──▶ DSA /dsa/v1/*
                                             │ 1. Xác thực token với hệ thống lõi (verifyToken)
                                             │ 2. Kiểm tiểu khoản thuộc khách (GetAccountList)
                                             │ 3. Đọc dữ liệu lõi / báo cáo AI đã lưu
                                             ▼
                                          JSON trả về
```

- Frontend **không** gọi hệ thống lõi để lấy dữ liệu cho các màn hình này; chỉ gọi DSA.
- DSA không có trang đăng nhập riêng và không dùng cookie. Mọi request mang token iTrade của khách.

---

## 3. Xác thực

### 3.1 Header bắt buộc cho mọi request

| Header | Giá trị | Ghi chú |
|---|---|---|
| `Authorization` | `Bearer <token iTrade của khách>` | Chính token khách nhận được khi đăng nhập iTrade |
| `X-TVSI-User-Id` | Mã khách 6 chữ số, ví dụ `000001` | Phải là mã khách của token |
| `X-TVSI-Account-No` | Tiểu khoản 7 chữ số đang xem, ví dụ `0000011` | = mã khách + 1 chữ số hậu tố. **Chỉ có hai hậu tố: `1` (thường) và `6` (margin).** Không tự ghép hậu tố khác |

Quy tắc:

- Lấy danh sách tiểu khoản từ `GET /dsa/v1/accounts` (mục 6.1), **không** tự suy ra tiểu khoản margin bằng cách đổi hậu tố. Khách có thể không có tiểu khoản `6`.
- Lần gọi đầu tiên (khi chưa biết tiểu khoản nào) dùng tiểu khoản hậu tố `1`.
- Định danh đặt ở header, **không** đặt trong URL / query string (để không lọt vào access log, lịch sử trình duyệt).
- Không gửi định danh của khách khác. DSA đối chiếu token với `UserId` và trả 403 nếu không khớp.

### 3.2 Vòng đời token

- Token iTrade có hạn (môi trường UAT: khoảng 1 giờ — **chờ đội App xác nhận** cơ chế làm mới).
- Nhận **401** ở bất kỳ endpoint nào ⇒ token hết hạn / sai. Frontend:
  1. Thử lấy token mới từ phiên iTrade (refresh theo cơ chế sẵn có của iTrade) rồi gọi lại **một lần**.
  2. Vẫn 401 ⇒ hiển thị "Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại" và đưa về luồng đăng nhập iTrade.
- Không tự gọi lại liên tục khi 401 / 403.

### 3.3 Lưu trữ token phía client

- Web: giữ token trong bộ nhớ (state của ứng dụng). **Không** ghi `localStorage`, `sessionStorage`, cookie không `HttpOnly`, hay URL.
- App native: dùng kho bảo mật của hệ điều hành như phần còn lại của iTrade.
- Không ghi token vào log, công cụ theo dõi lỗi (Sentry...), analytics.

---

## 4. Quy ước chung

### 4.1 Địa chỉ và định dạng

| Mục | Giá trị |
|---|---|
| Base URL | `<DSA_BASE_URL>/dsa/v1` — DSA cung cấp theo môi trường (UAT / Production). Giai đoạn tích hợp: máy dev, mục 0 |
| Phương thức | `GET`; riêng `POST /registration` (mục 6.0) |
| Định dạng | JSON, UTF-8 |
| Thời gian | ISO 8601 có múi giờ, ví dụ `2026-11-18T14:48:29.224640+07:00`. Hiển thị theo giờ Việt Nam |
| Ngày (tham số) | `YYYY-MM-DD` |

### 4.2 Số tiền, khối lượng, tỷ lệ là **chuỗi**

Mọi số tiền, khối lượng, giá, tỷ lệ trả dạng **chuỗi thập phân** để không mất chính xác: `"25350.0"`, `"-100001.00"`, `"0.62"`.

- Parse bằng thư viện số thập phân (ví dụ `decimal.js`, `big.js`) nếu cần tính toán. Chỉ đổi sang `number` khi **hiển thị**.
- Số chữ số thập phân trong chuỗi không mang ý nghĩa (`"5000.0"` và `"5000"` như nhau). Định dạng lại khi hiển thị (mục 8.1).
- Giá và tiền tính bằng **VND** (giá `"27100.0"` = 27.100 đ).

### 4.3 `null` khác `0`

`null` nghĩa là **hệ thống lõi chưa có dữ liệu**, không phải bằng 0. Hiển thị `—` (gạch ngang), **không** hiển thị `0`.

Ví dụ: `advance_available` (tiền ứng trước) hiện luôn `null`; `pending_sell_qty` có thể `null`.

### 4.4 `limitations`

Mảng mã giới hạn dữ liệu, để frontend hiển thị chú thích nhỏ. Mã chưa biết ⇒ bỏ qua, không báo lỗi.

| Mã | Có ở | Ý nghĩa | Gợi ý hiển thị |
|---|---|---|---|
| `zero_price_skipped` | `/portfolio` | Có mã bị hệ thống lõi bỏ vì giá thị trường = 0 (xem `skipped_zero_price_symbols`) | "Một số mã chưa có giá thị trường nên chưa hiển thị: HO4" |
| `analysis_unavailable` | `/watchlists` | Tạm không đọc được báo cáo AI; watchlist vẫn đúng | "Tạm thời chưa tải được phân tích AI" |
| `personal_unavailable` | `/symbols/{symbol}/analysis` | Không lấy được vị thế của khách; báo cáo AI vẫn đúng | Ẩn khối "Vị thế của bạn", hiện "Tạm thời chưa tải được vị thế" |

### 4.5 Bộ nhớ đệm, độ trễ, tần suất gọi

- DSA cache dữ liệu lõi **30 giây** cho mỗi tiểu khoản (watchlist: mỗi khách). Gọi lại trong 30 giây nhận cùng số liệu.
- Lần gọi đầu `/portfolio` có thể chậm (hệ thống lõi tính tiền mất tới vài giây; đo được tới ~8 giây). Frontend:
  - Hiển thị khung chờ (skeleton), không chặn cả màn hình.
  - Timeout phía client **≥ 30 giây**.
- **Không tự động làm mới** nhanh hơn 30 giây. Khuyến nghị: làm mới khi khách kéo xuống (pull-to-refresh), khi đổi tiểu khoản, khi quay lại màn hình sau ≥ 30 giây.
- `as_of` trong response là thời điểm hệ thống lõi tính số liệu. Luôn hiển thị "Số liệu lúc HH:mm".

### 4.6 Giới hạn dữ liệu hiện tại (từ nghiệm thu P0) — frontend phải xử lý

| # | Giới hạn | Frontend làm gì |
|---|---|---|
| 1 | Hệ thống lõi **chưa xác nhận công thức** `total_asset`, `net_asset_value`; UAT từng có `total_asset` lệch lớn so với tiền + giá trị vị thế | Làm **cờ cấu hình** để ẩn / hiện hai số này. UAT: hiện. Production: chỉ bật khi DSA thông báo hệ thống lõi đã xác nhận công thức |
| 2 | **Không tự cộng** tổng giá trị danh mục từ `positions[]` | Mã giá 0 đã bị bỏ (`skipped_zero_price_symbols`) nên tổng tự cộng sẽ lệch số lõi. Số tổng chỉ lấy từ `balance` |
| 3 | Tỷ trọng từng mã | Được phép tính để hiển thị: `market_value` của mã / tổng `market_value` các mã trong `positions[]`. Ghi chú "Tỷ trọng trên các mã có giá" khi `skipped_zero_price_symbols` khác rỗng |
| 4 | Ý nghĩa đợt **T1 / T2** của tiền và chứng khoán chờ về chưa được xác nhận; `settle_date` luôn `null` | Hiển thị "Đợt T1" / "Đợt T2", không ghi ngày về |
| 5 | Không cộng gộp nhiều tiểu khoản | Một màn hình = một tiểu khoản. Không cộng `net_asset_value` của tiểu khoản thường và margin |
| 6 | Trạng thái margin `warning` và `call` **chưa có dữ liệu UAT** (chỉ có `normal` và `force_sell`) | Kiểm giao diện hai trạng thái này bằng dữ liệu giả (mục 12) |
| 7 | Số liệu UAT có thể bất thường (`credit_limit` âm, NAV âm) | Hiển thị đúng số lõi, không tự sửa / không ẩn số âm |
| 8 | Báo cáo AI chỉ có cho mã DSA đã phân tích (thường chạy sau phiên, mỗi mã một lần mỗi ngày). Giai đoạn đầu nhiều mã chưa có báo cáo | `latest_analysis` / `report` = `null` là trường hợp **bình thường**, thiết kế trạng thái này rõ ràng, không coi là lỗi |
| 9 | Báo cáo trong ngày có thể được tạo trước giá đóng cửa | Luôn hiện thời điểm phân tích; không trình bày như số liệu realtime |

### 4.7 CORS

Nếu Web iTrade gọi DSA trực tiếp từ trình duyệt ở domain khác, đội iTrade cung cấp danh sách origin để DSA thêm vào cấu hình. App native gọi trực tiếp không cần CORS.

### 4.8 Mã request `X-Request-Id`

Mọi response của `/dsa/v1` (kể cả lỗi 400 / 401 / 403 / 404 `margin_unavailable` / 409 / 503; trừ 422, 500 và đường dẫn không tồn tại) có header `X-Request-Id` (32 ký tự hex). DSA dùng mã này để nối log truy cập với bản lưu vết nội dung AI.

- Khi ghi log lỗi phía client hoặc khi khách báo lỗi, ghi kèm `X-Request-Id` để DSA tra cứu.
- Không hiển thị cho khách trên giao diện thường; có thể đưa vào màn hình "Chi tiết lỗi" / mã hỗ trợ.
- Header đã được mở cho trình duyệt đọc (CORS `expose_headers`).

---

## 5. Lỗi

Dạng chung của response lỗi:

```json
{ "error": "not_margin_account", "message": "Tiểu khoản này không phải tiểu khoản margin" }
```

- Phân nhánh theo **HTTP status + `error`**, không theo `message` (nội dung `message` có thể đổi).
- `message` là tiếng Việt, có thể hiển thị cho khách khi không có thông điệp riêng.

| HTTP | `error` | Khi nào | Frontend xử lý |
|---|---|---|---|
| 400 | `invalid_customer` | `X-TVSI-User-Id` / `X-TVSI-Account-No` sai định dạng | Lỗi tích hợp: ghi log (đã che định danh), hiển thị "Không xác định được tài khoản" |
| 400 | `not_margin_account` | Gọi `/margin` với tiểu khoản thường | Không xảy ra nếu chỉ hiện tab Margin cho `type = "margin"` |
| 400 | `not_analyzable` | Gọi báo cáo AI cho mã không phải cổ phiếu (chứng chỉ quỹ, chứng quyền, phái sinh) | Không xảy ra nếu chỉ hiện nút phân tích khi `analyzable = true` |
| 401 | `unauthorized` | Thiếu / sai / hết hạn token. Có header `WWW-Authenticate: Bearer` | Theo mục 3.2 |
| 403 | `forbidden` | Token không thuộc khách này, hoặc tiểu khoản không thuộc khách | "Bạn không có quyền xem tài khoản này". Không thử lại |
| 403 | `registration_required` | Khách chưa đăng ký hoặc đã từ chối / rút lại đồng ý. Áp dụng cho **mọi** endpoint dữ liệu | Hiện popup đăng ký (mục 6.0, 7.0). Không thử lại |
| 409 | `consent_version_mismatch` | Khách đồng ý trên nội dung chấp thuận cũ (nội dung vừa được thay) | Gọi lại `GET /registration`, hiện popup với nội dung mới |
| 503 | `registration_unavailable` | Tạm không kiểm tra / ghi được đăng ký | "Hệ thống đang bận" + "Thử lại" |
| 403 | `account_inactive` | Tiểu khoản không hoạt động (`/portfolio`, `/margin`) | Không xảy ra nếu chặn chọn tiểu khoản `active = false` |
| 404 | `margin_unavailable` | Hệ thống lõi chưa có dữ liệu margin cho tiểu khoản margin này | Tab Margin: "Chưa có dữ liệu margin cho tiểu khoản này" |
| 404 | `not_found` (hoặc không có `error`) | Đường dẫn không tồn tại | Lỗi tích hợp |
| 422 | `validation_error` | Tham số sai, ví dụ `date` không đúng `YYYY-MM-DD`. Có thêm `detail` | Lỗi tích hợp |
| 503 | `backoffice_unavailable` | Hệ thống lõi lỗi / quá tải | "Hệ thống đang bận, vui lòng thử lại sau" + nút "Thử lại" |
| 503 | `analysis_unavailable` | Không đọc được kho báo cáo AI, hoặc DSA không ghi được lưu vết nội dung AI (khi đó DSA **không** giao báo cáo) | "Tạm thời chưa tải được phân tích AI" + nút "Thử lại" |
| 500 | (khác) | Lỗi không lường trước | Như 503 |

Gọi lại tự động: chỉ với 503 / 500 / lỗi mạng, tối đa 1 lần sau ≥ 2 giây. Không tự gọi lại với 400 / 401 / 403 / 404 / 422.

---

## 6. Endpoint

Mọi endpoint: `GET`, header ở mục 3.1. Ví dụ `curl` chung:

```bash
curl -s "<DSA_BASE_URL>/dsa/v1/portfolio" \
  -H "Authorization: Bearer <TOKEN>" \
  -H "X-TVSI-User-Id: 000001" \
  -H "X-TVSI-Account-No: 0000011"
```

### 6.0 `GET` / `POST /dsa/v1/registration` — đăng ký sử dụng tính năng

**Quy tắc (đã chốt 03/12/2026):**

- **Mỗi lần** khách vào tính năng DSA, frontend gọi `GET /registration` **trước mọi endpoint khác**. `registered = false` ⇒ hiện popup đăng ký.
- Popup hiển thị **nguyên văn** `consent.text` (không tự sửa, không viết cứng trong frontend) và hai nút **Đồng ý** / **Từ chối**.
- **Đồng ý** ⇒ DSA lưu dữ liệu danh mục của khách (cập nhật định kỳ từ hệ thống lõi) **và** đưa các mã khách nắm / theo dõi vào phân tích AI hằng ngày. Khách xem được tính năng ngay.
- **Từ chối** ⇒ khách **không xem được** tính năng: đóng popup, quay về màn hình trước (hoặc hiện "Quý khách cần đăng ký để sử dụng tính năng"). Lần vào sau hỏi lại.
- Khách **rút lại đồng ý** bất cứ lúc nào: nút "Huỷ đăng ký" trong phần cài đặt của tính năng ⇒ `POST` với `decision = "decline"`. Sau đó khách không xem được tính năng; DSA ngừng cập nhật dữ liệu danh mục của khách.
- Đăng ký theo **khách** (`UserId`), áp dụng cho mọi tiểu khoản. Header `X-TVSI-Account-No` là tiểu khoản bất kỳ của khách (thường hậu tố `1`).
- Báo cáo AI cho mã của khách có từ **lượt phân tích hằng ngày kế tiếp** sau khi đồng ý (thường sau phiên), không có ngay.

**`GET /dsa/v1/registration`**

```json
{
  "user_id": "000001",
  "registered": false,
  "last_decision": null,
  "decided_at": null,
  "accepted_consent_version": null,
  "consent": { "text": "Để sử dụng tính năng Trợ lý phân tích DSA, Quý khách đồng ý ...", "version": "draft-2026-12-03" }
}
```

| Trường | Ý nghĩa |
|---|---|
| `registered` | `true` ⇒ dùng được tính năng, **không** hiện popup. `false` ⇒ hiện popup |
| `last_decision` | Quyết định gần nhất: `accept` / `decline` / `null` (chưa từng trả lời). Chỉ để hiển thị / thống kê; frontend quyết định hiện popup theo `registered` |
| `decided_at` | Thời điểm quyết định gần nhất |
| `accepted_consent_version` | Phiên bản nội dung khách đã đồng ý (khi đang đăng ký) |
| `consent.text`, `consent.version` | Nội dung chấp thuận hiện hành để hiển thị trong popup. `version` bắt đầu bằng `draft-` = bản nháp chờ Pháp chế duyệt |

**`POST /dsa/v1/registration`**

Header như mục 3.1, thêm `Content-Type: application/json`.

```json
{ "decision": "accept", "consent_version": "draft-2026-12-03" }
```

| Trường | Bắt buộc | Ý nghĩa |
|---|---|---|
| `decision` | Có | `accept` (Đồng ý) / `decline` (Từ chối hoặc Huỷ đăng ký) |
| `consent_version` | Có | `consent.version` **đã hiển thị cho khách** trong popup. Với `accept`, phải trùng phiên bản hiện hành, nếu không ⇒ 409 `consent_version_mismatch` |

Response: cùng dạng `GET`. Sau `accept`, `registered = true` ⇒ tải tính năng ngay.

- Body **không** chứa định danh: DSA lấy khách từ token đã xác thực.
- Mỗi lần bấm được DSA ghi nhật ký (khách, quyết định, phiên bản nội dung, thời điểm) để đối chiếu khi cần.
- Bấm nhiều lần / gửi lặp: an toàn, trạng thái cuối theo lần gửi cuối.

### 6.1 `GET /dsa/v1/accounts` — danh sách tiểu khoản

**Dùng cho:** bộ chọn tiểu khoản; quyết định có hiện tab Margin không. Gọi **đầu tiên** khi vào màn hình DSA.

**Header:** `X-TVSI-Account-No` = bất kỳ tiểu khoản nào của khách (thường là hậu tố `1`).

```json
{
  "user_id": "000001",
  "accounts": [
    { "account_no": "0000011", "type": "normal", "active": true, "is_current": true },
    { "account_no": "0000016", "type": "margin", "active": true, "is_current": false }
  ]
}
```

| Trường | Kiểu | Ý nghĩa | Hiển thị |
|---|---|---|---|
| `user_id` | string | Mã khách | "Tài khoản 000001" |
| `accounts[].account_no` | string | Tiểu khoản. Gửi lại ở header `X-TVSI-Account-No` khi chọn | "0000011" |
| `accounts[].type` | `normal` / `margin` / `unknown` | Loại tiểu khoản (theo hệ thống lõi) | "Thường" / "Ký quỹ (margin)" / "Khác" |
| `accounts[].active` | bool | Đang hoạt động | `false`: hiện mờ, không cho chọn xem danh mục / margin |
| `accounts[].is_current` | bool | Tiểu khoản trong header của request này | — |

### 6.2 `GET /dsa/v1/portfolio` — tiền và vị thế của tiểu khoản

**Dùng cho:** tab Danh mục. Số liệu nguyên của hệ thống lõi, DSA không tính lại.

**Header:** `X-TVSI-Account-No` = tiểu khoản đang xem (phải `active`).

```json
{
  "account_no": "0000011",
  "source": "live",
  "as_of": "2026-11-18T14:48:29.224640+07:00",
  "balance": {
    "cash_balance": "1000000.00",
    "available_cash": "900000.00",
    "pending_receive_cash": "250000.00",
    "pending_receive_cash_detail": [ { "bucket": "T1", "amount": "250000.00", "settle_date": null } ],
    "blocked_cash": "100000.00",
    "dividend_receivable": "0.00",
    "buying_power": "900000",
    "fee_payable": "1.00",
    "total_asset": "1250000.00",
    "net_asset_value": "1250000.0000",
    "advance_available": null,
    "as_of": "2026-11-18T15:07:20.280149+07:00"
  },
  "positions": [
    {
      "symbol": "HPG",
      "exchange": "HOSE",
      "total_qty": "5000.0",
      "available_qty": "3000.0",
      "pending_receive_qty": "2000",
      "pending_receive_detail": [
        { "bucket": "T1", "qty": "1500", "settle_date": null },
        { "bucket": "T2", "qty": "500", "settle_date": null }
      ],
      "right_qty": "0",
      "blocked_qty": "0",
      "pending_sell_qty": "1000",
      "avg_cost": "25350.0",
      "cost_value": "126750000.0",
      "market_price": "27100.0",
      "market_value": "135500000.0",
      "unrealized_pnl": "8750000.0",
      "is_marginable": true,
      "margin_ratio": "50",
      "as_of": "2026-11-18T14:48:29.224640+07:00",
      "analyzable": true
    }
  ],
  "skipped_zero_price_symbols": [],
  "limitations": []
}
```

**Phần đầu**

| Trường | Ý nghĩa |
|---|---|
| `account_no` | Tiểu khoản của dữ liệu này. Nếu khác tiểu khoản đang chọn (khách đổi nhanh) ⇒ bỏ response |
| `source` | Luôn `live` (lấy trực tiếp hệ thống lõi) |
| `as_of` | Thời điểm tính vị thế. Hiển thị "Số liệu lúc HH:mm" |
| `skipped_zero_price_symbols` | Mã bị bỏ vì chưa có giá thị trường (xem `limitations`) |

**`balance` — tiền**

| Trường | Nhãn đề xuất | Ghi chú |
|---|---|---|
| `net_asset_value` | Tài sản ròng | Có thể **âm** (tiểu khoản margin nợ lớn hơn tài sản). Xem ràng buộc phát hành ở mục 4.6 |
| `total_asset` | Tổng tài sản | Xem mục 4.6 |
| `buying_power` | Sức mua | |
| `cash_balance` | Tiền mặt | |
| `available_cash` | Tiền có thể rút | **Có thể âm** (nợ phí...). Hiển thị đúng dấu, màu đỏ khi âm |
| `pending_receive_cash` + `pending_receive_cash_detail[]` | Tiền bán chờ về | Chi tiết theo đợt `T1` / `T2`. Hệ thống lõi **chưa xác nhận** T1 / T2 ứng với ngày về nào và `settle_date` luôn `null`: hiển thị "Đợt T1", "Đợt T2", **không** ghi ngày về hay "T+1" / "T+2" (mục 4.6) |
| `blocked_cash` | Tiền phong tỏa | |
| `dividend_receivable` | Cổ tức chờ nhận | |
| `fee_payable` | Phí phải trả | Có thể `null` |
| `advance_available` | Tiền có thể ứng trước | Hiện luôn `null` ⇒ hiển thị `—` hoặc ẩn dòng |
| `as_of` | — | Thời điểm tính tiền (có thể lệch vài giây so với vị thế) |

**`positions[]` — mỗi mã đang nắm**

| Trường | Nhãn đề xuất | Ghi chú |
|---|---|---|
| `symbol`, `exchange` | Mã, Sàn | `exchange` có thể `null` |
| `total_qty` | Tổng KL | |
| `available_qty` | KL giao dịch được | |
| `pending_receive_qty` + `pending_receive_detail[]` | KL mua chờ về | Theo đợt `T1` / `T2`; cùng quy tắc hiển thị như tiền chờ về (không ghi ngày về) |
| `pending_sell_qty` | KL chờ bán | Có thể `null` |
| `right_qty` | Quyền chờ về | |
| `blocked_qty` | KL phong tỏa | |
| `avg_cost` | Giá vốn | VND |
| `market_price` | Giá thị trường | VND |
| `cost_value` | Giá trị vốn | Có thể `null` |
| `market_value` | Giá trị thị trường | Có thể `null` |
| `unrealized_pnl` | Lãi / lỗ | Số của hệ thống lõi; có thể `null` |
| — | % lãi / lỗ | **Frontend tự tính để hiển thị**: `(market_price − avg_cost) / avg_cost × 100`, làm tròn 2 chữ số; `avg_cost = 0` ⇒ `—` |
| `is_marginable`, `margin_ratio` | Mã được cho vay / tỷ lệ cho vay (%) | Chỉ cần hiển thị ở tiểu khoản margin |
| `analyzable` | — | `true` ⇒ hiện nút "Phân tích AI" (mở màn hình 7.5). `false` (chứng quyền, CCQ...) ⇒ ẩn nút |

Sắp xếp mặc định đề xuất: theo `market_value` giảm dần. Danh mục rỗng ⇒ "Tiểu khoản chưa có cổ phiếu".

### 6.3 `GET /dsa/v1/margin` — tình trạng margin

**Dùng cho:** tab Margin. **Chỉ gọi khi tiểu khoản đang chọn có `type = "margin"` và `active = true`.**

```json
{
  "account_no": "0000016",
  "source": "live",
  "as_of": "2026-11-18T14:48:29.224640+07:00",
  "margin_status": "normal",
  "current_ratio": "0.62",
  "maintenance_ratio": "0.5",
  "call_ratio": "0.4",
  "force_sell_ratio": "0.35",
  "loan_principal": "120000000.0",
  "accrued_interest": "1500000.0",
  "credit_limit": "500000000.0",
  "credit_available": "380000000.0",
  "call_amount": "0",
  "sell_to_restore_amount": "0"
}
```

| Trường | Nhãn đề xuất | Ghi chú |
|---|---|---|
| `margin_status` | Trạng thái | Lấy theo hệ thống lõi, frontend **không tự suy** từ tỷ lệ. Bảng màu ở mục 8.3 |
| `current_ratio` | Tỷ lệ ký quỹ hiện tại (Rtt) | Dạng tỷ số: `0.62` = 62%. **Càng thấp càng rủi ro. Có thể âm** (nợ lớn hơn tài sản) — hiển thị đúng dấu. Không có dư nợ thì bằng `1` (100%) |
| `maintenance_ratio` | Ngưỡng duy trì | Riêng từng tiểu khoản; không dùng hằng số |
| `call_ratio` | Ngưỡng call margin | |
| `force_sell_ratio` | Ngưỡng bán giải chấp | |
| `loan_principal` | Dư nợ gốc | |
| `accrued_interest` | Lãi cộng dồn | Có thể `null` |
| `credit_limit`, `credit_available` | Hạn mức / hạn mức còn lại | Có thể `null`. Số UAT có thể bất thường (âm): hiển thị đúng số lõi, không tự sửa |
| `call_amount` | Số tiền cần nộp | > 0 ⇒ nhấn mạnh |
| `sell_to_restore_amount` | Giá trị cần bán để về ngưỡng | > 0 ⇒ nhấn mạnh |

Hệ thống lõi **không có** hạn nộp tiền call và chi tiết từng món vay ⇒ không thiết kế ô cho các thông tin này.

**Khoảng cách tới ngưỡng (đề xuất hiển thị):** `current_ratio − call_ratio` và `current_ratio − force_sell_ratio`, đổi sang điểm % (× 100). Ví dụ Rtt 0,62, ngưỡng call 0,40 ⇒ "Cách ngưỡng call 22 điểm %". Giá trị âm ⇒ đã vượt ngưỡng. Chỉ dùng để hiển thị; trạng thái vẫn lấy từ `margin_status`.

Mã không được cho vay ký quỹ: ở tab Danh mục của tiểu khoản margin, đánh dấu vị thế có `is_marginable = false` ("Ngoài danh mục cho vay").

**Thanh Rtt (đề xuất):** trục ngang tỷ lệ; đánh dấu 3 mốc `force_sell_ratio` < `call_ratio` < `maintenance_ratio`; điểm hiện tại `current_ratio`. Rtt âm ⇒ kẹp điểm ở đầu trái thanh và ghi số thật bên cạnh.

### 6.4 `GET /dsa/v1/watchlists` — watchlist kèm tóm tắt AI

**Dùng cho:** tab Watchlist. Watchlist gắn theo **khách**, không theo tiểu khoản (đổi tiểu khoản không cần tải lại).

```json
{
  "user_id": "000001",
  "source": "live",
  "watchlists": [
    {
      "watchlist_id": "9",
      "name": "Danh mục theo dõi",
      "updated_at": "2025-05-03T09:38:39.580000+07:00",
      "symbols": [
        {
          "symbol": "ACB",
          "analyzable": true,
          "latest_analysis": {
            "analyzed_at": "2026-12-02T15:30:00+07:00",
            "report_type": "full",
            "sentiment_score": 62,
            "sentiment_label": "Lạc quan",
            "action": "hold",
            "action_label": "Nắm giữ",
            "operation_advice": "Nắm giữ",
            "trend_prediction": "Đi ngang"
          }
        },
        { "symbol": "TCB", "analyzable": true, "latest_analysis": null },
        { "symbol": "E1VFVN30", "analyzable": false, "latest_analysis": null }
      ]
    }
  ],
  "disclaimer": { "text": "Nội dung phân tích do hệ thống trí tuệ nhân tạo (AI) ...", "version": "draft-2026-12-03" },
  "limitations": []
}
```

| Trường | Ý nghĩa / hiển thị |
|---|---|
| `watchlists[].watchlist_id` | Khóa ổn định của watchlist (dùng làm key danh sách) |
| `watchlists[].name` | Tên như trên iTrade |
| `watchlists[].updated_at` | Lần sửa cuối (có thể `null`) |
| `symbols[].symbol` | Mã, đã chuẩn hóa chữ in hoa, không trùng |
| `symbols[].analyzable` | `false` ⇒ hiện nhãn nhỏ "Không hỗ trợ phân tích AI", không cho mở màn hình phân tích |
| `symbols[].latest_analysis` | Tóm tắt báo cáo AI mới nhất **trong 30 ngày**. `null` ⇒ "Chưa có phân tích" |
| `latest_analysis.sentiment_score` | Điểm 0–100 (mục 8.4) |
| `latest_analysis.action` / `action_label` | Hành động gợi ý (mục 8.5). Hiển thị `action_label` |
| `latest_analysis.analyzed_at` | Hiển thị "Phân tích ngày dd/MM". Cũ hơn 3 ngày ⇒ thêm chú thích "Phân tích cách đây N ngày" |
| `disclaimer` | **Bắt buộc hiển thị** (mục 9) |

Watchlist rỗng ⇒ "Watchlist chưa có mã". Không có watchlist ⇒ "Bạn chưa tạo watchlist trên iTrade".

Kho báo cáo AI lỗi hoặc DSA không ghi được lưu vết ⇒ vẫn trả danh sách mã nhưng mọi `latest_analysis = null` và `limitations` có `analysis_unavailable` (mục 4.4).

### 6.5 `GET /dsa/v1/symbols/{symbol}/analysis` — báo cáo AI của một mã

**Dùng cho:** màn hình chi tiết khi khách bấm "Phân tích AI" ở Danh mục hoặc Watchlist.

| Tham số | Vị trí | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `symbol` | path | Có | Mã cổ phiếu, không phân biệt hoa thường (`hpg` = `HPG`). Chỉ cổ phiếu (3 ký tự) |
| `date` | query | Không | `YYYY-MM-DD`: báo cáo của ngày này. Bỏ trống ⇒ báo cáo mới nhất trong 30 ngày |

`X-TVSI-Account-No` = tiểu khoản đang chọn; dùng để tính khối "Vị thế của bạn".

```json
{
  "symbol": "HPG",
  "account_no": "0000011",
  "report": {
    "analyzed_at": "2026-12-02T15:30:00+07:00",
    "report_type": "full",
    "sentiment_score": 62,
    "sentiment_label": "Lạc quan",
    "action": "hold",
    "action_label": "Nắm giữ",
    "operation_advice": "Nắm giữ",
    "trend_prediction": "Đi ngang",
    "stock_name": "Hòa Phát",
    "analysis_summary": "…tóm tắt nhận định…",
    "price_levels": { "ideal_buy": "26000", "secondary_buy": null, "stop_loss": "24390", "take_profit": "30000" },
    "markdown": "# 📊 Hòa Phát (HPG) Báo cáo phân tích cổ phiếu\n…"
  },
  "personal": {
    "held_qty": "5000.0",
    "available_qty": "3000.0",
    "avg_cost": "25350.0",
    "market_price": "27100.0",
    "unrealized_pnl": "8750000.0",
    "pnl_pct": "6.90",
    "distance_to_stop_loss_pct": "10.00"
  },
  "disclaimer": { "text": "Nội dung phân tích do hệ thống trí tuệ nhân tạo (AI) ...", "version": "draft-2026-12-03" },
  "limitations": []
}
```

**`report`** — `null` nếu chưa có báo cáo (trong 30 ngày, hoặc trong ngày `date`). Hiển thị "Chưa có phân tích AI cho mã này"; **vẫn** hiện khối "Vị thế của bạn" nếu có.

| Trường | Nhãn / hiển thị |
|---|---|
| `stock_name` | Tên công ty (có thể `null`) |
| `analyzed_at` | "Phân tích lúc HH:mm dd/MM/yyyy" |
| `sentiment_score`, `sentiment_label` | Điểm và nhãn (mục 8.4) |
| `action`, `action_label` | Hành động gợi ý (mục 8.5). `operation_advice` là câu gốc dài hơn, dùng làm dòng phụ |
| `trend_prediction` | Xu hướng dự báo |
| `analysis_summary` | Đoạn tóm tắt |
| `price_levels.ideal_buy` / `secondary_buy` / `stop_loss` / `take_profit` | Vùng mua / vùng mua thứ hai / cắt lỗ / chốt lời (VND). `null` ⇒ ẩn dòng. Ghi rõ "Mức giá tham khảo" |
| `markdown` | Báo cáo đầy đủ dạng Markdown (mục 9.2). `null` ⇒ ẩn mục "Báo cáo đầy đủ" |
| `report_type` | `full` / `simple`; không cần hiển thị |

**`personal`** — `null` nếu tiểu khoản đang chọn không nắm mã này (hoặc tiểu khoản không hoạt động, hoặc `limitations` có `personal_unavailable`).

| Trường | Nhãn | Ghi chú |
|---|---|---|
| `held_qty`, `available_qty` | KL đang nắm / giao dịch được | |
| `avg_cost`, `market_price` | Giá vốn / giá thị trường | Theo hệ thống lõi |
| `unrealized_pnl` | Lãi / lỗ (VND) | |
| `pnl_pct` | Lãi / lỗ (%) | DSA đã tính, đã làm tròn 2 chữ số |
| `distance_to_stop_loss_pct` | Cách điểm cắt lỗ | `(giá thị trường − giá cắt lỗ) / giá thị trường × 100`. **Âm ⇒ giá đã thấp hơn điểm cắt lỗ của báo cáo** ⇒ hiển thị cảnh báo màu đỏ. `null` ⇒ ẩn |

Chọn ngày (`date`): tùy chọn ở giai đoạn đầu; nếu làm, chỉ cho chọn ngày trong quá khứ.

---

## 7. Màn hình đề xuất

Ưu tiên giao diện **điện thoại** (màn hình nằm trong App iTrade). Web dùng cùng bố cục, dãn rộng.

### 7.0 Popup đăng ký

```
┌──────────────────────────────────────┐
│ Đăng ký Trợ lý phân tích DSA         │
├──────────────────────────────────────┤
│ <consent.text – cuộn được>           │
│                                      │
├──────────────────────────────────────┤
│   [ Từ chối ]          [ Đồng ý ]    │
└──────────────────────────────────────┘
```

- Hiện mỗi lần vào tính năng khi `registered = false`. Không có nút "Không hỏi lại".
- Không chọn sẵn "Đồng ý"; hai nút cùng mức nổi bật. Nút "Đồng ý" chỉ bật khi đã tải xong `consent`.
- Nội dung dài: khung cuộn; không cắt bớt.
- Đang gửi `POST`: khoá hai nút, tránh bấm lặp. Lỗi 409 ⇒ tải lại nội dung và hiện lại popup; 503 / mất mạng ⇒ "Thử lại".
- Từ chối ⇒ thoát tính năng. Không gọi endpoint dữ liệu nào khi chưa đăng ký (sẽ nhận 403 `registration_required`).
- Phần cài đặt của tính năng có nút **"Huỷ đăng ký"** (xác nhận trước khi gửi `decline`), hiển thị kèm `decided_at` của lần đồng ý.

### 7.1 Cấu trúc

```
┌──────────────────────────────────────┐
│ DSA – Trợ lý phân tích        [↻]    │
│ Tiểu khoản: [0000011 · Thường  ▼]    │  ← bộ chọn (6.1)
├──────────────────────────────────────┤
│ [Danh mục] [Margin*] [Watchlist]     │  ← *chỉ khi type = margin
├──────────────────────────────────────┤
│              nội dung tab            │
│                                      │
│ Số liệu lúc 14:48 · Nguồn: TVSI      │
└──────────────────────────────────────┘
```

Luồng tải:

0. Vào màn hình ⇒ `GET /registration` (header tiểu khoản hậu tố `1`). `registered = false` ⇒ popup (mục 7.0); chỉ tiếp tục khi khách đồng ý.
1. `GET /accounts` (header tiểu khoản hậu tố `1`).
2. Chọn tiểu khoản mặc định: tiểu khoản `normal` đang `active`; không có ⇒ tiểu khoản `active` đầu tiên.
3. Tải tab đang mở. Đổi tiểu khoản ⇒ tải lại tab Danh mục / Margin; Watchlist **không** cần tải lại.

### 7.2 Tab Danh mục (`/portfolio`)

- **Thẻ tóm tắt:** Tài sản ròng (to), Tổng tài sản, Sức mua, Tiền mặt, Tiền có thể rút. Bấm "Xem chi tiết tiền" ⇒ các dòng còn lại của `balance`.
  Tài sản ròng / Tổng tài sản phải ẩn được bằng cờ cấu hình phía iTrade (mục 4.6) — khi ẩn, thẻ tóm tắt bắt đầu từ Sức mua.
- **Danh sách vị thế:** mỗi dòng: Mã · Sàn, KL, Giá vốn → Giá thị trường, Lãi / lỗ (VND và %), tỷ trọng (mục 4.6), nút "Phân tích AI" khi `analyzable`.
  Bấm dòng ⇒ mở chi tiết: KL giao dịch được, chờ về (đợt T1 / T2), chờ bán, phong tỏa, quyền.
- Chú thích `limitations` dưới danh sách.

### 7.3 Tab Margin (`/margin`)

- Huy hiệu `margin_status` (mục 8.3) và Rtt hiện tại dạng %.
- Thanh Rtt với 3 ngưỡng (mục 6.3).
- Khi `call_amount` > 0 hoặc `sell_to_restore_amount` > 0: khung cảnh báo nổi bật ở đầu tab.
- Bảng: Dư nợ gốc, Lãi cộng dồn, Hạn mức, Hạn mức còn lại, Tiền cần nộp, Giá trị cần bán.

### 7.4 Tab Watchlist (`/watchlists`)

- Mỗi watchlist một nhóm (thu gọn được). Mỗi mã: Mã, nhãn hành động (`action_label`, màu mục 8.5), điểm, "Phân tích ngày dd/MM"; `null` ⇒ "Chưa có phân tích".
- Bấm mã `analyzable` ⇒ màn hình 7.5.
- `disclaimer` hiển thị ở cuối tab (mục 9).

### 7.5 Màn hình chi tiết mã (`/symbols/{symbol}/analysis`)

Thứ tự khối:

1. Đầu trang: Mã, tên công ty, "Phân tích lúc …".
2. **Kết luận:** nhãn hành động, điểm + nhãn điểm, xu hướng.
3. **Vị thế của bạn** (khi `personal` khác `null`): KL, giá vốn, giá thị trường, lãi / lỗ (VND, %), cách điểm cắt lỗ (cảnh báo khi âm).
4. **Mức giá tham khảo:** vùng mua, cắt lỗ, chốt lời.
5. **Tóm tắt** (`analysis_summary`).
6. **Báo cáo đầy đủ** (`markdown`), mặc định thu gọn, bấm để mở.
7. **Miễn trừ trách nhiệm** (mục 9) — luôn hiện, không thu gọn.

### 7.6 Trạng thái màn hình

| Trạng thái | Hiển thị |
|---|---|
| Đang tải | Skeleton theo bố cục; không spinner toàn màn hình |
| Rỗng | Thông điệp theo từng tab (mục 6) |
| Lỗi | Theo bảng mục 5; luôn có nút "Thử lại" với 503 / 500 / mất mạng |
| Phiên hết hạn | Theo mục 3.2 |
| Tiểu khoản không hoạt động | Mờ trong bộ chọn; nếu đang chọn: "Tiểu khoản đang không hoạt động" |

---

## 8. Quy tắc hiển thị

### 8.1 Định dạng số (theo `vi-VN`)

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| Tiền, giá | Phân tách hàng nghìn bằng `.`, không số lẻ, đơn vị `đ` khi đứng riêng | `"25350.0"` → `25.350`; `"-100001.00"` → `-100.001 đ` |
| Khối lượng | Phân tách hàng nghìn, không số lẻ | `"5000.0"` → `5.000` |
| Tỷ lệ Rtt / ngưỡng | × 100, 2 chữ số, `%` | `"0.62"` → `62,00%` |
| `margin_ratio` (vị thế) | Đã là %, không nhân | `"50"` → `50%` |
| `pnl_pct`, `distance_to_stop_loss_pct` | Đã là %, giữ 2 chữ số, có dấu | `"6.90"` → `+6,90%` |
| Số rất lớn (thẻ tóm tắt) | Có thể rút gọn `tr` / `tỷ` nhưng chi tiết phải hiện đủ số | `1.250.000.000` → `1,25 tỷ` |
| `null` | `—` | |

### 8.2 Màu lãi / lỗ

Theo quy ước iTrade hiện có. Mặc định: lãi (> 0) xanh lá, lỗ (< 0) đỏ, bằng 0 vàng / xám. Áp dụng cho `unrealized_pnl`, `pnl_pct`, `available_cash` âm (đỏ).

### 8.3 Trạng thái margin

| `margin_status` | Nhãn | Màu gợi ý |
|---|---|---|
| `normal` | An toàn | Xanh lá |
| `warning` | Cảnh báo | Vàng |
| `call` | Call margin — cần bổ sung | Cam |
| `force_sell` | Bán giải chấp | Đỏ |
| `unknown` | Chưa xác định | Xám |

### 8.4 Điểm AI (`sentiment_score`, 0–100)

`sentiment_label` do DSA trả, hiển thị nguyên văn. Thang hiện tại:

| Điểm | `sentiment_label` |
|---|---|
| ≥ 80 | Rất lạc quan |
| 60–79 | Lạc quan |
| 40–59 | Trung lập |
| 20–39 | Bi quan |
| < 20 | Rất bi quan |

### 8.5 Hành động gợi ý (`action`)

Hiển thị `action_label` (đã là tiếng Việt). Dùng `action` (ổn định) để chọn màu / biểu tượng:

| `action` | `action_label` | Màu gợi ý |
|---|---|---|
| `buy` | Mua | Xanh lá |
| `add` | Mua thêm | Xanh lá nhạt |
| `hold` | Nắm giữ | Xanh dương |
| `watch` | Quan sát | Xám |
| `reduce` | Giảm tỷ trọng | Cam |
| `sell` | Bán | Đỏ |
| `avoid` | Tránh | Đỏ đậm |
| `alert` | Cảnh báo | Vàng |
| (khác / `null`) | dùng `operation_advice` | Xám |

**Không** biến nhãn hành động thành nút đặt lệnh, và không đặt nút "Mua / Bán" ngay cạnh nhãn hành động AI.

---

## 9. Nội dung AI và miễn trừ trách nhiệm

### 9.1 `disclaimer` — bắt buộc

Mọi response có nội dung AI (`/watchlists`, `/symbols/{symbol}/analysis`) kèm:

```json
"disclaimer": { "text": "…", "version": "draft-2026-12-03" }
```

Quy tắc:

- **Luôn hiển thị** `disclaimer.text` trên mọi màn hình có nội dung AI: tab Watchlist và màn hình chi tiết mã.
- Hiển thị **nguyên văn từ API**, không tự sửa, không rút gọn, không viết cứng trong frontend (nội dung sẽ thay khi Pháp chế duyệt; `version` đổi theo).
- Không ẩn sau nhiều lần bấm. Cho phép thu gọn còn 2 dòng kèm "Xem thêm" ở tab Watchlist; màn hình chi tiết mã phải hiện đầy đủ.
- Cỡ chữ đọc được (không nhỏ hơn chữ phụ của ứng dụng).
- `version` bắt đầu bằng `draft-` là **bản nháp chờ Pháp chế duyệt**: dùng được ở UAT; **không phát hành Production khi `version` còn `draft-`**.

Nội dung bản nháp hiện tại (tham khảo, luôn lấy từ API):

> Nội dung phân tích do hệ thống trí tuệ nhân tạo (AI) của Công ty Cổ phần Chứng khoán Tân Việt (TVSI) tự động tạo ra từ dữ liệu thị trường, tin tức và thông tin công khai tại thời điểm phân tích, chỉ nhằm mục đích tham khảo. Nội dung này không phải là lời khuyên đầu tư hay khuyến nghị mua, bán, nắm giữ bất kỳ chứng khoán nào, và không được xây dựng theo mục tiêu đầu tư, tình hình tài chính hay mức độ chấp nhận rủi ro của Quý khách. Kết quả phân tích có thể chưa đầy đủ, chưa chính xác hoặc đã khác với diễn biến thị trường hiện tại; các mức giá tham khảo (vùng mua, cắt lỗ, chốt lời) không phải là cam kết. Kết quả trong quá khứ không bảo đảm kết quả trong tương lai. Quý khách tự chịu trách nhiệm đối với quyết định đầu tư của mình; TVSI không chịu trách nhiệm về bất kỳ tổn thất nào phát sinh từ việc sử dụng nội dung này. Số liệu danh mục của Quý khách hiển thị theo dữ liệu hệ thống lõi tại thời điểm truy vấn.

### 9.2 Hiển thị `markdown`

- Render bằng thư viện Markdown hỗ trợ tiêu đề, danh sách, bảng, in đậm, emoji.
- **Tắt HTML thô** và làm sạch đầu ra (chống XSS). Liên kết mở ngoài ứng dụng, có `rel="noopener noreferrer"`.
- Bảng rộng cuộn ngang trong khung, không vỡ bố cục màn hình điện thoại.
- Báo cáo dài (~8.000 ký tự): mặc định thu gọn.

### 9.3 Nguyên tắc trình bày nội dung AI

- Luôn ghi rõ nguồn "Phân tích AI" và thời điểm phân tích; không trình bày như khuyến nghị của chuyên viên.
- Không gửi thông báo đẩy / pop-up thúc giục giao dịch dựa trên nội dung AI.
- Mức giá trong báo cáo luôn kèm chữ "tham khảo".

---

## 10. Bảo mật và tuân thủ — checklist frontend

- [ ] Token chỉ ở bộ nhớ / kho bảo mật; không `localStorage`, không URL, không log.
- [ ] Định danh (`UserId`, `AccountNo`) chỉ ở header, không ở URL / query / analytics.
- [ ] Danh sách tiểu khoản lấy từ `/accounts`; không tự ghép hậu tố.
- [ ] Không gọi API với định danh của khách khác.
- [ ] Log lỗi phía client che định danh (`00***11`), không chứa token, không chứa số tiền.
- [ ] Markdown render đã tắt HTML thô.
- [ ] `disclaimer` hiển thị nguyên văn trên mọi màn hình AI.
- [ ] Không phát hành Production khi `disclaimer.version` hoặc `consent.version` còn `draft-`.
- [ ] Popup đăng ký hiển thị nguyên văn `consent.text`, không chọn sẵn "Đồng ý"; gửi đúng `consent.version` đã hiển thị.
- [ ] Không tự làm mới nhanh hơn 30 giây.
- [ ] Log lỗi phía client ghi kèm `X-Request-Id` (mục 4.8).

---

## 11. Tiêu chí nghiệm thu (UAT)

Thực hiện với **tài khoản test do DSA chỉ định** (không dùng tài khoản khách thật).

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Mở màn hình DSA | Bộ chọn hiện đúng các tiểu khoản và loại; tiểu khoản thường được chọn sẵn |
| 2 | Tab Danh mục | Tiền, vị thế khớp màn hình danh mục iTrade cùng thời điểm (cho phép lệch do thời điểm `as_of`) |
| 3 | Tiểu khoản có `available_cash` âm | Hiển thị số âm, màu đỏ |
| 4 | Tiểu khoản thường | Không có tab Margin |
| 5 | Tiểu khoản margin trạng thái `force_sell`, Rtt âm | Huy hiệu đỏ "Bán giải chấp", Rtt hiển thị số âm, thanh Rtt không vỡ |
| 6 | Watchlist có chứng chỉ quỹ / chứng quyền | Mã đó không có nút phân tích |
| 7 | Mã có báo cáo AI | Màn hình chi tiết đủ các khối mục 7.5; `disclaimer` hiển thị đầy đủ |
| 8 | Mã chưa có báo cáo AI | "Chưa có phân tích AI cho mã này"; vẫn hiện vị thế nếu đang nắm |
| 9 | Mã đang nắm, giá dưới điểm cắt lỗ | "Cách điểm cắt lỗ" âm, cảnh báo đỏ |
| 10 | Token hết hạn | Làm mới token 1 lần; thất bại ⇒ màn hình phiên hết hạn, không lặp gọi |
| 11 | DSA trả 503 | Thông báo bận + "Thử lại"; các tab khác vẫn dùng được |
| 12 | Đổi tiểu khoản nhanh liên tục | Không hiển thị dữ liệu của tiểu khoản cũ (kiểm `account_no` trong response) |
| 13 | Màn hình điện thoại nhỏ (360 px) | Không tràn ngang; bảng Markdown cuộn trong khung |
| 14 | Kiểm tra lưu trữ trình duyệt / log | Không có token, không có định danh khách |
| 15 | Margin `warning` / `call` (dữ liệu giả, mục 12) | Huy hiệu, màu, khung cảnh báo tiền cần nộp đúng |
| 16 | Tắt cờ hiển thị tổng tài sản (mục 4.6) | Thẻ tóm tắt không còn Tài sản ròng / Tổng tài sản, bố cục không vỡ |
| 17 | Tiền / chứng khoán chờ về | Hiển thị theo đợt T1 / T2, không có ngày về |
| 18 | Watchlist | Giá hiển thị lấy từ nguồn giá iTrade; mã chưa có báo cáo hiện "Chưa có phân tích" |
| 19 | Khách chưa đăng ký vào tính năng | Popup hiện với nội dung từ `consent.text`; chưa gọi endpoint dữ liệu nào |
| 20 | Khách bấm "Từ chối" | Thoát tính năng; lần vào sau popup hiện lại |
| 21 | Khách bấm "Đồng ý" | `registered = true`, tính năng tải bình thường; lần vào sau không hiện popup |
| 22 | Khách "Huỷ đăng ký" trong cài đặt | Có bước xác nhận; sau đó tính năng bị chặn, lần vào sau popup hiện lại |
| 23 | Nội dung chấp thuận đổi phiên bản khi popup đang mở (mock 409) | Popup tải lại nội dung mới, không báo lỗi khó hiểu |

---

## 12. Dữ liệu giả để phát triển

Các ví dụ JSON ở mục 6 dùng được trực tiếp làm mock. Cần thêm mock cho các kịch bản chưa có trên UAT:

| Kịch bản | Cách dựng mock |
|---|---|
| Margin `warning` | `/margin`: `margin_status: "warning"`, `current_ratio` giữa `call_ratio` và `maintenance_ratio` |
| Margin `call` | `margin_status: "call"`, `current_ratio` giữa `force_sell_ratio` và `call_ratio`, `call_amount` > 0 |
| Margin `force_sell`, Rtt âm | `margin_status: "force_sell"`, `current_ratio: "-0.35"`, `sell_to_restore_amount` > 0 |
| Margin chưa có dữ liệu | HTTP 404 `{ "error": "margin_unavailable", ... }` |
| Mã giá 0 | `skipped_zero_price_symbols: ["HO4"]`, `limitations: ["zero_price_skipped"]` |
| `available_cash`, `net_asset_value` âm | Đổi dấu các trường tương ứng |
| Không lấy được vị thế khi xem báo cáo | `personal: null`, `limitations: ["personal_unavailable"]` |
| Kho báo cáo lỗi khi xem watchlist | mọi `latest_analysis: null`, `limitations: ["analysis_unavailable"]` |
| Chưa có báo cáo | `report: null`; watchlist `latest_analysis: null` |
| Giá dưới điểm cắt lỗ | `personal.distance_to_stop_loss_pct: "-1.63"` |
| Phiên hết hạn / hệ thống bận | HTTP 401 / 503 theo mục 5 |
| Khách chưa đăng ký | `GET /registration` trả `registered: false`; endpoint dữ liệu trả 403 `registration_required` |
| Nội dung chấp thuận đổi phiên bản | `POST /registration` trả 409 `consent_version_mismatch` |

Đặc tả đầy đủ kiểu dữ liệu: `<DSA_BASE_URL>/openapi.json` (sinh mock tự động được từ file này).

---

## 13. Điều kiện phát hành Production

| # | Điều kiện | Bên chịu trách nhiệm |
|---|---|---|
| 1 | `disclaimer.version` và `consent.version` không còn `draft-` (Pháp chế đã duyệt) | Pháp chế, DSA |
| 2 | Hệ thống lõi xác nhận công thức `total_asset`, `net_asset_value` — hoặc tắt hiển thị hai số này (mục 4.6) | Hệ thống lõi, iTrade |
| 3 | Cơ chế làm mới token khi hết hạn đã chạy (mục 3.2) | Đội App iTrade |
| 4 | Base URL Production, danh sách origin CORS (nếu gọi từ trình duyệt) | DSA, iTrade |
| 5 | DSA bật phân tích hằng ngày cho mã của khách để có báo cáo AI | DSA |
| 6 | ~~DSA lưu vết nội dung AI đã cung cấp cho khách~~ — ✅ đã có từ 04/12/2026 (bảng `ai_content_audit`, mục 4.8). Còn: Pháp chế / Tuân thủ chốt thời hạn lưu | DSA, Pháp chế |
| 7 | Đạt toàn bộ tiêu chí nghiệm thu mục 11 | iTrade, DSA |

---

## 14. Câu hỏi mở / phụ thuộc

| # | Hỏi ai | Nội dung | Ảnh hưởng |
|---|---|---|---|
| 1 | Đội App iTrade | Cơ chế làm mới token khi hết hạn; frontend lấy token mới thế nào | Mục 3.2 |
| 2 | Đội App iTrade | Gọi DSA từ App native hay Web (origin nào) | CORS (mục 4.7) |
| 3 | Đội App iTrade | Bảng màu / thư viện số và Markdown đang dùng | Mục 8, 9.2 |
| 4 | Pháp chế | Nội dung chính thức của `disclaimer` và nội dung chấp thuận đăng ký (`consent`); chính sách dữ liệu khi khách huỷ đăng ký (giữ / xoá); thời hạn lưu vết nội dung AI | Phát hành Production |
| 5 | DSA | Base URL UAT / Production; tài khoản test cho nghiệm thu | Mục 4.1, 11 |
| 6 | Hệ thống lõi | Công thức `total_asset`, `net_asset_value` | Mục 4.6, điều kiện phát hành |
| 7 | Hệ thống lõi | Đợt T1 / T2 (tiền và chứng khoán chờ về) ứng với ngày về nào | Hiển thị ngày về |
| 8 | Hệ thống lõi | Dữ liệu UAT ở trạng thái margin `warning` / `call` | Nghiệm thu mục 11 |

---

## 15. Thay đổi API

- Đường dẫn có phiên bản `v1`. Thay đổi **không tương thích** (đổi / bỏ trường, đổi ý nghĩa) sẽ ra `/dsa/v2` và báo trước.
- Có thể **thêm trường mới** hoặc thêm mã `limitations` / giá trị enum mới bất kỳ lúc nào trong `v1`: frontend phải bỏ qua trường lạ, xử lý giá trị enum lạ như `unknown`.
