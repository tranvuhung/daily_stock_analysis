# API tổng hợp nghiên cứu từng mã

Tài liệu này mô tả giai đoạn hợp đồng backend của Issue #2279. Mục tiêu là để workspace `/stocks/:code` sau này tiêu thụ dữ liệu qua một endpoint duy nhất, thay vì để trình duyệt gọi song song rồi ghép các endpoint giá, lịch sử, báo cáo, tin tức, danh mục và giám sát.

## Endpoint

`GET /api/v1/stocks/{stock_code}/profile?history_days=60`

Endpoint trước tiên chuẩn hoá đầu vào thành canonical code. Chuỗi giá realtime, lịch sử và báo cáo dùng canonical code; với các bản ghi intelligence và monitor có thể đã được entry point cũ lưu theo bí danh, khi đọc sẽ mở rộng ra tập mã tương đương sẵn có trong repository và khử trùng lặp theo ID:

- Mã Việt Nam: `HPG`, `HPG.VN`, `vnHPG` đều quy về `HPG`; chứng chỉ quỹ (`FUEVN100`) và chỉ số (`VNINDEX`) giữ nguyên dạng chuẩn. Mã ngoài thị trường Việt Nam (A-share / HK / US / JP / KR / TW) không còn được hỗ trợ và bị từ chối. Các đoạn bên dưới nhắc tới bí danh đa thị trường là mô tả lịch sử.

Response gồm sáu khối độc lập `quote`, `history`, `research`, `intelligence`, `portfolio`, `monitors`, cùng phần tổng hợp `evidence_quality` ở cấp trên cùng. `status` của mỗi khối chỉ cho phép:

| Trạng thái | Ngữ nghĩa |
| --- | --- |
| `fresh` | Request lần này lấy được dữ liệu dùng được; không có nghĩa mọi nguồn bên ngoài có cùng múi giờ hay tần suất làm mới |
| `partial` | Thông tin cốt lõi vẫn dùng được, nhưng có giới hạn rõ ràng, ví dụ chỉ có danh sách báo cáo mà thiếu chi tiết, hoặc quan hệ danh mục chỉ đến từ cache |
| `unavailable` | Lần này không có dữ liệu dùng được; nguyên nhân được trả về dưới dạng code `limitations` ổn định, không làm lộ exception gốc hay khoá bí mật |

Bất kỳ khối tuỳ chọn nào thất bại cũng không làm các khối khác biến mất. Ví dụ khi quote thất bại, báo cáo lịch sử, ResearchArtifact có cấu trúc, symbol intelligence và quy tắc giám sát vẫn có thể trả về; khi chi tiết báo cáo mới nhất thất bại, `research.recent_reports` vẫn được giữ, `structured_report` là `null` và được đánh dấu `latest_report_detail_unavailable`.

## Nguồn dữ liệu và ranh giới

- quote/history: dùng lại `StockService`, không thêm bộ lấy dữ liệu mới.
- research: dùng lại `HistoryService` và builder `ResearchArtifact` của #2291. Truy vấn báo cáo truyền market hint mà entry point hồ sơ đã phân giải xuống tầng sinh ứng viên của `HistoryService`: chỉ giữ lại bí danh số trần mà khi phân giải không có gợi ý vẫn xác nhận được là thuộc thị trường hiện tại; ví dụ `600519` vẫn tương thích với bản ghi cũ của cổ phiếu A (Trung Quốc), `005930` tương thích với báo cáo cũ đã được đăng ký duy nhất là cổ phiếu Hàn Quốc, còn mã cổ phiếu A (Trung Quốc) tường minh `SZ000660` trùng dạng với cổ phiếu Hàn Quốc sẽ không truy vấn `000660` trần. Truy vấn Nhật / Hàn / Đài Loan giữ hậu tố sàn và các mã số trần cũ khác đã xác nhận cùng thị trường, nhưng không mở rộng bí danh có thể trúng bản ghi lịch sử của thị trường khác; khi giới hạn theo thị trường mà danh sách ứng viên rỗng thì trả về trang rỗng ngay, không thoái lui thành truy vấn không lọc. Artifact đồng thời dùng lại ngữ cảnh của chi tiết lịch sử, raw result và fallback snapshot cơ bản độc lập, giữ lại bằng chứng chuyên biệt về báo cáo tài chính, cổ tức và cấu trúc thị trường cùng source count của chúng.
- Ranh giới import của service: router của `api.v1` chuyển sang export trễ, nên `StockProfileService -> ResearchArtifact schema` không kích hoạt ngược toàn bộ API endpoints. CLI, script độc lập và kiểm thử đơn vị có thể import trực tiếp profile service mà không cần import `api.app` trước.
- intelligence: dùng lại truy vấn symbol scope của `IntelligenceService`, và tương thích với canonical, tiền tố/hậu tố sàn, tiền tố/hậu tố cổ phiếu Hồng Kông, chữ hoa thường lẫn lộn, cùng bí danh lịch sử số trần giới hạn theo thị trường Nhật / Hàn / Đài Loan; mã trần mơ hồ không thể phân giải về thị trường hiện tại khi không có gợi ý sẽ không đi vào truy vấn `global`. Bí danh truy vấn được khử trùng lặp theo casefold identity, bộ lọc symbol-only không phân biệt hoa thường của repository đảm bảo tương thích chữ hoa thường lịch sử, tránh count/select lặp lại. Khi bất kỳ truy vấn bí danh/thị trường nào thất bại, khối giữ limitation partial; kể cả khi các truy vấn còn lại thành công nhưng rỗng, cũng không báo nhầm là đã xác nhận không có tin tức.
- portfolio: chỉ đọc `PortfolioRepository.list_cached_position_identities()`, và dùng market riêng của từng vị thế trong cache để phân giải mã trần cũ; chỉ khi market khớp với danh tính hồ sơ mới tính là đang nắm giữ. Không vì mở trang từng mã mà kích hoạt định giá realtime hay ghi snapshot, nên trạng thái cố định là `partial` và kèm `cached_positions_only`.
- monitors: dùng lại `AlertService.list_rules()`, tổng hợp phân trang bằng bộ lọc symbol không phân biệt hoa thường và khử trùng lặp các quy tắc `single_symbol` dưới canonical code cùng các bí danh lịch sử tương đương. Vì mục tiêu cảnh báo hiện có không có trường market riêng, hồ sơ Nhật / Hàn / Đài Loan sẽ không truy vấn bí danh số trần có thể trùng dạng với A/HK, tránh quy nhầm quy tắc giữa các thị trường.

Giai đoạn này không thêm route/trang Web, không nối các entry point Home/Watchlist/Screening/Portfolio/Report, cũng không bao gồm sự kiện lịch. PR Web sau này phải tiêu thụ endpoint này và render trạng thái từng khối riêng; không được khôi phục lại việc tổng hợp trang bằng nhiều request. Sự kiện lịch sẽ được mở rộng thành một khối độc lập sau khi hợp đồng của #2307 được merge.

## Rollback

Revert PR này là gỡ được schema, service, endpoint, kiểm thử và tài liệu của profile. Không có bước di chuyển cơ sở dữ liệu, thay đổi cấu hình hay dọn dẹp dữ liệu.
