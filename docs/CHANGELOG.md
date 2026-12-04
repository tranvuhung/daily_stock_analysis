# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

> For user-friendly release highlights, see the [GitHub Releases](https://github.com/ZhuLinsen/daily_stock_analysis/releases) page.

## [Unreleased]

- [feat] Module tích hợp API Core Back-office TVSI `src/integrations/backoffice/` (chỉ đọc, mặc định tắt; bật bằng `BACKOFFICE_BASE_URL`, `BACKOFFICE_CLIENT_ID`, `BACKOFFICE_CLIENT_SECRET`). Token service account được cache và làm mới sớm; thử lại khi lỗi mạng, HTTP 5xx hoặc `E999`; mã lỗi nghiệp vụ BE (`8003`, `E996`, `E999`...) đổi thành exception riêng. Tiểu khoản, vị thế, tiền, watchlist được chuẩn hoá sang `src/schemas/backoffice.py` (bỏ vị thế `marketPrice = 0`, che PII khi gửi LLM); các API P1 tạm trả dữ liệu thô. Biến tuỳ chọn `BACKOFFICE_TIMEOUT_SECONDS`, `BACKOFFICE_SLOW_TIMEOUT_SECONDS`, `BACKOFFICE_MAX_RETRIES`. Chưa nối vào tính năng nào. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Lớp ngữ cảnh khách Back-office `CustomerContextResolver`: xác minh `AccountNo` thuộc `UserId` theo `GetAccountList` (cache ngắn hạn theo khách) trước khi gọi API dữ liệu; sai định dạng bị chặn không gọi BE, tiểu khoản không thuộc khách hoặc không hoạt động bị từ chối. Chưa nối vào tính năng nào. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Đồng bộ danh mục khách TVSI từ Core Back-office: bảng đăng ký `backoffice_customers` và lệnh `python -m src.services.backoffice_sync_service register|sync|disable`. Vị thế và tiền của tiểu khoản đang hoạt động được ghi vào tài khoản danh mục `source=backoffice` (cột mới `source`, `external_account_no`, `account_type`; DB SQLite cũ tự thêm cột, tài khoản cũ là `manual`), dùng đúng số của core, không tính lại; tài khoản này chỉ đọc (ghi giao dịch / tiền trả 409), không xuất hiện trong danh sách và phép gộp "tất cả tài khoản" mặc định, và tool chat `get_portfolio_snapshot` từ chối đọc. Mỗi lượt đồng bộ trả tập mã cần phân tích = watchlist ∪ vị thế. Chưa chạy theo lịch, chưa đưa vào luồng phân tích. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Đồng bộ Back-office theo lịch (Bước 3b, opt-in): `BACKOFFICE_DAILY_SYNC_ENABLED=true` chạy `sync` trước mỗi lượt phân tích theo `STOCK_LIST` (kể cả lượt theo lịch), lỗi đồng bộ không làm dừng phân tích; `BACKOFFICE_ANALYZE_CUSTOMER_SYMBOLS=true` gộp watchlist ∪ mã đang nắm của khách vào lượt phân tích, mỗi mã chỉ phân tích một lần mỗi ngày. Tiểu khoản margin có hạn chế `margin_data_unavailable` (chờ API margin của BE). Xem `docs/tvsi-integration/backoffice-integration.md`.
- [fix] Adapter Back-office đọc đúng trường chứng khoán mua chờ về `pendingReceiveQtyT1` / `pendingReceiveQtyT2` mà BE đang trả (trước đây chỉ nhận tên dự kiến `pending_receive_qty_01/_02` nên số lượng chờ về luôn bằng 0).
- [feat] Đồng bộ margin Back-office (Bước 3c): client `get_margin` (`GET /Account/Margin`) và `get_margin_batch` (`POST /Account/MarginBatch`), schema `BackofficeMargin`, mã lỗi `E991` → `BackofficeInvalidAccountError`. Mỗi lượt đồng bộ ghi số margin của core (Rtt, ngưỡng, trạng thái, dư nợ...) vào `backoffice.margin` trong snapshot của tiểu khoản margin đang hoạt động; tiểu khoản không lấy được margin vẫn đồng bộ vị thế / tiền và giữ hạn chế `margin_data_unavailable`. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Lưu watchlist của khách Back-office vào bảng mới `watchlists` / `watchlist_items` (nguồn `backoffice`, chỉ đọc, thay toàn bộ mỗi lần đồng bộ, không tạo bản trùng; BE lỗi thì giữ bản đã lưu). Tập mã gộp vào phân tích chỉ còn mã cổ phiếu: chứng quyền và chứng chỉ quỹ của khách vẫn đồng bộ vào danh mục nhưng không được phân tích. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Xác thực khách cho API theo khách (Bước 2b tích hợp Back-office): client `verify_customer_token` gọi `GET /connect/verifyToken` bằng token iTrade của khách, kiểm `data.userId` trùng `UserId` của request; `CustomerAuthenticator` xác thực token rồi đối chiếu tiểu khoản, cache thành công 60 giây theo băm token; dependency FastAPI `api/customer_auth.py::require_customer_context` (header `Authorization`, `X-TVSI-User-Id`, `X-TVSI-Account-No`) trả 401 / 400 / 403 / 503, lỗi BE không bao giờ được coi là xác thực thành công. Bộ xử lý `HTTPException` giữ header của exception (ví dụ `WWW-Authenticate`). Chưa có endpoint theo khách. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] API theo khách `/dsa/v1/*` cho iTrade (chỉ đọc): `GET /dsa/v1/accounts`, `/dsa/v1/portfolio`, `/dsa/v1/margin`, `/dsa/v1/watchlists`, xác thực bằng token iTrade của khách qua `require_customer_context` (không dùng cookie quản trị). Số liệu gọi Back-office trực tiếp, cache 30 giây theo tiểu khoản; tiền và khối lượng trả dạng chuỗi thập phân; mã chứng quyền / chứng chỉ quỹ có `analyzable=false`. Tiểu khoản không hoạt động 403, margin với tiểu khoản thường 400, BE chưa có dữ liệu margin 404, lỗi BE 503. Log truy cập che định danh. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Báo cáo AI trong API theo khách (giai đoạn 3): `GET /dsa/v1/symbols/{symbol}/analysis` trả báo cáo AI đã lưu của một mã cổ phiếu (mới nhất trong 30 ngày, hoặc theo `date`), kèm lãi / lỗ và khoảng cách tới giá cắt lỗ nếu tiểu khoản của khách đang nắm mã; `/dsa/v1/watchlists` thêm `latest_analysis` cho từng mã. Khách xem không kích hoạt phân tích, không gọi LLM. Nội dung AI luôn kèm `disclaimer` (bản nháp `draft-2026-12-03`, chờ Pháp chế duyệt). Mã không phải cổ phiếu trả 400 `not_analyzable`. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Đăng ký khách bằng popup đồng ý cho API `/dsa/v1`: `GET /dsa/v1/registration` trả trạng thái và nội dung chấp thuận (bản nháp `draft-2026-12-03`, chờ Pháp chế), `POST /dsa/v1/registration` ghi đồng ý / từ chối. Mọi endpoint dữ liệu `/dsa/v1` giờ yêu cầu khách đã đồng ý, chưa đăng ký hoặc từ chối trả 403 `registration_required` (thay đổi hành vi với client đang gọi). Đồng ý ⇒ bật đồng bộ danh mục và phân tích mã của khách; từ chối / huỷ ⇒ tắt đồng bộ. Mỗi quyết định ghi vào bảng mới `backoffice_customer_consents` (chỉ thêm). Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Lưu vết nội dung AI giao cho khách qua `/dsa/v1`: mỗi báo cáo theo mã và mỗi tóm tắt AI trong watchlist ghi một dòng vào bảng mới `ai_content_audit` (chỉ thêm) gồm khách, mã, `analysis_history.id`, mô hình, hash đầu vào, hash nội dung đã trả, phiên bản disclaimer, thời điểm. Ghi lỗi thì không giao nội dung AI (báo cáo theo mã trả 503 `analysis_unavailable`, watchlist bỏ tóm tắt). Mọi response `/dsa/v1` có header `X-Request-Id`, trùng `rid` trong log truy cập. Tra cứu bằng `python -m src.services.ai_content_audit_service list`. Xem `docs/tvsi-integration/backoffice-integration.md`.
- [feat] Cờ bật/tắt chủ động cho từng nguồn dữ liệu: thêm `VCI_ENABLED`, `SSI_ENABLED`, `YFINANCE_ENABLED` (mặc định `true`) bên cạnh các cờ sẵn có, đọc chung qua `data_provider/source_flags.py`. Nguồn bị tắt không được khởi tạo, bị loại khỏi chuỗi giá realtime và hiện `unconfigured` + `disabled_by_flag` trong `/api/v1/data/overview`; `VCI_ENABLED=false` tắt luôn BCTC Vietcap IQ. Workflow chạy hằng ngày nhận và in trạng thái các cờ.
- [feat] Nguồn FireAnt tuỳ chọn (`FIREANT_ENABLED`, mặc định `false`): tự lấy token khách từ bundle JS của web FireAnt, chỉ gửi GET. Dùng làm nến ngày dự phòng (P3, giá điều chỉnh bằng `adjRatio`, trùng VCI 100% trên 5 mã đối chiếu, chưa ghi `stock_daily`), dự phòng định giá / cổ tức / giao dịch nội bộ khi thiếu FiinTrade và BCTC khi Vietcap IQ tắt hoặc lỗi. Biến mới `FIREANT_PRIORITY`, `FIREANT_TOKEN`, `FIREANT_CALL_TIMEOUT`, `FIREANT_MIN_INTERVAL`, `FIREANT_BASE_URL`, `FIREANT_WEB_URL`.
- [feat] `get_stock_money_flow` thêm khoá `daily` khi bật FireAnt: khối ngoại, tự doanh (khớp lệnh / thoả thuận), cung cầu và room theo từng phiên, kèm ròng 5/10/20 phiên; các khoá cũ giữ nguyên. Không có FiinTrade thì số theo kỳ tự tính theo 1/5/20 phiên (`period_source: fireant_daily`).
- [improve] Ngân hàng: khi quý mới nhất thiếu CAR (Vietcap IQ chỉ có CAR theo năm) và FireAnt đang bật, lấy CAR của kỳ gần nhất có số kèm `bank_ratios.car_period`; prompt và dòng chỉ số ngân hàng của báo cáo hiện kỳ, ví dụ "CAR 14.61% (2025)".
- [test] Thêm `tests/test_source_flags.py`, `tests/test_fireant_fetcher.py` (offline) và `FireAntDriftTestCase` (network) đối chiếu close đã điều chỉnh của FireAnt với VCI.
- [docs] `docs/data-source-stability.md` thêm mục FireAnt và bảng cờ bật/tắt nguồn; `docs/vn-data-coverage.md` thêm các API FireAnt đang gọi và cập nhật mức đáp ứng API 3, 7, 8, 9, 10.
- [feat] Báo cáo tài chính Việt Nam từ Vietcap IQ: `VciFetcher.get_financial_report` gọi 3 báo cáo (`financial-statement?section=INCOME_STATEMENT|BALANCE_SHEET|CASH_FLOW`) và `statistics-financial` của `iq.vietcap.com.vn` (4 request/mã, cache 6 giờ), nhận diện mẫu DN thường / chứng khoán / ngân hàng / bảo hiểm. `fundamental_context` nay có `earnings.financial_report` (giữ tên trường cũ `report_date` / `revenue` / `net_profit_parent` / `operating_cash_flow` / `roe`; thêm kỳ, ngày công bố, tổng tài sản / nợ / VCSH, EPS, chỉ số ngân hàng, 4 quý và 3 năm gần nhất) và khối `growth` (tăng trưởng so cùng kỳ, biên gộp / ròng, nợ/VCSH) thay cho `not_supported`. Prompt in số tiền theo tỷ VND kèm bảng 4 quý gần nhất; báo cáo / thông báo hiện bảng tóm tắt tài chính khi có số. Biến mới `VCI_FINANCIALS_ENABLED` (mặc định `true`) và `VCI_IQ_BASE_URL`; lỗi nguồn chỉ làm khối `growth` thành `failed`, phân tích vẫn chạy.
- [improve] Bảng "Tóm tắt tài chính" của báo cáo hiển thị theo mẫu BCTC: ngân hàng dùng nhãn "Tổng thu nhập hoạt động" / "Thu nhập HĐ so cùng kỳ", cột NIM thay biên gộp và thêm dòng chỉ số ngân hàng (NPL, CASA, LDR, CIR, bao phủ nợ xấu); bảo hiểm dùng nhãn "Doanh thu thuần KD bảo hiểm" và cột biên lợi nhuận ròng; thiếu biên gộp thì dùng biên ròng.
- [improve] BCTC Vietcap IQ: gắn cờ `yoy_warning = "scope_change_suspected"` khi tăng trưởng so cùng kỳ nghi bị méo do đổi phạm vi hợp nhất (số năm trước chưa trình bày lại; điểm gãy YoY doanh thu kèm tổng tài sản đổi mạnh cùng chiều, và YoY doanh thu / lợi nhuận trái dấu). Khối `growth` thêm `yoy_warning` / `yoy_note` khi có cờ; prompt thêm dòng cảnh báo; bảng "Tóm tắt tài chính" của báo cáo gắn ⚠️ vào ô so cùng kỳ kèm chú thích.
- [docs] `docs/vn-data-coverage.md` thêm các API Vietcap IQ đang gọi, cách chọn mã khoản mục theo mẫu biểu và cập nhật mức đáp ứng API 8 (BCTC).
- [docs] Thêm `docs/vn-data-coverage.md`: liệt kê 10 endpoint FiinTrade đang gọi (hàm trong repo, mục đích), mức đáp ứng của từng nhóm dữ liệu so với kế hoạch Data Service, dữ liệu còn thiếu theo ưu tiên (lịch nghỉ lễ, BCTC, trường sở trong lịch sử nến…) và các rủi ro độ tin cậy.
- [fix] Web: màu giá ở phần đầu báo cáo trang chủ và bảng xu hướng lịch sử mã nay theo quy ước Việt Nam (tăng = xanh, giảm = đỏ; trước đây đảo ngược theo quy ước Trung Quốc). Giá hiển thị kiểu Việt Nam qua `formatSharePrice` (`23600.00` → `23.600`), phần trăm dùng dấu phẩy thập phân (`+1.94%` → `+1,94%`); `formatPct`/`formatSignedPct` dùng chung nên % ở trang Danh mục cũng đổi theo.
- [fix] Báo cáo agent bị quản trị rủi ro hạ bậc không còn cắt cụt phần tổng quan giữa chữ (vd. HCM "khuyến nghị duy tr… Kết luận cuối sau quản trị rủi ro"): trần 800 ký tự của `analysis_summary` nay chỉ áp cho thân bài LLM viết, tiền tố "[Hạ bậc do quản trị rủi ro: …]" và câu "Kết luận cuối sau quản trị rủi ro" nối thêm sau và không bị cắt (trước đây hai phần này chiếm ~165 ký tự của hạn mức). Khi buộc phải rút gọn (`analysis_summary`, `one_sentence`, `key_points`), văn bản được cắt ở ranh giới câu gần nhất, không có thì ở ranh giới từ kèm "…". Bản ghi cũ trong lịch sử không được sửa lại.
- [fix] Hỏi đáp: hỏi tiếp về mã khác bằng câu không có từ khoá chuyển mã (vd. đang ở BSR hỏi "Give an in-depth analysis of NLG", "NLG thì sao?") không còn bị giữ mã cũ rồi trả lời về BSR. `resolve_stock_scope` nay tự chuyển khi câu chỉ nêu đúng một mã mới có trong stock index (trừ mã trùng thuật ngữ như CEO/VND/CPI), nhận thêm dạng "analysis", và lượt đầu nêu một mã thì nhận mã đó. Backend là nơi quyết định duy nhất: sự kiện SSE `accepted` thêm trường `active_stock_code`, `GET /api/v1/agent/chat/sessions/{id}` thêm `session_state.active_stock_code`; Web bỏ logic regex chuyển mã / so sánh riêng và dùng mã backend trả về (backend cũ không có trường này thì Web giữ mã đã gửi).
- [feat] Thêm `scripts/run-app-lan.sh` để truy cập Web UI/API qua địa chỉ IP của máy (điện thoại, máy khác cùng mạng LAN). Đây là lớp bọc của `scripts/run-app.sh`: bind `0.0.0.0` (không sửa `.env`), tự dò IP LAN để in URL, kiểm tra health qua IP đó, cảnh báo khi `ADMIN_AUTH_ENABLED` chưa bật hoặc tường lửa macOS có thể chặn.
- [fix] `scripts/run-app.sh serve` nay tôn trọng `RUN_HOST`: file env tạm ghi đè thêm `WEBUI_HOST`. Trước đây chế độ kiểm chứng luôn bind theo `WEBUI_HOST` của `.env`, bỏ qua `RUN_HOST`. Mặc định vẫn là `127.0.0.1`.
- [fix] Báo cáo phân tích và câu trả lời Hỏi đáp tiếng Việt không còn lẫn chữ tiếng Hàn/Nhật do model tự chèn (vd. "đường 히스토그램 âm"): bộ lọc `src/agent/output_language_guard.py` nay nhận diện cả chữ Hàn và kana tiếng Nhật ngoài chữ Hán, và được áp dụng thêm cho các trường văn bản LLM của báo cáo phân tích (gồm `dashboard`) trước khi lưu lịch sử/gửi thông báo; bước này chỉ làm sạch tất định, không gọi thêm LLM. Bản ghi cũ trong lịch sử không được sửa lại.
- [feat] Thêm chiến lược dựng sẵn "Phân tích thuần kỹ thuật" (`pure_technical`): chỉ dựa vào MA, MACD, RSI, khối lượng, mô hình nến và hỗ trợ/kháng cự, không dùng tin tức hay dữ liệu cơ bản; chỉ kích hoạt thủ công (`AGENT_SKILLS`, trường `skills` của API, `/ask`, Web UI), router auto không tự chọn.
- [fix] Báo cáo hằng ngày, tiêu đề thông báo, chữ trên ảnh chia sẻ, thông điệp chống nhiễu cảnh báo, kết quả gửi thử Webhook và chẩn đoán cấu hình thông báo không còn hiển thị tiếng Trung; nội dung lấy theo nhãn `vi`/`en` của `REPORT_LANGUAGE`. **Lưu ý tương thích:** tiêu đề email mặc định đổi thành `📈 Báo cáo phân tích cổ phiếu - <ngày>`, trường `title` của Webhook (Bark, `$title` trong `CUSTOM_WEBHOOK_BODY_TEMPLATE`), tiêu đề Gotify/ntfy/Pushover/Slack đổi thành `Báo cáo phân tích cổ phiếu`, tên bot Discord đổi thành `Bot phân tích cổ phiếu`; bộ lọc phía người nhận đang khớp theo tiêu đề cũ cần cập nhật.
- [improve] Ảnh chia sẻ không còn tự gắn thương hiệu Xiaohongshu mặc định khi chưa cấu hình `SHARE_IMAGE_XIAOHONGSHU_*`; hậu tố cắt bớt nội dung đổi thành `...(Quá dài, đã rút gọn)`.
- [docs] Dịch toàn bộ tài liệu chuyên đề trong `docs/` từ tiếng Trung sang tiếng Việt (giữ nguyên thẻ loại thay đổi của CHANGELOG và các chuỗi literal mà code còn đọc/xuất); cập nhật nội dung lỗi thời theo code: ngôn ngữ WebUI `vi`/`en`, `REPORT_LANGUAGE` chỉ `vi`, nhãn ảnh chia sẻ `vi`/`en`, tiêu đề `## Data Limitations` trong prompt, số bất biến Baseline là chín.
- [fix] Tỷ lệ khối lượng của nến trong phiên không còn so thẳng volume tới giờ hiện tại với ngày đủ phiên (vd. 0.33 lúc 10:10 bị đọc là "thanh khoản thấp, rũ bỏ tích cực"): `StockTrendAnalyzer` quy đổi volume ra cả phiên theo thời gian giao dịch đã trôi qua (bỏ nghỉ trưa), không phân loại khi mới qua dưới 20% phiên; trả thêm `volume_ratio_basis` (`full_day` / `projected_intraday` / `intraday_too_early`). `volume_change_ratio` so với hôm qua cũng được quy đổi tương tự.
- [fix] Kho tin cục bộ đưa vào prompt tách "tin riêng của mã" và "tin thị trường chung" thành hai khối; tin thị trường không còn nằm dưới tiêu đề "Kho bằng chứng tin tức cục bộ (<mã>)" và không được tính là bằng chứng tin của mã.
- [fix] Chế độ Agent: `search_performed` phản ánh việc Agent thực sự gọi tool tìm kiếm (trước đây luôn `false`), và snapshot lưu thêm `agent_news_evidence` (tiêu đề, URL, nguồn, ngày, trích đoạn của các tin tool đã trao cho Agent, tối đa 30) để truy nguồn số liệu trong báo cáo.
- [fix] Giá điểm bắn tỉa bị lưu nhỏ hơn 1000 lần (vd. "51.500 VND" thành `51.5`) vì dấu "." hàng nghìn kiểu Việt Nam bị đọc là thập phân, làm sai `analysis_history.ideal_buy/secondary_buy/stop_loss/take_profit`, `decision_signals` và kết quả backtest (chốt lời gần như luôn "trúng"). Parser nay hiểu dấu "." hàng nghìn và quy đổi giá trị viết theo nghìn đồng dựa trên giá hiện tại; thêm `scripts/fix_sniper_units.py` (dry-run mặc định, `--apply` sao lưu DB trước, `--rerun-backtest` tính lại backtest) để sửa dữ liệu cũ.
- [fix] Báo cáo agent sau khi quản trị rủi ro hạ bậc không còn tự mâu thuẫn (vd. tiêu đề "Nắm giữ -> Bán" nhưng thân bài "tiếp tục giữ vị thế quan sát"): câu tóm tắt một dòng, `phase_decision.immediate_action` và `buy_reason` được viết lại theo tín hiệu sau hạ bậc; `analysis_summary` giữ phần phân tích của LLM và kết thúc bằng câu "Kết luận cuối sau quản trị rủi ro".
- [fix] Bộ hiệu chỉnh cấu trúc giá (`stabilize_decision_with_structure`) không còn nới "Bán" thành "Quan sát rũ bỏ" (lý do "một phiên giảm chưa đủ cơ sở để bán") hay gắn nhãn rũ bỏ khi MA5 < MA10 < MA20 (giảm nhiều phiên); khi vẫn hạ về giữ thì `phase_decision.immediate_action`, `position_strategy.entry_plan/suggested_position` và câu kết luận cuối của `analysis_summary` được đồng bộ theo khuyến nghị giữ. Nhãn tín hiệu trong báo cáo tiếng Việt là "🟡 Nắm giữ/Quan sát" thay vì "🟡 Hold / Watch".
- [fix] Báo cáo agent giữ mức tin cậy Cao/Trung bình/Thấp do LLM khai báo thay vì suy từ điểm cảm xúc (trước đây mọi tín hiệu bán điểm thấp đều thành "Thấp", mâu thuẫn với phần giải thích độ tin cậy).
- [improve] `phase_decision`: guardrail không còn nối câu thành ".;" trong `confidence_reason`, và không thêm giới hạn dữ liệu chuẩn (vd. "Báo giá: dùng nguồn dự phòng") khi LLM đã tự nêu cùng khối + trạng thái trong `data_limitations`.
- [fix] Phát hiện mức cắt lỗ không nằm dưới điểm mua/chốt lời trong kế hoạch (vd. cắt lỗ 51.000 ≥ mua thứ cấp 50.000): ghi cảnh báo vào `phase_decision.confidence_reason` / `data_limitations`, không tự sửa mức giá.
- [feat] Lưu kết quả Đánh giá danh mục bằng AI (chỉ lượt thành công) vào bảng mới `portfolio_ai_reviews`: trang Danh mục tự hiện bản mới nhất theo tài khoản + phương pháp giá vốn, chọn xem lại lịch sử và xoá từng bản; API mới `GET /api/v1/portfolio/ai-reviews`, `GET/DELETE /api/v1/portfolio/ai-reviews/{id}`, `POST /ai-review` trả thêm `review_id` / `created_at`. Giữ `PORTFOLIO_AI_REVIEW_HISTORY_LIMIT` (mặc định 50) bản mỗi phạm vi.
- [fix] Drawdown danh mục (`/risk`, cảnh báo `portfolio_drawdown`, PortfolioAgent) loại trừ nạp/rút tiền: tính trên chỉ số hiệu suất time-weighted thay vì `total_equity` thô, nên rút tiền không còn bị báo là sụt giảm và nạp tiền không che lỗ. Tài khoản có nạp/rút sẽ thấy `max_drawdown_pct` thay đổi; trả thêm `drawdown.method` và `drawdown.net_external_flow`.
- [fix] Chat AI (multi-agent) báo nhầm giá của báo cáo đã lưu phiên trước (`previous_price`) là giá hiện tại (vd. FPT 55.400 thay vì 54.000): orchestrator nay nạp sẵn `realtime_quote` cho mọi agent kể cả DecisionAgent (fail-open), báo cáo tham chiếu được gắn nhãn "historical" kèm thời điểm, và tool `get_realtime_quote` trả thêm `provider_timestamp` / `realtime_provider`.
- [fix] "Mức độ tập trung theo ngành" trang Danh mục không còn luôn là `UNCLASSIFIED`: ngành ICB cấp 2 (Ngân hàng, Bất động sản, Dịch vụ tài chính, Chứng chỉ quỹ...) lấy từ mã `icbCode` trong danh mục tổ chức FiinTrade (cùng request tra `organCode`, không thêm request). Đánh giá Danh mục bằng AI nay nhận cùng dữ liệu ngành (`portfolio_risk.sector_concentration`) và chỉ ước lượng ngành cho mã chưa phân loại. Cần `FIINTRADE_ORIGIN`; thiếu thì giữ `UNCLASSIFIED` như cũ.
- [improve] Bảng vị thế trang Danh mục: số lượng nhóm nghìn bằng dấu phẩy (`1,300`), giá vốn / giá hiện tại theo kiểu Việt Nam (`70.050`, `24,63`), tiền không còn đệm `.00`; giữ nguyên phần thập phân thật, không làm tròn.
- [fix] Trang Quản lý danh mục cập nhật giá realtime: sau lần tải nhanh, Web tự xin snapshot kèm giá realtime (trong phiên là tick MQTT TVSI, ngoài phiên là giá khớp mới nhất từ FiinTrade); feed MQTT tự subscribe các mã đang nắm giữ và tick được ghép trực tiếp vào giá, giá trị thị trường, lãi/lỗ trên trang. `price_provider` hiển thị nguồn thật (`tvsi_mqtt` / `fiintrade` / `ssi` / `vci`) thay vì `fallback`. Trước đây trang luôn dùng giá đóng cửa trong DB.
- [docs] Thêm `docs/portfolio-workflow.md` (workflow Quản lý danh mục: ghi sổ lệnh, replay snapshot, rủi ro, nhập CSV, cảnh báo, điểm agent tham gia, hạn chế đã biết); `docs/agent-workflow.md` thêm mục PortfolioAgent, sửa ghi chú tool `get_portfolio_snapshot` (không phải tool của PortfolioAgent) và các tham chiếu dòng đã lệch.
- [feat] Trang Quản lý danh mục có thẻ "Đánh giá danh mục bằng AI" (`POST /api/v1/portfolio/ai-review`): PortfolioAgent đánh giá trên vị thế thật, báo cáo rủi ro và tín hiệu AI mới nhất của từng mã, trả điểm rủi ro, tỷ trọng hiện tại / đề xuất, tỷ lệ tiền mặt, cảnh báo tập trung / tương quan, gợi ý tái cân bằng và dữ liệu còn thiếu. Tỷ trọng do server tính; kết quả không lưu DB. Cần bật Agent.
- [improve] PortfolioAgent chuyển sang thị trường Việt Nam (HOSE/HNX/UPCoM, T+2, lô 100, biên độ giá, ngành ICB ước lượng, ngưỡng tập trung theo cấu hình); không còn nạp trùng ý kiến từng mã vào prompt; tối đa 4 bước.
- [fix] PortfolioAgent in risk flag dạng dict thô; `AGENT_PORTFOLIO_AGENT_TIMEOUT_S` trước đây không có hiệu lực, nay áp dụng cho đánh giá danh mục trên Web và phần góc nhìn danh mục của `/ask` nhiều mã (0 = min(`AGENT_ORCHESTRATOR_TIMEOUT_S`, 240)), và hiển thị trong trang Cài đặt.
- [fix] Danh mục: vị thế thiếu giá nay gắn hạn chế `price_unavailable` và `data_quality=partial` (trước luôn "ok"); cắt lỗ / cảnh báo `portfolio_stop_loss` không còn báo lỗ 100% giả cho mã thiếu giá.
- [fix] Danh mục: cờ `price_stale` và cảnh báo `portfolio_price_stale` không còn bật vào cuối tuần, hay trong phiên khi giá đóng cửa là của phiên hoàn tất gần nhất (ngày lễ chưa được mô hình hoá).
- [fix] Danh mục: nhập lệnh bán lùi ngày, xoá lệnh mua, ghi/xoá tách-gộp cổ phiếu làm các lệnh bán sau đó vượt số lượng nắm giữ nay bị từ chối với 409 `portfolio_oversell` thay vì làm hỏng snapshot (trước đó GET snapshot trả 400, xoá trả 500).
- [fix] Rủi ro danh mục: drawdown bỏ qua thứ 7/CN (không replay backfill các ngày này) và loại ngày có snapshot thiếu giá; số ngày bị loại trả về ở `drawdown.excluded_points`.
- [fix] Nhập CSV danh mục: ngày dạng dd/mm (`05/03/2026` = 5/3), số kiểu VN (`25.300` = 25300, `25,3` = 25,3), file mã hoá cp1258 / UTF-16, và file xếp mới nhất trước (ghi theo thứ tự ngày). Các dòng đã nhập sai trước đây không tự sửa, cần xoá thủ công rồi nhập lại.
- [docs] `docs/full-guide_EN.md` bỏ mô tả `POST /portfolio/fx/refresh` và `PORTFOLIO_FX_UPDATE_ENABLED` (không còn tồn tại); bổ sung ngữ nghĩa giá thiếu / giá cũ, kiểm tra sổ lệnh, drawdown và nhập CSV. `docs/alerts.md` cập nhật tương ứng.
- [fix] Báo cáo tiếng Việt chạy sau phiên (vd lịch 16:00) không còn lẫn câu tiếng Anh do hậu xử lý chèn: guardrail bối cảnh thị trường ngày (khuyến nghị theo vị thế, tỷ trọng, hạn chế dữ liệu, lý do độ tin cậy) và guardrail theo phiên (hạ độ tin cậy khi dữ liệu lõi suy giảm, "Chờ xác nhận trong phiên; không mua đuổi.", tiền tố "Cảnh báo phiên") nay có bản tiếng Việt; mã chất lượng dữ liệu `quote: stale` hiển thị "Báo giá: dữ liệu trễ"; tiền tố hạ bậc của quản trị rủi ro và nhãn mức rủi ro hiển thị "Mua -> Nắm giữ", "[Rủi ro cao]" thay vì `buy -> hold`, `[high]`. Prompt agent yêu cầu dịch nhãn tiếng Anh từ kết quả công cụ/tên chiến lược (vd `Bearish Alignment`). Báo cáo tiếng Anh không đổi; bản ghi cũ cần chạy lại phân tích.
- [docs] Thêm `docs/agent-workflow.md`: sơ đồ Mermaid cho workflow phân tích mã (legacy / agent), kiến trúc single và multi-agent, vòng ReAct, luồng Chat hỏi đáp và bảng tool / cờ cấu hình liên quan.
- [fix] "Lưu ý rủi ro" khi quản trị rủi ro hạ tín hiệu (multi-agent) không còn bị cắt cứng ở 500 ký tự (trước đây cụt giữa từ và mất lý do của RiskAgent cùng các cờ rủi ro phía sau); câu mở đầu hiển thị tín hiệu theo ngôn ngữ báo cáo ("hạ xuống Bán" thay vì "sell").
- [feat] Agent (Hỏi đáp và phân tích chế độ agent) có dòng tiền khối ngoại / tự doanh **theo từng mã** từ FiinTrade (`GetForeign` / `GetProprietaryV2` với `ComGroupCode=<organCode>`): ròng hôm nay / 1 tuần / 1 tháng / YTD kèm khoảng ngày, qua công cụ mới `get_stock_money_flow`; orchestrator multi-agent nạp sẵn một lần (fail-open) để DecisionAgent thấy được. Ròng tự doanh luôn tính bằng mua − bán vì API tách ròng thành hai trường không âm. Chỉ chạy khi có `FIINTRADE_ORIGIN`.
- [fix] Công cụ `get_realtime_quote` của agent làm rơi các trường khối ngoại trong phiên (mua/bán/ròng, room, tỷ lệ sở hữu), ROE, EPS, giá trị thoả thuận và KL bình quân 1 tháng dù báo giá có; nay trả kèm khi có giá trị.
- [improve] Hỏi đáp nhất quán với báo cáo phân tích đã hiệu chỉnh: khi không hỏi tiếp từ một báo cáo, backend tự gắn báo cáo đã lưu trong 24 giờ gần nhất của mã làm tham chiếu (cùng khoá `previous_*` mà Web gửi); chế độ multi-agent nay đọc ngữ cảnh này (trước đây bỏ qua cả ngữ cảnh follow-up từ Web). Câu trả lời giữ khuyến nghị giống báo cáo, chỉ khác khi bằng chứng mới rõ ràng và phải nêu rõ phần lệch; DecisionAgent chat nhận thêm ràng buộc rủi ro từ `build_risk_override_plan` (theo `AGENT_RISK_OVERRIDE`) và các quy tắc tránh đảo chiều mua/bán vì một phiên.
- [improve] Hỏi đáp (chat) ở chế độ multi-agent trả lời đầy đủ và có số liệu hơn: prompt chat của DecisionAgent không còn yêu cầu "ngắn gọn" mà yêu cầu trích số liệu thật từ dữ liệu đã tải (giá/khối lượng, MA/RSI/MACD diễn giải đúng ngưỡng quá mua/quá bán, dòng tiền, định giá, tin tức kèm ngày, kế hoạch giao dịch cho hai trạng thái vị thế, hạn chế dữ liệu); câu hỏi hẹp vẫn được trả lời trực tiếp trước. Model không còn tự viết dòng miễn trừ (trước đây bị lặp hai dòng) và không còn bịa độ tin cậy dạng %.
- [fix] Điểm lại thị trường bị đứt giữa câu và mất các mục cuối khi model có suy luận (vd Gemini 3) dùng hết trần 8192 token đầu ra cho phần suy luận: nay phát hiện chạm trần qua `completion_tokens` và tự gọi lại một lần với 32768 token; nếu vẫn chạm trần hoặc lần gọi lại lỗi thì giữ bản dài hơn kèm dòng cảnh báo "Báo cáo có thể chưa đầy đủ" thay vì coi là thành công.
- [fix] Báo cáo điểm lại thị trường tiếng Việt không bao giờ được chèn khối tín hiệu/độ rộng thị trường và bảng chỉ số, vì mẫu nhận diện mục chỉ khớp tiêu đề tiếng Anh (`### 1. Market Summary`) trong khi model viết `### 1. 📝 Tóm tắt Thị trường`. Nay khớp theo số mục; hai khối dùng nhãn theo `REPORT_LANGUAGE` (tiếng Việt: "Tín hiệu thị trường", "Độ rộng: Tăng / Giảm / Đứng giá; Trần / Sàn", bảng "Chỉ số | Đóng cửa | …", đơn vị tỷ đồng). Payload `market_light` và prompt gửi LLM không đổi.
- [improve] Báo cáo chi tiết trên Web (`GET /api/v1/history/{id}/markdown`) thêm mục "Phân tích chi tiết": tổng quan, điểm chính, lý do khuyến nghị, lưu ý rủi ro, triển vọng ngắn/trung hạn, kỹ thuật (cấu trúc giá, tổng hợp, MA, khối lượng, mô hình nến), cơ bản (phân tích, vị thế ngành, điểm nhấn) và tin tức (tóm tắt, tâm lý, chủ đề); dòng/nhóm rỗng tự ẩn. Thêm khối "Hàng rào quyết định theo phiên" (`phase_decision`) giống thông báo. Bản ghi cũ có dữ liệu sẽ hiển thị ngay.
- [improve] Thông báo đẩy (`REPORT_TYPE=simple/full`, cả gửi gộp và `SINGLE_STOCK_NOTIFY`) cũng có mục "Phân tích chi tiết" nguyên văn như báo cáo Web, kể cả khi có dashboard (trước đây chỉ hiện khi không có dashboard); báo cáo từng mã không còn cắt rủi ro/xúc tác ở 3 mục × 60 ký tự, tâm lý ở 80 và triển vọng lợi nhuận ở 100 ký tự. Telegram chia tin dài theo ranh giới dòng thay vì cắt cứng giữa chữ, và một phần gửi lỗi không còn làm bỏ dở các phần sau. `REPORT_TYPE=brief` vẫn giữ dạng tóm tắt ngắn.
- [fix] Chế độ multi-agent (`AGENT_ARCH=multi`) sinh báo cáo quá ít nội dung: DecisionAgent nay nhận schema Decision Dashboard dùng chung với executor single-agent (trước đây không có schema nên model tự đặt key và bỏ trống phần phân tích dài); pipeline giữ lại `key_points` và các trường phân tích dài từ agent thay vì bỏ đi; `analysis_summary` không còn bị cắt ở 220 ký tự (giới hạn mới 800) và kết luận một câu không còn bị cắt ở 60 ký tự (mới 160); `key_points` dạng chuỗi của DecisionAgent được giữ nguyên thay vì bị thay bằng lý do agent phụ bị cắt 120 ký tự; báo cáo tiếng Việt không còn chép nguyên các lựa chọn tiếng Anh ví dụ của schema (`action_window`, `immediate_action`…).
- [fix] Báo cáo tiếng Việt ở chế độ multi-agent không còn lẫn tiếng Anh: khuyến nghị theo vị thế của bước hiệu chỉnh "giữ/quan sát" theo cấu trúc giá đã có bản tiếng Việt; Technical/Intel/Risk/Portfolio/Skill agent nhận chỉ dẫn ngôn ngữ đầu ra (văn bản tự do theo `REPORT_LANGUAGE`, giá trị enum giữ tiếng Anh) nên rủi ro, xúc tác và diễn giải khối lượng ra đúng ngôn ngữ; báo cáo chi tiết và thông báo bản địa hoá `ma_alignment` (bullish/bearish…) và `volume_status` (heavy/normal/light). Bản ghi cũ chỉ được sửa phần enum khi hiển thị; nội dung do LLM viết cần chạy lại phân tích.
- [feat] Điểm lại thị trường thêm mục "Market Drivers" khi FiinTrade chạy: top mã kéo/đè điểm VN-Index 1 / 5 / 20 phiên (`GetContribution`), tối đa 10 mã cả 3 sàn có khối lượng ≥ 1,5 lần bình quân 1 tuần (`GetTopBreakout`, lọc chứng quyền, xếp theo giá trị) và diễn biến VN-Index trong phiên (`GetIndexSeries`: mở, hết phiên sáng, cao/thấp kèm giờ, tỷ trọng giá trị từ 14:30). Mỗi phần fail-open; payload `market_review` chỉ thêm `market_drivers`, bảng báo cáo và Web không đổi.
- [fix] Mã chuẩn của chỉ số UPCoM đổi từ `HNXUpcomIndex` sang `UPCOMINDEX` (nhận thêm `UPCOM`) ở backend, Web và bảng mã `stocks.index.json`; `HNXUPCOMINDEX` không còn được chấp nhận vì không phải mã chỉ số thật. Cách viết riêng của nhà cung cấp chỉ còn trong adapter: VCI `HNXUpcomIndex`, SSI `HNXUPCOMINDEX`, FiinTrade `UpcomIndex`. Bản ghi cũ đã lưu với mã `HNXUpcomIndex` (lịch sử phân tích, `stock_daily`) không tự đổi tên.
- [feat] Điểm lại thị trường lấy chỉ số và độ rộng từ FiinTrade `GetLatestIndices` khi có `FIINTRADE_ORIGIN` (một request cho cả 4 chỉ số; giá trị giao dịch chỉ số = khớp lệnh + thoả thuận thay vì 0 như SSI; độ rộng thêm thoả thuận và khối ngoại ròng 3 sàn), và thêm mục "Fund Flows" vào prompt: khối ngoại / tự doanh HOSE ròng theo kỳ (hôm nay, 1 tuần, 1 tháng, YTD) kèm top mã mua/bán ròng, luôn ghi khoảng ngày nguồn báo (tự doanh công bố sau phiên). Payload `market_review` chỉ thêm `money_flow` và `breadth.put_through_amount`/`foreign_net_amount`; bảng báo cáo và Web không đổi. Không có origin thì vẫn VCI/SSI như cũ.
- [feat] Khi bật FiinTrade, giá realtime mã HOSE/HNX lấy từ `PriceDepth` (token `fiintrade`, tự đứng đầu `REALTIME_SOURCE_PRIORITY`): P/E, P/B, vốn hoá trong prompt không còn N/A, có thêm EPS/ROE/beta, tham chiếu/trần/sàn, khối ngoại ròng, room, thoả thuận, dư mua 3 bước; `fundamental_context` có cổ tức tiền mặt TTM + lợi suất, phát hành/thưởng, ngày công bố KQKD (`earnings`, partial) và giao dịch nội bộ 90 ngày + sở hữu nước ngoài (`institution`) từ `GetStockEvents`; prompt thêm mục "Vietnam Session Data" và "Corporate Events" (chỉ hiện khi có dữ liệu). `UnifiedRealtimeQuote` chỉ thêm trường tuỳ chọn. Tắt FiinTrade thì hành vi như cũ.
- [feat] Thêm nguồn nến ngày tuỳ chọn `FiinTradeFetcher` (FiinTrade `GetStockChartData`), đứng trước VCI khi có `FIINTRADE_ORIGIN`: phủ cổ phiếu HOSE / HNX / UPCOM, ETF và chỉ số (API nhận `organCode` chứ không phải ticker, ví dụ VHM → `NHN`, ACV → `ACVN`, nên fetcher tra danh mục `Master/GetListOrganization`, cache 24 giờ), giá cùng cơ sở điều chỉnh với VCI nên được ghi `stock_daily`; mã không tra được tự chuyển sang VCI mà không ngắt mạch; UPCoM-Index cũng lấy từ FiinTrade trước dù từ 12/08/2025 close khác VCI (trùng bảng điện SSI); `amount` là giá trị ước lượng. Mặc định bật nhưng chỉ chạy khi đặt `FIINTRADE_ORIGIN` (origin trong whitelist của FiinTrade), tắt bằng `FIINTRADE_ENABLED=false`; không đặt origin thì hành vi như cũ. Xem `docs/data-source-stability.md`.
- [fix] Tin cảnh báo kèm "Tín hiệu quyết định AI" không còn cắt phần Rủi ro / Điều kiện theo dõi ở 120 ký tự và không còn hiện chuỗi JSON thô (`["..."]`): danh sách rủi ro lưu trong DB được giải mã lại và liệt kê đủ từng mục.
- [improve] Khối "Tín hiệu quyết định AI" trong tin cảnh báo bổ sung độ tin cậy/điểm, vùng mua/cắt lỗ/mục tiêu, điều kiện vô hiệu, chất xúc tác, hạn hiệu lực (giờ Việt Nam) và câu miễn trừ "không phải khuyến nghị đầu tư"; `decision_signal_summary` trong lịch sử trigger API có thêm các trường tương ứng (chỉ cộng thêm).
- [fix] Bộ chọn "Chiến lược" ở trang phân tích hiển thị tên/mô tả chiến lược theo ngôn ngữ giao diện (vi/en) thay vì tên tiếng Trung; `display_name`/`aliases` của các chiến lược dựng sẵn trong `strategies/*.yaml` chuyển sang tiếng Việt (bot `/ask` nhận bí danh tiếng Việt/Anh), `strategies/README.md` dịch sang tiếng Việt.
- [fix] Web tính "hôm nay" và giờ máy chủ không kèm múi giờ theo giờ Việt Nam (`Asia/Ho_Chi_Minh`, UTC+7) thay vì `Asia/Shanghai`.
- [improve] Chỉ còn hỗ trợ thị trường Việt Nam (HOSE / HNX / UPCoM): gỡ toàn bộ A-share, Hồng Kông, Mỹ, Nhật, Hàn, Đài Loan khỏi code, cấu hình, Web và tài liệu; `SUPPORTED_MARKETS` chỉ còn đọc để tương thích, giá trị khác `vn` bị bỏ qua kèm cảnh báo. Xem `docs/market-support.md`.
- [improve] Nguồn dữ liệu chỉ còn VCI, SSI, vnstock (tuỳ chọn) và Yahoo (dự phòng nến ngày HOSE); xoá fetcher akshare, efinance, tushare, pytdx, baostock, tencent, tickflow, longbridge, futu, finnhub, alphavantage và gỡ các dependency tương ứng khỏi `requirements.txt` (kèm `futu-api`, `fake-useragent`, `pypinyin`, `exchange-calendars`, `lark-oapi`, `dingtalk-stream`).
- [improve] Gỡ các tính năng chỉ dành cho A-share: lọc cổ phiếu (screening), phân bố chip, cấu trúc thị trường / điểm nóng, dòng tiền và bảng ngành / concept, tâm lý mạng xã hội cổ phiếu Mỹ, dòng tiền ba nhóm tổ chức Đài Loan, làm mới chỉ mục cổ phiếu từ xa (kèm script `fetch_tushare_stock_list.py`, `generate_index_from_csv.py`, `refresh_stock_index.py`, `generate_stock_index.py`, `generate_longbridge_oauth_token.py`, `scripts/test.sh`, `scripts/stock_index_seeds/`).
- [improve] Gỡ các kênh thông báo / bot Trung Quốc: WeChat Work, DingTalk, Feishu, PushPlus, ServerChan3, AstrBot; cùng nhà cung cấp tìm kiếm Bocha và MiniMax.
- [improve] Ngôn ngữ báo cáo chỉ còn `vi` / `en`; gỡ `zh` / `ko`.
- [improve] **Breaking**: xoá API `/api/v1/screening/*`; xoá các trường `belong_boards`, `sector_rankings`, `concept_rankings`, `market_structure` khỏi `ReportDetails`; tham số `market` / `region` chỉ nhận `vn` (giá trị region cũ như `cn`, `hk`, `us`, `both` được chuẩn hoá về `vn`); các biến môi trường của nguồn dữ liệu / kênh / tính năng đã gỡ bị bỏ qua; xoá tuỳ chọn CLI `--portfolio futu`.
- [improve] CI / Docker / workflow: lịch `00-daily-analysis.yml` chạy 18:00 giờ Việt Nam (11:00 UTC, thứ Hai - thứ Sáu), `MARKET_REVIEW_REGION` mặc định `vn`, `STOCK_LIST` dự phòng `HPG,FPT,VCB`; Docker dùng `TZ=Asia/Ho_Chi_Minh`, bỏ volume Longbridge và smoke `import futu`; xoá job `desktop-futu-package-*`; `ci_gate.sh deterministic` chuyển sang kiểm tra cú pháp script thay cho `scripts/test.sh`.
- [fix] Khuyến nghị mua cho mã Việt Nam không còn bị hạ bậc vì thiếu dữ liệu dòng tiền (vốn chỉ có ở A-share).
- [fix] Cảnh báo dựa trên tín hiệu quyết định (DecisionSignal) của mã Việt Nam không còn bị alert worker bỏ qua.
- [docs] Xoá `README_CN.md`, `README_CHT.md`, `full-guide.md`, `FAQ.md`, `DEPLOY.md`, `TUSHARE_STOCK_LIST_GUIDE.md`, `screening-engine.md` và tài liệu bot Feishu / DingTalk; viết lại `docs/INDEX.md`, `docs/market-support.md`, `docs/data-source-stability.md` bằng tiếng Việt; cập nhật mã ví dụ sang `HPG` / `FPT` / `VCB` / `VNINDEX`.
- [fix] Phân tích chứng chỉ quỹ ETF Việt Nam (`FUEVN100`, `E1VFVN30`, …) báo "Invalid stock code format": mã quỹ 8 ký tự tiền tố `FU`/`E1VF` (kể cả dạng `.VN` / tiền tố `vn`) nay được Web, API `/analyze` (trước đó báo "Enter a valid stock code or stock name"), API watchlist, bot và backend nhận là mã Việt Nam, lấy dữ liệu từ VCI; chứng quyền và phái sinh vẫn ngoài phạm vi.
- [improve] Cài đặt: thông báo sau khi Lưu cấu hình không còn tiếng Trung — toast phía Web (không có thay đổi, đã cập nhật, kiểm tra thất bại, xung đột phiên bản) hiển thị theo ngôn ngữ UI (Tiếng Việt/English); các cảnh báo `Config.validate_structured()` từ backend (STOCK_LIST, mô hình AI, kênh thông báo, công cụ tìm kiếm, Vision…) chuyển sang tiếng Anh.
- [improve] Web: chuyển menu điều hướng từ thanh bên trái thành thanh menu ngang ở đầu trang trên desktop (logo, các mục menu, nút giao diện/ngôn ngữ/cập nhật desktop/đăng xuất); mobile vẫn dùng nút mở Drawer như cũ.
- [improve] Web: ẩn cấu hình thông báo WeChat (WeCom), Feishu, DingTalk, PushPlus, Pushover, ntfy, Gotify, ServerChan3 và AstrBot khỏi trang Cài đặt → Thông báo (trường `WECHAT_*`/`FEISHU_*`/`DINGTALK_*`/`PUSHPLUS_*`/`PUSHOVER_*`/`NTFY_*`/`GOTIFY_*`/`SERVERCHAN3_*`/`ASTRBOT_*`, kênh tương ứng trong bảng test thông báo và option tương ứng của `NOTIFICATION_*_CHANNELS`); backend và giá trị `.env` đã lưu giữ nguyên.
- [improve] Web: hộp trợ giúp trong trang Cài đặt không còn hiển thị mục "Tài liệu liên quan" (liên kết tới tài liệu GitHub); dữ liệu `docs` trong schema/caller vẫn giữ nguyên.
- [improve] Web: tạm ẩn menu Trang chủ, Hỏi đáp, Danh mục, Tín hiệu AI, Backtest, Usage khỏi sidebar (route `/`, `/chat`, `/portfolio`, `/decision-signals`, `/backtest`, `/usage` vẫn giữ nguyên, truy cập trực tiếp URL vẫn được); bật lại bằng cách xoá key khỏi `HIDDEN_NAV_KEYS` trong `SidebarNav.tsx`.
- [improve] Hỏi đáp chỉ hỗ trợ thị trường Việt Nam (theo `SUPPORTED_MARKETS`, mặc định `vn`): câu hỏi gợi ý, ví dụ và placeholder dùng cổ phiếu Việt Nam thay cho Moutai/CATL/BYD/SMIC/Tencent; prompt chat có mục "Market scope" yêu cầu từ chối mã ngoài phạm vi; `src/market_context.py` nhận diện mã Việt Nam trần (HPG, LAS) là cổ phiếu Việt Nam thay vì cổ phiếu Mỹ và có hướng dẫn thị trường Việt Nam (biên độ HOSE/HNX/UPCoM, T+2.5, room ngoại, chính sách SBV).
- [improve] Hỏi đáp: mọi câu trả lời thành công luôn kết thúc bằng câu miễn trừ trách nhiệm "Nội dung do AI tạo, chỉ mang tính tham khảo, không phải khuyến nghị đầu tư" (nhãn `not_investment_advice` theo `REPORT_LANGUAGE`), do backend gắn tất định thay vì trông vào model; áp dụng cho single-agent, multi-agent và Codex.
- [improve] Hỏi đáp: system prompt chat (`src/agent/executor.py`), ngữ cảnh phân tích trước đó và `description`/`instructions` của 15 chiến lược dựng sẵn (`strategies/*.yaml`) chuyển sang tiếng Anh làm chuẩn; tiêu đề kỹ năng trong prompt dùng trường mới tuỳ chọn `display_name_en` (`display_name`/`aliases` giữ nguyên cho Web/Bot/báo cáo). Prompt chat tiếng Việt không còn chữ Hán nên câu trả lời hiếm khi phải dịch lại.
- [improve] Nhãn phân tích kỹ thuật dùng tiếng Anh làm chuẩn: enum / lý do / rủi ro của `src/stock_analyzer.py` (vd `Bullish Alignment`, `Low Volume Pullback`, `Golden Cross`) và nhãn của tool `calculate_ma` / `get_volume_analysis` / `analyze_pattern` không còn tiếng Trung, nên Hỏi đáp tiếng Việt ít phải dịch lại (nhanh hơn). `src/report_language.py` nhận nhãn tiếng Anh mới (giữ khoá tiếng Trung cho bản ghi cũ); báo cáo fallback không phải en nay hiện nhãn xu hướng đã bản địa hoá (vd "Tăng") thay cho nhãn gốc tiếng Trung.
- [fix] Câu trả lời Hỏi đáp tiếng Việt còn lẫn chữ Hán chép từ kết quả công cụ (ví dụ "thu hẹp khối lượng (缩量回调)"). Thêm bộ lọc đầu ra `src/agent/output_language_guard.py` khi `REPORT_LANGUAGE=vi`: nhờ LLM dịch đoạn tiếng Trung, sau đó luôn làm sạch tất định (bảng thuật ngữ + xoá chữ Hán còn sót) nên câu trả lời lưu/hiển thị không còn chữ Hán; chỉ dẫn prompt cấm chữ Hán kể cả trong ngoặc.
- [fix] Hỏi đáp không chuyển được sang mã khác bằng câu tiếng Việt (ví dụ đang hỏi HAG rồi gõ "Phân tích mã LAS"): mẫu nhận diện ý định chuyển mã / so sánh chỉ có từ khoá tiếng Trung nên phiên bị giữ ở mã cũ và AI từ chối lấy dữ liệu mã mới. Thêm từ khoá tiếng Việt / tiếng Anh (`phân tích`, `xem`, `có nên`, `so sánh`, `mã nào`, `analyze`, `compare`…) ở `src/agent/stock_scope.py` và bản mirror trên Web (`ChatPage.tsx`).
- [improve] Hỏi đáp: ghi chú lượt thất bại / đã dừng / quá thời gian lưu vào lịch sử theo `REPORT_LANGUAGE` (mặc định `[Phân tích thất bại] …` thay cho `[分析失败] …`), ghi chú tiếng Trung cũ được Web dịch khi hiển thị; chỉ dẫn ngôn ngữ trong system prompt yêu cầu dịch cả nội dung tiếng Trung từ prompt/chiến lược/kết quả công cụ.
- [fix] Hỏi đáp báo `[分析失败] All LLM models failed … Missing corresponding tool call for tool response message` khi model chính (Gemini) lỗi sau bước gọi tool và chuyển sang model fallback: message `tool` không mang trace nên vẫn được gửi trong khi assistant `tool_calls` của model cũ bị lọc. Nay `run_agent_loop` gắn trace cho tool result và `_convert_messages` bỏ tool result mồ côi, giữ `name` cho message tool.
- [improve] Việt hoá trang Hỏi đáp: tiêu đề, danh sách hội thoại, nén ngữ cảnh, chiến lược, danh mục theo dõi, ô nhập, xuất/gửi phiên, nhãn tiến trình và thông báo lỗi luồng đều theo ngôn ngữ UI (`chat.*` trong `uiText.ts`); file Markdown xuất phiên cũng theo ngôn ngữ UI. Tên/mô tả chiến lược dựng sẵn và nhãn tiến trình (trước đây hiện tiếng Trung như "正在制定分析路径...") được Web dịch theo id chiến lược / loại sự kiện / tên công cụ (`locales/chatText.ts`).
- [docs] Thêm `docs/agent-chat.md` mô tả luồng Hỏi đáp, fallback model / provider trace và cách xử lý lỗi thường gặp.
- [fix] Điểm lại thị trường Việt Nam hiện chỉ số Trung Quốc (上证指数, 沪深300…) trong "Dữ liệu thị trường có cấu trúc" và bảng dưới "Index Commentary" khi Vietcap (VCI) trả 403: `YfinanceFetcher.get_main_indices` rơi xuống danh sách cổ phiếu A (Trung Quốc) với region `vn`. Nay Yahoo trả `None` cho region không phải `cn`, và `SsiFetcher.get_main_indices` là nguồn chỉ số VN dự phòng (VN-Index, VN30, HNX-Index, UPCoM-Index); khi mọi nguồn đều lỗi, báo cáo ghi "không có dữ liệu chỉ số" thay vì dùng dữ liệu thị trường khác.
- [feat] Chạy dịch vụ trên máy Windows qua mạng LAN: `scripts/package-windows.sh` build Web UI trên Mac và đóng gói mã nguồn + `static/` (tuỳ chọn kèm snapshot DB), `scripts/run-server.ps1` lo `setup` / `firewall` / `start` / `stop` / `status` / `logs` / `install-task` trên Windows (một tiến trình `main.py --serve-only --schedule`: FastAPI + Web UI + lịch + cảnh báo realtime). Hướng dẫn ở `docs/windows-lan-deploy.md`.
- [fix] Bấm **Sửa** quy tắc cảnh báo làm khung gợi ý mã tự bật lên và che các ô bên dưới. `StockAutocomplete` nay chỉ tìm gợi ý khi ô đang được focus (người dùng đang gõ); giá trị được đặt bằng code không mở danh sách gợi ý.
- [fix] Dropdown loại quy tắc, phạm vi và mức độ trong form/bộ lọc Cảnh báo hiện nhãn tiếng Anh ở giao diện tiếng Việt (`featureText.ts` dùng nhầm `ALERT_TYPE_LABELS.en` cho cả `vi`). Nay mỗi ngôn ngữ dùng nhãn của chính nó.
- [feat] Trang Cảnh báo có nút **Sửa**: nạp quy tắc vào form, lưu bằng `PATCH /api/v1/alerts/rules/{id}` (`alertsApi.updateRule`). Khi ngưỡng, loại hoặc đối tượng thay đổi, backend xoá cooldown của quy tắc (`AlertRepository.clear_cooldowns`); đổi tên / mức độ / bật tắt thì giữ cooldown.
- [fix] Chạy `python main.py --serve` khi `SCHEDULE_ENABLED` tắt thì worker cảnh báo định kỳ không chạy, dù `AGENT_EVENT_MONITOR_ENABLED=true`. `RuntimeSchedulerService` nay chạy chế độ chỉ background task (không đăng ký phân tích hằng ngày; `status().enabled` vẫn phản ánh lịch phân tích).
- [docs] Thêm `docs/alerts-mechanism.md`: kiến trúc và luồng hoạt động của Alert Center (rule, worker, realtime, thông báo, API, Web, cấu hình, điểm hở); liên kết từ `INDEX.md`, `INDEX_EN.md`, `alerts.md`, `alerts-user-guide.md`.
- [feat] Cảnh báo realtime theo tick cho mã Việt Nam qua feed MQTT của TVSI (mặc định tắt, bật bằng `REALTIME_FEED_ENABLED` + `TVSI_MQTT_*`):
  - `TvsiMqttFeed` kết nối MQTT thuần trên TLS cổng 443, tự reconnect, và chỉ subscribe `topic/<MÃ>` của các mã có rule (chặn wildcard).
  - `RealtimeAlertEngine` đánh giá rule giá ngay khi nhận tick, chỉ trong phiên khớp lệnh VN.
  - Kết quả kích hoạt dùng chung `AlertWorker.process_result`: ghi lịch sử, cooldown, gửi qua các kênh trong Cài đặt.
  - Khi feed mất kết nối, worker định kỳ tự đánh giá lại bằng SSI. Tick còn mới cũng được dùng làm giá realtime VN chung (`source=tvsi_mqtt`).
- [feat] `price_cross` có thêm `trigger_mode=cross` (chỉ báo khi giá vừa cắt qua ngưỡng; mặc định `level` như cũ). Thêm loại rule `price_limit_touch` (chạm hoặc gần giá trần/sàn, tham số `side`, `near_pct`).
- [feat] Web nhận cảnh báo realtime qua SSE mới `GET /api/v1/alerts/stream`: toast toàn cục, badge số cảnh báo mới trên menu Cảnh báo, cột Giá live và dòng trạng thái feed trên trang Cảnh báo (`GET /api/v1/alerts/live-quotes`), tự tải lại lịch sử khi có cảnh báo.
- [fix] Engine realtime ghi một trigger và một dòng `__cooldown__` cho mỗi tick khi rule đang cooldown (một buổi sáng NLG sinh 218 trigger dù chỉ gửi 1 tin). Nay tick trong cooldown chỉ được đánh giá, không ghi lịch sử; gửi lỗi mọi kênh thì 60 giây sau mới thử lại.
- [fix] Worker định kỳ đánh giá rule giá mã VN cả ngoài giờ giao dịch bằng snapshot cũ, sinh trigger lặp mỗi chu kỳ (144 dòng/ngày/rule). Nay chỉ đánh giá trong phiên khớp lệnh VN (+2 phút nhận giá ATC).
- [fix] Tóm tắt phiên (`market_phase_summary`) của mã VN luôn là `unknown` kèm `unknown_market` vì VN không có lịch exchange-calendars. Nay suy ra pha từ giờ giao dịch cố định (premarket / intraday / lunch_break / closing_auction / postmarket / non_trading); phân tích mã VN trong phiên cũng nhận đúng cờ `is_partial_bar`.
- [fix] `data_timestamp` của trigger từ quote có `provider_timestamp` được ghi theo giờ địa phương, không còn bỏ trống.
- [chore] Thêm phụ thuộc `paho-mqtt>=2.0` và script thăm dò `scripts/probe_tvsi_mqtt.py` (mặc định chỉ subscribe topic giá).
- [test] Thêm `tests/test_realtime_alerts.py` (parser TVSI với payload thật, feed MQTT giả, rule cross/trần-sàn, engine theo tick, fallback khi mất kết nối, event bus, live-quotes, ưu tiên tick trong `get_realtime_quote`), và các vitest cho `useAlertStream`, toast, badge, cột Giá live, form.
- [docs] `docs/alerts.md` thêm mục cảnh báo realtime; `docs/alerts-user-guide.md` thêm mục 10 và cập nhật các loại rule.
- [improve] Ô **Mã** trong form "Tạo quy tắc cảnh báo" (phạm vi Một mã) có gợi ý tự động theo mã, tên có dấu và tên không dấu. Dùng lại `StockAutocomplete` và `stocks.index.json` đã có (gồm mã VN). Nếu không tải được index thì trở về ô nhập thường. Thêm test `AlertRuleFormAutocomplete.test.tsx`.
- [fix] Tin nhắn cảnh báo (Alert Center) bị lẫn tiếng Trung, ví dụ `阶段：unknown | 市场：vn | 触发来源：alert | 摘要来源：最近分析快照`, `数据质量`, `限制`. Nguyên nhân: `AlertWorker` không truyền `REPORT_LANGUAGE` vào `format_public_phase_pack_excerpt` / `format_decision_signal_excerpt`, nên hai hàm này rơi về mặc định `zh`. Ngoài ra, nhánh `vi` vẫn in `数据质量`/`限制` vì điều kiện chỉ xét `en`. Cách sửa:
  - Worker truyền `REPORT_LANGUAGE`.
  - Trích đoạn phase/pack có nhãn tiếng Việt (`giai đoạn`, `thị trường`, `nguồn kích hoạt`, `nguồn tóm tắt`, `chất lượng dữ liệu`, `hạn chế`) và tiếng Anh. Dòng trạng thái thị trường có nhãn giai đoạn/thị trường tiếng Việt.
  - Tiêu đề tin nhắn thành `Cảnh báo sự kiện | <mã>` (vi) hoặc `Event Alert | <mã>` (en).
  - Nhãn đối tượng `自选股`/`持仓`/`全部账户`/`账户`/`展开目标超限` chuyển sang vi/en qua module mới `src/services/alert_labels.py`.
  - `REPORT_LANGUAGE=zh` vẫn giữ nhãn tiếng Trung. Báo cáo phân tích dùng chung trích đoạn này nên khi `vi` cũng chuyển sang nhãn tiếng Việt.
- [test] Thêm `tests/test_alert_labels.py` và test trích đoạn phase/pack cho `vi`/`en` trong `tests/test_market_phase_summary.py` (tái hiện tin cảnh báo NLG, khẳng định không còn ký tự tiếng Trung). Cập nhật test worker đang mong nhãn `AI 决策信号`.
- [docs] Thêm `docs/alerts-user-guide.md`: hướng dẫn dùng trang Cảnh báo trên Web (bật tính năng, phạm vi và loại quy tắc, kiểm thử, thời gian chờ, đọc lịch sử, xử lý sự cố). Thêm link ở `docs/INDEX.md`/`INDEX_EN.md`, cập nhật mô tả region và mốc đóng nến trong `docs/full-guide.md`.
- [feat] Cảnh báo thị trường (Alert Center, `target_scope=market`) hỗ trợ Việt Nam và mặc định là `vn`:
  - Region dùng được = `vn/cn/hk/us` ∩ `SUPPORTED_MARKETS`. `cn/hk/us` chỉ dùng được khi bật trong Cài đặt. Không có key cấu hình mới.
  - Thêm endpoint `GET /api/v1/alerts/market-regions`. Form trên Web chỉ hiện các region đang bật và chọn sẵn Việt Nam.
  - Snapshot Market Light cho `vn` được lưu khi điểm lại thị trường VN. Báo cáo điểm lại VN có thêm khối Market Signal.
- [fix] Khi `SUPPORTED_MARKETS=vn` (mặc định), rule cảnh báo thị trường `cn/hk/us` luôn bị bỏ qua với lý do sai là "not a trading day". Nay các rule đó bị bỏ qua với lý do `market is not enabled in SUPPORTED_MARKETS`. Tạo rule hoặc bật lại rule có region chưa bật sẽ trả 400. Tắt và xoá vẫn được phép.
- [fix] Cảnh báo chỉ báo kỹ thuật xác định nến ngày đã đóng hay chưa theo giờ địa phương của thị trường của mã (VN mốc 15:00), không còn theo mốc 16:00 giờ server. Trước đây, với server chạy UTC, nến VN hôm nay bị bỏ tới 23:00 giờ VN.
- [test] Thêm test cho: region `vn`, lọc region theo `SUPPORTED_MARKETS`, create/update/enable trả 400 khi region chưa bật, rule cũ vẫn tắt/xoá được, endpoint `market-regions`, mốc đóng nến giờ VN, form Web mặc định `vn`. Cập nhật các test đang khoá message `cn, hk, us` và thay test jp/kr lỗi thời.

- [fix] Panel Run Flow còn hiện tiếng Trung, ví dụ `News Tavily failed: 过滤后无有效新闻`. Nguyên nhân: `src/search_service.py` ghi lỗi chẩn đoán bằng chuỗi tiếng Trung cứng, và backend nhúng nguyên văn vào message tiếng Anh. Cách sửa:
  - Dịch toàn bộ chuỗi lỗi (`error_message`/`error_msg`/exception) trong `search_service.py` sang tiếng Anh.
  - `run_diagnostics.diagnostic_error_reason()` quy `error_type` đã biết (`NoUsableNews`) về câu tiếng Anh chuẩn ngay khi đọc, nên bản ghi cũ trong DB cũng không còn lộ tiếng Trung. Áp dụng cho REST, SSE và panel Chẩn đoán.
  - Metadata của event `provider_run` có thêm `error_message` (chỉ bổ sung, không phá contract).
  - Web dựng lại message `provider_run` và message của node nguồn dữ liệu theo ngôn ngữ UI, từ `provider`/`data_type`/`record_count`/`error_type`. Ví dụ "Tin tức Tavily thất bại: không còn tin hợp lệ sau khi lọc". Mã lỗi lạ thì dùng lý do từ server.
  - Panel Chẩn đoán điền `{error}` theo `error_type`.
- [test] Thêm `tests/test_run_flow_error_reason.py`: bản ghi cũ tiếng Trung qua REST/SSE/panel Chẩn đoán, và quét chuỗi lỗi trong `search_service.py`. Thêm vitest cho `getRunFlowEventMessage` / `getRunFlowNodeMessage` và `ReportDiagnostics`. Cập nhật 6 test đang khóa chuỗi lỗi tiếng Trung cũ.
- [fix] Bấm "Điểm lại thị trường" trên Web UI báo `The market review did not return a persistable report`. Nguyên nhân: mặc định `SUPPORTED_MARKETS=vn` nhưng Việt Nam chưa hỗ trợ điểm lại (`supports_market_review=False`). Endpoint vẫn nhận task 202 với fallback cứng `region=cn`, sau đó `run_market_review` bỏ qua và trả `None`. Nay endpoint lấy region đầu tiên đang bật, và trả 400 `market_review_unsupported` khi không có thị trường nào hỗ trợ, thay vì nhận task rồi thất bại mơ hồ.
- [feat] Điểm lại thị trường Việt Nam (`MARKET_REVIEW_REGION=vn`):
  - Chỉ số VN-Index/VN30/HNX-Index/UPCoM-Index lấy từ VCI (`VciFetcher.get_main_indices`).
  - Độ rộng thị trường (tăng/giảm/đứng, trần/sàn, giá trị khớp lệnh tính bằng tỷ đồng) tính từ snapshot SSI (`SsiFetcher.get_region_market_stats`).
  - Tin tức tiếng Việt; có `VN_PROFILE` / `VN_BLUEPRINT` riêng.
  - `vn` xếp sau `cn,hk,us,jp,kr` khi mở rộng `both`.
  - Chưa có xếp hạng ngành, dòng tiền khối ngoại cho `vn` (Market Light cho `vn`: xem mục bên trên).
- [improve] `DataFetcherManager.get_market_stats` nhận thêm `region` (mặc định `cn`, hành vi cũ giữ nguyên). Region khác `cn` chỉ đi qua `BaseFetcher.get_region_market_stats`, để fetcher A-share (vốn bỏ qua region) không bị dùng nhầm cho thị trường khác.
- [improve] Khi `REPORT_LANGUAGE=vi`, prompt điểm lại thị trường yêu cầu model viết toàn bộ bằng tiếng Việt (trước đây là tiếng Anh). Tiêu đề bao ngoài của báo cáo và thông báo cũng chuyển sang tiếng Việt ("Điểm lại thị trường"). Áp dụng cho mọi region.
- [improve] Không đặt `MARKET_REVIEW_REGION` thì mặc định là thị trường đầu tiên đang bật, thay vì ép `cn` rồi cảnh báo "giá trị không hợp lệ".
- [improve] `is_market_open('vn')` loại thứ 7/CN (Việt Nam không có lịch trong exchange-calendars). Ngày lễ vẫn fail-open. Việc này cũng làm lịch chạy tự động bỏ qua mã VN vào cuối tuần khi `TRADING_DAY_CHECK_ENABLED=true`.
- [test] Thêm `tests/test_vn_market_review.py` (20 ca): chỉ số VCI đủ 12 key và bỏ qua chỉ số lỗi, đếm độ rộng/trần/sàn từ SSI, định tuyến không gọi fetcher A-share cho `vn`, analyzer không bị ép về `cn`, prompt tiếng Việt, deployment chỉ bật VN sinh được báo cáo, endpoint mặc định `vn` và trả 400 khi không có thị trường hỗ trợ, lịch cuối tuần. Cập nhật các test đang hardcode danh sách region.
- [fix] Panel “Chẩn đoán lượt chạy” (Run diagnostics) trên Web UI không còn hiện tiếng Trung (`正常`, `…成功`, `未记录诊断信息`, `新闻检索返回 N 条结果`…). Backend `src/services/run_diagnostics.py` chuyển toàn bộ message/`status_label`/`reason` sang tiếng Anh và thêm trường tùy chọn `message_code` cho mỗi component (bổ sung, không phá contract). Web bản địa hóa nhãn, message và lý do tổng quát theo vi/en từ `component.key` + `message_code` + `details`. Bản ghi không có `message_code` thì hiện text từ server.
- [fix] Phân bố chip trong chẩn đoán đầu vào báo cáo: các thị trường không phải cổ phiếu A (Trung Quốc) (Việt Nam, cổ phiếu Mỹ…) và đối tượng chỉ số trước đây luôn hiển thị `chip_distribution_missing` ("未纳入，请检查数据源" - chưa đưa vào, hãy kiểm tra nguồn dữ liệu), nay đổi thành `chip_not_supported` ("当前市场或标的不支持" - thị trường hoặc mã hiện tại không hỗ trợ). Nguyên nhân là pipeline chưa bao giờ đặt metadata `chip_not_supported` của ContextPack; với cổ phiếu A (Trung Quốc) khi không lấy được chip vẫn hiển thị `chip_distribution_missing`.
- [feat] `scripts/run-app.sh` thêm lệnh `start`: chạy **dịch vụ thật** trên máy cục bộ. Đọc trực tiếp `.env` của repo (không ghi đè `data/stock_analysis.db` thật, `MARKET_REVIEW_ENABLED`, `WEBUI_AUTO_BUILD`…), chạy `main.py --serve --schedule`, tức FastAPI + Web UI + runtime scheduler trong tiến trình + bot client. Tương đương gộp hai container `analyzer` + `server` của `docker/docker-compose.yml` thành một tiến trình — `main.py:1636-1650` chủ đích cho scheduler chạy trong tiến trình API, "keeps Web settings, status, and run-now actions attached to the real scheduler".
- [improve] Các lệnh `serve` / `dry-run` / `analyze` / `smoke` hiện có **giữ nguyên hoàn toàn hành vi**, vẫn là môi trường kiểm chứng cô lập với `.env` tạm + DB tạm, quy trình review không bị ảnh hưởng. File PID, log, cổng của hai chế độ độc lập với nhau (dịch vụ thật dùng `WEBUI_PORT`, mặc định 8000; môi trường kiểm chứng cố định 8765).
- [feat] Lệnh con `status`: hiển thị chế độ đang chạy, PID, cổng và kết quả `/api/v1/health`. `stop` nay dừng cả hai chế độ.
- [improve] `start` mặc định truyền `--no-run-immediately`. Trong `.env` có `SCHEDULE_RUN_IMMEDIATELY=true` và `RUN_IMMEDIATELY=true`, nếu không chặn thì vừa khởi động sẽ phân tích toàn bộ `STOCK_LIST`, tiêu tốn hạn mức LLM vô ích; khi cần thì bật tường minh bằng `--run-now`. Ngoài ra có `--no-notify`.
- [feat] `start` thực hiện ba bước kiểm tra trước khi khởi động: (1) dùng `data_provider.base._market_tag` kiểm tra `STOCK_LIST` có mã nào thuộc thị trường đang bật không — `.env` hiện tại là mã cổ phiếu A (Trung Quốc) trong khi thị trường mặc định `vn`, tác vụ định kỳ sẽ lọc bỏ hết và không làm gì; (2) in ra các kênh thông báo có đủ điều kiện gửi hay không, tránh sau này điền `FEISHU_CHAT_ID` rồi vô tình gửi tin thật; (3) khi `WEBUI_AUTO_BUILD=true` mà thiếu `static/index.html` thì nhắc rằng lần khởi động đầu sẽ chạy build npm. Kiểm tra trước chỉ đọc `.env`, không sửa file cấu hình của người dùng.
- [fix] Khởi động lại ngay sau khi dừng dịch vụ thường thất bại (`FastAPI port is not available`). `free_port` cũ chỉ dựa vào `lsof -sTCP:LISTEN`, mà lệnh này không thấy các kết nối CLOSED/TIME_WAIT còn sót lại **phía client** — thực tế VS Code tự chuyển tiếp cổng sẽ để lại loại socket này, vẫn làm `bind()` thất bại. Nay đổi sang thăm dò `bind()` thật theo vòng lặp (giống hệt `main.py:1275-1281`), tối đa 45 giây; quá thời gian thì in `lsof -i:PORT` để chỉ ra tiến trình đang chiếm cổng.
- [docs] `.claude/skills/run-app/SKILL.md` thêm bảng đối chiếu hai chế độ và cách dùng `start`; phần quy trình kiểm chứng giữ nguyên.

- [fix] Panel Run Flow vẫn hiển thị văn bản tiến trình tiếng Trung **khi tác vụ đang chạy**. 11 chỗ `_emit_progress` trong `src/core/pipeline.py` là tiếng Trung hardcode, đi qua `progress_callback` → `task_queue.update_task_progress` → `task.message` → `src/services/run_flow.py:134,151,898,908,938` rồi render thẳng lên panel và luồng SSE. Lượt trước chỉ kiểm chứng Run Flow của **bản ghi lịch sử** (đường này không đọc `task.message`), nên bị bỏ sót. Đây là văn bản tự do, không mang định danh ổn định, frontend không thể tự dịch như nhãn lane/node, nên được bản địa hoá ngay tại nguồn theo `REPORT_LANGUAGE`.
- [improve] Bảng văn bản tiến trình `_PIPELINE_PROGRESS_MESSAGES` và hàm lấy giá trị `get_pipeline_progress_text()` đặt trong `src/report_language.py`, theo cách viết sẵn có của `_PLACEHOLDER_BY_LANGUAGE` / `_UNKNOWN_BY_LANGUAGE`, đủ bốn ngôn ngữ (zh/vi/en/ko), không thêm module song song. Stage không xác định hoặc thiếu tham số đều trả về chuỗi dùng được, tuyệt đối không ném ngoại lệ vào luồng phân tích chính.
- [fix] 4 chỗ `_emit_progress` trong `src/analyzer.py` cũng là tiếng Trung hardcode, dùng chung `progress_callback` với pipeline (`pipeline.py:932`), nên cũng được render lên Run Flow. **Điều này chỉ được phát hiện nhờ chạy thật một tác vụ**: sau khi sửa pipeline, panel vẫn hiển thị `LLM 已接收请求，等待响应`. Nay đưa luôn vào cùng bảng văn bản (thêm `llm_wait` / `llm_accepted` / `llm_parsing` / `llm_retry`).
- [fix] Tiêu đề panel Run Flow có thể hiển thị `股票{code}`. `src/core/pipeline.py:612` ghi placeholder này khi không tra được tên và lưu vào `analysis_history.name`, đi qua `run_flow.py:219` đến thẳng `RunFlowSummaryBar.tsx`. Đường tác vụ realtime từ lâu đã chuẩn hoá bằng `get_localized_stock_name()` tại `analysis_service.py:208`, đường lịch sử thì chưa; nay bổ sung cùng lời gọi đó tại ranh giới render, ngôn ngữ lấy từ `raw_result.report_language`.
- [improve] **Cố ý không sửa** chính `股票{code}` tại `pipeline.py:612`: đây là placeholder sentinel được so khớp ở nhiều chỗ trong `pipeline.py:2792`, `report_language.py:1262`, `src/analyzer.py`; chỉ sửa phía sinh mà không sửa mọi phía so khớp sẽ âm thầm mất tác dụng. Thay vào đó dịch tại ranh giới hiển thị, sentinel và dữ liệu đã lưu đều không đổi.
- [fix] Ba chuỗi lỗi tiếng Trung cũng đi qua `task.error` vào sự kiện `task_failed` của Run Flow, được bản địa hoá luôn theo ngôn ngữ báo cáo: `analysis_service.py:165,170` và `task_queue.py:865`.
- [fix] `_progress_text()` nay chịu được pipeline chưa gắn `config`. Hàm này chạy **trước** try/except của `_emit_progress`, bản cài đặt ban đầu khiến pipeline được dựng một phần (`__new__`) ném `AttributeError`, làm `process_single_stock` trả `None` — được phát hiện bởi 7 test case sẵn có như `tests/test_pipeline_single_stock_notify.py`.
- [test] Thêm `tests/test_pipeline_progress_i18n.py` (13 case: phủ bốn ngôn ngữ, thiếu stage/thiếu tham số không ném ngoại lệ, chuẩn hoá placeholder `股票{code}`, hai điểm gọi chỉ truyền `code`, hồi quy khi chưa gắn `config`). `tests/test_run_flow.py` thêm ba case phủ placeholder tiêu đề panel, các case sẵn có không đổi.

- [fix] Nhãn tiếng Trung trong panel Run Flow nay theo công tắc ngôn ngữ giao diện của người dùng (VI/EN), trước đây chỉ theo văn bản cố định phía server. Tiếng Trung không đến từ `apps/dsa-web/src/components/run-flow` (thư mục này chỉ có 2 chỗ tiếng Trung, đều là regex dùng để lọc sự kiện), mà đến từ payload backend: lượt chuyển đổi i18n trước chỉ sửa xong lane và phần lớn tên node, `_DATA_TYPE_LABELS` và đa số `title`/`message` vẫn là tiếng Trung.
- [improve] Frontend chuyển sang dịch theo **định danh ổn định** mà backend đã gửi xuống, không cần sửa contract API: lane dùng `lane.id`, node nguồn dữ liệu dùng `node.metadata.data_type`, khối ngữ cảnh dùng `metadata.block_key`, tiêu đề sự kiện dùng `event.type`, cạnh nối dùng `edge.kind`. Theo cách viết sẵn có `STATUS_LABEL_KEYS`/`EDGE_KIND_LABEL_KEYS` trong `components/run-flow/utils.ts`, thêm khoảng 34 key `runFlow.*` (`en` và `vi` đồng bộ).
- [fix] Bản ghi lịch sử thiếu `metadata.data_type` (dữ liệu cũ) thì nhãn quay về `label` gốc từ backend, không bị trống; test case tương ứng được giữ lại.
- [fix] Bộ lọc sự kiện không còn so khớp regex theo văn bản hiển thị. `RunFlowEventList` trước đây dùng `/fallback|retry|降级|重试/` và `/cancel|取消/` để so khớp `type + title + message`, một khi nhãn đổi ngôn ngữ sẽ âm thầm mất tác dụng. Nay chuyển sang xác định theo trường ổn định: fallback xem `fallback_from`/`fallback_to` của `provider_run` và `fallback_model` của `llm_run`, huỷ xem `event.type`.
- [improve] Các node pipeline cố định (`request` / `task_queue` / `context_pack` / `llm_*` / `history_save*` / `notification*`) được dịch theo tiền tố `node.id`, nên ở giao diện tiếng Việt toàn bộ sơ đồ topo đều là tiếng Việt; node thông báo giữ hậu tố kênh do backend ghép (`· report` là tên kênh, không dịch).
- [improve] Nhãn node không còn ghép lặp provider. Backend vẫn gửi `"<标签> · <provider>"`, nhưng thẻ node vốn đã render riêng `node.provider`, dẫn đến hiển thị hai lần.
- [improve] Phần văn xuôi tiếng Trung còn lại ở backend chuyển sang tiếng Anh: `src/services/run_flow.py` (`_DATA_TYPE_LABELS`, nhãn cạnh nối `重试`/`调用`, `_context_block_message` / `_provider_run_message` / `_llm_run_message` / `_notification_run_message` / `_task_status_message`…) và sự kiện luồng SSE realtime của `src/services/run_diagnostics.py`. Hai file mỗi file có một bản `_DATA_TYPE_LABELS` **giống hệt từng byte**, đã sửa đồng bộ và thêm comment trỏ tới nhau, tránh chỉ sửa một chỗ khiến ngôn ngữ của luồng lịch sử và luồng realtime không nhất quán.
- [test] Thêm `apps/dsa-web/src/components/run-flow/__tests__/utils.test.ts` (13 case: nhãn song ngữ, chuẩn hoá alias data_type, fallback khi thiếu định danh, metadata camelCase/snake_case, tiêu đề sự kiện và predicate lọc). Fixture của `RunFlowEventList.test.tsx` được sửa cho khớp contract thật của backend — sự kiện fallback là `provider_run` mang `fallbackFrom`/`fallbackTo`, chứ không phải `type: 'provider_fallback'` vốn không tồn tại; case cũ chỉ pass nhờ hai chữ "降级" trong tiêu đề, chứ không kiểm chứng contract. Thêm case hồi quy: bộ lọc vẫn đúng khi tiêu đề và message hoàn toàn là tiếng Việt.

- [improve] LLM prompt trong `src/analyzer.py` chuyển toàn bộ sang tiếng Anh: `LEGACY_DEFAULT_SYSTEM_PROMPT`, `SYSTEM_PROMPT`, `TEXT_SYSTEM_PROMPT` và phần thân `_format_prompt` (khoảng 560 dòng). Trước đây prompt là tiếng Trung với **mọi** ngôn ngữ báo cáo, chỉ dựa vào mục "输出语言" (ngôn ngữ đầu ra) ở cuối để yêu cầu model dùng tiếng Việt, `_get_analysis_system_prompt` thậm chí phải thêm một câu "上方 JSON 模板里的中文示例值只是占位、不要照抄" (giá trị ví dụ tiếng Trung trong mẫu JSON phía trên chỉ là placeholder, đừng chép) để vá. Nay chuyển thành "prompt tiếng Anh + chỉ dẫn ngôn ngữ đầu ra", bản vá này được viết lại dạng đối xứng (nhánh tiếng Trung ngược lại nhắc rằng giá trị ví dụ tiếng Anh chỉ là placeholder).
- [fix] Đơn vị giá trong prompt trước đây hardcode là `元` (CNY), mã Việt Nam (VND), cổ phiếu Đài Loan (TWD)… đều hiển thị sai. Nay lấy đồng tiền niêm yết của thị trường tương ứng qua `data_provider.base._market_tag` + `src.core.markets.get_spec`; khi thị trường không nhận diện được hoặc chưa bật thì không xuất đơn vị, tránh để lại khoảng trắng thừa trong bảng. Lưu ý không được dùng `src/market_context.detect_market`, hàm này chỉ nhận cn/hk/us, sẽ coi mọi mã Việt Nam trần là cổ phiếu Mỹ.
- [fix] Prompt trước đây yêu cầu model "明确输出该股票的正确中文全称" (xuất rõ tên đầy đủ tiếng Trung chính xác của cổ phiếu), sai với báo cáo tiếng Việt; nay đổi thành đưa ra tên đầy đủ của công ty theo ngôn ngữ đầu ra của báo cáo.
- [improve] Giá trị enum ví dụ trong mẫu JSON đổi sang tiếng Anh (`Strong Bullish/Bullish/Sideways/Bearish/Strong Bearish`, `High/Medium/Low`, `Expanding volume/...`…). Trước khi sửa đã đối chiếu từng mục với bảng ánh xạ canonical của `src/report_language.py` để xác nhận key tiếng Anh đã tồn tại, nên việc chuẩn hoá `decision_type` và phân tích dữ liệu lịch sử tiếng Trung sẵn có đều không bị ảnh hưởng; không thêm hay xoá bất kỳ key ánh xạ nào.
- [fix] `trend_status` / `volume_status` / `buy_signal` đưa vào prompt trước đây là giá trị enum tiếng Trung gốc của `src/stock_analyzer.py`, nên prompt của báo cáo tiếng Việt bị trộn Trung-Anh. Nay được dịch ở **khâu render** bằng các hàm `localize_*` sẵn có. Bắt buộc đặt ở khâu render: `_infer_trend_direction` và `_sanitize_trend_analysis_for_prompt` dựa vào văn bản tiếng Trung gốc để so khớp, dịch sớm sẽ làm bộ lọc xung đột xu hướng mất tác dụng hoàn toàn. Với báo cáo `zh` các hàm này là no-op.
- [improve] 20 log `logger.*` tiếng Trung trong `src/analyzer.py` chuyển sang tiếng Anh, giữ cấu trúc tiền tố sẵn có (`[LLM配置]` -> `[LLM config]`…) để tiếp tục grep được. Comment và docstring chuyển sang song ngữ tiếng Việt + tiếng Anh.
- [improve] Thêm `CANONICAL_DECISION_SCALE_PROMPT_EN` (`src/schemas/decision_scale.py`) và `CORE_TRADING_SKILL_POLICY_EN` (`src/agent/skills/defaults.py`), tương ứng từng mục với bản `_ZH` sẵn có; `get_default_trading_skill_policy()` đổi sang trả bản tiếng Anh. Bản `_ZH` vẫn được export.
- [improve] Văn bản marker `quote` / `news_context` của `_legacy_audit_marker_specs` đổi sang tiếng Anh đồng bộ với tiêu đề các mục của prompt. Hai marker này dùng để định vị audit prompt trong `src/llm/usage.py`, nếu không đồng bộ sẽ âm thầm không khớp.
- [fix] Mục "implicit default run 保留注入的 default_skill_policy" (implicit default run giữ default_skill_policy được inject) trong `tests/test_analyzer_news_prompt.py` trước đây là **assert rỗng**: `LEGACY_DEFAULT_SYSTEM_PROMPT` hoàn toàn không có placeholder `{default_skill_policy_section}` (chỉ `SYSTEM_PROMPT` có), chính sách được inject sẽ bị bỏ ở chế độ legacy, assert đó chỉ tình cờ khớp với cùng một câu trong baseline tiếng Trung dựng sẵn. Nay đổi sang assert chính baseline dựng sẵn.
- [test] Cập nhật đồng bộ các assert về prompt: `tests/test_analyzer_news_prompt.py`, `tests/test_market_analyzer_generate_text.py`, `tests/test_pipeline_daily_market_context.py`, `tests/test_tw_report_consumption.py`, `tests/test_agent_pipeline.py`. Lớp render báo cáo (`TestTwInstitutionRender`) vẫn xuất nhãn bản địa hoá theo ngôn ngữ, không thay đổi.

- [improve] Placeholder của ô tìm kiếm cổ phiếu và ngữ cảnh cổ phiếu của tín hiệu quyết định bỏ ví dụ cổ phiếu A (Trung Quốc) (`600519, Kweichow Moutai, AAPL`), đổi thành "nhập mã, tên hoặc công ty" không gắn với thị trường cụ thể, đồng bộ song ngữ Trung-Anh.
- [fix] Văn bản giao diện trang báo cáo trước đây hiển thị toàn bộ bằng tiếng Trung: `normalizeReportLanguage` không có nhánh `vi` và mặc định fallback về `'zh'`, trong khi backend sau khi chuyển đổi chỉ gửi `vi` (`api/v1/schemas/analysis.py: Literal["vi"]`), nên mọi báo cáo đều rơi vào bộ nhãn tiếng Trung. Nay `REPORT_TEXT` bỏ `zh`/`ko` và thêm `vi`, `ReportLanguage` thu gọn thành `'vi' | 'en'`, mọi giá trị khác `en` (kể cả `zh`/`ko` trong bản ghi cũ) đều fallback về `vi`.
- [fix] Sửa đồng bộ bảng nhãn của `AnalysisContextSummary`, `MarketStructureCard`, `MarketReviewReportView`, `ReportDiagnostics`, `ReportNews`, cùng nhãn hành động dự phòng của `SentimentLabel` và `decisionAction.ts`; giá trị mặc định prop ngôn ngữ của 11 component đổi từ `'zh'` sang `'vi'` (giá trị mặc định này chính là lý do kiểu prop bị nới thành `string` sau khi `zh` rời union type).
- [improve] Ba chỗ tiếng Trung **cố ý giữ lại**, vì chúng là logic so khớp giá trị backend trả về chứ không phải văn bản hiển thị: `genericTitles` và `getSectionIcon` của `MarketReviewReportView`, `normalizeBoardType` của `ReportOverview`, bảng từ phủ định của `decisionAction.ts`. Xoá đi sẽ phá việc render và phân tích nội dung sẵn có, nên thay vào đó bổ sung song song mẫu tiếng Việt.
- [feat] Kho tin tức cục bộ hỗ trợ thị trường Việt Nam: `_ALLOWED_MARKETS` thêm `vn`, và tích hợp sẵn 6 mẫu RSS tiếng Việt (4 của CafeF, VnExpress, Vietstock, đều đã kiểm thử thực tế dùng được). Trước đây `_load_persisted_intelligence_context` truy vấn theo `market="vn"`, mà `vn` không phải thị trường hợp lệ, khiến nguồn tin cấp thị trường cho mã Việt Nam hoàn toàn không tạo được.
- [fix] Tìm kiếm tin tức cho mã Việt Nam trước đây dùng sai ngôn ngữ: `_US_STOCK_RE` (`^[A-Za-z]{1,5}$`) khớp mọi mã Việt Nam trần, HPG/FPT bị coi là cổ phiếu Mỹ và truy vấn bằng tiếng Anh; chỉ số Việt Nam do `src/core/pipeline.py` truyền code rỗng cho chỉ số nên rơi vào nhánh tiếng Trung, VNINDEX bị tìm bằng "研报 目标价 评级 / 上交所 深交所 cninfo". Nay thêm nhánh truy vấn tiếng Việt (đặt trước nhánh cổ phiếu Mỹ), chỉ số đi qua `is_vn_index_code` để giữ mã, truy vấn cổ phiếu A (Trung Quốc) và cổ phiếu Mỹ giữ nguyên.
- [fix] Tìm kiếm Brave gửi sai `country=US` cho mã Việt Nam (`_is_us_stock` dùng lại cùng regex cổ phiếu Mỹ), nay trả `search_lang=vi, country=VN`.
- [fix] Xếp hạng độ liên quan trước đây hạ hạng tin tiếng Việt: `_COMPANY_EVENT_TERMS` không có từ sự kiện tiếng Việt, tiêu đề tiếng Việt không được cộng điểm "tin trực tiếp về công ty"; bảng nguồn tin cậy cũng thiếu HOSE/HNX/UBCKNN và cafef.vn/vietstock.vn. Cả hai bảng đã được bổ sung (chỉ thêm, không xoá mục sẵn có).
- [fix] Tiêu đề, nhãn chiều và văn bản placeholder khi không có kết quả của `format_intel_report()` vốn cố định tiếng Trung, và được đưa thẳng vào đầu vào LLM, khiến prompt của báo cáo tiếng Việt lẫn tiếng Trung; nay render theo `REPORT_LANGUAGE`. Ngữ nghĩa sẵn có khi không có kết quả vẫn trả chuỗi không rỗng giữ nguyên (`src/services/empty_news.py` phụ thuộc hành vi này).
- [improve] `.env.example` mặc định bật `NEWS_INTEL_AUTO_FETCH_ENABLED`, và bổ sung hướng dẫn chọn kênh tìm kiếm cho thị trường Việt Nam: khuyến nghị Tavily; nói rõ không nên dựa vào `SEARXNG_PUBLIC_INSTANCES_ENABLED` (thực tế 24 instance công khai đang online không cái nào mở JSON API, trong khi provider bắt buộc `format=json`, bật lên chỉ làm cảnh báo biến mất, mảng tin tức vẫn trống).
- [improve] `NEWS_INTEL_AUTO_FETCH_ENABLED` được đưa vào registry cấu hình và văn bản trợ giúp trang Cài đặt Web (song ngữ Trung-Anh), trước đây nó chỉ có trong comment của `.env.example`, không thấy trên trang Cài đặt.
- [test] Thêm `tests/test_search_vn_queries.py` (14 case offline: nhận diện mã Việt Nam, ngôn ngữ truy vấn, chỉ số không còn đi nhánh tiếng Trung, cổ phiếu Mỹ/cổ phiếu A (Trung Quốc) không hồi quy, locale Brave, bảng từ xếp hạng, ngôn ngữ báo cáo); `tests/test_intelligence_service.py` thêm case thị trường `vn` và mẫu tiếng Việt. Assert của `tests/test_intelligence_analysis_integration.py` và `tests/test_notification_empty_news_disclosure.py` đổi từ literal tiếng Trung sang assert theo ngữ nghĩa (tiêu đề kho bằng chứng cục bộ, số dòng placeholder khi không có kết quả), vì văn bản hai chỗ này nay theo `REPORT_LANGUAGE`.
- [docs] `docs/intelligence-sources.md` thêm danh sách nguồn tích hợp sẵn tiếng Việt và cách bật; `docs/full-guide.md` bổ sung gợi ý lựa chọn cho thị trường Việt Nam ở phần cấu hình dịch vụ tìm kiếm.
- [improve] `apps/dsa-web/public/stocks.index.json` được cắt gọn **chỉ giữ mã Việt Nam**: 33264 mục -> 1553 mục (1523 cổ phiếu + 24 ETF + 6 chỉ số), dung lượng 3.4 MB -> 138 KB. Tự động gợi ý trên Web UI không còn lẫn mục cổ phiếu Mỹ và cổ phiếu A (Trung Quốc). Logic gộp của `scripts/generate_vn_index.py` không bị ảnh hưởng (các thị trường khác giữ 0 mục).
- [fix] Giá trị mặc định của `STOCK_INDEX_REMOTE_UPDATE_ENABLED` đổi thành `false` (đồng bộ ba chỗ `src/config.py`, `src/core/config_registry.py`, `.env.example`). Địa chỉ remote mặc định trỏ tới `stocks.index.json` của dự án cổ phiếu A (Trung Quốc) upstream, không chứa mã Việt Nam nào, bật lên sẽ ghi đè bảng mã Việt Nam tích hợp sẵn và khiến tự động gợi ý Web UI không tìm được HPG / FPT / VNINDEX — mà không báo lỗi, biểu hiện chỉ là "gõ vào không có gợi ý thả xuống", TTL cache 48 giờ làm vấn đề tái hiện chậm.
- [test] Gỡ 8 case trong `tests/test_stock_code_utils.py` phụ thuộc bảng mã đa thị trường (5 case hội tụ `registered CSI` phụ thuộc chỉ số cổ phiếu A (Trung Quốc) `csi930955`; 3 case `cross_market_*` phụ thuộc việc mã trần 8035 trùng giữa JP/HK). Sau khi cắt gọn index các tiền đề này không còn, vị trí case cũ có để lại comment giải thích.
- [feat] Thị trường Việt Nam thêm nguồn nến ngày dự phòng thứ ba: `YfinanceFetcher` nay phục vụ `vn` (Priority 4, chỉ gọi khi cả VCI và SSI đều thất bại), lấy nến ngày cổ phiếu HOSE qua hậu tố `.VN`, không cần API Key. Thực tế phủ HOSE 20/20, HNX 0/20, UPCOM 0/20, nên chỉ khai báo `kline.daily`, không khai báo `quote.realtime` / `index.daily` / `market.overview`; khi yêu cầu chỉ số Việt Nam thì ném thẳng `DataFetchError` mà không gửi request, tránh coi cây nến rác duy nhất của `^VNINDEX.VN` là dữ liệu.
- [fix] Thêm cổng ghi `should_persist_daily_data()`: cơ sở điều chỉnh giá của Yahoo và VCI không nhất quán (đo thực tế với MBB, lịch sử trước ngày không hưởng quyền lệch toàn bộ một hệ số cố định 1.043938, còn các phiên gần đây thì khớp hoàn toàn), trong khi `save_daily_data` UPSERT theo `(code, date)`, ghi lẫn sẽ để lại khoảng trống giá giả khoảng 4.4% tại ngày không hưởng quyền mà không báo lỗi. Nến ngày Yahoo lấy về cho mã Việt Nam đổi sang chỉ phục vụ lượt phân tích hiện tại, không ghi vào `stock_daily`; các thị trường khác không bị ảnh hưởng.
- [fix] `_get_analysis_context_with_market_fallback` đưa `vn` vào: nếu không, khi trong DB không có ngữ cảnh (chính là kịch bản dự phòng Yahoo), phân tích từng mã sẽ tiếp tục chạy mà hoàn toàn không có dữ liệu giá lịch sử. Nay đổi sang dựng ngữ cảnh phân tích trực tiếp từ nến ngày trong bộ nhớ.
- [fix] Số đếm thành công của `--dry-run` đổi thành một trong hai điều kiện "lượt này đã lấy được dữ liệu" hoặc "DB đã có dữ liệu ngày hôm đó". Trước đây chỉ kiểm tra DB, gặp nguồn dữ liệu không ghi DB thì báo nhầm lượt dự phòng thành công là thất bại.
- [test] Thêm `tests/test_yfinance_vn.py` (14 case offline: thứ tự chuyển đổi mã, từ chối chỉ số, bậc độ lớn đơn vị, cổng ghi), và thêm 3 case `@pytest.mark.network` vào `tests/test_vn_source_drift.py`. Ngưỡng nhất quán giữa các nguồn lấy 6% chứ không phải 0.5% như cặp VCI/SSI, vì chênh lệch cơ sở điều chỉnh giá là đã biết và nằm trong dự kiến, case này chỉ dùng để bắt sai lệch ở cấp đơn vị.
- [docs] `docs/data-source-stability.md`, `docs/market-support.md` và `.env.example` bổ sung vai trò của Yahoo ở thị trường Việt Nam, ma trận độ phủ đo thực tế, lý do không ghi DB, cùng cảnh báo không được chỉnh `YFINANCE_PRIORITY` lên trước `SSI_PRIORITY`.
- [docs] `AGENTS.md` viết lại bằng tiếng Anh (`CLAUDE.md` là symlink, có hiệu lực đồng thời); các tag loại `新功能`/`改进`/`修复`/`文档`/`测试` của `docs/CHANGELOG.md` giữ nguyên tiếng Trung, vì chúng là giá trị literal mà file này đang dùng, dịch đi sẽ khiến quy tắc không khớp với nội dung thực tế.
- [docs] `README.md` gốc viết lại bằng tiếng Anh, và theo hành vi mặc định hiện tại ghi rõ "mặc định chỉ bật thị trường Việt Nam, các thị trường khác có thể bật trong cấu hình"; nội dung tiếng Trung cũ chuyển sang `docs/README_CN.md` (đường dẫn tương đối đã sửa theo cấp `docs/`), `docs/README_EN.md` và `docs/README_CHT.md` chỉ cập nhật đích của dòng chuyển ngôn ngữ.
- [fix] Tự động gợi ý trên Web gặp mã thị trường Việt Nam thì ném ngoại lệ ngay và hạ cấp thành ô nhập thuần (`MARKET_BADGE_CONFIG` thiếu `VN`), đồng thời bổ sung union type `Market` và regex kiểm tra phía frontend cho mã/chỉ số Việt Nam.
- [fix] Tạo báo cáo tiếng Việt thất bại: `_get_source_display_name` đánh chỉ mục trực tiếp theo key ngôn ngữ, gặp `vi` thì ném `KeyError` khiến cả báo cáo cục bộ không lưu được; nay fallback về tiếng Anh rồi fallback tiếp về tên nguồn gốc.
- [fix] Tiếng Trung còn sót trong báo cáo tiếng Việt: dòng trạng thái thị trường, tóm tắt DecisionSignal trước đây chỉ kiểm tra tiền tố `en`/`ko` nên rơi vào nhánh tiếng Trung; khối lượng/giá trị giao dịch đổi sang đơn vị tiếng Việt (`triệu` / `tỷ VND`) thay vì `万` / `亿元` của tiếng Trung.
- [fix] Thêm `localize_volume_status`: LLM hay chép nguyên giá trị ví dụ tiếng Trung trong schema của prompt (như `缩量`, `缩量 (Khối lượng thấp)`), nay được chuẩn hoá và dịch thống nhất tại ranh giới render, không phụ thuộc việc model có tuân thủ chỉ dẫn ngôn ngữ đầu ra hay không.
- [feat] Chỉ số Việt Nam (`VNINDEX` / `VN30` / `HNXIndex`…) có thêm báo giá realtime: snapshot toàn thị trường của SSI chỉ chứa cổ phiếu thành phần, nên chuyển sang `VciFetcher` suy ra từ nến ngày mới nhất và kèm `provider_timestamp`, tránh `/stocks/{code}/quote` trả 404.
- [docs] Thêm `.claude/skills/run-app/SKILL.md`, cố định quy trình khởi động và smoke của repo này (gồm các lỗi gặp thực tế như `STOCK_LIST` ưu tiên đọc từ file `.env`, `WEBUI_ENABLED` khiến phân tích một lần không thoát).
- [feat] Thêm `scripts/run-app.sh`, cố định quy trình khởi động của skill `run-app` thành script chạy được: sáu lệnh con `serve` / `dry-run` / `analyze` / `smoke` / `stop` / `build-web`, tự sinh file env tạm (không sửa `.env` của repo, quyền 600), dọn cổng, chờ `/api/v1/health` rồi chạy smoke; cổng, thị trường, danh sách cổ phiếu… đều ghi đè được bằng biến môi trường `RUN_*`.
- [docs] Comment và docstring của các nguồn dữ liệu Việt Nam trong `data_provider/`, `data_provider/base.py` và `src/core/pipeline.py` được viết lại toàn bộ bằng tiếng Việt (246 comment + 74 docstring); log lúc chạy, văn bản chẩn đoán và các giá trị enum canonical như `多头排列`/`极度萎缩` giữ nguyên, vì chúng là key ánh xạ của `src/report_language.py` và một phần của contract API.
- [test] `test_count_set_to_zero_once_search_is_attempted` đổi thành loại bỏ dòng comment trước rồi mới lấy cửa sổ. Case này đọc mã nguồn `pipeline.py` bằng cửa sổ cố định 600 ký tự, độ dài comment thay đổi là báo sai; bản thân ràng buộc thứ tự không đổi, nhất quán với cách làm sẵn có của các case liền kề cùng loại.

- [improve] Ngôn ngữ đầu ra báo cáo chuyển sang **chỉ tiếng Việt**: `REPORT_LANGUAGE` chỉ chấp nhận `vi` (khi chưa cấu hình cũng mặc định `vi`), `_REPORT_LABELS` thêm bộ nhãn tiếng Việt đầy đủ (133 mục), bảng thuật ngữ, văn bản ảnh chia sẻ và câu công bố khi không có tin tức; `zh`/`en`/`ko` được giữ ở lớp render, bản ghi lịch sử vẫn render theo ngôn ngữ gốc.
- [fix] Bổ sung nhận diện ngược thuật ngữ tiếng Việt: các bảng canonical như `_OPERATION_ADVICE_CANONICAL_MAP` và `decision_action` thêm key tiếng Việt, nếu không "Mua" "Bán" do LLM trả về không chuẩn hoá được, `decision_type` sẽ quay về giá trị mặc định.
- [fix] Thêm nhận diện từ phủ định tiếng Việt (`không` / `chưa` / `đừng` / `hạn chế`…). Trước đây "Không nên mua" (không khuyến nghị mua) bị phân tích thành tín hiệu **buy**.
- [fix] Khi `REPORT_LANGUAGE` chưa cấu hình không còn hardcode fallback về `zh`, tránh mỗi lần nạp cấu hình đều kích hoạt một cảnh báo "zh không được chọn".
- [improve] `report_language` của `AnalyzeRequest` / `MarketReviewRequest` / `DecisionSignalCreateRequest` thu gọn thành `Literal["vi"]`; `docs/architecture/api_spec.json` cập nhật đồng bộ.

- [feat] Thêm whitelist thị trường `SUPPORTED_MARKETS` (nguồn sự thật duy nhất `src/core/markets.py`), **mặc định chỉ bật thị trường Việt Nam**; thị trường bị tắt không khởi tạo nguồn dữ liệu, không gửi bất kỳ request nào, đặt `all` để quay lại hoàn toàn hành vi đa thị trường trước đây.
- [feat] Tích hợp nguồn dữ liệu thị trường Việt Nam: `VciFetcher` (API công khai của Vietcap, nến ngày + chỉ số + toàn bộ bảng mã) và `SsiFetcher` (snapshot realtime toàn thị trường của SSI iBoard + dự phòng nến ngày), cả hai đều không cần API Key; hỗ trợ chuẩn hoá ba cách viết `HPG` / `HPG.VN` / `vnHPG` về cùng một canonical_id.
- [feat] Thêm nguồn dữ liệu tuỳ chọn `VnstockFetcher`, cần `VNSTOCK_ENABLED=true` và cài riêng `requirements-vn-optional.txt`; giấy phép của `vnstock` là Custom (Personal Use) và kéo theo dependency telemetry `vnai`, nên không đưa vào dependency mặc định.
- [improve] Danh sách thị trường của `market_review_region`, `trading_calendar`, `data_capability_service`, `config_registry` đều được suy ra thống nhất từ registry thị trường, không còn hardcode riêng lẻ; `compute_effective_region` bỏ hằng số thị trường trùng lặp.
- [improve] Khi chỉ bật Việt Nam, tổng kết thị trường bị bỏ qua trực tiếp và ghi lại lý do, không còn fallback về `cn` (trước đây sẽ dùng nguồn dữ liệu cổ phiếu A (Trung Quốc) đã tắt để tạo bản tổng kết không có dữ liệu hỗ trợ).
- [improve] `/api/v1/data/overview` trả `status=unconfigured` kèm warning `market_disabled` cho provider của thị trường đã tắt; enum `ProviderCapabilityStatus` không thêm giá trị mới, contract của client hiện có không đổi.
- [docs] `docs/market-support.md` bổ sung whitelist thị trường, ma trận nguồn dữ liệu Việt Nam, các giới hạn đã biết và cách rollback.

- [feat] Sau khi runtime scheduler của Web/API vượt hard timeout, quét lịch sử phân tích đã lưu DB, **mặc định gửi** thông báo hoàn thành một phần (`DSA_TIMEOUT_PARTIAL_NOTIFY` chưa đặt hoặc là true; trước đây khi timeout không gửi thông báo cho các mã đã lưu), và ghi tóm tắt `completed/pending` vào `last_error`; có thể tắt thông báo bằng `DSA_TIMEOUT_PARTIAL_NOTIFY=false` (Refs #2328).
- [test] Sửa race condition đồng bộ trong test đồng thời timeout khởi động nguội của việc phân giải tên cổ phiếu: trước khi cho phép tác vụ lấy dữ liệu nền chạy, xác nhận cả hai bên chờ đã kết thúc và trả kết quả rỗng, tránh cổng phát hành Docker thỉnh thoảng thất bại.
- [docs] Cập nhật thống nhất mọi liên kết SerpApi trong repo sang địa chỉ theo dõi chuyển đổi tài trợ mới.
- [fix] Nhập thông minh tương thích CSV và văn bản clipboard có UTF-8 BOM, tránh header `code` bị coi nhầm là dữ liệu và làm mất mã cổ phiếu hợp lệ.
- [improve] Hệ ngôn ngữ Web UI đổi từ `zh | en` sang `vi | en`: `UiLanguage`, `uiText`, `settingsHelp` và các bảng văn bản tính năng chuyển sang song ngữ tiếng Việt / tiếng Anh, ngôn ngữ mặc định là tiếng Anh; contract ngôn ngữ nội dung báo cáo `ReportLanguage` (`zh | en | ko`) không đổi.
- [improve] Metadata OpenAPI của FastAPI, phần mô tả `summary` / `description` / `Field` của API và văn bản `message` / `detail` trả về client đều chuyển sang tiếng Anh; lớp tạo báo cáo và thông báo vẫn xuất theo `REPORT_LANGUAGE`, không thay đổi.
- [improve] Văn bản giao diện tiếng Trung hardcode trong component frontend Web đều chuyển sang tiếng Anh (các trang lọc cổ phiếu, hỏi đáp cổ phiếu, danh mục, cảnh báo, cài đặt / kênh LLM…); văn bản tiếng Trung lấy theo `ReportLanguage` ở lớp hiển thị báo cáo, regex dùng để phân tích và từ khoá ngành giữ nguyên.
- [fix] Điều kiện thiếu tham số của `parseApiError` đổi sang khớp văn bản backend tiếng Anh `must be provided`, sửa lỗi sau khi văn bản API chuyển sang tiếng Anh thì thiếu `stock_code` lại hạ cấp thành thông báo lỗi chung.
- [fix] Tiêu đề tuyến dự phòng chủ đề nóng chuyển sang xác định bằng hằng số dùng chung, tránh văn bản và logic thay thế tuyến phát triển tách rời dẫn đến âm thầm mất tác dụng.
- [improve] `AlertRuleForm` xoá bảng nhãn option cục bộ trùng với `locales/featureText`, lấy thống nhất nhãn song ngữ từ featureText, loại bỏ sai lệch khi cùng một enum có hai bộ văn bản ở form và trang danh sách.
- [fix] "Mặc định tắt" của `STOCK_INDEX_REMOTE_UPDATE_ENABLED` còn sót hai chỗ: giá trị mặc định trường dataclass trong `src/config.py` vẫn là `True`, giá trị dự phòng `getattr` của `settings_from_config()` cũng là `True`. Lúc chạy không bị ảnh hưởng (`main.py` / `api/app.py` đều đi qua `Config.get_instance()` → `_load_from_env()`, ở đó từ lâu đã là `False`), nhưng bất kỳ chỗ nào tạo trực tiếp `Config()` vẫn nhận "bật", ngược với `.env.example` và registry cấu hình; giá trị dự phòng sai hướng mặc định một khi được kích hoạt sẽ âm thầm ghi đè bảng mã Việt Nam tích hợp sẵn. Hai chỗ đều đổi thành `False`. `RemoteStockIndexSettings.enabled` giữ nguyên `True` — đó là giá trị mặc định của test fixture, 8 case dựa vào nó để đi nhánh làm mới, còn phía production `settings_from_config()` luôn truyền giá trị tường minh.

<!-- Định dạng mục mới: - [loại] mô tả (giá trị loại: feat/improve/fix/docs/test/chore) -->
<!-- Mỗi mục một dòng riêng, thêm vào cuối phần này, không cần tiêu đề phân loại, để xung đột khi merge là ít nhất -->

## [3.32.0] - 2026-09-06

### Điểm nổi bật

- feat: Chỉ số cổ phiếu A (Trung Quốc) đã đăng ký được thông suốt qua các lối vào phân tích Web/API, Bot, CLI và GitHub Actions, registry mở rộng lên 33 mục, đồng thời thống nhất định danh chỉ số, khử trùng tác vụ, lịch sử và ngữ cảnh Chat.
- feat: Thêm API tổng hợp nghiên cứu từng mã, sản phẩm nghiên cứu có cấu trúc ResearchArtifact, cùng các API chỉ đọc về năng lực nguồn dữ liệu và chất lượng tập dữ liệu.
- feat: Hoàn thiện tích hợp nguồn dữ liệu cổ phiếu Hồng Kông Futu OpenD, thêm module nền tách từ cho Web Chat và lối vào đánh giá quỹ đạo Agent.
- feat: Timeout tìm kiếm SearXNG tự host có thể cấu hình, Tavily chuyển sang tìm kiếm basic để giảm tiêu hao credit.
- fix: Phân tích định kỳ dùng tiến trình độc lập và bảo vệ bằng hard timeout, kết quả lọc cổ phiếu hỗ trợ khôi phục lịch sử, bản desktop thêm lối vào cập nhật toàn cục, và sửa lỗi thiếu font tiếng Trung/tiếng Hàn trong ảnh chia sẻ trên Linux/Docker.
- fix: Thu hẹp cửa sổ phiên bản tương thích LiteLLM, cập nhật dependency Web/desktop, và sửa lỗi ưu tiên nguồn dữ liệu cổ phiếu Mỹ cùng chuẩn hoá tên cổ phiếu.

### Chi tiết thay đổi

- [fix] Sửa ranh giới chế độ trong phân loại lối vào (review PR3): các chế độ không dùng danh sách cổ phiếu (`--backtest`/`--market-review`/`--serve-only`/`--webui-only`/`--portfolio`/`--schedule`/`config.schedule_enabled`) bỏ qua toàn bộ việc phân loại và làm mới index của `--stocks` và `STOCK_LIST` của GitHub Actions trước khi phân phối chế độ, các token hỏng như `.CSI` chưa đăng ký không còn chặn các chế độ này (trước đây dưới `GITHUB_ACTIONS=true`, `--backtest`, `--portfolio futu`, `--schedule` đi kèm watchlist hỏng sẽ bị từ chối cả lô trước khi vào thân chế độ); ngữ nghĩa "cảnh báo rồi bỏ qua snapshot khởi động" của `--schedule --stocks` được giữ; contract phân loại chỉ số và từ chối cả lô của lối vào `--stocks` và GitHub Actions không hồi quy, tài liệu đồng bộ thu hẹp cấu hình chỉ số trong danh mục theo dõi xuống chỉ hai loại lối vào này (chạy mặc định không tham số bằng `.env` cục bộ/Docker giữ ngữ nghĩa cổ phiếu, muốn phân tích chỉ số hãy cấu hình `--stocks`).
- [feat] Registry chỉ số thêm 国证粮食 (`sz399365`) và 中证钢铁 (`csi930606`): seed đã đăng ký (`scripts/stock_index_seeds/index_registry.csv`) và danh sách chỉ số bundled (`apps/dsa-web/public/stocks.index.json`) mở rộng từ 31 lên 33 mục, các tiền tố `sh`/`sz`/`csi` và dạng tường minh `.SH`/`.SZ`/`.CSI` của chỉ số đã đăng ký đều có thể làm mục tiêu chỉ số trong danh mục theo dõi; ETF và chỉ số Mỹ không vào registry CN, ngữ nghĩa định tuyến không đổi.
- [docs] full-guide Trung-Anh thêm mục "Cấu hình chỉ số trong danh mục theo dõi": giải thích quy tắc tiền tố/hậu tố tường minh của chỉ số đã đăng ký, từ chối cả lô với `.CSI` chưa đăng ký, mã trần không tự nâng thành chỉ số, mã trần của chỉ số Mỹ như NDX được định tuyến đúng, ETF đi đường cổ phiếu, và đồng bộ bổ sung gợi ý `STOCK_LIST` trong README / DEPLOY; sửa câu đã lỗi thời "đã đăng ký 5 chỉ số Thượng Hải - Thâm Quyến" trong full-guide.
- [feat] Workflow hằng ngày của GitHub Actions hỗ trợ lối vào chỉ số đã đăng ký: dưới `GITHUB_ACTIONS=true`, `python main.py` không tham số phân loại `STOCK_LIST` thành target có cấu trúc theo cùng quy tắc nhận dạng với `--stocks` chạy một lần (token chỉ số tường minh vào đường chỉ số, token cổ phiếu giữ đường legacy sẵn có), chỉ số và cổ phiếu cùng lô dùng chung một Pipeline, không thêm ma trận năng lực thứ hai; đường mặc định làm mới nóng của chạy cục bộ và `--schedule` không dựng target ở lối vào, ngữ nghĩa không đổi.
- [fix] `main.py --stocks` báo lỗi rõ ràng ngay tại lối vào với mục tiêu `.CSI` chưa đăng ký và từ chối cả lô của lượt chạy (trước đây bị âm thầm coi là token cổ phiếu và giao cho provider), việc từ chối diễn ra trước mọi request tới provider, thống nhất với ranh giới "từ chối rõ ràng trước khi gọi provider" của tầng API; khác biệt giữa CLI/Actions từ chối cả lô và API batch bất đồng bộ chỉ từ chối mục tiêu đó đã được ghi trong tài liệu.
- [test] Thêm smoke E2E online transport-independent cho lối vào chỉ số của Bot (`scripts/smoke_bot_index_entry.py`): tiến trình con worker gửi qua `CommandDispatcher.dispatch_async` thật và polling `TaskService` trong cùng tiến trình xuyên tới `StockAnalysisPipeline`, tiến trình cha chỉ lo deadline, dọn cây tiến trình (Windows `taskkill /T /F`, POSIX kill process group) và mã thoát (0=thành công/1=thất bại/124=timeout), xuất sự kiện một dòng `E2E_EVENT {json}` (`phase=submitted|completed|failed|timeout`); smoke phủ ma trận `SH.000016`/`上证50`/`930955.CSI`, code/name kỳ vọng lấy từ ánh xạ chuẩn tích hợp trong script (không tin định danh tự khai của response/kết quả, code gửi không khớp thì xuất lỗi tường minh chứa giá trị kỳ vọng và thực tế, kèm `stock_code` thực tế có cấu trúc, lỗi định tuyến của dispatcher cũng tính là thất bại), target ngoài ma trận và `--timeout` không dương bị từ chối trước khi gửi và spawn (mã thoát 2), completed phải có canonical code chính xác, tên đăng ký chính xác và `analysis_summary`/`operation_advice`/`trend_prediction` không rỗng (chỉ toàn khoảng trắng coi là rỗng), thất bại hoặc kết quả không đầy đủ thì thoát khác 0; khi timeout dọn cây tiến trình (Windows `taskkill /T /F`, POSIX kill process group), dọn thành công thì xuất sự kiện `timeout` và thoát 124, dọn thất bại thì xuất sự kiện `failed` chứa lỗi dọn dẹp và thoát 1, không rollback tác dụng phụ DB/báo cáo/thông báo; khi người dùng bấm Ctrl-C, tiến trình cha cũng dọn cây tiến trình trước, dọn thành công thì truyền tiếp ngắt, dọn thất bại thì xuất sự kiện `failed` chứa lỗi dọn dẹp và thoát 1, tuyệt đối không âm thầm nuốt lỗi dọn dẹp; ngoại lệ bất ngờ của worker xuất sự kiện `failed` và thoát 1 (stderr giữ bằng chứng ngoại lệ, `KeyboardInterrupt` không xử lý như thất bại thông thường), tiến trình cha chuẩn hoá mọi mã thoát khác của worker về 1 (contract lúc chạy chỉ lộ 0/1/124); tiến trình cha khởi chạy tiến trình con tường minh bằng flag nội bộ `--worker` (không dựa vào biến môi trường, chống việc đặt sẵn từ bên ngoài để vượt hard timeout); không mock phụ thuộc online, không dry-run, không sửa transport, không đưa vào cổng offline.
- [feat] Bot `/analyze` hỗ trợ lối vào chỉ số đã đăng ký: mã tường minh (`sh000016`), alias CSI (`930955.CSI` hội tụ thành `csi930955`) và tên tiếng Trung đã đăng ký (`上证50`) đều gửi được, chỉ số đi dưới dạng `AnalysisTarget` có cấu trúc qua `TaskService` xuyên tới `process_single_stock` của Pipeline (`sh000016` không còn bị viết lại thành `SH000016`); tra cứu tên đăng ký độc lập với identity alias của parser (tên tiếng Trung không vào `find_by_explicit_key`/`parse_analysis_target`), trùng tên gây nhập nhằng thì trả lỗi rõ ràng và yêu cầu mã tường minh, CSI chưa đăng ký và tên không xác định trả lỗi rõ ràng và không gửi tác vụ; mã cổ phiếu (A/HK/US) giữ nguyên đường legacy code sẵn có, đầu vào tên cổ phiếu (như `贵州茅台`) được lối vào Bot lần này mới mở ra — dùng lại bộ phân giải tên sẵn có (`resolve_name_to_code`) rồi gửi legacy code, không mang target có cấu trúc; response gửi thành công lộ identity tác vụ nội bộ (`task_id`/`stock_code`) trong `BotResponse.extra` để dùng cho các quy trình nội bộ như nghiệm thu online, văn bản và đường lỗi không đổi, adapter nền tảng có thể bỏ qua `extra`.
- [feat] Thêm lối vào đánh giá quỹ đạo Agent tối thiểu `evals/agent_trajectory/`(Refs #1956): tầng chỉ số hàm thuần chỉ dùng `tool_calls_log + AgentResult` thật, đóng băng contract chỉ số tối thiểu (trúng công cụ, dư thừa/cache, thất bại/thử lại, tổng số bước/max_steps), `run_eval.py` chạy thật qua `build_agent_executor` và xuất tóm tắt văn bản + báo cáo JSON có cấu trúc; đánh giá là reporter chứ không phải gate, không sửa gì trong `src/`

- [fix] Thu hẹp cận trên cửa sổ dependency litellm xuống `<1.99.0`: từ 1.99.0 bắt đầu truyền `prompt_cache_key` sang provider OpenAI, phá các assert sẵn có của test cache provider về hành vi không truyền (CI backend-tests 3/3 và backend-gate thất bại); giữ phiên bản thấp nhất lịch sử và các loại trừ sự cố `!=1.82.7`/`!=1.82.8`, đồng thời cập nhật đồng bộ các mô tả ràng buộc dependency viết cứng trong các tài liệu tương thích LLM, tránh tài liệu lệch với requirements.txt

- [feat] Thêm cấu hình `SEARXNG_TIMEOUT_SECONDS` cho timeout mỗi lần tìm kiếm của SearXNG tự host (mặc định 10 giây), đã nối vào mọi lối vào khởi tạo SearchService (kể cả việc dựng lại tiến trình con tìm kiếm chủ đề) và workflow GitHub Actions mặc định

- [fix] Định tuyến nến ngày cổ phiếu Mỹ nay sắp xếp theo mức ưu tiên hiện tại của từng nguồn dữ liệu, cấu hình `*_PRIORITY` riêng lẻ (như `YFINANCE_PRIORITY=0`) có hiệu lực ngay với cổ phiếu Mỹ; ngữ nghĩa ưu tiên cố định cho chỉ số và Longbridge preferred giữ nguyên

- [feat] Thêm API tổng hợp nghiên cứu từng mã, trả về báo giá, lịch sử, sản phẩm nghiên cứu, tin tức, quan hệ danh mục đã cache và quy tắc giám sát theo canonical code thống nhất, đồng thời đánh dấu độc lập fresh/partial/unavailable cho từng khối.
- [fix] Tổng hợp nghiên cứu từng mã từ chối định danh cổ phiếu xung đột sàn giao dịch, giữ kết quả rỗng khi không có ứng viên lịch sử sau khi giới hạn thị trường, tương thích mã trần có giới hạn thị trường và dữ liệu cũ viết hoa thường lẫn lộn, và bổ sung bằng chứng báo cáo tài chính và cổ tức cho ResearchArtifact từ snapshot cơ bản độc lập.

- [feat] Hỗ trợ phân tích một lần các chỉ số ngành đã đăng ký qua `main.py --stocks`, tự động dùng dữ liệu và năng lực phân tích phù hợp cho chỉ số, đồng thời giữ tương thích báo cáo, lịch sử và tín hiệu quyết định.
- [fix] `main.py --stocks` làm mới registry index cổ phiếu theo kiểu best-effort trước khi phân tích danh sách cổ phiếu, đảm bảo lần chạy đầu tiên nhận được alias/định danh chỉ số sau làm mới; làm mới thất bại, timeout hoặc bị tắt không chặn phân tích.
- [fix] Bộ lọc ngày giao dịch đưa các code chỉ số chưa rõ thị trường (như `sh000016`/`csi930955`/`930955.CSI`) vào lọc ngày nghỉ của cổ phiếu A (Trung Quốc) theo `market=cn`, tránh chỉ số bị giữ lại theo kiểu fail-open vào ngày nghỉ; code không phải chỉ số mà vẫn chưa rõ thị trường tiếp tục được giữ lại.
- [fix] Phân tích chỉ số lưu nguồn dữ liệu nến ngày thực sự được dùng vào lịch sử, và hiển thị trong báo cáo tổng hợp Dashboard/Brief; khi nguồn không hợp lệ thì giữ đầu ra cũ.
- [docs] Liên kết bài báo arXiv của DSA ở đầu README tiếng Trung giản thể/Anh/Trung phồn thể, và thêm `CITATION.cff` để thống nhất thông tin trích dẫn dự án.
- [feat] Thêm contract chỉ đọc về năng lực nguồn dữ liệu và chất lượng tập dữ liệu, cung cấp `/api/v1/data/overview` và `/api/v1/data/capabilities`, lộ thống nhất provider capability, dataset quality và source priority cho bảng thị trường, trung tâm dữ liệu, chi tiết từng mã và danh mục theo dõi 2.0.
- [fix] Thống nhất báo giá realtime chỉ số Mỹ và tổng quan năng lực dữ liệu thành định tuyến chỉ YFinance (YFinance-only), tránh dùng nhầm fallback Longbridge sau khi YFinance thất bại.
- [improve] PR CI thêm phát hiện đường dẫn tài liệu: khi chỉ sửa tài liệu thông thường, Markdown không thuộc governance hoặc LICENSE thì bỏ qua các shard test backend, Docker, Web và đóng gói desktop, giữ governance nhẹ và tổng hợp cổng; tài liệu contract, đặc tả API tĩnh và test fixture vẫn chạy hồi quy backend.
- [feat] Thêm contract sản phẩm nghiên cứu có cấu trúc ResearchArtifact, chứa Thesis, Evidence, Invalidation Conditions, Next Actions và Data Quality trong `AnalysisReport.structured_report`, đồng thời cung cấp helper backend và kiểu Web để tạo sản phẩm có cấu trúc từ báo cáo hiện có.
- [fix] Đồng bộ ResearchArtifact và `AnalysisReport.structured_report` vào OpenAPI tĩnh, tránh đặc tả API công khai lệch với contract lúc chạy.
- [fix] Ảnh chia sẻ trên Linux/Docker bổ sung font Noto CJK và font stack tiếng Trung/tiếng Hàn, tránh PNG chỉ hiện số và tiếng Anh còn nội dung tiếng Trung hoặc tiếng Hàn biến mất.
- [fix] Chuẩn hoá tên cổ phiếu: một số tên của AkShare có khoảng trắng chèn giữa vô nghĩa ("五 粮 液", "万  科Ａ") và cách viết full-width ("京东方Ａ" với Ａ full-width), nay thống nhất đi qua `_normalize_stock_name()` để chuẩn hoá độ rộng NFKC + bỏ khoảng trắng (`_compact_stock_name` cũ chỉ bỏ khoảng trắng): ba cửa nhập là giá trị khởi tạo ánh xạ cục bộ, dựng `_build_name_map_from_df()` và gộp `extend_AkShare()`, nạp cache đĩa (kèm chặn mục rỗng sau chuẩn hoá) cùng ba lối truy vấn `resolver_name_to_code_list()` / `is_known_stock_name()` / `resolve_name_to_code()` chuẩn hoá cùng nguồn; loại bỏ alias đổi tên giả do cách viết có khoảng trắng/full-width so sánh không bằng với cách viết half-width không khoảng trắng cục bộ, đầu vào dạng nguồn (có khoảng trắng/full-width) phân giải được như cách viết thường, phủ mọi đường gọi như API `/analyze`, nhập theo tên và phân tích văn bản của Bot; cách viết full-width trước đây không bao giờ bằng đầu vào half-width sau chuẩn hoá NFKC của pipeline tách từ ("京东方A") — khớp chính xác tên đầy đủ trượt và bị một tên ngắn hơn trong kho cắt nhầm ra thực thể sai ("京东"), sau chuẩn hoá đầu vào half-width/full-width cho kết quả giống nhau, tên hiển thị thống nhất theo cách viết đã chuẩn hoá; dữ liệu lịch sử chưa chuẩn hoá trong cache đĩa (có khoảng trắng/full-width) được tự chuẩn hoá qua lối gộp và nạp, không cần migration.
- [feat] Tầng nhận diện ý định Web Chat thêm module tách từ: pipeline sáu bước `web_intent_tokenizer` (quét thực thể tên đầy đủ nhiều cổ phiếu → tách theo dấu câu/khoảng trắng → trích dạng mã → từ khoá thị trường → từ khoá không nhập nhằng → khớp DFS đa chiến lược cho gap còn lại) tách tin nhắn người dùng thành chuỗi Token mang nhãn ngữ nghĩa; kèm từ điển dữ liệu `web_intent_types` (cấu trúc Token, enum Market, 21 tag ngữ nghĩa, hai kho từ clean/extend và máy regex). Nguyên tắc cốt lõi "thà không làm, không được làm sai": Bước 1~5 chỉ khớp chính xác, Bước 6 yêu cầu TAG phủ toàn bộ đoạn (kiểm chứng chéo) mới xuất ra, đoạn chưa phủ giữ tag rỗng để LLM phía sau xử lý dự phòng; token dạng mã được nhận diện thành ba trạng thái `stock_code` (kèm bộ ba code/name/market) / `wrong_{market}_code` / `unknown_{market}_code`, cách viết mã ở tầng token được chuẩn hoá canonical thống nhất (a=6 chữ số trần, hk=HK+5 chữ số, us=ticker viết hoa). Enum ý định và kết quả nhận diện ý định sẽ được đưa vào cùng PR `web_intent_resolver` sau. Thêm 183 unit test tách từ.
- [feat] Hoàn thiện tích hợp nguồn dữ liệu cổ phiếu Hồng Kông Futu OpenD: cài đặt hệ thống hỗ trợ địa chỉ, cổng OpenD và mức ưu tiên nguồn dữ liệu realtime cổ phiếu Hồng Kông, giữ fallback Longbridge, AkShare, YFinance.
- [test] Thêm độ phủ cho schema cấu hình Futu, định tuyến realtime cổ phiếu Hồng Kông và contract fallback.

- [feat] Xây dựng registry định danh chỉ số duy nhất, sinh được, kiểm chứng được, hạ cấp được: 31 mục manifest của `scripts/stock_index_seeds/index_registry.csv` được gộp tất định vào `apps/dsa-web/public/stocks.index.json`, nguồn sự thật duy nhất lúc chạy là các dòng `active=true`/`assetType=index` đã qua kiểm chứng trong JSON, gỡ whitelist hardcode 5 mục của `stock_list_parser`; hỗ trợ sinh `--index-only` và đầu ra ổn định từng byte.
- [feat] Bổ sung hội tụ alias chỉ số SH/SZ/CSI tường minh và định danh CSI: `sh000300`/`000300.SH`/`sz399300`/`399300.SZ`/`000300.CSI` đều phân giải về `sh000300`, `csi930955`/`930955.CSI` phân giải về `csi930955`; đầu vào `.CSI` chưa đăng ký trả `unsupported`; số trần luôn là stock và chỉ lộ sự nhập nhằng qua `matched_index`.
- [feat] Data manager ánh xạ provider symbol theo ma trận hỗ trợ SH/SZ/CSI: CSI chỉ AkShare hỗ trợ (`csi{code}`), Tencent/TickFlow/Yahoo trả symbol rỗng và ghi provider-run `unsupported`, không kích hoạt ngắt mạch sức khoẻ chỉ số.
- [improve] `_derive_canonical_id` ở tầng lưu trữ thống nhất suy ra theo parser (mã trần=stock, chỉ số tường minh=index), và thêm sửa chữa theo lô idempotent cho các bucket canonical sai lẫn lộn của mã trần lịch sử (`000001`/`000016`/`000688`/`930955`…), dòng chỉ số tường minh và dòng stock đúng không bị ảnh hưởng, khi registry rỗng thì việc sửa là no-op.
- [improve] Web loader giải nén đầy đủ payload dùng chung có chứa index, nhưng lọc `assetType=index` trước khi trả cho các phía dùng autocomplete/popular/group, hành vi cổ phiếu và ETF giữ nguyên.
- [test] Bổ sung các mốc hồi quy TDD cho generator, loader, parser, định tuyến provider, sửa chữa lưu trữ và ngưỡng Web.
- [fix] Review PR #2267 hội tụ định danh tường minh CSI: tách prefix `csi` (canonical) và suffix `.CSI` (alias tường minh) trong các bộ chuẩn hoá parser/build/runtime, `csiNNNNNN`/`NNNNNN.CSI` tường minh chưa đăng ký đều trả `unsupported` (không còn rơi vào cổ phiếu Mỹ hay đoán SH/SZ), và ngăn `csi000300` chưa đăng ký bị coi tương đương alias `000300.CSI` đã đăng ký; `_derive_canonical_id` của tầng lưu trữ trả NULL cho đầu vào unsupported, tránh lọt vào bucket canonical được lưu.
- [fix] Kiểm tra nghiêm ngặt tính duy nhất của alias và popularity số nguyên ở cả ba tầng seed, build entry và runtime candidate: alias tương đương NFKC/casefold xung đột giữa các mục bị từ chối (không ghi đè âm thầm), popularity không phải số nguyên không âm (số thập phân/boolean/số âm/chuỗi) đều bị từ chối, số nguyên `100` vẫn hợp lệ.
- [fix] Hội tụ sự phân tách của định danh tường minh CSI đã đăng ký trong resolver, key khử trùng tác vụ và ứng viên lịch sử: `csi930955`/`930955.CSI`/`CSI930955` thống nhất phân giải về parser canonical `csi930955`, `csi930956`/`930956.CSI` chưa đăng ký giữ ngữ nghĩa hạ cấp sẵn có; `is_code_like()`, ranh giới đầu vào REST/watchlist và việc truyền xuyên Pipeline đầy đủ không đổi.
- [fix] Ngăn ứng viên chỉ số không bundled cập nhật tuỳ ý (kể cả tập con `static` legacy) ghi đè baseline bundled bằng tập con active-index khi remote thiếu/hỏng: mọi ứng viên không bundled phải là siêu tập hợp lệ của tập canonical active-index bundled, nếu không thì quay về bundled và ghi WARNING.
- [feat] Bản desktop thêm lối vào cập nhật toàn cục ở góc trên bên phải, dùng chung trạng thái cập nhật với trang Cài đặt; WebUI trên trình duyệt thường không hiển thị, và không kích hoạt lặp kiểm tra nền khi mount.
- [fix] Lối vào cập nhật ở góc trên bên phải bản desktop dùng chung trạng thái đang kiểm tra với trang Cài đặt, tránh khi một bên đang kiểm tra thì bên kia vẫn có thể kích hoạt lặp kiểm tra GitHub Releases; đường kiểm tra thủ công của main process đồng bộ thêm chống trùng in-flight.
- [feat] Tự động gợi ý và tìm kiếm trên Web cho phép chỉ số đã đăng ký (tên tiếng Trung đăng ký/tiền tố `sh`/`sz`/`csi`/dạng tường minh `.CSI` đều tìm và gửi được), ứng viên phổ biến vẫn chỉ là cổ phiếu; API `/analyze` dựng `AnalysisTarget` có cấu trúc cho đầu vào chỉ số tường minh (INDEX khử trùng bằng `canonical_id`, không gộp với cổ phiếu cùng mã, alias CSI được hội tụ), CSI chưa đăng ký với request đơn trả 4xx rõ ràng, batch bất đồng bộ thì chỉ mục tiêu đó vào danh sách `rejected` của response; target chỉ số đi qua hàng đợi tác vụ xuyên tới `process_single_stock` của Pipeline, `DecisionSignal` lưu DB với `market_override="cn"` và có test nhánh thật.
- [fix] `/analyze` giới hạn tối đa 50 theo số token gốc không rỗng sau strip trước khi phân tích, token rejected/duplicate cũng được tính, ngăn dùng token bị từ chối hoặc trùng để vượt giới hạn batch; dùng duy nhất `is_single = len(stock_codes) == 1 and not rejected_entries` để điều khiển thống nhất metadata, 409 và 202 tác vụ đơn, batch trộn duplicate+rejected không còn trả nhầm 409 legacy (duplicate đơn vẫn 409, rejected một phần vẫn 202, rejected toàn bộ vẫn 400).
- [feat] Meta báo cáo bổ sung `asset_type` tuỳ chọn (`stock`/`index`), do backend sinh kiểu chuẩn từ canonical code qua `parse_analysis_target`; báo cáo chỉ số ẩn thao tác danh mục theo dõi chỉ dành cho stock ở trang báo cáo Web và lối vào danh mục theo dõi của Chat, cổ phiếu trần cùng mã (như `000016`) giữ hành vi cổ phiếu, market review và client cũ có thể bỏ trống.
- [fix] Phân tích batch trên Web tính cả ba loại accepted/duplicates/rejected vào số xác nhận, chunk đầy đủ có rejected tiếp tục gửi chunk tiếp theo thay vì báo nhầm incomplete, cuối cùng hiển thị bằng warning số lượng bị từ chối và lý do từ chối đầu tiên (văn bản Trung-Anh).
- [fix] Lọc/xoá/đếm lịch sử và stock-bar cô lập chỉ số đã đăng ký theo định danh parser canonical: các dạng tường minh như `sh000016`/`SH000016`/`000016.SH` truy cập lẫn nhau được (lowercase canonical + uppercase legacy canonical + alias tường minh), nhưng không bao giờ trúng cổ phiếu trần cùng mã, truy vấn mã trần cũng không trúng bản ghi chỉ số; nhiều bản ghi cũ dạng tường minh của cùng một chỉ số được gộp thành một dòng ở `/history/stocks` và đếm mọi dạng, xoá khi không có bản ghi vẫn trả `deleted=0`. SH/SZ/CSI dùng chung một nhánh parser, hành vi alias cổ phiếu, cổ phiếu Hồng Kông và thị trường nước ngoài không đổi. `stock_code` của API trong danh sách lịch sử, chi tiết lịch sử và stock-bar cho chỉ số đã đăng ký (kể cả bản ghi đã lưu dạng uppercase/alias tường minh cũ, như `SZ399300`, `000300.CSI`) đều xuất parser canonical (`sh000300`/`csi930955`).
- [improve] Danh sách tác vụ/sự kiện SSE, mục danh sách lịch sử và mục stock-bar thêm `asset_type` tuỳ chọn (`stock`/`index`): phía tác vụ truyền xuyên từ `analysis_target` đã gửi (không đoán lại), phía lịch sử và stock-bar sinh từ `record.code` đã lưu qua `parse_analysis_target`; client cũ và market review có thể bỏ trống, trường thêm tuỳ chọn không phá contract sẵn có.
- [fix] Trang chủ Web và không gian làm việc danh mục theo dõi chuyển sang key định danh nhận biết loại tài sản: ưu tiên `assetType` của tác vụ/báo cáo/lịch sử, và code đã được backend đảm bảo là parser canonical thì chỉ **gộp hoa thường** (`SH000016`→`sh000016`), cấm dùng regex tiền tố/hậu tố để đoán canonical nữa (nếu không `000300.CSI` sẽ bị đoán nhầm thành `csi000300`, `sz399300` bị coi nhầm là canonical độc lập, vi phạm nguồn sự thật nhận dạng duy nhất của registry); chỉ khi chuỗi gốc watchlist thiếu kiểu mới dùng khớp chính xác canonical/display/alias tường minh của các dòng `assetType=index` trong `stocks.index.json` đã nạp (không normalize trước, không đoán bằng regex tiền tố; vô hiệu phân tích batch trong lúc nạp, nạp thất bại hoặc request quá 10 giây thì fail-open theo ngữ nghĩa cổ phiếu sẵn có); chọn dòng, active task và tự chọn khi hoàn thành được chia bucket theo loại tài sản, trạng thái dòng chỉ số `sh000016` và dòng cổ phiếu `000016` độc lập, sau khi hoàn thành tự chọn đúng báo cáo chỉ số canonical.
- [fix] Khôi phục tin nhắn, gửi và hỏi tiếp báo cáo của Chat đối với chỉ số SH/SZ/CSI tường minh đã đăng ký thống nhất nhận dạng theo canonical của registry và phủ cả LiteLLM mặc định và Codex: mọi backend Chat nạp registry ở khung đầu, trong lúc nạp hoãn khôi phục URL/lịch sử và vô hiệu gửi, sau khi settle `sh000016`/`sz399001`/`000016.SH`/`930955.CSI`/`csi930955` chỉ sinh một lowercase canonical; `resolve_stock_scope` ở backend, guard công cụ và cache key dùng lại định danh `INDEX` của parser, giữ chỉ số và cổ phiếu trần cùng mã cô lập; khi chưa đăng ký, registry rỗng hoặc nạp thất bại thì duy trì fail-open cổ phiếu sẵn có, tuyệt đối không đoán chỉ số theo tiền tố.
- [fix] Khôi phục lưu trữ kết quả lọc cổ phiếu: trang lọc cổ phiếu thêm khối lịch sử, giữ run_id sau khi tác vụ hoàn thành, làm mới trang có thể khôi phục kết quả lọc lần trước từ API lịch sử (trước đây làm mới là mất kết quả).
- [fix] Runtime scheduler của Web/API dùng tiến trình độc lập đa nền tảng để chạy phân tích, và dọn cây tiến trình sau hard timeout mặc định 45 phút hoặc khi dịch vụ dừng; sau khi dừng trả về thì không phân phối tác vụ tự động mới, tránh một lần treo chặn các lượt lập lịch sau.
- [improve] Độ sâu tìm kiếm Tavily chỉnh từ `advanced` thành `basic`, giảm tiêu hao credit tìm kiếm (#2314).
- [fix] Dependency axios của Web nâng lên `^1.18.0`, bản desktop cố định js-yaml ở `4.3.1` qua override, đưa vào cập nhật bảo mật dependency (#2256, #2254).

## [3.31.0] - 2026-08-23

### Điểm nổi bật

- feat: Gọi công cụ của Agent thêm contract timeout cấu hình theo nhóm và theo từng công cụ, đồng thời bổ sung chống thử lại, huỷ phối hợp, ngân sách đồng thời và tính nhất quán khi hot reload.
- feat: Phân giải tên cổ phiếu, ghi kép `canonical_id` và định tuyến đa nguồn dữ liệu cho chỉ số cổ phiếu A (Trung Quốc) cùng hoàn thiện chuỗi định danh cổ phiếu và hạ cấp báo giá.
- improve: Khi tìm kiếm tin tức rỗng, báo cáo công bố trung thực ranh giới bằng chứng, Anspire mặc định phủ khu vực toàn cầu, instance SearXNG công khai chuyển sang bật tường minh.
- fix: Hội tụ thêm việc khôi phục tác vụ định kỳ, phản hồi thất bại khi không có báo cáo, gửi thông báo và lịch sử/thông tin chẩn đoán của tổng kết thị trường, giảm thất bại âm thầm và hiển thị gây hiểu nhầm.
- security: Bản desktop nâng cấp `builder-util-runtime`, sửa rủi ro lộ thông tin header chứng thực khi chuyển hướng liên quan đến CVE-2026-54673.
- docs: Thêm ví dụ cấu hình LiteLLM cho xAI Grok, hướng dẫn tích hợp Grok Bot và Skill dùng lại được.

### Chi tiết thay đổi

- [fix] Danh sách và chi tiết lịch sử tổng kết thị trường thống nhất hiển thị tóm tắt ngắn đã lưu; bản ghi cũ thiếu tóm tắt thì sinh đoạn trích văn bản thuần không có marker nội bộ từ Markdown đầy đủ.
- [fix] Tổng kết thị trường ghi chẩn đoán theo backend sinh và model thực sự thực thi, tránh Codex CLI hoặc fallback bị hiển thị nhầm thành model đã cấu hình.
- [fix] Khi đã cấu hình Webhook DingTalk thì không còn báo nhầm "chưa cấu hình kênh thông báo"; DingTalk Stream vẫn chỉ dùng cho tương tác, không làm kênh thông báo tĩnh định kỳ.
- [fix] WebUI/API/Desktop sau khi khởi động lại bằng `--serve-only` sẽ khôi phục tác vụ định kỳ đã bật, đồng thời vẫn không chạy phân tích ngay khi khởi động; ví dụ định tuyến thông báo bổ sung kênh Webhook DingTalk.
- [improve] Liên kết đăng ký và giới thiệu AIHubMix thống nhất dùng inferera.com, cải thiện trải nghiệm kết nối trực tiếp từ mạng Trung Quốc đại lục.
- [fix] Chế độ thông báo từng mã khi chưa cấu hình kênh thông báo vẫn lưu báo cáo từng mã cục bộ xuống đĩa; khi CLI khởi động phân tích mà không tạo được báo cáo do danh sách cổ phiếu rỗng, toàn bộ kết quả từng mã thất bại hoặc lưu báo cáo cục bộ thất bại, sẽ trả về thất bại tường minh và ghi lại lý do.
- [fix] Ở chế độ thông báo gộp, kể cả khi lưu báo cáo tổng hợp từng mã xuống đĩa thất bại, vẫn gửi trước thông báo gộp đã có; khi chỉ bật tổng kết thị trường nhưng cuối cùng không tạo được nội dung tổng kết nào, tác vụ phân tích sẽ trả về thất bại tường minh.
- [fix] Giá trị mặc định của việc phát hiện instance SearXNG công khai đổi từ bật sang tắt: instance công khai phổ biến tình trạng giới hạn tần suất, ngừng hoạt động hoặc không trả JSON, mặc định bật khiến người dùng chưa cấu hình key tìm kiếm mỗi lần phân tích tốn thêm 30~60 giây mà mảng tin tức cuối cùng vẫn rỗng. Giá trị mặc định lúc chạy, mẫu cấu hình, tài liệu Trung-Anh và chẩn đoán workflow được chỉnh đồng bộ; hành vi của người dùng đặt tường minh true không đổi.
- [improve] Khi tìm kiếm tin tức không được thực hiện hoặc không có kết quả, báo cáo ghi chú trung thực rằng kết luận chưa đưa bằng chứng tin tức vào: không có kết quả và "chưa cấu hình kênh tìm kiếm" dùng văn bản độc lập riêng, phủ các nhánh chi tiết và tóm tắt của báo cáo ngày / dashboard / brief / từng mã / WeChat Work và render template, báo cáo lịch sử và xuất chia sẻ, API chi tiết báo cáo và trang chi tiết báo cáo Web, và bản địa hoá riêng theo `zh` / `en` / `ko`. Trước đây trong tình huống này chương tin tức biến mất luôn, người đọc không phân biệt được "thực sự không có tin" và "tìm kiếm thất bại âm thầm". Việc công bố dựa trên bằng chứng tin tức mà lượt phân tích này thực sự nhận được, gồm ba nguồn: tìm kiếm realtime, tâm lý mạng xã hội và kho tin cục bộ đã lưu; số kết quả tìm kiếm chỉ dùng để giải thích lý do khi thực sự không có bằng chứng (chưa cấu hình kênh / tìm kiếm không có kết quả), tránh báo nhầm phân tích đã dùng bằng chứng cục bộ hoặc mạng xã hội thành "chưa đưa bằng chứng tin tức vào". Số kết quả ở chế độ Agent lấy từ kết quả công cụ tìm kiếm mà Agent thực sự dùng, chứ không phải các truy vấn bổ sung sau khi phân tích kết thúc để lưu tin tình báo.

- [feat] Gọi công cụ của Agent hỗ trợ cấu hình timeout mặc định theo nhóm (data/search/analysis/action/market), và cho phép từng công cụ khai báo `timeout_seconds`; timeout hiệu lực được phân giải theo ưu tiên first-wins (`tool_call_timeout_seconds` per-run tường minh > `timeout_seconds` tường minh của công cụ > mặc định theo nhóm > không giới hạn), ngân sách wall-clock còn lại chỉ làm cap bên ngoài không vượt được, khi timeout trả lỗi có cấu trúc `{"timeout": true}` (đánh dấu `retriable: false` và ghi vào `non_retriable_tool_results` để chống thử lại thực thi lặp) để Agent tiếp tục chạy thay vì ngắt vòng lặp (fixes #1890).
- [fix] Registry công cụ Agent (`src/agent/factory.get_tool_registry`) chuyển từ cache cấp module sang vô hiệu hoá theo so sánh "giá trị của ánh xạ timeout theo nhóm", tránh bug thật do CPython tái sử dụng địa chỉ sau khi thu hồi đối tượng (`id(config)` giống nhau) khiến `Config` sau khi reload cấu hình bị coi nhầm là không đổi và tiếp tục dùng timeout hết hạn; thêm whitelist kiểu `_coerce_config_timeout`, để khi bên gọi truyền `MagicMock` / stub thiếu thuộc tính / chuỗi bẩn (như `float(MagicMock())` âm thầm ra 1.0) thì hạ cấp thành "không giới hạn theo nhóm" thay vì crash hoặc áp timeout 1 giây; `build_agent_executor(config)` / `build_agent_chat_executor(config)` nay truyền `config` của bên gọi xuống `get_tool_registry(config)` (không còn gọi không tham số làm đóng băng registry dựng lần đầu); `main._reload_runtime_config` và `SystemConfigService._reload_runtime_singletons` (cùng đường `update()`→`reload_now`) gọi `reset_tool_registry()` để buộc dựng lại khi hot reload cấu hình; test hồi quy bổ sung ba kịch bản "registry dựng lại sau khi truyền config mới", "timeout mới phải có hiệu lực sau reload" và "builder truyền xuyên config" (review follow-up của #1890, đóng vòng OR-COM-dd1e8fa7 / OR-COM-bff42110)
- [fix] Đóng vòng review timeout công cụ Agent (4 blocker của fixes #1890): phân giải timeout chuyển từ contract min sang first-wins (`tool_call_timeout_seconds` per-run tường minh > `ToolDefinition.timeout_seconds` của công cụ > mặc định theo nhóm > không giới hạn, ngân sách wall-clock còn lại chỉ làm cap bên ngoài không vượt được; đường research không còn truyền `tool_call_timeout_seconds` để khỏi ghi đè giới hạn theo nhóm); kết quả timeout đánh dấu `retriable: false` và ghi vào `non_retriable_tool_results` để chặn LLM thử lại cùng lời gọi, và khi timeout xảy ra thì kích hoạt tín hiệu huỷ phối hợp cho handler vẫn đang chạy nền (`is_tool_cancellation_requested()` và checkpoint `check_tool_execution()` sẵn có đều phản hồi, handler không bao giờ polling thì hành vi không đổi), làm biện pháp giảm thiểu "huỷ phối hợp trong handler" theo yêu cầu review, tránh thực thi lặp và tác dụng phụ do luồng Python không thể force-stop; `_coerce_config_timeout` hạ cấp `inf`/`nan`/số âm thành "không giới hạn", triệt tiêu việc `future.result(timeout=inf)` gây `OverflowError`; `get_tool_registry` / `reset_tool_registry` thêm khoá kiểm tra kép `threading.Lock`, và sau khi dựng lại trả registry cục bộ của lần dựng này (chứ không phải cache toàn cục), loại bỏ race condition dựng lại đồng thời và nhiễu timeout giữa các lời gọi; decorator `@tool` gộp `ToolPolicy.timeout_seconds` vào nguồn duy nhất `ToolDefinition`; thống nhất wrapper timeout công cụ đơn/song song (một executor duy nhất + vòng wait điều khiển bởi deadline, loại bỏ executor lồng nhau và nhân đôi luồng ở đường song song, duration chính xác tới giá trị timeout riêng của từng công cụ), và thêm hồi quy song song trộn công cụ nhanh và chậm; đồng bộ tài liệu biến môi trường timeout trong `docs/full-guide_EN.md`; test phủ first-wins, non-retriable, nối dây huỷ phối hợp, kiểm tra finite, an toàn luồng của cache và song song trộn nhanh chậm.
- [fix] Theo rà soát review mới nhất hội tụ 3 vấn đề tính đúng đắn (OR-COM-7f3d3f5b / 3d6b61f8 / a1e8b0c2): `BaseAgent._filtered_registry()` mang theo ánh xạ timeout theo nhóm của registry nguồn (tập con công cụ vẫn áp giới hạn trên theo nhóm, không còn vượt qua timeout theo nhóm của #1890); khi batch song song >5, timeout per-tool của lời gọi đang xếp hàng được tính từ lúc worker thực sự bắt đầu (không còn đốt ngân sách ngay khi gửi gây timeout giả cho lời gọi chưa khởi động); đường nhanh cache hit của `get_tool_registry()` đọc cặp nhất quán trong khoá (loại bỏ race với `reset_tool_registry()` trả `None` hoặc registry không khớp). Thêm test hồi quy tương ứng.
- [feat] Tái cấu trúc tăng cường engine phân giải tên cổ phiếu: thêm API công khai `resolver_name_to_code_list()`, trả danh sách ứng viên `Stock` sắp xếp theo thị trường (cổ phiếu A (Trung Quốc)→cổ phiếu Hồng Kông→cổ phiếu Mỹ) (tối đa 5), thêm `US_stock_code_match()` để khớp ticker cổ phiếu Mỹ (1~5 chữ cái và chỉ giới hạn mã đã có trong kho cục bộ, tránh từ tiếng Anh như hello/open bị nhận nhầm là cổ phiếu); toàn bộ dữ liệu cổ phiếu A (Trung Quốc) của AkShare được gộp vào `stockDB` toàn cục qua `extend_AkShare()` idempotent (cache 30 phút + lùi 5 phút khi thất bại + Future single-flight: hết TTL thì stale-while-revalidate không chờ, cận trên thời gian chờ khi khởi động nguội suy ra từ timeout lấy dữ liệu (việc lấy được giới hạn 25s qua tiến trình con), worker giải phóng và đánh thức các bên chờ trước rồi mới log/ghi đĩa (finally bắt BaseException), lấy thành công thì ghi xuống `data/cache` để dùng lại qua các lần khởi động, đầu vào không phải tiếng Trung bỏ qua mở rộng qua mạng), chiến lược khớp nâng cấp thành "chính xác→chuỗi con (≥2 chữ Hán)→chuỗi con pinyin (≥5 chữ cái)→mờ difflib (0.8, sai một chữ dự phòng 0.7)"; `resolve_name_to_code()` giữ ngữ nghĩa ưu tiên cục bộ sẵn có (khớp chính xác cục bộ thì không dùng mạng, contract offline độ trễ thấp của bên gọi không đổi), năng lực ứng viên đa thị trường do `resolver_name_to_code_list()` cung cấp độc lập; toàn chuỗi phân giải an toàn luồng (đọc ghi `stockDB` có khoá, index tên/pinyin tự vô hiệu khi kho thay đổi), thêm 40 unit test phủ các kịch bản chính xác/sắp xếp đa thị trường/chuỗi con/pinyin/mờ/mở rộng idempotent/lùi khi thất bại/nhiều ứng viên.
- [improve] Bảng `StockDaily` thêm cột `canonical_id` cho phép null và hỗ trợ ghi kép (Expand-Contract PR2, issue #2207): migration tự phục hồi thêm cột idempotent + index thường `ix_stock_daily_canonical_id`, các dòng sẵn có và khi `save_daily_data` không truyền tham số tường minh đều suy ra theo kiểu index-aware (mã chỉ số trần trúng registry thì thống nhất về `canonical_id` của chỉ số, tránh cùng một chỉ số bị tách vào các bucket khác nhau theo dạng đầu vào — ví dụ `000300` trần và `sh000300` tường minh nay đều hội tụ về `sh000300`, thay vì mã trần bị suy ra thành `sz000300`), suy ra thất bại thì ghi NULL để hạ cấp; đường đọc vẫn dùng cột `code`, ràng buộc duy nhất `(code, date)` giữ nguyên. Ghi nhận tường minh việc lệch contract: mô tả định dạng dấu chấm của canonical_id (`000016.SH`) trong PRD Glossary/FR-1/DD-3 và kiến trúc AD-1/AD-7 đã bị thay bằng định dạng tiền tố (`sh000016`) của code đã merge ở Phase 1, thay đổi này theo code, việc sửa đồng bộ tài liệu PRD/kiến trúc để lại cho PR sau hội tụ thống nhất.
- [feat] 5 chỉ số cổ phiếu A (Trung Quốc) Thượng Hải - Thâm Quyến mà registry hiện nhận diện được định tuyến theo định danh canonical khi đầu vào có thị trường tường minh: tên ưu tiên dùng registry và dự phòng bằng Tencent, AkShare, TickFlow, nến ngày cố định dùng chuỗi hạ cấp đa nguồn Tencent, AkShare, TickFlow, yfinance, không đọc cấu hình `*_PRIORITY` của nến ngày cổ phiếu A (Trung Quốc) thông thường; mã trần vẫn xử lý như cổ phiếu, và cô lập cache tên của cổ phiếu cùng mã.
- [fix] Tìm kiếm Anspire mặc định chuyển sang chế độ khu vực toàn cầu (`region_mode=2`), để tìm kiếm tin tức cổ phiếu nước ngoài phủ được thông tin ngoài Trung Quốc.
- [fix] Bản desktop nâng `builder-util-runtime` lên 9.7.0, sửa rủi ro lộ thông tin header chứng thực khi chuyển hướng HTTP liên quan đến CVE-2026-54673.
- [docs] Thêm ví dụ cấu hình LiteLLM cho xAI Grok, hướng dẫn tích hợp Grok Bot và Skill phân tích bất đồng bộ, làm rõ ranh giới hai kiểu tích hợp: model phân tích và AI teammate.
- [test] Cố định fixture thời gian cho cổ tức TTM của yfinance và tên file báo cáo từng mã, loại bỏ dao động CI do xung đột mốc thời gian qua ngày và sau khi merge.

## [3.30.0] - 2026-08-09

### Điểm nổi bật

- feat: Kênh LLM thêm API Surface tường minh Chat Completions / Responses, thống nhất định tuyến giao thức cho kiểm tra kết nối, phân tích, lọc cổ phiếu, nhận diện hình ảnh và chẩn đoán trạng thái.
- feat: Agent Chat lưu lựa chọn Skill theo từng phiên, khôi phục được sau khi làm mới hoặc chuyển phiên, và giữ đầy đủ ba trạng thái: bỏ trống, danh sách rỗng tường minh và lựa chọn không rỗng.
- feat: Bản desktop Electron khôi phục ảnh chia sẻ cho báo cáo lịch sử, tổng kết thị trường và báo cáo đầy đủ; khi chưa cấu hình thương hiệu tuỳ chỉnh, thống nhất dùng mã QR đi kèm gói cài và văn bản tài khoản mặc định "小红书@霸天土小豆".
- feat: Thêm contract phân giải mục tiêu phân tích đơn lẻ, siết chặt ranh giới chuẩn hoá của hậu tố sàn giao dịch, alias chỉ số và mã cổ phiếu Mỹ.
- fix: Sửa các vấn đề ổn định người dùng thấy được như cuộn sidebar trên mobile, trạng thái chi tiết danh mục theo dõi, chia mảnh tiêu đề thông báo dài và tên miền quốc tế Lark.
- improve: CI backend chia thành ba runner chạy song song theo file test, và siết chặt phạm vi cổng cho tài sản dùng chung của Web và contract liên tầng.

### Tính năng mới

- Kênh LLM hỗ trợ chọn tường minh API Surface Chat Completions hoặc Responses, tương thích model chỉ hỗ trợ Responses, và để kiểm tra kết nối, phân tích chính, lọc cổ phiếu, nhận diện hình ảnh và chẩn đoán trạng thái dùng lại contract định tuyến thống nhất.
- Agent Chat lưu lựa chọn Skill theo từng phiên, khôi phục sau khi làm mới hoặc chuyển phiên; phiên lịch sử tiếp tục giữ mặc định lúc chạy, request Skill không hợp lệ không xoá nhầm lựa chọn đã có.
- Bản desktop Electron dùng lại Chromium đi kèm gói cài, tạo ảnh chia sẻ PNG cho báo cáo từng mã lịch sử, tổng kết thị trường và báo cáo đầy đủ; Web và desktop thống nhất dùng mã QR Xiaohongshu phân phối kèm gói.
- `STOCK_LIST` thêm contract phân giải từng mục `parse_analysis_target()`, và lộ ra ngoài registry chỉ số có thể inject cùng kiểu kết quả phân giải.

### Cải tiến

- Tối ưu panel tác vụ ở sidebar trang chủ và không gian làm việc danh mục theo dõi, hỗ trợ thu gọn tóm tắt tác vụ, mở thẳng chi tiết mới nhất từ danh mục theo dõi, và thu gọn thao tác phần đầu để giải phóng không gian cho danh sách.
- CI backend tách thành ba runner chạy song song theo file test đầy đủ, kết quả được tổng hợp bởi `backend-gate` thống nhất; tiếp tục giữ ngữ nghĩa test offline ổn định và giảm rủi ro race condition trạng thái toàn cục.

### Sửa lỗi

- Cố định định dạng văn bản tài khoản bên dưới mã QR Xiaohongshu trong ảnh chia sẻ là "小红书@昵称" (Xiaohongshu@biệt danh), khi chưa cấu hình biệt danh tuỳ chỉnh thì mặc định hiển thị "小红书@霸天土小豆"; không còn render ID số, cấu hình ID lịch sử không làm thay đổi template ảnh chia sẻ.
- Sửa lỗi danh sách lịch sử, danh mục theo dõi và hôm nay trên mobile ở trang chủ không cuộn dọc bằng cảm ứng ổn định, đồng thời giữ hành vi cắt thẻ trên desktop.
- Thông báo dài có tiêu đề Markdown cấp một được chia mảnh đúng theo ranh giới tiêu đề tương ứng, tránh đệ quy sai làm cạn ngân sách độ dài và ngắt việc gửi.
- Hội tụ ngữ nghĩa chi tiết danh mục theo dõi và trạng thái hôm nay: trong lúc làm mới và truy vấn không còn mở báo cáo hết hạn, khi thất bại không đánh dấu nhầm lịch sử cũ là phân tích hôm nay, và giới hạn đồng thời fallback theo từng mã cùng huỷ batch đã mất hiệu lực.
- Hội tụ contract giao thức, provider, route alias và wire-model của kênh Responses, từ chối giao thức không khớp, alias cùng tên dùng lẫn Surface và cấu hình lịch sử không hợp lệ.
- Bot tương tác Feishu khi `FEISHU_DOMAIN=lark` cho kết nối dài Stream và trả lời tin nhắn thống nhất dùng tên miền API của bản quốc tế Lark, tránh kết nối tới tên miền nội địa rồi trả về `Incorrect domain name`.
- Đầu vào không hợp lệ gồm hậu tố sàn giao dịch tường minh, alias hỗn hợp dị dạng, dotted-prefix và hậu tố bán tường minh của thị trường nước ngoài không còn bị âm thầm viết lại hoặc hạ cấp sang thị trường sai.
- Tiền tố `us` vẫn không phân biệt hoa thường, nhưng ticker base phải thoả dạng mã cổ phiếu Mỹ chuẩn viết hoa; đầu vào chữ thường, dấu câu hoặc số không hợp lệ trả thẳng `unsupported`.
- Mã cổ phiếu Mỹ chuẩn có hậu tố `.US` không còn bị tách sai do hai ký tự đầu trùng tiền tố `sh`, `hk`, `bj` hoặc `us`.

### Kiểm thử

- Thay đổi không thuộc Web mặc định chạy cổng backend đầy đủ; bổ sung test hồi quy cho ngữ nghĩa lọc của thay đổi thuần Web, tài sản public dùng chung, template kênh và trợ giúp cài đặt, build Docker tiếp tục lọc theo đầu vào thực tế.

### Tài liệu

- FAQ bổ sung các bước tạm thời cho phép gói cài tin cậy khi ứng dụng desktop macOS bị Gatekeeper quarantine chặn khởi động.

## [3.29.0] - 2026-08-02

### Điểm nổi bật

- feat: Chính thức đưa lõi lọc cổ phiếu và chiến lược được hiện thực tham khảo AlphaSift vào DSA, thêm lịch sử chạy lọc cổ phiếu, lịch sử nguồn dữ liệu và chuỗi phân tích sâu ứng viên.
- feat: Thêm thẻ quyết định từng mã 1080px và ảnh chia sẻ tổng kết thị trường mật độ cao, hỗ trợ chia sẻ native trên Web và dự phòng tải xuống.
- feat: Thêm tính toán Skill Opinion Outcome, thống kê hiệu suất và trọng số runtime có giới hạn dựa trên mẫu thật.
- improve: Tối ưu việc dùng lại snapshot lọc cổ phiếu, nạp chủ đề nóng theo nhu cầu, đồng thời đa nguồn và luân chuyển ứng viên, rút ngắn thời gian chờ của luồng dài và tăng tính đa dạng của kết quả.
- fix: Gia cố việc tắt xác thực, che thông tin chứng thực ngắn trong chẩn đoán, thu thập bằng chứng khi CI timeout và chuỗi khởi động gói frozen của bản desktop.
- fix: Sửa các vấn đề ổn định như tỷ lệ khối lượng của Longbridge, phân tích cửa sổ mã cổ phiếu, xếp hạng lại sau lọc cổ phiếu và tương tác ảnh chia sẻ.

### Tính năng mới

- SkillAggregator dựa trên các bucket Skill Outcome thật thoả độc lập ngưỡng 30 mẫu evaluated, dùng co rút prior Beta, phạt unable và gia trọng bằng chứng đa chu kỳ để sinh trọng số runtime có giới hạn; khi thiếu, ít mẫu hoặc thống kê bất thường thì giữ trung tính.
- Kết quả lọc cổ phiếu được lưu vào DB của DSA theo `run_id`, thêm API lịch sử chạy và lịch sử nguồn dữ liệu, tích hợp ngữ cảnh sự kiện công bố thông tin và cache tìm kiếm của nó, và hỗ trợ chuyển ứng viên cùng skill được ánh xạ từ chiến lược lọc sang phân tích sâu từng mã.
- Thêm thống kê hiệu suất Skill Opinion chỉ đọc, tổng hợp độc lập theo skill, horizon và outcome engine version; khi ít hơn 30 mẫu evaluated chỉ trả số đếm quan sát, không xuất chỉ số hiệu suất hay điều chỉnh trọng số runtime.
- Thêm service lõi tính toán và lưu `skill_opinion_outcomes` theo signal riêng của từng SkillAgent, engine có phiên bản và cửa sổ nến ngày cùng nguồn đã lưu cục bộ.

### Cải tiến

- Sau khi chọn chủ đề nóng, hiển thị trước tóm tắt và cổ phiếu cốt lõi đã có trong bảng xếp hạng, rồi bổ sung chi tiết đầy đủ ở nền, và siết giới hạn chờ mỗi lần của nguồn chủ đề nóng xuống 8 giây.
- Cổ phiếu thành phần của chủ đề nóng lấy song song dữ liệu Eastmoney và Tonghuashun, gộp theo mức ưu tiên nguồn dữ liệu cố định; lời gọi nhà cung cấp thật thêm giới hạn tần suất, timeout có thể dừng, slot đồng thời và thu hồi worker, chi tiết chủ đề có thể dùng lại dịch vụ tìm kiếm gốc của DSA theo nhu cầu để bổ sung tin gần đây an toàn và có liên kết.
- Lược bớt mô tả trùng lặp trên trang lọc cổ phiếu, thu gọn định danh tác vụ, thống kê snapshot và chẩn đoán xếp hạng vào chi tiết lượt chạy.
- Chính thức đưa lõi lọc cổ phiếu và chiến lược được hiện thực tham khảo AlphaSift vào DSA, thống nhất dùng `ScreeningService`, `SCREENING_ENABLED` và `/api/v1/screening`, và giữ ghi nhận nguồn Apache-2.0 cùng ghi chép phiên bản nguồn.
- Lọc cổ phiếu trên Web dùng seed ẩn danh của trình duyệt và ID lượt chạy để sinh tổ hợp ứng viên cho mỗi lượt từ nhóm điểm gần nhau có giới hạn sau chấm điểm cuối; chấm điểm cục bộ phủ toàn bộ danh sách rút gọn, phân tích từ xa tiếp tục tuân thủ giới hạn số lượng, lọc cứng, phủ quyết rủi ro và điểm số giữ nguyên.
- Làm mới bảng xếp hạng chủ đề nóng và luồng dài lọc cổ phiếu bỏ chờ tuần tự hai chiều, chi tiết chủ đề nóng đổi sang nạp theo nhu cầu sau khi chọn; lọc cổ phiếu mặc định dùng lại snapshot toàn thị trường thành công trong vòng 5 phút và có cùng mức ưu tiên nguồn dữ liệu, và hiển thị các giai đoạn snapshot, ngữ cảnh ứng viên, xếp hạng lại bằng LLM, chấm điểm cuối và tăng cường sự kiện tin tức.
- Báo cáo hình ảnh chuyển sang thẻ quyết định từng mã 1080px độc lập và thẻ tổng kết thị trường mật độ cao, ưu tiên điền dữ liệu chính xác từ payload có cấu trúc và giữ dự phòng Markdown; tài khoản và mã QR Xiaohongshu hỗ trợ tắt hoặc thay thế, Web hỗ trợ chia sẻ native và dự phòng tải xuống.

### Sửa lỗi

- Ảnh chia sẻ trên Web sau khi tạo theo nhu cầu xong sẽ mở chia sẻ hệ thống đồng bộ qua lần nhấp thứ hai của người dùng, tránh lần tạo bất đồng bộ đầu tiên khiến chia sẻ native thoái hoá thành tải xuống.
- Ảnh chia sẻ trên Web đổi sang chỉ tạo theo nhu cầu sau khi người dùng nhấp "Chia sẻ", không còn tự động request khi nạp báo cáo.
- Gỡ nút "Xem mục cấu hình" đã lỗi thời trong thẻ lọc cổ phiếu ở Cài đặt cơ bản vốn vẫn chuyển tới "Nguồn dữ liệu", và đưa `SCREENING_ENABLED` cùng công tắc tính năng lọc cổ phiếu trên Web vào "Cài đặt cơ bản".
- Test offline của `scripts/ci_gate.sh` thêm timeout cho từng test và thu bằng chứng bằng faulthandler, đồng thời đồng bộ dependency CI của quy trình phát hành Docker, tránh treo không có traceback hoặc cổng phát hành thiếu `pytest-timeout`.
- Thanh chiến lược lọc cổ phiếu hiển thị ổn định danh sách chiến lược tiếng Trung đầy đủ, và giữ lối nhập ID chiến lược tuỳ chỉnh.
- Chi tiết chủ đề nóng lọc cổ phiếu thống nhất dùng văn bản nghiệp vụ tiếng Trung, không còn hiển thị tên lớp nội bộ, tên trường và lỗi gốc của nguồn dữ liệu.
- Khi làm mới bảng xếp hạng chủ đề nóng mà giữ chủ đề hiện tại thì đồng thời bỏ qua cache chi tiết để lấy lại chủ đề đó, tránh bảng xếp hạng mới vẫn đi kèm tuyến và cổ phiếu thành phần cũ.
- Luân chuyển phần đuôi lọc cổ phiếu lấy thứ tự đầu vào của analyzer làm chuẩn và giữ thứ tự của các ứng viên đồng điểm; tăng cường tin chủ đề nóng, owner của cache dùng chung, dung lượng đồng thời toàn cục và deadline tìm kiếm tin tức được hội tụ thống nhất.
- Ứng viên Outcome được lập lịch công bằng theo thời điểm thử lần trước, tránh các key thiếu liên tục mới thêm khiến outcome `pending` cũ vĩnh viễn không được thử lại.
- Khi model chính của lọc cổ phiếu trả nội dung rỗng, không phải JSON hoặc cấu trúc độ phủ thấp thì tiếp tục thử model dự phòng; khi tất cả thất bại thì hiển thị rõ trạng thái xếp hạng theo nhân tố tất định, và không coi `reasoning_content` là kết quả cuối.
- Tăng cường nến ngày cho lọc cổ phiếu chuyển sang inject fetcher DSA-first cấp request, nhiều analyzer phía sau xếp hạng lại từng bậc theo điểm mới nhất, trạng thái phân tích từ xa theo các ứng viên thực sự được gửi, tránh request chồng chéo làm rò wrapper hoặc viết lại ứng viên chưa gửi.
- Thống nhất ứng viên nến ngày cục bộ và phân giải cửa sổ cùng nguồn cho các mã cổ phiếu tương đương; mã sàn Thượng Hải - Thâm Quyến xung đột không còn hạ cấp khớp mã trần, backtest chỉ chấp nhận điểm bắt đầu được snapshot hoặc lịch giao dịch xác nhận.
- Khi tắt xác thực bắt buộc kiểm tra lại mật khẩu quản trị hiện tại, khi chạm rate limit trả 429, frontend chặn gửi và hiển thị gợi ý inline khi thiếu mật khẩu hiện tại (#1970).
- `stdout_preview` / `stderr_preview` của CLI cục bộ che thông tin chứng thực ngắn theo các contract độc lập cho biến môi trường, JSON, scalar YAML/log và URL, tránh API key, secret hoặc token lọt vào chẩn đoán (refs #1784).
- Gói frozen PyInstaller không còn khởi động thất bại khi bảo vệ import của NLTK 3.10 nhận nhầm thư viện chuẩn `_internal` tích hợp; script đóng gói Windows/macOS thống nhất tích hợp runtime hook tương thích.
- Ảnh chia sẻ gộp dữ liệu có cấu trúc lịch sử và Markdown theo từng trường, nhiều thị trường dùng lại payload đã lưu theo từng khu vực, ẩn chiều đèn thị trường không khả dụng và giữ phối màu; template Trung/Anh/Hàn theo ngôn ngữ báo cáo, khi chia sẻ native thất bại thì tự động dự phòng tải xuống.
- Báo cáo dạng file của Feishu dọn metadata thị trường ẩn trước khi ghi hoặc tải lên; runtime desktop mặc định ẩn nút chia sẻ Web không có renderer đi kèm gói.
- Quét command substitution của `redact_diagnostic_text()` không còn nuốt các trường chẩn đoán không nhạy cảm phía sau, và thống nhất hành vi che của `export FOO=$(...)` và `FOO=$(...)`.
- Tỷ lệ khối lượng của Longbridge chuyển sang gọi `history_candlesticks_by_offset` bằng adaptive keyword args, tương thích thứ tự tham số của SDK 0.2.74 và 4.x (fixes #2100).

## [3.28.0] - 2026-07-26

### Điểm nổi bật

- feat: Tổng hợp đa chiến lược Multi-Agent hỗ trợ deliberation phân tầng, mediator/self-review, revision projection và multi-round, đồng thời thống nhất contract hành động cuối và giải thích.
- feat: Trang khuyến nghị AI thêm hiệu suất lịch sử nhóm theo phong cách quyết định, mẫu specialist opinion có thể lưu và dùng cho đánh giá hậu nghiệm.
- feat: Thêm `--portfolio futu`, có thể nhập chỉ đọc vị thế cổ phiếu thường LONG của cổ phiếu A (Trung Quốc) Thượng Hải - Thâm Quyến, cổ phiếu Hồng Kông và cổ phiếu Mỹ từ tài khoản thật Futu OpenD.
- feat: Trang chủ Web và API hỗ trợ kích hoạt tạm thời tổng kết thị trường theo một hoặc nhiều thị trường, không sửa cấu hình toàn cục.
- feat: Tushare hỗ trợ kết nối gateway tự dựng hoặc mirror tương thích qua `TUSHARE_HTTP_URL`.
- fix: Cải thiện định tuyến và cache báo giá cổ phiếu Hồng Kông, khớp tin tức tiếng Anh cho cổ phiếu nước ngoài, thứ tự dự phòng nguồn dữ liệu và độ ổn định phát hành bản desktop.

### Tính năng mới

- Tổng hợp đa chiến lược Multi-Agent thêm deliberation v0 có kiểm soát, mediator/self-review v1-v2 có thể inject, revision projection v3 chỉ đọc và multi-round v4; tầng tăng cường so với baseline tầng trước chỉ có thể giữ nguyên hoặc tiếp tục softened, không ghi đè tín hiệu cuối có thẩm quyền.
- Chế độ `specialist` chọn tối đa 4 chuyên gia chiến lược, và điều khiển 1–4 worker đồng thời qua `AGENT_SKILL_CONCURRENCY`; worker kế thừa ngữ cảnh như target date bị đóng băng của pipeline chính, một skill thất bại không chặn chiến lược khác hay quyết định cuối.
- Báo cáo Multi-Agent theo dõi điều chỉnh cuối của Pipeline theo tám trạng thái action người dùng, loại trừ ý kiến Agent không hợp lệ; chỉ khi canonical action phân giải được duy nhất mới sinh explanation và DecisionSignal, và thống nhất contract hành động cuối bằng cùng một `final_action`.
- Specialist sau khi lưu lịch sử phân tích thành công sẽ lưu các mẫu opinion hợp lệ có phiên bản, ít nhạy cảm và idempotent, cung cấp dữ liệu thật cho đánh giá hậu nghiệm sau này; giai đoạn này không tính outcome, không thống kê hiệu suất, không điều chỉnh trọng số.
- Trang khuyến nghị AI thêm hiệu suất lịch sử theo phong cách quyết định, hiển thị tỷ lệ trúng, tăng giảm trong khoảng, không đánh giá được và biến động bất lợi lớn nhất theo ngưỡng 30 mẫu đã hoàn thành độc lập của từng nhóm, và giữ tương thích API thống kê cũ.
- Thêm `--portfolio futu`, nhập chỉ đọc vị thế cổ phiếu thường LONG của cổ phiếu A (Trung Quốc) Thượng Hải - Thâm Quyến, cổ phiếu Hồng Kông và cổ phiếu Mỹ từ tài khoản thật Futu OpenD làm danh sách phân tích.
- Trang chủ Web và `POST /api/v1/analysis/market-review` hỗ trợ dùng `region` được kiểm tra nghiêm ngặt để tạm chọn một hoặc nhiều thị trường tổng kết; ghi đè một lần không đọc ghi cấu hình toàn cục, và xuyên suốt việc gửi tác vụ, trạng thái, SSE, kết quả và lịch sử.
- Nguồn dữ liệu Tushare hỗ trợ tuỳ chỉnh địa chỉ kết nối qua `TUSHARE_HTTP_URL`; để trống thì tiếp tục dùng địa chỉ mặc định chính thức (fixes #1985).

### Cải tiến

- Tạm dừng kích hoạt tự động của PR Review, chỉ giữ lối vào thủ công `workflow_dispatch`, tránh review phụ trợ chạy lặp và lỗi quyền comment gây đèn đỏ gây hiểu nhầm; các kiểm tra CI chính thức giữ nguyên.
- `.env.example` và workflow phân tích hằng ngày ánh xạ đồng bộ `TUSHARE_HTTP_URL`, giữ lối vào cấu hình cục bộ và trên cloud nhất quán.

### Sửa lỗi

- Sửa lỗi bỏ sót độ liên quan của tin tức tiếng Anh khi mã cổ phiếu nước ngoài được ánh xạ sang tên hiển thị tiếng Trung, thống nhất phân giải mã cổ phiếu nước ngoài, tên tiếng Anh và alias, và khử trùng từ khoá tìm kiếm sau khi mở rộng (fixes #2026).
- Quy trình đặc quyền `pull_request_target` không còn checkout head của PR từ fork; các bước nhạy cảm chỉ chạy script tin cậy của nhánh chính, metadata và diff của PR được đọc qua GitHub API (fixes #2051).
- Khi payload sự kiện PR Review thiếu, không đọc được hoặc JSON không hợp lệ thì xuất cảnh báo định vị được và không làm lộ payload, đồng thời giữ hành vi hạ cấp cũ (fixes #2070).
- Sửa lỗi trên Windows `mimetypes` đọc registry khi khởi động nguội khiến tiến trình treo.
- Thống nhất nhận diện mã cổ phiếu Hồng Kông trần 4–5 chữ số giữa `DataFetcherManager`, AkShare và Longbridge, tránh mã 4 chữ số bị định tuyến sai hoặc thất bại âm thầm (fixes #2091).
- Báo giá realtime cổ phiếu Hồng Kông của AkShare thêm cache toàn thị trường 20 phút và single-flight khi khởi động nguội đồng thời, cache nóng hit không còn chờ giới hạn tốc độ mạng, khi API chính lỗi vẫn giữ hạ cấp sang API dự phòng của Sina (refs #1852).
- Điều chỉnh mức ưu tiên mặc định của `TencentFetcher` thành nguồn dự phòng cuối cùng của nến ngày cổ phiếu A (Trung Quốc), và thêm tuỳ chọn ghi đè tường minh `TENCENT_PRIORITY` (refs #2032).
- Trang Cài đặt Web và lối vào test thông báo bổ sung cấu hình bot nhóm DingTalk thông thường, hỗ trợ lưu webhook và secret có che an toàn, xem trợ giúp và gửi thông báo test (refs #1957).
- API thường và API streaming của Agent Chat kế thừa `REPORT_LANGUAGE` toàn cục khi request không chỉ định `report_language`, giá trị request tường minh vẫn được ưu tiên.
- WebUI hiển thị tách riêng phiên bản phát hành, phiên bản code và thời gian build, và dùng digest đầu vào build để tránh dùng lại tài nguyên tĩnh cũ có timestamp không đổi (fixes #2093).
- Đóng gói unsigned trên macOS vô hiệu tường minh việc ký Electron và Hardened Runtime, dọn chữ ký dở dang ở giai đoạn đóng băng backend và electron-builder, và audit ứng dụng gốc cùng sản phẩm DMG; biện pháp giảm thiểu này không thay thế việc ký và notarize của Apple Developer (refs #2075).

### Tài liệu

- Sửa các liên kết tương đối bị hỏng trong tài liệu.
- [fix] #2026 bỏ sót đánh giá độ liên quan của tin tức tiếng Anh khi mã cổ phiếu nước ngoài được ánh xạ sang tên hiển thị tiếng Trung: thêm nguồn sự thật duy nhất cùng nguồn STOCK_ENGLISH_NAME_MAP, lối vào chuẩn hoá canonicalize_foreign_stock_code và phân giải alias _foreign_english_query_terms, để các ticker như AAPL/00700/BABA kể cả khi stock_name là tiếng Trung vẫn dùng lại được tên tiếng Anh canonical trong việc dựng truy vấn, chấm điểm độ liên quan và các đường tình báo đa chiều, và bổ sung phân loại cùng case hồi quy cho mọi dạng hậu tố .US/.HK / tiền tố HK; đồng thời khử trùng các term mở rộng từ alias trong _score_news_relevance, tránh tên ngắn mở rộng từ legal alias và short alias tường minh bị tính điểm lặp.
- [feat] Nguồn dữ liệu Tushare hỗ trợ tuỳ chỉnh địa chỉ kết nối qua biến môi trường `TUSHARE_HTTP_URL`, thuận tiện chuyển sang gateway tự dựng hoặc mirror tương thích của bên thứ ba khi mạng không tới trực tiếp được `api.tushare.pro`; để trống thì giữ nguyên địa chỉ mặc định chính thức (fixes #1985)
- [docs] `.env.example` và `.github/workflows/00-daily-analysis.yml` ánh xạ đồng bộ `TUSHARE_HTTP_URL`, tránh tình trạng sửa nửa vời "có mục cấu hình nhưng workflow quên ánh xạ"
- [fix] #2051 quy trình đặc quyền `pull_request_target` của PR Review không còn checkout head của PR từ fork: file nhạy cảm, nhãn, báo cáo và review AI thống nhất đọc metadata và diff của PR dưới dạng dữ liệu qua GitHub API, chỉ chạy script tin cậy của nhánh chính; cú pháp Python, Flake8, kiểm tra tất định và test offline tiếp tục do CI `pull_request` / `backend-gate` không có secrets thực hiện, tương thích với bảo vệ an toàn fork checkout mới thêm của `actions/checkout`.
- [fix] Sửa lỗi trên Windows mimetypes đọc registry khi khởi động nguội khiến tiến trình treo

## [3.27.0] - 2026-07-19

### Điểm nổi bật

- feat: Thêm nguyên mẫu thử nghiệm hỏi đáp cổ phiếu single-agent Codex App Server, đồng thời giữ nguyên các chuỗi mặc định như LiteLLM, Multi Agent, báo cáo thường và tác vụ định kỳ.
- feat: Trang khuyến nghị AI trên Web hỗ trợ lưu tín hiệu phong cách quyết định được tính lại dựa trên snapshot báo cáo lịch sử, bổ sung ngữ nghĩa guardrail khử trùng, gia hạn, vô hiệu và có thể audit.
- feat: Đưa vào contract giai đoạn một cho đầu ra có cấu trúc của quan điểm đa chiến lược, phủ chuẩn hoá quan điểm, phát hiện xung đột cơ bản, metadata tổng hợp và ranh giới tương thích báo cáo.
- improve: Trang báo cáo hiển thị rõ trạng thái dữ liệu đầu vào, nguồn, ảnh hưởng bất thường, đề xuất xử lý và mã chẩn đoán, đồng thời phân biệt tin tức trên trang với đầu vào của lượt phân tích này.
- fix: Sửa lỗi nội dung suy luận của MiniMax làm bẩn JSON cuối, tương thích wrapper `<think>` dạng chuỗi và kết luận sau khi rủi ro đa Agent ghi đè không hội tụ theo tín hiệu cuối.
- fix: Bổ sung trường định giá PE/PB cho báo giá realtime cổ phiếu Mỹ, mô tả công cụ đa thị trường và hướng dẫn xử lý sự cố cài đặt macOS Gatekeeper.

### Tính năng mới

- Thêm nguyên mẫu thử nghiệm hỏi đáp cổ phiếu single-agent Codex App Server của #1743 Phase 6, chỉ mở ba công cụ Tool Surface chỉ đọc sẵn có; các đường mặc định LiteLLM, Multi Agent, Deep Research, báo cáo thường, tác vụ định kỳ và `codex_cli` Phase 1/2 giữ nguyên.
- Trang khuyến nghị AI trên Web hỗ trợ xác nhận lưu tín hiệu phong cách quyết định được tính lại dựa trên snapshot báo cáo lịch sử, dùng created/existing/refreshed để phân biệt tạo mới, dùng lại nguyên trạng và gia hạn hoặc bổ sung chiều cho bản ghi sẵn có, và dùng lại ngữ nghĩa khử trùng và vô hiệu profile-aware.
- Phiên bản đầu của đầu ra có cấu trúc quan điểm đa chiến lược thêm chuẩn hoá quan điểm chiến lược, phát hiện xung đột cơ bản và metadata tổng hợp, làm contract nền tảng theo giai đoạn của #1964; phiên bản này không tuyên bố hoàn thành thực thi đồng thời, MVP lập lịch chiến lược đầy đủ hay hiển thị đa ngôn ngữ đầy đủ ở frontend.

### Cải tiến

- Trang cài đặt Codex chỉ kiểm tra cấu hình, lệnh và giao thức cần thiết có cho phép thử hay không, người dùng lưu xong là có thể hỏi ngay; Chat gửi câu hỏi bằng sự kiện `accepted` phía server và dừng theo backend thực tế.
- Khối dữ liệu đầu vào trên trang báo cáo Web tiếp tục dùng các trường trạng thái, nguồn, cảnh báo và giải thích, bổ sung vào giải thích ảnh hưởng bất thường, đề xuất xử lý và mã chẩn đoán, đồng thời phân biệt tin tức trên trang báo cáo với đầu vào của lượt phân tích này.
- Cập nhật thông tin giới thiệu dự án của nguồn dữ liệu Anspire, và sửa mô tả công cụ `get_stock_info` từ chỉ giới hạn cổ phiếu A (Trung Quốc) thành phủ cổ phiếu A (Trung Quốc), cổ phiếu Hồng Kông và cổ phiếu Mỹ.

### Sửa lỗi

- Sửa lỗi phân tích MiniMax và test JSON kênh ghép nội dung suy luận với văn bản cuối khiến kết quả không phân tích được, không lưu được; phản hồi dạng chuỗi chỉ bóc wrapper `<think>` hoàn chỉnh ở đầu, và giữ các thẻ literal cùng tên trong nội dung JSON.
- Sửa quy nguyên nhân timeout của runtime facts nội bộ đa Agent, và để các trường quyết định dashboard cùng câu kết luận cốt lõi một dòng sau khi risk application ghi đè hoàn tất finalization dựa trên post-risk signal.
- Hội tụ ngữ nghĩa của bộ tổng hợp đa chiến lược: xử lý đúng enum Signal, signal thiếu, opinion_count hợp lệ và deterministic synthesis, đồng thời tương thích hình dạng trường lỏng lẻo của dashboard lịch sử và bên ngoài.
- Hỏi đáp cổ phiếu Codex chỉ chấp nhận câu trả lời trạng thái cuối được App Server xác nhận hoàn thành, và thống nhất ranh giới tổng thời hạn, đầu ra tích luỹ, sự kiện, ngân sách công cụ và thu hồi tiến trình.
- Phân tích thường của `codex_cli` cố định tường minh chính sách phê duyệt không người trực và sandbox chỉ đọc, tránh Codex bản mới bị ngắt trong tác vụ không tương tác do yêu cầu phê duyệt thủ công.
- Báo giá realtime cổ phiếu Mỹ của yfinance bổ sung `pe_ratio` và `pb_ratio`, dùng cho phân tích định giá và báo cáo phía sau.

### Tài liệu

- Bổ sung lựa chọn kiến trúc, rà soát an toàn và các bước tạm thời cho phép gói cài chính thức khi DMG chưa ký, chưa notarize trên macOS bị Gatekeeper chặn.

## [3.26.1] - 2026-07-12

### Điểm nổi bật

- feat: Trang chủ Web thêm không gian làm việc Lịch sử, Danh mục theo dõi và Hôm nay, hỗ trợ phân tích hàng loạt, đánh giá độ phủ hôm nay và xếp hạng theo điểm.
- feat: Thêm ngữ cảnh cấu trúc thị trường và chủ đề chính của cổ phiếu A (Trung Quốc), và thông suốt qua báo cáo, Agent, DecisionSignal và hiển thị Web.
- feat: Feishu hỗ trợ thông báo báo cáo dạng file, đa Agent hỗ trợ kẹp timeout độc lập cho Agent con.
- feat: Bổ sung contract DSA Tool Surface nội bộ, tóm tắt bất đồng của DecisionAgent và profile DecisionSignal.
- fix: Thống nhất cách tính hành động trong báo cáo, sửa lỗi xoá hàng loạt lịch sử theo mã cổ phiếu và lý do thông báo bị cắt âm thầm.
- fix: Cải thiện độ ổn định của Web, bản desktop, cache nguồn dữ liệu và tài nguyên gói phát hành.

### Tính năng mới

- Thêm ngữ cảnh cấu trúc thị trường và chủ đề chính của cổ phiếu A (Trung Quốc), và dùng lại trong báo cáo, Agent, DecisionSignal và thẻ vị trí thị trường trên Web.
- Thông báo Feishu thêm năng lực tải file: `FeishuSender.send_feishu_file(file_path)` tải file qua App Bot SDK (`im.v1.file.create`) và gửi tin nhắn file; chế độ Webhook dự phòng bằng gửi văn bản nội dung file; thêm công tắc cấu hình `FEISHU_SEND_AS_FILE=true`, khi bật Feishu gửi báo cáo dưới dạng file thay vì tin nhắn văn bản.
- Pipeline điều phối đa Agent thêm kẹp timeout độc lập cho Agent con: hỗ trợ 6 biến môi trường để cấu hình giới hạn cứng độc lập cho từng TechnicalAgent, IntelAgent, RiskAgent, DecisionAgent, PortfolioAgent, SkillAgent, không chiếm hạn mức của nhau; mặc định 0 nghĩa là tắt kẹp.

### Cải tiến

- Thêm pipeline đầu vào tóm tắt bất đồng nội bộ ít nhạy cảm cho DecisionAgent multi-agent, làm plumbing tiền đề cho đầu ra giải thích P1 của #1904; không thay đổi public API, dashboard schema hay trường giải thích cuối.
- Workflow phân tích hằng ngày của GitHub Actions bổ sung ánh xạ biến môi trường nguồn dữ liệu TickFlow, và hội tụ mô tả độ ổn định nguồn dữ liệu trong README về hướng dẫn đầy đủ.
- Cột cổ phiếu trên trang chủ Web thêm chuyển đổi Lịch sử / Danh mục theo dõi / Hôm nay, giữ chế độ xem phân tích lịch sử mặc định, và hỗ trợ ở trang Danh mục theo dõi phân tích một chạm toàn bộ hoặc chỉ các mã chưa được phủ hôm nay, ở trang Hôm nay xem xếp hạng phân tích trong ngày theo điểm; khi gửi theo khối thất bại một phần thì giữ số đã xác nhận, dừng gửi tiếp và làm mới danh sách tác vụ.
- Workflow phân tích hằng ngày của GitHub Actions thêm ánh xạ biến môi trường thông báo DingTalk, hỗ trợ dùng trực tiếp bot DingTalk trong tác vụ định kỳ trên cloud.
- Phân tích danh mục theo dõi `STOCK_LIST` hỗ trợ các ký tự phân tách thường gặp khi dán như dấu phẩy tiếng Trung, dấu ngắt liệt kê, dấu chấm phẩy, khoảng trắng và xuống dòng, được nhận diện thống nhất ở runtime, làm mới nóng định kỳ, CLI `--stocks`, lưu cài đặt Web và API danh mục theo dõi, và chuẩn hoá thành dấu phẩy tiếng Anh khi ghi lại.
- Thêm công tắc đơn `NEWS_INTEL_AUTO_FETCH_ENABLED`, khi bật thì phân tích từng mã, phân tích Agent và tổng kết thị trường sẽ fail-open tự khởi tạo và làm mới kho tin tức cục bộ RSS/Atom/NewsNow.
- Trang khuyến nghị AI trên Web thêm ngữ cảnh cổ phiếu chính, dùng lại phân tích gần nhất và ứng viên từ index cổ phiếu, và cải thiện giải thích khi thống kê hiệu suất không có mẫu.
- DecisionSignal nâng `decision_profile` thành trường nullable chính thức, thống nhất ngữ nghĩa truy vấn same-profile, khử trùng, gia hạn và vô hiệu, đồng thời giữ tương thích create metadata `null` và chẩn đoán backfill idempotent của SQLite.
- Điều hướng phân loại trên mobile của trang Cài đặt đổi thành danh sách cuộn ngang và đảm bảo nội dung cài đặt thấy được ở màn hình đầu, desktop giữ mô tả phân loại và siết cấp bậc bố cục cùng khoảng cách của các trường.
- Thêm contract DSA Tool Surface nội bộ của #1743 Phase 6a, thống nhất schema công cụ, guard fail-closed cho stock scope, lỗi có cấu trúc, tóm tắt audit và ranh giới chẩn đoán đã che, và làm rõ năng lực công cụ của AgentBackend bên ngoài vẫn cần probe ở mức wire chứng minh.
- `src/services/analysis_service.py` thêm backfill `details.raw_result` ở tầng chi tiết `report`, bổ sung tính nhất quán payload báo cáo với API/chi tiết lịch sử; không thay đổi ngữ nghĩa provider, model, Base URL hay migration cấu hình.

### Sửa lỗi

- Khi xoá lịch sử theo mã cổ phiếu, dọn theo lô toàn bộ mục khớp, và từ chối mã trống, tránh sót bản ghi khi vượt 10000 mục hoặc xoá không có bộ lọc.
- Khi bảng xếp hạng concept của cấu trúc thị trường rỗng hoặc timeout thì dùng lại kết quả âm của lượt này, tránh phân tích hàng loạt từng mã gửi lặp request tới cùng nguồn dữ liệu xếp hạng concept.
- Đóng gói backend desktop Windows/macOS thu thập và kiểm tra tường minh `file_fold/calendar.json` của AkShare, tránh gói phát hành thiếu package data lịch giao dịch khiến chủ đề nóng và tăng cường nến ngày lọc cổ phiếu bị hạ cấp.
- Tóm tắt DecisionSignal dùng chung cho Email, Telegram và báo cáo hiển thị đầy đủ lý do đã che, tránh bị cắt không báo trước giữa câu ở mức cố định 120 ký tự; Telegram chia mảnh an toàn theo độ dài payload Markdown cuối.
- Báo cáo thông báo, báo cáo Jinja và xuất Markdown lịch sử dùng lại cách tính điểm-action của Web/API: khi điểm cao nhưng `operation_advice` cũ vẫn là nắm giữ và không có lý do hạ bậc, văn bản khuyến nghị và ba loại thống kê hiển thị là mua; khi có guardrail reason rõ ràng thì tiếp tục giữ nắm giữ/quan sát.
- `--host` / `--port` tường minh khi khởi động WebUI không còn bị `WEBUI_HOST` / `WEBUI_PORT` trong `.env` ghi đè, khi không truyền tham số CLI thì thống nhất dùng cấu hình runtime đã phân giải.
- Trạng thái hôm nay và bảng xếp hạng trên trang chủ Web dùng timestamp lịch sử có offset múi giờ và dữ liệu phân trang đầy đủ, giữ an toàn và chính xác khi truy vấn thất bại, vượt ranh giới múi giờ server hoặc làm mới khi tác vụ hoàn thành.
- Tuần tự hoá việc làm mới stock bar trên trang chủ Web: khi trả về đồng thời hoặc lộn thứ tự chỉ request mới nhất mới được xoá `stockBarRefreshFailed`, tránh response cũ ghi đè kết quả làm mới sau khi tác vụ hoàn thành.
- Snapshot màn hình đầu của trang Danh mục trên Web chuyển sang định giá nhanh `include_realtime=false`, bỏ qua việc lấy trước báo giá realtime từng mã để hiển thị danh sách vị thế trước, tránh chờ trống lâu khi nguồn báo giá realtime bên ngoài chậm.
- Sửa lỗi API trạng thái tác vụ khi dựng lại trường hành động của báo cáo coi điểm cảm xúc hợp lệ `0` là giá trị rỗng, đảm bảo báo cáo điểm thấp được hiệu chỉnh thành khuyến nghị bán theo cách tính điểm.
- Sửa lỗi phản hồi streaming của Agent bị ngắt trước khi nhận sự kiện hoàn thành lại hiển thị "（无内容）" (không có nội dung), đổi thành báo phản hồi streaming bị gián đoạn và giữ tin nhắn của người dùng.
- Sửa lỗi bản desktop `WEBUI_HOST=*` / `WEBUI_HOST=[::]` bị truyền nguyên văn cho việc thăm dò cổng và khởi động backend khiến không lắng nghe được, trước khi khởi động lần lượt chuẩn hoá thành `0.0.0.0` / `::`.

### Tài liệu

- Bổ sung hướng dẫn cấu hình nguồn dữ liệu báo giá (`TUSHARE_TOKEN` / Longbridge) vào phần bắt đầu nhanh của README, nói rõ khi chưa cấu hình vẫn dùng được các nguồn dự phòng miễn phí như AkShare, Baostock, YFinance, và đồng bộ hướng dẫn đầy đủ Trung-Anh.

## [3.25.0] - 2026-07-03

### Điểm nổi bật

- feat: Thêm backend CLI cục bộ generation-only `claude_code_cli`, `opencode_cli`, và bổ sung chẩn đoán trạng thái backend sinh, xem trước, API smoke test và panel trạng thái trên Web.
- feat: Báo cáo cổ phiếu Đài Loan tích hợp đầy đủ dữ liệu ba nhóm tổ chức lớn (三大法人), phủ render báo cáo, LLM prompt, ghi chú đồng tiền TWD, nhận diện phiên khớp lệnh định kỳ đóng cửa và gia cố độ bền của fetcher.
- feat: Thêm thông báo bot nhóm DingTalk, đầu ra báo cáo tiếng Hàn và xem trước đánh giá lại phong cách quyết định của khuyến nghị AI.
- feat: Chuẩn hoá progress event của Agent `/chat/stream`, thêm ngữ nghĩa bắt đầu/hoàn thành giai đoạn, pipeline timeout và bỏ qua do ngân sách.
- fix: Sửa các vấn đề ổn định như ràng buộc host/port WebUI của bản desktop, chẩn đoán PATH CLI Homebrew trên macOS, chia mảnh báo cáo dài Discord, timeout AlphaSift, phân tích cổ tức yfinance, chuẩn hoá mã backtest cổ phiếu A (Trung Quốc).

### Tính năng mới

- Thông báo bot nhóm DingTalk hỗ trợ `DINGTALK_WEBHOOK_URL` và `DINGTALK_SECRET`, và tự chia nhỏ văn bản dài để phù hợp giới hạn 20KB.
- Ngôn ngữ đầu ra báo cáo thêm tiếng Hàn (`REPORT_LANGUAGE=ko`), phủ báo cáo từng mã, tổng kết thị trường, ngôn ngữ đầu ra Prompt, guardrail quyết định, nhãn template thông báo và văn bản trang chi tiết báo cáo Web.
- Thêm backend CLI cục bộ generation-only `claude_code_cli` và `opencode_cli`, giữ đường mặc định LiteLLM, ranh giới gọi công cụ của Agent, extractor theo preset, env allowlist tối thiểu và lỗi có cấu trúc.
- Thêm API trạng thái, xem trước và smoke test của backend sinh, cùng panel trạng thái backend sinh trên Web, phân biệt kiểm tra nhẹ và smoke test JSON, và giữ ranh giới "chỉ sinh, không hỗ trợ gọi công cụ hỏi đáp cổ phiếu" của CLI cục bộ.
- Progress event của Agent `/chat/stream` thêm `stage_start`, `stage_done`, `pipeline_timeout`, `pipeline_budget_skipped`, bổ sung ngữ nghĩa tiến trình giai đoạn, timeout và bỏ qua do ngân sách.
- Khối institution của báo cáo từng mã cổ phiếu Đài Loan hiển thị khối lượng mua bán ròng gốc của ba nhóm tổ chức lớn TWSE T86 / TPEx, và inject bảng mua bán ròng của ba nhóm tổ chức lớn vào prompt phân tích LLM làm bộ lọc chip cho cổ phiếu Đài Loan.
- Thêm API và xem trước trên trang cho việc đánh giá lại phong cách quyết định của khuyến nghị AI.

### Cải tiến

- Fetcher ba nhóm tổ chức lớn của cổ phiếu Đài Loan thêm cache đồng thời chống thủng, ngắt mạch theo thị trường TWSE/TPEx, bảo vệ ngày TPEx và dùng lại ngân sách stage còn lại, giảm xác suất hạ cấp do giới hạn tần suất, lỗi endpoint và timeout khi lấy nguội.
- Pin dependency mặc định của AlphaSift cập nhật lên `9f522747caafd3c0b1ddb7e14d5cf44c8580b6cf`, tích hợp timeout phía caller cho nguồn dữ liệu wrapper, giới hạn tốc độ/jitter khi kết nối trực tiếp Eastmoney, metadata danh mục chiến lược và chiến lược phòng thủ.
- Polling trạng thái tác vụ lọc cổ phiếu khi gặp timeout có thể phục hồi sẽ nhắc rằng tác vụ nền vẫn tự thử lại, `.env.example` bổ sung các mục tinh chỉnh timeout liên quan.
- Hội tụ cách tính điểm phân tích từng mã và action của DecisionSignal, thống nhất các mức 80/60/40/20, và ghi raw/adjusted score, final action cùng lý do khi quản trị rủi ro hạ bậc.
- Khi chuyển phân loại ở bên trái trang Cài đặt Web, chỉ hiển thị kiểm tra lần khởi động đầu và thẻ hỗ trợ AlphaSift ở phân loại liên quan, giảm sót lại giữa các phân loại.

### Sửa lỗi

- Sửa lỗi bản desktop Windows khi khởi động backend luôn truyền cố định `--host 127.0.0.1` khiến `WEBUI_HOST=0.0.0.0` trong `.env` không có hiệu lực, mạng LAN không truy cập được WebUI; bản desktop vẫn mặc định dùng `127.0.0.1`, chỉ ràng buộc theo cấu hình khi cấu hình tường minh `WEBUI_HOST`.
- Sửa lỗi khi khởi động bản desktop `WEBUI_PORT` trong `.env` không khớp với cổng Electron tự chọn, khiến cửa sổ tiếp tục chờ cổng cũ và kết nối timeout.
- Sửa lỗi bản desktop macOS khi khởi động từ Finder/Dock thì PATH của backend không thấy Codex CLI cài bằng Homebrew, và làm rõ chẩn đoán phân luồng giữa phân tích chính bằng Codex CLI và gọi công cụ LiteLLM của Agent.
- Sửa thông báo báo cáo dài Discord chia mảnh theo giới hạn 2000 ký tự và gửi từng đoạn, gặp giới hạn tần suất 429 thì thử lại có giới hạn theo `retry_after`/`Retry-After`, tránh thất bại giữa chừng chỉ nhận được nửa đầu báo cáo.
- Sửa nhận diện phiên khớp lệnh định kỳ đóng cửa của `market_phase` cho cổ phiếu Nhật, Hàn và Đài Loan, tránh giai đoạn gần đóng cửa vẫn bị đánh dấu là `intraday` thông thường.
- Sửa lỗi phân tích từng mã cổ phiếu A (Trung Quốc) gặp placeholder `belong_boards` rỗng thì không tiếp tục tra bổ sung ngành sở hữu, hiển thị module ngành liên quan không ổn định.
- Sửa lỗi tổng kết thị trường khi tiêu đề LLM bị lệch hoặc thân bài thiếu đoạn ngành, báo cáo Web và báo cáo thông báo thỉnh thoảng thiếu chủ đề ngành chính.
- Sửa định dạng giá trị giao dịch, điểm chỉ số, phần trăm tăng giảm và giá trị cao/thấp trong dữ liệu có cấu trúc của tổng kết thị trường trên Web, tránh hiển thị trực tiếp đuôi dài số thực hoặc giá trị thiếu `0.00`.
- Sửa lỗi cột cổ phiếu trên trang chủ Web ẩn điểm cảm xúc và nhãn khuyến nghị khi trường tóm tắt stock-bar bị thiếu hoặc khuyến nghị hành động không phân loại được.
- Sửa lỗi "立即执行一次" (chạy ngay một lần) của tác vụ định kỳ trên trang Cài đặt Web, luồng nền không truyền `stock_codes` khiến tác vụ crash.
- Sửa chỉ dẫn tĩnh của `opencode_cli`, tránh ràng buộc JSON-only toàn cục ảnh hưởng đầu ra văn bản tự do của `generate_text()` và tổng kết thị trường.
- Sửa lỗi yfinance 1.2.x trả `Ticker.dividends` dưới dạng DataFrame một cột khiến việc phân tích cổ tức bị bỏ, khôi phục tính toán cổ tức mỗi cổ phiếu TTM và số lần chia cổ tức.
- Sửa ghi chú đồng tiền cho số tiền tài chính của cổ phiếu Đài Loan, ghi số tiền TWD là "新台币" (Đài tệ mới), tránh bị đọc nhầm thành nhân dân tệ trong ngữ cảnh cổ phiếu A (Trung Quốc).
- Sửa lỗi bổ sung nến ngày cho backtest gửi nhầm request `SS605066` tới nguồn dữ liệu cho các mã tương đương cổ phiếu A (Trung Quốc) như `605066.SH`, `SS605066`, `SS.605066`, khiến dữ liệu backtest không đủ.

### Tài liệu

- Thêm tài liệu contract progress event của Agent `/chat/stream`, giải thích ngữ nghĩa các trường sự kiện mới, ranh giới tương thích Web, cách kiểm chứng và cách rollback.
- Đồng bộ ranh giới quyền riêng tư/triển khai của backend CLI cục bộ, làm rõ local CLI không phải model offline, Docker/CI/từ xa cần tự cài và đăng nhập, DSA không đọc file credential của Claude/OpenCode.
- Cập nhật lối vào ba ngôn ngữ của README và ranh giới hỗ trợ thị trường, giải thích ranh giới năng lực của cổ phiếu Đài Loan `.TW` / `.TWO`, khối báo cáo ba nhóm tổ chức lớn, ghi chú TWD và nhận diện phiên khớp lệnh đóng cửa.

### Kiểm thử

- Fetcher ba nhóm tổ chức lớn của cổ phiếu Đài Loan thêm script live-smoke và test phát hiện sai lệch `@pytest.mark.network`, dùng cho tác vụ định kỳ network-smoke không chặn để đối chiếu các trường cốt lõi và kết quả phân tích của TWSE T86 / TPEx.

## [3.24.1] - 2026-06-28

### Sửa lỗi

- Sửa ràng buộc phiên bản Longbridge SDK thành chọn phiên bản cài được theo nền tảng, tránh phát hành desktop và Docker thất bại khi chạy `pip install -r requirements.txt` do phiên bản `0.2.75` không tồn tại.

## [3.24.0] - 2026-06-28

### Điểm nổi bật

- feat: Mở rộng hỗ trợ thị trường cổ phiếu Đài Loan, Nhật, Hàn, phủ phân tích suffix-only cổ phiếu Đài Loan, tầng dữ liệu ba nhóm tổ chức lớn của cổ phiếu Đài Loan, tổng kết thị trường JP/KR và enum thị trường xuyên các service.
- feat: Thêm abstraction GenerationBackend, backend CLI cục bộ `codex_cli`, kênh HTTP cục bộ Hermes dành riêng (reserved) và registry năng lực prompt cache.
- feat: Web/API/Desktop hỗ trợ thông báo định kỳ nhiều mốc thời gian và dựng lại nóng runtime scheduler, trang Cài đặt Web bổ sung kiểm tra lần khởi động đầu và panel tác vụ định kỳ.
- feat: Chuỗi báo cáo bổ sung quy nguyên tín hiệu, dòng thời gian tín hiệu từng mã, xếp hạng ngành concept và hiển thị ngành liên quan trong thông báo/báo cáo.
- fix: Sửa các vấn đề ổn định như Docker/probe khởi động, MIME tài nguyên tĩnh, kết quả backtest rỗng, định giá danh mục, Markdown thông báo, nguồn dữ liệu AlphaSift và cô lập môi trường test.

### Tính năng mới

- Thêm MVP phân tích từng mã suffix-only cho cổ phiếu Đài Loan: mã `.TW`/`.TWO` có thể đi qua nến ngày và báo giá gần realtime của YFinance, và bổ sung nhận diện thị trường, lịch giao dịch và ranh giới năng lực Prompt.
- Cổ phiếu Đài Loan `tw` được đưa vào DecisionSignal, Portfolio, tầng service Intelligence, enum API và bộ lọc Web, tránh tín hiệu phân tích cổ phiếu Đài Loan bị chuẩn hoá thị trường loại bỏ âm thầm.
- Thêm fetcher tầng dữ liệu ba nhóm tổ chức lớn của cổ phiếu Đài Loan `TwInstitutionalFetcher`, hỗ trợ nguồn TWSE/TPEx, chuyển đổi ngày, cache theo ngày và thoái hoá fail-open.
- Tổng kết thị trường thêm thị trường `jp`/`kr`, hỗ trợ tổng kết chỉ số Nikkei 225/TOPIX, KOSPI/KOSDAQ, và mở rộng `MARKET_REVIEW_REGION`, lọc ngày giao dịch và enum cài đặt Web.
- Thêm abstraction GenerationBackend Phase 1 và backend sinh CLI cục bộ `codex_cli` opt-in tường minh, cung cấp lỗi có cấu trúc, fallback, hạ cấp stream và contract usage unavailable.
- Thêm kênh sinh HTTP cục bộ Hermes dành riêng (reserved), cung cấp JSON generation, gọi cục bộ no-proxy và ràng buộc endpoint với secret đã lưu.
- Thêm Provider Cache Capability Registry, mô hình hoá năng lực prompt cache theo provider, API surface, gateway và verification status.
- Hỗ trợ thông báo định kỳ nhiều mốc thời gian `SCHEDULE_TIMES`, tiến trình Web/API/Desktop chạy lâu sau khi lưu cấu hình lập lịch có thể bật/dừng nóng hoặc dựng lại runtime scheduler.
- Thêm phân tích quy nguyên tín hiệu và dòng thời gian tín hiệu từng mã trên trang khuyến nghị AI của Web, và ghi metadata `decision_profile` mặc định cho DecisionSignal được sinh tự động và backfill lịch sử.
- Tổng kết thị trường, trang báo cáo Web và ngành liên quan trong thông báo bổ sung hiển thị xếp hạng ngành concept và tín hiệu concept.

### Cải tiến

- TickFlow mở rộng thành nguồn dữ liệu tuỳ chọn cho nến ngày, báo giá realtime, danh sách/tên cổ phiếu của cổ phiếu A (Trung Quốc), và thêm count, kiểm tra tính đầy đủ và bảo vệ cache lấy trước theo lô.
- Gia cố nhận diện hậu tố JP/KR/TW, index seed cổ phiếu Nhật Hàn, ngữ cảnh báo giá/cơ bản của YFinance, cùng ranh giới Portfolio và Market Light của JP/KR.
- Trang Cài đặt Web thêm thẻ kiểm tra cấu hình lần khởi động đầu và panel tác vụ định kỳ, ẩn key nội bộ `SCHEDULE_TIMES`, và cải thiện trải nghiệm đóng và tự biến mất của thông báo tác vụ trùng lặp.
- Chi tiết báo cáo lịch sử trên Web không còn nhúng thẻ khuyến nghị AI, tín hiệu quyết định có cấu trúc tập trung ở trang khuyến nghị AI, và giữ tham số ID/URL báo cáo nguồn để định vị chính xác.
- Dưới `GENERATION_BACKEND=codex_cli`, phân tích thường và tổng kết thị trường không còn bị đánh giá nhầm là không khả dụng do thiếu API Key LiteLLM, và chuyển sang đọc phản hồi cuối từ file `--output-last-message`.
- Backend CLI cục bộ áp giới hạn tổng lượng trong thời gian thực thi cho bản xem trước chẩn đoán stdout/stderr và phản hồi cuối, và bổ sung kiểm tra giá trị tối đa cho cấu hình số của generation backend mới.
- Pin dependency mặc định của AlphaSift cập nhật lên `0a7b9cd59e81718f851890535241bc105d4ddc64`, và mặc định đi qua provider dự phòng EastMoney của DSA, lộ chẩn đoán source health.
- Khuyến nghị bộ nhớ mặc định của Docker Compose nâng lên 1G; workflow phân tích hằng ngày tương thích tình huống cấu hình nhầm `STOCK_LIST` vào Environment variables cùng tên.
- Đường Agent đồng bộ signal attribution prompt, tóm tắt báo cáo thông báo không còn mở rộng chi tiết tín hiệu quyết định AI, tín hiệu đầy đủ được giữ ở chi tiết từng mã và báo cáo từng mã.

### Sửa lỗi

- Phân tích batch bất đồng bộ qua API dùng chung cache xếp hạng ngành concept, tránh nhiều mã trong cùng batch lấy lặp xếp hạng concept toàn thị trường.
- Sửa lỗi chuyển đổi bảng Markdown trong thông báo gán nhầm nội dung phía sau vào sai tiêu đề cột sau ô trống.
- Sửa các lỗi chuẩn hoá khu vực Market Light từ chối `jp`/`kr`, tóm tắt giai đoạn thị trường trong danh sách lịch sử Nhật Hàn truyền nhầm `analysis_phase` và báo cáo thông báo mặc định thiếu `dashboard.phase_decision`.
- Cố định phiên bản Longbridge SDK cài được trong Docker là 0.2.75, và sửa lỗi chủ sở hữu thư mục cache efinance trong image Docker khiến nguồn dữ liệu cổ phiếu A (Trung Quốc) bị hạ cấp.
- Định giá hôm nay của snapshot danh mục đổi sang lấy trước giá realtime với mức đồng thời có giới hạn, giảm timeout khi làm mới trang danh mục Web lúc có nhiều vị thế.
- Sau khi phân tích lại xong ở trang chủ Web tự chuyển sang báo cáo mới nhất của cùng mã, và sửa lỗi trên Windows tài nguyên JS tĩnh của Web/Desktop có thể trả về `text/plain` gây màn hình đen.
- Sửa các lỗi `--serve --schedule` lệch trạng thái với runtime scheduler của Web/API, nhắc nhầm trạng thái bận khi chạy ngay, dựng lại tác vụ định kỳ gây lắng nghe lặp và mất ngữ nghĩa tham số khởi động.
- Sửa lỗi `main.py --serve-only` trên máy cấu hình thấp liên tục khởi động lại do import lười của ứng dụng vượt cửa sổ tự kiểm tra khởi động của uvicorn.
- Sửa lỗi backtest trên Web không truyền khoảng ngày phân tích, mã cổ phiếu chưa chuẩn hoá khiến response thành công nhưng kết quả rỗng, và cung cấp thông tin chẩn đoán cho ứng viên rỗng, thiếu dữ liệu giá và hậu tố không hợp lệ.
- Sửa các lỗi `GENERATION_BACKEND` unsupported bị coi là phản hồi rỗng/fallback template, stdout của `codex_cli` bị tính lặp vào giới hạn đầu ra và ngữ nghĩa fallback JSON schema của phân tích chính bị thoái lui.
- Trong triển khai Docker, khi lưu template Webhook tuỳ chỉnh ở trang Cài đặt Web sẽ escape các placeholder như `$content_json`, và khôi phục lúc chạy, tránh Compose triển khai lại mở rộng thành rỗng.

### Tài liệu

- Bổ sung contract trường xếp hạng ngành concept, hiển thị cột loại ngành/concept trong báo cáo thông báo và sơ đồ độ ổn định nguồn dữ liệu cùng xử lý sự cố.
- Bổ sung MVP suffix-only JP/KR/TW, ma trận lưu/kiểm tra/fallback của `MARKET_REVIEW_REGION`, ranh giới Market Light và ràng buộc quy trình gửi PR.
- Bổ sung ranh giới quyền riêng tư của backend CLI cục bộ, giải thích không phải model offline, giới hạn trạng thái đăng nhập Docker/CI và trạng thái experimental/limited của `codex_cli`.
- Bổ sung giải thích chuỗi request backtest, và cập nhật đồng bộ ví dụ trong `docs/full-guide.md` và `docs/full-guide_EN.md`.

### Kiểm thử

- Thêm/cập nhật các test hồi quy liên quan đến cổ phiếu Đài Loan, tổng kết thị trường JP/KR, GenerationBackend, `codex_cli`, Hermes, CLI cục bộ, runtime scheduler, backtest và xếp hạng ngành concept.
- Tăng cường cô lập `.env` tạm thời của `tests/test_analysis_api_contract.py`, `tests/test_analysis_history.py` và `tests/test_backtest_service.py`, tránh `.env` thật cục bộ làm bẩn test cấu hình hệ thống.

## [3.23.0] - 2026-06-20

### Điểm nổi bật

- feat: DecisionSignal được xuyên suốt từ trích xuất báo cáo, hiển thị Web, phản hồi/đánh giá hậu kiểm, thông báo cảnh báo đến rủi ro danh mục; tín hiệu khuyến nghị AI đi vào một vòng khép kín có thể truy vết.
- feat: Thêm kho tình báo nguồn tin RSS/Atom tuân thủ và NewsNow; phân tích, Agent và tổng kết thị trường có thể tái sử dụng evidence tin tức cục bộ theo kiểu fail-open.
- feat: Thêm MVP phân tích cổ phiếu đơn lẻ Nhật Bản/Hàn Quốc chỉ dựa vào hậu tố, hỗ trợ mã `.T`, `.KS`, `.KQ` lấy giá và ngữ cảnh kỹ thuật qua YFinance.
- feat: Thêm bảng theo dõi mức dùng Token, legacy LLM usage telemetry và message stability audit, tăng khả năng quan sát các lời gọi LLM.
- fix: Sửa các vấn đề ổn định gồm trạng thái live của luồng chạy, tương thích cache/trường của AlphaSift, chẩn đoán ghi chú phát hành, và nhập liệu/hiển thị lịch sử cổ phiếu Nhật-Hàn.

### Tính năng mới

- Sau khi lưu thành công lịch sử phân tích cổ phiếu, hệ thống sẽ best-effort trích xuất tín hiệu quyết định `DecisionSignal` từ báo cáo cuối cùng, tái sử dụng cơ chế khử trùng tín hiệu, tính chất lượng kế hoạch và hợp đồng che dữ liệu nhạy cảm hiện có.
- Thêm trang khuyến nghị AI trên Web, tóm tắt tín hiệu latest active ở trang danh mục, hiển thị tín hiệu trong báo cáo lịch sử và thẻ chi tiết tín hiệu đầy đủ hơn, hiển thị điểm số, độ tin cậy, kế hoạch giá, chất xúc tác, rủi ro và điều kiện vô hiệu.
- Thêm phản hồi người dùng cho DecisionSignal, đánh giá hậu kiểm theo nến ngày ở cấp tín hiệu, API thống kê và hiển thị Web; dùng bảng sidecar outcome/feedback và giữ nguyên hợp đồng của bảng tín hiệu chính.
- Tái sử dụng DecisionSignal cho cảnh báo, thông báo và rủi ro danh mục: cảnh báo khi kích hoạt sẽ liên kết với tín hiệu latest active hoặc tạo tín hiệu alert tối thiểu, thông báo được nối thêm tóm tắt tín hiệu ít nhạy cảm, rủi ro danh mục tổng hợp các tín hiệu active sell/reduce/alert và giữ fail-open.
- Thêm API cấu hình nguồn tin RSS/Atom tuân thủ, kéo dữ liệu, khử trùng, lưu trữ, truy vấn, retention và kiểm tra an toàn cơ bản, làm nền cho kho tình báo tin tức cổ phiếu/thị trường.
- Nguồn tin thêm loại `newsnow`, cấu hình `NEWSNOW_BASE_URL` và endpoint khởi tạo nguồn mặc định `/api/v1/intelligence/sources/defaults`, tích hợp sẵn các nguồn tin nóng tài chính như 财联社 (Cailianshe) nóng, 雪球 (Xueqiu) cổ phiếu nóng, 华尔街见闻 (Wallstreetcn) tin nhanh, 金十数据 (Jin10) và sự kiện 格隆汇 (Gelonghui).
- Phân tích cổ phiếu, phân tích Agent và tổng kết thị trường sẽ đọc kho tin tức/tình báo cục bộ theo kiểu fail-open và đưa liên kết nguồn vào làm ngữ cảnh tin tức và đầu vào evidence.
- Thêm MVP phân tích cổ phiếu Nhật Bản/Hàn Quốc chỉ dựa vào hậu tố: nhập tay mã `.T` / `.KS` / `.KQ` có thể dùng nến ngày và giá gần thời gian thực của YFinance, bổ sung nhận diện thị trường, lịch giao dịch, ngữ nghĩa Prompt, kiểu dữ liệu Web/API và tài liệu ranh giới năng lực.
- Thêm bảng theo dõi mức dùng Token và endpoint `/api/v1/usage/dashboard`, hiển thị tổng số lời gọi LLM, phân tách Prompt/Completion, mức dùng theo model, phân bố loại lời gọi và chi tiết các lời gọi gần nhất.

### Cải tiến

- Bổ sung cho `DecisionSignal` vòng đời mặc định, khử trùng relaxed hẹp cùng nguồn, tự động invalidated tín hiệu active ngược chiều, không cho PATCH hồi sinh trạng thái terminal và trích xuất market phase hints ít nhạy cảm.
- Bổ sung typed API wrapper decision-signals cho Web và test cô lập hợp đồng, đồng thời thu gọn truy vấn khuyến nghị AI của báo cáo lịch sử về trích xuất lười chính xác theo báo cáo.
- Chuỗi nguồn dữ liệu DSA thêm fetcher nến ngày kết nối trực tiếp Tencent, ngắt mạch ngắn hạn theo daily source health, và nâng cấp pin/runtime bridge mặc định của AlphaSift.
- Mặc định bật `DAILY_SOURCE=auto`, ưu tiên Sina snapshot, quote context ở cấp ứng viên và giới hạn timeout/max tokens cho LLM ranking.
- Thêm legacy LLM usage provider/cache telemetry, trường chẩn đoán message HMAC và legacy message stability audit cho phân tích cổ phiếu thông thường, không thay đổi Usage API công khai, prompt hay tham số provider.
- Lựa chọn chiến lược trên di động ở trang hỏi đáp cổ phiếu đổi thành nút bấm mặc định thu gọn; sau khi mở vẫn chọn được nhiều chiến lược và tự thu gọn sau khi gửi, giảm che khuất nội dung hội thoại.

### Sửa lỗi

- Sửa các vấn đề: che dữ liệu nhạy cảm của live SSE trong luồng chạy, thẻ LLM/thông báo giai đoạn sau bị trùng, thẻ tổng hợp nguồn dữ liệu báo thành công quá sớm, sidebar hẹp ở trang chủ Web chèn ép thông tin cổ phiếu, và chẩn đoán chạy bị lẫn nhau khi phân tích cổ phiếu tự sinh ngữ cảnh thị trường.
- Sửa trạng thái rỗng khi EastMoney của chủ đề nóng AlphaSift bị ngắt tạm thời mà không có cache, giữ cache chủ đề nóng khi cập nhật desktop, và tương thích hai trường `leader_stocks` / `stocks`.
- Sửa các vấn đề ở trang khuyến nghị AI trên Web: phân trang khi lọc/cập nhật trạng thái, hiển thị giá vào lệnh một phía trong kế hoạch giá, làm mới tín hiệu latest ở danh mục, render JSON chi tiết an toàn và ngữ nghĩa tương tác của thẻ.
- Chỉ cho phép kích hoạt điền bù lười tín hiệu quyết định khi báo cáo lịch sử có `action` rõ ràng hoặc hành động có thể phân tích được, tránh điền bù sai các chỉ số thống kê như `decision_type=hold` trong trường hợp khuyến nghị không rõ ràng.
- Sửa thiếu sót của #1390 P6 DecisionSignal trong ngữ nghĩa snapshot rủi ro danh mục và hiển thị thông báo tổng hợp mặc định.
- Mặc định vô hiệu tạo nguồn mới qua `/api/v1/intelligence/sources/defaults`, tránh instance NewsNow ví dụ công khai bị bật mặc định; đồng thời thống nhất chi tiết phản hồi 500 chỉ ghi vào log, phản hồi trả thông báo lỗi chung.
- Tự động hoàn thành mã cổ phiếu, kiểm tra đầu vào, hiển thị lịch sử/tác vụ và bộ lọc trên Web được bổ sung mã hậu tố Yahoo Nhật-Hàn, chỉ mục cổ phiếu Nhật-Hàn thông dụng và phân tích mã trần trong rổ cổ phiếu, tránh các trường hợp `000660`, `005930`, `7203.T`, `005930.KS`, `035720.KQ` bị lỗi, rơi nhầm vào ngữ nghĩa cổ phiếu A (Trung Quốc) hoặc lịch sử hiển thị bị tách rời.
- Phân tích cổ phiếu Nhật-Hàn khi thiếu ngữ cảnh lịch sử cục bộ sẽ dùng nến ngày YFinance làm phương án dự phòng để dựng ngữ cảnh K-line và chỉ báo kỹ thuật, tránh báo cáo nói sai rằng dữ liệu giá cốt lõi và dữ liệu kỹ thuật của cổ phiếu Nhật/Hàn không khả dụng.
- Khi tạo ghi chú phát hành mà truy vấn tác giả PR thất bại, vẫn giữ suy giảm (fallback) và xuất warning kèm số PR và loại ngoại lệ, giúp chẩn đoán lỗi token, quyền, mạng hoặc GitHub API.

### Tài liệu

- README, hướng dẫn đầy đủ và tài liệu hỗ trợ thị trường bổ sung ví dụ cổ phiếu Nhật/Hàn (`7203.T`, `005930.KS`), và nêu rõ `.T/.KS/.KQ` hiện là MVP chỉ dùng YFinance.
- Thêm tài liệu chuyên đề về tín hiệu quyết định DecisionSignal, bổ sung trường/API/Web/thông báo cảnh báo/rủi ro danh mục/đánh giá hậu kiểm, che dữ liệu nhạy cảm, hướng dẫn di chuyển và rollback, và thu gọn ranh giới hiển thị i18n trên Web.
- Bổ sung ranh giới di chuyển và quay lui của AlphaSift: nêu rõ ngữ nghĩa ghi đè tường minh của `ALPHASIFT_INSTALL_SPEC`, ranh giới tương thích giữa `requirements.txt + DEFAULT_ALPHASIFT_INSTALL_SPEC` và runtime.
- Bổ sung tài liệu nền tảng nguồn tin, giải thích cấu hình `NEWS_INTEL_*`, khuyến nghị tự triển khai NewsNow, ranh giới không thay đổi model/provider/base URL, và đường quay lui khi vô hiệu hoặc xoá biến nguồn tình báo.

### Kiểm thử

- Thêm/cập nhật độ phủ hồi quy cho service DecisionSignal, trích xuất, phản hồi/hậu kiểm, tóm tắt, tài liệu, thông báo, cảnh báo, rủi ro danh mục, hiển thị Web và label.
- Thêm/cập nhật test cho service nguồn tình báo RSS/Atom / NewsNow, API, kiểm tra an toàn, tích hợp phân tích và tương thích cấu hình.
- Thêm/cập nhật test nhận diện thị trường Nhật-Hàn, chỉ mục cổ phiếu, dự phòng giá YFinance, tự động hoàn thành trên Web và kiểm tra đầu vào.
- Thêm/cập nhật hồi quy liên quan đến LLM usage, luồng chạy, AlphaSift, tạo ghi chú phát hành và tương tác trên di động.


## [3.22.0] - 2026-06-13

### Điểm nổi bật

- feat: Thêm lưu trữ và API độc lập cho DecisionSignal, API snapshot luồng chạy và giao diện luồng chạy trên Web, bổ sung trường có cấu trúc cho hành động khuyến nghị và chuỗi hiển thị lịch sử/backtest.
- feat: Chuỗi chủ đề nóng AlphaSift nâng cấp lên hợp đồng mới, hỗ trợ bảng xếp hạng chủ đề nóng, chi tiết chủ đề, lộ trình lan toả, chi tiết cổ phiếu khái niệm, cache và nguồn dữ liệu dự phòng.
- feat: Phân tích cổ phiếu mặc định chèn tóm tắt bối cảnh thị trường trong ngày, và làm mềm khuyến nghị mua mạnh tay khi thị trường rủi ro cao/đang thoái trào.
- fix: Sửa các vấn đề ổn định gồm ngữ cảnh mã khi hỏi tiếp từ lịch sử trong trang hỏi đáp cổ phiếu, khớp mã tương đương trong danh sách theo dõi, lọc tin tức chất lượng thấp, che dữ liệu nhạy cảm trong luồng chạy và hiển thị chi tiết chủ đề nóng AlphaSift.

### Tính năng mới

- Thêm lưu trữ, Repository, Service độc lập cho `DecisionSignal` và API `/api/v1/decision-signals`, hỗ trợ khử trùng theo nguồn/thị trường/mã/hành động/kỳ hạn/giai đoạn, truy vấn, gia hạn, cập nhật trạng thái, hết hạn lười, lọc theo danh mục và che thông tin nhạy cảm.
- Thêm API snapshot luồng chạy cho tác vụ phân tích và báo cáo lịch sử, cung cấp hợp đồng thống nhất gồm lanes, nodes, edges, events, summary, và dựng luồng dữ liệu/luồng thông tin đã che nhạy cảm từ hàng đợi tác vụ, chẩn đoán chạy và overview của AnalysisContextPack.
- Web bổ sung lối vào giao diện luồng chạy cho tác vụ đang chạy, báo cáo lịch sử và báo cáo tổng kết thị trường, hỗ trợ xem tóm tắt chạy, nút topology, luồng sự kiện và chi tiết chẩn đoán cơ bản.
- Thêm chuỗi chủ đề nóng AlphaSift: backend cung cấp API `/api/v1/alphasift/hotspots` và `/api/v1/alphasift/hotspots/{topic}`, trang lọc cổ phiếu trên Web thêm khu vực chủ đề nóng, hỗ trợ xem lộ trình lan toả và cổ phiếu khái niệm.

### Cải tiến

- Phân tích cổ phiếu thêm tóm tắt bối cảnh thị trường tái sử dụng theo ngày/thị trường; Prompt của Pipeline thông thường và phân tích Agent có thể đọc bối cảnh thị trường ít nhạy cảm; thêm cấu hình `DAILY_MARKET_CONTEXT_ENABLED` mặc định bật, người dùng vẫn có thể tắt tường minh.
- Phân tích cổ phiếu và hiển thị lịch sử/backtest thêm trường hành động khuyến nghị tám trạng thái tuỳ chọn `action` / `action_label`, giữ văn bản tự do `operation_advice` và chỉ số thống kê `decision_type=buy|hold|sell`.
- Bổ sung typed API wrapper decision-signals cho Web và test cô lập hợp đồng, tạm thời chưa tích hợp vào UI.
- Hoàn thiện ngữ cảnh log runtime, bổ sung logger name, nguồn kích hoạt, thống kê thị trường và trạng thái chuỗi lấy trước giá thời gian thực, giúp chẩn đoán các đường lập lịch, API, Bot và suy giảm (fallback) nguồn dữ liệu.
- Trang quản lý danh mục thêm lối vào xoá tài khoản danh mục, tái sử dụng endpoint xoá mềm tài khoản hiện có; tài khoản tạo nhầm sẽ bị ẩn khỏi danh sách mặc định, snapshot, rủi ro, lối vào nhập liệu và danh sách sự kiện, nhưng không xoá vật lý lịch sử giao dịch.
- Khoá phụ thuộc AlphaSift cập nhật lên `d038c52c468543726fc1fd830b53c27d3f09d6da`, và bổ sung thích ứng runtime DSA và Web cho last-good snapshot mới, lịch sử nến ngày, provider cache ngành/khái niệm, bảng xếp hạng hotspot, lộ trình lan toả chủ đề, chi tiết cổ phiếu khái niệm, cache chủ đề nóng thành công lần trước và metadata post-analysis.
- Đọc chủ đề nóng AlphaSift mặc định ưu tiên cache thành công lần trước, chỉ làm mới thủ công mới kéo dữ liệu thời gian thực và ghi đè cache; khi kéo thời gian thực thất bại sẽ cố gắng quay về cache cũ.
- Khu vực chủ đề nóng AlphaSift đổi sang mặc định thu gọn, chỉ đọc chi tiết sau khi mở và chọn một chủ đề cụ thể; lộ trình lan toả đổi sang dạng dòng thời gian có mốc thời gian, cổ phiếu khái niệm có thể bấm để vào trang chủ và khởi chạy phân tích ngay.
- Chuỗi dữ liệu chủ đề nóng AlphaSift tái sử dụng cùng một snapshot biến động ngành của 东方财富 (EastMoney), và suy ra điểm xu hướng, điểm duy trì, giai đoạn và mẫu cổ phiếu dẫn dắt từ mức tăng/giảm thực, số lần biến động và cổ phiếu xuất hiện thường xuyên.
- Khi làm mới chủ đề nóng AlphaSift mà tầng hợp đồng trả về ít dữ liệu hoặc thiếu trường then chốt, chuyển sang dùng bảng xếp hạng biến động ngành EastMoney kết nối trực tiếp của DSA, bỏ qua cache chủ đề nóng cục bộ ít hơn 3 mục, và bổ sung các trường dự phòng của ngành.
- Thẻ chủ đề nóng AlphaSift đổi sang bố cục nhiều cột gọn hơn, danh sách cổ phiếu khái niệm đổi sang nút “Phân tích” riêng để kích hoạt phân tích cổ phiếu; chi tiết ưu tiên gộp cổ phiếu thành phần EastMoney, phân tích từ 同花顺 (THS) và cổ phiếu dẫn dắt dự phòng từ biến động ngành, rồi tổng hợp dòng thời gian lan toả theo ngày.
- Chi tiết chủ đề nóng AlphaSift thêm cache đĩa 30 phút phía DSA, khi mở lại cùng chủ đề sẽ tái sử dụng dòng thời gian lan toả và chi tiết cổ phiếu khái niệm; sự kiện chủ đề chỉ hiển thị nguồn thực như dòng thời gian hợp đồng AlphaSift, tóm tắt THS, tìm kiếm tin tức đã cấu hình hoặc biến động ngành EastMoney.
- Chất xúc tác tin tức của chủ đề nóng AlphaSift đổi sang hiển thị dạng tóm tắt: khi đã cấu hình LLM sẽ ưu tiên nén thành một câu tóm tắt chất xúc tác của chủ đề; khi chưa cấu hình hoặc gọi thất bại sẽ quay về tóm tắt ngắn cục bộ.
- Danh sách chủ đề nóng AlphaSift thêm tuỳ chọn lấy trước chi tiết `include_details`; Web mặc định mang về hàng loạt lộ trình lan toả và cổ phiếu khái niệm của các chủ đề Top cùng danh sách chủ đề nóng và tái sử dụng cache bộ nhớ ở frontend; chất xúc tác tin tức khi LLM không khả dụng chuyển sang tổng hợp sự kiện cục bộ.
- Cải tạo hành vi khởi động `main.py --webui-only`: nếu cổng lắng nghe của FastAPI đã bị chiếm, sẽ fail-fast ngay khi khởi động, ném lỗi rõ ràng và thoát.

### Sửa lỗi

- Các câu hỏi tiếp theo sau khi vào trang hỏi đáp cổ phiếu từ báo cáo lịch sử sẽ luôn mang theo mã hiện tại; khi quay lại hoặc tải lại phiên hiện có có thể khôi phục mã hiện tại cơ bản từ tin nhắn lịch sử, và backend chặn việc gọi công cụ sai cổ phiếu, đoạn mã sàn giao dịch và viết tắt chỉ báo bị định tuyến nhầm khi chưa chuyển mã một cách rõ ràng.
- Thêm và xoá cổ phiếu khỏi danh sách theo dõi khớp theo mã tương đương cho các biến thể cổ phiếu Hồng Kông và cổ phiếu Mỹ viết hoa/thường, tránh `00700`, `HK00700`, `00700.HK` hoặc `aapl`, `AAPL` bị nhận nhầm là các mã khác nhau.
- Siết chặt legacy fallback của hành động khuyến nghị: các diễn đạt phủ định/né tránh, ngữ cảnh tài chính tiếng Trung, `buy or sell`, văn bản mơ hồ có nhiều guard và từ ghép tiếng Anh không còn bị render nhầm thành action badge; khi có `action` có cấu trúc, các lối vào như backtest/xu hướng lịch sử hiển thị nhãn action theo ngôn ngữ giao diện.
- Tìm kiếm tin tức cổ phiếu và tình báo đa chiều thêm bộ lọc chấp nhận không phụ thuộc tên miền sau khi sắp xếp theo độ liên quan, loại bỏ trang rác như trang tải về/gói cài đặt/đánh giá ứng dụng và dịch vụ người lớn/mại dâm, đồng thời loại bỏ các mục điền nền `score=0` khi cùng lô đã có ứng viên mã/ngành hợp lệ.
- Sửa lỗi snapshot luồng chạy của báo cáo lịch sử trả về 500 khi timestamp sự kiện lẫn lộn múi giờ.
- Sửa lỗi sự kiện live SSE của luồng chạy không tái sử dụng quy tắc che nhạy cảm đệ quy của tầng snapshot, tránh các trường chẩn đoán nhạy cảm như đường dẫn cục bộ, prompt/raw response, header proxy bị lộ trong thời gian ngắn trước khi refetch.
- Tải mặc định chủ đề nóng AlphaSift khi không có cache và tầng thích ứng cũ thiếu module `alphasift.hotspot` sẽ trả về trạng thái rỗng, không còn hiển thị AlphaSift chưa sẵn sàng ngay khi mở trang lọc cổ phiếu; làm mới thủ công vẫn nhắc cần cập nhật phụ thuộc.
- Bổ sung dự phòng tên cột cho lộ trình lan toả THS: khi `stock_board_concept_summary_ths` trả về thiếu cột, chỉ bỏ qua việc làm giàu từ nguồn đó, không ảnh hưởng đến phản hồi API chi tiết chủ đề nóng.
- Đóng gói phát hành desktop đổi sang dùng probe runtime của file thực thi đã đóng băng để kiểm tra `alphasift.dsa_adapter`, tránh trường hợp macOS PyInstaller nhúng module vào file thực thi khiến quét hệ thống tệp/zip đánh giá nhầm là thiếu.
- Hiển thị chi tiết chủ đề nóng AlphaSift đổi sang ưu tiên dùng `route` đã hợp nhất ở backend, tránh `timeline` cũ ghi đè tóm tắt tin tức/LLM; khi làm mới thủ công bảng xếp hạng chủ đề nóng sẽ đồng thời bỏ qua cache chi tiết của cùng chủ đề.

### Tài liệu

- README và README tiếng Trung phồn thể bổ sung liên kết video hướng dẫn ở lối vào bắt đầu nhanh, và đổi văn bản lối vào ứng dụng desktop thành hướng dẫn cấu hình ứng dụng.
- Bổ sung `docs/alphasift-integration.md`: nêu rõ nguồn commit khoá của AlphaSift, ranh giới hợp đồng Hotspot, ngữ nghĩa tương thích LLM/LiteLLM và đường quay lui khi tắt công tắc.
- Bổ sung phạm vi runtime, ranh giới tương thích, căn cứ ngữ nghĩa chính thức và hướng dẫn rollback phát hành thông thường cho #1381.

### Kiểm thử

- Phủ runtime backend và kiểm chứng tương thích của #1381: `tests/test_main_schedule_mode.py`, `tests/test_pipeline_daily_market_context.py`, `tests/test_daily_market_context.py`, `tests/test_daily_market_context_guardrail.py`, `tests/test_agent_executor.py`, `tests/test_config_env_compat.py`, `tests/test_config_registry.py` và `apps/dsa-web/tests/system_config_i18n.test.ts`.
- Thêm/cập nhật hồi quy backend AlphaSift: `python -m pytest tests/test_alphasift_api.py -q`, `python -m pytest tests/test_docker_entrypoint.py -q`, `python -m pytest tests/test_main_schedule_mode.py -q -k "start_api_server_fails_before_thread_when_port_is_busy"`.

## [3.21.0] - 2026-06-07

### Điểm nổi bật

- feat: Thêm chuyển đổi ngôn ngữ giao diện Trung/Anh cho Web UI và chế độ thông báo Feishu App Bot, cải thiện trải nghiệm cho triển khai nhiều người dùng và kịch bản thông báo doanh nghiệp.
- feat: Báo cáo tổng kết thị trường, lối vào lịch sử và cột cổ phiếu tiếp tục được thu gọn về dữ liệu có cấu trúc và render Markdown/GFM thống nhất; lối vào kích hoạt thủ công qua Web/API không còn bị gate ngày giao dịch chặn ngắn mạch.
- feat: Chuỗi lọc cổ phiếu AlphaSift đổi sang tác vụ nền có thể khôi phục, đồng thời hoàn thiện DSA LLM runtime bridge, cài đặt sẵn tầng thích ứng mặc định và hồi quy tương thích.
- fix: Sửa các vấn đề tiếng Trung còn sót trong giao diện tiếng Anh, hiển thị chẩn đoán, hiển thị biến môi trường runtime, health check, đường dẫn cập nhật desktop, đọc biến của workflow và nhiều vấn đề bố cục hẹp trên Web.

### Tính năng mới

- WebUI thêm trạng thái ngôn ngữ giao diện độc lập và lối vào chuyển đổi Trung/Anh, bao phủ văn bản điều hướng chính, trang chủ, đăng nhập, trang cài đặt và các control chung; ngôn ngữ UI tách khỏi `report_language`, không ghi đè chuỗi ngôn ngữ báo cáo.
- Thông báo Feishu thêm chế độ bot ứng dụng (App Bot), hỗ trợ cấu hình qua `FEISHU_APP_ID` / `FEISHU_APP_SECRET` / `FEISHU_CHAT_ID`, không cần tạo thêm bot tuỳ chỉnh.
- Báo cáo tổng kết thị trường trên Web thêm giao diện hiển thị chuyên dụng; lối vào lịch sử và kết quả tức thời ở trang chủ thống nhất dùng render Markdown/GFM và ẩn các module dành riêng cho cổ phiếu đơn lẻ.
- Tổng kết thị trường thêm `market_review_payload` có cấu trúc; Web, chi tiết lịch sử và thông báo thống nhất render dựa trên dữ liệu có cấu trúc, đồng thời giữ hiển thị tương thích Markdown.
- Thêm tab lọc cổ phiếu AlphaSift mặc định tắt, điều khiển tường minh qua `ALPHASIFT_ENABLED`, và giữ `/install` làm đường sửa chữa tường minh.

### Cải tiến

- Lối vào kích hoạt thủ công tổng kết thị trường qua Web/API không còn bị bỏ qua do kiểm tra ngày giao dịch hoặc thị trường liên quan nghỉ; tác vụ định kỳ, chạy thủ công GitHub Actions và lối vào mặc định CLI vẫn giữ gate ngày giao dịch như cũ.
- Lọc cổ phiếu AlphaSift trên Web đổi sang gửi tác vụ nền và thăm dò trạng thái, thêm hiển thị trạng thái tác vụ có thể khôi phục, tránh request dài của trình duyệt bị timeout khi snapshot bên ngoài, giá hoặc LLM chậm.
- API và tầng service lọc cổ phiếu AlphaSift được hội tụ về `AlphaSiftService`, endpoint chỉ nhận tham số định tuyến và ánh xạ lỗi.
- Cầu nối tương thích LLM runtime giữa AlphaSift và DSA đổi sang tiêm lúc gọi, giữ chuỗi ngữ nghĩa `provider/model/base_url/custom headers/fallback`, không di chuyển dữ liệu lưu trữ.
- Sidebar trang chủ Web không còn hiển thị riêng tập lịch sử tổng kết thị trường; tổng kết thị trường mới nhất được gộp vào cột cổ phiếu dưới dạng `MARKET`, sắp xếp theo thời gian phân tích gần nhất, và tái sử dụng khả năng chọn, xoá, xem báo cáo đầy đủ và xu hướng lịch sử của cột cổ phiếu.
- Báo cáo thông báo nhiều cổ phiếu hội tụ giai đoạn thị trường thành một dòng `市场状态` (trạng thái thị trường) dưới phần tổng quan, không còn lặp lại chất lượng dữ liệu và chi tiết giới hạn dưới tóm tắt của từng cổ phiếu.
- Việc dựng phản hồi lỗi API được hội tụ về helper dùng chung, giữ nguyên hình dạng error envelope hiện có và giảm code trùng lặp ở endpoint.
- Thêm warning runtime khi WebUI bind địa chỉ công khai hoặc CORS mở hoàn toàn mà chưa bật xác thực quản trị viên; chỉ tăng khả năng quan sát, không chặn khởi động, không ghi đè cấu hình.
- Khởi tạo cơ sở dữ liệu thêm bảng đánh dấu baseline `schema_migrations` và bản ghi idempotent, dùng để theo dõi tiến hoá schema về sau; không di chuyển, không dọn dẹp, không ghi đè dữ liệu bảng nghiệp vụ hiện có.
- #1386 P6 tái sử dụng giai đoạn thị trường và tóm tắt công khai của AnalysisContextPack để liên kết hiển thị cảnh báo, phân tích thủ công danh mục, lịch sử, backtest và thông báo, không thêm migration cơ sở dữ liệu.

### Sửa lỗi

- Giao diện tiếng Anh trên Web bổ sung bản địa hoá văn bản liên quan đến backtest, rủi ro danh mục và quy tắc cảnh báo, tránh bộ lọc, nút bấm và nhãn enum tiếng Trung còn sót trong chế độ tiếng Anh.
- Các chiều phân tích tổ chức và kỳ vọng kết quả kinh doanh trong tìm kiếm tình báo tổng hợp đổi sang dùng cửa sổ request provider 180 ngày, tránh cửa sổ tin tức ngắn mặc định bỏ sót các tài liệu tài chính có tính chu kỳ như báo cáo tài chính, báo cáo nghiên cứu.
- Cột cổ phiếu và thẻ lịch sử trên Web ở bố cục hẹp không còn để nhãn giai đoạn thị trường che khuất tên cổ phiếu.
- Câu hỏi tiếp theo dạng văn bản tự do trong trang hỏi đáp cổ phiếu không còn nhận nhầm các viết tắt tài chính như TTM, PE, YOY thành mã cổ phiếu mới.
- [fix] Workflow phân tích hằng ngày trên GitHub Actions khi đọc địa chỉ instance SearXNG tự triển khai hỗ trợ ưu tiên Variables, dự phòng bằng Secrets; sửa lỗi URL không có hiệu lực khi chỉ cấu hình Variables.
- Trạng thái được chọn của thanh điều hướng bên trái trên Web/desktop đổi sang dùng border, tránh thanh chỉ báo dọc màu xanh tràn ra ngoài biên sidebar; độ rộng sidebar khi mở 116px -> 136px, thêm chế độ rail thu gọn.
- Thư mục cài đặt khi tự động cập nhật trên desktop Windows không còn được thêm dấu nháy trước, tránh đường dẫn có khoảng trắng kích hoạt hộp thoại hệ thống “thiếu shortcut / không tìm thấy Daily Stock Analysis.exe” khi tự cài đặt.
- Đường phân tích Agent tái sử dụng ngữ cảnh phân tích nến ngày đã lưu vào cơ sở dữ liệu trước khi sinh overview của AnalysisContextPack, tránh vẫn hiển thị `daily_bars_missing` dù nến ngày đã lấy thành công.
- Sửa đánh giá tính khả dụng của `breadth` có cấu trúc trong tổng kết thị trường: khi thị trường không hỗ trợ hoặc lấy dữ liệu thất bại thì không gửi `breadth`, frontend hiển thị “暂无数据” (chưa có dữ liệu), tránh giá trị 0 gây hiểu lầm.
- Hành vi ngôn ngữ của tổng kết thị trường tuân theo `report_language` toàn cục, và bản địa hoá nhãn thị trường cùng bản kế hoạch chiến lược trong kịch bản cổ phiếu Mỹ tiếng Trung, tránh lẫn đoạn chiến lược tiếng Anh.
- Trang cài đặt Web trong Docker khi đọc cấu hình mà file `.env` đang dùng thiếu mục sẽ quay về hiển thị biến môi trường cùng tên được tiêm lúc khởi động, đồng thời bổ sung tài liệu làm rõ ranh giới mount liên quan.
- Chẩn đoán chạy ở trang báo cáo sẽ phân biệt giữa nguồn dữ liệu lấy thành công và việc đi vào đầu vào phân tích LLM; khu vực tin tức liên quan được đánh dấu là tin tức bổ sung/tìm kiếm sau của trang báo cáo, tránh hiểu nhầm lẫn nhau với trạng thái khối dữ liệu đầu vào.
- Health check ở đường dẫn gốc `/health` giờ luôn trả về JSON, tránh fallback Web tĩnh nuốt mất probe sức khoẻ; `/api/health` và `/api/v1/health` tiếp tục giữ tương thích.
- Khi `ALPHASIFT_ENABLED` tắt sẽ không kích hoạt tiêm runtime `alphasift`; khi bật sẽ ưu tiên tái sử dụng cấu hình DSA/provider đã có và tiêm biến runtime `LITELLM_*` và `LLM_*`.
- Bổ sung kiểm chứng đường tương thích và chuỗi quay lui cho base URL, `extra_headers` và `LITELLM_FALLBACK_MODELS` trong kịch bản openai-compatible.
- Chuỗi đóng gói desktop/image giữ việc cài đặt sẵn tầng thích ứng AlphaSift nhất quán với runtime, tránh phụ thuộc vào `pip install` như cách sửa lỗi trên môi trường thật.

### Tài liệu

- Nêu rõ chuyển đổi ngôn ngữ UI của Issue #777 dùng `UiLanguageContext` + `uiText` trong repo, key lưu trữ là `dsa.uiLanguage`, và bổ sung hướng dẫn nghiệm thu trực quan tương ứng.
- Nêu rõ chuỗi hiển thị tổng kết thị trường, payload có cấu trúc, hành vi ngôn ngữ, khác biệt gate ngày giao dịch và ranh giới rollback.
- Bổ sung ranh giới quay lui của các key tương thích LLM / LiteLLM trong ngữ cảnh hiển thị và kiểm tra ở Settings, giải thích không ghi đè, không di chuyển, không dọn dẹp cấu hình provider/model/base URL đã lưu của người dùng.
- Bổ sung phạm vi bao phủ của bản sửa chỉ số chẩn đoán chạy #1602, giải thích chỉ thống nhất chỉ số đầu vào và hiển thị, cách rollback là rollback phát hành thông thường.
- Nêu rõ tài liệu, ranh giới di chuyển và rollback của AnalysisContextPack P6, và đồng bộ `SAVE_CONTEXT_SNAPSHOT` hiện có vào `.env.example`, sổ đăng ký cấu hình, trợ giúp cài đặt Web và hướng dẫn đầy đủ.
- Bổ sung lối vào, di chuyển, rollback và mô tả hiển thị cho người dùng của phân tích trước phiên/trong phiên/sau phiên #1386 P7.
- Thêm điểm căn cứ tương thích chính thức cho AlphaSift runtime bridge, nêu rõ provider/model/base_url/extra_headers/fallback và ranh giới quay lui.

### Kiểm thử

- Phía Web chạy `npm run lint`, `npm run build`, Vitest liên quan và lệnh smoke; khi chưa đặt `DSA_WEB_SMOKE_PASSWORD` thì các case smoke bị skip theo thiết kế.
- Runtime test Web khai báo Node `>=20.19.0 <27` và npm `>=10`, đồng thời bổ sung dự phòng localStorage trong test để Vitest ổn định.
- Bổ sung kiểm chứng tĩnh cho AlphaSift runtime bridge và script đóng gói, bao phủ `LLM_CHANNELS`, `LITELLM_FALLBACK_MODELS`, `alphasift.dsa_adapter`, `--collect-all alphasift`.

### chore

- Xoá các tài sản ảnh chụp màn hình lọt vào repo theo quy trình nghiệm thu issue / PR, và nêu rõ bằng chứng ảnh chụp dùng một lần phải được giữ trong mô tả PR, bình luận, tệp đính kèm hoặc artifact, không được merge vào repo dưới dạng tệp.

## [3.20.0] - 2026-06-03

### Điểm nổi bật

- feat: Thêm lối vào lọc cổ phiếu AlphaSift, tự động cài đặt và tầng thích ứng ổn định, hỗ trợ chạy chiến lược trên Web, hiển thị xếp hạng lại bằng LLM và bật có kiểm soát (mặc định tắt).
- feat: Hoàn thiện khả năng hiển thị lịch sử cổ phiếu, hàng đợi danh sách theo dõi, giai đoạn thị trường và AnalysisContextPack, tăng cường năng lực ngữ cảnh có cấu trúc của báo cáo Web và API.
- feat: Model mặc định của MiniMax nâng cấp lên `MiniMax-M3`, đồng thời bổ sung giá, preset và độ phủ test liên quan.
- fix: Sửa các vấn đề ổn định gồm health check, cập nhật desktop Windows và mã hoá ký tự khi chạy lần đầu, secid nến ngày ETF, kiểm tra LLM base_url và đánh giá nhầm ngữ cảnh nến ngày của Agent.

### Tính năng mới

- Thêm tab lọc cổ phiếu AlphaSift mặc định tắt; sau khi bật qua `ALPHASIFT_ENABLED` sẽ đọc chiến lược và chạy lọc cổ phiếu thông qua tầng thích ứng ổn định.
- Sidebar trái trang chủ Web đổi thành cột cổ phiếu, hiển thị khử trùng theo mã, tổng kết thị trường được ghim lên đầu, bấm vào cổ phiếu để tải báo cáo mới nhất, hỗ trợ chuẩn hoá và gộp khử trùng theo biến thể mã (.SZ/.SH/.SS). Giữ lối vào chọn tất cả, xoá hàng loạt và xác nhận xoá; thêm API xoá hàng loạt theo mã cổ phiếu `DELETE /api/v1/history/by-code/{stock_code}`.
- Sidebar phải của chi tiết báo cáo thêm lối vào thao tác danh sách theo dõi, hỗ trợ xem cổ phiếu hiện tại có trong hàng đợi theo dõi hay không, thêm hoặc gỡ bằng một lần bấm; báo cáo tổng kết thị trường không hiển thị thao tác này.
- Phía trên vùng nhập liệu của trang hỏi đáp cổ phiếu thêm nút thao tác danh sách theo dõi; sau khi người dùng gửi tin nhắn chứa mã cổ phiếu sẽ tự động hiển thị lối vào thêm vào/xoá khỏi danh sách theo dõi.
- Trang báo cáo Web thêm lối vào ngăn kéo xu hướng lịch sử cùng mã; tóm tắt danh sách lịch sử bổ sung các trường xu hướng, tóm tắt, model và giá tại thời điểm phân tích, hỗ trợ xem lịch sử phân tích theo cổ phiếu hiện tại và tải thêm.
- Overview ít nhạy cảm của AnalysisContextPack P4 được tích hợp vào chi tiết lịch sử, phản hồi phân tích đồng bộ, trạng thái tác vụ completed và trang báo cáo Web, hiển thị trạng thái khối dữ liệu, nguồn, lý do thiếu và tóm tắt suy giảm (fallback).
- #1386 P5 thêm hàng rào quyết định trong phiên `dashboard.phase_decision` cho báo cáo phân tích cổ phiếu, và trước khi lưu lịch sử sẽ giới hạn kết luận mua/bán trong phiên có độ tin cậy cao theo giai đoạn thị trường và chất lượng dữ liệu.
- #1386 P4a thêm tham số API `analysis_phase=auto|premarket|intraday|postmarket`, và truyền giai đoạn được yêu cầu qua accepted của tác vụ bất đồng bộ, status trong bộ nhớ, list, SSE và pipeline phân tích.
- #1386 P4b trang báo cáo Web thêm nhãn giai đoạn thị trường cuối cùng, bảng tác vụ hiển thị giai đoạn được yêu cầu, và tái sử dụng tóm tắt chất lượng dữ liệu ít nhạy cảm của AnalysisContextPack.
- Nâng cấp danh sách model của kênh MiniMax: thêm `MiniMax-M3` và đặt làm mặc định, theo tài liệu OpenAI-compatible chính thức hỗ trợ ngữ cảnh đầu vào 1M (dự án đăng ký thận trọng theo bậc giá `<=512K`: context_window 512K, `max_tokens` 128K, tương ứng $0.6/M đầu vào, $2.4/M đầu ra; bậc giá đầu vào >512K chưa được mô hình hoá), giữ `MiniMax-M2.7` và `MiniMax-M2.7-highspeed`, và giữ mục giá legacy `MiniMax-M2.5` để tương thích ước tính chi phí của cấu hình người dùng hiện có. Model preset và giá MiniMax ở trang cài đặt Web được làm mới theo M3.
- Thêm hợp đồng nội bộ AnalysisContextPack P1 và test tuần tự hoá có che nhạy cảm.
- Tóm tắt ít nhạy cảm về giai đoạn thị trường được tích hợp vào report metadata của chi tiết lịch sử, phản hồi phân tích đồng bộ và trạng thái tác vụ completed.

### Cải tiến

- Kiểm tra cấu hình khi chạy lần đầu bổ sung chẩn đoán thiếu AI Key, STOCK_LIST rỗng, các trường đi theo cặp của Telegram/email và tiền tố URL của Webhook.
- Lối vào lọc cổ phiếu AlphaSift trong sidebar Web được chuyển xuống dưới “Hỏi đáp cổ phiếu”, gần với workflow Agent/hỗ trợ nghiên cứu.
- Giai đoạn build image Docker cài đặt sẵn tầng thích ứng AlphaSift mặc định, giống gói phát hành desktop, tránh cài đặt thêm lúc runtime.
- Lọc cổ phiếu AlphaSift đổi sang phụ thuộc vào interface ổn định `alphasift.dsa_adapter`; danh sách chiến lược trên Web do AlphaSift cung cấp động, không còn hardcode ở frontend.
- Trang lọc cổ phiếu AlphaSift bổ sung Run ID, số snapshot, số lượng sau lọc, chi tiết nhân tố và rủi ro; khi mở rộng ứng viên sẽ hiển thị chi tiết thực, và tạm thời chỉ mở cho thị trường cổ phiếu A (Trung Quốc) đang được hỗ trợ.
- Trang cài đặt Web thêm thẻ công tắc lọc cổ phiếu AlphaSift, có thể bật hoặc tắt tab lọc cổ phiếu trực tiếp.
- Khi bật lọc cổ phiếu AlphaSift sẽ chuyển `ALPHASIFT_ENABLED` trước rồi kiểm tra tính khả dụng của tầng thích ứng; nếu thiếu sẽ tự gọi endpoint cài đặt có kiểm soát, không còn yêu cầu người dùng bấm cài đặt thêm.
- Khi AlphaSift đã bật nhưng thiếu tầng thích ứng, danh sách chiến lược và endpoint lọc cổ phiếu sẽ tuần tự hoá việc tự cài đặt từ nguồn đã khoá, và buộc cài lại để ghi đè gói `alphasift` phiên bản cũ.
- Trang lọc cổ phiếu AlphaSift gộp các thông báo fallback nguồn snapshot bị trùng, và giữ logic nguồn snapshot ưu tiên Tushare của chính AlphaSift.
- Trang lọc cổ phiếu AlphaSift hiển thị warning/source error/parse error khi xếp hạng lại bằng LLM bị suy giảm (fallback), và tránh hiển thị nhầm điểm nhân tố cục bộ thành đánh giá của LLM.
- Trang cài đặt Web không còn hiển thị lặp `ALPHASIFT_ENABLED` như một mục cấu hình nguồn dữ liệu thông thường; giá trị này chỉ là trạng thái lưu trữ phía sau nút “Bật lọc cổ phiếu”.
- Khi AlphaSift tắt sẽ ẩn lối vào điều hướng “Lọc cổ phiếu” bên trái trên Web, tránh gây hiểu lầm cho người dùng chưa bật.
- Bổ sung logic hiển thị chiến lược tuỳ chỉnh của lọc cổ phiếu AlphaSift, tránh hiển thị nhầm “Đa nhân tố cân bằng” khi không khớp mục preset nào.
- Thêm endpoint GET /api/v1/history/stocks trả về danh sách cổ phiếu không trùng lặp, nhóm theo code; thêm các endpoint GET /api/v1/stocks/watchlist, POST /api/v1/stocks/watchlist/add, POST /api/v1/stocks/watchlist/remove hỗ trợ thêm/xoá/truy vấn hàng đợi danh sách theo dõi. Việc đọc ghi STOCK_LIST giữ nguyên, không tự động chuẩn hoá; khi add/remove sẽ so sánh sau chuẩn hoá để xác định biến thể mã tương đương.
- Thêm hook useWatchlist để quản lý thống nhất trạng thái frontend của hàng đợi danh sách theo dõi, tái sử dụng mục cấu hình STOCK_LIST của SystemConfigService để lưu trữ bền vững.
- AnalysisContextPack P5 thêm chấm điểm chất lượng dữ liệu, trạng thái `fetch_failed`, khối giới hạn dữ liệu trong Prompt và hiển thị chất lượng ít nhạy cảm trên Web.
- #1386 P2-full bổ sung ràng buộc chéo giữa giai đoạn thị trường và dữ liệu bị suy giảm (fallback) vào giới hạn dữ liệu trong Prompt của AnalysisContextPack, và sửa nhãn giá theo giai đoạn của Prompt phân tích tiếng Trung.
- Đường gửi mặc định của báo cáo thông báo khôi phục logic chuyển đổi tương thích kênh và chia đoạn hiện có; năng lực renderer mới chỉ được giữ làm nền tảng mở rộng trong tương lai.
- Khi ngành liên quan thiếu dữ liệu loại sẽ đổi sang hiển thị tên ngành trên một dòng, tránh sinh bảng ngành toàn cột `N/A`.
- Tối ưu phân cấp thông tin ở trang chi tiết báo cáo Web, chuyển khối dữ liệu đầu vào và chẩn đoán chạy xuống dưới nội dung chính thành thông tin phụ trợ dạng thu gọn.
- Phân tích trong phiên bổ sung thời gian lấy giá thời gian thực, thời gian provider, các đánh dấu stale, fallback và partial/estimated, để AnalysisContextPack ánh xạ giới hạn dữ liệu đầu vào.

### Sửa lỗi

- Đường phân tích Agent tái sử dụng ngữ cảnh phân tích nến ngày đã lưu vào cơ sở dữ liệu trước khi sinh overview của AnalysisContextPack, tránh vẫn hiển thị `daily_bars_missing` dù nến ngày đã lấy thành công.
- Đăng ký route /api/v1/health và đưa vào danh sách miễn xác thực, sửa lỗi đường dẫn này trả về 404 và probe sức khoẻ nhận 401 sau khi bật ADMIN_AUTH_ENABLED.
- Kiểm tra môi trường khi chạy lần đầu cục bộ trên Windows tương thích với đầu ra console không phải UTF-8, và đổi chú thích trong `requirements.txt` sang ASCII để giảm khả năng cài phụ thuộc thất bại dưới code page mặc định.
- Tầng thích ứng DSA của AlphaSift mặc định bật xếp hạng lại bằng LLM, backend yêu cầu tường minh `use_llm=True`, trang lọc cổ phiếu hiển thị điểm LLM, đánh giá, tỷ lệ bao phủ và các điểm cần lưu ý.
- Khi AlphaSift được nhúng vào DSA sẽ tái sử dụng cấu hình model, kênh và khoá LLM mà DSA đã phân giải, tránh trường hợp Web đã cấu hình LLM nhưng xếp hạng lại bằng LLM của lọc cổ phiếu vẫn bị suy giảm (fallback) do thiếu provider key.
- Khi lọc cổ phiếu AlphaSift tái sử dụng định tuyến LLM của DSA sẽ lọc bỏ các model dự phòng của provider được lưu trữ hộ mà chưa khai báo, và bổ sung model của kênh đã khai báo vào chuỗi quay lui, tránh fallback Gemini còn sót ghi đè kênh DSA khả dụng.
- Nguồn cài đặt mặc định của AlphaSift đổi sang địa chỉ GitHub tin cậy có khoá commit; tự cài đặt ở chế độ desktop không yêu cầu phiên quản trị viên, triển khai không phải desktop yêu cầu phiên đã xác thực quản trị viên, và tiếp tục giới hạn nguồn cài đặt.
- Sửa lỗi khi bật AlphaSift trên Web, việc cài đặt trước rồi mới ghi cấu hình khiến trạng thái mặc định tắt không thể bật được.
- Endpoint trạng thái và cài đặt của AlphaSift không còn trả về `install_spec` dạng rõ, chỉ trả về các trường trạng thái không nhạy cảm như `install_spec_is_default`.
- Thăm dò trạng thái AlphaSift phân biệt giữa thiếu phụ thuộc tuỳ chọn và ngoại lệ không mong đợi; trường hợp ngoại lệ ghi warning và trả về thông tin chẩn đoán không nhạy cảm.
- Điều chỉnh tương thích khi gọi lọc của AlphaSift: `screen` lấy `max_results` làm chính và hỗ trợ từ khoá lịch sử `max_output`, đồng thời cho phép truyền thẳng chiến lược để khớp với tham số chiến lược thủ công ở frontend.
- Request lọc cổ phiếu AlphaSift trên Web dùng timeout dài riêng, tránh bị timeout API chung 30 giây ngắt sớm sau khi bật xếp hạng lại bằng LLM.
- Giai đoạn đóng gói desktop cài đặt sẵn AlphaSift và thu thập tầng thích ứng, tránh gói phát hành lúc runtime lại yêu cầu quản trị viên tự cài đặt.
- Tự cài đặt AlphaSift chỉ kích hoạt khi chẩn đoán `status` là `missing_module` (chỉ trường hợp thiếu module); tầng thích ứng import được nhưng có ngoại lệ runtime sẽ không còn tự `pip install`, mà trả về `424` và giữ chẩn đoán, tránh che giấu lỗi runtime thực sự thành việc cài lại.
- Thu gọn văn bản tiếng Anh còn sót trong giao diện tiếng Trung trên Web và thiếu sót help ở trang cài đặt; trang backtest đổi sang hiển thị tiếng Trung, và trang cài đặt Web chỉ hiển thị các mục cấu hình đã đăng ký và có mô tả.
- Khi tự động cập nhật im lặng trên desktop Windows sẽ tái sử dụng tường minh thư mục cài đặt hiện tại, tránh gỡ file phiên bản cũ thất bại trong trường hợp thư mục cài đặt tuỳ chỉnh.
- Khi trình cài đặt Windows thử lại trình gỡ cài đặt cũ sẽ thêm dấu nháy cho tham số thư mục cài đặt `_?=`, sửa lỗi phiên bản cũ cài ở đường dẫn có khoảng trắng trả về 2 khiến tự động cập nhật thất bại.
- Tham số thư mục `/D=` mà tự động cập nhật trên desktop Windows truyền cho NSIS sẽ tự thêm dấu nháy khi chứa khoảng trắng, tránh registry vị trí cài đặt bị cắt cụt.
- Gia cố kiểm tra base_url của LLM channel, tránh khác biệt khi phân tích cú pháp dẫn đến vượt qua SSRF.
- Sửa định tuyến Eastmoney secid cho nến ngày ETF của efinance, tránh ETF sàn Thượng Hải bị truy vấn theo quote id sàn Thâm Quyến khiến nến ngày rỗng.

### Tài liệu

- Nêu rõ ranh giới tương thích giữa AlphaSift và LiteLLM: chỉ bắc cầu provider/model/base URL mà DSA đã khai báo dưới dạng tiêm lúc gọi, không di chuyển định tuyến provider/model trong `.env`; cách quay lui là tắt AlphaSift và khôi phục cấu hình `LITELLM_*`/`LLM_*` ban đầu.
- Nêu rõ AlphaSift chỉ tái sử dụng ngữ nghĩa cấu hình LLM/LiteLLM hiện có của DSA, không thêm việc di chuyển ngữ nghĩa model như `LITELLM_MODEL`, `OPENAI_MODEL`, `OPENAI_BASE_URL`, `LLM_TIMEOUT_SEC`; thông báo lỗi và đường quay lui thống nhất theo chuỗi cấu hình hệ thống hiện có, chỉ ảnh hưởng đến bản thân năng lực lọc cổ phiếu của AlphaSift.
- Nêu rõ khoá nguồn cài đặt tự động của AlphaSift, ranh giới hành vi giữa `missing_module` và ngoại lệ runtime, cùng đường quay lui của LLM/provider/base URL và kênh tuỳ chỉnh, giúp truy nguyên vấn đề và rollback về cấu hình LLM ban đầu.
- Nêu rõ trường model mới thêm trong xu hướng lịch sử cùng mã là metadata hiển thị snapshot lịch sử, không ảnh hưởng đến định tuyến LLM Provider/Model/Base URL lúc runtime và việc dọn dẹp di chuyển cấu hình; cách quay lui là rollback thay đổi này theo phát hành thông thường.
- Nêu rõ ranh giới tương thích của #1311: tầng render chỉ dùng trường hiển thị `model_used` của kết quả phân tích, không thay đổi chuỗi gửi của sender `wechat/slack/feishu/telegram`, không kích hoạt di chuyển tương thích provider/model/base_url.
- Nêu rõ căn cứ hợp đồng `alphasift.dsa_adapter` theo commit đã khoá của AlphaSift, và ranh giới tương thích của cấu trúc gọi DSA API/Web hiện tại.
- Nêu rõ trang Settings chỉ nhóm hiển thị và gộp trường cho cấu hình LLM, không ghi đè hay kích hoạt đường di chuyển/quay lui LLM; tương thích ngữ nghĩa lưu và quay lui của cấu hình `LLM` hiện có.
- Thêm bản kiểm kê ngữ cảnh AnalysisContextPack P0.
- Bổ sung tài liệu trung tâm cảnh báo P8 và mô tả thu gọn cấu hình, nêu rõ ranh giới legacy JSON, quy tắc nâng cao, Web/API, Docker, GitHub Actions và Desktop.

### Kiểm thử

- Đồng bộ cập nhật các unit test liên quan đến `llmProviderTemplates`, LiteLLM fallback pricing và preset MiniMax, khẳng định model mặc định mới.
- Bổ sung độ phủ hồi quy cho định tuyến nguồn dữ liệu nến ngày ETF, biến thể đầu vào, fallback và trường MA.

### chore

- Thêm hồ sơ năng lực kênh của báo cáo thông báo, PreparedMessage và hạ tầng chia đoạn Markdown nhận biết cấu trúc, làm nền cho việc thích ứng render toàn kênh của #1311.
- Cài đặt sẵn metadata renderer cho các nền tảng WeCom (企业微信), Feishu, Telegram, DingTalk, Slack, tạm thời không thay đổi lối vào báo cáo thông báo mặc định và bố cục hiển thị.

## [3.19.0] - 2026-05-29

### Tính năng mới

- Triển khai chuỗi tối thiểu chẩn đoán chạy #1391 Phase 1: tác vụ/SSE bổ sung trace_id, và ghi lại snapshot ProviderRun của nến ngày và giá thời gian thực.
- Trung tâm cảnh báo thêm quy tắc có cấu trúc P7 đèn xanh đỏ thị trường, hỗ trợ `market_light_status` và `market_light_score_drop`, tái sử dụng worker, lịch sử kích hoạt, thông báo và chuỗi cooldown hiện có.
- Triển khai tóm tắt chẩn đoán chạy #1391 Phase 2: sinh RunDiagnosticSummary dễ đọc cho người dùng, cung cấp API chẩn đoán báo cáo lịch sử và văn bản sao chép đã che nhạy cảm.
- Triển khai khả năng hiển thị chẩn đoán chạy #1391 Phase 3: chi tiết báo cáo và bảng tác vụ mặc định hiển thị dạng thu gọn trạng thái chạy, trace và thông tin chẩn đoán có thể sao chép; backend cung cấp điền bù chuỗi lịch sử qua `api/v1/history/{record_id}/diagnostics` và `context_snapshot.diagnostics`.
- Thêm hợp đồng nội bộ AnalysisContextPack P1 và test tuần tự hoá có che nhạy cảm.
- Thêm builder AnalysisContextPack P2, lắp ráp gói ngữ cảnh nội bộ từ các artifacts sẵn có của pipeline phân tích thông thường.
- Trang hỏi đáp cổ phiếu thêm nén ngữ cảnh hội thoại hiển thị mặc định tắt, hỗ trợ công tắc trên Web, preset nâng cao của Agent, tóm tắt cuộn và bảo vệ nguyên văn các lượt gần nhất, giảm tiêu thụ token cho phiên dài.
- Chỉ mục tự động hoàn thành mã cổ phiếu mặc định hỗ trợ làm mới từ xa từ GitHub main và cache cục bộ; khi lối vào phân tích Web/CLI thất bại sẽ tự động suy giảm (fallback) về chỉ mục tích hợp sẵn, giảm khả năng tên viết tắt cũ sau khi gỡ mũ ST và đổi tên làm nhiễu phân tích.
- Prompt runtime của phân tích thông thường và Agent được tích hợp tóm tắt ít nhạy cảm của AnalysisContextPack, giữ tương thích đầu ra history/API/Web.

### Cải tiến

- `scripts/fetch_tushare_stock_list.py` có thể điền bù và sửa tên cổ phiếu A (Trung Quốc) mang tiền tố `XD`/`XR`/`DR`/`N`/`C`, được quy trình làm mới tự động hoàn thành dùng mặc định.
- Các trang route trên Web đổi sang tải theo nhu cầu, giảm kích thước gói đầu tiên và thêm gợi ý khôi phục khi tải route thất bại.
- Ngăn kéo Markdown báo cáo đầy đủ trên Web đổi sang tải theo nhu cầu.
- Thêm baseline suy luận giai đoạn thị trường và nêu rõ ngữ nghĩa trước phiên, trong phiên, nghỉ trưa, gần đóng cửa, sau phiên và ngày không giao dịch.
- Thêm test dựng ngữ cảnh giai đoạn thị trường lúc runtime và suy giảm (fallback).
- Trợ giúp cấu hình ở trang cài đặt bổ sung theo giai đoạn văn bản song ngữ Trung-Anh cho các trường thực sự hiển thị/có thể cấu hình ở trang cài đặt Web, bao phủ Agent, backtest, báo cáo, định tuyến thông báo, runtime hệ thống, AI legacy, nguồn dữ liệu và cấu hình nâng cao của thông báo.
- P2-min: Prompt LLM được tiêm ngữ cảnh giai đoạn thị trường.

### Sửa lỗi

- Việc sinh chỉ mục tự động hoàn thành mã cổ phiếu khi thiếu `pypinyin` đổi sang thất bại ngay, tránh ghi ra chỉ mục suy giảm thiếu trường pinyin.
- Chuẩn hoá khối lượng giao dịch của giá thời gian thực Tencent về đơn vị cổ phiếu, tránh hệ số biến động khối lượng bị phóng đại và làm sai lệch báo cáo phân tích.
- Triển khai Docker mặc định bỏ mount file đơn `.env`, tránh khi WebUI lưu cấu hình thì `os.replace` cập nhật điểm mount gây ra `Device or resource busy`.
- Hội tụ ranh giới phân loại mã cổ phiếu A (Trung Quốc) của #1391 Phase 0: bổ sung tính nhất quán phân loại cho trường hợp tiền tố `SH`/`SZ`, nêu rõ phạm vi sửa lỗi đợt này của `data_provider/baostock_fetcher.py`, `data_provider/pytdx_fetcher.py`, `data_provider/tushare_fetcher.py`.
- Sửa chuyển đổi định dạng nội bộ khi fallback sang các nguồn dữ liệu như Baostock lúc `STOCK_LIST` dùng mã cổ phiếu A (Trung Quốc) dạng trần, giữ cấu hình người dùng tiếp tục dùng mã cổ phiếu 6 chữ số.
- Tự động cập nhật trên desktop Windows sau khi người dùng xác nhận khởi động lại để cài đặt sẽ chạy trình cài đặt ở chế độ im lặng, và dọn tham chiếu tiến trình sau khi dừng backend tích hợp, giảm khả năng trình cài đặt báo “Daily Stock Analysis không thể đóng”.
- Desktop macOS chuyển cấu hình runtime sang thư mục dữ liệu người dùng, và khi file trong gói `.app` cũ vẫn truy cập được sẽ di chuyển `.env`, cơ sở dữ liệu và log, tránh phải cấu hình lại sau khi nâng cấp bằng cách thay thế.
- Khôi phục trích xuất trường ngành liên quan và liên động ngành trong snapshot tương thích Agent/lịch sử, sửa lỗi hồi quy báo cáo trang chủ phiên bản mới thiếu mục “Liên động ngành”.
- Sửa tên trường JSON cảnh báo legacy và mô tả ngữ nghĩa gửi trong khung giờ im lặng ở trợ giúp cài đặt Web.
- Sửa lỗi bỏ sót dịch tiêu đề cấu hình, mô tả và các tuỳ chọn dropdown quan trọng ở các khu vực nguồn dữ liệu, thông báo, hệ thống và Agent của trang cài đặt tiếng Trung trên Web.
- Sửa lỗi có thể còn sót trạng thái tác vụ Agent/phân tích đang chạy sau khi chuyển phiên hỏi đáp cổ phiếu và kết nối lại tác vụ ở trang chủ.
- single-agent của hỏi đáp cổ phiếu thêm phân luồng trace nhận biết provider, giữ `reasoning_content` và tư liệu giao thức công cụ của DeepSeek V4 thinking + tool-call qua các lượt.
- Thêm timeout ở cấp lời gọi cho các endpoint dự phòng lịch sử cổ phiếu A (Trung Quốc) Sina/Tencent của Akshare, và bổ sung test hồi quy định tuyến mã sàn Thượng Hải `605xxx` của Tushare, tránh phân tích định kỳ bị treo do nguồn dữ liệu không phản hồi.
- Nâng giới hạn dưới của phụ thuộc `exchange-calendars` lên `4.13.0`, tránh phân tích thất bại khi import lịch giao dịch trong môi trường pandas 3 do đơn vị Timedelta `T` không còn hiệu lực.
- Kết quả phân tích được kích hoạt bởi lệnh tương tác (phiên DingTalk, phiên Feishu, Telegram) chỉ trả về phiên nguồn, không còn đồng thời phát tới các kênh thông báo tĩnh.
- Thích ứng xác thực Longbridge OAuth 2.0 và khôi phục cache token, tránh nguồn dữ liệu Longbridge bị đánh giá nhầm là chưa cấu hình khi backend mới không có Legacy Access Token.
- Đường Longbridge OAuth khi SDK hiện tại không hỗ trợ `OAuthBuilder` / `Config.from_oauth` sẽ ghi log suy giảm (fallback) rõ ràng, tránh build thất bại khi Linux/Docker chỉ cài được SDK cũ.
- Tương thích trường hợp nến ngày YFinance trả về chỉ mục ngày không có tên, tránh thiếu cột `date` sau chuẩn hoá khiến fallback nến ngày cổ phiếu Mỹ bị gián đoạn.

### Tài liệu

- Thêm tài liệu hợp đồng chẩn đoán chạy #1391 Phase 0, nêu rõ trace_id, tóm tắt chẩn đoán, phạm vi chuỗi then chốt và ranh giới che nhạy cảm/fail-open/retention.
- Bổ sung tài liệu trung tâm cảnh báo P8 và mô tả thu gọn cấu hình, nêu rõ ranh giới legacy JSON, quy tắc nâng cao, Web/API, Docker, GitHub Actions và Desktop.
- Giải thích bản sửa desktop lần này chỉ bao phủ chuỗi cài đặt cập nhật Windows NSIS và dọn dẹp vòng đời tiến trình backend; không thay đổi ngữ nghĩa lưu mục cài đặt/dọn dẹp runtime model. Gỡ bỏ thay đổi `npm registry` trong `docker/Dockerfile` lọt vào trước đó, khôi phục việc tách biệt trách nhiệm giữa build triển khai và sửa lỗi cập nhật.
- Thêm bản kiểm kê ngữ cảnh AnalysisContextPack P0, nêu rõ trạng thái chất lượng trường, ánh xạ trạng thái hiện có và ranh giới pack phiên bản đầu.
- Nêu rõ cảnh báo phát hiện có cấu trúc của #1391 Phase 2 là tín hiệu không phải di chuyển cấu hình: giá trị không hợp lệ của `agent_max_steps`/`agent_orchestrator_timeout_s` sẽ fallback về mặc định và sinh cảnh báo log; chuỗi chẩn đoán mới chỉ thêm trường đọc ghi `context_snapshot`/`RunDiagnosticSummary`, không ghi đè `litellm_model`, `agent_litellm_model`, `openai_base_url`, định tuyến LLM channel hay ngữ nghĩa di chuyển cấu hình.
- Bổ sung mô tả tương thích #1391 Phase 3: ghi lại ranh giới thay đổi và chiến lược rollback của chuỗi lưu trữ chẩn đoán backend, truy vấn lịch sử và ghi ngược thông báo, đồng thời bổ sung yêu cầu kiểm chứng ở mức gate backend.

### Kiểm thử

- Hội tụ kiểm tra hồi quy backend/API và Web của #1391 Phase 3: `./scripts/ci_gate.sh`, `test_pipeline_market_phase_context.py`, `test_analysis_api_contract.py`, `test_analysis_history.py`, `npm run lint`, `npm run build`.
- Chạy `python -c "import exchange_calendars as xcals; xcals.get_calendar('XSHG'); print('ok')"` và vượt qua kiểm chứng, để bao phủ tương thích import và khởi tạo lịch giao dịch.

## [3.18.0] - 2026-05-21

### Điểm nổi bật

- feat: Trung tâm cảnh báo mở rộng tới P2-P6, bổ sung đánh giá nền, kết quả thông báo thực, cooldown nghiệp vụ, quy tắc chỉ báo kỹ thuật, và quy tắc liên kết danh sách theo dõi / danh mục / tài khoản.
- feat: Phân tích cổ phiếu hỗ trợ chọn chiến lược, thêm các chiến lược chủ đề nóng, dẫn dắt bởi sự kiện, chất lượng tăng trưởng và định giá lại theo kỳ vọng, đồng thời bổ sung cơ bản, tóm tắt tài chính, lợi tức cổ đông và ngành liên quan cho báo cáo HK/US.
- feat: Thêm adapter nguồn dữ liệu cổ phiếu Mỹ Finnhub / AlphaVantage, mở rộng chuỗi failover nến ngày cổ phiếu Mỹ, tăng độ bền khi lấy giá cổ phiếu Mỹ.
- fix: Sửa các vấn đề ổn định gồm đóng gói phát hành desktop, endpoint trạng thái phân tích, tỷ lệ tăng giảm AlphaVantage, định giá thời gian thực danh mục, khử trùng lịch sử cảnh báo, khởi động lạnh cơ sở dữ liệu và đăng ký fallback pricing.

### What's Changed

- feat: Add alert-center P2-P6, Web strategy selection, HK/US fundamental context, static-report financial sections, and Finnhub / AlphaVantage US-market fallback.
- improve: Refine LiteLLM parameter recovery, yfinance currency/dividend handling, RSI calculation, market-review presentation, stock-news relevance ranking, and report table rendering.
- fix: Harden desktop packaging/update assets, completed analysis-status responses, AlphaVantage pct_chg routing, portfolio realtime snapshots, alert trigger dedupe, DatabaseManager cold start, and fallback pricing registration.
- docs/tests: Add beginner setup and settings-help docs, document compatibility/rollback boundaries, and extend regression coverage for API, alert, packaging, and release paths.

## [3.17.1] - 2026-05-16

### Điểm nổi bật

- fix: Script đóng gói desktop Windows / macOS tắt tường minh tính năng tự phát hành của electron-builder, tránh build theo tag thất bại sau khi đóng gói cục bộ xong do thiếu `GH_TOKEN`; Release workflow tiếp tục chịu trách nhiệm tải lên và phát hành sản phẩm.

### What's Changed

- fix: Add `--publish never` to the Windows and macOS Electron packaging scripts so tag builds only create local artifacts and GitHub Actions handles release upload/publish.

## [3.17.0] - 2026-05-16

### Điểm nổi bật

- feat: Thêm Alert API MVP, hỗ trợ CRUD quy tắc cảnh báo, bật/tắt, kiểm thử một lần và truy vấn kết quả kích hoạt/thông báo; phiên bản đầu bao phủ `price_cross` / `price_change_percent` / `volume_spike` và giữ tương thích cấu hình legacy.
- feat: Cổng thông báo thêm ntfy và Gotify làm kênh hạng nhất, đồng thời bổ sung giảm nhiễu thông báo, cô lập kênh tĩnh, chẩn đoán, test trên Web và kiểm tra đối chiếu env của GitHub Actions.
- feat: Bản cài đặt desktop Windows tích hợp chuỗi cài đặt tự động cập nhật, hỗ trợ tải nền, xác nhận khởi động lại để cài đặt, sao lưu/khôi phục file runtime và kiểm tra metadata sản phẩm phát hành.
- improve: Tổng kết thị trường thêm các nguồn dữ liệu nền như xếp hạng khái niệm, cổ phiếu được quan tâm, nhóm cổ phiếu tăng trần, hỗ trợ cấu hình ngữ nghĩa màu tăng/giảm của chỉ số, và ghi kết quả tổng kết vào lịch sử.
- improve: Trang cài đặt Web hỗ trợ nhập/xuất sao lưu cấu hình `.env` và dự phòng lỗi cục bộ cho khu vực thông báo/Agent; báo cáo thêm công tắc `REPORT_SHOW_LLM_MODEL` điều khiển hiển thị thông tin model.
- improve: Lối vào khởi động Docker tự sửa quyền thư mục được mount và suy giảm (fallback) sang console khi thư mục log không ghi được, giảm bước sửa thủ công cho triển khai thông thường.
- fix: Nguồn dữ liệu suy giảm (fallback) nhẹ nhàng hơn khi thiếu thông tin xác thực hoặc kết nối thất bại, Longbridge / Pytdx được thêm cooldown, tránh đưa ra kết luận mua có độ tin cậy cao khi thiếu dữ liệu dòng tiền.
- fix: Chuỗi phân tích và báo cáo tương thích phản hồi `content_blocks` OpenAI-compatible, chuẩn hoá trường giá của chiến lược, và sửa lỗi cuộn và mất lịch sử của tổng kết thị trường.
- docs: Bổ sung hướng dẫn quản trị về thông báo, trung tâm cảnh báo, đóng gói desktop, README / hướng dẫn và PR title, nêu rõ nhiều ranh giới tương thích cấu hình và đường rollback.
- test: Thêm độ phủ hồi quy cho Alert API, giảm nhiễu/định tuyến thông báo, Docker entrypoint, lấy trước nguồn dữ liệu, chuỗi cập nhật desktop và lịch sử phân tích.

### What's Changed

- feat: Add an Alert API MVP with rule CRUD, enable/disable, one-shot testing, trigger history, notification results, and legacy config compatibility.
- feat: Promote ntfy and Gotify to first-class notification channels with Web tests, routing, Actions integration, diagnostics, and noise control.
- feat: Add the Windows desktop auto-update install flow with runtime state backup/restore and release artifact metadata verification.
- improve: Extend market review data sources, add configurable index color semantics, and persist market review results into analysis history.
- improve: Add Web `.env` backup import/export, local settings panel error boundaries, and a report model visibility toggle.
- improve: Harden Docker startup by repairing mounted directory permissions and falling back to console logging when mounted logs are not writable.
- fix: Cool down unavailable optional fetchers, reduce noisy Longbridge/Pytdx retries, and downgrade buy advice when capital flow data is missing.
- fix: Handle OpenAI-compatible `content_blocks`, normalize strategy price fields, and recover market review scrolling/history behavior.
- docs/tests: Update notification, alert, desktop packaging, README/guide, and governance docs; add focused regression coverage for the new release paths.

## [3.16.0] - 2026-05-10

### Điểm nổi bật

- feat: Trang chủ Web thêm lối vào kích hoạt “Tổng kết thị trường”, thăm dò tác vụ và hiển thị báo cáo ngay sau khi hoàn thành; trạng thái cấu hình khi khởi động lần đầu có thể gợi ý chỗ còn thiếu và dẫn tới cài đặt hệ thống.
- feat: Thêm chiến lược định tuyến thông báo, hỗ trợ thu hẹp thông báo về các kênh chỉ định theo report, alert, system_error; trang cài đặt Web hỗ trợ test kênh thông báo bằng một lần bấm.
- feat: Trang cài đặt hệ thống thêm lối vào trợ giúp mục cấu hình và hạ tầng văn bản trợ giúp đa ngôn ngữ, đợt đầu bao phủ danh sách theo dõi, model LLM chính, kênh LLM, Feishu Webhook và địa chỉ lắng nghe WebUI.
- improve: API, CLI, Bot của tổng kết thị trường dùng chung đường lắp ráp `build_market_review_runtime`, bổ sung mô tả `litellm_model` / `llm_model_list` và quay lui legacy key.
- improve: Khuyến nghị thao tác trong báo cáo cổ phiếu được hiệu chỉnh kết hợp hỗ trợ/kháng cự, khối lượng, phân bố cổ phiếu (chip) và dòng tiền chủ lực, giảm chuyển đổi đột ngột giữa mua/bán, và tăng cường dự phòng quyết định của Agent.
- improve: Image Docker hỗ trợ chạy bằng người dùng không phải root, ràng buộc phụ thuộc LiteLLM được nới lỏng tới các bản sửa lỗi bảo mật 1.x sau này.
- fix: Sửa phân loại lỗi như `Model disabled`, provider blocked trong test kênh LLM, tránh bị báo nhầm là lỗi mạng.
- fix: Nến ngày cổ phiếu Hồng Kông bỏ qua các nguồn dữ liệu lịch sử tích hợp không hỗ trợ cổ phiếu Hồng Kông; kiểm tra mã tiền tố `BJ` và hậu tố `.BJ` của Sở giao dịch Bắc Kinh được giữ nhất quán.
- fix: Khả năng quan sát của nút tổng kết thị trường trên Web, thăm dò tiến trình khoá fallback trên Windows và hiển thị manh mối chất xúc tác ổn định hơn.
- docs: Thêm trung tâm tài liệu và hướng dẫn bảo trì trợ giúp cấu hình, dọn các ghi chú tạm thời về PR/đồng bộ tài liệu trong README, hướng dẫn đầy đủ và hướng dẫn cấu hình.

### What's Changed

- feat: Add a Web home market-review trigger with task polling and inline report display; setup status now points users to missing configuration.
- feat: Add notification routing by report, alert, and system_error; add one-click notification channel testing in Web settings.
- feat: Add settings field help infrastructure with multilingual help text for the first batch of core configuration fields.
- improve: Share `build_market_review_runtime` across API, CLI, and Bot market review paths; document `litellm_model` / `llm_model_list` and legacy key fallback behavior.
- improve: Calibrate stock advice with support/resistance, volume, chips, and main-force capital flow; strengthen Agent decision fallback behavior.
- improve: Run Docker images as a non-root user and relax LiteLLM constraints to allow safe future 1.x fixes.
- fix: Classify `Model disabled`, provider blocked, and related LLM channel test errors more accurately instead of reporting them as generic network failures.
- fix: Avoid unsupported built-in historical providers for Hong Kong daily data; align Beijing Stock Exchange `BJ` prefix and `.BJ` suffix validation.
- fix: Improve Web market-review observability, Windows fallback lock probing, and market catalyst snippet rendering.
- docs: Add the documentation index and settings-help maintenance guide; remove temporary PR/doc-sync notes from README and user-facing guides.

## [3.15.0] - 2026-05-05

### Điểm nổi bật

- Trải nghiệm cấu hình kênh LLM tiếp tục nâng cấp: thêm tích hợp gateway Anspire OpenAI-compatible, bổ sung preset nhà cung cấp phổ biến, nguồn chính thức, nhãn năng lực, lưu ý cấu hình và ánh xạ tường minh cho GitHub Actions.
- Kiểm tra cấu hình LLM trên Web dễ chẩn đoán hơn: chi tiết hoá reason lỗi, và hỗ trợ người dùng chủ động kích hoạt runtime smoke cho JSON, tools, vision, stream.
- Dọn dẹp cấu hình runtime LLM ổn định hơn: chỉ dọn các lựa chọn runtime đã mất hiệu lực của provider được lưu trữ hộ, và giữ ngữ nghĩa tương thích của các provider kết nối trực tiếp như `cohere/*`, `google/*`, `xai/*`.
- Tăng khả năng quan sát trạng thái thông báo và Bot: Webhook tuỳ chỉnh hỗ trợ mẫu JSON body, Bot `/status` hiển thị trạng thái LLM, Agent và kênh thông báo đầy đủ hơn.
- Tổng kết thị trường, cảnh báo thời gian thực, dự phòng Agent weak và định giá danh mục tiếp tục được tăng cường, giảm việc giá trị mặc định ghi đè, ô nhiễm do thiếu giá và chi phí chẩn đoán cấu hình.

### Tính năng mới

- Hỗ trợ `ANSPIRE_API_KEYS` mặc định tích hợp gateway mô hình lớn Anspire OpenAI-compatible, và bổ sung preset Anspire Open trong trình chỉnh sửa kênh LLM.
- Webhook tuỳ chỉnh hỗ trợ mẫu JSON body `CUSTOM_WEBHOOK_BODY_TEMPLATE`, thuận tiện thích ứng AstrBot, NapCat và dịch vụ thông báo tự triển khai.
- Khối có cấu trúc của tổng kết thị trường thêm kết luận đèn xanh đỏ thị trường, dựa trên nhiệt độ thị trường để xuất green/yellow/red, nguyên nhân cốt lõi và khuyến nghị thao tác.
- EventMonitor hỗ trợ quy tắc ngưỡng tỷ lệ tăng giảm `price_change_percent`, có thể kích hoạt cảnh báo thời gian thực theo chiều tăng hoặc giảm.
- Trình chỉnh sửa kênh LLM trên Web thêm mẫu cấu hình và preset cho các nhà cung cấp phổ biến, bao phủ các lối vào MiniMax, 火山方舟 (Volcengine Ark), OpenAI, Claude, Gemini, Kimi, Qwen, GLM, 豆包 (Doubao).

### Cải tiến

- Kiểm tra cấu hình LLM trên Web bổ sung phân loại lỗi chi tiết, và thêm runtime smoke JSON/tools/vision/stream kích hoạt tường minh; quy trình test và lưu mặc định không đổi, kết quả kiểm tra chỉ là một lần chẩn đoán best-effort cho cấu hình hiện tại.
- Bot `/status` hiển thị thống nhất model LLM chính, model Agent, chế độ kênh, cấu hình YAML và trạng thái của nhiều kênh thông báo hơn.
- Trình chỉnh sửa kênh LLM trên Web hiển thị nhãn năng lực của provider, liên kết nguồn chính thức và gợi ý lưu ý cấu hình; các nhãn này chỉ dùng để tham khảo cấu hình, không đại diện cho việc năng lực runtime đã được kiểm chứng.
- Tách ra một nguồn dữ liệu mẫu duy nhất cho Web LLM provider preset, giữ nguyên ngữ nghĩa lưu cấu hình hiện có.
- Bổ sung ánh xạ tường minh của LLM provider channel trong GitHub Actions, và đồng bộ ví dụ `.env` cùng tài liệu cấu hình.

### Sửa lỗi

- Dự phòng tính toàn vẹn Agent weak khi model thiếu điểm số, xu hướng, khuyến nghị thao tác hoặc khối then chốt của dashboard sẽ ưu tiên giữ kết quả phân tích xu hướng cục bộ, và chỉ bổ sung các trường bảng điều khiển thực sự thiếu, tránh điểm ở trang chủ bị giá trị mặc định 50 ghi đè.
- Thống nhất snapshot danh mục xuất giá hiện tại, giá trị thị trường, lãi/lỗ chưa thực hiện, tỷ suất lợi nhuận và metadata giá, tránh thiếu giá hoặc giá stale làm sai lệch định giá danh mục.
- Test kênh LLM bổ sung chẩn đoán có cấu trúc và gợi ý chẩn đoán ở trang cài đặt, giúp xác định vấn đề cấu hình provider, model, Base URL và xác thực.
- Nêu rõ ranh giới tương thích của việc dọn runtime: chỉ với provider được lưu trữ hộ (`gemini`, `vertex_ai`, `anthropic`, `openai`, `deepseek`) mới kích hoạt dọn giá trị mất hiệu lực trước khi lưu; các giá trị kết nối trực tiếp `cohere/*`, `google/*`, `xai/*` được giữ theo đường tương thích legacy, không di chuyển hay ghi đè mà không thông báo.
- Điều chỉnh preset MiniMax sang Base URL OpenAI-compatible chính thức và ví dụ model hiện tại, đồng thời bổ sung mô tả nguồn tương thích và quay lui cho MiniMax, 火山方舟 (Volcengine Ark), LiteLLM.
- Gỡ bỏ logic suy giảm lỗi thời sang model Gemini 3 Vision của nhận diện ảnh chụp màn hình, suy luận mặc định đổi sang dùng cấu hình model Gemini hiện tại.

### Tài liệu

- Hoàn thiện tài liệu cấu hình LLM provider, bổ sung lựa chọn cách cấu hình, đối chiếu biến Actions, ranh giới kiểm tra runtime, chẩn đoán theo reason lỗi và đường rollback (#1180).
- Bổ sung mô tả nguồn chính thức của trình chỉnh sửa kênh LLM, cửa sổ tương thích phụ thuộc, quy tắc dọn model runtime khi lưu, và đường quay lui cho cấu hình cũ.
- Bổ sung mô tả provider/model chính thức cho ngữ nghĩa kết nối trực tiếp `cohere/*`, `google/*`, `xai/*`, trích dẫn căn cứ tương thích `litellm>=1.80.10,<1.82.7`, và nêu rõ tên model ví dụ chỉ để minh hoạ hành vi giữ cấu hình chứ không bảo chứng tính khả dụng.
- Nêu rõ cảnh báo sự kiện `price_change_percent` chỉ là mở rộng cấu hình và quy tắc runtime, không thay đổi ngữ nghĩa tương thích model/provider/base URL/LiteLLM; đường quay lui là tắt/xoá cấu hình Event Monitor.
- Đồng bộ mô tả liên quan đến README, DEPLOY, full-guide, Anspire, AIHubMix và SerpAPI, thống nhất liên kết ngoài, cách diễn đạt cấu hình và mô tả nhất quán khi review.

### Kiểm thử

- Bổ sung bằng chứng hồi quy dọn/đồng bộ runtime LLM cho trang cấu hình AI và `task_queue`: giữ fallback khi khôi phục model của kênh, không âm thầm xoá lựa chọn runtime trong lúc chỉnh sửa danh sách model, dọn tham chiếu runtime mất hiệu lực khi kênh không có model khả dụng, và bao phủ ngữ nghĩa giữ legacy key cùng provider kết nối trực tiếp `cohere/*`, `google/*`, `xai/*`.
- Bao phủ phân loại lỗi chi tiết của kiểm tra cấu hình LLM trên Web, và đường kích hoạt tường minh runtime smoke cho JSON, tools, vision, stream.

## [3.14.2] - 2026-04-30

### Điểm nổi bật

- Tổng kết thị trường mở rộng sang cổ phiếu Hồng Kông, và để Bot `/market` cùng lối vào CLI/lập lịch dùng ngữ nghĩa lọc ngày giao dịch nhất quán.
- Chuỗi hỏi đáp cổ phiếu và Agent tăng cường trải nghiệm khi thiếu cấu hình, fallback quyết định và chọn nhiều chiến lược.
- Chuỗi LLM và báo cáo phân tích ổn định hơn: phản hồi JSON không hợp lệ sẽ tiếp tục thử model dự phòng, log DEBUG của LiteLLM mặc định được giảm nhiễu.
- Thêm endpoint chỉ đọc trạng thái cấu hình khi khởi động lần đầu, làm nền cho trình hướng dẫn cấu hình và smoke run sau này.

### Tính năng mới

- Tổng kết thị trường hỗ trợ thị trường cổ phiếu Hồng Kông: `MARKET_REVIEW_REGION` thêm tuỳ chọn `hk`; `both` mở rộng thành cổ phiếu A (Trung Quốc) + cổ phiếu Hồng Kông + cổ phiếu Mỹ, và thêm chuỗi tổng kết chỉ số Hồng Kông (HSI/HSTECH/HSCEI).
- Thêm endpoint chỉ đọc trạng thái cấu hình khi khởi động lần đầu `GET /api/v1/system/config/setup/status`, dùng để nhận diện thiếu sót cấu hình LLM, Agent, danh sách theo dõi, thông báo và lưu trữ cục bộ; endpoint này không tải lại runtime, không ghi `.env` và không tạo file cơ sở dữ liệu.

### Cải tiến

- Trang hỏi đáp cổ phiếu hỗ trợ chọn kết hợp nhiều chiến lược Agent.

### Sửa lỗi

- Lệnh Bot `/market` tái sử dụng `get_open_markets_today()` / `compute_effective_region()` để lọc ngày giao dịch: kết quả được truyền thẳng thành `override_region` cho `run_market_review`; nếu kết quả là chuỗi rỗng thì bỏ qua tổng kết và gửi thông báo “今日相关市场休市” (hôm nay các thị trường liên quan nghỉ giao dịch), nhất quán với hành vi của lối vào CLI/lập lịch.
- Agent hỏi đáp cổ phiếu khi chưa cấu hình LLM khả dụng sẽ giữ nguyên nguyên nhân lỗi thực từ backend và duy trì ngữ nghĩa thất bại `done.success=false`, tránh frontend coi việc thiếu cấu hình là câu trả lời thành công.
- Khi chế độ Agent không sinh được bảng điều khiển quyết định hợp lệ sẽ giữ điểm, xu hướng và khuyến nghị thao tác của phân tích xu hướng cục bộ, và chuẩn hoá fallback mua mạnh/bán mạnh về loại quyết định tương thích `buy`/`sell`, tránh kết quả trang chủ bị giá trị mặc định `50 / 观望 / 未知` (50 / quan sát / không rõ) ghi đè.
- Khi snapshot danh mục thiếu giá hiện tại sẽ không còn âm thầm quay về giá vốn; snapshot trong ngày ưu tiên dùng giá đóng cửa lịch sử, chỉ khi thiếu mới dùng fallback giá thời gian thực; vị thế thiếu giá không còn làm sai lệch tổng giá trị thị trường và lãi/lỗ chưa thực hiện, đồng thời chi tiết danh mục trả về nguồn giá, ngày, trạng thái stale và thiếu giá.
- Prompt phân tích trước khi tiêm `trend_analysis` sẽ làm sạch các lý do loại trừ nhau theo `trend_status` / `ma_alignment` cuối cùng: cấu trúc giảm giá loại bỏ lý do tăng giá, cấu trúc tăng giá loại bỏ rủi ro cấu trúc giảm giá, và khi có xung đột sự kiện/kỹ thuật cùng khối lượng tăng bất thường (>10 lần) sẽ bắt buộc nhắc “事件先行、技术待确认” (sự kiện đi trước, kỹ thuật chờ xác nhận) và giảm trọng số khối lượng.
- Khi LLM trả về phản hồi không phải JSON cũng kích hoạt chuyển sang model dự phòng: khi model chính trả về thành công nhưng không phân tích được JSON, không còn lập tức suy giảm thành fallback văn bản thuần, mà lần lượt thử các model dự phòng trong `LITELLM_FALLBACK_MODELS`; chỉ khi tất cả model đều không trả về JSON hợp lệ mới suy giảm thành fallback văn bản.
- Log DEBUG nội bộ của LiteLLM mặc định được hạ xuống WARNING, tránh log cấp token khi sinh dạng stream làm bẩn `stock_analysis_debug_*.log`; nếu cần chẩn đoán chi tiết nội bộ LiteLLM, có thể tạm đặt `LITELLM_LOG_LEVEL=DEBUG` (Fixes #1156).

### Tài liệu

- Bổ sung hướng dẫn cấu hình LLM và FAQ, nêu rõ thứ tự ưu tiên tương thích, đường quay lui của Agent hỏi đáp cổ phiếu đối với `LITELLM_CONFIG` / `LLM_CHANNELS` / legacy `GEMINI_*` `OPENAI_*` `ANTHROPIC_*` và kết luận “không âm thầm di chuyển cấu hình cũ”.

### Kiểm thử

- Thêm `tests/test_bot_market_command.py`, bao phủ khẳng định truyền thẳng `override_region` với `MARKET_REVIEW_REGION=both` + open markets `{"cn","us"}` / `{"cn","hk"}`, và bao phủ đường bỏ qua khi toàn thị trường nghỉ và khi tắt kiểm tra ngày giao dịch; thêm `tests/test_yfinance_hk_indices.py` bao phủ ánh xạ ký hiệu chỉ số Hồng Kông và đường suy giảm khi thất bại một phần/toàn bộ.
- Bổ sung hàm chuẩn hoá mã cổ phiếu cho stub import nhẹ của `task_queue`, khôi phục việc thu thập và chạy `tests/test_task_queue_config_sync.py`.

## [3.14.1] - 2026-04-26
- [test] Sửa khẳng định về tiêu đề “明日交易计划” (kế hoạch giao dịch ngày mai) trong test prompt tổng kết thị trường, và đồng bộ số phiên bản desktop, khôi phục gate phát hành.

## [3.14.0] - 2026-04-26

### Điểm nổi bật

- 📊 **Tổng kết thị trường nâng cấp thành cấu trúc kiểu bàn làm việc sau phiên** — Tổng kết cổ phiếu A (Trung Quốc) cố định xuất nhiệt độ thị trường, chi tiết chỉ số, bảng Top ngành, chất xúc tác tin tức, kế hoạch giao dịch ngày mai và cảnh báo rủi ro, giảm sự lặp lại và chung chung của bản tổng kết thuần văn bản.
- 🖥️ **Desktop thêm nhắc cập nhật GitHub Release** — Desktop Windows/macOS tự kiểm tra phiên bản mới sau khi khởi động, cũng có thể kiểm tra thủ công từ trang cài đặt và chuyển tới trang tải về.
- 🤖 **Giảm mạnh nhiễu khi tải dữ liệu của Pipeline Agent** — Công cụ K-line đổi sang DB-first và làm nóng trước 240 ngày dữ liệu lịch sử, tránh request HTTP lặp lại cho cùng một cổ phiếu.
- 🐳 **Chỉnh lý chuỗi phát hành Docker** — Workflow phát hành hội tụ thành hai đường phát hành chính thức và phát hành bù thủ công, tên image Docker Hub chính thức thống nhất là `zhulinsen/daily_stock_analysis`.
- 🔧 **Tăng cường cấu hình kênh LLM và DeepSeek V4** — Phân tích định kỳ trên GitHub Actions bổ sung truyền thẳng biến đa kênh, preset và ví dụ kênh chính thức DeepSeek đồng bộ lên V4.
- 🧩 **Kiểm tra nhất quán tài nguyên tĩnh của desktop** — Cả chuỗi đóng gói lẫn runtime đều phát hiện sớm hơn tài nguyên tĩnh không khớp, giảm chi phí chẩn đoán màn hình trắng của gói Release.

### Tính năng mới

- 🏠 **Khu vực báo cáo lịch sử ở trang chủ Web thêm lối vào phân tích lại** — Hỗ trợ làm lại phân tích cùng cổ phiếu cùng ngày dựa trên prompt gốc.
- 🖥️ **Desktop Windows/macOS thêm nhắc cập nhật GitHub Release** — Tự kiểm tra phiên bản mới sau khi khởi động, và hỗ trợ kiểm tra thủ công từ trang cài đặt rồi chuyển tới trang tải về.

### Cải tiến

- 📊 **Báo cáo tổng kết thị trường cổ phiếu A (Trung Quốc) đổi sang bố cục bàn làm việc sau phiên có cấu trúc** — Cố định xuất nhiệt độ thị trường, chi tiết chỉ số, bảng Top ngành, chất xúc tác tin tức và kế hoạch giao dịch ngày mai.
- 🐳 **Hội tụ workflow phát hành Docker** — Phân biệt rõ hơn chuỗi phát hành chính thức và phát hành bù thủ công, và thống nhất tên image Docker Hub chính thức là `zhulinsen/daily_stock_analysis`.
- 🤖 **Công cụ nến ngày của Agent ưu tiên tái sử dụng cache cục bộ** — Đồng thời lưu bền vững nến ngày và tình báo tin tức mới lấy, giảm lời gọi nguồn dữ liệu lặp lại.

### Sửa lỗi

- 🤖 **Công cụ K-line của Pipeline Agent tải theo DB-first** — `get_daily_history` / `analyze_trend` / `calculate_ma` / `get_volume_analysis` / `analyze_pattern` đổi sang ưu tiên đọc DB cục bộ, loại bỏ 9x5=45 lần request HTTP lặp lại cho cùng một cổ phiếu (Fixes #1066).
- 🤖 **Pipeline Agent làm nóng trước theo nhu cầu 240 ngày lịch sử K-line vào DB trước khi chạy** — Trong điều kiện bình thường lời gọi công cụ K-line không cần request mạng lặp lại.
- 🕒 **Đóng băng `target_date` và truyền qua ContextVar tới luồng công cụ K-line của Pipeline Agent** — Loại bỏ trôi thời gian khi vượt qua mốc đóng cửa.
- 🪟 **Sửa mã hoá khi sao chép log backend trên desktop Windows** — Khi sao chép stdout/stderr ưu tiên dùng UTF-8, và tương thích quay lui về code page cục bộ, tránh log tiếng Trung bị lỗi ký tự.
- ⚙️ **Workflow phân tích hằng ngày trên GitHub Actions bổ sung truyền thẳng biến kênh LLM** — Hỗ trợ `LLM_CHANNELS`, nhiều Key và các `LLM_<NAME>_*` thông dụng, tránh cấu hình nhiều model chạy được ở cục bộ bị mất hiệu lực trong tác vụ định kỳ trên cloud (Fixes #1063, #872).
- 📈 **Sửa cách lấy `change_pct` ở endpoint chi tiết báo cáo lịch sử** — Dùng phép kiểm tra `is None` để tránh loại bỏ 0.0 (đứng giá) như giá trị thiếu, gỡ bỏ dự phòng sai bằng `change_60d`, và khi thiếu sẽ quay về trường giá thời gian thực gốc (Fixes #1084).
- 🔧 **Preset và cấu hình ví dụ kênh chính thức DeepSeek đồng bộ lên V4** — Giữ giá trị mặc định legacy `deepseek-chat` và thêm cảnh báo ngừng hỗ trợ, đồng thời sửa lỗi lựa chọn runtime cũ sau khi phát hiện model khiến lưu thất bại (Fixes #1108, #1109).
- 🧩 **Chuỗi đóng gói desktop thêm kiểm tra nhất quán tài nguyên tĩnh** — `scripts/check_static_assets.py` sẽ kiểm tra trong `static/` nguồn và sản phẩm PyInstaller xem các tài nguyên mà `index.html` tham chiếu có thực sự tồn tại không; runtime cũng sẽ ghi log rõ ràng khi không khớp, tránh tái diễn màn hình trắng khi mở gói Release (Refs #1064 / #1065 / #1050).
- 🧩 **Backend `/assets/*` đổi sang phục vụ bằng route tường minh** — Khi thiếu tài nguyên sẽ trả về 404 `text/javascript` / `text/css` khớp với phần mở rộng được yêu cầu, giảm hiểu lầm khi chẩn đoán do phản hồi lỗi JSON mặc định (Refs #1064).
- 🌙 **`kimi-k2.6` tự dùng nhiệt độ cố định** — Phân tích chính, tổng kết thị trường và Agent khi gọi model này sẽ tự dùng `temperature=1.0`, tránh model từ chối request với nhiệt độ mặc định (Fixes #1102).

### Tài liệu

- 🐳 **Bổ sung hướng dẫn dùng image Docker chính thức** — Thêm mô tả kéo image, cách dùng `docker run` và ánh xạ `.env` / thư mục dữ liệu, không còn chỉ bao phủ đường triển khai Compose.
- 📨 **Sửa ví dụ Webhook bot tuỳ chỉnh Feishu** — Ví dụ trong `feishu_sender.py` đổi sang interactive card JSON, và bổ sung hướng dẫn cấu hình trigger Webhook tự động hoá của Feishu.
- 📚 **Tối ưu cấu trúc README gốc** — Giữ các lối vào cấp trang chủ gồm tính năng, công nghệ, bắt đầu nhanh, hiệu quả thông báo, Web, Agent, nhà tài trợ và nguồn tin tức; thu gọn cấu hình chi tiết, kỷ luật giao dịch và ngữ nghĩa cơ bản vào hướng dẫn đầy đủ, và trỏ huy hiệu Docker tới trang image chính thức.
- 🌐 **Đồng bộ cấu trúc lối vào tinh gọn của README tiếng Anh và tiếng Trung phồn thể** — Đồng thời bổ sung mô tả API mức dùng LLM và quản lý danh mục trong hướng dẫn đầy đủ.
- 🤝 **Điều chỉnh quy tắc bảo trì README trong cộng tác AI và mẫu PR** — Nêu rõ README không cập nhật nếu không cần thiết, chi tiết ưu tiên đưa vào tài liệu chuyên đề.

### Kiểm thử

- 🧪 **Ổn định hành vi stub LiteLLM của các test liên quan đến tổng kết thị trường** — Tránh LiteLLM cài trên máy cục bộ ảnh hưởng đến unit test tổng kết thị trường khi thứ tự thu thập test thay đổi.
- 🧪 **pytest mặc định bỏ qua thư mục phụ thuộc frontend** — Khi cục bộ có `apps/dsa-web/node_modules` sẽ không còn bị test backend quét đệ quy, tránh gate trước phát hành bị thư mục không liên quan làm chậm.

## [3.13.0] - 2026-04-21

### Điểm nổi bật

- 🌉 **Tích hợp nguồn dữ liệu Longbridge OpenAPI** — Giá cổ phiếu Mỹ/cổ phiếu Hồng Kông ưu tiên dùng Longbridge, YFinance / AkShare tự động dự phòng; khi chưa cấu hình hành vi không đổi.
- 📈 **Mở rộng toàn chuỗi cổ phiếu Hồng Kông cho Tushare** — Nến ngày cổ phiếu Hồng Kông lấy qua `hk_daily`; phân bố cổ phiếu (chip) trả về `None` với cổ phiếu Hồng Kông; quy đổi đơn vị theo chuẩn cổ phiếu Hồng Kông, không còn áp quy tắc lô/nghìn nhân dân tệ của cổ phiếu A (Trung Quốc).
- 🔍 **Tích hợp tìm kiếm ngữ nghĩa Anspire Search** — Sau khi cấu hình `ANSPIRE_*` có thể dùng Anspire Search để lấy giá và tin tức thời gian thực, khi chưa cấu hình hoàn toàn trong suốt.
- 🚀 **Chuỗi phân tích thông thường hỗ trợ sinh LLM dạng stream** — SSE tác vụ trang chủ thêm sự kiện `task_progress`, tiến độ chi tiết hơn; provider không hỗ trợ stream tự quay về lời gọi không stream.
- 🤖 **Trình chỉnh sửa kênh trên Web hỗ trợ lấy danh sách model khả dụng theo nhu cầu** — `/v1/models` là lối vào phát hiện model thống nhất, chọn nhiều rồi ghi lại vào `LLM_{CHANNEL}_MODELS`, khi lấy thất bại vẫn giữ nhập tay làm suy giảm (fallback).
- 🛡️ **Tăng cường toàn diện độ ổn định và hàng rào ngân sách của Agent** — Thống nhất ngữ nghĩa `AGENT_MAX_STEPS`, kỹ năng bị suy giảm không làm gián đoạn pipeline, ngoại lệ SSE được truyền thẳng, bổ sung log warning khi tải kỹ năng.
- 🛠️ **Nguyên tử hoá chuỗi ghi SQLite** — Upsert nguyên tử theo lô + WAL + `busy_timeout` + thử lại ghi có giới hạn, giảm đáng kể tranh chấp khoá đồng thời khi phân tích hàng loạt.

### Tính năng mới

- 🌉 **Tích hợp Longbridge OpenAPI làm nguồn dữ liệu tuỳ chọn cho cổ phiếu Mỹ/cổ phiếu Hồng Kông** (fixes #981) — Sau khi cấu hình `LONGBRIDGE_*` sẽ ưu tiên dùng Longbridge để lấy nến ngày và giá thời gian thực, YFinance / AkShare làm dự phòng; khi chưa cấu hình hành vi giống trước đây. Kiểm thử tích hợp dùng `tests/longbridge_live_smoke.py` (script thủ công, không tham gia thu thập của pytest).
- 📈 **Tushare hỗ trợ truy vấn nến ngày cổ phiếu Hồng Kông** — Sau khi cấu hình thông tin xác thực Tushare sẽ gọi endpoint `hk_daily` để lấy dữ liệu cổ phiếu Hồng Kông; khi không đủ quyền sẽ ném ngoại lệ, nhất quán với luồng ban đầu.
- 🔍 **Tích hợp Anspire Search làm backend tìm kiếm ngữ nghĩa tuỳ chọn** — Cấu hình `ANSPIRE_*` có thể dùng Anspire Search để lấy giá thời gian thực và tin tức; khi chưa cấu hình hành vi giống trước đây. Kiểm thử tích hợp dùng `tests/test_anspire_search.py` (script thủ công).
- 🚀 **Chuỗi phân tích thông thường hỗ trợ sinh dạng stream của LiteLLM và tiến độ tác vụ chi tiết hơn** — Phân tích cổ phiếu ở giai đoạn LLM ưu tiên thử `stream=True` và tích luỹ chunk ở phía server, SSE tác vụ trang chủ thêm sự kiện `task_progress` và cập nhật `message/progress` chi tiết hơn; chỉ lưu bền vững báo cáo lịch sử sau khi phân tích JSON cuối cùng thành công; provider không hỗ trợ stream tự quay về lời gọi không stream.
- 🤖 **Cấu hình model AI trên Web hỗ trợ lấy danh sách model khả dụng theo kênh** — Trình chỉnh sửa kênh hỗ trợ gọi `/v1/models` để lấy model khả dụng, và ghi lại vào `LLM_{CHANNEL}_MODELS` dưới dạng chọn nhiều; khi lấy thất bại vẫn giữ nhập tay làm đường suy giảm (fallback).

### Cải tiến

- 🔎 **Thu hẹp phạm vi lấy bổ sung nội dung trang của SerpAPI** — Kết quả tìm kiếm tự nhiên không còn lấy đồng bộ nội dung trang web cho từng mục; chỉ lấy bổ sung trễ cho số rất ít kết quả ở vị trí cao mà tóm tắt không đủ, ưu tiên tái sử dụng tóm tắt có cấu trúc mà SerpAPI đã trả về, giảm độ trễ đuôi của chuỗi tìm kiếm và rủi ro khuếch đại do trang chậm.
- 🤖 **Đơn giản hoá trải nghiệm tích hợp LLM** — Văn bản tích hợp model AI hướng tới người dùng được thống nhất thành "主模型 / Agent 主模型 / 备选模型 / 模型渠道" (model chính / model chính của Agent / model dự phòng / kênh model), không còn coi LiteLLM là khái niệm người dùng thông thường bắt buộc phải học; các key cấu hình `LITELLM_*` / `LLM_CHANNELS` hiện có vẫn giữ tương thích.
- 🧠 **IntelAgent thêm công cụ tìm kiếm công bố thông tin doanh nghiệp và dòng tiền chủ lực** — Thêm chiều tìm kiếm công bố của Sở giao dịch Thượng Hải/Thâm Quyến/cninfo và công cụ `get_capital_flow`, sửa lỗi dữ liệu công bố và dòng tiền thường bị thiếu ở chế độ Agent.
- 📦 **Phân giải tên cổ phiếu ở backend ưu tiên tái sử dụng `stocks.index.json`** — Cache lười chỉ mục tĩnh của frontend; trong trường hợp chỉ có backend/thiếu tài nguyên tĩnh sẽ âm thầm suy giảm về `STOCK_NAME_MAP` và chuỗi quay lui nguồn dữ liệu ban đầu.
- 📊 **Thích ứng đơn vị cổ phiếu Hồng Kông cho TushareFetcher** — `get_chip_distribution` trả về `None` trực tiếp với cổ phiếu Hồng Kông (cổ phiếu Hồng Kông tạm chưa hỗ trợ phân bố cổ phiếu (chip)); `_normalize_data` với cổ phiếu Hồng Kông (`hk_daily`) không còn quy đổi lô→cổ phiếu, nghìn nhân dân tệ→nhân dân tệ như cổ phiếu A (Trung Quốc), nhất quán với ngữ nghĩa trường cổ phiếu Hồng Kông của Tushare.
- ⏱️ **Lỗi vượt số bước của Agent thêm gợi ý điều chỉnh `AGENT_MAX_STEPS`** — Giúp người dùng tự chẩn đoán vấn đề giới hạn số bước.
- ⚙️ **Timeout tác vụ phân tích trên GitHub Actions hỗ trợ cấu hình qua `vars`** — Timeout tác vụ của `daily_analysis.yml` được đọc từ repository variables, không cần sửa code vẫn điều chỉnh được giới hạn timeout chạy (fixes #1014).

### Sửa lỗi

- 📣 **Chuỗi tổng kết thị trường tích hợp `REPORT_LANGUAGE`** — Khi `REPORT_LANGUAGE=en`, Prompt, tiêu đề chương, văn bản dự phòng của mẫu và tiêu đề bao gói thông báo của tổng kết cổ phiếu A (Trung Quốc)/tổng kết gộp thống nhất xuất tiếng Anh, tránh trộn lẫn nội dung tiếng Anh với tiêu đề tiếng Trung.
- 📈 **Tương thích ánh xạ giá mở cửa chỉ số của EfinanceFetcher** (fixes #1043) — Ánh xạ giá mở cửa của `get_main_indices()` đổi sang tương thích `今开 → 开盘 → open`, sửa lỗi giá mở cửa chỉ số bị đọc thành giá trị thiếu ở một số phiên bản efinance.
- 🤖 **Thống nhất ngữ nghĩa AGENT_MAX_STEPS** (fixes #1026) — Ở chế độ đa Agent của orchestrator được làm rõ là "giới hạn số bước của từng Agent con chứ không phải ghi đè cứng"; các Agent có giá trị mặc định cao như TechnicalAgent sẽ bị chặn trần, Agent có giá trị mặc định thấp giữ nguyên giá trị; khi người dùng chủ động tăng (>10) sẽ ghi đè thống nhất mọi Agent con. Sửa lỗi người dùng đặt 12 nhưng TechnicalAgent vẫn chạy với mặc định 6 bước và báo "Agent exceeded max steps".
- 🛡️ **Agent Specialist (Skill) thất bại đổi sang suy giảm nhẹ nhàng** — Agent kỹ năng thất bại không còn làm gián đoạn toàn bộ pipeline phân tích, giữ cùng chiến lược suy giảm như intel/risk.
- 🔧 **Sửa test kết nối MiniMax-M2.7** — Sửa lỗi test kết nối kênh LLM trả về "Empty response" với MiniMax-M2.7; nâng giới hạn `max_tokens` từ 8 lên 256 để chứa quá trình suy nghĩ, và thêm logic phân tích định dạng `content_blocks`.
- 📊 **Gỡ ràng buộc phạm vi `sentiment_score`** (fixes #942) — Gỡ ràng buộc `ge=0/le=100` của `sentiment_score` trong Schema phản hồi `HistoryItem` và `ReportSummary`, giá trị vượt phạm vi lưu trong kho lịch sử không còn kích hoạt Pydantic ValidationError.
- 🖥️ **Phát cảnh báo rõ ràng khi thiếu tài nguyên frontend của WebUI** — `webui_frontend.py` phát warning khi `static/index.html` tồn tại nhưng thiếu `static/assets/`, tránh việc thiếu tài nguyên CSS/JS khiến trang phóng to bất thường mà không có cách chẩn đoán (fixes #944).
- 🔗 **Khởi tạo suy giảm cho các service tuỳ chọn của pipeline phân tích** — Khi service tìm kiếm hoặc service dư luận mạng xã hội của `StockAnalysisPipeline` khởi tạo gặp ngoại lệ, sẽ ghi warning và tiếp tục chạy ở trạng thái vô hiệu, tránh dao động của phụ thuộc bên ngoài chặn chuỗi phân tích chính.
- 🖥️ **Hiển thị phiên bản desktop thống nhất đọc `package.json`** — Thống nhất đọc `apps/dsa-desktop/package.json`, gỡ `0.1.0` hardcode trong preload, trang cài đặt hiển thị phiên bản desktop thực; sửa lỗi hiển thị sai số phiên bản (fixes #1048).
- 🐋 **Sửa lỗi lấy tên cổ phiếu Hồng Kông thất bại** (fixes #940) — Sửa lỗi khi nguồn dữ liệu chính thiếu trường thì không quay về đúng trường dự phòng để lấy tên cổ phiếu Hồng Kông.
- 🔄 **`CancelledError` được re-raise đúng khi luồng tác vụ SSE ngắt kết nối** (fixes #967) — Sửa lỗi khi luồng SSE bị gián đoạn, ngoại lệ bị nuốt âm thầm khiến sự cố không có log để tra cứu.
- 🔄 **Ngoại lệ tác vụ nền ở giai đoạn dọn dẹp Agent SSE được báo cáo đúng** (fixes #969) — Khi luồng kết thúc, ngoại lệ của executor nền giờ được ghi và báo cáo đúng, tránh lỗi không được nhận biết.
- 🔇 **Bổ sung log `logger.warning` cho ngoại lệ khi tải kỹ năng** (fixes #970) — Bổ sung log trong các khối except im lặng ở `ask.py`, `skills/aggregator.py`, `skills/router.py`, đảm bảo có log để tra cứu khi danh sách kỹ năng rỗng.
- 🛠️ **Nguyên tử hoá chuỗi ghi SQLite** (fixes #878) — `stock_daily(code,date)` dùng upsert nguyên tử theo lô; kết nối SQLite dạng file mặc định bật WAL + `busy_timeout` + thử lại ghi có giới hạn; "số lượng thêm mới" đổi sang tính theo cửa sổ thực sự được chèn trong lần này.
- 💰 **Thống nhất ngữ nghĩa hàng rào ngân sách đa Agent / đơn Agent** — Khi ngân sách còn lại thấp hơn ngưỡng tối thiểu sẽ chủ động bỏ qua và suy giảm; khi các giai đoạn đã hoàn thành có thể dựng báo cáo suy giảm thì trả về `success=True` kèm nội dung không rỗng, ngược lại trả về `success=False`.
- ⚙️ **GitHub Actions `daily_analysis.yml` bổ sung tiêm `REPORT_LANGUAGE`** (fixes #1013) — Sửa lỗi người dùng cấu hình `REPORT_LANGUAGE` trong Secrets/Variables nhưng không có hiệu lực.
- 📊 **API trạng thái tác vụ bổ sung trường giá thời gian thực** (fixes #983) — `GET /api/v1/analysis/status/{task_id}` khi điền bù tác vụ đã hoàn thành từ cơ sở dữ liệu sẽ bổ sung `current_price` / `change_pct`, sửa lỗi không hiển thị giá thời gian thực cạnh tên cổ phiếu trong báo cáo trang chủ.
- 📅 **Ngày không giao dịch trả về dữ liệu ngày giao dịch gần nhất** (fixes #1009) — Sửa lỗi vào ngày không giao dịch (cuối tuần/ngày lễ), phân bố cổ phiếu (chip) và xếp hạng ngành trả về dữ liệu của ngày giao dịch áp chót; giờ trả về đúng dữ liệu ngày giao dịch gần nhất.
- 🔍 **Tìm kiếm tin tức cổ phiếu A (Trung Quốc) khôi phục ưu tiên tiếng Trung** — `search_stock_news()` khi provider đầu tiên chủ yếu trả về tin tiếng Anh sẽ tiếp tục thử các engine tiếp theo, và xếp tin tiếng Trung trong cùng lô lên trước; truy vấn không phải cổ phiếu Mỹ không còn mặc định dùng ưu tiên khu vực/ngôn ngữ `en/US` của Brave.
- 📨 **Thông báo bot nhóm Feishu hỗ trợ kiểm tra chữ ký** — Thông báo Feishu giờ hỗ trợ `FEISHU_WEBHOOK_SECRET` / `FEISHU_WEBHOOK_KEYWORD`; cài đặt Web và tài liệu phân biệt rõ chế độ thông báo Webhook và chế độ ứng dụng `FEISHU_APP_ID` / `FEISHU_APP_SECRET`, giảm rủi ro cấu hình sai.
- ⚡ **Tầng thích ứng LLM thêm phát hiện `RateLimitError` và `ContextWindowExceeded`** — Nhận diện và xử lý lỗi giới hạn tốc độ và vượt cửa sổ ngữ cảnh, tăng độ bền của chuỗi phân tích trong kịch bản tải cao hoặc văn bản dài (fixes #1002).

### Kiểm thử

- 🧪 **Unit test liên quan đến cổ phiếu Hồng Kông của TushareFetcher** — Thêm unit test cho việc lấy phân bố cổ phiếu (chip) `get_chip_distribution` và xử lý đơn vị cổ phiếu Hồng Kông/cổ phiếu A (Trung Quốc)/ETF của `_normalize_data`, bao phủ đường đặc thù của cổ phiếu Hồng Kông.

### Tài liệu

- 📘 **DEPLOY.md bổ sung các bước chẩn đoán phần tử UI phóng to bất thường** — Thêm hướng dẫn chẩn đoán bằng cách build lại image Docker hoặc chạy thủ công `npm run build`; `deploy-webui-cloud.md` được cập nhật đồng bộ.
- 📨 **Hoàn thiện mô tả cấu hình Feishu Webhook** — Nhấn mạnh `FEISHU_WEBHOOK_URL` là mục bắt buộc cho thông báo nhóm, kiểm tra chữ ký phải được bật hoặc tắt đồng thời ở cả hai đầu, `FEISHU_APP_SECRET` chỉ dùng cho chế độ ứng dụng/Stream Bot; `.env.example` bổ sung chú thích inline; đồng bộ hướng dẫn tiếng Anh.
- 🤝 **FAQ bổ sung mục chẩn đoán kết nối Ollama thất bại (Q12c)** — Bao phủ 5 điểm kiểm tra: service chưa khởi động, cấu hình URL sai, thiếu tiền tố model, model chưa tải về, tường lửa từ xa (fixes #854).
- 🌉 **README bổ sung hướng dẫn dùng nguồn dữ liệu Longbridge** — README tiếng Trung/Anh/phồn thể nêu rõ ranh giới Longbridge "ưu tiên / dự phòng / không gọi khi chưa cấu hình"; sửa liên kết đường dẫn tương đối trong `docs/`; cấu hình `LONGBRIDGE_PRINT_QUOTE_PACKAGES` được căn chỉnh với code và `.env.example`.
- 🐋 **Mô tả phiên bản cho kịch bản cài đặt Docker** — Bổ sung tài liệu tối thiểu, nêu rõ trong kịch bản cài đặt Docker nên dựa vào Git tag / tag image để xác định phiên bản (fixes #1091).

## [3.12.0] - 2026-04-01

### Điểm nổi bật

- 📊 **Trang backtest thêm giao diện "kiểm chứng ngày kế tiếp"** — Có thể xem dự đoán AI so với biến động thực tế ngày kế tiếp theo cổ phiếu và khoảng ngày, tái sử dụng kết quả phân tích lịch sử và backtest 1 ngày, nhanh chóng kiểm chứng độ chính xác của phân tích.
- 🔧 **Đơn giản hoá trải nghiệm tích hợp LLM** — Văn bản phía người dùng được thống nhất thành "主模型 / 备选模型 / 模型渠道" (model chính / model dự phòng / kênh model), không còn coi LiteLLM là khái niệm người dùng thông thường bắt buộc phải học, các key cấu hình hiện có vẫn giữ tương thích.
- 🐳 **Tăng cường độ ổn định runtime của Docker / WebUI** — Sửa các vấn đề cấu hình không có hiệu lực sau khi lưu cài đặt hệ thống, thiếu log giai đoạn đầu khởi động, tái sử dụng tài nguyên tĩnh build sẵn, giảm ma sát vận hành khi triển khai container hoá.
- 🔒 **Đồng thời tăng cường bảo mật và ổn định đồng thời (concurrency)** — Webhook đầu vào Discord bổ sung xác minh chữ ký Ed25519, sửa các vấn đề trạng thái dùng chung không được khoá khi chạy đồng thời, thông báo ở chế độ thông báo từng cổ phiếu bị tái sử dụng đồng thời.
- 🖥️ **Trau chuốt chi tiết desktop và tác vụ định kỳ** — Trình cài đặt Windows hỗ trợ tự chọn thư mục cài đặt, bộ lập lịch định kỳ tích hợp nhận biết thay đổi SCHEDULE_TIME khi đang chạy, chạy tiếp từ điểm dừng đổi sang đánh giá theo múi giờ thị trường.

### Tính năng mới

- 📊 **Trang backtest thêm giao diện "kiểm chứng ngày kế tiếp / cửa sổ 1 ngày"** — Có thể xem dự đoán AI, biến động thực tế ngày kế tiếp và độ chính xác trong khoảng lọc theo mã cổ phiếu và khoảng ngày phân tích, được triển khai bằng cách tái sử dụng kết quả phân tích lịch sử và backtest 1 ngày.
- 🏷️ **Trang cài đặt Web thêm thẻ thông tin phiên bản** — `apps/dsa-web` giờ sẽ tiêm phiên bản gói frontend và thời gian build lúc build, trang cài đặt hệ thống thêm khối chỉ đọc "版本信息" (thông tin phiên bản), hiển thị `WebUI 版本 / 构建标识 / 构建时间`; khi `package.json` vẫn là phiên bản giữ chỗ `0.0.0`, sẽ tự quay về mã định danh build, thuận tiện xác nhận nhanh tài nguyên tĩnh hiện tại đã có hiệu lực hay chưa sau khi build lại Docker.
- 🪟 **Trình cài đặt desktop Windows hỗ trợ tự chọn thư mục cài đặt** — Trình cài đặt đổi sang hỗ trợ tuỳ chỉnh thư mục cài đặt trong trình hướng dẫn cài đặt; sau khi cài vào ổ đĩa không mặc định vẫn dùng logic thư mục ở trạng thái đóng gói hiện có để đọc ghi `.env`, `data/stock_analysis.db` và `logs/desktop.log` bên cạnh thư mục cài đặt, đồng thời giữ cách phân phối không cần cài đặt `win-unpacked`. Trình cài đặt chỉ hỗ trợ cài cho người dùng hiện tại, đã vô hiệu nâng quyền quản trị viên (`allowElevation: false`), và chặn chọn thư mục được hệ thống bảo vệ qua NSIS `.onVerifyInstDir`.

### Cải tiến

- 🔎 **Thu hẹp phạm vi lấy bổ sung nội dung trang của SerpAPI** — Kết quả tìm kiếm tự nhiên không còn lấy đồng bộ nội dung trang web cho từng mục; giờ chỉ lấy bổ sung trễ trong ngân sách timeout ngắn hơn cho số rất ít kết quả ở vị trí cao mà tóm tắt rõ ràng không đủ, và ưu tiên tái sử dụng tóm tắt có cấu trúc mà SerpAPI đã trả về, giảm độ trễ đuôi của chuỗi tìm kiếm và rủi ro khuếch đại do trang chậm.
- 🤖 **Đơn giản hoá trải nghiệm tích hợp LLM** — Văn bản tích hợp model AI hướng tới người dùng đã được thống nhất thành "主模型 / Agent 主模型 / 备选模型 / 模型渠道 / 高级模型路由配置" (model chính / model chính của Agent / model dự phòng / kênh model / cấu hình định tuyến model nâng cao); trang cài đặt Web, metadata cấu hình, gợi ý kiểm tra và tài liệu Trung-Anh không còn coi LiteLLM là khái niệm người dùng thông thường mặc định phải học, các key cấu hình `LITELLM_*` / `LLM_CHANNELS` hiện có vẫn giữ tương thích.

### Sửa lỗi

- 🚀 **Lộ ra nguyên nhân gốc thực khi thất bại ở giai đoạn đầu khởi động** — `python main.py` giờ hiển thị nguyên nhân gốc thực qua stderr, giai đoạn bootstrap không còn ghi log file vào thư mục `logs/` hardcode, log file được hoãn tạo cho đến khi `config.log_dir` khả dụng, tránh khởi động bình thường để lại file log ở đường dẫn không mong muốn.
- 🐳 **Runtime WebUI trong Docker ưu tiên tái sử dụng tài nguyên tĩnh build sẵn** — `prepare_webui_frontend_assets()` giờ sẽ kiểm tra trước xem `static/index.html` có sẵn trong image có thể tái sử dụng trực tiếp không; khi runtime container không chứa thư mục mã nguồn `apps/dsa-web` và chưa cài `npm`, cũng không báo nhầm "未找到前端项目，无法自动构建" (không tìm thấy dự án frontend, không thể tự build), từ đó khôi phục khả năng mở WebUI sau khi triển khai Docker.
- 🐳 **Cấu hình có hiệu lực sau khi lưu cài đặt hệ thống WebUI trong Docker** — Trong kịch bản Docker, sau khi WebUI lưu `STOCK_LIST`, `SCHEDULE_ENABLED`, `SCHEDULE_TIME`, `SCHEDULE_RUN_IMMEDIATELY`, `RUN_IMMEDIATELY`, `Config` sẽ ưu tiên đọc giá trị mới trong `.env` đã lưu bền vững, tránh bị biến môi trường cũ tiêm lúc tạo container ghi đè.
- 📈 **Tăng LLM max_tokens cho tổng kết thị trường** — Chuỗi sinh tổng kết thị trường nâng `max_tokens` của LLM từ `2048` lên `8192`, giảm khả năng đầu ra tổng kết dài bị `MAX_TOKENS` cắt sớm khiến nội dung chưa hoàn tất.
- ⏰ **Bộ lập lịch định kỳ tích hợp nhận biết thay đổi SCHEDULE_TIME lúc runtime** — Bộ lập lịch giờ sẽ nhận biết thay đổi `SCHEDULE_TIME` sau khi WebUI lưu trong lúc đang chạy, và gắn lại daily job ở lượt kiểm tra kế tiếp.
- 🪟 **Trình chỉnh sửa kênh của Windows Release giữ tiền tố model MiniMax** — Khi điền `minimax/<模型名>` ở chế độ kênh, cả chuẩn hoá ở backend lẫn danh sách model runtime ở trang cài đặt Web đều giữ nguyên giá trị đó, không còn ghi đè nhầm thành `openai/minimax/<模型名>`.
- 🤖 **Webhook đầu vào Discord bổ sung xác minh chữ ký Ed25519** — `DiscordPlatform` giờ kiểm tra chữ ký Discord Interaction dựa trên `X-Signature-Ed25519`, `X-Signature-Timestamp` và body request gốc; khi thiếu header chữ ký, định dạng khoá công khai không hợp lệ hoặc chữ ký không khớp sẽ từ chối request ngay, đồng thời kiểm tra cửa sổ hiệu lực ±5 phút cho timestamp để chống tấn công phát lại.
- ⚙️ **Làm rõ quan hệ cấu hình STOCK_GROUP_N / EMAIL_GROUP_N** — Nêu rõ quan hệ với `STOCK_LIST`, và trong kiểm tra cấu hình sẽ đưa ra warning cho các nhóm email vượt ngoài `STOCK_LIST`.
- 🗓️ **Chạy tiếp từ điểm dừng đổi sang đánh giá theo múi giờ thị trường và lịch giao dịch** (fixes #880) — Kiểm tra sự tồn tại dữ liệu cổ phiếu không còn dùng trực tiếp ngày tự nhiên của server, mà phân giải "ngày giao dịch mới nhất có thể tái sử dụng" theo múi giờ thị trường riêng của cổ phiếu A (Trung Quốc) / cổ phiếu Hồng Kông / cổ phiếu Mỹ.
- 📨 **Chế độ thông báo từng cổ phiếu không còn tái sử dụng đồng thời instance thông báo dùng chung** — `StockAnalysisPipeline.run()` giờ vẫn giữ phân tích cổ phiếu đồng thời, nhưng chuyển thông báo tức thời khi `SINGLE_STOCK_NOTIFY=true` sang gửi tuần tự ở phía thu thập kết quả.
- 🔇 **Gợi ý suy giảm giá thời gian thực được thu gọn thành một lần cảnh báo** — Luồng phân tích chính khi lấy tên cổ phiếu không còn kích hoạt sớm một lần truy vấn giá thời gian thực; chỉ khi tất cả nguồn dữ liệu đều không khả dụng mới nhắc rằng đã suy giảm về giá đóng cửa lịch sử để tiếp tục phân tích.
- 🔍 **Tìm kiếm tin tức tiếng Trung cho cổ phiếu A (Trung Quốc) khôi phục ưu tiên tiếng Trung** — `search_stock_news()` giờ khi provider đầu tiên chủ yếu trả về tin tiếng Anh sẽ tiếp tục thử các engine tiếp theo, và xếp tin tiếng Trung trong cùng lô lên trước.
- 🔒 **Bổ sung khoá thống nhất cho trạng thái dùng chung khi chạy đồng thời** — Sửa lỗi trạng thái dùng chung thiếu khoá thống nhất khi chạy đồng thời, tránh data race trong kịch bản đa luồng.

### Kiểm thử

- 🧪 **Bổ sung test hồi quy thông tin phiên bản ở trang cài đặt** — Thêm khẳng định render thông tin phiên bản ở trang cài đặt Web, và bao phủ logic phiên bản giữ chỗ `0.0.0` tự quay về mã định danh build.
- 🧪 **Tăng cường hồi quy quản trị UI và đường then chốt** — Bổ sung test component như `SidebarNav`, `ChatPage`, `BacktestPage`, và thêm guard UI governance, liên tục ngăn phần tử tương tác đưa lại thuộc tính `title` gốc hoặc style `input-terminal` cũ quay trở lại. Đồng bộ cập nhật kiểm chứng liên quan đến smoke / markdown drawer, bao phủ chuỗi chính then chốt sau khi nâng cấp theme.

## [3.11.0] - 2026-03-27

### Điểm nổi bật

- 🎨 **Bàn làm việc Web hoàn thành một đợt thống nhất UI và nâng cấp hai theme** — Trang chủ, hỏi đáp cổ phiếu, backtest, danh mục và trang cài đặt được thu gọn thêm về design token, bề mặt nhập liệu và cách biểu đạt trạng thái thống nhất; thêm theme sáng hoàn chỉnh, hỗ trợ chuyển sáng / tối bằng một lần bấm và lưu bền vững.
- 🤖 **Năng lực Bot / Agent được bổ sung lại vào nhánh chính** — Khôi phục các lệnh `/history`, `/strategies`, `/research`, `/ask` tiếp tục hỗ trợ so sánh nhiều cổ phiếu và góc nhìn danh mục; chuỗi Deep Research, giám sát sự kiện và thăm dò schedule được nối lại vào năng lực mainline.
- 🔒 **Đồng thời tăng cường bảo mật và ổn định runtime** — Sửa rủi ro vượt giới hạn tốc độ qua `X-Forwarded-For`, khôi phục đường cài đặt LiteLLM từ PyPI chính thức, khởi tạo Tushare không còn phụ thuộc SDK cục bộ, giảm điểm yếu khi đóng gói Docker, desktop và dựng lại môi trường.
- 🖥️ **Tiếp tục trau chuốt chi tiết sử dụng hằng ngày** — Sửa các vấn đề gửi tự động hoàn thành cổ phiếu Hồng Kông ở trang chủ, nhấp nháy theme ở màn hình đầu trang đăng nhập, tên cổ phiếu dài bị chồng lấp trong lịch sử, và toàn bộ thông báo bị gián đoạn khi Telegram phân tích Markdown thất bại.

### Tính năng mới

- 🎨 **Ra mắt theme sáng hoàn toàn mới và chuyển đổi hai theme** — Bàn làm việc Web thêm theme sáng hoàn chỉnh, và hỗ trợ chuyển chế độ sáng / tối bằng một lần bấm trong sidebar; lựa chọn theme được lưu bền vững, sau khi làm mới trang vẫn giữ tuỳ chọn hiện tại. Lần nâng cấp này không phải tinh chỉnh phối màu cục bộ, mà là vẽ lại toàn bộ light theme cho phân cấp thẻ, độ tương phản đường biên, bề mặt nhập liệu, gợi ý trạng thái và nền trang.
- 🤖 **Bổ sung lại năng lực Agent / Bot bị thiếu ở nhánh chính** — `#648` / `#649` đã được bổ sung lại vào `main`: Bot khôi phục `/history`, `/strategies`, `/research`, `/ask` giữ so sánh nhiều cổ phiếu và góc nhìn danh mục; cấu hình Deep Research và Event Monitor lại hiển thị và chỉnh sửa được ở trang cài đặt Web, chế độ schedule cũng được nối lại thăm dò cảnh báo sự kiện.

### Cải tiến

- 🖥️ **Các trang cốt lõi thống nhất về cùng một ngôn ngữ thị giác bàn làm việc** — `Home / Chat / Backtest / Portfolio / Settings` được thu gọn thêm về design token dùng chung, hệ thống nhập liệu `input-surface`, cách biểu đạt trạng thái rỗng/lỗi và ngữ nghĩa lớp phủ ngăn kéo, giảm sự rời rạc thị giác giữa các trang và trôi dạt style riêng cục bộ.
- 💬 **Tăng cường khả năng tiếp cận tương tác và phản hồi của hỏi đáp cổ phiếu** — Trang hỏi đáp cổ phiếu tăng cường xuất phiên, gửi thông báo, sao chép tin nhắn, xoá lịch sử và gợi ý ngữ cảnh câu hỏi tiếp theo; thao tác trên phản hồi AI không còn quá phụ thuộc vào hover, thiết bị cảm ứng và màn hình nhỏ cũng chạm trực tiếp được các nút then chốt.
- 📊 **Tiếp tục chuẩn hoá bề mặt và cách biểu đạt trạng thái của trang backtest và danh mục** — Control lọc, trạng thái boolean, bảng kết quả và thẻ tổng hợp ở trang backtest được thống nhất về các primitive nhập liệu/trạng thái dùng chung; phản hồi nhập, gợi ý làm mới tỷ giá, trạng thái rỗng và thông tin cảnh báo ở trang danh mục được quy về component dùng chung, giảm triển khai trùng lặp ở cấp trang.
- 🧭 **Tối ưu phối hợp điều hướng và lớp vỏ trang** — Chuyển theme ở sidebar, huy hiệu hoàn thành của hỏi đáp cổ phiếu, lớp phủ ngăn kéo trên di động và hợp đồng cuộn nội dung chính được thống nhất thêm; trải nghiệm chuyển trang của trang chủ, hỏi đáp cổ phiếu và backtest trên desktop và di động ổn định hơn.

### Kiểm thử

- 🧪 **Tăng cường hồi quy quản trị UI và đường then chốt** — Bổ sung test component như `SidebarNav`, `ChatPage`, `BacktestPage`, và thêm guard UI governance, liên tục ngăn phần tử tương tác đưa lại thuộc tính `title` gốc hoặc style `input-terminal` cũ quay trở lại. Đồng bộ cập nhật kiểm chứng liên quan đến smoke / markdown drawer, bao phủ chuỗi chính then chốt sau khi nâng cấp theme.

### Sửa lỗi

- 🌗 **Theme mặc định ở màn hình đầu Web được đặt sẵn là tối** — `apps/dsa-web/index.html` giờ sẽ đọc tuỳ chọn theme đã lưu cục bộ trước khi React mount; nếu chưa có giá trị đã lưu, sẽ lập tức đặt sẵn `dark` cho `<html>` và đồng bộ `color-scheme`, tránh trang chủ và trang đăng nhập nháy theme sáng trước ở màn hình đầu.
- 🔐 **Thu gọn lớp theme độc lập của trang đăng nhập** — Ô nhập, nhãn, nút chuyển đổi và văn bản nút ở trang đăng nhập giờ dùng token thị giác `--login-*` độc lập, không còn kế thừa màu chữ theme sáng/tối toàn cục; kể cả khi trình duyệt cache theme sáng, trang đăng nhập vẫn giữ thị giác tối ổn định và hiển thị ô nhập mật khẩu màu xanh lơ, tránh chấm mật khẩu và văn bản thành màu đen.
- 🖥️ **Sửa nhập mã cổ phiếu Hồng Kông ở trang chủ** — Ô nhập phân tích ở trang chủ Web giờ chấp nhận đúng mã cổ phiếu Hồng Kông và mục cổ phiếu Hồng Kông được chọn từ tự động hoàn thành, bổ sung nhận diện các định dạng như `00700.HK` / `HK00700`, tránh báo nhầm “请输入有效的股票代码或股票名称” (vui lòng nhập mã hoặc tên cổ phiếu hợp lệ) khi gửi.

- 🔒 **Sửa cách lấy X-Forwarded-For của giới hạn tốc độ xác thực (CWE-345)** (#841 / #842) — `get_client_ip()` đổi từ lấy giá trị ngoài cùng bên trái của `X-Forwarded-For` sang giá trị ngoài cùng bên phải, ngăn kẻ tấn công giả mạo header để xoay vòng bucket giới hạn tốc độ và vượt qua bảo vệ chống brute-force; chỉ ảnh hưởng kịch bản triển khai `TRUST_X_FORWARDED_FOR=true` với một lớp reverse proxy tin cậy, môi trường nhiều lớp proxy cần đánh giá cấu hình theo tài liệu triển khai.
- 📦 **Khôi phục cài đặt LiteLLM từ PyPI chính thức và khoá giới hạn trên an toàn** — `requirements.txt` dùng lại đường cài đặt PyPI chính thức `pip install litellm`, và trong khi giữ yêu cầu tối thiểu lịch sử `>=1.80.10` thì thêm giới hạn trên an toàn `<1.82.7`, tránh cài nhầm các phiên bản rủi ro `1.82.7` / `1.82.8` đã bị gỡ; script đóng gói desktop Windows cũng đồng bộ quay về chuỗi tiêu chuẩn `pip install -r requirements.txt`, giảm chi phí bảo trì do nhánh tải về đặc biệt.
- 📨 **Telegram phân tích Markdown thất bại thì quay về văn bản thuần** (fixes #850) — `src/notification_sender/telegram_sender.py` giờ khi Telegram trả về `HTTP 400` kèm `can't parse entities` / lỗi phân tích Markdown sẽ tự bỏ `parse_mode` rồi thử gửi lại dạng văn bản thuần, tránh nội dung như `*ST` trực tiếp khiến toàn bộ thông báo thất bại.
- 🔢 **Giá thời gian thực cổ phiếu A (Trung Quốc) trùng mã giữ gợi ý sàn giao dịch** (fixes #852) — `DataFetcherManager` và `TushareFetcher` giờ giữ các gợi ý Thượng Hải/Thâm Quyến tường minh như `SZ000001` / `000001.SZ`, nhánh suy giảm giá thời gian thực Tushare phiên bản cũ không còn đánh giá nhầm `000001` sàn Thâm Quyến thành chỉ số Thượng Hải `sh000001`.
- 🎯 **Điểm mua thứ cấp của đa Agent không còn sao chép mù quáng điểm mua lý tưởng** (fixes #851) — Khi kết quả đa tác tử thiếu `secondary_buy` độc lập, bảng điều khiển giờ ưu tiên hiển thị `N/A` thay vì sao chép cứng giá trị fallback thành giống hệt `ideal_buy`, giảm hiển thị hai điểm mua gây hiểu lầm.
- 🧩 **Khởi tạo Tushare không còn phụ thuộc cứng vào gói SDK cục bộ** — `TushareFetcher` giờ dùng trực tiếp HTTP client tích hợp để truy cập Tushare Pro, không còn phải `import tushare` ở giai đoạn khởi động mới khởi tạo được; sửa lỗi báo sớm `No module named 'tushare'` do thiếu gói `tushare` sau khi đóng gói Docker, desktop hoặc dựng lại môi trường, và bổ sung test hồi quy tương ứng.
- ⚙️ **Workflow `daily_analysis` bổ sung ánh xạ `DEEPSEEK_API_KEY`** — Workflow phân tích hằng ngày trên GitHub Actions giờ truyền đúng `DEEPSEEK_API_KEY`, tránh tác vụ trên cloud đã cấu hình khoá nhưng lúc runtime không nhận được biến môi trường tương ứng.
- 🖥️ **Cắt ngắn và hiển thị khi hover tên cổ phiếu quá dài trong danh sách lịch sử** (fixes #815) — Tên cổ phiếu quá dài trong danh sách lịch sử giờ sẽ tự cắt ngắn theo loại ký tự (tiếng Anh 15/tiếng Trung 8/hỗn hợp 10 ký tự), mặc định hiển thị kết quả đã cắt, khi hover hiển thị tên đầy đủ; giải quyết vấn đề tên cổ phiếu chồng lấp với chữ của nhãn trạng thái bên phải ở độ phân giải 1920x1080. Thêm hàm tiện ích `stockName.ts` và bổ sung test tương ứng.

### Tài liệu

- 🧾 **Lối vào quyên góp trong README được cập nhật thành mã QR Xiaohongshu** — Lối vào tài trợ trong README và các mô tả Trung-Anh được cập nhật thành tư liệu mã QR Xiaohongshu (小红书), giữ cách hiển thị nhất quán.

## [3.10.1] - 2026-03-24

### Tính năng mới

- 🔔 **Công tắc thông báo phân tích trên Web** (#808) — Cạnh nút phân tích ở trang chủ thêm ô chọn「推送通知」(gửi thông báo), mặc định được chọn; khi bỏ chọn, lần phân tích này sẽ không gửi thông báo Telegram/WeCom (企业微信) v.v. API `POST /api/v1/analysis/analyze` thêm trường `notify` (`bool`, mặc định `true`), khi không truyền hành vi giống trước khi sửa, Bot và tác vụ định kỳ không bị ảnh hưởng.

### Cải tiến

- 🖥️ **Tối ưu phối hợp bố cục và lớp vỏ của trang hỏi đáp cổ phiếu / backtest** — Thống nhất container trang Chat / Backtest, trạng thái UI dùng chung và đường tương tác hỏi đáp tiếp theo, gỡ một phần giới hạn chiều cao hardcode, giúp hành vi lấp đầy và cuộn trong khung điều hướng liền mạch hơn.
- 🎨 **Tiếp tục hội tụ thị giác toàn cục và component dùng chung** — Light theme đưa vào hệ thống đổ bóng HSL động, thống nhất trạng thái kích hoạt của sidebar, độ tương phản của component cảnh báo và style bong bóng chat, đồng thời thu gọn một phần style inline rải rác thành biến CSS có ngữ nghĩa, tăng tính nhất quán và khả năng bảo trì.

### Sửa lỗi

- 🖼️ **Khôi phục chọn file ở nhập thông minh trong cài đặt hệ thống** — Sửa lỗi hai nút “选择图片 / 选择文件” (chọn ảnh / chọn file) trong module “系统设置 > 基础设置 > 智能导入” (cài đặt hệ thống > cài đặt cơ bản > nhập thông minh) bấm không phản hồi.
- 🖥️ **Sửa cuộn và phân lớp tương tác trên di động** — Giải quyết xung đột z-index khiến menu chuyển theme trên di động bị nội dung chính che khuất, và khôi phục cuộn dọc bình thường trong kịch bản báo cáo dài ở trang chủ, không ảnh hưởng hành vi cuộn hiện có của các trang khác.
- 🧾 **Tăng cường làm sạch khi sao chép văn bản thuần từ Markdown** — Cải tiến thuật toán xuất văn bản thuần, khi sao chép báo cáo phân tích sẽ loại bỏ ổn định hơn các dấu vết Markdown như dấu phân cách bảng, tăng độ sạch của nội dung chia sẻ và lưu trữ.
- 🧠 **Trading philosophy injection bao phủ toàn chuỗi legacy + Agent** (#810) — `GeminiAnalyzer`, chế độ đơn Agent và Prompt skill-aware giờ dùng chung một trạng thái tiêm chiến lược; chỉ khi ngầm quay về mặc định tích hợp `bull_trend` mới giữ gợi ý kiểu xu hướng cũ, lựa chọn chiến lược tường minh hoặc skill mặc định tuỳ chỉnh không còn bị lén chồng thêm baseline tăng giá `MA5>MA10>MA20`.
- 🛠️ **Ổn định chuỗi cài phụ thuộc của CI backend** (#835) — Tách giai đoạn backend gate, thêm thử lại cho việc cài phụ thuộc, và điều chỉnh nguồn cài `litellm` dùng cho CI sang nguồn GitHub ổn định hơn, giảm thất bại ngẫu nhiên của backend gate do dao động khi phân giải phụ thuộc.
- 🪟 **Build phát hành desktop Windows khôi phục tương thích cài đặt LiteLLM** — `scripts/build-backend.ps1` giờ sẽ lọc trước gói nguồn GitHub của LiteLLM trong `requirements.txt`, rồi tải zipball của tag tương ứng về cục bộ, gỡ thư mục tuỳ chọn `enterprise/` của upstream rồi mới cài, né lỗi Poetry trên Windows runner khi build wheel đã đóng gói nhầm thư mục thành file; đồng thời bổ sung kiểm tra mã thoát của `pip install`, tránh việc cài phụ thuộc thất bại chỉ lộ ra như lỗi thứ cấp ở giai đoạn kiểm tra `python-multipart` sau đó.

### Kiểm thử

- 🧪 **Bổ sung độ phủ hồi quy cho hỏi đáp cổ phiếu / backtest / nhập thông minh** — Đồng bộ cập nhật kỳ vọng smoke E2E, bổ sung khẳng định hồi quy cho `DashboardStateBlock`, trang Chat, chọn file ở nhập thông minh và các tương tác liên quan, đảm bảo đường then chốt sau các điều chỉnh UI gần đây vẫn vượt qua ổn định.

## [3.10.0] - 2026-03-24

### Điểm nổi bật

- 🔎 **Tự động gợi ý và công cụ chỉ mục mở rộng ra ba thị trường** — Chuỗi tạo chỉ mục gợi ý giờ đây bao phủ đồng thời cổ phiếu A (Trung Quốc), cổ phiếu Hồng Kông và cổ phiếu Mỹ; đi kèm là công cụ lấy danh sách cổ phiếu Tushare mới và dữ liệu chỉ mục tĩnh đầy đủ hơn, giúp ô tìm kiếm ở trang chủ đi từ "dùng được" tới "đầy đủ hơn, ổn định hơn".
- 🖥️ **Tiếp tục hoàn thiện trải nghiệm Dashboard và xem báo cáo** — Panel Dashboard ở trang chủ, ranh giới trạng thái, phân cấp phông chữ và mật độ bảng của báo cáo đầy đủ đã được thống nhất một lượt; chi tiết báo cáo cũng được bổ sung sao chép Markdown/văn bản thuần và tương tác nút đáng tin cậy hơn, giảm vướng mắc khi xem và chia sẻ báo cáo lịch sử.
- 🤖 **Ranh giới ngữ nghĩa giữa Agent skill và thị trường rõ ràng hơn** — skill bundle, chiến lược mặc định, ngữ nghĩa tổng hợp backtest và các giao diện tương thích được hội tụ thêm; đồng thời Prompt phân tích không còn mặc định cố định ngữ cảnh cổ phiếu A, phân tích cổ phiếu Mỹ và cổ phiếu Hồng Kông cũng có thể sinh nội dung phù hợp hơn theo quy tắc của từng thị trường.
- ⏰ **Khả năng hẹn giờ và cấu hình desktop sát với tình huống sử dụng thực tế hơn** — Ứng dụng desktop hỗ trợ nhập/xuất `.env`; `python main.py --schedule --stocks ...` cũng không còn mang nhầm ảnh chụp danh sách cổ phiếu lúc khởi động vào các lần chạy theo lịch sau đó, tác vụ hẹn giờ sẽ theo `STOCK_LIST` được lưu mới nhất.
### Tính năng mới

- 💾 **Lối vào sao lưu/khôi phục `.env` trên desktop** (#754) — Trang cài đặt hệ thống ở chế độ desktop có thêm nút `导出 .env` (Xuất .env) / `导入 .env` (Nhập .env), cho phép sao lưu trực tiếp cấu hình đã lưu hiện tại, hoặc gộp các cặp khóa-giá trị từ tệp sao lưu để khôi phục vào `.env` của desktop hiện tại; việc nhập dùng lại cơ chế bảo vệ xung đột `config_version` và chuỗi tải lại runtime hiện có, không thay đổi đường dẫn chế độ portable hiện có của desktop.
- 📊 **Công cụ lấy danh sách cổ phiếu Tushare** — Thêm `scripts/fetch_tushare_stock_list.py`, hỗ trợ lấy thông tin danh sách cổ phiếu A, cổ phiếu Hồng Kông, cổ phiếu Mỹ từ Tushare Pro và lưu thành CSV, có đọc phân trang, giới hạn tốc độ thông minh, xử lý lỗi và hiển thị tiến độ; thêm tài liệu hướng dẫn tương ứng `docs/TUSHARE_STOCK_LIST_GUIDE.md`.
- 🔎 **Script tạo chỉ mục hỗ trợ đa thị trường** — `generate_index_from_csv.py` được tái cấu trúc để hỗ trợ hai nguồn dữ liệu Tushare và AkShare, đồng thời bao phủ ba thị trường cổ phiếu A, cổ phiếu Hồng Kông, cổ phiếu Mỹ; thêm ánh xạ bí danh phân loại theo thị trường (bí danh phổ biến của cổ phiếu A, cổ phiếu Hồng Kông, viết tắt tiếng Anh thường dùng của cổ phiếu Mỹ); thêm tham số `--source` để chuyển nguồn dữ liệu, tham số `--test` cho chế độ kiểm tra; lọc nghiêm ngặt các bản ghi DUMMY của cổ phiếu Mỹ.
- 🔎 **Tăng cường script tạo chỉ mục** — `generate_stock_index.py` thêm chế độ kiểm thử `--test`/`-t` và chế độ xuất chi tiết `--verbose`/`-v`, bổ sung thống kê phân bố theo thị trường, tối ưu định dạng xuất JSON.
- 📋 **Báo cáo đầy đủ ở trang chủ hỗ trợ sao chép hai chế độ** — Phần đầu chi tiết báo cáo lịch sử có thêm nút công cụ "Sao chép mã nguồn Markdown" và "Sao chép văn bản thuần"; nút đầu giữ nguyên cấu trúc Markdown gốc, nút sau loại bỏ các ký hiệu định dạng Markdown thường gặp, tiện cho việc chia sẻ, lưu trữ và so sánh giữa các báo cáo. Nhãn nút sao chép sẽ theo `REPORT_LANGUAGE` để giữ nhất quán Trung/Anh, tránh trang báo cáo tiếng Anh xuất hiện chữ cố định tiếng Trung.
- 🧩 **Trang phân tích cổ phiếu bổ sung hiển thị ngành/nhóm liên quan** (#669) — Luồng ghi phân tích cổ phiếu A giờ đây ghi `belong_boards` một lần vào `fundamental_context` / `fundamental_snapshot`, chi tiết báo cáo có cấu trúc đồng thời thêm trường `belong_boards` và `sector_rankings`; màn hình đầu trang phân tích cổ phiếu trên Web có thể hiển thị trực tiếp các nhóm ngành mà cổ phiếu thuộc về và việc chúng có lọt vào bảng xếp hạng tăng/giảm nhóm ngành trong ngày hay không; khi không có dữ liệu thì ẩn theo kiểu fail-open, không ảnh hưởng tới luồng phân tích chính hiện có.

### Cải tiến

- 🖥️ **Thống nhất panel Dashboard (PR7-2)** — Thêm `DashboardPanelHeader` và `DashboardStateBlock` làm component dùng chung cho các panel lịch sử, báo cáo, tin tức, tác vụ và độ minh bạch; thống nhất phân cấp tiêu đề, trạng thái đang tải/rỗng/lỗi và CSS variable token của các panel.
- 🖥️ **Thu gọn ranh giới trạng thái HomePage (PR7-2)** — Đưa vào hook `useHomeDashboardState`, tập trung logic chọn trạng thái từ `stockPoolStore`, loại bỏ việc suy diễn trạng thái cục bộ và định nghĩa callback lặp lại trong `HomePage`.
- 🧭 **Agent skill thống nhất về một ngữ nghĩa cấu hình duy nhất** — Multi-Agent runtime, API, Web chat và metadata cấu hình được hội tụ xoay quanh khái niệm `skill`; `/api/v1/agent/skills` trở thành điểm khám phá chính, `AGENT_SKILL_*` trở thành bề mặt cấu hình chính, metadata của skill tích hợp sẵn cũng bắt đầu khai báo các thông tin như bật mặc định, độ ưu tiên sắp xếp, market regime tag, giảm sự kết dính ngầm do chiến lược mặc định nằm rải rác trong code.
- 🔎 **Cập nhật dữ liệu chỉ mục tự động gợi ý** — Tạo lại `stocks.index.json`, bao phủ ba thị trường cổ phiếu A, cổ phiếu Hồng Kông, cổ phiếu Mỹ, nâng độ phủ của tự động gợi ý.
- 🧾 **Tinh chỉnh phông chữ Dashboard và mật độ bảng báo cáo đầy đủ** — Thu gọn phân cấp phông chữ ở thanh bên trang chủ, trạng thái rỗng và khu vực thao tác lịch sử, đồng thời điều chỉnh padding của `th/td` trong bảng báo cáo Markdown đầy đủ về khoảng 4-6px gọn hơn, để mật độ thông tin nhất quán hơn với nhịp thị giác hiện có của Dashboard.

### Sửa lỗi

- ⏰ **Chế độ hẹn giờ không còn khóa ảnh chụp danh sách cổ phiếu CLI lúc khởi động** — `python main.py --schedule --stocks ...` giờ đây không để các lần chạy theo lịch sau đó tiếp tục dùng danh sách cổ phiếu cũ lúc khởi động; trước mỗi lần kích hoạt, tác vụ hẹn giờ sẽ đọc lại `STOCK_LIST` được lưu mới nhất, đảm bảo cấu hình cổ phiếu theo dõi sau khi cập nhật qua WebUI hoặc `.env` được đưa vào các lần thông báo sau.
- 🌍 **LLM Prompt chèn ngữ cảnh động theo thị trường của cổ phiếu** — Chuỗi phân tích không còn cố định quy tắc thị trường là cổ phiếu A; system Prompt sẽ nhận diện cổ phiếu A, cổ phiếu Hồng Kông hay cổ phiếu Mỹ dựa trên mã cổ phiếu, rồi chèn mô tả vai trò và gợi ý quy tắc giao dịch tương ứng, giảm tình trạng lệch chuẩn hoặc sai lệch kết luận khi phân tích chéo thị trường.
- 🔎 **Khử trùng lặp ticker tái sử dụng trong tự động gợi ý cổ phiếu Mỹ** — `generate_index_from_csv.py` khi nhập CSV `us_basic` của Tushare sẽ gộp các ticker cổ phiếu Mỹ bị tái sử dụng theo `ts_code` trước, ưu tiên giữ bản ghi có khả năng còn đang được dùng, tránh việc `stocks.index.json` xuất hiện `canonicalCode` trùng lặp khiến tự động gợi ý trên Web hiển thị tên cũ hoặc gửi mã mơ hồ.
- 🧾 **Sửa độ ổn định tương tác sao chép trong chi tiết báo cáo Web** (#749) — Nút sao chép của "Kết quả phân tích gốc / Ảnh chụp phân tích" trong `ReportDetails` được bổ sung lớp có thể nhấp, tránh bị nội dung JSON bên dưới che phủ; thông báo sao chép của hai panel cũng được tách độc lập, không còn phản hồi gây hiểu lầm là sao chép một cái mà cả hai nút đều hiện "Đã sao chép".
- 📊 **Hội tụ ngữ nghĩa backtest của Agent skill và giao diện tương thích** — `get_skill_backtest_summary` giờ yêu cầu truyền `skill_id` một cách tường minh, khi thiếu sẽ trả về thông báo kiểm tra rõ ràng; khi kho chưa lưu trữ bền vững bản tổng hợp thật ở cấp skill sẽ trả về phản hồi unsupported/info rõ ràng, đồng thời giữ các trường tương thích `normalized` và `*_pct`, tránh dùng lại chỉ số overall gây hiểu lầm cho Agent hoặc người dùng.
- 🔧 **Gia cố hành vi chọn skill mặc định và lớp tương thích** — `allowed-tools` tiếp tục chỉ được giữ làm metadata của bundle `SKILL.md`, không còn rò rỉ vào việc chọn công cụ lúc runtime; `/api/v1/agent/strategies` khôi phục hình dạng payload cũ; khi truyền tường minh `skills: []` sẽ xóa ngữ cảnh cũ; khi người dùng chọn rõ một skill chiến lược thì không còn ngầm cộng thêm bull-trend mặc định, còn khi `AGENT_SKILLS` rỗng thì thống nhất chỉ quay về một skill mặc định chính duy nhất.

### Kiểm thử

- 🧪 **Mở rộng độ phủ kiểm thử component Dashboard (PR7-2)** — Thêm kiểm thử cho `ReportNews` và `TaskPanel`; tăng cường độ phủ assertion cho `HistoryList`, `ReportDetails`, `HomePage`, `useDashboardLifecycle` và `stockPoolStore`, bao gồm các tình huống như quay lui khi xóa, ngăn kéo trên di động và vòng đời tác vụ.
- 🧪 **Bổ sung kiểm thử tạo chỉ mục đa thị trường** — Thêm `tests/test_generate_index_from_csv.py`, bao phủ các đường chính như phân tích hai nguồn dữ liệu Tushare/AkShare, phán đoán đa thị trường, lọc DUMMY của cổ phiếu Mỹ và khử trùng lặp ticker.
- 🧪 **Hồi quy ghi nhóm ngành liên quan và hợp đồng API** — Thêm `tests/test_pipeline_related_boards.py`, đồng thời bổ sung kiểm thử hợp đồng cho lịch sử phân tích và giao diện phân tích, đảm bảo `belong_boards` / `sector_rankings` chỉ mở rộng tăng dần và giữ fail-open.
- 🧪 **Kiểm thử hồi quy ngữ nghĩa danh sách cổ phiếu ở chế độ hẹn giờ** — Thêm `tests/test_main_schedule_mode.py`, bao phủ các tình huống biên: chế độ hẹn giờ bỏ qua ảnh chụp `--stocks` lúc khởi động, còn chạy một lần vẫn giữ việc ghi đè cổ phiếu từ CLI.

### Tài liệu

- 📘 **Thêm tài liệu công cụ danh sách cổ phiếu Tushare** — Thêm `docs/TUSHARE_STOCK_LIST_GUIDE.md`, giải thích cách dùng công cụ lấy danh sách cổ phiếu, định dạng dữ liệu và các câu hỏi thường gặp.
- 🌍 **Bổ sung mô tả song ngữ cho chế độ hẹn giờ và nhóm ngành liên quan** — `docs/full-guide.md` / `docs/full-guide_EN.md` giờ nêu rõ scheduled mode sẽ đọc lại `STOCK_LIST` trước mỗi lần chạy, đồng thời bổ sung mô tả khả năng hiển thị nhóm ngành liên quan của cổ phiếu, giảm sai lệch kỳ vọng về cấu hình.
- 🧭 **Điều chỉnh văn bản tương thích thuật ngữ Agent** — README, tài liệu song ngữ, trang cài đặt và giao diện hỏi cổ phiếu tiếp tục dùng "chiến lược" làm tên gọi chính ở lối vào cho người dùng, đồng thời bổ sung `skill` làm tên gọi thống nhất nội bộ, giảm chi phí hiểu trong giai đoạn chuyển đổi.

## [3.9.0] - 2026-03-20

### Điểm nổi bật

- 🤖 **Chuỗi mô hình và ngôn ngữ báo cáo linh hoạt hơn** — Agent giờ có thể chọn chuỗi mô hình độc lập qua `AGENT_LITELLM_MODEL`, phân tích thường và báo cáo Agent cũng có thể xuất thống nhất một ngôn ngữ qua `REPORT_LANGUAGE=zh|en`, giảm các vấn đề trộn lẫn kiểu "nội dung tiếng Anh + vỏ tiếng Trung", và cho phép đội ngũ cân nhắc riêng chi phí, tốc độ và năng lực của phân tích chính và Agent.
- 🔎 **Hoàn tất một vòng tối ưu khép kín cho trải nghiệm phân tích ở trang chủ** — Trang chủ thêm tự động gợi ý cổ phiếu A, hỗ trợ tìm theo mã, tên tiếng Trung, pinyin và bí danh; đồng thời trạng thái Dashboard được thu về một store thống nhất, tương tác của lịch sử, báo cáo, tin tức và ngăn kéo Markdown ổn định hơn, các câu hỏi tiếp theo "Ask AI" cũng sẽ ưu tiên mang theo ngữ cảnh báo cáo hiện tại.
- 💬 **Tiếp tục mở rộng khả năng thông báo và tìm kiếm** — Thêm kênh thông báo hạng nhất Slack; SearXNG khi chưa cấu hình instance tự dựng có thể tự động khám phá instance công khai và suy giảm (fallback) theo vòng xoay có kiểm soát; sau khi sửa chuỗi tin tức theo thời hiệu của Tavily, bộ lọc thời hiệu nghiêm ngặt không còn loại nhầm sạch các kết quả hợp lệ.
- 💼 **Chuỗi danh mục và tổng kết thị trường ổn định hơn** — market review của cổ phiếu A có thể tùy chọn tích hợp TickFlow để tăng cường chỉ số và thống kê tăng/giảm; ghi sổ danh mục chuyển sang tuần tự hóa để thu hẹp khoảng thời gian bán vượt do đồng thời; lối vào làm mới tỷ giá và thông báo trạng thái bị vô hiệu hóa cũng rõ ràng hơn, giảm hiểu nhầm của người dùng.

### Tính năng mới

- 🔎 **Tự động gợi ý cổ phiếu trên Web (MVP)** — Ô nhập phân tích ở trang chủ thêm tự động gợi ý dựa trên chỉ mục cục bộ, hỗ trợ khớp theo mã cổ phiếu, tên tiếng Trung, pinyin và bí danh; sau khi chọn ứng viên sẽ gửi canonical code, và truyền `stock_name`, `original_query`, `selection_source` vào yêu cầu phân tích, trạng thái tác vụ và sự kiện SSE; khi tải chỉ mục thất bại sẽ tự động quay về chế độ nhập cũ, không chặn luồng gửi ban đầu. Đồng thời bổ sung bộ tải chỉ mục tĩnh, script tạo chỉ mục và kiểm thử hợp đồng front-end/back-end. Phát triển theo từng giai đoạn, giai đoạn một chỉ hỗ trợ cổ phiếu A.
- 💬 **Kênh thông báo hạng nhất Slack** — Thêm hỗ trợ thông báo Slack gốc, hỗ trợ cả hai cách tích hợp Bot Token và Incoming Webhook; khi cấu hình cả hai sẽ ưu tiên dùng Bot API, đảm bảo văn bản và hình ảnh được gửi tới cùng một kênh; chế độ Bot Token hỗ trợ tải ảnh lên (raw body POST, không dùng multipart); thêm các mục cấu hình `SLACK_BOT_TOKEN`, `SLACK_CHANNEL_ID`, `SLACK_WEBHOOK_URL`, workflow GitHub Actions đồng thời bổ sung việc truyền Secrets tương ứng.
- 🌍 **Ngôn ngữ đầu ra của báo cáo có thể cấu hình** (Issue #758) — Thêm `REPORT_LANGUAGE=zh|en`, mặc định `zh`; thiết lập ngôn ngữ sẽ được chèn đồng thời vào Prompt của phân tích thường và Agent, đồng thời bao phủ template Markdown/Jinja, fallback của thông báo, metadata `report_language` của lịch sử/API và chữ cố định trên trang báo cáo Web, tránh đầu ra trộn lẫn kiểu "nội dung tiếng Anh + vỏ tiếng Trung".
- 🚀 **Tách rời mô hình của Agent và phân tích thường** (Issue #692) — Thêm `AGENT_LITELLM_MODEL` (để trống thì kế thừa `LITELLM_MODEL`, không có tiền tố thì chuẩn hóa theo `openai/<model>`); chuỗi thực thi Agent và đánh dấu `is_primary/is_fallback` của `/api/v1/agent/models` chuyển sang dựa trên chuỗi mô hình thực tế của Agent; cấu hình hệ thống và kiểm tra lúc khởi động bổ sung kiểm tra `unknown_model/missing_runtime_source` cho `AGENT_LITELLM_MODEL`; trang cài đặt Web thêm lựa chọn mô hình chính của Agent và đồng bộ với cấu hình runtime ở chế độ kênh.
- 🔎 **Tự động khám phá instance công khai SearXNG và vòng xoay có kiểm soát** (#752) — Thêm `SEARXNG_PUBLIC_INSTANCES_ENABLED`, khi chưa cấu hình `SEARXNG_BASE_URLS` thì mặc định lấy danh sách instance công khai từ `searx.space`, và chọn instance theo thứ tự vòng xoay có kiểm soát; trong cùng một yêu cầu, khi gặp timeout, lỗi kết nối, HTTP khác 200 hoặc JSON không hợp lệ sẽ tự động chuyển sang instance tiếp theo. Người dùng đã cấu hình instance tự dựng giữ nguyên độ ưu tiên và ngữ nghĩa cũ; workflow GitHub Actions `daily_analysis` cũng đã hỗ trợ truyền tường minh công tắc này và hiển thị trạng thái hiện tại trong log khởi động.
- 📈 **TickFlow market review enhancement** (#632) — Thêm tùy chọn `TICKFLOW_API_KEY`; sau khi cấu hình, dữ liệu các chỉ số chính trong tổng kết thị trường cổ phiếu A sẽ ưu tiên thử TickFlow; nếu gói TickFlow hiện tại hỗ trợ truy vấn rổ mã, thống kê tăng/giảm thị trường cũng sẽ ưu tiên thử TickFlow. Khi thất bại hoặc không đủ quyền sẽ lập tức quay về chuỗi `AkShare / Tushare / efinance` hiện có; thứ tự fallback của bảng xếp hạng tăng/giảm nhóm ngành giữ nguyên. Lớp tích hợp đồng thời thích ứng với hợp đồng SDK thực tế: truy vấn chỉ số chính được lấy theo lô theo giới hạn mỗi yêu cầu, và `change_pct` / `amplitude` dạng tỷ lệ mà TickFlow trả về được chuyển thống nhất sang thang phần trăm nội bộ của dự án.

### Cải tiến

- **Dashboard state slice and workspace closure** — moved Home / Dashboard state into `stockPoolStore`, consolidated history selection, report loading, task syncing, polling refresh, and markdown drawer handling under a single state slice.
- **Dashboard panel standardization** — kept the current dashboard layout contract stable while unifying history, report, news, and markdown presentation with shared tokens, standardized states, and bounded in-panel scrolling for the history list.
- **Dashboard-to-chat follow-up bridge** — routed “Ask AI” follow-ups through report-context hydration instead of direct cross-page state coupling, while keeping chat sends usable when enriched history context is still loading.
- 💼 **Tuần tự hóa ghi đồng thời vào sổ danh mục** (#742) — Việc ghi/xóa sự kiện nguồn của danh mục giờ sẽ lấy khóa ghi tuần tự trước trên SQLite, giảm khoảng thời gian các lệnh bán đồng thời ghi giao dịch bán vượt vào sổ; giao diện ghi danh mục trực tiếp trả về `409 portfolio_busy` khi tranh chấp khóa, nhập CSV vẫn gửi từng dòng và tính trạng thái busy vào `failed_count`.
- 💱 **Bổ sung lối vào làm mới tỷ giá thủ công ở trang danh mục** (#748) — Trang Web `/portfolio` giờ hiển thị nút "Làm mới tỷ giá" trong thẻ "Trạng thái tỷ giá", gọi trực tiếp giao diện `POST /api/v1/portfolio/fx/refresh` hiện có; sau khi làm mới chỉ tải lại snapshot và dữ liệu rủi ro, đồng thời phản hồi kết quả "Đã cập nhật / Vẫn stale / Làm mới thất bại" bằng bản tóm tắt nội tuyến, giảm hiểu lầm của người dùng khi `fxStale` tồn tại lâu.

### Sửa lỗi

- 🔎 **Sửa ngữ nghĩa gửi bằng Enter của tự động gợi ý trên Web** — Tự động gợi ý cổ phiếu khi tìm thấy ứng viên không còn mặc định tô sáng mục đầu tiên; khi danh sách ứng viên đang mở nhưng người dùng chưa chọn rõ bằng phím mũi tên hoặc chuột, nhấn Enter sẽ tiếp tục gửi đầu vào gốc, tránh việc nhập thủ công bị ứng viên đầu tiên âm thầm ghi đè.
- 🌍 **Bổ sung ranh giới phân tích `REPORT_LANGUAGE` lúc khởi động và bản địa hóa hiển thị lịch sử** — `Config` lúc khởi động tiếp tục tuân theo ngữ nghĩa sẵn có "biến môi trường thật được ưu tiên, `.env` làm dự phòng", và đưa ra cảnh báo tường minh khi hai nguồn xung đột, giảm phán đoán sai do nguồn của `REPORT_LANGUAGE` không rõ ràng; đồng thời phản hồi chi tiết tiếng Anh của `/api/v1/history/{id}` sẽ bản địa hóa đồng bộ `sentiment_label`, Markdown lịch sử cũng nhận diện đúng emoji mức rủi ro của `bias_status` tiếng Anh, tránh hiển thị trộn Trung/Anh hoặc báo sai kiểu `乐观` (lạc quan) hay `🚨Safe`.
- 📰 **Sửa ánh xạ thời gian đăng trong tìm kiếm tin tức theo thời hiệu của Tavily** (#782) — Tavily trong tin tức cổ phiếu và các chiều thông tin yêu cầu thời hiệu nghiêm ngặt giờ sẽ dùng tường minh `topic="news"`, và tương thích cả hai trường thời gian đăng `published_date` / `publishedDate`; sửa lỗi Tavily rõ ràng có trả kết quả nhưng toàn bộ bị đánh dấu `drop_unknown` và loại bỏ ở giai đoạn lọc cứng sau đó, đồng thời khôi phục các chiều mang tính phân tích như phân tích tổ chức, kỳ vọng kết quả kinh doanh, phân tích ngành về tìm kiếm nguồn rộng, không còn bị ép thống nhất sang chế độ tin tức.
- 💱 **Sửa ngữ nghĩa vô hiệu hóa làm mới tỷ giá ở trang danh mục** (#772) — Khi `PORTFOLIO_FX_UPDATE_ENABLED=false`, `POST /api/v1/portfolio/fx/refresh` giờ trả về tường minh `refresh_enabled=false` và `disabled_reason`, trang Web `/portfolio` sẽ thông báo rõ "Làm mới tỷ giá trực tuyến đã bị vô hiệu hóa", không còn báo sai "Phạm vi hiện tại không có cặp tỷ giá nào để làm mới".
- 🤖 **Agent timeout and config hardening** — `AGENT_ORCHESTRATOR_TIMEOUT_S` now also protects the legacy single-agent ReAct loop, parallel tool batches stop waiting once the remaining budget is exhausted, and invalid numeric `.env` values fall back to safe defaults with warnings instead of crashing startup.
- 🌐 **CORS wildcard + credentials compatibility** — `CORS_ALLOW_ALL=true` no longer combines `allow_origins=["*"]` with credentialed requests, avoiding browser-side cross-origin failures in demo/development setups.
- 🧭 **Unavailable Agent settings hidden from Web UI** — Deep Research / Event Monitor controls are now treated as compatibility-only metadata in the current branch and are removed from the Settings page to avoid exposing non-functional toggles.

### Tài liệu

- Thêm hướng dẫn cấu hình mô hình cục bộ Ollama, đồng thời cập nhật `README.md` và `docs/README_EN.md` (Fixes #690)
- Hoàn thiện hướng dẫn cấu hình Ollama: bổ sung `OLLAMA_API_BASE` vào bảng biến môi trường và phần Note của `docs/full-guide.md` / `docs/full-guide_EN.md`, tránh người dùng tiếng Anh hiểu nhầm rằng Ollama không thể làm lối vào cấu hình độc lập; gộp các mục `OLLAMA_API_BASE` trùng lặp thành một mục duy nhất
- Làm rõ ranh giới quản trị đồng bộ tài liệu: bổ sung quy tắc đồng bộ mặc định giữa `README.md`, tài liệu chuyên đề, tài liệu song ngữ và ghi chú bàn giao, giảm trôi lệch tài liệu về sau

## [3.8.0] - 2026-03-17

### Điểm nổi bật

- 🎨 **Giao diện Web hoàn tất một vòng nâng cấp khung sườn** — App Shell mới, điều hướng bên, khả năng chủ đề (theme), luồng đăng nhập và cài đặt hệ thống đã được kết nối thành một trải nghiệm thống nhất, nền tải của ứng dụng desktop cũng đã được căn chỉnh.
- 📈 **Tiếp tục tăng cường ngữ cảnh phân tích** — Cổ phiếu Mỹ thêm thông tin tâm lý mạng xã hội, cổ phiếu A bổ sung ngữ cảnh có cấu trúc về báo cáo tài chính và cổ tức, Tushare tích hợp mới dữ liệu phân bố chip và tăng/giảm nhóm ngành.
- 🔒 **Nâng cao độ ổn định khi chạy và khả năng tương thích cấu hình** — Đăng xuất sẽ lập tức làm phiên cũ mất hiệu lực, khởi động hẹn giờ tương thích cấu hình cũ, việc điều chỉnh `MAX_WORKERS` khi đang chạy và phản hồi về cửa sổ thời hiệu tin tức rõ ràng hơn.
- 💼 **Chuỗi sửa lỗi danh mục hoàn chỉnh hơn** — Bán vượt sẽ bị chặn từ trước, giao dịch/dòng tiền/sự kiện doanh nghiệp sai có thể xóa trực tiếp để hoàn tác, thuận tiện sửa dữ liệu bẩn.

### Tính năng mới

- 📱 **Thông tin tâm lý mạng xã hội cho cổ phiếu Mỹ** — Thêm nguồn dữ liệu tâm lý mạng xã hội Reddit / X / Polymarket, cung cấp các chỉ số bổ sung như độ nóng mạng xã hội theo thời gian thực, điểm tâm lý và lượng nhắc đến cho phân tích cổ phiếu Mỹ; hoàn toàn tùy chọn, chỉ có hiệu lực với cổ phiếu Mỹ sau khi cấu hình `SOCIAL_SENTIMENT_API_KEY`.
- 📊 **Tăng cường cấu trúc hóa báo cáo tài chính và cổ tức cổ phiếu A** (Issue #710) — `fundamental_context.earnings.data` thêm trường `financial_report` và `dividend`; cổ tức được tính thống nhất theo "chỉ cổ tức tiền mặt, trước thuế", và bổ sung `ttm_cash_dividend_per_share` cùng `ttm_dividend_yield_pct`; `details` của API phân tích/lịch sử thêm các trường tùy chọn `financial_report`, `dividend_metrics`, giữ fail-open và tương thích ngược.
- 🔍 **Tích hợp giao diện chip và nhóm ngành của Tushare** — Thêm khả năng lấy dữ liệu phân bố chip và tăng/giảm nhóm ngành, đồng thời đưa thống nhất vào độ ưu tiên nguồn dữ liệu có thể cấu hình; mặc định phân biệt ngày giao dịch trong phiên/sau phiên theo giờ Thượng Hải để lấy số liệu, ưu tiên dùng giao diện Đồng Hoa Thuận của Tushare, khi cần thì suy giảm (fallback) sang Đông Tài.
- 🧱 **Nâng cấp khung sườn cơ bản của Web UI** — Xây dựng lại design token dùng chung và các component chung, thêm App Shell, Theme Provider, điều hướng bên, đồng thời điều chỉnh nền tải của Electron, đặt nền móng cho trải nghiệm thống nhất giữa Web / Desktop.
- 🔐 **Làm lại luồng đăng nhập và cài đặt hệ thống** — Tái cấu trúc luồng quản lý Login, Settings và Auth, bổ sung xử lý tường minh setup-state của xác thực, và làm cho hành vi của Web khớp với API cấu hình xác thực lúc runtime.
- 🧪 **Tăng cường hồi quy front-end và độ phủ smoke** — Thêm và mở rộng kiểm thử component cùng Playwright smoke coverage cho các đường then chốt như đăng nhập, trang chủ, chat, Shell trên di động, trang cài đặt, lối vào backtest.

### Thay đổi

- 🧭 **Các trang tích hợp hợp đồng bố cục Shell mới** — Home, Chat, Settings, Backtest đã thống nhất tích hợp container trang, ngăn kéo và quy ước cuộn mới, giảm sự không nhất quán về hành vi trang trong giai đoạn chuyển đổi UI.
- 💾 **Đồng bộ trạng thái trang cài đặt ổn định hơn** — Tối ưu việc giữ bản nháp, đồng bộ khi lưu trực tiếp và xử lý xung đột, giảm vấn đề trạng thái cấu hình front-end/back-end không nhất quán sau khi lưu ở cấp module.
- 🎭 **Hồi quy đường cơ sở thị giác của trang đăng nhập** — Trang đăng nhập khôi phục về đường cơ sở thị giác của nhánh `006` hiện có, đồng thời giữ logic trạng thái xác thực mới và mô hình tương tác biểu mẫu thống nhất.
- 🏛️ **Gia cố tài sản quản trị cộng tác AI** — Hội tụ và tăng cường ràng buộc nhất quán giữa `AGENTS.md`, `CLAUDE.md`, chỉ dẫn Copilot và script kiểm tra, giảm rủi ro tài sản quản trị trôi lệch lâu dài.

### Added

- **Web UI foundation refresh** — rebuilt shared design tokens and common primitives, introduced the app shell, theme provider, sidebar navigation, and Electron loading background alignment for the upgraded desktop/web experience
- **Settings and auth workflow overhaul** — rebuilt the Login, Settings, and Auth management flows, added explicit auth setup-state handling, and aligned the Web UI with the runtime auth configuration APIs
- **UI regression coverage and smoke checks** — expanded targeted frontend tests and added Playwright smoke coverage for login, home, chat, mobile shell, settings, and backtest entry flows

### Changed

- **Shell-driven page integration** — aligned Home, Chat, Settings, and Backtest with the new shell layout contract so routing, drawer behavior, and page-level scrolling are consistent during the UI migration
- **Settings state consistency** — refined draft preservation, direct-save synchronization, and conflict handling so module-level saves no longer leave the page out of sync with backend config state
- **Login visual baseline** — restored the login page visual treatment to the established `006` branch baseline while keeping the newer auth-state logic and unified form interaction model

### Sửa lỗi

- ⏰ **Chạy ngay khi khởi động hẹn giờ tương thích cấu hình cũ** (Issue #726) — Khi `SCHEDULE_RUN_IMMEDIATELY` chưa được thiết lập sẽ quay về đọc `RUN_IMMEDIATELY`, sửa vấn đề tương thích của `.env` cũ ở chế độ hẹn giờ sau khi nâng cấp; đồng thời làm rõ phạm vi áp dụng của hai mục cấu hình trong `.env.example` / README, và ghi chú rằng Outlook / Exchange bắt buộc OAuth2 hiện chưa được hỗ trợ.
- 🧵 **Cấu hình `MAX_WORKERS` khi đang chạy có hiệu lực và dễ giải thích hơn** (#633) — Sửa lỗi hàng đợi phân tích bất đồng bộ không đồng bộ theo `MAX_WORKERS`; thêm cơ chế đồng bộ in-place mức đồng thời của hàng đợi tác vụ (rảnh thì có hiệu lực ngay, bận thì hoãn lại), và xuất rõ `profile/max/effective` trong phản hồi khi lưu cài đặt và log khi chạy, giảm hiểu lầm "tham số không có hiệu lực".
- 🔐 **Đăng xuất lập tức làm mất hiệu lực các phiên hiện có** — `POST /api/v1/auth/logout` giờ sẽ xoay vòng session secret, tránh cookie cũ vẫn tiếp tục truy cập được giao diện được bảo vệ sau khi đăng xuất; các tab cùng trình duyệt và trang đồng thời sẽ bị đăng xuất đồng bộ. Khi bật xác thực, giao diện này cũng không còn thuộc danh sách trắng ẩn danh, yêu cầu chưa đăng nhập sẽ trả về `401`, tránh yêu cầu ẩn danh kích hoạt việc vô hiệu hóa session toàn cục.
- 🧮 **Sửa giới hạn tốc độ gọi nhóm ngành/chip của Tushare và bộ nhớ đệm qua ngày** — Các chuỗi mới thêm `trade_cal`, xếp hạng nhóm ngành, phân bố chip được thống nhất tích hợp `_check_rate_limit()`; bộ nhớ đệm lịch giao dịch chuyển sang làm mới theo ngày tự nhiên, tránh việc dịch vụ chạy qua ngày vẫn dùng phán đoán ngày giao dịch cũ để xác định ngày lấy số liệu.
- 💼 **Chặn bán vượt danh mục và khôi phục giao dịch sai** (#718) — `POST /api/v1/portfolio/trades` giờ sẽ kiểm tra số lượng có thể bán trước khi ghi, bán vượt trả về `409 portfolio_oversell`; trang danh mục thêm khả năng xóa giao dịch / dòng tiền / sự kiện doanh nghiệp, sau khi xóa sẽ đồng bộ làm mất hiệu lực bộ nhớ đệm vị thế và snapshot tương lai, tiện khôi phục trực tiếp từ giao dịch sai.
- 📧 **Mã hóa tên người gửi tiếng Trung trong email** (#708) — Thông báo email giờ sẽ tự động mã hóa RFC 2047 cho `EMAIL_SENDER_NAME` chứa tiếng Trung, và bổ sung dọn dẹp kết nối SMTP ở đường ngoại lệ, sửa lỗi gửi thất bại do `'ascii' codec can't encode characters` dưới GitHub Actions / QQ SMTP.
- 🐛 **Khử trùng lặp và định tuyến nhanh dữ liệu thời gian thực cổ phiếu Hồng Kông cho Agent** — Thống nhất quy tắc chuẩn hóa mã cổ phiếu Hồng Kông như `HK01810` / `1810.HK` / `01810`; dữ liệu thời gian thực cổ phiếu Hồng Kông chuyển sang đi thẳng một lần qua đường `akshare_hk`, tránh kích hoạt lặp lại cùng một giao diện thất bại theo source priority của cổ phiếu A; khi Agent chạy, thêm bộ nhớ đệm ngắt mạch cho các lỗi công cụ có `retriable=false` tường minh, giảm các lệnh gọi thất bại lặp lại trong cùng một lượt phân tích.
- 📰 **Lọc cứng thời hiệu tin tức và chia cửa sổ theo chiến lược** (#697) — Thêm `NEWS_STRATEGY_PROFILE` (`ultra_short/short/medium/long`) và tính cửa sổ hiệu lực thống nhất cùng `NEWS_MAX_AGE_DAYS`; kết quả tìm kiếm sau khi trả về sẽ được lọc cứng theo thời gian đăng (thời gian không rõ thì loại, vượt cửa sổ thì loại, tương lai chỉ dung sai 1 ngày), đồng thời áp cùng ràng buộc cho chuỗi fallback lịch sử, tránh tin cũ lại lọt vào "Động thái mới nhất/Cảnh báo rủi ro".

### Tài liệu

- ☁️ **Thêm hướng dẫn triển khai và truy cập giao diện Web trên máy chủ đám mây** (Fixes #686) — Bổ sung hướng dẫn thực tế từ triển khai trên đám mây tới truy cập từ bên ngoài, hạ thấp rào cản tự host từ xa.
- 🌍 **Bổ sung chỉ mục tài liệu tiếng Anh và tài liệu cộng tác** — Thêm chỉ mục tài liệu tiếng Anh, hướng dẫn đóng góp, tài liệu lệnh Bot, và bổ sung template issue / PR song ngữ Trung-Anh, giúp cộng tác Trung-Anh và người đóng góp bên ngoài dễ hiểu lối vào dự án.
- 🏷️ **README bản địa hóa bổ sung Trendshift badge** — Bổ sung đồng bộ dấu hiệu lối vào năng lực mới trong README đa ngôn ngữ, giảm sự không nhất quán giữa các bề mặt mô tả Trung/Anh.

## [3.7.0] - 2026-03-15

### Tính năng mới

- 💼 **Quản lý danh mục P0 ra mắt đầy đủ tính năng** (#677, tương ứng Issue #627)
  - **Khép kín sổ cái cốt lõi và snapshot**: thêm các mô hình dữ liệu cốt lõi và endpoint API cho tài khoản, giao dịch, dòng tiền mặt, sự kiện doanh nghiệp, bộ nhớ đệm vị thế, snapshot hằng ngày; hỗ trợ phát lại theo hai phương pháp giá vốn FIFO / AVG; thứ tự sự kiện trong cùng ngày cố định là `现金 → 企业行为 → 交易` (tiền mặt → sự kiện doanh nghiệp → giao dịch); việc ghi snapshot vị thế dùng giao dịch nguyên tử.
  - **Nhập CSV của công ty chứng khoán**: hỗ trợ đợt thích ứng đầu tiên cho Hoa Thái / Trung Tín / Chiêu Thương, có tương thích bí danh tên cột; giao diện hai giai đoạn (xem trước phân tích + xác nhận gửi); khử trùng lặp idempotent ưu tiên `trade_uid`, dự phòng bằng hash key-field; giữ nguyên đầy đủ mã cổ phiếu có số 0 ở đầu.
  - **Báo cáo rủi ro danh mục**: rủi ro tập trung (Top Positions + theo thang nhóm ngành của cổ phiếu A), giám sát drawdown lịch sử (hỗ trợ bù các snapshot bị thiếu), cảnh báo sớm khi gần mức cắt lỗ; quy đổi thống nhất đa tiền tệ theo thang CNY; khi lấy tỷ giá thất bại thì quay về tỷ giá thành công gần nhất và đánh dấu stale.
  - **Trang danh mục trên Web** (`/portfolio`): tổng quan danh mục, chi tiết vị thế, biểu đồ tròn mức độ tập trung, tóm tắt rủi ro, chuyển đổi toàn danh mục / từng tài khoản; nhập thủ công giao dịch / dòng tiền / sự kiện doanh nghiệp; lối vào tạo tài khoản nhúng sẵn; khép kín phân tích CSV + gửi và bộ chọn công ty chứng khoán.
  - **Công cụ danh mục cho Agent**: thêm công cụ dữ liệu `get_portfolio_snapshot`, mặc định trả bản tóm tắt gọn, có thể tùy chọn kèm chi tiết vị thế và dữ liệu rủi ro.
  - **API truy vấn sự kiện**: thêm `GET /portfolio/trades`, `GET /portfolio/cash-ledger`, `GET /portfolio/corporate-actions`, hỗ trợ lọc theo ngày và phân trang.
  - **Parser Registry có thể mở rộng**: đăng ký dùng chung ở cấp ứng dụng, hỗ trợ đăng ký công ty chứng khoán mới lúc runtime; thêm giao diện khám phá `GET /portfolio/imports/csv/brokers`.

- 🎨 **Hệ thống thiết kế front-end và thư viện component nguyên tử** (#662)
  - Đưa vào kiến trúc hai chủ đề lũy tiến (design token biến hóa bằng HSL), dọn dẹp Legacy CSS cũ; tái cấu trúc hơn 20 component cốt lõi như Button / Card / Badge / Collapsible / Input / Select; thêm công cụ gộp class `clsx` + `tailwind-merge`; nâng cao khả năng đọc của các trang như lịch sử, cấu hình LLM.

- ⚡ **Hợp đồng bất đồng bộ của API phân tích và tối ưu khởi động** (#656)
  - Chuẩn hóa hợp đồng trả về của yêu cầu bất đồng bộ `POST /api/v1/analysis/analyze`; tối ưu logic hỗ trợ khởi động dịch vụ; sửa vấn đề định nghĩa union kiểu báo cáo ở front-end chưa khớp với phản hồi back-end.

### Sửa lỗi

- 🔔 **Tương thích ngược biến môi trường Discord** (#659): runtime thêm việc đọc fallback `DISCORD_CHANNEL_ID` → `DISCORD_MAIN_CHANNEL_ID`; người dùng có cấu hình cũ không cần sửa đổi vẫn khôi phục được thông báo Discord Bot; toàn bộ tài liệu liên quan và `.env.example` đã được căn chỉnh.
- 🔧 **Nâng cấp GitHub Actions lên Node 24** (#665): nâng cấp tất cả actions chính thức của GitHub lên phiên bản tương thích Node 24, loại bỏ Node.js 20 deprecation warning trong log CI (ảnh hưởng tới cửa sổ nâng cấp bắt buộc ngày 2026-06-02).
- 📅 **Bản địa hóa ngày mặc định ở trang danh mục**: ngày mặc định của biểu mẫu nhập thủ công chuyển sang dùng giờ địa phương (`getFullYear/Month/Date`), sửa lỗi người dùng ở múi giờ UTC-N bị lệch ngày vào buổi tối trong ngày.
- 🔁 **Gia cố logic khử trùng lặp khi nhập CSV**: dedup hash đưa số thứ tự dòng vào làm yếu tố phân biệt, đảm bảo các lệnh khớp tách lô hợp lệ có cùng trường không bị gộp nhầm; đồng thời khi có `trade_uid` cũng lưu bền vững hash, ngăn việc ghi trùng từ các nguồn hỗn hợp.

### Thay đổi

- `POST /api/v1/portfolio/trades` trả về `409` khi `trade_uid` xung đột trong cùng tài khoản.
- Phản hồi rủi ro danh mục thêm trường `sector_concentration` (mở rộng tăng dần), trường `concentration` hiện có giữ nguyên.
- Tài liệu hóa hợp đồng hành vi bất đồng bộ của giao diện `analyze` trong API phân tích; cập nhật union kiểu báo cáo ở front-end.

### Kiểm thử

- Thêm kiểm thử dịch vụ cốt lõi của danh mục (bán một phần theo FIFO / AVG, thứ tự sự kiện cùng ngày, `trade_uid` trùng trả về 409, hợp đồng API snapshot).
- Thêm kiểm thử tính idempotent khi nhập CSV, lệnh khớp tách lô hợp lệ không bị khử trùng nhầm, biên khử trùng lặp, biên ngưỡng rủi ro, hành vi suy giảm (fallback) tỷ giá.
- Thêm kiểm thử gọi công cụ `get_portfolio_snapshot` của Agent.
- Thêm kiểm thử hồi quy hợp đồng bất đồng bộ của API phân tích.

## [3.6.0] - 2026-03-14

### Added
- 📊 **Web UI Design System** — implemented dual-theme architecture and terminal-inspired atomic UI components
- 📊 **UI Components Refactoring** — integrated `clsx` and `tailwind-merge` for robust class composition across Web UI

- 🗑️ **History batch deletion** — Web UI now supports multi-selection and batch deletion of analysis history; added `POST /api/v1/history/batch-delete` endpoint and `ConfirmDialog` component.
- 🔐 **Auth settings API** — new `POST /api/v1/auth/settings` endpoint to enable or disable Web authentication at runtime and set the initial admin password when needed
- Hướng dẫn tích hợp openclaw Skill — Thêm [docs/openclaw-skill-integration.md](openclaw-skill-integration.md), giải thích cách gọi DSA API thông qua openclaw Skill
- ⚙️ **LLM channel protocol/test UX** — `.env` and Web settings now share the same channel shape (`LLM_CHANNELS` + `LLM_<NAME>_PROTOCOL/BASE_URL/API_KEY/MODELS/ENABLED`); settings page adds per-channel connection testing, primary/fallback/vision model selection, and protocol-aware model prefixing
- 🤖 **Agent architecture Phase 0+1** — shared protocols (`AgentContext`, `AgentOpinion`, `StageResult`), extracted `run_agent_loop()` runner, `AGENT_ARCH` switch (`single`/`multi`), config registry entries
- 🔍 **Bot NL routing** — two-layer natural-language routing: cheap regex pre-filter (stock codes + finance keywords) → lightweight LLM intent parsing; controlled by `AGENT_NL_ROUTING=true`; supports multi-stock and strategy extraction
- 💬 **`/ask` multi-stock analysis** — comma or `vs` separated codes (max 5), parallel thread execution with 150s timeout (preserves partial results), Markdown comparison summary table at top
- 📋 **`/history` command** — per-user session isolation via `{platform}_{user_id}:{scope}` format (colon delimiter prevents prefix collision); lists both `/chat` and `/ask` sessions; view detail or clear
- 📊 **`/strategies` command** — lists available strategy YAML files grouped by category (趋势/形态/反转/框架 — xu hướng/mô hình/đảo chiều/khung) with ✅/⬜ activation status
- 🔧 **Backtest summary tools** — `get_strategy_backtest_summary` and `get_stock_backtest_summary` registered as read-only Agent tools
- ⚙️ **Agent auto-detection** — `is_agent_available()` auto-detects from `LITELLM_MODEL`; explicit `AGENT_MODE=true/false` takes full precedence
- 🏗️ **Multi-Agent orchestrator (Phase 2)** — `AgentOrchestrator` with 4 modes (`quick`/`standard`/`full`/`strategy`); drop-in replacement for `AgentExecutor` via `AGENT_ARCH=multi`; `BaseAgent` ABC with tool subset filtering, cached data injection, and structured `AgentOpinion` output
- 🧩 **Specialised agents (Phase 2-4)** — `TechnicalAgent` (8 tools, trend/MA/MACD/volume/pattern analysis), `IntelAgent` (news & sentiment, risk flag propagation), `DecisionAgent` (synthesis into Decision Dashboard JSON), `RiskAgent` (7 risk categories, two-level severity with soft/hard override)
- 📈 **Strategy system (Phase 3)** — `StrategyAgent` (per-strategy evaluation from YAML skills), `StrategyRouter` (rule-based regime detection → strategy selection), `StrategyAggregator` (weighted consensus with backtest performance factor)
- 🔬 **Deep Research agent (Phase 5)** — `ResearchAgent` with 3-phase approach (decompose → research sub-questions → synthesise report); token budget tracking; new `/research` bot command with aliases (`/深研`, `/deepsearch`)
- 🧠 **Memory & calibration (Phase 6)** — `AgentMemory` with prediction accuracy tracking, confidence calibration (activates after minimum sample threshold), strategy auto-weighting based on historical win rate
- 📊 **Portfolio Agent (Phase 7)** — `PortfolioAgent` for multi-stock portfolio analysis (position sizing, sector concentration, correlation risk, cross-market linkage, rebalance suggestions)
- 🔔 **Event-driven alerts (Phase 7)** — `EventMonitor` with `PriceAlert`, `VolumeAlert`, `SentimentAlert` rules; async checking, callback notifications, serializable persistence
- ⚙️ **New config entries** — `AGENT_ORCHESTRATOR_MODE`, `AGENT_RISK_OVERRIDE`, `AGENT_DEEP_RESEARCH_BUDGET`, `AGENT_MEMORY_ENABLED`, `AGENT_STRATEGY_AUTOWEIGHT`, `AGENT_STRATEGY_ROUTING` — all registered in `config.py` + `config_registry.py` (WebUI-configurable)

### Changed
- 🔐 **Auth password state semantics** — stored password existence is now tracked independently from auth enablement; when auth is disabled, `/api/v1/auth/status` returns `passwordSet=false` while preserving the saved password for future re-enable
- 🔐 **Auth settings re-enable hardening** — re-enabling auth with a stored password now requires `currentPassword`, and failed session creation rolls back the auth toggle to avoid lockout
- ♻️ **AgentExecutor refactored** — `_run_loop` delegates to shared `runner.run_agent_loop()`; removed duplicated serialization/parsing/thinking-label code
- ♻️ **Unified agent switch** — Bot, API, and Pipeline all use `config.is_agent_available()` instead of divergent `config.agent_mode` checks
- 📖 **README.md** — expanded Bot commands section (ask/chat/strategies/history), added NL routing note, updated agent mode description
- 📖 **.env.example** — added `AGENT_ARCH` and `AGENT_NL_ROUTING` configuration documentation
- 🔌 **Analysis API async contract** — `POST /api/v1/analysis/analyze` now documents distinct async `202` payloads for single-stock vs batch requests, and `report_type=full` is treated consistently with the existing full-report behavior

### Fixed
- 🐛 **Analysis API blank-code guardrails** — `POST /api/v1/analysis/analyze` now drops whitespace-only entries before batch enqueue and returns `400` when no valid stock code remains
- 🐛 **Bare `/api` SPA fallback** — unknown API paths now return JSON `404` consistently for both `/api/...` and the exact `/api` path
- 🎮 **Discord channel env compatibility** — runtime now accepts legacy `DISCORD_CHANNEL_ID` as a fallback for `DISCORD_MAIN_CHANNEL_ID`, and the docs/examples now use the same variable name as the actual workflow/config implementation
- 🐛 **Session secret rotation on Windows** — use atomic replace so auth toggles invalidate existing sessions even when `.session_secret` already exists
- 🐛 **Auth toggle atomicity** — persist `ADMIN_AUTH_ENABLED` before rotating session secret; on rotation failure, roll back to the previous auth state
- 🔧 **LLM runtime selection guardrails** — ở chế độ YAML, trình chỉnh sửa kênh không còn ghi đè `LITELLM_MODEL` / fallback / Vision; kiểm tra cấu hình hệ thống bổ sung kiểm tra nguồn runtime sau khi tất cả kênh bị vô hiệu hóa, và sửa lỗi các mô hình dùng bí danh giao thức như `vertexai/...` bị thêm tiền tố lặp lại
- 🐛 **Multi-stock `/ask` follow-up regressions** — portfolio overlay now shares the same timeout budget as the per-stock phase and is skipped on timeout instead of blocking the bot reply; `/history` now stores the readable per-stock summary instead of raw dashboard JSON; condensed multi-stock output now renders numeric `sniper_points` values
- 🐛 **Decision dashboard enum compatibility** — multi-agent `DecisionAgent` now keeps `decision_type` within the legacy `buy|hold|sell` contract and normalizes stray `strong_*` outputs before risk override, pipeline conversion, and downstream thống kê/tổng hợp thông báo
- 🛟 **Multi-Agent partial-result fallback** — `IntelAgent` now caches parsed intel for downstream reuse, shared JSON parsing tolerates lightly malformed model output, and the orchestrator preserves/synthesizes a minimal dashboard on timeout or mid-pipeline parse failure instead of always collapsing to `50/观望/未知` (50/quan sát/không rõ)
- 🐛 **Shared LiteLLM routing restored** — bot NL intent parsing and `ResearchAgent` planning/synthesis now reuse the same LiteLLM adapter / Router / fallback / `api_base` injection path as the main Agent flow, so `LLM_CHANNELS` / `LITELLM_CONFIG` / OpenAI-compatible deployments behave consistently
- 🐛 **Bot chat session backward compatibility** — `/chat` now keeps using the legacy `{platform}_{user_id}` session id when old history already exists, and `/history` can still list / view / clear those pre-migration sessions alongside the new `{platform}_{user_id}:chat` format
- 🐛 **EventMonitor unsupported rule rejection** — config validation/runtime loading now reject or skip alert types the monitor cannot actually evaluate yet, so schedule mode no longer silently accepts permanent no-op rules
- 🐛 **Sửa độ ổn định tổng hợp dữ liệu cơ bản P0** (#614) — Sửa hồi quy ngữ nghĩa nhóm ngành của `get_stock_info` (thêm `belong_boards` và giữ bí danh tương thích `boards`), đưa vào kiểu trả về rút gọn cho ngữ cảnh dữ liệu cơ bản để kiểm soát token, thêm cơ chế loại bỏ khi vượt số mục tối đa cho bộ nhớ đệm dữ liệu cơ bản, đồng thời bổ sung tổng hợp trạng thái tổng thể của ETF và lọc các trường nhóm ngành NaN, đảm bảo fail-open và xâm lấn tối thiểu.
- 🔧 **Bổ sung biến môi trường công cụ tìm kiếm cho GitHub Actions** — Workflow thêm ánh xạ biến môi trường `MINIMAX_API_KEYS`, `BRAVE_API_KEYS`, `SEARXNG_BASE_URLS`, giúp người dùng GitHub Actions có thể cấu hình dịch vụ tìm kiếm MiniMax, Brave, SearXNG (trước đó v3.5.0 đã thêm phần triển khai provider nhưng thiếu cấu hình workflow)
- 🤖 **Multi-Agent runtime consistency** — `AGENT_MAX_STEPS` now propagates to each orchestrated sub-agent; added cooperative `AGENT_ORCHESTRATOR_TIMEOUT_S` budget to stop overlong pipelines before they cascade further
- 🔌 **Multi-Agent feature wiring** — `AGENT_RISK_OVERRIDE` now actively downgrades final dashboards on hard risk findings; `AGENT_MEMORY_ENABLED` now injects recent analysis memory + confidence calibration into specialised agents; multi-stock `/ask` now runs `PortfolioAgent` to add portfolio-level allocation and concentration guidance
- 🔔 **EventMonitor runtime wiring** — schedule mode can now load alert rules from `AGENT_EVENT_ALERT_RULES_JSON`, poll them at `AGENT_EVENT_MONITOR_INTERVAL_MINUTES`, and send triggered alerts through the existing notification service
- 🛠️ **Follow-up stability fixes** — multi-stock `/ask` now falls back to usable text output when dashboard JSON parsing fails; EventMonitor skips semantically invalid rules instead of aborting schedule startup; background alert polling now runs independently of the main scheduled analysis loop
- 🧪 **Multi-Agent regression coverage** — added orchestrator execution tests for `run()`, `chat()`, critical-stage failure, graceful degradation, and timeout handling
- 🧹 **PortfolioAgent cleanup** — `post_process()` now reuses shared JSON parsing and removed stale unused imports
- 🚦 **Bot async dispatch** — `CommandDispatcher` now exposes `dispatch_async()`; NL intent parsing and default command execution are offloaded from the event loop, DingTalk stream awaits async handlers directly, and Feishu stream processing is moved off the SDK callback thread
- 🌐 **Async webhook handler** — new `handle_webhook_async()` function in `bot/handler.py` for use from async contexts (e.g. FastAPI); calls `dispatch_async()` directly without thread bridging
- 🧵 **Feishu stream ThreadPoolExecutor** — replaced unbounded per-message `Thread` spawning with a capped `ThreadPoolExecutor(max_workers=8)` to prevent thread explosion under message bursts
- 🔒 **EventMonitor safety** — `_check_volume()` now safely handles `get_daily_data` returning `None` (no tuple-unpacking crash); `on_trigger` callbacks support both sync and async callables via `asyncio.to_thread`/`await`
- 🧹 **ResearchAgent dedup** — `_filtered_registry()` now delegates to `BaseAgent._filtered_registry()` instead of duplicating the filtering logic
- 🧹 **Bot trailing whitespace cleanup** — removed W291/W293 whitespace issues across `bot/handler.py`, `bot/dispatcher.py`, `bot/commands/base.py`, `bot/platforms/feishu_stream.py`, `bot/platforms/dingtalk_stream.py`
- 🐛 **Dispatcher `_parse_intent_via_llm` safety** — replaced fragile `'raw' in dir()` with `'raw' in locals()` for undefined-variable guard in `JSONDecodeError` handler
- 🐛 **Tự động bù cấu trúc chip khi LLM không điền** (#589) — Khi các mô hình như DeepSeek không điền đúng `chip_structure`, hệ thống tự động bù bằng dữ liệu chip đã lấy từ nguồn dữ liệu, đảm bảo hiển thị nhất quán giữa các mô hình; có hiệu lực ở cả phân tích thường và chế độ Agent
- 🐛 **Điểm bắn tỉa (sniper point) trong báo cáo lịch sử hiển thị văn bản gốc** (#452) — Trang chi tiết lịch sử giờ ưu tiên hiển thị chuỗi gốc trong `raw_result.dashboard.battle_plan.sniper_points`, tránh việc cột số của `analysis_history` nén khoảng giá, chữ giải thích hoặc điểm giá phức tạp thành một con số duy nhất; giữ cột số cũ làm phương án quay về
- 🐛 **Session prefix collision** — user ID `123` could see sessions of user `1234` via `startswith`; fixed with colon delimiter in session_id format
- 🐛 **NL pre-filter false positives** — `re.IGNORECASE` caused `[A-Z]{2,5}` to match common English words like "hello"; removed global flag, use inline `(?i:...)` only for English finance keywords
- 🐛 **Dotted ticker in strategy args** — `_get_strategy_args()` didn't recognize `BRK.B` as a stock code, leaving it in strategy text; now accepts `TICKER.CLASS` format
- ⏱️ **Sửa lỗi treo khi gọi efinance lâu** (#660) — Đưa vào lớp bọc `_ef_call_with_timeout()` cho mọi lệnh gọi API efinance (mặc định 30 giây, có thể cấu hình qua `EFINANCE_CALL_TIMEOUT`); dùng `executor.shutdown(wait=False)` để đảm bảo sau khi timeout không còn chặn luồng chính, loại bỏ triệt để vấn đề treo 81 phút
- 🛡️ **Kiểm tra toàn vẹn nội dung an toàn kiểu** (#660) — `check_content_integrity()` giờ coi `operation_advice` / `analysis_summary` có kiểu không phải chuỗi là trường bị thiếu, tránh việc `get_emoji()` ở hạ nguồn bị crash do `dict.strip()`
- 📄 **Tách rời việc lưu báo cáo và thông báo** (#660) — `_save_local_report()` không còn phụ thuộc vào cờ `send_notification` để kích hoạt, ở chế độ `--no-notify` báo cáo cục bộ vẫn được lưu bình thường
- 🔄 **Chuẩn hóa dict operation_advice** (#660) — Pipeline và BacktestEngine giờ ánh xạ `operation_advice` dạng `dict` do LLM trả về thành chuỗi chuẩn thông qua `decision_type` (không phân biệt hoa thường), ngăn crash do định dạng đầu ra của mô hình thay đổi
- 🛡️ **Phòng vệ usage None trong runner.py** (#660) — Khi `response.usage` là `None` sẽ không còn ném `AttributeError`, quay về đếm 0 token
- 📋 **Lỗi im lặng của orchestrator chuyển thành cảnh báo trong log** (#660) — Khi giai đoạn `IntelAgent` / `RiskAgent` thất bại giờ sẽ ghi `WARNING` thay vì bỏ qua im lặng, thuận tiện chẩn đoán

### Notes
- ⚠️ **Multi-worker auth toggles** — runtime auth updates are process-local; multi-worker deployments must restart/roll workers to keep auth state consistent

## [3.5.0] - 2026-03-12

### Added
- 📊 **Web UI full report drawer** (Fixes #214) — history page adds "Full Report" button to display the complete Markdown analysis report in a side drawer; new `GET /api/v1/history/{record_id}/markdown` endpoint
- 📊 **LLM cost tracking** — all LLM calls (analysis, agent, market review) recorded in `llm_usage` table; new `GET /api/v1/usage/summary?period=today|month|all` endpoint returns aggregated token usage by call type and model
- 🔍 **SearXNG search provider** (Fixes #550) — quota-free self-hosted search fallback; priority: Bocha > Tavily > Brave > SerpAPI > MiniMax > SearXNG
- 🔍 **MiniMax web search provider** — `MiniMaxSearchProvider` with circuit breaker (3 failures → 300s cooldown) and dual time-filtering; configured via `MINIMAX_API_KEYS`
- 🤖 **Agent models discovery API** — `GET /api/v1/agent/models` returns available model deployments (primary/fallback/source/api_base) for Web UI model selector
- 🤖 **Agent chat export & send** (#495) — export conversation to .md file; send to configured notification channels; new `POST /api/v1/agent/chat/send`
- 🤖 **Agent background execution** (#495) — analysis continues when switching pages; badge notification on completion; auto-cancel in-progress stream on session switch
- 📝 **Report Engine P0** — Pydantic schema validation for LLM JSON; Jinja2 templates (markdown/wechat/brief) with legacy fallback; content integrity checks with retry; brief mode (`REPORT_TYPE=brief`); history signal comparison
- 📦 **Smart import** — multi-source import from image/CSV/Excel/clipboard; Vision LLM extracts code+name+confidence; name→code resolver (local map + pinyin + AkShare); confidence-tiered confirmation
- ⚙️ **GitHub Actions LiteLLM config** — workflow supports `LITELLM_CONFIG`/`LITELLM_CONFIG_YAML` for flexible AI provider configuration
- ⚙️ **Config engine refactor & system API** (#602) — unified config registry, validation and API exposure
- 📖 **LLM configuration guide** — new `docs/LLM_CONFIG_GUIDE.md` covering 3-tier config, quick start, Vision/Agent/troubleshooting

### Fixed
- 🐛 **analyze_trend always reports No historical data** (#600) — now fetches from DB/DataFetcher instead of broken `get_analysis_context`
- 🐛 **Chip structure fallback when LLM omits it** (#589) — auto-fills from data source chip data for consistent display across models
- 🐛 **History sniper points show raw text** (#452) — prioritizes original strings over compressed numeric values
- 🐛 **GitHub Actions ENABLE_CHIP_DISTRIBUTION configurable** (#617) — no longer hardcoded, supports vars/secrets override
- 🐛 **`.env` save preserves comments and blank lines** — Web settings no longer destroys `.env` formatting
- 🐛 **Agent model discovery fixes** — legacy mode includes LiteLLM-native providers; source detection aligned with runtime; fallback deployments no longer expanded per-key
- 🐛 **Stooq US stock previous close semantics** — no longer misuses open price as previous close
- 🐛 **Stock name prefetch regression** — prioritizes local `STOCK_NAME_MAP` before remote queries
- 🐛 **AkShare limit-up/down calculation** (#555) — fixed market analysis statistics
- 🐛 **AkShare Tencent source field index & ETF quote mapping** (#579)
- 🐛 **Pytdx stock name cache pagination** (#573) — prevents cache overflow
- 🐛 **PushPlus oversized report chunking** (#489) — auto-segments long content
- 🐛 **Agent chat cancel & switch** (#495) — cancel no longer misreports as failure; fast switch no longer overwrites stream state
- 🐛 **MiniMax search status in `/status` command** (#587)
- 🐛 **config_registry duplicate BOCHA_API_KEYS** — removed duplicate dict entry that silently overwrote config

### Changed
- 🔎 **Fetcher failure observability** — logs record start/success/failure with elapsed time, failover transitions; Efinance/Akshare include upstream endpoint and classified failure categories
- ♻️ **Data source resilience & cleanup** (#602) — fallback chain optimization
- ♻️ **Image extract API response extension** — new `items` field (code/name/confidence); `codes` preserved for backward compatibility
- ♻️ **Import parse error messages** — specific failure reasons for Excel/CSV; improved logging with file type and size

### Docs
- 📖 LLM config guide refactored for clarity (#583)
- 📖 `image-extract-prompt.md` with full prompt documentation
- 📖 AkShare fallback cache TTL documentation
## [3.4.10] - 2026-03-07

### Fixed
- 🐛 **EfinanceFetcher ETF OHLCV data** (#541, #527) — switch `_fetch_etf_data` from `ef.fund.get_quote_history` (NAV-only, no OHLCV, no `beg`/`end` params) to `ef.stock.get_quote_history`; ETFs now return proper open/high/low/close/volume/amount instead of zeros; remove obsolete NAV column mappings from `_normalize_data`
- 🐛 **tiktoken 0.12.0 `Unknown encoding cl100k_base`** (#537) — pin `tiktoken>=0.8.0,<0.12.0` in requirements.txt to avoid plugin-registration regression introduced in 0.12.0
- 🐛 **Web UI API error classification** (#540) — frontend no longer treats every HTTP 400 as the same "server/network" failure; now distinguishes Agent disabled / missing params / model-tool incompatibility / upstream LLM errors / local connection failures
- 🐛 **Lỗi nhận diện mã Sở giao dịch Bắc Kinh** (#491, #533) — Mã 6 chữ số bắt đầu bằng 8/4/92 giờ được nhận diện đúng là Sở giao dịch Bắc Kinh; các nguồn dữ liệu như Tushare/Akshare/Yfinance hỗ trợ hậu tố .BJ hoặc tiền tố bj; Baostock/Pytdx chuyển nguồn dữ liệu tường minh đối với mã Sở giao dịch Bắc Kinh; tránh nhận nhầm cổ phiếu B Thượng Hải 900xxx
- 🐛 **Lỗi phân tích điểm bắn tỉa (sniper point)** (#488, #532) — Các trường như giá mua lý tưởng/mua lần hai khi không có chữ 「元」 (đơn vị nhân dân tệ) đã trích nhầm con số chỉ báo kỹ thuật trong ngoặc; nay cắt bỏ phần nội dung sau dấu ngoặc đầu tiên trước rồi mới trích xuất

### Added
- **Markdown-to-image for dashboard report** (#455, #535) — Bản tổng hợp báo cáo ngày của từng cổ phiếu hỗ trợ chuyển markdown thành ảnh để gửi thông báo (Telegram, WeChat, Custom, Email), hành vi nhất quán với tổng kết thị trường
- **markdown-to-file engine** (#455) — Có thể tùy chọn `MD2IMG_ENGINE=markdown-to-file`, hỗ trợ emoji tốt hơn, cần `npm i -g markdown-to-file`
- **PREFETCH_REALTIME_QUOTES** (#455) — Đặt thành `false` để tắt việc lấy trước dữ liệu giá thời gian thực, tránh efinance/akshare_em kéo dữ liệu toàn thị trường
- **Stock name prefetch** (#455) — Lấy trước tên cổ phiếu trước khi phân tích, giảm placeholder 「股票xxxxx」 (cổ phiếu xxxxx) trong báo cáo
- 📊 **Đánh dấu mô hình trong báo cáo phân tích** (#528, #534) — Hiển thị `model_used` (tên đầy đủ của mô hình LLM) trong meta của báo cáo phân tích, cuối báo cáo và nội dung thông báo; khi Agent gọi nhiều lượt sẽ ghi lại và hiển thị mô hình thực tế được dùng ở mỗi lượt (hỗ trợ chuyển đổi fallback)

### Changed
- **Enhanced markdown-to-image failure warning** (#455) — Khi chuyển ảnh thất bại sẽ gợi ý phụ thuộc cụ thể (wkhtmltopdf hoặc m2f)
- **WeChat-only image routing optimization** (#455) — Khi chỉ cấu hình ảnh cho WeChat doanh nghiệp (WeCom), không còn chuyển ảnh dư thừa cho báo cáo đầy đủ, tránh log lỗi gây hiểu lầm
- **Stock name prefetch lightweight mode** (#455) — Giai đoạn lấy trước tên bỏ qua truy vấn realtime quote, giảm chi phí mạng phát sinh

## [3.4.9] - 2026-03-06

### Added
- 🧠 **Structured config validation** — `ConfigIssue` dataclass and `validate_structured()` with severity-aware logging; `CONFIG_VALIDATE_MODE=strict` aborts startup on errors
- 🖼️ **Vision model config** — `VISION_MODEL` and `VISION_PROVIDER_PRIORITY` for image stock extraction; provider fallback (Gemini → Anthropic → OpenAI → DeepSeek) when primary fails
- 🚀 **CLI init wizard** — `python -m dsa init` 3-step interactive bootstrap (model → data source → notification), 9 provider presets, incremental merge by default
- 🔧 **Multi-channel LLM support** with visual channel editor (#494)

### Changed
- ♻️ **Vision extraction** — migrated from gemini-3 hardcode to `litellm.completion()` with configurable model and provider fallback; `OPENAI_VISION_MODEL` deprecated in favor of `VISION_MODEL`
- ♻️ **Market analyzer** — uses `Analyzer.generate_text()` for LLM calls; fixes bypass and Anthropic `AttributeError` when using non-Router path
- ♻️ **Config validation refinements** — test_env output format syncs with `validate_structured` (severity-aware ✓/✗/⚠/·); Vision key warning when `VISION_MODEL` set but no provider API key; market_analyzer test covers `generate_market_review` fallback when `generate_text` returns None
- ⚙️ **Auto-tag workflow defaults to NO tag** — only tags when commit message explicitly contains `#patch`, `#minor`, or `#major`
- ♻️ **Formatter and notification refactor** (#516)

### Fixed
- 🐛 **STOCK_LIST not refreshed on scheduled runs** — `.env` or WebUI changes to `STOCK_LIST` now hot-reload before each scheduled analysis (#529)
- 🐛 **WebUI fails to load with MIME type error** — SPA fallback route now resolves correct `Content-Type` for JS/CSS files (#520)
- 🐛 **AstrBot sender docstring misplaced** — `import time` placed before docstring in `_send_astrbot`, causing it to become dead code
- 🐛 **Telegram Markdown link escaping** — `_convert_to_telegram_markdown` escaped `[]()` characters, breaking all Markdown links in reports
- 🐛 **Duplicate `discord_bot_status` field** in Config dataclass — second declaration silently shadowed the first
- 🧹 **Unused imports** — removed `shutil`/`subprocess` from `main.py`
- 🔧 **Config validation and Vision key check** (#525)

### Docs
- 📝 Clarified GitHub Actions non-trading-day manual run controls (`TRADING_DAY_CHECK_ENABLED` + `force_run`) for Issue #461 / PR #466

## [3.4.8] - 2026-03-02

### Fixed
- 🐛 **Desktop exe crashes on startup with `FileNotFoundError`** — PyInstaller build was missing litellm's JSON data files (e.g. `model_prices_and_context_window_backup.json`). Added `--collect-data litellm` to both Windows and macOS build scripts so the files are correctly bundled in the executable.

### CI
- 🔧 Cache Electron binaries on macOS CI runners to prevent intermittent EOF download failures when fetching `electron-vX.Y.Z-darwin-*.zip` from GitHub CDN
- 🔧 Fix macOS DMG `hdiutil Resource busy` error during desktop packaging

### Docs
- 📝 Clarify non-trading-day manual run controls for GitHub Actions (`TRADING_DAY_CHECK_ENABLED` + `force_run`) (#474)

## [3.4.7] - 2026-02-28

### Added
- 🧠 **CN/US Market Strategy Blueprint System** (#395) — market review prompt injects region-specific strategy blueprints with position sizing and risk trigger recommendations

### Fixed
- 🐛 **`TRADING_DAY_CHECK_ENABLED` env var and `--force-run` for GitHub Actions** (#466)
- 🐛 **Agent pipeline preserved resolved stock names** (#464) — placeholder names no longer leak into reports
- 🐛 **Code cleanup** (#462, Fixes #422)
- 🐛 **WebUI auto-build on startup** (#460)
- 🐛 **ARCH_ARGS unbound variable** (#458)
- 🐛 **Time zone inconsistency & right panel flash** (#439)

### Docs
- 📝 Clarify potential ambiguities in code (#343)
- 📝 ENABLE_EASTMONEY_PATCH guidance for Issue #453 (#456)

## [3.4.0] - 2026-02-27

### Added
- 📡 **LiteLLM Direct Integration + Multi API Key Support** (#454, Fixes #421 #428)
  - Removed native SDKs (google-generativeai, google-genai, anthropic); unified through `litellm>=1.80.10`
  - New config: `LITELLM_MODEL`, `LITELLM_FALLBACK_MODELS`, `GEMINI_API_KEYS`, `ANTHROPIC_API_KEYS`, `OPENAI_API_KEYS`
  - Multi-key auto-builds LiteLLM Router (simple-shuffle) with 429 cooldown
  - **Breaking**: `.env` `GEMINI_MODEL` (no prefix) only for fallback; explicit config must include provider prefix

### Changed
- ♻️ **Notification Refactoring** (#435) — extracted 10 sender classes into `src/notification_sender/`

### Fixed
- 🐛 LLM NoneType crash, history API 422, sniper points extraction
- 🐛 Auto-build frontend on WebUI startup — `WEBUI_AUTO_BUILD` env var (default `true`)
- 🐛 Docker explicit project name (#448)
- 🐛 Bocha search SSL retry (#445, #446) — transient errors retry up to 3 times
- 🐛 Gemini google-genai SDK migration (Fixes #440, #444)
- 🐛 Mobile home page scrolling (Fixes #419, #433)
- 🐛 History list scroll reset (#431)
- 🐛 Settings save button false positive (fixes #417, #430)

## [3.3.22] - 2026-02-26

### Added
- 💬 **Chat History Persistence** (Fixes #400, #414) — `/chat` page survives refresh, sidebar session list
- 🎨 Project VI Assets — logo icon set, PSD, vector, banner (#425)
- 🚀 Desktop CI Auto-Release (#426) — Windows + macOS parallel builds

### Fixed
- 🐛 Agent Reasoning 400 & LiteLLM Proxy (fixes #409, #427)
- 🐛 Discord chunked sending (#413) — `DISCORD_MAX_WORDS` config
- 🐛 yfinance shared DataFrame (#412)
- 🐛 sniper_points parsing (#408)
- 🐛 Agent framework category missing (#406)
- 🐛 Date inconsistency & query id (fixes #322, #363)

## [3.3.12] - 2026-02-24

### Added
- 📈 **Intraday Realtime Technical Indicators** (Issue #234, #397) — MA calculated from realtime price, config: `ENABLE_REALTIME_TECHNICAL_INDICATORS`
- 🤖 **Agent Strategy Chat** (#367) — full ReAct pipeline, 11 YAML strategies, SSE streaming, multi-turn chat
- 📢 PushPlus Group Push — `PUSHPLUS_TOPIC` (#402)
- 📅 Trading Day Check (Issue #373, #375) — `TRADING_DAY_CHECK_ENABLED`, `--force-run`

### Fixed
- 🐛 DeepSeek reasoning mode (Issue #379, #386)
- 🐛 Agent news intel persistence (Fixes #396, #405)
- 🐛 Bare except clauses replaced with `except Exception` (#398)
- 🐛 UUID fallback for HTTP non-secure context (fixes #377, #381)
- 🐛 Docker DNS resolution (Fixes #372, #374)
- 🐛 Agent session/strategy bugs — multiple follow-up fixes for #367
- 🐛 yfinance parallel download data filtering

### Changed
- Market review strategy consistency — unified cn/us template
- Agent test assertions updated (`6 -> 11`)


## [3.2.11] - 2026-02-23

### Sửa lỗi (#patch)
- 🐛 **StockTrendAnalyzer chưa bao giờ được thực thi** (Issue #357)
  - Nguyên nhân gốc: `get_analysis_context` chỉ trả về dữ liệu 2 ngày và không có `raw_data`, trong pipeline `raw_data in context` luôn là False
  - Cách sửa: Step 3 gọi trực tiếp `get_data_range` để lấy dữ liệu lịch sử 90 ngày lịch (khoảng 60 ngày giao dịch) dùng cho phân tích xu hướng
  - Cải thiện: khi phân tích xu hướng thất bại, dùng `logger.warning(..., exc_info=True)` để ghi lại đầy đủ traceback

## [3.2.10] - 2026-02-22

### Bổ sung
- ⚙️ Hỗ trợ mục cấu hình `RUN_IMMEDIATELY`, khi đặt thành `true` thì sau khi tác vụ hẹn giờ được kích hoạt sẽ chạy ngay một lượt phân tích, không cần chờ tới mốc hẹn giờ đầu tiên

### Sửa lỗi
- 🐛 Sửa lỗi căn giữa trang Web UI
- 🐛 Sửa lỗi Settings trả về lỗi 500

## [3.2.9] - 2026-02-22

### Sửa lỗi
- 🐛 **Phân tích ETF chỉ tập trung vào diễn biến chỉ số** (Issue #274)
  - ETF cổ phiếu Mỹ/cổ phiếu Hồng Kông (như VOO, QQQ) và ETF cổ phiếu A không còn đưa rủi ro ở cấp công ty quản lý quỹ (kiện tụng, danh tiếng, v.v.) vào phân tích
  - Chiều tìm kiếm: các truy vấn risk_check, earnings, industry chuyên dụng cho ETF/chỉ số, tránh trúng tin tức về công ty quản lý quỹ
  - Gợi ý AI: ràng buộc phân tích cho tài sản dạng chỉ số, `risk_alerts` không được xuất hiện rủi ro kinh doanh của công ty quản lý quỹ

## [3.2.8] - 2026-02-21

### Sửa lỗi
- 🐛 **Thống nhất chữ hoa/thường mã cổ phiếu giữa BOT và WEB UI** (Issue #355)
  - Mã cổ phiếu khi kích hoạt phân tích từ BOT `/analyze` và WEB UI được thống nhất thành chữ hoa (ví dụ `aapl` → `AAPL`)
  - Thêm `canonical_stock_code()`, chuẩn hóa tại các điểm vào BOT, API, Config, CLI, task_queue
  - Logic khử trùng lặp của lịch sử và tác vụ có thể nhận diện đúng cùng một cổ phiếu (chữ hoa/thường không còn ảnh hưởng)

## [3.2.7] - 2026-02-20

### Bổ sung
- 🔐 **Xác thực mật khẩu trang Web** (Issue #320, #349)
  - Hỗ trợ `ADMIN_AUTH_ENABLED=true` để bật bảo vệ đăng nhập Web
  - Lần truy cập đầu tiên đặt mật khẩu ban đầu trên trang web; hỗ trợ đặt lại qua 「系统设置 > 修改密码」 (Cài đặt hệ thống > Đổi mật khẩu) và CLI `python -m src.auth reset_password`

## [3.2.6] - 2026-02-20
### ⚠️ Thay đổi phá vỡ tương thích (Breaking Changes)

- **Thay đổi API lịch sử (Issue #322)**
  - Thay đổi route: `GET /api/v1/history/{query_id}` → `GET /api/v1/history/{record_id}`
  - Thay đổi tham số: `query_id` (chuỗi) → `record_id` (số nguyên)
  - Thay đổi giao diện tin tức: `GET /api/v1/history/{query_id}/news` → `GET /api/v1/history/{record_id}/news`
  - Lý do: `query_id` có thể bị trùng khi phân tích hàng loạt, không thể định danh duy nhất một bản ghi lịch sử. Chuyển sang dùng khóa chính cơ sở dữ liệu `id` để đảm bảo tính duy nhất
  - Phạm vi ảnh hưởng: mọi client dùng API chi tiết lịch sử phiên bản cũ cần cập nhật đồng bộ

### Sửa lỗi
- Sửa mâu thuẫn chỉ báo kỹ thuật của cổ phiếu Mỹ (như ADBE): dữ liệu điều chỉnh (phục quyền) cổ phiếu Mỹ của akshare bất thường, thống nhất nguồn dữ liệu lịch sử cổ phiếu Mỹ là YFinance (Issue #311)
- 🐛 **Vấn đề truy vấn và hiển thị lịch sử (Issue #322)**
  - Sửa vấn đề ngày không nhất quán trong truy vấn danh sách lịch sử: dùng ngày mai làm endDate, đảm bảo bao gồm dữ liệu trọn ngày hôm nay
  - Sửa vấn đề chọn báo cáo trên UI máy chủ: nguyên nhân là nhiều bản ghi dùng chung một `query_id`, dẫn tới luôn hiển thị bản ghi đầu tiên. Nay chuyển sang dùng `analysis_history.id` làm định danh duy nhất
  - Chi tiết lịch sử, giao diện tin tức và component front-end đã thích ứng toàn diện với `record_id`
  - Thêm cơ chế polling nền (mỗi 30s) và làm mới im lặng danh sách lịch sử khi trạng thái hiển thị của trang thay đổi, đảm bảo sau khi phân tích khởi chạy từ CLI hoàn tất thì front-end đồng bộ kịp thời, dùng chế độ `silent` để tránh kích hoạt trạng thái loading
- 🐛 **Dữ liệu thời gian thực và dữ liệu ngày của chỉ số cổ phiếu Mỹ** (Issue #273)
  - Sửa lỗi các chỉ số cổ phiếu Mỹ như SPX, DJI, IXIC, NDX, VIX, RUT không lấy được dữ liệu thời gian thực
  - Thêm module `us_index_mapping`, ánh xạ đầu vào của người dùng (như SPX) thành ký hiệu Yahoo Finance (như ^GSPC)
  - Dữ liệu ngày của chỉ số cổ phiếu Mỹ và cổ phiếu Mỹ được định tuyến thẳng tới YfinanceFetcher, tránh duyệt qua các nguồn dữ liệu không hỗ trợ
  - Loại bỏ logic nhận diện cổ phiếu Mỹ trùng lặp, thống nhất dùng hàm `is_us_stock_code()`

### Tối ưu
- 🎨 **Tối ưu căn chỉnh bố cục giữa thanh nhập liệu trang chủ và Market Sentiment**
  - Mép trái ô nhập mã cổ phiếu căn trái với khung glass-card của lịch sử
  - Mép phải nút phân tích căn phải với khung ngoài của Market Sentiment
  - Thẻ Market Sentiment kéo dãn xuống lấp đầy ô lưới, loại bỏ khoảng trống với STRATEGY POINTS
  - Trên màn hình hẹp thanh nhập liệu lấp đầy chiều rộng, căn chỉnh responsive giữ nhất quán

## [3.2.5] - 2026-02-19

### Bổ sung
- 🌍 **Tổng kết thị trường có thể chọn khu vực** (Issue #299)
  - Hỗ trợ biến môi trường `MARKET_REVIEW_REGION`: `cn` (cổ phiếu A), `us` (cổ phiếu Mỹ), `both` (cả hai)
  - Chế độ us dùng các chỉ số như SPX/Nasdaq/Dow Jones/VIX; chế độ both có thể tổng kết đồng thời cổ phiếu A và cổ phiếu Mỹ
  - Mặc định `cn`, giữ tương thích ngược

## [3.2.4] - 2026-02-18

### Sửa lỗi
- 🐛 **Thống nhất nguồn dữ liệu cổ phiếu Mỹ là YFinance** (Issue #311)
  - Dữ liệu điều chỉnh (phục quyền) cổ phiếu Mỹ của akshare bất thường, thống nhất nguồn dữ liệu lịch sử cổ phiếu Mỹ là YFinance
  - Sửa vấn đề mâu thuẫn chỉ báo kỹ thuật của các cổ phiếu Mỹ như ADBE

## [3.2.3] - 2026-02-18

### Sửa lỗi
- 🐛 **Thiếu dữ liệu thời gian thực của S&P 500** (Issue #273)
  - Sửa lỗi các chỉ số cổ phiếu Mỹ như SPX, DJI, IXIC, NDX, VIX, RUT không lấy được dữ liệu thời gian thực
  - Thêm module `us_index_mapping`, ánh xạ đầu vào của người dùng (như SPX) thành ký hiệu Yahoo Finance (như `^GSPC`)
  - Dữ liệu ngày của chỉ số cổ phiếu Mỹ và cổ phiếu Mỹ được định tuyến thẳng tới YfinanceFetcher, tránh duyệt qua các nguồn dữ liệu không hỗ trợ

## [3.2.2] - 2026-02-16

### Bổ sung
- 📊 **Hỗ trợ chỉ số PE** (Issue #296)
  - AI System Prompt bổ sung việc chú ý tới định giá PE
- 📰 **Sàng lọc theo thời hiệu tin tức** (Issue #296)
  - `NEWS_MAX_AGE_DAYS`: thời hiệu tối đa của tin tức (ngày), mặc định 3, tránh dùng thông tin lỗi thời
- 📈 **Nới lỏng tỷ lệ độ lệch (bias) cho cổ phiếu xu hướng mạnh** (Issue #296)
  - `BIAS_THRESHOLD`: ngưỡng tỷ lệ độ lệch (%), mặc định 5.0, có thể cấu hình
  - Cổ phiếu xu hướng mạnh (đường MA xếp tăng và cường độ xu hướng ≥70) tự động nới tỷ lệ độ lệch lên 1.5 lần

## [3.2.1] - 2026-02-16

### Bổ sung
- 🔧 **Công tắc cấu hình cho bản vá giao diện Eastmoney**
  - Hỗ trợ biến môi trường `EFINANCE_PATCH_ENABLED` để bật/tắt bản vá giao diện Eastmoney (mặc định `true`)
  - Khi bản vá không khả dụng có thể hạ cấp (fallback) bằng cách tắt đi, tránh ảnh hưởng luồng chính

## [3.2.0] - 2026-02-15

### Bổ sung
- 🔒 **Thống nhất cổng kiểm soát CI (P0)**
  - Thêm `scripts/ci_gate.sh` làm điểm vào duy nhất của cổng kiểm soát back-end
  - CI chính chuyển sang ba giai đoạn `backend-gate`, `docker-build`, `web-gate`
  - CI chuyển sang kích hoạt cho mọi PR, tránh Required Checks bị kẹt merge do thiếu khi lọc theo đường dẫn
  - `web-gate` hỗ trợ kích hoạt theo nhu cầu khi đường dẫn front-end thay đổi
  - Thêm workflow `network-smoke` để đảm nhận hồi quy các tình huống mạng không chặn
- 📦 **Hội tụ chuỗi phát hành (P0)**
  - `docker-publish` điều chỉnh thành kích hoạt chính bằng tag, và thêm kiểm tra cổng kiểm soát trước khi phát hành
  - Phát hành thủ công thêm đầu vào `release_tag` và kiểm tra chặt semver/changelog
  - Thêm Docker smoke trước khi phát hành (import các module then chốt)
- 📝 **Nâng cấp template PR (P0)**
  - Thêm các mục bắt buộc như bối cảnh, phạm vi, lệnh kiểm chứng và kết quả, phương án rollback, liên kết Issue
- 🤖 **Tăng cường độ phủ review AI (P0)**
  - `pr-review` đưa `.github/workflows/**` vào phạm vi
  - Thêm công tắc `AI_REVIEW_STRICT`, có thể tùy chọn nâng lỗi review AI thành chặn

## [3.1.13] - 2026-02-15

### Bổ sung
- 📊 **Chỉ tóm tắt kết quả phân tích** (Issue #262)
  - Hỗ trợ biến môi trường `REPORT_SUMMARY_ONLY`, khi đặt thành `true` chỉ gửi thông báo bản tổng hợp, không kèm chi tiết từng cổ phiếu
  - Mặc định `false`, phù hợp để xem nhanh khi có nhiều cổ phiếu

## [3.1.12] - 2026-02-15

### Bổ sung
- 📧 **Gộp thông báo từng cổ phiếu và tổng kết thị trường** (Issue #190)
  - Hỗ trợ biến môi trường `MERGE_EMAIL_NOTIFICATION`, khi đặt thành `true` sẽ gộp phân tích từng cổ phiếu và tổng kết thị trường thành một lần thông báo
  - Mặc định `false`, giảm số lượng email, hạ rủi ro bị nhận diện là thư rác

## [3.1.11] - 2026-02-15

### Bổ sung
- 🤖 **Hỗ trợ Anthropic Claude API** (Issue #257)
  - Hỗ trợ `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `ANTHROPIC_TEMPERATURE`, `ANTHROPIC_MAX_TOKENS`
  - Thứ tự ưu tiên phân tích AI: Gemini > Anthropic > OpenAI
- 📷 **Nhận diện mã cổ phiếu từ hình ảnh** (Issue #257)
  - Tải lên ảnh chụp màn hình danh sách cổ phiếu theo dõi, tự động trích xuất mã cổ phiếu qua Vision LLM
  - API: `POST /api/v1/stocks/extract-from-image`; hỗ trợ JPEG/PNG/WebP/GIF, tối đa 5MB
  - Hỗ trợ `OPENAI_VISION_MODEL` để cấu hình riêng mô hình nhận diện hình ảnh
- ⚙️ **Cấu hình thủ công nguồn dữ liệu Tongdaxin** (Issue #257)
  - Hỗ trợ `PYTDX_HOST`, `PYTDX_PORT` hoặc `PYTDX_SERVERS` để cấu hình máy chủ Tongdaxin tự dựng

## [3.1.10] - 2026-02-15

### Bổ sung
- ⚙️ **Cấu hình chạy ngay** (Issue #332)
  - Hỗ trợ biến môi trường `RUN_IMMEDIATELY`, khi `true` thì sau khi tác vụ hẹn giờ khởi động sẽ chạy ngay một lần
- 🐛 Sửa lỗi build Docker

## [3.1.9] - 2026-02-14

### Bổ sung
- 🔌 **Cơ chế vá giao diện Eastmoney**
  - Thêm `patch/eastmoney_patch.py` để khắc phục thay đổi giao diện upstream của efinance
  - Không ảnh hưởng tới hoạt động bình thường của các nguồn dữ liệu khác

## [3.1.8] - 2026-02-14

### Bổ sung
- 🔐 **Công tắc kiểm tra chứng chỉ Webhook** (Issue #265)
  - Hỗ trợ biến môi trường `WEBHOOK_VERIFY_SSL`, có thể tắt kiểm tra chứng chỉ HTTPS để hỗ trợ chứng chỉ tự ký
  - Mặc định vẫn kiểm tra; tắt đi sẽ có rủi ro MITM, chỉ khuyến nghị dùng trong mạng nội bộ đáng tin cậy

## [3.1.7] - 2026-02-14

### Sửa lỗi
- 🐛 Sửa lỗi import gói (package import error)

## [3.1.6] - 2026-02-13

### Sửa lỗi
- 🐛 Sửa vấn đề `query_id` không nhất quán trong `news_intel`

## [3.1.5] - 2026-02-13

### Bổ sung
- 📷 **Thông báo chuyển Markdown thành ảnh** (Issue #289)
  - Hỗ trợ cấu hình `MARKDOWN_TO_IMAGE_CHANNELS`, gửi báo cáo dạng ảnh tới Telegram, WeChat doanh nghiệp (WeCom), Webhook tùy chỉnh (Discord), email
  - Email dùng tệp đính kèm nội tuyến, tăng khả năng tương thích với các client không hỗ trợ HTML
  - Cần cài đặt `wkhtmltopdf` và `imgkit`

## [3.1.4] - 2026-02-12

### Bổ sung
- 📧 **Gửi nhóm cổ phiếu tới các hộp thư khác nhau** (Issue #268)
  - Hỗ trợ cấu hình `STOCK_GROUP_N` + `EMAIL_GROUP_N`, báo cáo của từng nhóm cổ phiếu được gửi tới hộp thư tương ứng
  - Tổng kết thị trường được gửi tới tất cả hộp thư đã cấu hình

## [3.1.3] - 2026-02-12

### Sửa lỗi
- 🐛 Sửa lỗi khi chạy trong Docker, sửa cấu hình qua trang báo lỗi `[Errno 16] Device or resource busy`

## [3.1.2] - 2026-02-11

### Sửa lỗi
- 🐛 Sửa vấn đề nhất quán của Docker, khắc phục các bug then chốt trong xử lý theo lô và thông báo

## [3.1.1] - 2026-02-11

### Thay đổi
- ♻️ `API_HOST` → `WEBUI_HOST`: thống nhất mục cấu hình Docker Compose

## [3.1.0] - 2026-02-11

### Bổ sung
- 📊 **Tăng cường hỗ trợ ETF và chuẩn hóa mã**
  - Thống nhất logic xử lý mã ETF giữa các nguồn dữ liệu
  - Thêm `canonical_stock_code()` để thống nhất định dạng mã, đảm bảo định tuyến nguồn dữ liệu chính xác

## [3.0.5] - 2026-02-08

### Sửa lỗi
- 🐛 Sửa vấn đề emoji tín hiệu không khớp với khuyến nghị (khuyến nghị kết hợp như "卖出/观望" (bán/quan sát) chưa được ánh xạ đúng)
- 🐛 Sửa vấn đề escape markdown của tên cổ phiếu `*ST` trong WeChat/Dashboard
- 🐛 Sửa lỗi TypeError của tổng kết thị trường khi `idx.amount` là None
- 🐛 Sửa vấn đề API phân tích trả về `report=None` và kiểu ReportStrategy không nhất quán
- 🐛 Sửa lỗi kiểu trả về của Tushare (dict → UnifiedRealtimeQuote) và hướng trỏ của endpoint API

### Bổ sung
- 📊 Báo cáo tổng kết thị trường được chèn dữ liệu có cấu trúc (thống kê tăng/giảm, bảng chỉ số, xếp hạng nhóm ngành)
- 🔍 Bộ nhớ đệm TTL cho kết quả tìm kiếm (giới hạn 500 mục, loại bỏ theo FIFO)
- 🔧 Khi có Tushare Token sẽ tự động chèn độ ưu tiên cho dữ liệu giá thời gian thực
- 📰 Độ dài cắt ngắn của tóm tắt tin tức 50→200 ký tự

### Tối ưu
- ⚡ Giới hạn yêu cầu bổ sung trường dữ liệu giá tối đa 1 lần, giảm các yêu cầu vô ích

## [3.0.4] - 2026-02-07

### Bổ sung
- 📈 **Engine backtest** (PR #269)
  - Thêm hệ thống backtest dựa trên các bản ghi phân tích lịch sử, hỗ trợ đánh giá các chỉ số như tỷ suất lợi nhuận, tỷ lệ thắng, drawdown tối đa
  - WebUI tích hợp hiển thị kết quả backtest

## [3.0.3] - 2026-02-07

### Sửa lỗi
- 🐛 Sửa lỗi phân tích dữ liệu điểm bắn tỉa (sniper point) (PR #271)

## [3.0.2] - 2026-02-06

### Bổ sung
- ✉️ Có thể cấu hình tên người gửi email (PR #272)
- 🌐 Cổ phiếu nước ngoài hỗ trợ tìm kiếm bằng từ khóa tiếng Anh

## [3.0.1] - 2026-02-06

### Sửa lỗi
- 🐛 Sửa các vấn đề lấy dữ liệu thời gian thực ETF, fallback dữ liệu thị trường, chia khối tin nhắn WeChat doanh nghiệp (WeCom)
- 🔧 Đơn giản hóa quy trình CI

## [3.0.0] - 2026-02-06

### Loại bỏ
- 🗑️ **Loại bỏ WebUI phiên bản cũ**
  - Xóa WebUI phiên bản cũ dựa trên `http.server.ThreadingHTTPServer` (gói `web/`)
  - Chức năng của WebUI phiên bản cũ đã được thay thế hoàn toàn bởi FastAPI (`api/`) + front-end React
  - Tham số dòng lệnh `--webui` / `--webui-only` được đánh dấu là deprecated, tự động chuyển hướng sang `--serve` / `--serve-only`
  - Các biến môi trường `WEBUI_ENABLED` / `WEBUI_HOST` / `WEBUI_PORT` giữ tương thích, tự động chuyển tiếp tới dịch vụ FastAPI
  - `webui.py` được giữ lại làm điểm vào tương thích, khi khởi động sẽ gọi trực tiếp back-end FastAPI
  - Loại bỏ định nghĩa dịch vụ `webui` trong Docker Compose, thống nhất dùng dịch vụ `server`

### Thay đổi
- ♻️ **Tái cấu trúc tầng dịch vụ**
  - Di chuyển dịch vụ tác vụ bất đồng bộ trong `web/services.py` sang `src/services/task_service.py`
  - Lệnh phân tích của Bot (`bot/commands/analyze.py`) chuyển sang dùng `src.services.task_service`
  - Biến môi trường Docker `WEBUI_HOST`/`WEBUI_PORT` đổi tên thành `API_HOST`/`API_PORT` (tên cũ vẫn tương thích)

## [2.3.0] - 2026-02-01

### Bổ sung
- 🇺🇸 **Tăng cường hỗ trợ cổ phiếu Mỹ** (Issue #153)
  - Triển khai lấy dữ liệu lịch sử cổ phiếu Mỹ dựa trên Akshare (`ak.stock_us_daily()`)
  - Triển khai lấy dữ liệu giá thời gian thực cổ phiếu Mỹ dựa trên Yfinance (chiến lược ưu tiên)
  - Thêm việc lọc mã cổ phiếu Mỹ và hạ cấp (fallback) nhanh đối với các nguồn dữ liệu không hỗ trợ (Tushare/Baostock/Pytdx/Efinance)

### Sửa lỗi
- 🐛 Sửa lỗi các mã cổ phiếu Mỹ như AMD bị nhận nhầm là cổ phiếu A (Issue #153)

## [2.2.5] - 2026-02-01

### Bổ sung
- 🤖 **Thông báo tin nhắn AstrBot** (PR #217)
  - Thêm kênh thông báo AstrBot, hỗ trợ gửi tới QQ và WeChat
  - Hỗ trợ xác thực chữ ký HMAC SHA256, đảm bảo an toàn liên lạc
  - Cấu hình qua `ASTRBOT_URL` và `ASTRBOT_TOKEN`

## [2.2.4] - 2026-02-01

### Bổ sung
- ⚙️ **Độ ưu tiên nguồn dữ liệu có thể cấu hình** (PR #215)
  - Hỗ trợ điều chỉnh động độ ưu tiên nguồn dữ liệu qua biến môi trường (như `YFINANCE_PRIORITY=0`)
  - Không cần sửa code vẫn có thể ưu tiên dùng một nguồn dữ liệu cụ thể (như Yahoo Finance)

## [2.2.3] - 2026-01-31

### Sửa lỗi
- 📦 Cập nhật requirements.txt, thêm phụ thuộc `lxml_html_clean` để giải quyết vấn đề tương thích

## [2.2.2] - 2026-01-31

### Sửa lỗi
- 🐛 Sửa vấn đề phân biệt chữ hoa/thường trong cấu hình proxy (fixes #211)

## [2.2.1] - 2026-01-31

### Sửa lỗi
- 🐛 **Sửa tương thích YFinance** (PR #210, fixes #209)
  - Sửa lỗi phân tích dữ liệu do yfinance phiên bản mới trả về tên cột MultiIndex

## [2.2.0] - 2026-01-31

### Bổ sung
- 🔄 **Tăng cường chiến lược fallback đa nguồn**
  - Triển khai cơ chế fallback lấy dữ liệu vững chắc hơn (feat: multi-source fallback strategy)
  - Tối ưu logic tự động chuyển đổi khi nguồn dữ liệu gặp sự cố

### Sửa lỗi
- 🐛 Sửa lỗi sau khi analyzer chạy thì không thể điều chỉnh các cổ phiếu được theo dõi bằng cách sửa nội dung stock_list trong tệp .env

## [2.1.14] - 2026-01-31

### Tài liệu
- 📝 Cập nhật README và tối ưu quy tắc auto-tag

## [2.1.13] - 2026-01-31

### Sửa lỗi
- 🐛 **Độ ưu tiên Tushare và dữ liệu giá thời gian thực** (Fixed #185)
  - Sửa vấn đề thiết lập độ ưu tiên của nguồn dữ liệu Tushare
  - Sửa chức năng lấy dữ liệu giá thời gian thực của Tushare

## [2.1.12] - 2026-01-30

### Sửa lỗi
- 🌐 Sửa vấn đề phân biệt chữ hoa/thường của cấu hình proxy trong một số trường hợp
- 🌐 Sửa logic tắt proxy ở môi trường cục bộ

## [2.1.11] - 2026-01-30

### Tối ưu
- 🚀 **Tối ưu luồng tin nhắn Feishu** (PR #192)
  - Tối ưu xử lý loại tin nhắn ở chế độ Stream của Feishu
  - Đổi chế độ tin nhắn Stream mặc định thành tắt, tránh báo lỗi khi chạy do cấu hình sai

## [2.1.10] - 2026-01-30

### Hợp nhất
- 📦 Hợp nhất đóng góp từ PR #154

## [2.1.9] - 2026-01-30

### Bổ sung
- 💬 **Hỗ trợ tin nhắn văn bản WeChat** (PR #137)
  - Thêm hỗ trợ loại tin nhắn văn bản thuần cho thông báo WeChat
  - Thêm mục cấu hình `WECHAT_MSG_TYPE`

## [2.1.8] - 2026-01-30

### Sửa lỗi
- 🐛 Sửa lỗi hiển thị sai nhà cung cấp API trong log (PR #197)

## [2.1.7] - 2026-01-30

### Sửa lỗi
- 🌐 Tắt thiết lập proxy ở môi trường cục bộ, tránh sự cố kết nối mạng

## [2.1.6] - 2026-01-29

### Bổ sung
- 📡 **Nguồn dữ liệu Pytdx (Priority 2)**
  - Thêm nguồn dữ liệu Tongdaxin, miễn phí, không cần đăng ký
  - Tự động chuyển đổi giữa nhiều máy chủ
  - Hỗ trợ dữ liệu giá thời gian thực và dữ liệu lịch sử
- 🏷️ **Phân giải tên cổ phiếu đa nguồn**
  - DataFetcherManager thêm phương thức `get_stock_name()`
  - Thêm truy vấn hàng loạt `batch_get_stock_names()`
  - Tự động fallback giữa nhiều nguồn dữ liệu
  - Tushare và Baostock thêm phương thức lấy tên/danh sách cổ phiếu
- 🔍 **Tăng cường fallback tìm kiếm**
  - Thêm `search_stock_price_fallback()` dùng khi tất cả nguồn dữ liệu đều thất bại
  - Thêm chiều tìm kiếm: phân tích thị trường, phân tích ngành
  - Số lần tìm kiếm tối đa tăng từ 3 lên 5
  - Cải thiện định dạng kết quả tìm kiếm (4 kết quả mỗi chiều)

### Cải tiến
- Cập nhật template truy vấn tìm kiếm để nâng cao độ liên quan
- Tăng cường cấu trúc đầu ra của `format_intel_report()`

## [2.1.5] - 2026-01-29

### Bổ sung
- 📡 Thêm nguồn dữ liệu Pytdx và chức năng phân giải tên cổ phiếu đa nguồn

## [2.1.4] - 2026-01-29

### Tài liệu
- 📝 Cập nhật thông tin nhà tài trợ

## [2.1.3] - 2026-01-28

### Tài liệu
- 📝 Tái cấu trúc bố cục README
- 🌐 Thêm bản dịch tiếng Trung phồn thể (README_CHT.md)

### Sửa lỗi
- 🐛 Sửa lỗi WebUI không nhập được mã cổ phiếu Mỹ
  - Logic ô nhập đổi thành chuyển tất cả chữ cái sang chữ hoa
  - Hỗ trợ nhập `.` (như `BRK.B`)

## [2.1.2] - 2026-01-27

### Sửa lỗi
- 🐛 Sửa lỗi thông báo phân tích từng cổ phiếu thất bại và vấn đề đường dẫn báo cáo (fixes #166)
- 🐛 Sửa lỗi từ CR, đảm bảo cấu hình số byte tối đa của tin nhắn WeChat có hiệu lực

## [2.1.1] - 2026-01-26

### Bổ sung
- 🔧 Thêm workflow auto-tag cho GitHub Actions
- 📡 Thêm nguồn dữ liệu dự phòng yfinance và cảnh báo thiếu dữ liệu

### Sửa lỗi
- 🐳 Sửa đường dẫn docker-compose và lệnh trong tài liệu
- 🐳 Dockerfile bổ sung copy thư mục src (fixes #145)

## [2.1.0] - 2026-01-25

### Bổ sung
- 🇺🇸 **Hỗ trợ phân tích cổ phiếu Mỹ**
  - Hỗ trợ nhập trực tiếp mã cổ phiếu Mỹ (như `AAPL`, `TSLA`)
  - Dùng YFinance làm nguồn dữ liệu cổ phiếu Mỹ
- 📈 **Chỉ báo kỹ thuật MACD và RSI**
  - MACD: xác nhận xu hướng, tín hiệu giao cắt vàng/giao cắt tử thần (giao cắt vàng trên trục 0 ⭐, giao cắt vàng ✅, giao cắt tử thần ❌)
  - RSI: phán đoán quá mua/quá bán (quá bán ⭐, mạnh ✅, quá mua ⚠️)
  - Tín hiệu chỉ báo được đưa vào hệ thống chấm điểm tổng hợp
- 🎮 **Hỗ trợ thông báo Discord** (PR #124, #125, #144)
  - Hỗ trợ hai cách Discord Webhook và Bot API
  - Cấu hình qua `DISCORD_WEBHOOK_URL` hoặc `DISCORD_BOT_TOKEN` + `DISCORD_MAIN_CHANNEL_ID`
- 🤖 **Tương tác lệnh với bot**
  - Bot DingTalk hỗ trợ lệnh `/分析 股票代码` (/phân tích mã cổ phiếu) để kích hoạt phân tích
  - Hỗ trợ chế độ kết nối dài Stream
- 🌡️ **Tham số nhiệt độ AI có thể cấu hình** (PR #142)
  - Hỗ trợ tùy chỉnh tham số nhiệt độ của mô hình AI
- 🐳 **Hỗ trợ triển khai Zeabur**
  - Thêm workflow triển khai image Zeabur
  - Hỗ trợ hai tag commit hash và latest

### Tái cấu trúc
- 🏗️ **Tối ưu cấu trúc dự án**
  - Code cốt lõi chuyển vào thư mục `src/`, thư mục gốc gọn gàng hơn
  - Tài liệu chuyển vào thư mục `docs/`
  - Cấu hình Docker chuyển vào thư mục `docker/`
  - Sửa tất cả đường dẫn import, giữ tương thích ngược
- 🔄 **Nâng cấp kiến trúc nguồn dữ liệu**
  - Thêm cơ chế ngắt mạch (circuit breaker) cho nguồn dữ liệu, một nguồn thất bại liên tiếp sẽ tự động chuyển đổi
  - Tối ưu bộ nhớ đệm dữ liệu giá thời gian thực, lấy trước theo lô để giảm lệnh gọi API
  - Phân luồng proxy mạng thông minh, giao diện trong nước tự động kết nối trực tiếp
- 🤖 Bot Discord được tái cấu trúc theo kiến trúc adapter nền tảng

### Sửa lỗi
- 🌐 **Tăng cường độ ổn định mạng**
  - Tự động phát hiện cấu hình proxy, bắt buộc kết nối trực tiếp với giao diện dữ liệu giá trong nước
  - Sửa lỗi `ProtocolError` thỉnh thoảng xảy ra ở EfinanceFetcher
  - Thêm cơ chế bắt và thử lại đối với lỗi mạng tầng dưới
- 📧 **Tối ưu hiển thị email**
  - Sửa lỗi bảng trong email không được hiển thị (#134)
  - Tối ưu dàn trang email, gọn gàng và đẹp hơn
- 📢 **Sửa thông báo WeChat doanh nghiệp (WeCom)**
  - Sửa lỗi thông báo tổng kết thị trường không đầy đủ
  - Tăng cường logic chia tách tin nhắn, hỗ trợ nhiều định dạng tiêu đề hơn
  - Thêm khoảng nghỉ giữa các lần gửi theo lô, tránh mất tin do giới hạn tốc độ
- 👷 **Sửa CI/CD**
  - Sửa lỗi tham chiếu đường dẫn trong GitHub Actions

## [2.0.0] - 2026-01-24

### Bổ sung
- 🇺🇸 **Hỗ trợ phân tích cổ phiếu Mỹ**
  - Hỗ trợ nhập trực tiếp mã cổ phiếu Mỹ (như `AAPL`, `TSLA`)
  - Dùng YFinance làm nguồn dữ liệu cổ phiếu Mỹ
- 🤖 **Tương tác lệnh với bot** (PR #113)
  - Bot DingTalk hỗ trợ lệnh `/分析 股票代码` (/phân tích mã cổ phiếu) để kích hoạt phân tích
  - Hỗ trợ chế độ kết nối dài Stream
  - Hỗ trợ chọn báo cáo rút gọn hoặc báo cáo đầy đủ
- 🎮 **Hỗ trợ thông báo Discord** (PR #124)
  - Hỗ trợ thông báo qua Discord Webhook
  - Thêm biến môi trường Discord vào workflow

### Sửa lỗi
- 🐳 Sửa lỗi WebUI bind 0.0.0.0 trong Docker (fixed #118)
- 🔔 Sửa vấn đề thông báo qua kết nối dài của Feishu
- 🐛 Sửa lỗi `analysis_delay` chưa được định nghĩa
- 🔧 Khi khởi động, config.py phát hiện kênh thông báo, sửa vấn đề đã cấu hình kênh tùy chỉnh nhưng vẫn báo chưa cấu hình

### Cải tiến
- 🔧 Tối ưu logic phán đoán độ ưu tiên Tushare, nâng cao tính đóng gói
- 🔧 Sửa vấn đề Tushare sau khi được nâng độ ưu tiên vẫn xếp sau Efinance
- ⚙️ Tự động nâng độ ưu tiên nguồn dữ liệu Tushare khi cấu hình TUSHARE_TOKEN
- ⚙️ Triển khai 4 issue phản hồi từ người dùng (#112, #128, #38, #119)

## [1.6.0] - 2026-01-19

### Bổ sung
- 🖥️ Giao diện quản lý WebUI và hỗ trợ API (PR #72)
  - Kiến trúc Web hoàn toàn mới: thiết kế phân tầng (Server/Router/Handler/Service)
  - API cốt lõi: hỗ trợ `/analysis` (kích hoạt phân tích), `/tasks` (truy vấn tiến độ), `/health` (kiểm tra sức khỏe)
  - Giao diện tương tác: hỗ trợ nhập mã trực tiếp trên trang và kích hoạt phân tích, hiển thị tiến độ theo thời gian thực
  - Chế độ chạy: thêm chế độ `--webui-only`, chỉ khởi động dịch vụ Web
  - Giải quyết nhu cầu cốt lõi của [#70](https://github.com/ZhuLinsen/daily_stock_analysis/issues/70) (cung cấp giao diện kích hoạt phân tích)
- ⚙️ Tăng cường tính linh hoạt cấu hình GitHub Actions ([#79](https://github.com/ZhuLinsen/daily_stock_analysis/issues/79))
  - Hỗ trợ đọc cấu hình không nhạy cảm từ Repository Variables (như STOCK_LIST, GEMINI_MODEL)
  - Giữ tương thích ngược với Secrets

### Sửa lỗi
- 🐛 Sửa vấn đề báo cáo bị cắt cụt trên WeChat doanh nghiệp (WeCom)/Feishu ([#73](https://github.com/ZhuLinsen/daily_stock_analysis/issues/73))
  - Loại bỏ logic cắt cứng theo độ dài không cần thiết trong notification.py
  - Dựa vào cơ chế tự động chia mảnh ở tầng dưới để xử lý tin nhắn dài
- 🐛 Sửa lỗi thiếu biến môi trường trong GitHub Workflow ([#80](https://github.com/ZhuLinsen/daily_stock_analysis/issues/80))
  - Sửa vấn đề `CUSTOM_WEBHOOK_BEARER_TOKEN` không được truyền đúng tới Runner

## [1.5.0] - 2026-01-17

### Bổ sung
- 📲 Chế độ thông báo từng cổ phiếu ([#55](https://github.com/ZhuLinsen/daily_stock_analysis/issues/55))
  - Phân tích xong mỗi cổ phiếu sẽ thông báo ngay, không cần chờ phân tích xong toàn bộ
  - Tham số dòng lệnh: `--single-notify`
  - Biến môi trường: `SINGLE_STOCK_NOTIFY=true`
- 🔐 Xác thực Bearer Token cho Webhook tùy chỉnh ([#51](https://github.com/ZhuLinsen/daily_stock_analysis/issues/51))
  - Hỗ trợ các endpoint Webhook yêu cầu xác thực Token
  - Biến môi trường: `CUSTOM_WEBHOOK_BEARER_TOKEN`

## [1.4.0] - 2026-01-17

### Bổ sung
- 📱 Hỗ trợ thông báo Pushover (PR #26)
  - Hỗ trợ thông báo đa nền tảng iOS/Android
  - Cấu hình qua `PUSHOVER_USER_KEY` và `PUSHOVER_API_TOKEN`
- 🔍 Tích hợp API tìm kiếm Bocha (PR #27)
  - Tối ưu tìm kiếm tiếng Trung, hỗ trợ tóm tắt AI
  - Cấu hình qua `BOCHA_API_KEYS`
- 📊 Hỗ trợ nguồn dữ liệu Efinance (PR #59)
  - Thêm efinance làm một lựa chọn nguồn dữ liệu
- 🇭🇰 Hỗ trợ cổ phiếu Hồng Kông (PR #17)
  - Hỗ trợ mã 5 chữ số hoặc tiền tố HK (như `hk00700`, `hk1810`)

### Sửa lỗi
- 🔧 Tối ưu hiển thị Markdown trên Feishu (PR #34)
  - Dùng thẻ tương tác và bộ định dạng để sửa vấn đề hiển thị
- ♻️ Tải lại nóng danh sách cổ phiếu (sửa từ PR #42)
  - Tự động tải lại cấu hình `STOCK_LIST` trước khi phân tích
- 🐛 Xử lý giới hạn 20KB của DingTalk Webhook
  - Tin nhắn dài tự động được chia khối để gửi, tránh bị cắt cụt
- 🔄 Tăng cường cơ chế thử lại cho AkShare API
  - Thêm bộ nhớ đệm lỗi, tránh gọi lặp lại các giao diện đã thất bại

### Cải tiến
- 📝 Tinh gọn và tối ưu README
  - Cấu hình nâng cao chuyển sang `docs/full-guide.md`


## [1.3.0] - 2026-01-12

### Bổ sung
- 🔗 Hỗ trợ Webhook tùy chỉnh
  - Hỗ trợ bất kỳ endpoint Webhook nào nhận POST JSON
  - Tự động nhận diện định dạng của các dịch vụ phổ biến như DingTalk, Discord, Slack, Bark
  - Hỗ trợ cấu hình nhiều Webhook (phân tách bằng dấu phẩy)
  - Cấu hình qua biến môi trường `CUSTOM_WEBHOOK_URLS`

### Sửa lỗi
- 📝 Gửi tin nhắn dài theo lô trên WeChat doanh nghiệp (WeCom)
  - Giải quyết lỗi thông báo thất bại do nội dung vượt giới hạn 4096 ký tự khi có quá nhiều cổ phiếu theo dõi
  - Chia tách thông minh theo khối phân tích của từng cổ phiếu, mỗi lô thêm đánh dấu phân trang (như 1/3, 2/3)
  - Khoảng cách giữa các lô là 1 giây, tránh kích hoạt giới hạn tần suất

## [1.2.0] - 2026-01-11

### Bổ sung
- 📢 Hỗ trợ thông báo đa kênh
  - Webhook WeChat doanh nghiệp (WeCom)
  - Webhook Feishu (mới)
  - Email SMTP (mới)
  - Tự động nhận diện loại kênh, cấu hình đơn giản hơn

### Cải tiến
- Thống nhất dùng cấu hình `NOTIFICATION_URL`, tương thích với `WECHAT_WEBHOOK_URL` cũ
- Email hỗ trợ hiển thị Markdown chuyển sang HTML

## [1.1.0] - 2026-01-11

### Bổ sung
- 🤖 Hỗ trợ API tương thích OpenAI
  - Hỗ trợ DeepSeek, Tongyi Qianwen (Qwen), Moonshot, Zhipu GLM, v.v.
  - Chọn một trong hai định dạng Gemini và OpenAI
  - Cơ chế tự động suy giảm (fallback) và thử lại

## [1.0.0] - 2026-01-10

### Bổ sung
- 🎯 Phân tích bảng điều khiển quyết định AI
  - Kết luận cốt lõi trong một câu
  - Điểm giá mua/cắt lỗ/mục tiêu chính xác
  - Danh sách kiểm tra (✅⚠️❌)
  - Khuyến nghị theo vị thế (người chưa có vị thế vs người đang nắm giữ)
- 📊 Chức năng tổng kết thị trường
  - Dữ liệu giá các chỉ số chính
  - Thống kê tăng/giảm
  - Bảng xếp hạng tăng/giảm nhóm ngành
  - AI sinh báo cáo tổng kết
- 🔍 Hỗ trợ nhiều nguồn dữ liệu
  - AkShare (nguồn dữ liệu chính, miễn phí)
  - Tushare Pro
  - Baostock
  - YFinance
- 📰 Dịch vụ tìm kiếm tin tức
  - Tavily API
  - SerpAPI
- 💬 Thông báo qua bot WeChat doanh nghiệp (WeCom)
- ⏰ Lập lịch tác vụ hẹn giờ
- 🐳 Hỗ trợ triển khai Docker
- 🚀 Triển khai miễn phí bằng GitHub Actions

### Đặc tính kỹ thuật
- Mô hình Gemini AI (gemini-3-flash-preview)
- Tự động thử lại khi bị giới hạn 429 + chuyển đổi mô hình
- Độ trễ giữa các yêu cầu để tránh bị chặn
- Cân bằng tải nhiều API Key
- Lưu trữ dữ liệu cục bộ bằng SQLite

---

[Unreleased]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.32.0...HEAD
[3.32.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.31.0...v3.32.0
[3.31.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.30.0...v3.31.0
[3.30.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.29.0...v3.30.0
[3.29.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.28.0...v3.29.0
[3.28.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.27.0...v3.28.0
[3.27.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.26.1...v3.27.0
[3.26.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.25.0...v3.26.1
[3.25.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.24.1...v3.25.0
[3.24.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.24.0...v3.24.1
[3.24.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.23.0...v3.24.0
[3.23.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.22.0...v3.23.0
[3.22.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.21.1...v3.22.0
[3.21.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.21.0...v3.21.1
[3.21.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.20.0...v3.21.0
[3.20.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.19.0...v3.20.0
[3.19.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.18.0...v3.19.0
[3.18.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.17.1...v3.18.0
[3.17.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.17.0...v3.17.1
[3.17.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.16.0...v3.17.0
[3.16.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.15.0...v3.16.0
[3.15.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.14.2...v3.15.0
[3.14.2]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.14.1...v3.14.2
[3.14.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.14.0...v3.14.1
[3.14.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.13.0...v3.14.0
[3.13.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.12.0...v3.13.0
[3.12.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.11.0...v3.12.0
[3.11.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.10.1...v3.11.0
[3.10.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.10.0...v3.10.1
[3.10.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.9.0...v3.10.0
[3.9.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.8.0...v3.9.0
[3.8.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.7.0...v3.8.0
[3.7.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.6.0...v3.7.0
[3.6.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.5.0...v3.6.0
[3.5.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.10...v3.5.0
[3.4.10]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.9...v3.4.10
[3.4.9]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.8...v3.4.9
[3.4.8]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.7...v3.4.8
[3.4.7]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.4.0...v3.4.7
[3.4.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.3.22...v3.4.0
[3.3.22]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.3.12...v3.3.22
[3.3.12]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.2.11...v3.3.12
[3.2.11]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v3.2.10...v3.2.11
[2.3.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.5...v2.3.0
[2.2.5]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.4...v2.2.5
[2.2.4]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.3...v2.2.4
[2.2.3]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.2...v2.2.3
[2.2.2]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.1...v2.2.2
[2.2.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.2.0...v2.2.1
[2.2.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.14...v2.2.0
[2.1.14]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.13...v2.1.14
[2.1.13]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.12...v2.1.13
[2.1.12]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.11...v2.1.12
[2.1.11]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.10...v2.1.11
[2.1.10]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.9...v2.1.10
[2.1.9]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.8...v2.1.9
[2.1.8]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.7...v2.1.8
[2.1.7]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.6...v2.1.7
[2.1.6]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.5...v2.1.6
[2.1.5]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.4...v2.1.5
[2.1.4]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.3...v2.1.4
[2.1.3]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.2...v2.1.3
[2.1.2]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.1...v2.1.2
[2.1.1]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.1.0...v2.1.1
[2.1.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.6.0...v2.0.0
[1.6.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.4.0...v1.5.0
[1.4.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/ZhuLinsen/daily_stock_analysis/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ZhuLinsen/daily_stock_analysis/releases/tag/v1.0.0
