# MVP nguồn tin tức / tình báo thị trường

Phiên bản đầu tiên của Issue #1707 tập trung vào "thu thập từ nguồn tin tức hợp lệ, lưu trữ cục bộ, bằng chứng có thể truy vấn"; không trộn RSS/Atom vào ngữ nghĩa tìm kiếm theo yêu cầu, và mặc định không thêm trang dư luận riêng.

## Phạm vi tính năng

- Hỗ trợ cấu hình nguồn tin RSS / Atom qua HTTP(S).
- Hỗ trợ nguồn NewsNow dạng HTTP JSON; mặc định có sẵn các nguồn tài chính phổ biến như tin nóng Cailian Press (CLS), cổ phiếu nóng Xueqiu, tin nhanh Wallstreetcn, Jin10 Data và sự kiện Gelonghui.
- Hỗ trợ truy vấn các mẫu RSS/Atom/NewsNow có sẵn, và có thể tạo từ mẫu các nguồn tin có thể kiểm thử, bật/tắt; cũng có thể tạo toàn bộ nguồn mặc định có sẵn chỉ với một thao tác.
- Lưu cấu hình nguồn tin, trạng thái bật, phạm vi (scope) và trạng thái lần lấy dữ liệu gần nhất.
- Các mục lấy về được ghi vào `intelligence_items`, lưu tiêu đề, tóm tắt, URL, nguồn, thời gian đăng, thời gian lấy, thị trường và phạm vi.
- Loại trùng theo URL; mục không có URL dùng khóa dự phòng `no-url:intel:<hash>`.
- Hỗ trợ phạm vi `symbol` / `market` / `sector`, cùng các nhãn thị trường `vn` / `cn` / `hk` / `us` / `jp` / `kr` / `tw` / `global`.
- Lô lấy dữ liệu dùng cơ chế fail-open: một nguồn lỗi không chặn các nguồn khác hay luồng phân tích chính.
- Hỗ trợ dọn dẹp theo retention, tránh kho tin tức tăng trưởng vô hạn.

## Ranh giới bảo mật

URL tùy chỉnh được kiểm tra cơ bản:

- Chỉ cho phép URL `http` / `https` tuyệt đối;
- Cấm URL mang username/password;
- Cấm `localhost`, `.local`, địa chỉ loopback, địa chỉ mạng nội bộ, địa chỉ link-local, địa chỉ dành riêng, dải địa chỉ dùng chung và địa chỉ multicast;
- Ở giai đoạn phân giải và lấy dữ liệu, proxy môi trường bị vô hiệu hóa tường minh (như `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`), tránh vượt qua ranh giới kiểm tra thông qua proxy môi trường;
- Ở giai đoạn kết nối thực tế, kết quả phân giải DNS của host đích sẽ được kiểm tra lại, tránh việc sau khi kiểm tra, kết quả phân giải bị trôi sang địa chỉ bị hạn chế;
- URL cuối cùng sau chuyển hướng cũng được kiểm tra lại;
- Thông báo lỗi sẽ che (redact) các tham số truy vấn phổ biến như `token` / `key` / `secret`.

Ngoài phạm vi rõ ràng: không chống chặn crawler, không giả lập đăng nhập, không lấy Cookie, không crawl trực tiếp các cổng thông tin không được phép.

## Mục cấu hình

```env
NEWS_INTEL_RETENTION_DAYS=30
NEWS_INTEL_FETCH_TIMEOUT_SEC=8
NEWS_INTEL_MAX_ITEMS_PER_SOURCE=50
NEWS_INTEL_AUTO_FETCH_ENABLED=false
NEWSNOW_BASE_URL=https://newsnow.busiyi.world
```

`NEWSNOW_BASE_URL` dùng để ghép thành `GET {NEWSNOW_BASE_URL}/api/s?id=<source_id>`.

`NEWS_INTEL_AUTO_FETCH_ENABLED` mặc định tắt. Khi đặt `true`, phân tích từng mã, phân tích Agent và tổng kết thị trường sẽ chạy một lần làm mới tự động theo kiểu fail-open trước khi đọc kho tin tức cục bộ: nếu thiếu nguồn tin có sẵn thì tự động tạo và bật các nguồn mặc định, các nguồn mặc định có sẵn đã tồn tại nhưng bị tắt sẽ được bật lại, sau đó lấy dữ liệu từ toàn bộ nguồn đang bật và ghi vào `intelligence_items`. Để tránh gửi yêu cầu lặp lại tới trang ngoài cho từng mã cổ phiếu, trong tiến trình đang chạy có thời gian chờ (cooldown) 60 phút; trong thời gian chờ sẽ dùng lại dữ liệu trong kho cục bộ.

**Lưu ý tương thích với phụ thuộc bên ngoài:**

- **Dự án chính thức và hướng dẫn triển khai**: https://github.com/qqhann/newsnow
- **Giá trị mặc định hiện tại** `https://newsnow.busiyi.world` là một instance mẫu công khai, **không phải bản triển khai chính thức**, có các rủi ro sau:
  - Có thể không khả dụng do bảo trì chính thức, giới hạn tốc độ hoặc ngừng dịch vụ
  - Không đảm bảo tính ổn định, độ tin cậy hay độ chính xác của dữ liệu, chỉ dùng để demo và kiểm thử
  - Mọi người dùng đều trỏ tới cùng một instance công khai, có thể bị giới hạn tốc độ
- **Môi trường production đặc biệt khuyến nghị**: tự dựng instance NewsNow hoặc kết nối tới bản triển khai riêng/doanh nghiệp đã xác nhận kiểm soát được, để đảm bảo tính ổn định và độ tin cậy của dữ liệu

**Kiểm tra tương thích hợp đồng (contract) API (bắt buộc làm trước khi triển khai):**

- Xác minh khả năng truy cập cơ bản và định dạng trả về:
  ```bash
  curl -sS "${NEWSNOW_BASE_URL}/api/s?id=cls-hot" | python -c "import sys, json; data=json.load(sys.stdin); assert isinstance(data, dict) and isinstance(data.get('items'), list); print('OK')"
  ```
- Chi tiết tương thích trường có thể tham khảo test tự động: `test_newsnow_source_fetches_json_items`, bao gồm các trường `status`, `id`, `items[].title`, `items[].url`/`mobileUrl`, `items[].pubDate`/`items[].extra.date`, v.v.
- **Instance triển khai không nằm trong phạm vi đảm bảo khi phát hành tự động**; nếu phụ thuộc vào instance mẫu công khai, nhất định phải chạy bước xác minh trên trong môi trường production thực tế trước khi triển khai

## API

Mọi endpoint nằm dưới `/api/v1/intelligence`.

- `POST /sources`: tạo nguồn tin.
- `GET /sources`: truy vấn nguồn tin.
- `GET /sources/templates?market=hk`: truy vấn các mẫu nguồn tin có sẵn.
- `POST /sources/templates/{template_id}`: tạo nguồn tin từ mẫu có sẵn, có thể ghi đè tên, trạng thái bật, phạm vi và mô tả.
- `POST /sources/defaults`: tạo toàn bộ nguồn mặc định có sẵn chỉ với một thao tác; endpoint có tính idempotent, nguồn cùng tên đã tồn tại sẽ trả về `created=false` và không bị chèn lặp. Mặc định nếu không truyền `enabled` thì tạo với `false`; nếu muốn bật mặc định có thể truyền `{ "enabled": true }`.
- `POST /sources/test`: kiểm thử payload, không ghi vào cơ sở dữ liệu.
- `POST /sources/{source_id}/fetch?dry_run=false`: lấy dữ liệu từ một nguồn.
- `POST /sources/fetch-enabled`: lấy dữ liệu theo kiểu fail-open từ toàn bộ nguồn đang bật.
- `GET /items?scope_type=market&market=cn&days=7`: truy vấn các mục tin tức.

Nếu muốn tự động hoàn tất chuỗi "tạo nguồn -> lấy dữ liệu -> ghi vào kho -> phân tích sử dụng" trong `.env` cục bộ, Docker hoặc môi trường chạy khác đã truyền biến môi trường một cách tường minh, hãy đặt:

```env
NEWS_INTEL_AUTO_FETCH_ENABLED=true
```

Công tắc này thể hiện việc người dùng đồng ý rõ ràng cho phép runtime truy cập các nguồn HTTP RSS/Atom/NewsNow bên ngoài đã cấu hình; mặc định tắt là để tránh yêu cầu ra bên ngoài chưa được xác nhận, áp lực lên instance mẫu NewsNow công khai và thay đổi đầu vào prompt phân tích.

> Lưu ý: công tắc này chỉ có hiệu lực khi hiển thị trong biến môi trường của tiến trình thực thi thực tế. `00-daily-analysis.yml` đi kèm mặc định trong repository dùng chiến lược ánh xạ allowlist cho `env`; nếu biến không được liệt kê tường minh trong ánh xạ thì ngay cả khi đặt biến cùng tên trong Variables/Secrets của repository cũng sẽ không được đưa vào môi trường chạy, vì vậy workflow mặc định không tự động nhận công tắc này. Nếu muốn bật tính năng này trong tác vụ phân tích hằng ngày đi kèm repository, hãy thêm tường minh việc truyền biến này trong workflow, hoặc chuyển sang cấu hình biến môi trường trực tiếp khi chạy cục bộ/Docker.

## Nguồn RSS tiếng Việt có sẵn (market=vn)

Repository này mặc định `SUPPORTED_MARKETS=vn`, vì vậy có sẵn các mẫu RSS tài chính tiếng Việt sau. Chúng không cần API key,
là nguồn bằng chứng tin tức trực tiếp nhất cho thị trường Việt Nam. Bổ trợ cho tìm kiếm theo yêu cầu (`src/search_service.py`): ngay cả khi
không cấu hình một API key tìm kiếm nào, chỉ cần đã lấy dữ liệu từ các nguồn này, phân tích từng mã vẫn đọc được bằng chứng về mặt tin tức.

| template_id | Nguồn | Mô tả |
| --- | --- | --- |
| `vn-cafef-chung-khoan` | CafeF | Thị trường chứng khoán |
| `vn-cafef-doanh-nghiep` | CafeF | Doanh nghiệp (mật độ sự kiện theo từng mã cao nhất) |
| `vn-cafef-tai-chinh-ngan-hang` | CafeF | Tài chính ngân hàng |
| `vn-cafef-vi-mo` | CafeF | Vĩ mô đầu tư |
| `vn-vnexpress-kinh-doanh` | VnExpress | Kinh doanh |
| `vn-vietstock-co-phieu` | Vietstock | Cổ phiếu |

⚠️ Vietstock bắt buộc dùng `https://vietstock.vn/741/chung-khoan/co-phieu.rss`;
`https://vietstock.vn/RSS/chung-khoan.rss` trả về HTML chứ không phải RSS, không dùng được.

Cách bật (chọn một):

```bash
# Tạo và bật toàn bộ nguồn mặc định có sẵn chỉ với một lệnh
curl -s -X POST http://127.0.0.1:8765/api/v1/intelligence/sources/defaults \
     -H 'Content-Type: application/json' -d '{"enabled": true}'

# Hoặc đặt NEWS_INTEL_AUTO_FETCH_ENABLED=true trong .env để luồng phân tích tự động tạo nguồn và lấy dữ liệu
```

## Nguồn mặc định NewsNow

NewsNow không phải RSS mà là một nền tảng tổng hợp tin nóng. DSA đọc trực tiếp JSON trả về theo HTTP API của nó, không cần MCP:

```text
GET {NEWSNOW_BASE_URL}/api/s?id=cls-hot
```

PR này trước tiên kết nối các nguồn mặc định liên quan đến tài chính sau, đảm bảo luồng có thể chạy thông từ "cấu hình nguồn -> lấy dữ liệu -> ghi vào kho -> phân tích đọc":

- `cls-hot`: tin nóng Cailian Press (CLS), thiên về cổ phiếu A (Trung Quốc) và các chủ đề nóng.
- `xueqiu-hotstock`: cổ phiếu nóng Xueqiu, thiên về mức độ quan tâm theo từng mã.
- `wallstreetcn-quick`: tin nhanh Wallstreetcn, thiên về vĩ mô, hàng hóa và sự kiện thị trường.
- `jin10`: Jin10 Data, thiên về vĩ mô toàn cầu và sự kiện thị trường nước ngoài.
- `gelonghui`: sự kiện Gelonghui, thiên về ngữ cảnh cổ phiếu Hồng Kông và cổ phiếu khái niệm Trung Quốc niêm yết ở nước ngoài.

Nếu cần thêm các nền tảng trong nước (Trung Quốc), có thể tiếp tục thêm thủ công nguồn NewsNow qua `POST /sources`, với `source_type=newsnow`, `url` điền `https://<your-newsnow>/api/s?id=<source_id>`. Nếu thích RSS hơn, cũng có thể dùng RSSHub hoặc các nguồn RSS hợp lệ khác để tiếp tục kết nối theo `source_type=rss`.

## Đề xuất kết nối tiếp theo

Trên nền tảng phiên bản đầu tiên, luồng phân tích sẽ đọc kho tin tức cục bộ theo kiểu best-effort:

- Phân tích truyền thống từng mã sẽ ưu tiên đọc tin tức có `symbol=<mã-cổ-phiếu>`, và bổ sung tin tức cấp `market` của cùng thị trường; nội dung được nối vào `news_context` sẵn có, và được lưu cùng tóm tắt AnalysisContextPack và `news_content` lịch sử.
- Phân tích Agent cũng tiêm bằng chứng tin tức cục bộ qua `news_context`, tránh việc Agent phải tìm kiếm lại mới thấy được các tin đã lưu trữ.
- Tổng kết thị trường sẽ gộp tin tức cấp `market` của cùng thị trường vào danh sách tin tức thị trường; Prompt, payload có cấu trúc và trường news của báo cáo đều thấy được liên kết nguồn.
- Nếu `NEWS_INTEL_AUTO_FETCH_ENABLED=true`, các điểm vào nêu trên sẽ chạy làm mới tự động kho tin tức cục bộ theo kiểu fail-open trước; làm mới thất bại không chặn phân tích.
- Tính năng lần này chỉ thêm đường tiêu thụ tin tức cục bộ, không đổi tên mô hình, provider/base URL, chiến lược mô hình mặc định, chiến lược fallback, logic dọn dẹp trước `save_context_snapshot` hay ngữ nghĩa cấu hình runtime; tương thích với cấu hình triển khai hiện có, cách rollback là gỡ bỏ điểm vào kết nối tin tức cục bộ hoặc xóa cấu hình/dữ liệu nguồn tin tức cục bộ.

Các PR tiếp theo có thể tiếp tục hoàn thiện NewsNow HTTP provider, phần hiển thị evidence trong báo cáo và điểm vào cài đặt Web/xem báo cáo.

## Tương thích và rollback (Issue #1707)

- Tính năng này không thay đổi ngữ nghĩa của LLM provider bên thứ ba, không thêm nhánh provider/model/base URL/chiến lược mô hình mặc định/định tuyến runtime hay di chuyển cấu hình.
- Rủi ro tương thích mô hình/API trong cảnh báo phát hiện có cấu trúc không xảy ra trong thay đổi lần này: chuỗi tiêm `news_context` chỉ tái sử dụng luồng dựng đầu vào phân tích LLM hiện có (`src/core/pipeline.py`, `src/market_analyzer.py`, `src/analyzer.py`), và không thêm logic ghi `.env`, dọn dẹp trước khi lưu, xóa trắng/điền lại.
- Cách rollback: `revert` PR này; nếu cần hạ cấp cấu hình, chỉ cần tắt và xóa cấu hình nguồn tin tức cục bộ (gồm bảng `sources` và dữ liệu tồn tại trong `intelligence_items`), không ảnh hưởng tới mô hình, provider gốc hay các luồng phân tích lịch sử khác.

## Nội dung có thể tái sử dụng cho mô tả PR (Issue #1707)

- Refs: `#1707`
- Kết luận tương thích: lần này chỉ thêm luồng tiêu thụ tin tức cục bộ, không đổi tên mô hình/provider/base URL/chiến lược mô hình mặc định/chiến lược fallback/logic dọn dẹp trước khi lưu/di chuyển cấu hình runtime. Phần mở rộng `news_context` và `market_review_payload` là nối thêm theo kiểu best-effort, không ảnh hưởng tới hợp đồng (contract) và ranh giới tương thích hiện có.
- Phương án rollback: đường rollback tối thiểu là `revert this PR`; nếu chỉ cần hạ cấp phần kết nối, có thể tắt và dọn dẹp nguồn tin tức cục bộ (`sources` và `intelligence_items`) khi chạy.
