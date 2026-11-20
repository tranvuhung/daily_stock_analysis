# Fixtures API Core Back-office

Response mẫu của API `TVSI.DSA.API`, dựng lại từ response thật trên môi trường BE ngày 18/11/2026.

- **Đã ẩn danh:** tên khách, mã khách, tiểu khoản, số lưu ký, số liệu tiền và khối lượng đều là giá trị giả.
- **Giữ nguyên:** tên trường, kiểu dữ liệu, định dạng số thập phân (`-100001.00`), định dạng thời gian (`asOf` có 7 chữ số lẻ giây, `openedDate` `yyyy-MM-dd`) và cấu trúc envelope `{success, errorCode, message, data}`.
- `positions_new_fields.json`, `balance_new_fields.json`: dạng trường BE đã xác nhận sẽ bổ sung (`pending_receive_qty_01/_02`, `exchange`, `pendingReceiveCashT1/T2`). Tên JSON cuối cùng chờ BE chốt.

Không thêm dữ liệu thật của khách vào thư mục này.
