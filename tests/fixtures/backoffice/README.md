# Fixtures API Core Back-office

Response mẫu của API `TVSI.DSA.API`, dựng lại từ response thật trên môi trường BE ngày 18/11/2026.

- **Đã ẩn danh:** tên khách, mã khách, tiểu khoản, số lưu ký, số liệu tiền và khối lượng đều là giá trị giả.
- **Giữ nguyên:** tên trường, kiểu dữ liệu, định dạng số thập phân (`-100001.00`), định dạng thời gian (`asOf` có 7 chữ số lẻ giây, `openedDate` `yyyy-MM-dd`) và cấu trúc envelope `{success, errorCode, message, data}`.
- `positions_new_fields.json`, `balance_new_fields.json`: dạng trường mới BE đã trả (kiểm 02/12/2026): `pendingReceiveQtyT1/T2`, `exchange`, `pendingSellQty`, `pendingReceiveCashT1/T2`.
- `margin.json`: object margin của `/Account/Margin` (dựng theo response thật 01/12/2026, số liệu giả). `error_invalid_account.json`: lỗi `E991` của API margin.

- `verify_token_ok.json`: `/connect/verifyToken` thành công, `data` = `{userId, expiresAt}` (dựng theo response thật 02/12/2026; trước đó BE trả `data:null`). Trường hợp `success:false` dùng chung `error_permission.json`.

Không thêm dữ liệu thật của khách vào thư mục này.
