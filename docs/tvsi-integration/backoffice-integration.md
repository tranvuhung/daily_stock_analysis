# Tích hợp API Core Back-office TVSI

DSA đọc dữ liệu tài khoản khách (tiểu khoản, vị thế, tiền, watchlist) từ API Core Back-office của TVSI. Tích hợp **chỉ đọc** và **mặc định tắt**.

Trạng thái: Bước 1–3 của kế hoạch tích hợp P0. Đã có module client, chuẩn hoá dữ liệu, lớp xác minh tiểu khoản, đồng bộ vị thế / tiền của khách đăng ký vào danh mục chỉ đọc, đồng bộ theo lịch và gộp mã của khách vào lượt phân tích (cả hai opt-in), lưu watchlist của khách vào bảng `watchlists`, chỉ phân tích mã cổ phiếu, đồng bộ dữ liệu margin của tiểu khoản margin vào snapshot, xác thực token khách (`verifyToken`) và dependency FastAPI cho API theo khách. Chưa có: endpoint API / Web theo khách, cảnh báo realtime cho vị thế đồng bộ, cảnh báo margin.

## Quy tắc tài khoản TVSI

| Khái niệm | Định dạng | Ví dụ |
|---|---|---|
| Tài khoản khách = `UserId` | Đúng **6 chữ số** | `000001` |
| Tiểu khoản = `AccountNo` | Đúng **7 chữ số** = `UserId` + **1 chữ số hậu tố** | `0000011`, `0000016` |

Hậu tố chỉ có hai giá trị:

- `1`: tài khoản thường (tài khoản tiền mặt)
- `6`: tài khoản margin

Vì vậy `AccountNo` **chỉ kết thúc bằng 1 hoặc 6**. Mọi giá trị khác (hậu tố 0, 9...) đều không phải tiểu khoản, và DSA từ chối ngay (`BackofficeValidationError`) mà không gọi BE. Một khách có thể không có tiểu khoản margin; khi đó `AccountNo` kết thúc bằng 6 bị từ chối ở bước đối chiếu `GetAccountList` (xem mục Ngữ cảnh khách).

## Bật tích hợp

Đặt đủ 3 biến trong `.env`. Thiếu một biến thì tích hợp tắt, các luồng hiện có không đổi.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `BACKOFFICE_BASE_URL` | rỗng | Địa chỉ API BE, ví dụ `http://<host-be>:<port>` |
| `BACKOFFICE_CLIENT_ID` | rỗng | `client_id` của service account |
| `BACKOFFICE_CLIENT_SECRET` | rỗng | `client_secret` của service account. Không commit, không ghi log |
| `BACKOFFICE_TIMEOUT_SECONDS` | `10` | Timeout mỗi request (1–120 giây) |
| `BACKOFFICE_SLOW_TIMEOUT_SECONDS` | `30` | Timeout cho API chậm: `Balance`, `GetAccountList`, `GetStockTransDetail` (1–300 giây) |
| `BACKOFFICE_MAX_RETRIES` | `2` | Số lần thử lại khi lỗi mạng, HTTP 5xx hoặc `E999` (0–5) |

Chỉ cấu hình trên máy chủ ở vùng mạng được phép gọi core. Worker dữ liệu/AI ra internet không giữ secret này.

## Xác thực

- Luồng nền của DSA dùng service account: `POST {BACKOFFICE_BASE_URL}/connect/token` với `grant_type=client_credentials`. Token sống 30 phút, scope `dsa.read`.
- Token được cache và làm mới trước khi hết hạn 60 giây. API trả HTTP 401 thì DSA bỏ token cache và thử lại một lần với token mới.
- Luồng theo khách: token iTrade của khách được xác thực bằng `GET /connect/verifyToken` của BE (xem [Xác thực khách cho API theo khách](#xác-thực-khách-cho-api-theo-khách)). DSA không tự kiểm chữ ký JWT.

## Quy ước API BE

| Hạng mục | Quy ước |
|---|---|
| Định danh | Query `UserId` và `AccountNo` theo [Quy tắc tài khoản TVSI](#quy-tắc-tài-khoản-tvsi). DSA kiểm tra định dạng trước khi gọi. Riêng `/Account/MarginBatch` là `POST` body `{"accountNos": [...]}` (vẫn chỉ đọc) |
| Response | Luôn `{success, errorCode, message, data}` với HTTP 200, kể cả khi lỗi nghiệp vụ |
| Ngày truyền vào | `dd/MM/yyyy`, khoảng tối đa 365 ngày. DSA kiểm tra trước khi gọi |
| Phân trang | `PageIndex`, `PageSize`; response có `totalCount`, `items` |
| Số | Decimal trong JSON; DSA parse thẳng sang `Decimal`, không qua `float` |
| Truy vết | DSA gửi `X-Request-Id`; BE trả `X-Correlation-ID`, được ghi vào exception và log |

### Mã lỗi

| `errorCode` | Exception | Thử lại |
|---|---|---|
| `000` | thành công | – |
| `8003` | `BackofficePermissionError` | Không |
| `E996` | `BackofficeValidationError` | Không |
| `E991` | `BackofficeInvalidAccountError` ("Số tài khoản không hợp lệ", API margin) | Không |
| `E999` | `BackofficeUpstreamError` | Có |
| mã khác (ví dụ `8006`) | `BackofficeBusinessError`, giữ nguyên mã | Không |

Lỗi HTTP: 401 → `BackofficeAuthError` (riêng `verifyToken`: `BackofficeCustomerTokenError`), 429 → `BackofficeRateLimitError`, 5xx và timeout/mất kết nối → `BackofficeUpstreamError` (có thử lại), response không phải JSON hoặc sai cấu trúc → `BackofficeSchemaError`.

## API được hỗ trợ

| Phương thức client | API BE | Kết quả |
|---|---|---|
| `list_sub_accounts` | `/Account/GetAccountList` | `List[BackofficeSubAccount]` |
| `get_positions` | `/Account/Positions` | `BackofficePositions` |
| `get_balance` | `/Account/Balance` | `BackofficeBalance` |
| `list_watchlists` | `/Account/GetWatchLists` | `List[BackofficeWatchlist]` |
| `get_margin` | `GET /Account/Margin` | `BackofficeMargin` |
| `get_margin_batch` | `POST /Account/MarginBatch` | `List[BackofficeMargin]` |
| `verify_customer_token` | `GET /connect/verifyToken` (Bearer = token iTrade của khách) | `CustomerTokenVerification` |
| `get_orders_raw`, `get_rights_raw`, `get_margin_stock_info_raw` | `/Order/GetListOrder`, `/Right/GetRightInfoByAccount`, `/Margin/GetMarginStockInfo` | `data` thô |
| `get_nav_history_raw`, `get_trade_history_raw`, `get_cash_transactions_raw`, `get_stock_transfers_raw` | `/Account/NavHistory`, `/Order/GetTradeHistory`, `/TransHist/GetCashTransaction`, `/TransHist/GetStockTransDetail` | `data` thô, có phân trang |

Các API P1 chưa chuẩn hoá vì tài khoản test chưa có bản ghi lịch sử để xác định cấu trúc trường.

Ví dụ:

```python
from src.integrations.backoffice import BackofficeClient, is_backoffice_configured

if is_backoffice_configured():
    client = BackofficeClient.from_config()
    positions = client.get_positions("000001", "0000011")
    payload_for_llm = positions.to_llm_dict()  # đã bỏ PII, Decimal/datetime thành chuỗi
```

## Chuẩn hoá dữ liệu

Schema nằm ở `src/schemas/backoffice.py`, adapter ở `src/integrations/backoffice/adapter.py`.

### Tiểu khoản (ánh xạ do BE xác nhận)

| Trường BE | Giá trị | Giá trị DSA |
|---|---|---|
| `custType` | 1 / 2 / 3 / 4 | cá nhân trong nước / tổ chức trong nước / cá nhân nước ngoài / tổ chức nước ngoài → `customer_kind` + `residency` |
| `accountType` | 1 / 6 | `normal` / `margin` |
| `status` | 1 / khác 1 | `active` / `inactive` |
| `countryCode` | `000` | Việt Nam. `null` giữ là `None` (chưa xác định), không suy ra từ `custType` |

Mã ngoài bảng trên được đánh dấu `unknown` và ghi log cảnh báo.

### Vị thế

- Vị thế có `marketPrice = 0` bị bỏ qua (theo BE); mã bị bỏ qua nằm trong `skipped_zero_price_symbols`.
- Mua chờ về: đọc `pendingReceiveQtyT1` (T1) và `pendingReceiveQtyT2` (T2), BE đã trả từ 12/2026, dựng `pending_receive_detail`. Vẫn nhận tên BE từng thông báo (`pending_receive_qty_01`/`_02`). Không có các trường này thì đọc tổng `pendReceiveQty` cũ, `pending_receive_detail` để trống.
- `exchange`, `pending_sell_qty`: BE sẽ bổ sung; chưa có thì là `None` (khác 0).

### Tiền

- Tiền chờ về: đọc `pendingReceiveCashT1`, `pendingReceiveCashT2` khi BE bổ sung, dựng `pending_receive_cash_detail`. Chưa có thì đọc tổng `pendingReceiveCashDetail` cũ (một con số, không phải mảng).
- `advance_available` luôn `None`: BE chưa lấy được dữ liệu ứng trước.

Ngày về cụ thể của T1/T2 chờ BE xác nhận, nên `settle_date` hiện để `None`.

### Margin

Chỉ tiểu khoản hậu tố `6`. `get_margin` / `get_margin_batch` chặn tiểu khoản khác hậu tố `6` (`BackofficeValidationError`), không gọi BE.

| Trường BE | `BackofficeMargin` | Ghi chú |
|---|---|---|
| `accountNo` | `sub_account` | Dùng để ghép kết quả batch, không ghép theo vị trí |
| `currentRatio` | `current_ratio` | Rtt. **Càng thấp càng rủi ro**; không dư nợ thì bằng 1; **có thể âm** khi dư nợ lớn hơn tài sản |
| `maintenanceRatio` / `callRatio` / `forceSellRatio` | `maintenance_ratio` / `call_ratio` / `force_sell_ratio` | Ngưỡng theo từng tiểu khoản (không cố định) |
| `marginStatus` | `margin_status` | `normal` / `warning` / `call` / `force_sell`; giá trị khác → `unknown` kèm log cảnh báo |
| `loanPrincipal` | `loan_principal` | Bắt buộc |
| `accruedInterest`, `creditLimit`, `creditAvailable`, `callAmount`, `sellToRestoreAmount` | cùng tên dạng snake_case | Tuỳ chọn |
| `asOf` | `as_of` | |

- Core không có hạn nộp tiền call và chi tiết từng món vay (BE xác nhận).
- `E991` gặp với tiểu khoản thường, tiểu khoản margin không hoạt động, và cả tiểu khoản margin đang hoạt động mà BE chưa có dữ liệu.
- `MarginBatch` hiện hỏng cả lô (`E991`) khi một tiểu khoản lỗi.
- Dữ liệu UAT có vài số chưa nhất quán (`creditLimit` âm, lãi bằng 0 khi có dư nợ); DSA lưu nguyên số của core, không sửa.

### Watchlist

Gắn theo khách (`UserId`), không theo tiểu khoản. Mã được viết hoa, bỏ khoảng trắng và bỏ trùng.

## Ngữ cảnh khách (xác minh tiểu khoản)

DSA nhận `UserId` và `AccountNo` từ ngữ cảnh App/Web (DSA không xử lý JWT). Trước khi gọi bất kỳ API dữ liệu nào theo tiểu khoản, code nghiệp vụ phải đổi cặp này thành `CustomerContext` qua `CustomerContextResolver`:

```python
from src.integrations.backoffice import BackofficeClient, CustomerContextResolver

client = BackofficeClient.from_config()
resolver = CustomerContextResolver(client)
ctx = resolver.resolve(user_id, account_no)          # require_active=True để chặn tiểu khoản không hoạt động
positions = client.get_positions(ctx.user_id, ctx.account_no)
```

Quy tắc:

- **Sai định dạng** (UserId không đủ 6 số, AccountNo không bắt đầu bằng UserId, hoặc hậu tố khác 1 / 6): `BackofficeValidationError`, không gọi BE. Vì AccountNo = UserId + hậu tố, tiểu khoản của khách khác bị chặn ngay ở bước này.
- **Đúng định dạng nhưng không có trong `GetAccountList` của khách** (ví dụ khách không có tiểu khoản margin mà gửi hậu tố 6): `BackofficePermissionError`. Khi đã có danh sách trong cache, resolver hỏi lại BE bằng một tiểu khoản đã xác minh, không gửi AccountNo lạ lên BE.
- **`require_active=True`** và tiểu khoản có `status` khác 1: `BackofficePermissionError`.
- Lỗi BE (`8003`, `8006`...) giữ nguyên loại exception của client và không được cache.
- Danh sách tiểu khoản cache theo `UserId`, mặc định 300 giây, tối đa 10.000 khách (`cache_ttl_seconds`, `cache_max_entries`). Gọi `invalidate(user_id)` khi cần làm mới ngay.
- `CustomerContext` chỉ tạo được qua resolver; `repr` che định danh. `ctx.sub_accounts` / `ctx.active_sub_accounts` chứa toàn bộ tiểu khoản của khách.
- LLM và tool chat **không bao giờ nhận AccountNo làm tham số**: server tạo `CustomerContext` từ ngữ cảnh request rồi truyền vào tool (áp dụng khi làm Tính năng 3).

## Xác thực khách cho API theo khách

App/Web gửi token iTrade của khách cùng `UserId` và `AccountNo`. DSA xác thực theo thứ tự sau, sai ở bước nào thì dừng ở bước đó:

1. Kiểm định dạng `UserId` / `AccountNo` (không gọi BE).
2. `GET /connect/verifyToken?UserId=&AccountNo=` với `Authorization: Bearer <token của khách>`. Token service account của DSA không dùng ở đây. Theo BE, chỉ dựa vào `success`, không phân nhánh theo mã lỗi.
3. Đối chiếu `AccountNo` với `GetAccountList` qua `CustomerContextResolver`.

Chỉ sau 3 bước này mới gọi API dữ liệu. API dữ liệu vẫn gọi bằng service account.

```python
from src.integrations.backoffice import BackofficeClient, CustomerAuthenticator

authenticator = CustomerAuthenticator(BackofficeClient.from_config())
ctx = authenticator.authenticate(user_id, account_no, customer_token)  # CustomerContext
```

| Kết quả `verifyToken` | Exception | HTTP trả App/Web |
|---|---|---|
| Thiếu token | `BackofficeCustomerTokenError` (không gọi BE) | 401 |
| BE trả HTTP 401 (token sai, hết hạn) | `BackofficeCustomerTokenError` | 401 |
| `success:false` (token khách A với `UserId` khách B, token service account, thiếu `AccountNo`...) | `BackofficePermissionError` | 403 |
| `data` có `UserId` khác `UserId` của request | `BackofficePermissionError` | 403 |
| Sai định dạng `UserId` / `AccountNo` | `BackofficeValidationError` (không gọi BE) | 400 |
| Tiểu khoản không thuộc khách | `BackofficePermissionError` | 403 |
| Lỗi mạng, timeout, HTTP 5xx (đã thử lại theo `BACKOFFICE_MAX_RETRIES`) | `BackofficeUpstreamError` | 503 |
| Tích hợp chưa cấu hình | `BackofficeNotConfiguredError` | 503 |

Lỗi BE không bao giờ được coi là xác thực thành công (fail-closed). HTTP 401 ở `verifyToken` là token của khách, nên DSA không làm mới token service account.

**`data` của `verifyToken`** (kiểm 02/12/2026): `{"userId": "<UserId>", "expiresAt": "2026-12-02T17:27:57+07:00"}`; `expiresAt` trùng claim `exp` của token. DSA kiểm `userId` phải trùng `UserId` của request, khác thì 403. Trước 02/12/2026 BE trả `data:null`; DSA vẫn chấp nhận dạng này (khi đó chỉ dựa vào `success`).

**Cache:** chỉ cache xác thực thành công, mặc định 60 giây và không vượt hạn token. Khóa cache là SHA-256 của token + `UserId` + `AccountNo`; không lưu token thô. Hạn token lấy từ `expiresAt`; nếu BE không trả, DSA đọc claim `exp` của JWT chỉ để tính hạn cache, không dùng để tin danh tính. Danh sách tiểu khoản có cache riêng của `CustomerContextResolver` (300 giây).

### Dependency FastAPI

`api/customer_auth.py` cung cấp `require_customer_context` cho các endpoint theo khách:

```python
from fastapi import Depends
from api.customer_auth import require_customer_context

@router.get("/portfolio")
def portfolio(ctx: CustomerContext = Depends(require_customer_context)):
    ...
```

Request phải có:

| Header | Giá trị |
|---|---|
| `Authorization` | `Bearer <token iTrade của khách>` |
| `X-TVSI-User-Id` | `UserId` 6 số |
| `X-TVSI-Account-No` | `AccountNo` 7 số, hậu tố 1 hoặc 6 |

Định danh đi qua header, không qua URL, để không lọt vào access log. Response lỗi theo dạng chung `{error, message}`; 401 kèm `WWW-Authenticate: Bearer`. Một `CustomerAuthenticator` dùng chung cho cả app (`app.state`) để giữ cache.

Endpoint theo khách đặt dưới `/dsa/v1/*` (mục dưới), ngoài `/api/v1/*`, nên middleware đăng nhập quản trị (`ADMIN_AUTH_ENABLED`) không áp dụng; xác thực hoàn toàn bằng token khách.

Không làm: không log token, không đưa token vào LLM hay tool chat, không nhận `UserId` / `AccountNo` do LLM tự điền. Chưa hỗ trợ role môi giới.

## API theo khách `/dsa/v1/*`

API chỉ đọc cho iTrade (App / Web iTrade tự dựng giao diện). Mọi request gửi 3 header ở mục trên; không dùng cookie quản trị. Số liệu gọi BE trực tiếp bằng service account (không đọc snapshot đồng bộ), cache 30 giây cho mỗi tiểu khoản (watchlist cho mỗi `UserId`); không cache lỗi.

| Endpoint | Mục đích | Gọi BE |
|---|---|---|
| `GET /dsa/v1/registration` | Trạng thái đăng ký của khách và nội dung chấp thuận cho popup | Không |
| `POST /dsa/v1/registration` | Khách đồng ý (`accept`) / từ chối hoặc huỷ (`decline`) | Không |
| `GET /dsa/v1/accounts` | Danh sách tiểu khoản của khách: `account_no`, `type` (`normal` / `margin`), `active`, `is_current` | Không (dùng danh sách đã có khi xác thực) |
| `GET /dsa/v1/portfolio` | Vị thế và tiền của tiểu khoản trong header | `Positions`, `Balance` |
| `GET /dsa/v1/margin` | Tình trạng margin của tiểu khoản margin | `Margin` |
| `GET /dsa/v1/watchlists` | Watchlist của khách, mỗi mã cổ phiếu kèm `latest_analysis` (tóm tắt báo cáo AI mới nhất) | `GetWatchLists` |
| `GET /dsa/v1/symbols/{symbol}/analysis` | Báo cáo AI của một mã, kèm `personal` (lãi / lỗ của khách nếu tiểu khoản đang nắm mã). Tham số `date=YYYY-MM-DD` để xem báo cáo ngày cũ | `Positions` (cho phần cá nhân hóa) |

Quy ước response:

- Tiền, khối lượng, tỷ lệ là **chuỗi thập phân** (`"-100001.00"`), giữ đúng số của core. `null` là BE chưa có dữ liệu, không hiểu là 0.
- Tên trường giống schema `src/schemas/backoffice.py`. `source` luôn là `live`.
- `positions[].analyzable` và `watchlists[].symbols[].analyzable`: `true` nếu là cổ phiếu (3 ký tự), tức DSA có báo cáo AI; chứng quyền, chứng chỉ quỹ là `false`.
- `/dsa/v1/portfolio` có `skipped_zero_price_symbols` (mã BE bỏ vì `marketPrice = 0`) và `limitations` (`zero_price_skipped`).
- Không trả tên khách, số lưu ký, token.

Báo cáo AI cho khách:

- Chỉ đọc báo cáo đã có trong `analysis_history` (dữ liệu chung cho mọi khách). Khách xem **không** kích hoạt phân tích mới, không gọi LLM.
- "Mới nhất" là báo cáo trong 30 ngày gần nhất; cũ hơn coi như chưa có (`latest_analysis` / `report` là `null`), để khách không đọc nhận định đã lỗi thời.
- `report` gồm điểm, hành động gợi ý, xu hướng, tóm tắt, `price_levels` (vùng mua, cắt lỗ, chốt lời; VND, chuỗi thập phân) và `markdown` (báo cáo đầy đủ). Không trả dữ liệu thô của lượt phân tích.
- `personal` chỉ có khi tiểu khoản trong header đang hoạt động và nắm mã: `held_qty`, `available_qty`, `avg_cost`, `market_price`, `unrealized_pnl` lấy theo core; `pnl_pct` = (giá thị trường − giá vốn) / giá vốn × 100; `distance_to_stop_loss_pct` = (giá thị trường − giá cắt lỗ của báo cáo) / giá thị trường × 100, âm nghĩa là giá đã dưới điểm cắt lỗ. Làm tròn 2 chữ số.
- Không lấy được vị thế từ BE: vẫn trả báo cáo, `personal` là `null`, `limitations` có `personal_unavailable`. Kho báo cáo lỗi khi đọc watchlist: vẫn trả watchlist, `limitations` có `analysis_unavailable`.
- Mọi response có nội dung AI kèm `disclaimer` (`text`, `version`). Nội dung hiện là **bản nháp** (`version` bắt đầu bằng `draft-`) chờ bộ phận Pháp chế duyệt; nằm ở `CUSTOMER_DISCLAIMER` trong `src/services/customer_analysis_service.py`. Khi có bản chính thức: thay nội dung và đổi `CUSTOMER_DISCLAIMER_VERSION`. Phía iTrade phải hiển thị câu này cùng nội dung AI.

Đăng ký khách (popup đồng ý trên iTrade, chốt 03/12/2026):

- Mọi endpoint dữ liệu yêu cầu khách **đã đăng ký**; chưa đăng ký, từ chối hoặc đã huỷ ⇒ 403 `registration_required`. Chỉ `/registration` được gọi khi chưa đăng ký.
- "Đã đăng ký" = quyết định gần nhất trong nhật ký `backoffice_customer_consents` là `accept` **và** khách đang bật trong `backoffice_customers`. Khách đăng ký bằng lệnh `register` (vận hành, không có đồng ý) vẫn phải đồng ý qua popup mới xem được.
- `accept` (đúng phiên bản nội dung hiện hành, sai ⇒ 409 `consent_version_mismatch`): ghi nhật ký và bật khách trong `backoffice_customers` (tiểu khoản dùng gọi `GetAccountList` là tiểu khoản thường), trong cùng một transaction. Khách được đồng bộ và mã của khách vào lượt phân tích hằng ngày khi bật `BACKOFFICE_DAILY_SYNC_ENABLED` / `BACKOFFICE_ANALYZE_CUSTOMER_SYMBOLS`.
- `decline`: ghi nhật ký; khách đang đăng ký thì tắt đồng bộ. Dữ liệu đã đồng bộ **chưa bị xoá** (chờ Pháp chế chốt chính sách).
- Nhật ký `backoffice_customer_consents` chỉ thêm, không sửa: `user_id`, `decision`, `consent_version`, `source` (`api`), `created_at`. Bảng tự tạo khi khởi động (DB cũ không cần migration).
- Nội dung chấp thuận hiện là **bản nháp** (`draft-2026-12-03`), ở `CUSTOMER_CONSENT_TEXT` / `CUSTOMER_CONSENT_VERSION` trong `src/services/customer_registration_service.py`. Đổi phiên bản không bắt khách đã đồng ý phải đồng ý lại.
- Lỗi đọc trạng thái đăng ký ⇒ 503 `registration_unavailable` (không bao giờ coi là đã đăng ký).

Lỗi (ngoài lỗi xác thực ở bảng trên):

| Tình huống | HTTP | `error` |
|---|---|---|
| Tiểu khoản không hoạt động (`/portfolio`, `/margin`) | 403 | `account_inactive` |
| Gọi `/margin` với tiểu khoản thường (theo `accountType`, không gọi BE) | 400 | `not_margin_account` |
| BE trả `E991` cho tiểu khoản margin | 404 | `margin_unavailable` |
| Lỗi BE, mạng, service account bị từ chối | 503 | `backoffice_unavailable` |
| Báo cáo AI cho mã không phải cổ phiếu (chứng quyền, CCQ, phái sinh) | 400 | `not_analyzable` |
| Không đọc được kho báo cáo AI (`/symbols/{symbol}/analysis`) | 503 | `analysis_unavailable` |
| Khách chưa đăng ký / từ chối / đã huỷ (mọi endpoint dữ liệu) | 403 | `registration_required` |
| Đồng ý trên nội dung chấp thuận không còn hiện hành | 409 | `consent_version_mismatch` |
| Không đọc / ghi được trạng thái đăng ký | 503 | `registration_unavailable` |

Mỗi request có `request_id` (trả về header `X-Request-Id`, CORS `expose_headers`) và ghi một dòng log `dsa.customer_access` (phương thức, đường dẫn, `rid`, `UserId` / `AccountNo` đã che, HTTP status, thời gian) phục vụ audit. Mọi route dưới `/dsa` bắt buộc qua `require_customer_context` (gắn ở cấp router; test `tests/test_dsa_customer_api.py` quét router). Đường `/dsa/v1/...` không tồn tại trả 404 JSON, không trả trang Web.

Nếu iTrade gọi từ trình duyệt ở origin khác, thêm origin đó vào `CORS_ORIGINS`; không bật `CORS_ALLOW_ALL`.

### Lưu vết nội dung AI giao cho khách

Mọi nội dung AI trả cho khách được ghi vào bảng `ai_content_audit` (chỉ thêm, không sửa / xoá; tạo bằng `create_all`) **trước khi** trả về:

| Endpoint | `content_type` | Số dòng |
|---|---|---|
| `/symbols/{symbol}/analysis` (có báo cáo) | `symbol_report` | 1 |
| `/watchlists` | `analysis_summary` | 1 dòng cho mỗi mã có tóm tắt AI, cùng `request_id` |

Không có báo cáo (`report = null`), lỗi 4xx và khách chưa đăng ký thì không ghi. Mỗi lần xem là một dòng mới.

| Cột | Ý nghĩa |
|---|---|
| `request_id` | Trùng header `X-Request-Id` và `rid` trong log truy cập |
| `user_id`, `account_no` | Định danh đầy đủ từ ngữ cảnh đã xác thực; chỉ nằm trong DB, không ra log |
| `channel`, `endpoint`, `content_type`, `symbol` | `dsa_api_v1`; endpoint; loại nội dung; mã |
| `content_ref`, `analyzed_at`, `model` | `analysis_history.id`, thời điểm phân tích, mô hình (`model_used`; bản ghi cũ có thể null) |
| `input_hash` | SHA-256 của `context_snapshot` (đầu vào AI); null nếu bản ghi không có |
| `content_hash` | SHA-256 của JSON chuẩn hoá (khoá sắp xếp, UTF-8, không khoảng trắng) của đúng phần nội dung AI đã trả (`report` hoặc `latest_analysis`) |
| `disclaimer_version`, `delivered_at` | Phiên bản disclaimer đã kèm; thời điểm giao |

Không lưu toàn văn: đối chiếu bằng `content_ref` + `content_hash` (băm lại JSON nội dung theo cùng quy tắc, ví dụ `src.services.ai_content_audit_service.content_hash`).

**Fail-closed:** ghi lưu vết lỗi ⇒ `/symbols/{symbol}/analysis` trả 503 `analysis_unavailable`; `/watchlists` vẫn trả danh sách mã nhưng bỏ mọi tóm tắt, thêm `limitations: analysis_unavailable`. Chưa tự xoá dữ liệu cũ; thời hạn lưu chờ Pháp chế / Tuân thủ.

Tra cứu (chỉ đọc, cần ít nhất một điều kiện):

```bash
python -m src.services.ai_content_audit_service list --user <UserId> [--symbol HPG] [--from 2026-12-01] [--to 2026-12-31]
python -m src.services.ai_content_audit_service list --request-id <X-Request-Id> --csv out.csv
```

Đặc tả chi tiết cho đội Frontend iTrade (màn hình, quy tắc hiển thị, xử lý lỗi, nghiệm thu): `docs/tvsi-integration/dsa-customer-api-frontend-spec.md`.

## Đồng bộ danh mục khách (Bước 3a)

### Đăng ký và chạy

```bash
# Đăng ký khách: xác minh AccountNo với BE trước khi lưu vào bảng backoffice_customers
python -m src.services.backoffice_sync_service register <UserId> <AccountNo>

# Đồng bộ mọi khách đang bật
python -m src.services.backoffice_sync_service sync

# Tắt đồng bộ một khách
python -m src.services.backoffice_sync_service disable <UserId>
```

Mỗi lượt `sync`, với từng khách:

1. Xác minh qua `CustomerContextResolver`. Tiểu khoản đang hoạt động thì gọi `Positions` + `Balance` và ghi vào danh mục. Tiểu khoản không hoạt động: nếu DSA đã từng đồng bộ thì đánh dấu tài khoản danh mục ngừng hoạt động.
2. Gọi `GetWatchLists` một lần (gắn theo khách) và lưu vào bảng `watchlists` (xem "Watchlist đã lưu"). BE lỗi ở bước này thì giữ watchlist đã lưu lần trước, khách vẫn tính là đồng bộ thành công, kết quả có `watchlist_stale=True`.
3. Tập mã cần phân tích của khách = mã trong watchlist đã lưu ∪ mã đang nắm giữ (đã bỏ mã `marketPrice = 0`), **chỉ giữ mã cổ phiếu** (xem "Chỉ phân tích cổ phiếu").

### Watchlist đã lưu

| Bảng | Cột chính |
|---|---|
| `watchlists` | `owner_user_id` (UserId), `account_id` (NULL: watchlist BE gắn theo khách), `name`, `source=backoffice`, `external_watchlist_id` (`watchlistId` của BE), `external_updated_at` |
| `watchlist_items` | `watchlist_id`, `symbol` (duy nhất trong một watchlist) |

- Mỗi lần đồng bộ thay toàn bộ watchlist nguồn `backoffice` của khách bằng dữ liệu BE, trong một transaction: watchlist mới được thêm, mã thay đổi được ghi lại, watchlist BE đã xóa thì xóa theo. Khóa `(owner_user_id, source, external_watchlist_id)` nên đồng bộ lại không tạo bản trùng.
- BE là nguồn đúng; DSA không có chỗ sửa tay watchlist nguồn `backoffice`.
- DB SQLite cũ tự tạo hai bảng khi khởi động.

### Chỉ phân tích cổ phiếu

Quyết định 02/12/2026: không phân tích chứng quyền và chứng chỉ quỹ.

- Mã được phân tích phải có dạng mã cổ phiếu Việt Nam: đúng 3 ký tự chữ hoa hoặc số (`is_vn_stock_code` trong `data_provider/base.py`). BE chưa trả loại chứng khoán, nên DSA nhận diện theo hình dạng mã.
- Mã bị loại: chứng chỉ quỹ (`E1VFVN30`, `FUEVFVND`...), chứng quyền (`CHPG2401`...), phái sinh, trái phiếu. Chúng nằm trong `excluded_symbols` của kết quả đồng bộ; log chỉ ghi số lượng.
- Vị thế chứng quyền / chứng chỉ quỹ **vẫn được đồng bộ vào danh mục** (giá trị, tỷ trọng); chỉ không được gộp vào lượt phân tích.
- Chỉ áp dụng cho mã của khách. `STOCK_LIST` do người vận hành đặt vẫn giữ nguyên.

Lỗi của một khách không dừng khách khác; kết quả lần gần nhất lưu ở `last_sync_status` / `last_sync_error` (chỉ loại lỗi, mã lỗi BE, correlation ID, không PII).

### Tài khoản danh mục nguồn Back-office

| Cột `portfolio_accounts` | Giá trị |
|---|---|
| `source` | `backoffice` (tài khoản nhập tay là `manual`; DB cũ tự thêm cột với mặc định `manual`) |
| `external_account_no` | Tiểu khoản core (AccountNo), khóa để đồng bộ |
| `account_type` | `normal` / `margin` |
| `owner_id` | UserId |
| `name` | `TVSI Thường` / `TVSI Margin` (không chứa số tài khoản) |

Quy tắc:

- **Số của core là nguồn đúng.** Snapshot của tài khoản `backoffice` đọc thẳng từ lần đồng bộ gần nhất, không tính lại từ giao dịch và không bị ghi đè khi đọc.
  - `total_cash` = `cashBalance`
  - `total_equity` = `netAssetValue`
  - `total_market_value` / `unrealized_pnl` = tổng `marketValue` / `unrealized` của từng vị thế core
  - Số lượng, giá vốn, giá trị từng mã lấy nguyên từ core
  - Lãi lỗ đã thực hiện, phí, thuế: core chưa cung cấp, để 0 kèm hạn chế `realized_pnl_unavailable`
  - Trường core bị thiếu (`costValue`, `marketValue`, `unrealized`) mới tự suy ra, kèm hạn chế `core_value_missing_derived`
- Snapshot ghi cùng số cho cả `fifo` và `avg` (core không phụ thuộc phương pháp giá vốn). Ngày snapshot = ngày `asOf` của `Balance` (giờ Việt Nam). Đọc ngày sau lần đồng bộ cuối thì có hạn chế `backoffice_snapshot_stale`; chưa đồng bộ lần nào thì `backoffice_not_synced`.
- **Chỉ đọc:** ghi giao dịch, tiền, sự kiện doanh nghiệp (kể cả import CSV) vào tài khoản `backoffice` trả lỗi `PortfolioReadOnlyAccountError` (HTTP 409). Không sửa được `owner_id`, `market`, `base_currency`; đổi tên được.
- **Không trộn với danh mục nhập tay:** mọi danh sách và phép gộp "tất cả tài khoản" (Web, snapshot tổng, rủi ro, cảnh báo danh mục, PortfolioAgent) mặc định bỏ tài khoản `backoffice`. Chỉ truy cập được khi chỉ rõ `account_id`, hoặc `list_accounts(include_backoffice=True)` trong code.
- **Chat không đọc được:** tool `get_portfolio_snapshot` của agent nhận `account_id` do LLM chọn, nên từ chối mọi tài khoản `backoffice`.
- Payload snapshot không chứa tên khách, số lưu ký hay số tiểu khoản.
- **Margin (Bước 3c):** tiểu khoản margin đang hoạt động có thêm `backoffice.margin` trong snapshot (các trường của `BackofficeMargin`, bỏ số tiểu khoản; tiểu khoản thường là `null`).
  - Một khách có nhiều tiểu khoản margin → gọi `MarginBatch`; batch lỗi hoặc thiếu tiểu khoản → gọi `Account/Margin` từng tiểu khoản. Một tiểu khoản margin → gọi thẳng `Account/Margin`.
  - Tiểu khoản không lấy được margin (`E991`, BE lỗi...): vị thế và tiền vẫn đồng bộ, khách vẫn tính là thành công; snapshot có `margin: null` và hạn chế `margin_data_unavailable`; kết quả đồng bộ liệt kê ở `margin_unavailable_sub_accounts`.
  - `marginStatus` lạ → `margin_status: "unknown"` và hạn chế `margin_status_unknown`.
  - Số lấy nguyên từ core, không tính lại Rtt. Chưa có cảnh báo margin cho khách.

## Đồng bộ theo lịch và gộp mã vào phân tích (Bước 3b)

Hai biến, đều mặc định tắt:

| Biến | Tác dụng |
|---|---|
| `BACKOFFICE_DAILY_SYNC_ENABLED=true` | Trước mỗi lượt phân tích theo `STOCK_LIST` (chạy tay không `--stocks`, `--schedule`, lịch của Web/API), chạy một lượt `sync` cho mọi khách đang bật. Snapshot ghi theo ngày `asOf` của BE, nên đặt `SCHEDULE_TIME` sau giờ đóng cửa để có snapshot cuối ngày. |
| `BACKOFFICE_ANALYZE_CUSTOMER_SYMBOLS=true` | Cần bật biến trên. Gộp tập mã của khách (watchlist ∪ mã đang nắm) vào lượt phân tích đó. |

Quy tắc:

- Lỗi đồng bộ (thiếu cấu hình, BE lỗi, lỗi bất ngờ) chỉ ghi log; lượt phân tích vẫn chạy với `STOCK_LIST` gốc.
- `STOCK_LIST` giữ nguyên thứ tự và luôn được phân tích. Mã của khách xếp sau, bỏ mã trùng.
- **Mỗi mã một lần mỗi ngày:** mã chỉ có ở khách (không nằm trong `STOCK_LIST`) đã có bản ghi `analysis_history` từ 0h hôm nay thì không phân tích lại, kể cả khi `SCHEDULE_TIMES` có nhiều giờ chạy.
- Chạy với `--stocks` tường minh thì không đồng bộ và không gộp mã.
- Báo cáo của mã khách đi cùng luồng thông báo chung (chưa có thông báo theo khách), nên bật gộp mã sẽ làm tăng số báo cáo và thông báo.
- Chỉ gộp mã cổ phiếu của khách; chứng quyền / chứng chỉ quỹ bị loại (xem "Chỉ phân tích cổ phiếu").

## Dữ liệu cá nhân

- `custName` và `fundAccNo` nằm ở `display_name`, `fund_account_no`, ẩn khỏi `repr`. `to_llm_dict()` luôn loại hai trường này.
- Log chỉ ghi tiểu khoản đã che (`0000011` → `00***11`), không ghi secret, token, tên khách hay số lưu ký.

## Kiểm thử

```bash
# Offline (chạy trong CI)
python -m pytest tests/test_backoffice_client.py tests/test_backoffice_adapter.py tests/test_backoffice_customer_context.py tests/test_backoffice_customer_auth.py tests/test_backoffice_sync_service.py -m "not network"

# Gọi BE thật (chạy tay trong mạng nội bộ)
BACKOFFICE_BASE_URL=... BACKOFFICE_CLIENT_ID=... BACKOFFICE_CLIENT_SECRET=... \
BACKOFFICE_TEST_USER_ID=<mã khách test> BACKOFFICE_TEST_ACCOUNT_NO=<tiểu khoản test> \
python -m pytest tests/test_backoffice_client.py -m network
```

Fixtures trong `tests/fixtures/backoffice/` là response thật đã ẩn danh. Không thêm dữ liệu thật của khách vào repo.
