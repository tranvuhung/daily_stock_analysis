# Trung tâm cảnh báo thời gian thực

Tài liệu này ghi lại baseline vận hành, hợp đồng dữ liệu, phạm vi triển khai theo từng giai đoạn và ranh giới tương thích của Trung tâm cảnh báo thuộc Issue #1202.

## Baseline hiện tại

Cảnh báo lúc chạy hiện được điều phối thống nhất bởi worker nền trong `src/services/alert_worker.py`; phần đánh giá rule bên dưới tái sử dụng mô hình rule EventMonitor trong `src/services/alert_service.py` và `src/agent/events.py`.

- Điểm vào cấu hình: `AGENT_EVENT_MONITOR_ENABLED`, `AGENT_EVENT_MONITOR_INTERVAL_MINUTES`, `AGENT_EVENT_ALERT_RULES_JSON`.
- Điểm vào chạy: `main.py` đăng ký tác vụ nền `agent_event_monitor` ở chế độ schedule (trong process Web/API thì do runtime scheduler đăng ký; khi chưa bật `SCHEDULE_ENABLED` vẫn chạy ở chế độ "chỉ tác vụ nền"); mỗi lượt, worker nền đọc các active rules đã lưu bền vững, đồng thời vẫn tương thích legacy `AGENT_EVENT_ALERT_RULES_JSON`.
- Gửi thông báo: sau khi kích hoạt, tái sử dụng `NotificationService.send(..., route_type="alert")`, tiếp tục tuân theo cấu hình định tuyến alert của gateway thông báo.
- Kiểm tra cấu hình Web/System: `src/services/system_config_service.py` kiểm tra JSON và ngữ nghĩa rule của `AGENT_EVENT_ALERT_RULES_JSON`.

Runtime hiện hỗ trợ ba loại rule:

| `alert_type` | Trường hướng | Trường ngưỡng | Ngữ nghĩa hiện tại |
| --- | --- | --- | --- |
| `price_cross` | `direction`: `above` / `below` | `price` | Giá realtime vượt lên hoặc thủng xuống một mức giá cố định |
| `price_change_percent` | `direction`: `up` / `down` | `change_pct` | Mức tăng/giảm realtime đạt tỷ lệ phần trăm chỉ định |
| `volume_spike` | - | `multiplier` | Khối lượng mới nhất vượt bội số chỉ định so với khối lượng trung bình 20 phiên gần nhất |

Các loại như `sentiment_shift`, `risk_flag`, `custom` chỉ là chỗ giữ chỗ cho mở rộng trong tương lai; runtime hiện tại không chấp nhận các loại này làm rule có thể thực thi.

## Tương thích cấu hình legacy

`AGENT_EVENT_ALERT_RULES_JSON` tiếp tục được giữ lại làm nguồn rule runtime legacy; không tự động di chuyển, xoá, ghi đè hay sửa cấu hình `.env` / Web sẵn có của người dùng.

- Chuỗi rỗng hoặc mảng rỗng nghĩa là chưa cấu hình rule legacy; chế độ schedule vẫn đăng ký worker nền để các active rules lưu bền vững do API tạo về sau được đánh giá mà không cần khởi động lại.
- Khi lưu cấu hình Web/System sẽ kiểm tra nghiêm ngặt: JSON không hợp lệ, thiếu trường, hướng không hợp lệ, ngưỡng không hợp lệ hoặc unsupported rule type đều phải trả lỗi cấu hình.
- Khi nạp lúc chạy, cho phép bỏ qua từng rule không hợp lệ, các rule hợp lệ còn lại tiếp tục hoạt động, tránh để một cấu hình đơn lẻ làm hỏng toàn bộ process schedule.
- Worker hiện dùng fingerprint trong process để tránh thông báo lặp khi điều kiện kích hoạt kéo dài; đây không phải mô hình cooldown của Trung tâm cảnh báo, và không cung cấp trạng thái cooldown liên process hay sau khi khởi động lại.

## Hợp đồng dữ liệu

Các hợp đồng dưới đây dùng để căn chỉnh triển khai API, worker, Web và lưu trữ từ P1 trở đi. P0 chỉ định nghĩa trường và ranh giới ngữ nghĩa, không có nghĩa là các thực thể lưu bền vững này đã tồn tại.

### `alert_rule`

Rule cảnh báo có thể quản lý.

| Trường | Mô tả |
| --- | --- |
| `id` | ID rule; rule JSON legacy ở P0 không có ID lưu bền vững |
| `name` | Tên dễ đọc cho người dùng; nếu không cung cấp có thể sinh từ loại rule và mục tiêu |
| `target_scope` | Phạm vi mục tiêu, ví dụ single symbol, watchlist, portfolio, market |
| `target` | Mã mục tiêu hoặc tham chiếu mục tiêu, ví dụ mã cổ phiếu, watchlist ID, portfolio ID |
| `alert_type` | Loại rule; P1 ban đầu chỉ cho phép `price_cross`, `price_change_percent`, `volume_spike` |
| `parameters` | Tham số rule, ví dụ `direction`, `price`, `change_pct`, `multiplier` |
| `severity` | Mức độ cảnh báo, ví dụ info, warning, critical |
| `enabled` | Có bật hay không |
| `cooldown_policy` | Chính sách cooldown; P0 chỉ định nghĩa trường, đến P4 mới triển khai ngữ nghĩa thực thi |
| `notification_policy` | Chính sách thông báo; mặc định tái sử dụng định tuyến alert của `NotificationService` |
| `source` | Nguồn tạo, ví dụ legacy_env, web, api, import |
| `created_at` / `updated_at` | Thời điểm tạo và cập nhật |

### `alert_trigger`

Một lần kích hoạt rule thực tế hoặc có thể ghi nhận.

| Trường | Mô tả |
| --- | --- |
| `id` | ID bản ghi kích hoạt |
| `rule_id` | ID rule tương ứng; rule legacy env có thể ghi tham chiếu tạm |
| `target` | Mục tiêu thực tế được kích hoạt |
| `observed_value` | Giá trị quan sát, ví dụ giá hiện tại, % tăng/giảm, bội số khối lượng |
| `threshold` | Ngưỡng kích hoạt |
| `reason` | Lý do kích hoạt dễ đọc |
| `data_source` | Nguồn dữ liệu hoặc provider |
| `data_timestamp` | Thời điểm của dữ liệu; nếu thiếu thì không được giả mạo thành thời điểm hiện tại |
| `triggered_at` | Thời điểm kích hoạt |
| `status` | Trạng thái kích hoạt, ví dụ triggered, skipped, degraded, failed |
| `diagnostics` | Thông tin chẩn đoán đã được che dữ liệu nhạy cảm |

### `alert_notification`

Một lần thử gửi thông báo tương ứng với một lần kích hoạt.

| Trường | Mô tả |
| --- | --- |
| `id` | ID lần thử gửi thông báo |
| `trigger_id` | ID bản ghi kích hoạt tương ứng |
| `channel` | Kênh thông báo |
| `attempt` | Lần thử thứ mấy |
| `success` | Có thành công hay không |
| `error_code` | Mã lỗi có cấu trúc |
| `retryable` | Có nên thử lại hay không |
| `latency_ms` | Thời gian xử lý |
| `diagnostics` | Chẩn đoán gửi đã che dữ liệu nhạy cảm, không được chứa token, URL webhook đầy đủ, mật khẩu email hay bot secret |
| `created_at` | Thời điểm thử |

### `alert_cooldown`

Trạng thái cooldown theo chiều rule hoặc mục tiêu.

| Trường | Mô tả |
| --- | --- |
| `rule_id` | ID rule tương ứng |
| `target` | Mục tiêu cooldown |
| `severity` | Chiều mức độ (tuỳ chọn) |
| `last_triggered_at` | Thời điểm kích hoạt gần nhất |
| `cooldown_until` | Thời điểm hết cooldown |
| `reason` | Lý do cooldown |
| `state` | Trạng thái hiện tại, ví dụ active, expired |
| `updated_at` | Thời điểm cập nhật |

## Đánh giá phương án lưu trữ

Repository hiện đã có tầng lưu trữ SQLite và phân tầng repository/service:

- `src/storage.py` quản lý kết nối SQLite, các model ORM SQLAlchemy và `DatabaseManager`.
- `src/repositories/` chứa tầng truy cập dữ liệu, ví dụ `PortfolioRepository`.
- `src/services/` chứa tầng dịch vụ nghiệp vụ, ví dụ `PortfolioService`, `PortfolioRiskService`.
- Đường dẫn cơ sở dữ liệu mặc định theo cấu hình hiện có, thường là `data/stock_analysis.db`.

Khi P1/P2 triển khai lưu bền vững cảnh báo, khuyến nghị ưu tiên tái sử dụng mô hình trên: định nghĩa model ORM alert ở tầng storage, đóng gói CRUD và truy vấn ở tầng repository, xử lý kiểm tra rule, trạng thái đánh giá, kết quả thông báo và ngữ nghĩa cooldown ở tầng service. P0 không tạo bảng mới, không thay đổi cơ sở dữ liệu hiện có.

Nếu PR sau này cần thay đổi schema, bắt buộc đồng thời nêu:

- Khởi tạo idempotent: khởi động lại nhiều lần hoặc chạy khởi tạo lặp lại không được phá hỏng dữ liệu đã có.
- Tương thích ngược: khi chưa cấu hình Trung tâm cảnh báo thì không ảnh hưởng đến phân tích hằng ngày, hỏi đáp cổ phiếu, thông báo, tổng kết thị trường và chức năng danh mục.
- Hướng dẫn rollback: cách rollback tối thiểu ít nhất phải gồm revert PR; nếu đã tạo bảng hoặc index mới, cần nêu có giữ dữ liệu hay không và cách dọn thủ công.
- Ranh giới di chuyển dữ liệu: không được tự động di chuyển, xoá hay ghi đè `AGENT_EVENT_ALERT_RULES_JSON`, trừ khi người dùng chủ động thực hiện thao tác import.

## P1 Alert API MVP

P1 bổ sung Alert API và schema phía backend, chốt hợp đồng API tối thiểu của Trung tâm cảnh báo, chưa kết nối trang Web hay worker nền.

- File API mới: `api/v1/endpoints/alerts.py`.
- File schema mới: `api/v1/schemas/alerts.py`.
- Phạm vi API:
  - `GET /api/v1/alerts/rules`
  - `POST /api/v1/alerts/rules`
  - `GET /api/v1/alerts/rules/{rule_id}`
  - `PATCH /api/v1/alerts/rules/{rule_id}`
  - `DELETE /api/v1/alerts/rules/{rule_id}`
  - `POST /api/v1/alerts/rules/{rule_id}/enable`
  - `POST /api/v1/alerts/rules/{rule_id}/disable`
  - `POST /api/v1/alerts/rules/{rule_id}/test`
  - `GET /api/v1/alerts/triggers`
  - `GET /api/v1/alerts/notifications`
- Phiên bản đầu vẫn chỉ hỗ trợ `price_cross`, `price_change_percent`, `volume_spike`; các loại tương lai như `sentiment_shift`, `risk_flag`, `custom` trả lỗi unsupported có cấu trúc.
- Endpoint `test` chỉ thực hiện đánh giá dry-run một lần, không gửi thông báo, không ghi bản ghi kích hoạt thật hay notification attempt.
- `cooldown_policy` / `notification_policy` ở P1 chỉ là trường dự trữ: API có thể lưu và trả về các cấu hình opaque này nhưng không thực thi ngữ nghĩa cooldown hay thông báo tuỳ chỉnh.
- Response API phải được che dữ liệu nhạy cảm, không trả lại token, URL webhook đầy đủ, mật khẩu email, cookie, bot secret.
- `AGENT_EVENT_ALERT_RULES_JSON` tiếp tục được giữ làm điểm vào cấu hình legacy; P1 không tự động di chuyển, xoá, ghi đè hay sửa cấu hình legacy.

P1 không làm:

- Không thêm trang, route hay mục sidebar Trung tâm cảnh báo trên Web.
- Không để worker schedule nạp active rules lưu bền vững, cũng không triển khai gộp/khử trùng giữa rule lưu bền vững và JSON legacy.
- Không triển khai ghi `alert_trigger` / `alert_notification` thật; P1 chỉ cung cấp endpoint truy vấn và cấu trúc bảng.
- Không triển khai ngữ nghĩa thực thi `alert_cooldown`.
- Không triển khai rule cảnh báo MACD, KDJ, CCI, RSI, rủi ro danh mục hay Market Light.

## P2 Worker đánh giá cảnh báo

P2 chuyển runtime schedule từ việc dựng `EventMonitor` legacy một lần khi khởi động sang worker nền đánh giá active rules lưu bền vững và rule JSON legacy ở mỗi lượt.

- `AGENT_EVENT_MONITOR_ENABLED` tiếp tục là công tắc tổng, tên tác vụ nền vẫn là `agent_event_monitor`.
- Mỗi lượt, worker đọc các `alert_rules` có `enabled=true` trong DB và phân tích lại `AGENT_EVENT_ALERT_RULES_JSON`; rule mới tạo qua API không cần khởi động lại process schedule.
- Rule DB và rule legacy được khử trùng theo `target_scope + target + alert_type + canonical(parameters)`, khi xung đột thì rule DB được ưu tiên; cấu hình legacy không bị tự động di chuyển, xoá hay sửa.
- Mỗi rule được đánh giá độc lập, một rule lỗi chỉ ghi trạng thái đánh giá `failed`, không ảnh hưởng các rule khác trong cùng lượt hay luồng phân tích chính.
- Ở P2, `alert_triggers` dùng để ghi lịch sử đánh giá tối thiểu: `triggered`, `skipped`, `degraded`, `failed`; trường hợp bình thường `not_triggered` không ghi lịch sử, tránh việc polling làm phình bảng.
- Thiếu giá realtime, thiếu trường hoặc tình huống không thể đánh giá được ghi `skipped`; dữ liệu ngày không khả dụng hoặc cấu trúc không đầy đủ được ghi `degraded`; thông tin chẩn đoán được che dữ liệu nhạy cảm.
- Sau khi kích hoạt vẫn gọi `NotificationService.send(..., route_type="alert")`; fingerprint trong process chỉ tránh thông báo lặp khi điều kiện kích hoạt kéo dài, không thực thi `cooldown_policy`.

P2 không làm:

- Không thêm trang, route hay mục sidebar Trung tâm cảnh báo trên Web.
- Không ghi `alert_notifications`, không ghi notification attempt theo từng kênh.
- Không triển khai ngữ nghĩa thực thi `alert_cooldown`, `cooldown_policy` hay `notification_policy`.
- Không triển khai rule cảnh báo MACD, KDJ, CCI, RSI, rủi ro danh mục hay Market Light.

## P3 Web Trung tâm cảnh báo MVP

P3 thêm điểm vào Trung tâm cảnh báo `/alerts` trong WebUI, cho phép người dùng quản lý ba loại rule runtime hiện tại mà không cần sửa trực tiếp JSON legacy.

- Sidebar thêm mục "Cảnh báo"; trang hỗ trợ danh sách rule, phân trang, lọc theo trạng thái bật/tắt và lọc theo loại rule.
- Form tạo rule chỉ hỗ trợ phạm vi mục tiêu `single_symbol` và ba loại rule hiện đã có thể thực thi:
  - `price_cross`: `direction` là `above` / `below`, và điền `price`.
  - `price_change_percent`: `direction` là `up` / `down`, và điền `change_pct`.
  - `volume_spike`: điền `multiplier`.
- Thao tác trên rule hỗ trợ bật, tắt, xoá và test dry-run một lần.
- Test dry-run chỉ hiển thị các trường đã khai báo trong `AlertRuleTestResponse`: ID rule, trạng thái, có kích hoạt hay không, giá trị quan sát và thông điệp; các trường chẩn đoán mở rộng như `threshold`, `data_source`, `data_timestamp` chỉ hiển thị sau khi schema backend công khai rõ ràng.
- Lịch sử kích hoạt hiển thị các bản ghi `triggered`, `skipped`, `degraded`, `failed` mà worker P2 đã ghi; trường hợp bình thường `not_triggered` vẫn không được ghi vào lịch sử.
- Khu vực lần thử gửi thông báo chỉ truy vấn `GET /api/v1/alerts/notifications` hiện có; do runtime P2 không ghi notification attempt theo từng kênh, hiện thường hiển thị trạng thái rỗng "chưa có bản ghi lần thử gửi thông báo", không suy diễn trạng thái kích hoạt thành kết quả gửi thông báo.
- Trang Web không cung cấp chỗ sửa `AGENT_EVENT_ALERT_RULES_JSON`, không tự động di chuyển, xoá hay sửa cấu hình legacy.

P3 không làm:

- Không thêm hay sửa API, schema, storage hoặc hành vi worker phía backend.
- Không triển khai sửa rule, lọc nâng cao theo target/source, mục tiêu watchlist/portfolio, rule chỉ báo kỹ thuật hay liên kết Market Light.
- Không thực thi `cooldown_policy` / `notification_policy`, không ghi `alert_notifications`.

## P4 Kết quả thông báo và cooldown lưu bền vững

P4 giúp các lần kích hoạt cảnh báo thật có kết quả thông báo có thể dùng để chẩn đoán lỗi, đồng thời cho các rule lưu bền vững tạo qua Alert API có trạng thái cooldown nghiệp vụ được giữ nguyên sau khi khởi động lại.

- Lịch sử `triggered` của rule lưu bền vững trong DB được khử trùng theo cùng một điểm dữ liệu dựa trên `rule_id + target + data_source + data_timestamp`: cùng một sự kiện kích hoạt chỉ giữ một bản ghi `alert_triggers` sớm nhất, các lượt polling lặp lại trúng điều kiện sẽ tái sử dụng bản ghi kích hoạt đã có; khi thiếu `data_timestamp` thì không khử trùng, tránh gộp nhầm các điểm dữ liệu không chứng minh được là cùng nguồn. Kể cả khi sau đó bị cooldown hoặc bộ giảm nhiễu thông báo chặn, vẫn ghi lần thử thông báo tương ứng hoặc trạng thái chặn synthetic qua `alert_notifications`.
- `alert_notifications` ghi notification attempt thật theo từng kênh, gồm `channel`, `success`, `error_code`, `retryable`, `latency_ms` và `diagnostics` đã che dữ liệu nhạy cảm.
- Các trạng thái không phải gửi qua kênh được ghi bằng synthetic channel:
  - `__cooldown__`: bị chặn bởi cooldown nghiệp vụ cảnh báo, `error_code="cooldown_active"`.
  - `__cooldown_read_failed__`: sau khi đọc trạng thái cooldown lưu bền vững thất bại, worker tạm thời chặn dự phòng trong process, `error_code="cooldown_read_failed"`.
  - `__noise_suppressed__`: bị chặn bởi bộ giảm nhiễu của hạ tầng thông báo, `error_code="noise_suppressed"`.
  - `__no_channel__`: định tuyến alert không khớp kênh thông báo khả dụng nào.
  - `__dispatch__`: fallback hoặc ngoại lệ ở cấp điều phối thông báo.
- Phân tầng cooldown:
  - Đường xử lý bình thường của rule lưu bền vững trong DB dùng `alert_cooldowns` làm cooldown nghiệp vụ cảnh báo, không còn do fingerprint trong process của worker quyết định; chỉ khi đọc trạng thái cooldown lưu bền vững thất bại mới tạm dùng fingerprint trong process để ngăn cùng một rule bị thông báo lặp mỗi lượt trong lúc DB gặp sự cố.
  - Rule legacy `AGENT_EVENT_ALERT_RULES_JSON` tiếp tục dùng fingerprint trong process của worker, không ghi `alert_cooldowns`.
  - `notification_noise.py` vẫn là lưới an toàn toàn cục ở tầng hạ tầng thông báo; nó không phải cooldown nghiệp vụ cảnh báo, và khi nó chặn thì không ghi hay kéo dài `alert_cooldowns`.
- `cooldown_policy.cooldown_seconds` của rule DB được chuẩn hoá thành số nguyên không âm; khi thiếu dùng cooldown nghiệp vụ mặc định 24 giờ, `0` nghĩa là tắt cooldown nghiệp vụ của DB.
- `GET /api/v1/alerts/rules` trả về tóm tắt chỉ đọc `last_triggered_at` / `cooldown_until` / `cooldown_active`; `cooldown_active` do backend tính theo cùng ngữ nghĩa thời gian cooldown, Web không tự phân tích chuỗi ISO naive trong trình duyệt để suy ra trạng thái.
- Web Trung tâm cảnh báo chỉ hiển thị chỉ đọc trạng thái cooldown và kết quả thông báo, không cung cấp form sửa cooldown policy.

P4 không làm:

- Không thêm rule cảnh báo chỉ báo kỹ thuật, danh mục, cổ phiếu theo dõi, portfolio, watchlist hay Market Light.
- Không triển khai cooldown gộp liên rule ở cấp target; việc gộp ở cấp mục tiêu để lại cho giai đoạn liên kết danh mục/thị trường.
- Không viết lại gateway kênh thông báo; `NotificationService.send()` tiếp tục giữ tương thích trả về boolean, kết quả có cấu trúc được cung cấp qua interface tương thích mới.
- Không tự động di chuyển, xoá hay sửa legacy `AGENT_EVENT_ALERT_RULES_JSON`.

## P5 Rule chỉ báo kỹ thuật

P5 bổ sung rule chỉ báo kỹ thuật trên dữ liệu ngày vào chuỗi đánh giá hiện có gồm Alert API, Web Trung tâm cảnh báo và `src/services/alert_worker.py`. Rule vẫn được ghi vào `alert_rules`; kích hoạt, hạ cấp, thất bại, kết quả thông báo và cooldown lưu bền vững tiếp tục tái sử dụng ngữ nghĩa `alert_triggers`, `alert_notifications` và `alert_cooldowns` của P2-P4.

Các `alert_type` và `parameters` được P5 hỗ trợ:

| alert_type | parameters | Ngữ nghĩa kích hoạt |
| --- | --- | --- |
| `ma_price_cross` | `direction=above|below`, `window` mặc định `20`, số nguyên `[2,250]` | close cắt lên/cắt xuống MA(window) tại cạnh chuyển trạng thái |
| `rsi_threshold` | `direction=above|below`, `period` mặc định `12`, số nguyên `[2,250]`, `threshold` bắt buộc và trong `0..100` | RSI cắt lên/cắt xuống ngưỡng tại cạnh chuyển trạng thái |
| `macd_cross` | `direction=bullish_cross|bearish_cross`, `fast_period=12`, `slow_period=26`, `signal_period=9`, đều trong `[2,250]` và `fast_period < slow_period` | DIF/DEA giao cắt vàng/giao cắt tử thần tại cạnh chuyển trạng thái |
| `kdj_cross` | `direction=bullish_cross|bearish_cross`, `period=9`, `k_period=3`, `d_period=3`, đều trong `[2,250]` | K/D giao cắt vàng/giao cắt tử thần tại cạnh chuyển trạng thái |
| `cci_threshold` | `direction=above|below`, `period` mặc định `14`, số nguyên `[2,250]`, `threshold` bắt buộc và là số hữu hạn | CCI cắt lên/cắt xuống ngưỡng tại cạnh chuyển trạng thái |

Quy tắc đánh giá:

- Phiên bản đầu thống nhất dùng close của nến ngày, không dùng dữ liệu phút.
- Kích hoạt theo cạnh chỉ so sánh hai nến ngày đã đóng gần nhất; nếu không phải cạnh chuyển nhưng level hiện tại đã thoả ngưỡng thì vẫn trả `not_triggered`, tránh việc ngày đầu tạo rule báo nhầm trạng thái lịch sử thành lần kích hoạt mới.
- Kích hoạt theo cạnh bao gồm trường hợp nến trước vừa đúng bằng ngưỡng hoặc trục 0: `above` / `bullish_cross` dùng `prev <= threshold < current`, `below` / `bearish_cross` dùng `prev >= threshold > current`.
- Partial bar chỉ dùng heuristic theo múi giờ local của server: khi giờ local hiện tại trước 16:00, dòng cuối cùng có ngày bằng hôm nay theo giờ local hoặc không xác định được ngày đều bị loại bỏ một cách thận trọng; không phân biệt múi giờ thị trường hay lịch giao dịch của cổ phiếu A (Trung Quốc), cổ phiếu Hồng Kông, cổ phiếu Mỹ. Baseline giai đoạn thị trường của Issue #1386 P0 tạm thời chưa áp dụng cho rule chỉ báo kỹ thuật; việc xác định chính xác partial bar cho cảnh báo để lại cho giai đoạn sau.
- `src/services/alert_indicators.py` tự chuẩn hoá OHLCV và tính MA, RSI, MACD, KDJ, CCI, không phụ thuộc MA5/MA10/MA20 do fetcher tính sẵn.
- RSI dùng Wilder's EMA / SMMA: `avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()`, `avg_loss` tương tự, không dùng rolling SMA.
- MACD dùng `EMA(fast_period) - EMA(slow_period)` để ra DIF, DEA là `EMA(signal_period)` của DIF; giao cắt vàng/tử thần so sánh việc DIF-DEA cắt qua 0 tại cạnh chuyển trạng thái.
- KDJ dùng giá cao nhất/thấp nhất của `period` ngày gần nhất để tính RSV, và dùng EMA với `alpha=1/k_period`, `alpha=1/d_period` để ra K/D; giao cắt vàng/tử thần so sánh việc K-D cắt qua 0 tại cạnh chuyển trạng thái.
- CCI dùng giá điển hình `(high + low + close) / 3`, tính theo trung bình `period` ngày và độ lệch tuyệt đối trung bình: `(TP - MA(TP)) / (0.015 * mean_deviation)`.
- `compute_required_bars(alert_type, params)` định nghĩa số closed bars hợp lệ tối thiểu: MA=`window+1`, RSI=`period+1`, MACD=`slow_period+signal_period+1`, KDJ=`period+k_period+d_period+1`, CCI=`period+1`.
- Số ngày cần lấy dùng `requested_days = min(max(required_bars * 3, required_bars + 30), 365)`; API từ chối tổ hợp chu kỳ có `required_bars > 365`, tránh tạo rule vĩnh viễn thiếu mẫu; trong cùng một lượt worker, dữ liệu ngày được cache theo `(stock_code, requested_days)` và giải phóng khi lượt kết thúc.
- Thiếu dữ liệu, thiếu cột hoặc số mẫu hợp lệ ít hơn `required_bars` thì ghi `degraded`; lỗi nguồn dữ liệu theo cùng ngữ nghĩa với `volume_spike`, trả `evaluation_error` / `failed`, không gửi thông báo.

Ranh giới tương thích:

- `AGENT_EVENT_ALERT_RULES_JSON` vẫn là đường JSON legacy, chỉ hỗ trợ ba loại rule `price_cross`, `price_change_percent`, `volume_spike`; chỉ báo kỹ thuật P5 chỉ được tạo qua Alert API / Web.
- Không mở rộng `AlertType` legacy hay `_RUNTIME_SUPPORTED_ALERT_TYPES` của `src/agent/events.py`.
- Lỗi tham số khi tạo/cập nhật ở P5 theo hợp đồng lỗi Alert API hiện có: HTTP 400 + `validation_error`; loại unsupported trả HTTP 400 + `unsupported_alert_type`.
- Web Trung tâm cảnh báo chỉ mở rộng form tạo hiện có, hiển thị danh sách, lọc theo loại và test dry-run, không thêm trình sửa rule; test dry-run không ghi lịch sử kích hoạt, và response API vẫn giữ ba trạng thái `triggered` / `not_triggered` / `evaluation_error`, trạng thái `degraded` do worker ghi được xem qua lịch sử kích hoạt.
- Sau khi rollback PR P5, các bản ghi rule chỉ báo kỹ thuật đã tạo trong cơ sở dữ liệu vẫn được giữ lại; code cũ gặp `alert_type` unsupported ở giai đoạn worker nạp rule sẽ skip, không ảnh hưởng ba loại rule legacy tiếp tục chạy. Nếu cần dọn dẹp, maintainer cần xác nhận rồi xoá thủ công các bản ghi `alert_rules` liên quan.

P5 không làm:

- Không hỗ trợ histogram MACD mở rộng/thu hẹp.
- Không hỗ trợ rule vùng quá mua/quá bán của KDJ.
- Không hỗ trợ giao cắt hai đường MA với nhau.
- Không hỗ trợ dữ liệu phút, xác định chính xác theo lịch thị trường hay partial bar chính xác theo múi giờ đa thị trường.
- Không hỗ trợ rule chỉ báo kỹ thuật trong legacy `AGENT_EVENT_ALERT_RULES_JSON`.
- Không đưa vào DSL, rule engine, bảng cơ sở dữ liệu mới hay rule engine chỉ báo kỹ thuật nằm trong pipeline báo cáo phân tích.

## P6 Liên kết danh mục và cổ phiếu theo dõi

P6 bổ sung ba phạm vi mục tiêu `watchlist`, `portfolio_holdings`, `portfolio_account` vào chuỗi đánh giá hiện có gồm Alert API, Web Trung tâm cảnh báo và `src/services/alert_worker.py`. Rule vẫn được ghi vào `alert_rules`; kích hoạt, hạ cấp, thất bại, kết quả thông báo và cooldown lưu bền vững tiếp tục tái sử dụng ngữ nghĩa `alert_triggers`, `alert_notifications` và `alert_cooldowns` của P2-P4, không thêm bảng hay migration.

### Ma trận scope/type của P6

| `target_scope` | `target` | `alert_type` được phép | Cách đánh giá |
| --- | --- | --- | --- |
| `single_symbol` | Mã cổ phiếu | Ba loại rule giá/khối lượng của P1 + chỉ báo kỹ thuật P5 | Một rule một mã |
| `watchlist` | `default` | Ba loại rule giá/khối lượng của P1 + chỉ báo kỹ thuật P5 | Mỗi lượt làm mới và đọc `STOCK_LIST` hiện tại, mở rộng theo mã cổ phiếu |
| `portfolio_holdings` | `all` hoặc active account ID | Ba loại rule giá/khối lượng của P1 + chỉ báo kỹ thuật P5 | Mở rộng symbol từ các vị thế khác 0 trong snapshot danh mục, khử trùng theo symbol |
| `portfolio_account` | `all` hoặc active account ID | `portfolio_stop_loss`, `portfolio_concentration`, `portfolio_drawdown`, `portfolio_price_stale` | Đánh giá rủi ro cấp tài khoản, không mở rộng thành từng mã |

Khi tạo/cập nhật rule, `watchlist` / `portfolio_holdings` không kiểm tra `target` cấp cha như mã cổ phiếu; `portfolio_account` cấm các loại price/volume/chỉ báo kỹ thuật; `portfolio_holdings` và `portfolio_account` khi `target=<id>` sẽ kiểm tra tài khoản tồn tại và đang active, không tồn tại thì trả HTTP 400 + `validation_error`. Legacy `AGENT_EVENT_ALERT_RULES_JSON` không hỗ trợ mở rộng watchlist, portfolio hay chỉ báo kỹ thuật, tiếp tục chỉ hỗ trợ `price_cross`, `price_change_percent`, `volume_spike` của `single_symbol`.

### Target Identity Contract

P6 tách mục tiêu dùng để hiển thị khỏi mục tiêu dùng để lưu bền vững:

| Tình huống | `effective_target` | `display_target` |
| --- | --- | --- |
| `single_symbol` | `<symbol>` | `<symbol>` |
| Mục tiêu con mở rộng từ `watchlist` | `<symbol>` | `Danh mục theo dõi - <symbol>` |
| Mục tiêu con mở rộng từ `portfolio_holdings` | `<symbol>` | `Đang nắm giữ - <symbol>` |
| `portfolio_account target=all` | `account:all` | `Tất cả tài khoản` |
| `portfolio_account target=<id>` | `account:<id>` | `Tài khoản <id>` |

- `alert_triggers.target`, `alert_cooldowns.target` và việc khử trùng `rule_id + target + data_source + data_timestamp` của P4 đều dùng `effective_target`.
- `RuntimeAlertRule.key` dùng `{parent_key}|{effective_target}` cho mục tiêu con sau khi mở rộng, tránh việc fallback trong process khi đọc cooldown DB thất bại khiến các mục tiêu con khác nhau dưới cùng một rule cha chặn lẫn nhau.
- `display_target` không được ghi vào `alert_triggers.target`, chỉ dùng cho tiêu đề thông báo, `target_results` của dry-run và hiển thị trên Web.
- P6 không gộp thông báo cùng mã giữa các rule; nếu cùng một cổ phiếu đồng thời trúng rule con của watchlist và một rule `single_symbol` độc lập, mỗi rule sẽ được ghi nhận và thông báo riêng.

### Tổng hợp dry-run

- `POST /api/v1/alerts/rules/{rule_id}/test` trả các trường tổng hợp cho rule hàng loạt: `evaluated_count`, `triggered_count`, `degraded_count`, `skipped_count`, `target_results`.
- Soft cap cho số mục tiêu mở rộng là 100; trong dry-run, các mục tiêu vượt soft cap được ghi thành kết quả tổng hợp `degraded` và ghi log. Lúc chạy, worker chỉ đánh giá 100 mục tiêu mở rộng đầu tiên và ghi warning, không ghi lịch sử `alert_triggers` cho bản thân phần overflow.
- Dry-run đánh giá với mức song song giới hạn, timeout mỗi mục tiêu 10 giây, tổng timeout đánh giá 30 giây; các mục tiêu chưa xong được ghi `skipped`.
- Bất kỳ mục tiêu nào triggered thì `status=triggered` ở cấp cao nhất; không có kích hoạt nhưng có đánh giá thành công, skipped hoặc degraded thì `status=not_triggered` ở cấp cao nhất; chỉ khi không mở rộng được hoặc tất cả đều thất bại mới trả `evaluation_error`.
- Watchlist rỗng / holdings rỗng: dry-run trả `not_triggered` và đưa ra `record_status=skipped` trong `target_results`; worker sẽ ghi lịch sử `skipped`.
- `degraded_count` đếm các mục có `record_status=degraded` trong toàn bộ kết quả đánh giá mở rộng; `target_results` chỉ hiển thị 20 mục đầu, sắp xếp ưu tiên triggered, sau đó degraded/failed, rồi theo target.

### Rule rủi ro danh mục

| `alert_type` | Tham số | Giá trị quan sát | Ngữ nghĩa kích hoạt |
| --- | --- | --- | --- |
| `portfolio_stop_loss` | `mode=near|breach`, mặc định `near` | `loss_pct` lớn nhất của các mã bị ảnh hưởng | `near` dùng `stop_loss.near_alert`, `breach` chỉ tính các item có `is_triggered=true`; mỗi tài khoản mỗi lượt tối đa một trigger; vị thế có `price_available=false` không tham gia tính toán (không còn báo nhầm là lỗ 100%) |
| `portfolio_concentration` | - | `concentration.top_weight_pct` | `top_weight_pct >= portfolio_risk_concentration_alert_pct` |
| `portfolio_drawdown` | - | `drawdown.max_drawdown_pct` | Tái sử dụng `drawdown.alert` của `PortfolioRiskService`; `current_drawdown_pct` được ghi vào diagnostics; cuối tuần và các ngày có snapshot thiếu giá không được tính vào chuỗi (`excluded_points`); tính dựa trên chỉ số NAV gia quyền theo thời gian đã loại trừ nạp/rút tiền (`method=time_weighted`) |
| `portfolio_price_stale` | - | Số vị thế có giá stale/missing | Bất kỳ position nào có `price_stale=true` hoặc `price_available=false`; `price_stale` lấy ngày giao dịch Việt Nam đã hoàn tất gần nhất làm mốc (cuối tuần dùng giá đóng cửa thứ Sáu không bị coi là quá hạn, trong phiên giao dịch dùng giá đóng cửa phiên trước không bị coi là quá hạn; ngày lễ chưa được mô hình hoá) |

Portfolio diagnostics bắt buộc có `account_id` (hoặc `all`), `currency`, `as_of`, `price_stale`, `fx_stale`, `data_available`, `top_affected_symbols`. `portfolio_stop_loss`, `portfolio_concentration`, `portfolio_drawdown` tái sử dụng `PortfolioRiskService.get_risk_report()`; `portfolio_price_stale` tái sử dụng position price metadata của `PortfolioService.get_portfolio_snapshot()`.

### Web và tóm tắt cooldown

- Form tạo trên Web thêm lựa chọn phạm vi mục tiêu; `watchlist` / `portfolio_holdings` chỉ hiển thị các loại price/volume/chỉ báo kỹ thuật P5, `portfolio_account` chỉ hiển thị bốn loại rủi ro portfolio.
- Khi `portfolio_holdings` / `portfolio_account` tải danh sách tài khoản thất bại, form giữ lựa chọn `all` và hiển thị lỗi.
- `cooldown_active` trên danh sách rule là chính xác với `single_symbol` và `portfolio_account`; với `watchlist` / `portfolio_holdings` đó là tóm tắt của rule cha, không đại diện cho trạng thái cooldown của từng mục tiêu con; cooldown của mục tiêu con lấy theo lịch sử kích hoạt và `effective_target`.
- UI dry-run hiển thị các số đếm tổng hợp và chi tiết tối đa 20 mục `target_results`.

P6 không làm:

- Không làm Market Light của P7.
- Không làm nhắc trước ngày công bố báo cáo tài chính, trước ngày chia cổ tức/giao dịch không hưởng quyền; loại rule này cần hợp đồng ngày ổn định rồi mới mở follow-up riêng.
- Không làm cảnh báo mức tập trung cấp ngành (sector); mức tập trung ở P6 dùng `top_weight_pct` theo chiều symbol.
- Không làm gộp thông báo cùng mã giữa các rule, dữ liệu phút, xác định chính xác múi giờ đa thị trường hay mở rộng JSON legacy.

## Liên kết nhận biết giai đoạn và tóm tắt công khai (Refs #1386 P6)

Mục này mô tả liên kết khả năng hiển thị cảnh báo của #1386 P6, khác với "P6 Liên kết danh mục và cổ phiếu theo dõi" ở trên. Liên kết này không thêm bảng cảnh báo, không làm migration, không tự động kích hoạt phân tích LLM nhẹ, chỉ ghi tóm tắt phase/pack có thể công khai tại thời điểm kích hoạt vào lịch sử kích hoạt sẵn có.

- `AlertTriggerItem` giữ chuỗi `diagnostics`, và thêm các trường dẫn xuất `market_phase_summary`, `analysis_context_pack_overview`, `analysis_visibility_source`.
- Bản ghi worker có `status=triggered` thật sẽ gộp sibling key `analysis_visibility` vào JSON diagnostics, gồm `market_phase_summary`, `analysis_context_pack_overview`, `source`. Diagnostics dạng văn bản thuần cũ được giữ nguyên, các trường dẫn xuất của API trả `null`, source trả `legacy_text`.
- `analysis_visibility_source` nhận giá trị `alert_trigger_market_context`, `analysis_history_snapshot`, `evaluator_snapshot`, `legacy_text` hoặc `null`.
- Mục tiêu symbol dùng `get_market_for_stock(normalize_stock_code(effective_target))` để dựng phase tại thời điểm kích hoạt; `target_scope=market` dùng trực tiếp `normalize_market_region(target)`, không suy diễn `vn|cn|hk|us|jp|kr` thành mã cổ phiếu; với cấp tài khoản không định vị được duy nhất một thị trường thì cho phép summary là `unknown`. Thị trường VN không có trong exchange-calendars; pha phiên được suy ra từ giờ cố định (ATO 9:00, nghỉ trưa 11:30–13:00, ATC 14:30–14:45, chỉ loại thứ 7/CN, chưa xét ngày lễ), nên tin cảnh báo mã VN hiển thị `intraday` / `lunch_break` / `closing_auction`... thay vì `unknown`.
- `analysis_context_pack_overview` chỉ lấy từ overview mà evaluator đã mang theo hoặc từ snapshot lịch sử trong vòng 30 ngày gần nhất. Truy vấn lịch sử gần nhất tái sử dụng các ứng viên biến thể mã của dịch vụ lịch sử, chạy theo kiểu best-effort + cache ngắn trong lô; thiếu hoặc phân tích lỗi thì trả `null`, không giả mạo pack.
- Thông báo cảnh báo chỉ xuất tóm tắt công khai: nhãn giai đoạn, trigger source, partial-bar warning, mức chất lượng dữ liệu và hai limitations đầu tiên. Thông báo không được xuất raw context pack, Prompt, nội dung tin tức, JSON diagnostics đầy đủ, URL webhook, token hay chi tiết nhạy cảm về danh mục.
- Lịch sử cảnh báo trên Web hiển thị phase badge, mức chất lượng dữ liệu và trạng thái rỗng của limitations; bản ghi kích hoạt cũ thiếu tóm tắt công khai không ảnh hưởng việc đọc danh sách.
- #1390 P6 tái sử dụng thêm `DecisionSignal`: lần kích hoạt thật ở cấp cổ phiếu sẽ ưu tiên liên kết với tín hiệu latest active cùng mã, và ghi `decision_signal_summary` ít nhạy cảm vào diagnostics; khi không có tín hiệu active thì chỉ tạo tín hiệu tối thiểu `source_type=alert/action=alert`. `trace_id=alert-rule-<hash>` chỉ dùng để khử trùng idempotent best-effort khi thử lại cùng nguồn, không ghi đè tín hiệu active; tín hiệu cảnh báo mới tạo không ghi `market_phase`, tránh việc cùng một rule tạo lặp qua nhiều giai đoạn. Các lần kích hoạt `market`, `portfolio_account`, overflow hoặc không phân giải được thành cổ phiếu cụ thể sẽ không tạo tín hiệu cho từng mã.

Ranh giới về trường, che dữ liệu nhạy cảm, migration và rollback của DecisionSignal xem [Chuyên đề tín hiệu quyết định DecisionSignal](decision-signals.md).

Ranh giới người dùng của #1386 P7: liên kết cảnh báo chỉ giải thích tóm tắt giai đoạn và chất lượng dữ liệu đã có thể công khai tại thời điểm kích hoạt, không tự động khởi chạy phân tích LLM nhẹ trong phiên, cũng không thêm bảng cảnh báo, loại rule, biến môi trường hay migration. Khi cần phân tích theo giai đoạn, vẫn phải kích hoạt qua API phân tích / điểm vào phân tích thủ công trên Web; thông báo cảnh báo chỉ giữ nhãn giai đoạn, trigger source, partial-bar warning, mức chất lượng dữ liệu và hai limitations đầu tiên.

Rollback liên kết này chỉ cần revert các thay đổi ở worker/API/Web; `diagnostics.analysis_visibility` đã có sẽ được giữ như JSON diagnostics thông thường, code cũ không đọc sibling key này.

## P7 Cảnh báo có cấu trúc đèn tín hiệu thị trường

P7 bổ sung `target_scope=market` vào Alert API, Web Trung tâm cảnh báo và `src/services/alert_worker.py` hiện có, tiêu thụ `MarketLightSnapshot` có cấu trúc, không phân tích Markdown, không mở rộng legacy `AGENT_EVENT_ALERT_RULES_JSON`, không thêm bảng. Lịch sử tổng kết thị trường vẫn ghi một bản ghi `analysis_history(code=MARKET, report_type=market_review)`; tổng kết đa thị trường lưu map snapshot của lần tổng kết thực tế theo region qua `context_snapshot.market_light_snapshots`.

### Ma trận scope/type của P7

| `target_scope` | `target` | `alert_type` được phép | Tham số | Ngữ nghĩa kích hoạt |
| --- | --- | --- | --- | --- |
| `market` | `vn` / `cn` / `hk` / `us` | `market_light_status` | `statuses=["red","yellow"]`, chỉ cho phép `red/yellow`, mặc định `["red","yellow"]` | Kích hoạt khi `MarketLightSnapshot.status` hiện tại nằm trong danh sách |
| `market` | `vn` / `cn` / `hk` / `us` | `market_light_score_drop` | `min_drop > 0` | `prev.score - current.score >= min_drop`, và `prev.trade_date < current.trade_date` |

Kiểm tra scope/type là ràng buộc hai chiều: `target_scope=market` chỉ được dùng hai loại rule Market Light; rule `market_light_*` cũng chỉ được dùng `target_scope=market`. `target` được `strip().lower()` rồi giới hạn nghiêm ngặt trong `vn|cn|hk|us`, target không hợp lệ trả HTTP 400 + `validation_error`.

### Thị trường Việt Nam và cơ chế bật theo `SUPPORTED_MARKETS`

- `vn` được hỗ trợ cho cả hai loại rule Market Light. Snapshot VN dựng từ chỉ số VCI (VN-Index/VN30/HNX/UPCoM) và độ rộng/trần/sàn từ snapshot SSI. Mỗi lượt điểm lại thị trường VN sẽ lưu `context_snapshot.market_light_snapshots["vn"]`, nên `market_light_score_drop` cho `vn` chỉ có baseline sau ít nhất một lượt điểm lại VN.
- Region dùng được chỉ có `vn` (hệ thống chỉ hỗ trợ thị trường Việt Nam). Không có key cấu hình mới.
- `GET /api/v1/alerts/market-regions` trả `{"regions": [...], "default": "vn" | null}`. Web dùng endpoint này để lọc dropdown region và chọn sẵn `default`. Không có region nào thì Web hiện gợi ý và chặn tạo rule market. Nếu endpoint lỗi, Web hiện đủ bốn region và để server kiểm tra lại.
- Tạo rule, `PATCH` hoặc `POST /rules/{id}/enable` sẽ trả HTTP 400 `validation_error` nếu rule market ở trạng thái bật mà region chưa có trong `SUPPORTED_MARKETS`. Tắt, xoá, đổi tên, hoặc đổi sang region đang bật thì luôn được phép. Rule cũ vẫn hiện trong danh sách.
- Worker và dry-run gặp rule market có region chưa bật sẽ trả `skipped` với lý do `market is not enabled in SUPPORTED_MARKETS`. Không kiểm tra lịch giao dịch, không lấy snapshot. Trước đây trường hợp này bị báo nhầm là "not a trading day".
- Tên hiển thị region trong thông báo và kết quả dry-run lấy từ `market_label()` (`src/core/markets.py`) theo `REPORT_LANGUAGE` (vi/en). Ví dụ `Việt Nam`, `Trung Quốc (A)`.
- Rule chỉ báo kỹ thuật (MA/RSI/MACD/KDJ/CCI) xác định nến ngày hôm nay đã đóng hay chưa theo giờ địa phương của thị trường của mã (`get_market_for_stock` + `get_market_now`). VN dùng mốc 15:00, các thị trường khác giữ 16:00. Mã không xác định được thị trường thì giữ hành vi cũ (16:00 giờ server).
- Rollback: revert thay đổi này. Rule `vn` đã tạo sẽ bị bỏ qua ("Skip invalid persisted alert rule") và có thể xoá qua API. Snapshot `vn` trong lịch sử điểm lại không ảnh hưởng code cũ.

### Hợp đồng `MarketLightSnapshot`

Các trường của snapshot có cấu trúc gồm: `region`, `trade_date`, `status`, `score`, `label`, `temperature_label`, `reasons`, `guidance`, `dimensions`, `data_quality`. Ở phiên bản đầu, `trade_date` cố định lấy `MarketOverview.date`; P7 không phân tích provider quote as-of.

`dimensions` dùng canonical scorer làm nguồn duy nhất; `build_market_light_snapshot()`, khối chèn vào tổng kết thị trường và service cảnh báo không triển khai lặp lại phần scoring. `_build_market_temperature()` chỉ là thin wrapper; ngưỡng `status` của đèn tín hiệu giữ `60/40`, ngưỡng temperature label giữ `70/55/40`.

| dimension | Điều kiện `available=true` | fallback score |
| --- | --- | --- |
| `breadth` | `has_market_stats && (up_count + down_count) > 0` | `50` |
| `index` | `indices` không rỗng và có ít nhất một `change_pct != None` | `50` |
| `limit` | `has_market_stats && (limit_up_count + limit_down_count) > 0` | `50` |

`data_quality=unavailable` nghĩa là `index.available=false`, cả hai loại market rule đều trả `skipped` và không kích hoạt thông báo; `partial` nghĩa là ít nhất một chiều dùng fallback, `ok` nghĩa là cả ba chiều đều available. `market_light_status` có thể kích hoạt khi `ok/partial`; khi kích hoạt ở `partial`, diagnostics bắt buộc có `missing_dimensions`. `market_light_score_drop` so sánh trực tiếp canonical aggregate score; một bên bất kỳ là `partial` vẫn cho phép so sánh, nhưng diagnostics bắt buộc có `partial_comparison=true` và `missing_dimensions`.

### Baseline, ngày giao dịch và khử trùng

- Việc lưu bền vững tổng kết thị trường bắt buộc dùng cùng một `MarketOverview` dùng chung với việc tạo báo cáo để sinh `MarketLightSnapshot`, cấm lấy lại dữ liệu giá lần hai ở giai đoạn persist.
- `load_previous_snapshot(region, before_trade_date)` quét `analysis_history(code=MARKET, report_type=market_review)`, bỏ qua các bản ghi legacy thiếu `context_snapshot.market_light_snapshots[region]`, trước tiên chọn `snapshot.trade_date` lớn nhất nhỏ hơn `before_trade_date`, sau đó trong cùng `trade_date` lấy snapshot valid mới nhất theo `created_at DESC, id DESC`; backfill của ngày giao dịch cũ được chèn muộn hơn không ghi đè baseline đúng.
- Nếu `trade_date` mục tiêu chỉ có snapshot hỏng, `market_light_score_drop` trả `degraded`, không tự động lùi về ngày giao dịch cũ hơn để so sánh best-effort.
- Phiên bản đầu của `market_light_score_drop` chỉ so sánh giữa các ngày giao dịch khác nhau; không có baseline ngày giao dịch trước hoặc chỉ có baseline cùng ngày thì trả `skipped`, lỗi truy vấn/phân tích thì trả `degraded`.
- Worker áp gate ngày giao dịch theo region cho `target_scope=market`, và tôn trọng `TRADING_DAY_CHECK_ENABLED` / `config.trading_day_check_enabled`; khi tắt kiểm tra thì cho phép đánh giá, khi bật kiểm tra mà region không phải ngày giao dịch thì trả `skipped`, không lấy snapshot hiện tại.
- Lịch sử kích hoạt ghi `target=<region>`, `observed_value=<score>`, `data_source=market_light`, `data_timestamp=<trade_date 00:00:00>`, tiếp tục tái sử dụng khử trùng `rule_id + target + data_source + data_timestamp` của P4.

### Web và ranh giới rollback

- Web Trung tâm cảnh báo thêm scope `market`, lựa chọn region, control tham số cho hai loại market rule, lọc theo loại, hiển thị region và hiển thị tham số; ánh xạ snake_case của API dùng `statuses` và `min_drop`.
- Legacy `AGENT_EVENT_ALERT_RULES_JSON` không hỗ trợ market rule; P7 không cập nhật `.env.example` vì không có mục cấu hình mới.
- P7 không làm mức giảm chỉ số, biến động bất thường theo ngành, cấu trúc trần/sàn xấu đi, dữ liệu phút, phân tích chính xác quote as-of theo múi giờ đa thị trường, cũng không thêm DSL/rule engine.

## Cảnh báo realtime theo tick (feed MQTT TVSI)

Mục này mô tả engine cảnh báo realtime dùng feed giá push của TVSI. Engine chạy song song với worker định kỳ (P2) và không thay đổi contract của các rule hiện có. Sơ đồ tổng thể toàn bộ Alert Center nằm ở [alerts-mechanism.md](alerts-mechanism.md).

### Bật và cấu hình

| Key | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `REALTIME_FEED_ENABLED` | `false` | Bật feed realtime và engine theo tick. Cần cả `AGENT_EVENT_MONITOR_ENABLED=true`. |
| `REALTIME_FEED_STALE_SECONDS` | `30` | Tick cũ hơn ngưỡng này không được dùng làm giá hiện tại; khi đó dùng SSI. |
| `TVSI_MQTT_HOST` | trống | Host broker, ví dụ `realtime-mobile.tvsi.com.vn`. Để trống thì không khởi động. |
| `TVSI_MQTT_PORT` / `TVSI_MQTT_TLS` / `TVSI_MQTT_TRANSPORT` | `443` / `true` / `tcp` | Broker TVSI nhận **MQTT thuần trên TLS cổng 443**. Handshake WebSocket bị server reset. |
| `TVSI_MQTT_USERNAME` / `TVSI_MQTT_PASSWORD` | trống | Thông tin đăng nhập, chỉ đặt trong `.env` local. Mật khẩu là trường bí mật. |
| `TVSI_MQTT_TOPIC_TEMPLATE` | `topic/{symbol}` | Topic giá theo mã. Wildcard `#` / `+` bị từ chối. |

- Không có cấu hình thì hành vi giữ nguyên như trước.
- Đổi các key này cần khởi động lại dịch vụ. Engine khởi động trong FastAPI lifespan và trong `main.py --schedule`, lời gọi idempotent.
- Chỉ chạy đúng trong một process, giống task stream SSE hiện có.

### Dữ liệu từ broker

- Payload `topic/<MÃ>` là JSON. Giá (`MatchPrice`, `CeilingPrice`, `FloorPrice`, `BasicPrice`…) tính bằng **nghìn đồng** và được nhân 1000 để khớp với SSI.
- Timestamp tick lấy từ `TradeDate` + `Time` (`HHMMSS`, giờ VN). `SequenceNumber` dùng để bỏ tick đến trễ.
- `FloorCode`: `10` = HOSE, `02` = HNX, `04` = UPCOM (chưa có mẫu thật cho UPCOM).
- **Bảo mật:** broker còn phát `order/<id>` và `new-order/<account>` chứa lệnh của khách hàng khác. Feed chỉ subscribe `topic/<MÃ>` của các mã đang có rule hoặc đang nắm giữ trong danh mục, và chặn wildcard trong template. `scripts/probe_tvsi_mqtt.py` cũng mặc định chỉ subscribe topic giá.

### Luồng xử lý

1. `TvsiMqttFeed` (`data_provider/tvsi_mqtt_feed.py`):
   - Giữ kết nối và tự reconnect (1s → 30s).
   - Lưu tick mới nhất vào `LatestTickStore`, rồi báo cho listener.
2. `RealtimeAlertEngine` (`src/services/realtime_alert_engine.py`):
   - Nạp các rule DB đang bật thuộc loại giá: `price_cross`, `price_change_percent`, `price_limit_touch`. Chỉ lấy mã VN, trên phạm vi một mã, watchlist hoặc holdings.
   - Nạp lại mỗi 30 giây, và ngay khi có CRUD rule hoặc ghi / xoá lệnh danh mục.
   - Ngoài mã có rule, feed subscribe thêm các mã đang nắm giữ ở tài khoản danh mục còn hoạt động (`PortfolioRepository.list_open_position_symbols`: tổng mua − bán > 0, cộng mã từng có tách/gộp). Tick của các mã này chỉ phát SSE `price_update` để trang danh mục cập nhật giá live, không đánh giá rule nào.
   - Tick được gộp theo mã rồi đánh giá trong bộ nhớ bằng `AlertService.evaluate_price_quote`.
3. Chỉ đánh giá trong phiên khớp lệnh VN: 9:00–11:30 và 13:00–14:45, thứ 2–6, cộng 2 phút ân hạn cuối mỗi khung để nhận giá khớp ATC công bố ngay sau 14:45 (`is_vn_price_alert_window`). Ngày lễ chưa được loại trừ. Worker định kỳ (kể cả khi không bật feed realtime) cũng bỏ qua rule giá mã VN ngoài khung này (thống kê `out_of_session`), vì snapshot sau giờ không đổi và trước đây sinh trigger lặp mỗi chu kỳ.
4. Kết quả kích hoạt đi qua `AlertWorker.process_result`, là đường xử lý chung với worker định kỳ:
   - Ghi `alert_triggers` với `data_source=tvsi_mqtt`.
   - Kiểm tra cooldown DB (mặc định 24h).
   - Gửi qua các kênh thông báo trong Cài đặt (`NOTIFICATION_ALERT_CHANNELS`).
   - Phát sự kiện `alert_triggered`.
   - Tick không thoả điều kiện thì không ghi lịch sử.
   - Rule đang trong cooldown DB vẫn được đánh giá (để chế độ `cross` cập nhật giá quan sát), nhưng tick kích hoạt **không** ghi thêm trigger hay dòng `__cooldown__` (thống kê `cooldown_skipped`). Worker định kỳ vẫn ghi mỗi chu kỳ như cũ.
   - Kích hoạt mà không tạo được cooldown (ví dụ mọi kênh gửi lỗi) thì chờ 60 giây mới thử lại, không thử lại theo từng tick.
5. **Tránh đánh giá hai lần:**
   - Khi feed đang kết nối và đã subscribe mã, `AlertWorker.run_once` bỏ qua rule đó (thống kê `realtime_claimed`).
   - Khi feed mất kết nối, worker định kỳ tự đánh giá lại qua SSI.
6. **Giá dùng chung:** trong nhánh VN của `DataFetcherManager.get_realtime_quote`, tick còn mới (source `tvsi_mqtt`, có `provider_timestamp`) được dùng trước SSI. Nhờ vậy danh mục và phân tích cũng dùng được giá realtime.

### Rule mở rộng

| Rule | Tham số mới | Ngữ nghĩa |
| --- | --- | --- |
| `price_cross` | `trigger_mode`: `level` (mặc định) / `cross` | `level`: giữ hành vi cũ, giá đang ở bên kia ngưỡng là kích hoạt. `cross`: chỉ kích hoạt khi giá lần trước ở một bên ngưỡng và lần này ở bên kia. Lần quan sát đầu tiên chỉ ghi mốc. `trigger_mode` chỉ được lưu khi là `cross`, nên semantic key của rule cũ không đổi. |
| `price_limit_touch` (mới) | `side`: `ceiling` / `floor` / `both`; `near_pct`: 0–20 | Kích hoạt khi giá ≥ trần × (1 − near_pct%) hoặc ≤ sàn × (1 + near_pct%). Không có dữ liệu trần/sàn thì trả `skipped`. Dùng cho phạm vi một mã, watchlist, holdings. |

Worker định kỳ cũng hỗ trợ `cross`. Giá lần trước được lưu trong bộ nhớ process, nên sẽ mất khi khởi động lại.

### API và Web

- `GET /api/v1/alerts/stream` (SSE): các sự kiện `connected`, `feed_status`, `alert_triggered`, `price_update` (tối đa 1 lần/giây/mã) và `heartbeat` 30 giây.
- `GET /api/v1/alerts/live-quotes`: `{feed, quotes: [{target, symbol, price, change_pct, ceiling, floor, …}]}`. Mã chưa có tick thì lấy giá realtime thường, tối đa 30 mã.
- Web mở một kết nối SSE trong `Shell` (`useAlertStream`, tự reconnect với backoff), gồm:
  - Toast cảnh báo toàn cục.
  - Badge số cảnh báo chưa đọc trên menu Cảnh báo.
  - Cột **Giá live** trong danh sách rule: giá, % thay đổi, khoảng cách tới ngưỡng.
  - Dòng trạng thái feed.
  - Trang Cảnh báo tự tải lại lịch sử khi có `alert_triggered`.

### Rollback

- Đặt `REALTIME_FEED_ENABLED=false` và khởi động lại là hệ thống quay về hành vi định kỳ.
- Rule `price_limit_touch` đã tạo sẽ bị engine cũ bỏ qua sau khi revert ("Skip invalid persisted alert rule"), và có thể xoá qua API.
- `trigger_mode=cross` trong tham số được code cũ bỏ qua; rule khi đó chạy theo `level`.

## P8 Cấu hình người dùng và ranh giới triển khai

P8 không thêm loại rule, API, cấu trúc bảng hay hành vi worker; nó tổng hợp các năng lực đã merge từ P0-P7 thành hướng dẫn cấu hình cho người dùng và người triển khai. Worker cảnh báo được đăng ký ở chế độ schedule; trong process Web/API (`--serve`), kể cả khi chưa bật `SCHEDULE_ENABLED`, runtime scheduler vẫn chạy worker ở chế độ "chỉ tác vụ nền" (không đăng ký phân tích hằng ngày). Công tắc cốt lõi vẫn là `AGENT_EVENT_MONITOR_ENABLED`, chu kỳ polling vẫn là `AGENT_EVENT_MONITOR_INTERVAL_MINUTES`. Kênh thông báo tiếp tục đi qua định tuyến alert, xem `NOTIFICATION_ALERT_CHANNELS` và `route_type=alert` trong [Cấu hình thông báo](notifications.md).

### Cấu hình local

Khi chạy local `python main.py --schedule`, `python main.py --serve --schedule`, `python main.py --serve` (không cần bật `SCHEDULE_ENABLED`) hoặc chế độ điều phối tích hợp tương đương, sau khi đặt `AGENT_EVENT_MONITOR_ENABLED=true` sẽ khởi động worker cảnh báo nền (sửa công tắc này trong phần Cài đặt trên Web cần khởi động lại dịch vụ mới có hiệu lực); `AGENT_EVENT_MONITOR_INTERVAL_MINUTES` điều khiển chu kỳ polling.

Có hai nguồn rule:

- Rule lưu bền vững qua Alert API / Web Trung tâm cảnh báo: điểm vào khuyến nghị, hỗ trợ `single_symbol`, `watchlist`, `portfolio_holdings`, `portfolio_account`, `market`, bao phủ các rule giá realtime, % tăng/giảm, khối lượng, chỉ báo kỹ thuật ngày, rủi ro danh mục và đèn tín hiệu thị trường.
- Legacy `AGENT_EVENT_ALERT_RULES_JSON`: chỉ tương thích ba loại rule cơ bản `price_cross`, `price_change_percent`, `volume_spike` của `single_symbol`; không hỗ trợ chỉ báo kỹ thuật P5, watchlist/portfolio P6 hay market light P7. Hệ thống không tự động di chuyển, xoá hay sửa JSON legacy.

### Docker

Lệnh mặc định của `docker/Dockerfile` trong repository là `python main.py --schedule`, vì vậy trong container chỉ cần cấu hình `AGENT_EVENT_MONITOR_ENABLED=true` là worker cảnh báo được bật ở chế độ schedule. Rule lưu bền vững qua Web/API phụ thuộc cơ sở dữ liệu của ứng dụng; khi triển khai Docker cần giữ volume cơ sở dữ liệu `data/`, tránh mất rule, lịch sử kích hoạt, lần thử gửi thông báo và trạng thái cooldown sau khi dựng lại container. JSON legacy vẫn được đưa vào qua biến môi trường, không phải hệ thống cấu hình riêng cho Docker.

### GitHub Actions

`.github/workflows/00-daily-analysis.yml` có sẵn trong repository là workflow phân tích một lần, thực tế gọi `python main.py`, `python main.py --market-review` hoặc `python main.py --no-market-review`, không chạy alert worker nền `--schedule`, cũng không ánh xạ các biến `AGENT_EVENT_*`. Chỉ thêm `AGENT_EVENT_MONITOR_ENABLED` hoặc `AGENT_EVENT_ALERT_RULES_JSON` vào repository Secrets / Variables sẽ không khiến Actions mặc định bắt đầu polling cảnh báo liên tục.

Nếu cần polling cảnh báo trong GitHub Actions, cần một PR riêng sau này nêu rõ cách khởi động schedule, ánh xạ env, nguồn rule và chiến lược cơ sở dữ liệu lưu bền vững; P8 không thay đổi workflow hiện có.

### Web và Desktop

Web Trung tâm cảnh báo `/alerts` là điểm vào chính của rule lưu bền vững: có thể tạo, bật/tắt, xoá rule, chạy test dry-run một lần, xem lịch sử kích hoạt, lần thử gửi thông báo và trạng thái cooldown chỉ đọc. Trạng thái cooldown trên danh sách của rule hàng loạt là tóm tắt của rule cha; mục tiêu con có đang cooldown hay không lấy theo `target` / `effective_target` trong lịch sử kích hoạt.

Desktop không thêm giao diện quản lý cảnh báo native; người dùng desktop dùng lại trang `/alerts` của WebUI tích hợp hoặc bên ngoài. Rollback Desktop không cần dọn trạng thái bổ sung.

### Trạng thái, thông báo và rollback

Worker ghi `triggered`, `skipped`, `degraded`, `failed` vào `alert_triggers` làm lịch sử đánh giá; trường hợp bình thường không kích hoạt thì không ghi lịch sử. `skipped` nghĩa là ở lượt này rule không có điều kiện để đánh giá, ví dụ market không phải ngày giao dịch hoặc thiếu baseline ngày giao dịch trước; `degraded` nghĩa là nguồn dữ liệu, snapshot danh mục, snapshot lịch sử hoặc quá trình phân tích gặp bất thường, kết quả không thể dùng để kích hoạt thông báo.

Sau khi kích hoạt thật sẽ ghi `alert_notifications` và `alert_cooldowns`; rule lưu bền vững trong DB được khử trùng best-effort theo cùng một điểm dữ liệu dựa trên `rule_id + target + data_source + data_timestamp`. Rule JSON legacy tiếp tục chỉ dùng fingerprint trong process, không ghi cooldown lưu bền vững.

Rollback P8 chỉ cần revert các thay đổi về tài liệu, hướng dẫn cấu hình và văn bản trên Web; không có migration cơ sở dữ liệu hay dọn dữ liệu người dùng. Khi rollback các Phase trước đó, các rule lưu bền vững đã tạo sẽ không bị tự động xoá, xử lý theo hướng dẫn rollback từng Phase bên dưới.

## Ranh giới Phase

- P0: tài liệu này, hợp đồng, đánh giá lưu trữ và test tương thích.
- P1: Alert API MVP, phiên bản đầu chỉ bao phủ ba loại rule runtime hiện có.
- P2: Thống nhất worker đánh giá cảnh báo với runtime, cho active rules lưu bền vững cùng tồn tại với JSON legacy.
- P3: Web Trung tâm cảnh báo MVP.
- P4: Lịch sử kích hoạt, kết quả thông báo và trạng thái cooldown.
- P5: Rule chỉ báo kỹ thuật.
- P6: Liên kết danh mục và cổ phiếu theo dõi.
- P7: Đèn tín hiệu thị trường và liên kết thị trường.
- P8: Tài liệu, di chuyển và khép lại.

## P0 không làm

- Giai đoạn P0 không thêm `api/v1/schemas/alerts.py` hay Alert API.
- Giai đoạn P0 không thêm trang, route hay mục sidebar Trung tâm cảnh báo trên Web.
- Giai đoạn P0 không thêm bảng cơ sở dữ liệu, repository hay migration.
- Giai đoạn P0 không triển khai ghi lịch sử kích hoạt, kết quả thông báo hay trạng thái cooldown.
- Giai đoạn P0 không tự động di chuyển, xoá hay ghi đè `AGENT_EVENT_ALERT_RULES_JSON`.
- Giai đoạn P0 không triển khai rule cảnh báo MACD, KDJ, CCI, RSI, rủi ro danh mục hay Market Light.
- Giai đoạn P0 không viết lại `NotificationService` hay framework định tuyến thông báo.

## Rollback

- P0 là phần khép lại tài liệu và test. Nếu chỉ rollback P0, revert PR tương ứng là đủ; không có migration cơ sở dữ liệu, cấu hình hay dữ liệu người dùng cần xử lý thêm.
- P1 thêm code Alert API và các bảng SQLite `alert_rules` / `alert_triggers` / `alert_notifications`. Cách rollback tối thiểu là revert PR P1; revert sẽ gỡ API, service, repository, schema và định nghĩa ORM, nhưng các bảng SQLite cùng dữ liệu đã được tạo bởi `Base.metadata.create_all()` sẽ không tự động bị xoá. Nếu cần dọn dẹp, maintainer cần xoá thủ công các bảng liên quan sau khi xác nhận không còn cần dữ liệu lịch sử.
- P3 là thay đổi Web và tài liệu. Cách rollback tối thiểu là revert PR P3; không xoá rule, lịch sử kích hoạt hay cấu hình JSON legacy đã có.
- P4 thêm bảng SQLite `alert_cooldowns` và bắt đầu ghi `alert_notifications`. Cách rollback tối thiểu là revert PR P4; dữ liệu `alert_cooldowns`, `alert_triggers`, `alert_notifications` đã tạo sẽ không tự động bị xoá. Nếu cần dọn dẹp, maintainer cần xác nhận rồi xoá thủ công các bảng hoặc bản ghi tương ứng.
- P5 thêm rule chỉ báo kỹ thuật được Alert API/Web hỗ trợ. Cách rollback tối thiểu là revert PR P5; các bản ghi `alert_rules` của P5 đã tạo sẽ không tự động bị xoá, code cũ sẽ skip `alert_type` unsupported ở giai đoạn worker nạp rule, không ảnh hưởng ba loại rule legacy. Nếu cần dọn dẹp, maintainer cần xác nhận rồi xoá thủ công các bản ghi rule liên quan.
- P6 thêm rule watchlist, portfolio holdings và portfolio account được Alert API/Web hỗ trợ. Cách rollback tối thiểu là revert PR P6; không có bảng mới hay migration, các `alert_rules` của P6 đã tạo sẽ được giữ lại. Trước khi rollback nên disable/delete các rule P6 không phải `single_symbol`; nếu không, worker cũ có thể đánh giá `target` cấp cha của `watchlist` / `portfolio_holdings` như mã cổ phiếu và sinh nhiễu failed/skipped, các `alert_type` dành riêng cho portfolio sẽ bị skip ở giai đoạn worker nạp rule.
- P7 thêm rule `market` được Alert API/Web hỗ trợ và snapshot lịch sử `market_light_snapshots` của tổng kết thị trường. Cách rollback tối thiểu là revert PR P7; không có bảng mới hay migration, các `alert_rules` của P7 đã tạo sẽ được giữ lại. Trước khi rollback nên disable/delete các rule `target_scope=market`; worker cũ sẽ skip loại `market_light_*` unsupported hoặc sinh nhiễu cấu hình do không nhận diện được scope/type.
