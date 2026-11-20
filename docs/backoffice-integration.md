# Tích hợp API Core Back-office TVSI

DSA đọc dữ liệu tài khoản khách (tiểu khoản, vị thế, tiền, watchlist) từ API Core Back-office của TVSI. Tích hợp **chỉ đọc** và **mặc định tắt**.

Trạng thái: Bước 1 của kế hoạch tích hợp P0. Đã có module client và chuẩn hoá dữ liệu, chưa nối vào tính năng nào (watchlist, danh mục, cảnh báo).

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
- JWT của khách do App/Web xử lý với BE; module này không đọc hay kiểm tra JWT.

## Quy ước API BE

| Hạng mục | Quy ước |
|---|---|
| Định danh | Query `UserId` (mã khách 6 số) và `AccountNo` (`UserId` + hậu tố: `1` thường, `6` margin). DSA kiểm tra định dạng trước khi gọi |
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
| `E999` | `BackofficeUpstreamError` | Có |
| mã khác (ví dụ `8006`) | `BackofficeBusinessError`, giữ nguyên mã | Không |

Lỗi HTTP: 401 → `BackofficeAuthError`, 429 → `BackofficeRateLimitError`, 5xx và timeout/mất kết nối → `BackofficeUpstreamError` (có thử lại), response không phải JSON hoặc sai cấu trúc → `BackofficeSchemaError`.

## API được hỗ trợ

| Phương thức client | API BE | Kết quả |
|---|---|---|
| `list_sub_accounts` | `/Account/GetAccountList` | `List[BackofficeSubAccount]` |
| `get_positions` | `/Account/Positions` | `BackofficePositions` |
| `get_balance` | `/Account/Balance` | `BackofficeBalance` |
| `list_watchlists` | `/Account/GetWatchLists` | `List[BackofficeWatchlist]` |
| `get_orders_raw`, `get_rights_raw`, `get_margin_stock_info_raw` | `/Order/GetListOrder`, `/Right/GetRightInfoByAccount`, `/Margin/GetMarginStockInfo` | `data` thô |
| `get_nav_history_raw`, `get_trade_history_raw`, `get_cash_transactions_raw`, `get_stock_transfers_raw` | `/Account/NavHistory`, `/Order/GetTradeHistory`, `/TransHist/GetCashTransaction`, `/TransHist/GetStockTransDetail` | `data` thô, có phân trang |

Các API P1 chưa chuẩn hoá vì tài khoản test chưa có bản ghi lịch sử để xác định cấu trúc trường. API margin của tiểu khoản (Rtt, ngưỡng call, dư nợ) BE chưa cung cấp.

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
- Mua chờ về: đọc `pending_receive_qty_01` (T1) và `pending_receive_qty_02` (T2) khi BE bổ sung, dựng `pending_receive_detail`. Chưa có thì đọc tổng `pendReceiveQty` cũ, `pending_receive_detail` để trống.
- `exchange`, `pending_sell_qty`: BE sẽ bổ sung; chưa có thì là `None` (khác 0).

### Tiền

- Tiền chờ về: đọc `pendingReceiveCashT1`, `pendingReceiveCashT2` khi BE bổ sung, dựng `pending_receive_cash_detail`. Chưa có thì đọc tổng `pendingReceiveCashDetail` cũ (một con số, không phải mảng).
- `advance_available` luôn `None`: BE chưa lấy được dữ liệu ứng trước.

Ngày về cụ thể của T1/T2 chờ BE xác nhận, nên `settle_date` hiện để `None`.

### Watchlist

Gắn theo khách (`UserId`), không theo tiểu khoản. Mã được viết hoa, bỏ khoảng trắng và bỏ trùng.

## Dữ liệu cá nhân

- `custName` và `fundAccNo` nằm ở `display_name`, `fund_account_no`, ẩn khỏi `repr`. `to_llm_dict()` luôn loại hai trường này.
- Log chỉ ghi tiểu khoản đã che (`0000011` → `00***11`), không ghi secret, token, tên khách hay số lưu ký.

## Kiểm thử

```bash
# Offline (chạy trong CI)
python -m pytest tests/test_backoffice_client.py tests/test_backoffice_adapter.py -m "not network"

# Gọi BE thật (chạy tay trong mạng nội bộ)
BACKOFFICE_BASE_URL=... BACKOFFICE_CLIENT_ID=... BACKOFFICE_CLIENT_SECRET=... \
BACKOFFICE_TEST_USER_ID=<mã khách test> BACKOFFICE_TEST_ACCOUNT_NO=<tiểu khoản test> \
python -m pytest tests/test_backoffice_client.py -m network
```

Fixtures trong `tests/fixtures/backoffice/` là response thật đã ẩn danh. Không thêm dữ liệu thật của khách vào repo.
