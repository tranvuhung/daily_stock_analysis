# Chuyên đề tín hiệu quyết định DecisionSignal

Trang này chốt lại #1390 P7, giải thích cách DSA đúc kết các khuyến nghị AI trong phân tích cổ phiếu, Agent, cảnh báo và rủi ro danh mục thành tài sản `DecisionSignal` có thể truy vấn, phản hồi và đánh giá hậu kiểm. Nó là chỉ mục có cấu trúc nằm trên báo cáo, không thay thế báo cáo Markdown, `operation_advice`, `decision_type` ba trạng thái, quy tắc cảnh báo hay hệ thống giao dịch thật.

## Phạm vi năng lực

- `DecisionSignal` chỉ ghi lại khuyến nghị, tóm tắt bằng chứng, rủi ro, điều kiện quan sát, vòng đời và nguồn gốc, không thực hiện đặt lệnh hay tái cơ cấu vị thế.
- Ghi thất bại, trích xuất thất bại, liên kết tín hiệu cảnh báo thất bại và gửi thông báo thất bại đều không chặn phân tích chính, việc kích hoạt cảnh báo hay việc lưu báo cáo.
- #1756 đã đưa `decision_profile` thành trường chính thức và sửa ngữ nghĩa server-side filter, khử trùng lặp, gia hạn và vô hiệu hoá active; #1757 bổ sung reassess persist sau khi người dùng xác nhận, dựa trên hợp đồng trường chính thức đó. Cả hai đều không thêm biến môi trường, mục config registry hay nội dung `.env.example`.
- Hiện không có công tắc `DECISION_SIGNAL_*`; việc tắt hoặc rollback tính năng tín hiệu được thực hiện bằng cách revert code tương ứng.

## Trường và enum

Các trường cốt lõi được định nghĩa trong `api/v1/schemas/decision_signals.py`, chủ yếu gồm:

- Định danh và nguồn: `stock_code`, `stock_name`, `market`, `source_type`, `source_agent`, `source_report_id`, `trace_id`, `decision_profile`, `trigger_source`.
- Ngữ nghĩa khuyến nghị: `action`, `action_label`, `confidence`, `score`, `horizon`, `market_phase`, `plan_quality`, `status`.
- Kế hoạch và giải thích: `entry_low`, `entry_high`, `stop_loss`, `target_price`, `invalidation`, `watch_conditions`, `reason`, `risk_summary`, `catalyst_summary`.
- Bằng chứng và chất lượng: `evidence`, `data_quality_summary`, `metadata`.
- Vòng đời: `expires_at`, `created_at`, `updated_at`.

Giá trị enum:

| Trường | Giá trị |
| --- | --- |
| `market` | `cn`, `hk`, `us`, `jp`, `kr`, `tw` |
| `source_type` | `analysis`, `agent`, `alert`, `market_review`, `manual` |
| `market_phase` | `premarket`, `intraday`, `lunch_break`, `closing_auction`, `postmarket`, `non_trading`, `unknown` |
| `action` | `buy`, `add`, `hold`, `reduce`, `sell`, `watch`, `avoid`, `alert` |
| `horizon` | `intraday`, `1d`, `3d`, `5d`, `10d`, `swing`, `long` |
| `decision_profile` | `conservative`, `balanced`, `aggressive`; `NULL` trong cơ sở dữ liệu biểu thị legacy / unknown |
| `plan_quality` | `complete`, `partial`, `minimal`, `unknown` |
| `status` | `active`, `expired`, `invalidated`, `closed`, `archived` |

Web phải ánh xạ các wire value này thành nhãn dễ đọc theo ngôn ngữ UI hiện tại; phản hồi API tiếp tục giữ giá trị enum gốc.

## Thang điểm canonical và quy ước action

Phân tích cổ phiếu, fallback chấm điểm kỹ thuật, fallback hiển thị báo cáo và trích xuất `DecisionSignal` dùng chung quy ước `decision-scale-v1`. `decision_type` chỉ giữ `buy|hold|sell` để tương thích thống kê; ngữ nghĩa thực thi chi tiết hơn lấy theo `action` tám trạng thái.

- Phía người dùng có hai loại trường hiển thị: `operation_advice` giữ quy ước dạng văn bản (ví dụ "nắm giữ và quan sát"), `action` là quy ước quyết định 8 trạng thái thống nhất (ví dụ `hold/watch/reduce`) dùng cho kiểm soát rủi ro, backtest và hiển thị danh sách. Báo cáo cổ phiếu mới tạo hoặc được tính lại trước khi lưu cuối cùng nên ưu tiên giữ hai trường nhất quán; khi bản ghi lịch sử hoặc payload tương thích vẫn có xung đột ngữ nghĩa, mặc định lấy `action` làm trường ưu tiên cho các hiển thị có cấu trúc như danh sách, backtest, DecisionSignal, còn `operation_advice` chỉ được giữ làm văn bản giải thích.

| score | signal key | `action` | legacy `decision_type` | Ngữ nghĩa |
| --- | --- | --- | --- | --- |
| 80-100 | `strong_buy` | `buy` | `buy` | Mua mạnh, cơ hội tỷ lệ thắng cao, có thể thực hiện kế hoạch mua/gia tăng vị thế |
| 60-79 | `buy` | `buy` | `buy` | Cơ hội thiên tích cực, cho phép một vài mục còn chờ xác nhận |
| 40-59 | `watch` | `watch` | `hold` | Tín hiệu phân kỳ hoặc chưa đủ xác nhận, chờ điều kiện kích hoạt |
| 20-39 | `reduce` | `reduce` | `sell` | Rủi ro tăng rõ rệt, ưu tiên giảm mức phơi nhiễm |
| 0-19 | `sell` | `sell` | `sell` | Xu hướng hoặc rủi ro xấu đi đáng kể, ưu tiên thoát |

Nếu `score >= 60` nhưng `action` cuối cùng là `hold/watch`, hoặc `score < 40` nhưng `action` cuối cùng vẫn là `hold/watch`, bắt buộc phải có giải thích guardrail rõ ràng, ví dụ `dashboard.decision_stability.reason`, `dashboard.decision_score_calibration.guardrail_reason` hoặc `metadata.guardrail_reason`. Hạ cấp do kiểm soát rủi ro sẽ giữ lại `raw_score`, `adjusted_score`, `raw_action`, `final_action` và lý do; hành động trung tính không có lý do rõ ràng sẽ được căn theo canonical score thành `buy/reduce/sell` khi trích xuất DecisionSignal.

## Vòng đời, khử trùng lặp và trạng thái

`src/services/decision_signal_service.py` là điểm vào chính của vòng đời tín hiệu:

- `horizon` và `expires_at` khi được truyền tường minh sẽ được ưu tiên.
- Khi không truyền `horizon`, `alert` hoặc các giai đoạn trước phiên/trong phiên/nghỉ trưa/khớp lệnh định kỳ mặc định là `intraday`; sau phiên, ngoài giờ giao dịch, giai đoạn không rõ hoặc thiếu giai đoạn mặc định là `3d`.
- Thời điểm hết hạn của `intraday` ưu tiên đọc `metadata.market_phase_summary.minutes_to_close/minutes_to_open` ít nhạy cảm; khi thiếu thì dùng TTL fallback theo thị trường.
- `expired`, `invalidated`, `closed`, `archived` không thể khôi phục trực tiếp thành `active` qua `PATCH /status`.
- Khử trùng lặp cùng nguồn ưu tiên dùng `(source_report_id, source_type, market, stock_code, decision_profile, action, horizon, market_phase)`; khi không có report nhưng có `trace_id` thì dùng chiều trace.
- `decision_profile` tham gia vào định danh tín hiệu: `NULL` chỉ khớp với `NULL`, profile khác rỗng chỉ khớp với profile giống nó. Exact dedup, relaxed dedup, horizon/phase fill, expired refresh, active invalidation và stale backfill invalidation đều tuân theo ngữ nghĩa same-profile này.
- Tín hiệu active ngược chiều mới chỉ đánh dấu tín hiệu active cũ cùng profile thành `invalidated`, và ghi nguồn vô hiệu hoá vào metadata. Các profile khác `NULL` khác nhau có thể cùng tồn tại, kể cả khi action ngược chiều.
- Expired duplicate refresh không sửa `decision_profile`, chỉ có thể làm mới bản ghi cùng profile.

## API

Các endpoint công khai hiện tại được mô tả bởi `api/v1/endpoints/decision_signals.py` và `docs/architecture/api_spec.json`:

- `POST /api/v1/decision-signals`: tạo mới hoặc khử trùng lặp theo khoá cùng nguồn, trả về `{ item, created }`.
- `GET /api/v1/decision-signals`: truy vấn phân trang, hỗ trợ lọc theo thị trường, cổ phiếu, hành động, giai đoạn, `decision_profile`, nguồn, trạng thái, khoảng thời gian và vị thế đang nắm giữ. Bỏ qua hoặc truyền rỗng `decision_profile` thì không thêm điều kiện profile, trả về mọi profile; `decision_profile=unknown` truy vấn các dòng `NULL`; profile hợp lệ thì khớp chính xác.
- `GET /api/v1/decision-signals/{signal_id}`: truy vấn một bản ghi.
- `PATCH /api/v1/decision-signals/{signal_id}/status`: cập nhật trạng thái và metadata tuỳ chọn.
- `GET /api/v1/decision-signals/latest/{stock_code}`: truy vấn tín hiệu active mới nhất của cổ phiếu.
- `POST /api/v1/decision-signals/outcomes/run`: kích hoạt tường minh đánh giá hậu kiểm.
- `GET /api/v1/decision-signals/outcomes`, `GET /api/v1/decision-signals/outcomes/stats`, `GET /api/v1/decision-signals/{signal_id}/outcomes`: truy vấn kết quả hậu kiểm và thống kê.
- `GET/PUT /api/v1/decision-signals/{signal_id}/feedback`: truy vấn hoặc ghi phản hồi useful / not useful.
- `POST /api/v1/decision-signals/reassess`: tính lại tín hiệu dưới các phong cách quyết định khác nhau dựa trên snapshot báo cáo lịch sử nguồn; `persist=false` chỉ xem trước, `persist=true` để server tính lại và lưu kết quả đã qua guardrail.

Các endpoint này kế thừa xác thực quản trị hiện có của `/api/v1/*`; khi `ADMIN_AUTH_ENABLED=true` cần cookie phiên quản trị hợp lệ.

## Hiệu quả lịch sử theo phong cách quyết định

#1758 bổ sung `profile_calibration` vào phản hồi `GET /api/v1/decision-signals/outcomes/stats` hiện có, không thêm endpoint, bảng cơ sở dữ liệu, mục cấu hình hay request dữ liệu giá. Các trường thống kê toàn cục cũ và tám breakdown đơn chiều giữ nguyên quy ước; một mẫu vẫn là một bản ghi outcome `(signal_id, horizon, engine_version)`, các chu kỳ đánh giá khác nhau của cùng một tín hiệu được đếm riêng, không được hiểu là số lượng tín hiệu độc lập.

`profile_calibration.minimum_completed_sample_size` cố định là `30`, breakdowns gồm:

- `decision_profile`
- `decision_profile_action`
- `decision_profile_horizon`
- `decision_profile_market_phase`
- `decision_profile_data_quality_level`
- `profile_source`

`dimensions` của mỗi bucket đều là trường có cấu trúc, không dùng chuỗi ghép. Hiệu chỉnh profile được diễn giải theo các nguồn sau:

- `decision_profile` đọc trường chính thức hiện tại của tín hiệu liên kết; `NULL` hoặc giá trị không hợp lệ được xếp vào `unknown`, không fallback thành `balanced`.
- `profile_source` đọc metadata hiện tại của tín hiệu liên kết, chỉ chấp nhận `auto_default`, `backfill_defaulted`, `legacy_unknown`, `user_selected`, các trường hợp khác xếp vào `unknown`. Đây là quy thuộc hiện tại chứ không phải snapshot tại thời điểm outcome; sau khi metadata bị thay thế hợp lệ, quy thuộc thống kê có thể thay đổi.
- `action`, `horizon`, `market_phase`, `data_quality_level` đọc các trường đã đóng băng của outcome. Khi tạo outcome mới, data quality ưu tiên dùng level tường minh của `data_quality_summary`; chỉ khi summary thiếu hoặc JSON hợp lệ không có level tường minh mới dùng `metadata.data_quality_level` đã chuẩn hoá. Outcome đã tồn tại sẽ không bị quy tắc đọc này âm thầm ghi lại.

Mỗi bucket áp dụng độc lập ngưỡng `completed >= 30`, bucket cha, mẫu toàn cục hay các bucket sibling khác đều không thể mở khoá nó. Khi mẫu chưa đủ, counts vẫn được trả về, nhưng `hit_rate_pct`, `avg_stock_return_pct`, `miss_rate_pct`, `unable_rate_pct`, `max_adverse_excursion_pct` đều là `null`; Web chỉ hiển thị cỡ mẫu và "Cỡ mẫu chưa đủ; chỉ để tham khảo.". Khi mẫu đủ:

- Tỷ lệ trúng là `hit / (hit + miss)`, tỷ lệ trượt là `miss / (hit + miss)`, neutral không tính vào hai mẫu số này.
- Tỷ lệ không thể đánh giá là `unable / total`.
- Mức tăng/giảm bình quân trong khoảng của mã dùng lại giá trị trung bình `stock_return_pct` của các outcome completed hiện có, không đại diện cho lợi nhuận chiến lược hay danh mục.
- Biến động bất lợi lớn nhất chỉ dùng giá đã lưu trong outcome. `buy/add/hold/watch/alert` tính theo `(start_price - min_low) / start_price`, `sell/reduce/avoid` tính theo `(max_high - start_price) / start_price`, kết quả không nhỏ hơn 0; khi thiếu giá, giá không hữu hạn hoặc giá khởi điểm không dương thì dòng đó không tính được. Bucket trả về giá trị lớn nhất trong các dòng tính được; khi không có dòng nào tính được thì là `null`, không đọc dữ liệu giá để bù chỉ số.

Web cung cấp ba lối vào cho người dùng "Thận trọng / Cân bằng / Quyết liệt" trong thẻ "Hiệu quả tín hiệu" sẵn có, mặc định cố định chọn Cân bằng, và chỉ cung cấp hai góc nhìn chi tiết "Theo hành động khuyến nghị" và "Theo khung thời gian đánh giá". Nó không xếp hạng, không đề xuất phong cách, cũng không thêm request, route, mục điều hướng hay mục cài đặt; khi backend cũ không có `profile_calibration` thì vẫn hiển thị thẻ thống kê ban đầu.

## Reassess preview và persist

`reassess` chỉ dùng snapshot báo cáo lịch sử đã lưu tương ứng với `source_report_id`. `persist=false` dùng để xem trước trước khi người dùng xác nhận; `persist=true` sẽ tính lại phía server với cùng `source_report_id + decision_profile`, không tin bất kỳ trường quyết định nào từ preview trước đó hoặc bộ nhớ đệm phía client.

Request chỉ hỗ trợ:

```json
{
  "source_report_id": 123,
  "decision_profile": "aggressive",
  "persist": false
}
```

Ranh giới hợp đồng:

- `source_report_id` là nguồn sự thật duy nhất, đánh giá lại chỉ đọc snapshot báo cáo lịch sử đã lưu tương ứng.
- Request chỉ cho phép `source_report_id`, `decision_profile`, `persist`. Không hỗ trợ `signal_id`, cũng không nhận các trường có thẩm quyền do client gửi lên như `action`, `score`, `confidence`, `horizon`, `invalidation`, `stop_loss`, `target_price`, `metadata`, `scoring_breakdown` hoặc `guardrail_result`; trường thừa sẽ trả về HTTP 422, không bị âm thầm bỏ qua.
- Đánh giá lại không âm thầm lấy giá realtime, cũng không dùng dữ liệu thị trường hiện tại để bù cho snapshot lịch sử.
- Việc kiểm tra nội dung báo cáo nguồn nhất quán giữa preview/persist: thiếu hoặc `source_report_id` không hợp lệ trả về HTTP 422; báo cáo không tồn tại trả về HTTP 404 `source_report_not_found`; báo cáo không phải báo cáo cổ phiếu trả về HTTP 400 `unsupported_report_type`; snapshot đã lưu không đủ để tạo tín hiệu quyết định trả về HTTP 400 `unsupported_report_snapshot`. Persist còn yêu cầu báo cáo nguồn có `created_at` hợp lệ, nếu không trả về HTTP 400 `unsupported_report_snapshot` và không ghi DB; preview không phụ thuộc vào trường vòng đời lưu trữ này.
- data quality được chuẩn hoá thành `high`, `medium`, `low`, `poor`, `unknown`, guardrail chỉ dùng mức đã chuẩn hoá.
- Preview thành công trả về `preview`, `item=null`, `created=false`; nó không ghi DB, cũng không xuất hiện trong danh sách, latest hay dòng thời gian.
- Persist thành công trả về `preview=null`, `item` có thẩm quyền từ backend và `persist_status`. `persist_status=created` nghĩa là tạo mới; `existing` nghĩa là bản ghi cùng identity dạng trường đã tồn tại và không bị sửa; `refreshed` nghĩa là được dùng lại và làm mới theo ngữ nghĩa expired refresh / dimension-fill hiện có. Trường tương thích `created` chỉ là `true` khi `created`. `persist_status` chỉ mô tả disposition của lần ghi này, không có nghĩa `item.status` nhất định là active; tín hiệu lịch sử mới tạo cũng có thể được trả về với `expired/invalidated` do đã hết hạn hoặc bị tín hiệu ngược chiều mới hơn thay thế.
- Reassess persist và lazy backfill dùng cùng một vòng đời lịch sử: `created_at` neo theo thời gian báo cáo nguồn, `expires_at` tính từ thời gian báo cáo, horizon, market và `market_phase_summary` đã lưu. Tóm tắt giai đoạn chỉ giữ `phase/session_date/minutes_to_open/minutes_to_close`; không dùng ngày lưu hay giá realtime để gán lại thời hạn hiệu lực.
- Thứ tự vô hiệu hoá tín hiệu ngược chiều cùng profile cũng được xét theo `created_at` bất biến của tín hiệu lịch sử, `updated_at` của expired refresh không thay đổi thứ tự ưu tiên lịch sử. Lưu báo cáo cũ không được loại bỏ tín hiệu ngược chiều mới hơn; item lịch sử còn trong hạn nhưng đã bị tín hiệu ngược chiều mới hơn thay thế sẽ được trả về với `invalidated`, và API trả về trạng thái cuối cùng trong cơ sở dữ liệu sau khi xử lý vô hiệu hoá.
- Item `created` ghi `source_type=analysis`, `source_report_id` gốc, `source_agent=decision_profile_reassess`, `trigger_source=web:decision_profile_reassess` và `decision_profile` chính thức; metadata lưu `profile_source=user_selected`, `profile_policy_version`, `signal_generation_version`, `scoring_version`, `scoring_breakdown`, `data_quality_level` và `guardrail_result` đầy đủ.
- Item `existing` giữ nguyên các source field và metadata ban đầu. Ví dụ khi phân tích thông thường đã tự động tạo tín hiệu `balanced/auto_default` cùng identity, người dùng xác nhận lại reassess balanced sẽ nhận về bản ghi đó, không bị ghi đè thành `user_selected`, cũng không báo là tạo mới thành công. Existing ở trạng thái kết thúc sẽ không được kích hoạt lại.
- Item `refreshed` giữ provenance tạo ban đầu bất biến (`source_type`, `source_report_id`, `source_agent`, `trigger_source`, `created_at`, v.v.), và dùng lại hai ngữ nghĩa con sẵn có của repository #1756: expired refresh cập nhật các trường quyết định được phép thay đổi, thời hạn hiệu lực và audit metadata của lần reassess này; active relaxed dimension-fill chỉ bổ sung horizon/market phase còn thiếu, giữ nguyên metadata gốc. Client phải lấy item do backend trả về làm chuẩn, không được chỉ dựa vào `refreshed` để suy ra metadata đã bị thay thế.
- `guardrail_result` là dữ liệu kiểm toán cho máy, ghi lại `raw_action`, `final_action`, `passed`, `violations`, `adjustments`, `adjusted`; `warnings` là tóm tắt cho người đọc. Test và logic client nên ưu tiên dựa vào `code` ổn định của warning, `message` chỉ dùng để hiển thị ở phiên bản đầu.
- `MIN_ACTIONABLE_CONFIDENCE = 0.5`. Mọi `buy/add` còn phải có horizon, invalidation hoặc stop loss, quan hệ giá hợp lệ, và data quality không được là `poor/unknown`; `buy/add` aggressive còn yêu cầu invalidation rõ ràng, và không nhận horizon `long`.
- Khi thiếu độ tin cậy/invalidation hoặc chất lượng dữ liệu không đủ, có thể hạ cấp có kiểm toán thành `watch`, và ghi `passed=true, adjusted=true`. Khi các quan hệ giá mâu thuẫn nhau, không thể lưu kế hoạch hợp lệ mà không sửa ngữ nghĩa snapshot lịch sử, nên ghi `passed=false`.
- `passed=false` của Preview-only vẫn hiển thị với HTTP 200, UI phải làm nổi bật `blocked_reason`. Khi persist tính lại ra `passed=false` thì trả về HTTP 400 `guardrail_blocked`, kèm `blocked_reason` và `warnings` có cấu trúc, không ghi DB, cũng không trả về `created=true`.
- Mỗi lần persist tính lại đều phải thoả `guardrail_result.passed=true` trước mới được vào chuỗi ghi; `item.action` của `created/refreshed` bằng `guardrail_result.final_action` của lần này. `existing` trả về bản ghi gốc cùng metadata gốc của nó, không giả tạo guardrail audit của lần này.
- Phân tích mặc định và lazy backfill vẫn chỉ tự động tạo `balanced`; người dùng có thể chọn tường minh và xác nhận lưu balanced, conservative hoặc aggressive, trong đó conservative/aggressive không được tự động tạo.
- aggressive không mang ngữ nghĩa nhiệt độ lấy mẫu của mô hình, cũng không tự động tạo ba bộ tín hiệu profile.

## Hiển thị trên Web

Lối vào Web nằm ở `/decision-signals`:

- Mặc định truy vấn `status=active`.
- Đầu trang cung cấp luồng chính "cổ phiếu hiện tại" ở cấp trang, độc lập với bộ lọc danh sách nâng cao. Sau khi người dùng gửi mã chính, chọn ứng viên tự động hoàn thành hoặc bấm chip ứng viên, latest active và dòng thời gian dùng chung một ngữ cảnh cổ phiếu đã áp dụng; chỉ sửa bản nháp ô nhập sẽ không kích hoạt truy vấn latest hay dòng thời gian.
- Ứng viên cổ phiếu hiện tại ưu tiên hiển thị các cổ phiếu đã phân tích gần đây; nếu không có ứng viên lịch sử, hoặc tải ứng viên lịch sử thất bại, sẽ hạ cấp sang hiển thị các cổ phiếu phổ biến có popularity cao và đang active trong chỉ mục cổ phiếu. Ứng viên chỉ là lối vào bấm thủ công, khi tải trang không tự gửi truy vấn; khi cả lịch sử lẫn chỉ mục cổ phiếu đều không dùng được thì chỉ hiển thị văn bản hạ cấp không có ứng viên.
- Ngữ cảnh cổ phiếu hiện tại hiển thị mã, tên và thị trường có thể suy ra đã áp dụng, đồng thời cung cấp lối xoá. Xoá sẽ đưa latest và dòng thời gian về trạng thái hướng dẫn, không ảnh hưởng bộ lọc danh sách nâng cao hay ngăn kéo chi tiết nguồn của danh sách.
- Hỗ trợ lọc danh sách nâng cao theo thị trường, mã cổ phiếu, hành động, giai đoạn thị trường, nguồn, ID báo cáo nguồn và trạng thái; các bộ lọc này không đồng nghĩa với ngữ cảnh cổ phiếu hiện tại, cũng không làm nhiễu truy vấn latest active.
- Dòng thời gian tín hiệu của một cổ phiếu dùng lại list API `GET /api/v1/decision-signals` hiện có, không thêm timeline endpoint. Dòng thời gian chỉ truy vấn sau khi đã áp dụng cổ phiếu hiện tại khác rỗng; khi chưa có cổ phiếu hiện tại chỉ hiển thị trạng thái hướng dẫn, không kéo market-only hay global timeline.
- Dòng thời gian chỉ hỗ trợ ba khoảng thời gian `30d`, `90d`, `180d`, mặc định `90d`; mỗi lần request tối đa 100 bản ghi. Nếu trả về `total > items.length`, Web sẽ hiển thị "Chỉ hiển thị 100 tín hiệu mới nhất. Hãy thu hẹp khoảng thời gian.", tránh âm thầm hiển thị quỹ đạo không đầy đủ.
- Bộ lọc dòng thời gian giữ form market, range, status và nút truy vấn riêng. Khi chọn cổ phiếu hiện tại mới, nếu suy ra được thị trường thì chỉ khởi tạo market của dòng thời gian trong lần này; sau đó người dùng có thể tự sửa market, truy vấn lấy theo snapshot form tại thời điểm bấm nút.
- Bộ lọc status của dòng thời gian chỉ hỗ trợ `all` và `active`: `all` không truyền `status`, `active` truyền `status=active`. P1 không cung cấp bộ lọc terminal status, cũng không lọc terminal ở frontend.
- Dòng thời gian hỗ trợ bộ lọc profile, dùng lại truy vấn server-side `decision_profile` của list API; `unknown` chỉ dùng để lọc và hiển thị các dòng legacy `NULL`. Danh sách nâng cao thông thường không thêm bộ lọc profile.
- Thống kê hiệu quả tín hiệu giữ quy ước outcome đã đánh giá toàn cục, không bằng số tín hiệu đang hiển thị, cũng không thay đổi theo cổ phiếu hiện tại hay bộ lọc danh sách nâng cao; khi số mẫu đã đánh giá là 0, Web hiển thị trạng thái rỗng không có mẫu thay vì một nhóm chỉ số `0/-`.
- Hiển thị trên Web ưu tiên đọc trường chính thức `decision_profile`, chỉ khi thiếu trường mới fallback về metadata legacy; tín hiệu lịch sử thiếu hoặc có profile không hợp lệ hiển thị là `unknown`, không bị gán nhầm là `balanced`.
- Bộ lọc market ở API / service và Web chỉ còn `vn`; cảnh báo đèn thị trường cũng chỉ hỗ trợ `vn`.
- Ngăn kéo chi tiết hiển thị hành động, trạng thái, điểm, độ tin cậy, chu kỳ, chất lượng kế hoạch, giai đoạn thị trường, kế hoạch giá, rủi ro, điều kiện quan sát, bằng chứng, chất lượng dữ liệu và metadata.
- Ngăn kéo chi tiết hoặc ngữ cảnh trang đã có ID báo cáo nguồn có thể khởi tạo reassess preview; khi không có ID báo cáo nguồn khả dụng thì lối vào bị vô hiệu hoá. Bản thân preview không được thêm vào danh sách, latest hay dòng thời gian; sau khi qua guardrail, người dùng có thể xác nhận lần hai để lưu. Lưu sẽ request lại `persist=true`, thành công thì chỉ dùng `item` từ backend trong phản hồi; `created`, `existing`, `refreshed` dùng phản hồi khác nhau, existing không bị mô tả là tạo mới, existing ở trạng thái kết thúc không bị chèn lạc quan vào active latest/dòng thời gian, chỉ created/refreshed mới cập nhật theo trạng thái trả về và làm mới các view liên quan. Web không ghép preview thành tín hiệu cục bộ.
- Warning điều chỉnh của guardrail khi lưu sẽ được giữ lại hiển thị. Nếu persist tính lại bị guardrail chặn, Web hiển thị `blocked_reason` và warning có cấu trúc, giữ preview để người dùng hiểu, và không thêm kết quả thất bại vào dòng thời gian.
- Form phân tích ở trang chủ không cung cấp `decision_profile`; đường tự động tạo mặc định vẫn chỉ dùng `balanced`.
- Web chỉ có thể đánh dấu tín hiệu là `closed`, `invalidated` hoặc `archived`, không cung cấp khôi phục trạng thái kết thúc về active.
- Chi tiết báo cáo lịch sử không còn nhúng hiển thị tín hiệu `source_type=analysis` gắn với báo cáo, cũng không kích hoạt truy vấn tín hiệu `source_report_id` do mở chi tiết báo cáo; khi cần xem tín hiệu nguồn của báo cáo, thống nhất vào trang `/decision-signals` để lọc chính xác theo ID báo cáo nguồn, hoặc mở deep link `/decision-signals?sourceReportId=<recordId>`. Cả bộ lọc này và deep link đều dùng truy vấn chính xác `source_type=analysis + source_report_id`, để giữ lối vào lazy backfill best-effort cho báo cáo cũ.
- Trang danh mục truy vấn bất đồng bộ tín hiệu latest active của mỗi vị thế duy nhất, một mã truy vấn thất bại chỉ hiển thị nhắc nhở hạ cấp, không chặn snapshot danh mục hay tín hiệu của các vị thế khác.

Mọi enum hiển thị cho người dùng phải dùng nhãn i18n; ID kỹ thuật, mã cổ phiếu, tên trường API, env key, ví dụ URL có thể giữ tiếng Anh.

## Decision profile identity

Sau #1756, `decision_profile` là trường nullable chính thức của `decision_signals`, đồng thời metadata giữ lại các trường tương thích:

- `decision_profile=balanced`
- `profile_source=auto_default`: đường tạo từ phân tích mới thông thường.
- `profile_source=backfill_defaulted`: đường lazy backfill báo cáo lịch sử.
- `profile_policy_version=decision-profile-v1`
- `signal_generation_version=legacy-report-extractor-v1`
- `decision_signal_metadata_version=decision-signal-metadata-v1`

- Khi ghi mới, `decision_profile` hợp lệ ở cấp cao nhất được ưu tiên; `null` tường minh, giá trị rỗng hoặc giá trị không hợp lệ ở cấp cao nhất bị từ chối trực tiếp. Chỉ khi cấp cao nhất thiếu mới fallback sang `metadata.decision_profile` hợp lệ; khi cả hai đều thiếu hoặc profile trong metadata không hợp lệ thì mặc định ghi `balanced`.
- Ghi mới sẽ đồng bộ `metadata.decision_profile` thành giá trị trường chính thức, tránh xung đột hai nguồn; metadata bị bỏ qua hoặc `null` tường minh đều xử lý như không có metadata, object được sao chép nông, không phải object thì bị từ chối.
- Khi PATCH bỏ qua metadata thì giữ giá trị gốc, `null` tường minh thì xoá thành SQL `NULL`, object thì thay toàn bộ. Khi profile chính thức khác `NULL` sẽ ghi đè giá trị xung đột trong metadata; khi profile chính thức là legacy `NULL` sẽ gỡ profile key khỏi object trong request, và không nâng nó thành trường chính thức.
- Ghi tự động vô hiệu hoá cũng tuân theo ngữ nghĩa trường chính thức có thẩm quyền: profile chính thức khác `NULL` thì đồng bộ profile trong metadata; legacy `NULL` thì chỉ nối thêm thông tin vô hiệu hoá, giữ metadata legacy gốc, không chèn hay xoá profile.
- Legacy / unknown chỉ được biểu thị bằng `NULL` trong cơ sở dữ liệu. Tự động tạo thông thường và lazy backfill không ghi `scoring_version` hay `scoring_breakdown`; chỉ đường reassess do người dùng chủ động khởi tạo mới sinh và kiểm toán các trường này theo profile policy. Điều này không có nghĩa tự động tạo ba bộ profile, cũng không bao gồm profile-aware outcome calibration của #1758.
- Ngữ nghĩa lazy backfill: bỏ qua profile thì giữ lazy backfill cũ theo `source_type=analysis + source_report_id`; `decision_profile=balanced` có thể tạo backfill balanced; `decision_profile=unknown`, `conservative`, `aggressive` không tự động tạo dòng. Backfill và reassess persist dùng chung thời gian báo cáo nguồn, TTL lịch sử và phán định superseded, không tồn tại vòng đời lịch sử thứ hai.

## Metadata cấu trúc thị trường

Nếu phân tích cổ phiếu thông thường và phân tích cổ phiếu bằng Agent mang theo `market_structure_context`, khi tự động trích xuất `DecisionSignal` sẽ nối thêm các trường ít nhạy cảm sau vào metadata:

- `market_structure_version`
- `market_theme_version`
- `stock_market_position_version`
- `market_structure_status`
- `primary_theme`
- `theme_phase`
- `stock_role`
- `market_structure_risk_tags`

Các trường này chỉ dùng để giải thích bối cảnh chủ đề mà tín hiệu nằm trong đó, không tham gia tính toán `action`, `score`, `horizon`, khoá khử trùng lặp cùng nguồn hay vòng đời. Chúng cũng không phải bằng chứng cổ phiếu dẫn dắt chủ đề; khi `market_structure_risk_tags` hoặc bằng chứng còn thiếu cho thấy cổ phiếu thành phần, leader stocks chưa đầy đủ, client và phân tích hậu kiểm nên xử lý như bằng chứng chủ đề đã hạ cấp.

`provider` / `dataset` trong các trường snapshot đến từ metadata của luồng trích xuất cấu trúc thị trường, là bằng chứng được lưu sau khi chạy, không tham gia định tuyến LLM provider/model, phân giải `base URL`, ghi ngược `.env` hay di chuyển cấu hình; phạm vi có thể kiểm chứng xem `src/schemas/market_structure.py`.

## Cảnh báo, thông báo và rủi ro danh mục

- Khi cảnh báo thật ở cấp cổ phiếu được kích hoạt, sẽ ưu tiên liên kết tín hiệu latest active của cùng mã, và ghi `decision_signal_summary` ít nhạy cảm vào `alert_triggers.diagnostics`.
- Khi không có tín hiệu active, alert worker chỉ tạo tín hiệu tối thiểu `source_type=alert/action=alert`.
- `trace_id=alert-rule-<hash>` của tín hiệu cảnh báo chỉ dùng để khử trùng lặp best-effort khi thử lại cùng nguồn, không ghi đè bản thân tín hiệu active.
- Thông báo chỉ dùng các trường tóm tắt công khai: `action`/`action_label`, `horizon`, `source_report_id`, `confidence`, `score`, `entry_low`/`entry_high`, `stop_loss`, `target_price`, `reason`, `watch_conditions`, `invalidation`, `risk_summary`, `catalyst_summary`, `expires_at`; trường trống thì ẩn. Cuối khối luôn kèm câu miễn trừ "không phải khuyến nghị đầu tư" (nhãn `not_investment_advice` trong `src/report_language.py`).
- Các trường văn bản (`reason`, `watch_conditions`, `invalidation`, `risk_summary`, `catalyst_summary`) hiển thị trọn vẹn sau khi sanitize, không cắt theo số ký tự. Giá trị list/dict được DB lưu dưới dạng chuỗi JSON sẽ được giải mã lại; danh sách nhiều mục hiển thị mỗi mục một dòng. `confidence` (0–1) hiển thị dạng %, giá định dạng kiểu Việt Nam, `expires_at` (UTC trong DB) đổi sang giờ của thị trường (`Asia/Ho_Chi_Minh`).
- Thông báo không được xuất `metadata`, `evidence` của tín hiệu, raw diagnostics, webhook URL, token hay cookie.
- `decision_signal_risk` của `GET /api/v1/portfolio/risk` chỉ thống kê các tín hiệu active `sell/reduce/alert` trong danh mục hiện tại, truy vấn thất bại thì fail-open.

Chi tiết thêm về cảnh báo và thông báo xem `docs/alerts.md` và `docs/notifications.md`.

## Đánh giá hậu kiểm và phản hồi

P5 dùng các bảng sidecar để lưu phản hồi người dùng và kết quả hậu kiểm, không mở rộng bảng chính `decision_signals`:

- `decision_signal_feedback` lưu phản hồi `useful|not_useful` mới nhất của mỗi tín hiệu, lý do/ghi chú tuỳ chọn và nguồn.
- `decision_signal_outcomes` lưu kết quả đánh giá hậu kiểm một cách idempotent theo `(signal_id, horizon, engine_version)`.
- Hiện tại `engine_version=decision-signal-v1`.
- Đánh giá hậu kiểm chỉ hỗ trợ `1d/3d/5d/10d` kiểm chứng được bằng nến ngày; `intraday/swing/long`, hành động không định hướng, thiếu giá và không đủ forward bars sẽ ghi `eval_status=unable` cùng `unable_reason` rõ ràng.
- Khi đánh giá sẽ đóng băng các chiều thống kê như action, market, market_phase, source_type, source_agent, plan_quality, data_quality_level, holding_state, thống kê lịch sử không phụ thuộc vào live join sau này.

## Ranh giới che giấu dữ liệu và ít nhạy cảm

Ghi tín hiệu và cập nhật trạng thái dùng `sanitize_decision_signal_text()` và `sanitize_decision_signal_payload()` trong `src/utils/sanitize.py`:

- Trường văn bản, trường JSON và văn bản ngắn dạng hiển thị được che giấu trước khi ghi.
- Bao phủ key nhạy cảm, Bearer, header hoặc phép gán Authorization/Cookie, chuỗi dạng token, webhook URL, URL userinfo, cũng như URL mang tham số query/fragment nhạy cảm.
- URL bằng chứng thông thường được giữ lại, đảm bảo truy vết được nguồn.
- `trace_id` là trường định danh khử trùng lặp cùng nguồn; nếu chứa credential sẽ bị che giấu, API sẽ từ chối request, thay vì lưu giá trị định danh đã bị redaction phá hỏng.
- Phần hiển thị JSON trên Web chỉ hiện dữ liệu đã được backend che giấu, không nên ghép lại raw diagnostics hay giá trị cấu hình.

Nghiệm thu toàn cục của P7 là xác nhận kho tín hiệu, tóm tắt thông báo và hiển thị trên Web không làm lộ thông tin nhạy cảm như token, cookie, webhook URL, API key, mật khẩu email.

## Di chuyển dữ liệu và rollback

#1756 thực hiện migration không phá huỷ trên SQLite.

Ghi chú di chuyển:

- Sau khi nâng cấp không cần thêm `.env`, `.env.example` hay mục cài đặt Web.
- SQLite hiện có chỉ `ALTER TABLE ADD COLUMN decision_profile` khi thiếu cột, không drop/rebuild `decision_signals`, cũng không xoá index cũ.
- Migration tạo idempotent các profile-aware index, và phân tích phòng thủ `metadata_json` theo từng dòng (row-by-row): chỉ `metadata.decision_profile` hợp lệ được backfill vào trường chính thức; JSON không hợp lệ, không phải object hoặc profile không hợp lệ giữ `NULL`. Log khởi động ghi lại thống kê backfilled, invalid JSON, non-object, invalid profile và skipped existing profile; các thống kê này chỉ để chẩn đoán, không chặn khởi động.
- Báo cáo lịch sử cũ không được backfill hàng loạt. Chỉ khi gọi tường minh endpoint danh sách tín hiệu hoặc trên trang Tín hiệu AI của Web kích hoạt truy vấn chính xác `source_type=analysis + source_report_id` theo ID báo cáo nguồn mà không có kết quả, mới lazy backfill best-effort.
- Dữ liệu `decision_signals`, feedback và outcome đã có giữ tương thích.

Ghi chú rollback:

- Hiện không có công tắc `DECISION_SIGNAL_*`; cách rollback để tắt trích xuất/ghi tín hiệu là revert code liên quan.
- Sau rollback, các luồng chính như lưu báo cáo thông thường, kích hoạt cảnh báo, gửi thông báo và rủi ro danh mục vẫn chạy theo đường hiện có.
- Rollback không tự động xoá dữ liệu lịch sử `decision_signals`, `decision_signal_feedback` hay `decision_signal_outcomes`; nếu cần dọn dẹp, maintainer nên xây dựng chiến lược dọn dữ liệu riêng.
