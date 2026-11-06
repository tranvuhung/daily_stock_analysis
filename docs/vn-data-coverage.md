# Độ phủ dữ liệu cổ phiếu Việt Nam

Tài liệu này tổng hợp ba điều:

1. Dữ liệu nào hệ thống **đã có đủ** cho phân tích.
2. Dữ liệu nào **còn thiếu**.
3. Hiện đang **gọi những API nào**.

Bảng đối chiếu dùng khung 13 API của kế hoạch Data Service nội bộ (đánh số API 1 → API 13). Trong lúc chưa có Data Service:

- **FiinTrade** là nguồn thay thế tạm thời cho giá, định giá, sự kiện và dữ liệu thị trường, và đứng trước VCI/SSI.
- **Vietcap IQ (VCI)** cung cấp báo cáo tài chính (API 8).
- **FireAnt** (tuỳ chọn, mặc định tắt, `FIREANT_ENABLED=true`) là nguồn dự phòng: nến ngày, dòng tiền theo phiên, định giá, sự kiện và BCTC (mục 1.6).

Cách bật/tắt từng nguồn, thứ tự fallback và cách xử lý lỗi xem [Độ ổn định nguồn dữ liệu](data-source-stability.md). Mã, sàn và chỉ số xem [Phạm vi thị trường](market-support.md).

> Cập nhật theo code ngày 2026-11-05.

## 1. Các API đang gọi

Mục 1.1 → 1.4 là FiinTrade, mục 1.5 là Vietcap IQ (báo cáo tài chính), mục 1.6 là FireAnt.

Toàn bộ request FiinTrade nằm trong `data_provider/fiintrade_fetcher.py` và đi qua một hàm `_get_json`. Không module nào khác gọi thẳng FiinTrade.

Điều kiện gọi:

- **Bật/tắt:** chỉ gọi khi đã đặt `FIINTRADE_ORIGIN` và `FIINTRADE_ENABLED` khác `false`. Thiếu header `Origin` hợp lệ thì server trả `403`.
- **Mã gửi đi:** các API theo từng mã nhận `organCode`, không nhận ticker. Repo tự quy đổi ticker sang `organCode` qua API #1.

### 1.1. Máy chủ danh mục: `FIINTRADE_CORE_BASE_URL` (mặc định `https://wlgw-core.fiintrade.vn`)

| # | Endpoint | Hàm trong repo | Mục đích |
|---|---|---|---|
| 1 | `GET /Master/GetListOrganization?language=vi` | `_load_organizations` → `_resolve_code`, `get_icb_code` | Đổi ticker sang `organCode`; lấy `icbCode` để phân ngành danh mục đầu tư (ICB cấp 2). Cache 24 giờ; tải lỗi thì tạm gửi ticker và thử lại sau 5 phút |

### 1.2. Máy chủ dữ liệu từng mã: `FIINTRADE_BASE_URL` (mặc định `https://wlgw-technical.fiintrade.vn`)

| # | Endpoint | Hàm trong repo | Mục đích |
|---|---|---|---|
| 2 | `GET /TradingView/GetStockChartData` (`Code`, `Type`, `Frequency`, `From`, `To`) | `_fetch_raw_data` | Nến ngày cổ phiếu, ETF và chỉ số (giá đã điều chỉnh), priority -1 |
| 3 | `GET /PriceDepth/GetPriceDepth?Code=` | `get_realtime_quote` | Giá trong phiên, 10 bước giá, khối ngoại, room, thoả thuận, định giá (`extraInfo`) |
| 4 | `GET /TradingView/GetStockEvents?OrganCode=&From=&To=` | `get_corporate_events` | Cổ tức, phát hành, giao dịch nội bộ, ngày công bố KQKD. Cache 6 giờ |

### 1.3. Máy chủ thị trường: `FIINTRADE_MARKET_BASE_URL` (mặc định `https://wlgw-market.fiintrade.vn`)

| # | Endpoint | Hàm trong repo | Mục đích |
|---|---|---|---|
| 5 | `GET /MarketInDepth/GetLatestIndices` | `get_main_indices`, `get_region_market_stats` | 4 chỉ số chính và độ rộng cộng 3 sàn. Cache 30 giây |
| 6 | `GET /MoneyFlow/GetForeign?ComGroupCode=` | `get_market_money_flow` (`VNINDEX`), `get_stock_money_flow` (`organCode`) | Khối ngoại theo kỳ (hôm nay / 1 tuần / 1 tháng / YTD), cho HOSE và cho từng mã |
| 7 | `GET /MoneyFlow/GetProprietaryV2?ComGroupCode=` | Như #6 | Tự doanh theo kỳ, cho HOSE và cho từng mã |
| 8 | `GET /MoneyFlow/GetContribution?ComGroupCode=VNINDEX&Type=Total` | `get_market_drivers` → `_load_index_contribution` | Top mã kéo/đè VN-Index trong 1 / 5 / 20 phiên |
| 9 | `GET /TopMover/GetTopBreakout?ComGroupCode=All&TimeRange=OneWeek&Rate=OnePointFive` | `get_market_drivers` → `_load_volume_breakouts` | Mã đột biến khối lượng trên cả 3 sàn |
| 10 | `GET /MarketInDepth/GetIndexSeries?ComGroupCode=VNINDEX&TimeRange=OneDay` | `get_market_drivers` → `_load_index_intraday` | Diễn biến VN-Index theo phút trong phiên |

Số lần gọi trong mỗi lượt chạy:

- **Phân tích một mã:** #2, #3, #4; agent gọi thêm #6 và #7 theo mã; gọi #1 khi danh mục hết cache. Báo cáo tài chính gọi thêm #11 → #14 của Vietcap IQ (mục 1.5) khi cache 6 giờ đã hết.
- **Điểm lại thị trường:** #5 → #10.

### 1.4. Đã khảo sát nhưng không gọi

| Endpoint | Lý do |
|---|---|
| `GET /PriceData/GetLatestPrice` | Với cổ phiếu là tập con của PriceDepth; với chỉ số đã có GetLatestIndices |
| `GetAllIcbIndustry` | Cần để có đủ ICB L1–L4, chưa tích hợp |

### 1.5. Các API Vietcap IQ đang gọi (báo cáo tài chính)

Request nằm trong `data_provider/vci_fetcher.py` (`VciFetcher.get_financial_report` → `_iq_get`), dùng chung session và nhịp gọi tối thiểu (`VCI_MIN_INTERVAL`) với phần nến ngày của VCI.

Điều kiện gọi:

- **Bật/tắt:** mặc định bật; `VCI_FINANCIALS_ENABLED=false` để tắt hẳn. Đổi máy chủ bằng `VCI_IQ_BASE_URL` (mặc định `https://iq.vietcap.com.vn`).
- **Mã gửi đi:** ticker (ví dụ `FPT`). Chỉ số và ETF không có BCTC nên trả `None` (chỉ số thì không gọi mạng).
- **Cache:** 6 giờ mỗi mã, vì số liệu chỉ đổi theo quý. Lỗi được cache 5 phút để một lượt chạy không gọi lại liên tục.

| # | Endpoint | Mục đích |
|---|---|---|
| 11 | `GET /api/iq-insight-service/v1/company/{symbol}/financial-statement?section=INCOME_STATEMENT` | Kết quả kinh doanh: doanh thu, lợi nhuận gộp, LNTT, LNST, LNST cổ đông mẹ, EPS cơ bản |
| 12 | `GET …/financial-statement?section=BALANCE_SHEET` | Cân đối kế toán: tổng tài sản, nợ phải trả, vốn chủ sở hữu |
| 13 | `GET …/financial-statement?section=CASH_FLOW` | Lưu chuyển tiền tệ: HĐKD, đầu tư, tài chính |
| 14 | `GET …/company/{symbol}/statistics-financial` | Chỉ số TTM: ROE, ROA; với ngân hàng thêm NIM, NPL, CASA, LDR, CIR, bao phủ nợ xấu |

Ba báo cáo trả `quarters` (từ Q1/2018) và `years` (từ 2018); mỗi kỳ có `publicDate`. Repo giữ 8 quý và 5 năm gần nhất.

**Mẫu biểu theo loại doanh nghiệp.** Mẫu được nhận diện qua mã có số liệu. Lợi nhuận, EPS, tổng tài sản / nợ / VCSH và dòng tiền dùng chung mã cho mọi mẫu; chỉ "doanh thu" khác:

| Mẫu | Nhận diện | Doanh thu dùng | Cột cuối bảng "Tóm tắt tài chính" |
|---|---|---|---|
| Doanh nghiệp thường | Mặc định | `isa3` Doanh thu thuần | Biên lợi nhuận gộp |
| Chứng khoán | Có mã `iss*` | `isa3` Doanh thu thuần | Biên lợi nhuận gộp |
| Ngân hàng | Có `isb27` (thu nhập lãi thuần) hoặc `isb38` | `isb38` Tổng thu nhập hoạt động | NIM, kèm dòng "Chỉ số ngân hàng (TTM)": NPL, CASA, LDR, CIR, bao phủ nợ xấu |
| Bảo hiểm | Có mã `isi*` | `isi64` Doanh thu thuần từ hoạt động kinh doanh bảo hiểm | Biên lợi nhuận ròng |

Bảng "Tóm tắt tài chính" của báo cáo đổi nhãn cột doanh thu theo mẫu (ngân hàng: "Tổng thu nhập hoạt động" / "Thu nhập HĐ so cùng kỳ"; bảo hiểm: "Doanh thu thuần KD bảo hiểm"). Thiếu biên gộp thì dùng biên ròng.

Mã dùng chung: `isa16` LNTT, `isa20` LNST, `isa22` LNST cổ đông mẹ, `isa23` EPS cơ bản, `bsa53` tổng tài sản, `bsa54` nợ phải trả, `bsa78` VCSH, `cfa18` / `cfa26` / `cfa34` lưu chuyển tiền thuần HĐKD / đầu tư / tài chính. Đối chiếu số FPT năm 2024 với VCI, SSI và FiinX: trùng 100%.

Kết quả đi vào `fundamental_context`:

- `earnings.data.financial_report`: kỳ mới nhất. Giữ các trường cũ `report_date`, `revenue`, `net_profit_parent`, `operating_cash_flow`, `roe`, `currency`; thêm `period`, `public_date`, `gross_profit`, `net_profit`, `basic_eps`, `total_assets`, `total_liabilities`, `equity`, `roa`, `template`, `bank_ratios`, cùng `financial_reports` (4 quý gần nhất) và `annual_reports` (3 năm gần nhất).
- `growth.data`: `revenue_yoy`, `net_profit_yoy` (LNST cổ đông mẹ), `gross_margin`, `net_margin`, `roe`, `liabilities_to_equity`. Kỳ quý so cùng quý năm trước (`yoy_basis`). Tỷ lệ tính theo đơn vị %.

Endpoint `…/financial-statement/metrics` (tên tiếng Việt / tiếng Anh của từng mã khoản mục) chỉ dùng khi khảo sát để chọn mã, repo không gọi lúc chạy.

### 1.6. Các API FireAnt (tuỳ chọn, mặc định tắt)

Request nằm trong `data_provider/fireant_fetcher.py` và đi qua một hàm `_get_json` (chỉ GET). Chi tiết token, đơn vị và lỗi dữ liệu đã biết xem [Độ ổn định nguồn dữ liệu](data-source-stability.md#fireant-tuỳ-chọn-mặc-định-tắt).

Điều kiện gọi:

- **Bật/tắt:** chỉ gọi khi `FIREANT_ENABLED=true`. Đổi máy chủ bằng `FIREANT_BASE_URL` / `FIREANT_WEB_URL`.
- **Xác thực:** token khách nhúng trong bundle JS của web FireAnt, tự lấy và làm mới; ghi đè bằng `FIREANT_TOKEN`. Không phải API key được cấp.
- **Mã gửi đi:** ticker (FPT, TCB, ACV, E1VFVN30); chỉ số `VNINDEX`, `VN30`, `HNXIndex`, `HNX30`, `UPINDEX` (không có VN100).

| # | Endpoint | Hàm trong repo | Mục đích | Khi nào gọi |
|---|---|---|---|---|
| 15 | `GET /symbols/{s}/historical-quotes` | `_fetch_raw_data`, `get_stock_money_flow_daily` | Nến ngày (giá chưa điều chỉnh + `adjRatio`, GT thật); khối ngoại, tự doanh, cung cầu, room theo phiên | Nến ngày khi FiinTrade/VCI/SSI/vnstock lỗi; dòng tiền mỗi lần agent hỏi (cache 5 phút) |
| 16 | `GET /symbols/{s}/fundamental` | `get_valuation` | P/E, EPS, vốn hoá, beta, số CP, CP tự do chuyển nhượng, sở hữu nước ngoài | Snapshot thiếu P/E, P/B hoặc vốn hoá |
| 17 | `GET /symbols/{s}/financial-indicators` | `get_valuation` | P/B, ROE | Cùng lúc với #16 |
| 18 | `GET /symbols/{s}/financial-data?type=Q|Y&count=` | `get_financial_report` | BCTC quý/năm (~200–450 chỉ tiêu); CAR ngân hàng | Vietcap IQ tắt/lỗi/không có số, hoặc ngân hàng thiếu CAR ở kỳ mới nhất |
| 19 | `GET /events/search?symbol=&type=0` | `get_corporate_events` | Cổ tức tiền, cổ tức cổ phiếu, phát hành thêm (cả sự kiện tương lai đã công bố) | Không có FiinTrade, hoặc FiinTrade lỗi/rỗng |
| 20 | `GET /symbols/{s}/holder-transactions` | `get_corporate_events` | Giao dịch nội bộ / cổ đông lớn | Cùng lúc với #19 (không gọi cho ETF) |

Cache: BCTC, sự kiện, định giá 6 giờ/mã; lỗi cache 5 phút.

### 1.7. Các nguồn khác vẫn được gọi

| Nguồn | Vai trò |
|---|---|
| VCI (Vietcap) | Fallback cho nến ngày, chỉ số và giá; nguồn của `scripts/generate_vn_index.py` (danh mục mã cho Web); báo cáo tài chính qua Vietcap IQ (mục 1.5) |
| SSI iBoard | Fallback cho giá realtime (snapshot toàn sàn) và độ rộng thị trường |
| TVSI MQTT | Tick realtime; được dùng trước nếu tick còn mới |
| vnstock, Yahoo | Fallback tuỳ chọn cho nến ngày |

## 2. Mức đáp ứng theo từng nhóm dữ liệu

Ký hiệu: 🟢 đủ dùng · 🟡 một phần · 🔴 chưa có.

| API | Mức | Đã có | Còn thiếu |
|---|---|---|---|
| 1. Danh mục mã | 🟡 | Mã, tên tiếng Việt / tên ngắn, sàn, loại (DN/OTHER), `icbCode` (đã quy về ICB cấp 2) | `name_en`, số CP niêm yết / lưu hành, `free_float_ratio`, `foreign_room_max`, `listing_date`, `status`, mã đã huỷ niêm yết, ICB đủ L1–L4. Danh mục Web vẫn lấy từ VCI |
| 2. Lịch giao dịch | 🔴 | Chỉ biết nghỉ thứ 7 và CN | Ngày lễ và Tết (hiện bị coi là ngày giao dịch), giờ các phiên, nghỉ đột xuất |
| 3. Nến ngày | 🟢 | Ngày, OHLC, volume; giá đã điều chỉnh, close trùng VCI 100%; đủ 3 sàn, ETF và chỉ số. FireAnt (khi bật) có sẵn GT thật, tham chiếu, giá bình quân, thoả thuận, giá chưa điều chỉnh + `adjRatio`, lịch sử từ 2006 | Nến FiinTrade vẫn ước lượng `amount`; các trường thêm của FireAnt chưa đưa vào `stock_daily` (FireAnt chưa được ghi DB); trần/sàn |
| 4. Giá trong phiên | 🟢 | Giá, tham chiếu/trần/sàn, OHLC, KL/GT, 10 bước giá, khối ngoại, room, thoả thuận, trạng thái phiên | Giá trong phiên của chỉ số (đang lấy từ VCI), stream (đang dùng MQTT), số thứ tự tick, giá bình quân (luôn bằng 0), nhiều mã/request (hiện 1 mã, ~0,35s) |
| 5. Chỉ số | 🟢 | 4 chỉ số chính đủ trường, kèm thoả thuận và khối ngoại ròng; diễn biến VN-Index theo phút | Xem lại phiên cũ theo ngày |
| 6. Độ rộng | 🟢 | Số mã tăng/giảm/đứng, trần/sàn, GT khớp, thoả thuận, khối ngoại ròng, tách theo sàn | Xem lại phiên cũ theo ngày, tổng khối lượng |
| 7. Định giá | 🟡 | P/E, P/B, EPS TTM, vốn hoá, ROE, beta, tỷ lệ vòng quay (FiinTrade); ROA TTM (Vietcap IQ); FireAnt (khi bật) bù P/E, vốn hoá, vốn hoá free-float (`circ_mv`), đỉnh/đáy 52 tuần | % thay đổi 60 phiên. P/S, EV/EBITDA, P/CF có trong `statistics-financial` nhưng tính theo giá cuối quý nên chưa dùng; BVPS tự tính được từ VCSH / số CP nhưng chưa làm |
| 8. BCTC | 🟢 | Vietcap IQ: KQKD, cân đối, lưu chuyển tiền tệ theo quý (từ 2018) và năm, ngày công bố; tăng trưởng so cùng kỳ, biên gộp / biên ròng, nợ/VCSH; mẫu riêng cho ngân hàng (NIM, NPL, CASA, LDR, CIR, CAR theo năm), chứng khoán, bảo hiểm. FireAnt (khi bật) là nguồn dự phòng cùng schema và bù CAR cho quý mới nhất | Cờ đã kiểm toán, ý kiến kiểm toán, link PDF gốc; thuyết minh BCTC (`section=NOTE` chưa dùng); CAR theo quý (Vietcap IQ để 0, FireAnt cũng hầu như chỉ có theo năm); mẫu chứng khoán / bảo hiểm mới thử SSI, BVH |
| 9. Sự kiện quyền | 🟢 | Cổ tức tiền mặt TTM và lợi suất, phát hành/thưởng/ESOP, giao dịch nội bộ, ngày công bố KQKD. FireAnt (khi bật, dự phòng): ngày thanh toán, sự kiện tương lai đã công bố, tỷ lệ chia CP | Cổ tức trước/sau thuế, ngày công bố đúng nghĩa; FireAnt không có ESOP và ngày công bố KQKD |
| 10. Dòng tiền | 🟡 | Khối ngoại trong phiên; khối ngoại và tự doanh theo kỳ cho HOSE và cho từng mã; giao dịch nội bộ. FireAnt (khi bật): chuỗi theo phiên cho từng mã (khối ngoại, tự doanh khớp lệnh/thoả thuận, cung cầu, room) và ròng 5/10/20 phiên trong khoá `daily` | Dòng tiền lệnh lớn; dòng tiền theo kỳ cho HNX/UPCoM cấp sàn; tự doanh mã UPCoM của FireAnt chưa đáng tin |
| 11. Ngành ICB | 🔴 | `icbCode` từng mã, tên ngành của mã đột biến KL | Xếp hạng ngành, mã dẫn dắt từng ngành, dòng tiền theo ngành; `has_sector_rankings` của VN vẫn là `False` (`src/core/market_profile.py`) |
| 12. Chip / top biến động | 🟡 / 🔴 | Mã kéo/đè VN-Index, mã đột biến KL (chỉ dùng trong điểm lại thị trường) | Chưa có danh sách mã nổi bật dùng chung ngoài điểm lại thị trường; top theo trần/sàn/khối ngoại; mã dẫn dắt HNX/UPCoM/VN30; phân bổ giá vốn (chip) |
| 13. Tin tức / CBTT | 🔴 | — | Toàn bộ; tin tức vẫn phụ thuộc search API bên ngoài |

## 3. Đã đủ cho phân tích

- **Phân tích kỹ thuật từng mã:** nến ngày đã điều chỉnh, đủ 3 sàn, lịch sử dài (FPT từ 2010).
- **Giá trong phiên và định giá cơ bản trong prompt:** P/E, P/B, vốn hoá không còn `N/A`.
- **Báo cáo tài chính:** doanh thu, LNST cổ đông mẹ, dòng tiền HĐKD, tổng tài sản / VCSH, tăng trưởng so cùng kỳ và chỉ số ngân hàng; prompt in số theo tỷ VND kèm 4 quý gần nhất.
- **Sự kiện doanh nghiệp:** cổ tức TTM, phát hành, giao dịch nội bộ.
- **Dòng tiền từng mã theo kỳ:** khối ngoại và tự doanh, cho agent dùng.
- **Điểm lại thị trường của phiên hiện tại:**
  - chỉ số, độ rộng, thanh khoản;
  - khối ngoại và tự doanh;
  - mã dẫn dắt, mã đột biến KL, diễn biến trong phiên.

## 4. Còn thiếu (theo mức ưu tiên)

1. **Lịch nghỉ lễ (API 2):** đang gây lỗi thật. Pipeline chờ nến vào ngày Tết, và ngày GDKHQ suy ra chưa trừ ngày lễ. FiinTrade, Vietcap IQ và FireAnt đều không có nguồn cho phần này.
2. **Trường của sở trong lịch sử nến (API 3):** giá trị giao dịch thật, tham chiếu, trần/sàn, thoả thuận, giá chưa điều chỉnh. FireAnt có các trường này (trừ trần/sàn) nhưng chưa được đưa vào `stock_daily`.
3. **Xem lại phiên cũ theo ngày** cho chỉ số và độ rộng (API 5, 6).
4. **Dòng tiền từng mã theo ngày (API 10):** đã có khi bật FireAnt (khoá `daily`); còn thiếu khi FireAnt tắt, và chưa có định nghĩa "lệnh lớn".
5. **Thông tin tĩnh của mã (API 1):** số CP lưu hành, free-float, room tối đa, trạng thái niêm yết. FireAnt có số CP và CP tự do chuyển nhượng (đã dùng cho `circ_mv` khi bật), chưa có room tối đa; tỷ lệ vòng quay vẫn tính trên tổng số CP.
6. **Phần còn lại của BCTC (API 8):** cờ kiểm toán, ý kiến kiểm toán, link PDF gốc, thuyết minh.
7. **Nhóm mở rộng:** xếp hạng ngành (API 11), chip (API 12), tin CBTT (API 13).

## 5. Rủi ro và độ tin cậy

- **Quyền sử dụng:** origin trong whitelist được cấp cho web. Chưa xác nhận được phép gọi từ server và chưa có API key hay whitelist IP chính thức. Nếu FiinTrade bị chặn, các phần "đã đủ" ở trên quay về VCI/SSI. Với các trường VCI/SSI không có (định giá, sự kiện, dòng tiền theo kỳ, mã dẫn dắt), prompt sẽ báo thiếu dữ liệu.
- **Ý nghĩa các mã định giá:** `rtd*` (vốn hoá, EPS, P/E, P/B, beta) được suy ra bằng đối chiếu chéo. Beta là ước đoán.
- **Tỷ lệ vòng quay** tính trên tổng số CP, không phải free-float.
- **`foreignTotalRoom`** có vẻ tính theo số CP trước đợt thưởng.
- **UPCoM-Index:** chuỗi FiinTrade lệch VCI từ 12/08/2025 và chưa đối chiếu với số chính thức của HNX. Ngày FiinTrade lỗi thì VCI bù vào, khi đó lịch sử sẽ trộn hai cách tính.
- **Giá trị giao dịch nến ngày:** là số ước lượng, và khi ghi vào `stock_daily` sẽ ghi đè giá trị thật của VCI.
- **Danh mục `organCode` tải lỗi:** 647 mã có `organCode` khác ticker sẽ tạm rơi sang VCI/SSI cho tới khi tải lại được.
- **Vietcap IQ là API không chính thức:** gọi được từ server bằng session sẵn có của `VciFetcher`, nhưng `curl` không kèm header trình duyệt bị trả `400`. Vietcap có thể thay đổi hoặc chặn bất kỳ lúc nào; khi đó khối `growth` thành `failed` và `earnings` chỉ còn phần cổ tức của FiinTrade, phân tích vẫn chạy. Tắt bằng `VCI_FINANCIALS_ENABLED=false`.
- **Doanh thu theo mẫu biểu:** ngân hàng dùng tổng thu nhập hoạt động, bảo hiểm dùng doanh thu thuần từ kinh doanh bảo hiểm, nên tăng trưởng "doanh thu" của các nhóm này không so được trực tiếp với doanh nghiệp thường.
- **Tăng trưởng so cùng kỳ** bị méo khi doanh nghiệp đổi phạm vi hợp nhất: số năm trước trong Vietcap IQ là số đã công bố lúc đó, không phải số trình bày lại. Ví dụ FPT: doanh thu 9 tháng 2026 là 40.023 tỷ (khớp FPT công bố), nhưng so với 49.887 tỷ của 9 tháng 2025 (số cũ) thì ra khoảng −20%, trong khi FPT công bố +12,4% trên cơ sở đã trình bày lại.
  - `VciFetcher` gắn cờ `yoy_warning = "scope_change_suspected"` cho kỳ thoả cả hai điều kiện:
    1. Trong vòng 4 quý tính đến kỳ đó có một **điểm gãy**: YoY doanh thu nhảy ≥ 25 điểm % so với quý liền trước **và** tổng tài sản đổi ≥ 15% so với quý trước, cùng chiều với cú nhảy.
    2. YoY doanh thu và YoY LNST công ty mẹ **trái dấu**, chênh ≥ 20 điểm %.
  - Kỳ năm bị gắn cờ khi có quý trong năm đó bị gắn cờ. Cờ chỉ là ghi chú, không sửa số.
  - Khối `growth` có thêm `yoy_warning` và `yoy_note` (chỉ khi có cờ); prompt thêm dòng cảnh báo và đánh dấu ⚠️ trong bảng 4 quý; bảng "Tóm tắt tài chính" của báo cáo gắn ⚠️ vào ô so cùng kỳ kèm chú thích.
  - Kiểm thử trên 30 mã (2026-11-05): gắn cờ FPT (Q1–Q3/2026, đúng); PLX Q1/2026 và VJC Q2/2026 (tài sản tăng mạnh, chưa xác minh là đổi phạm vi hợp nhất); HSG chỉ ở năm 2023. Các mã chu kỳ (HPG, GAS, PNJ, SSI…) không bị gắn cờ ở quý gần đây.
  - Giới hạn: không nhận ra trường hợp mua công ty con làm doanh thu và lợi nhuận cùng tăng mạnh (không phân kỳ); vẫn có thể gắn nhầm khi tài sản biến động mạnh vì lý do khác.
- **ROE/ROA TTM của Vietcap IQ** trùng với `rtq12` / `rtq14` của FiinGroup tới 4 chữ số, nên hai nguồn không độc lập để đối chiếu chéo.
- **FireAnt là API không chính thức dùng token khách của web**, không phải API key được cấp; FireAnt có thể đổi/thu hồi token hoặc chặn bất kỳ lúc nào. Nguồn mặc định tắt; khi lỗi các khối rơi về nguồn khác và phân tích vẫn chạy. Chưa thử ngưỡng giới hạn tốc độ (mới đo khoảng 10 request liên tiếp).
