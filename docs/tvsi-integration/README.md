# Tích hợp DSA với hệ thống TVSI

Tài liệu cho việc đưa DSA vào hệ thống công ty chứng khoán TVSI: tích hợp API Core Back-office và cung cấp API theo khách cho iTrade.

| Tài liệu | Dành cho | Nội dung |
|---|---|---|
| [Tích hợp Core Back-office TVSI](backoffice-integration.md) | Đội DSA, vận hành | Cấu hình, quy ước API BE, mã lỗi, chuẩn hoá dữ liệu, xác thực khách, đồng bộ danh mục / watchlist / margin, API theo khách `/dsa/v1/*`, kiểm thử |
| [Đặc tả Frontend iTrade cho API `/dsa/v1`](dsa-customer-api-frontend-spec.md) | Đội Frontend / App iTrade | Xác thực, endpoint, màn hình đề xuất, quy tắc hiển thị, miễn trừ trách nhiệm, nghiệm thu, điều kiện phát hành |

Quy tắc số tài khoản TVSI (`UserId` 6 số, `AccountNo` hậu tố `1` / `6`): `AGENTS.md` mục 7.1.
