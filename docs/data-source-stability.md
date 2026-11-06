# Độ ổn định nguồn dữ liệu và xử lý sự cố

Tài liệu cho người dùng, người triển khai và người bảo trì: các nguồn dữ liệu thị trường Việt Nam tham gia phân tích và điểm lại thị trường như thế nào, và hệ thống hạ cấp ra sao khi một nguồn lỗi.

Hệ thống chỉ hỗ trợ thị trường Việt Nam (xem [Phạm vi thị trường](market-support.md)). Các nguồn A-share / quốc tế (akshare, efinance, tushare, pytdx, baostock, tencent, tickflow, longbridge, futu, finnhub, alphavantage) đã bị xoá; biến môi trường của chúng bị bỏ qua.

## Trả lời người dùng trong một câu

"Lỗi nguồn dữ liệu" thường là do API công khai bị giới hạn tần suất, thay đổi tạm thời phía upstream hoặc mạng chập chờn, không phải hệ thống chỉ có một nguồn. Chuỗi mặc định VCI → SSI → (vnstock tuỳ chọn) → (FireAnt tuỳ chọn) → Yahoo tự chuyển sang nguồn kế tiếp; cả ba nguồn mặc định đều là API công khai, **không cần API key**. Mỗi nguồn bật/tắt được bằng cờ `*_ENABLED` (xem [Cờ bật/tắt nguồn](#cờ-bậttắt-nguồn)).

## Ma trận nguồn dữ liệu

| Tình huống | Nguồn | Cách dùng mặc định | Xử lý khi lỗi |
| --- | --- | --- | --- |
| Nến ngày cổ phiếu / kỹ thuật | FiinTrade (tuỳ chọn), VCI (Vietcap), SSI iBoard, vnstock (tuỳ chọn), FireAnt (tuỳ chọn), Yahoo (chỉ HOSE) | `DataFetcherManager` thử theo priority: FiinTrade(P-1, nếu bật) → VCI(P0) → SSI(P1) → vnstock(P2, nếu bật) → FireAnt(P3, nếu bật) → Yahoo(P4) | Lỗi thì sang nguồn kế; lỗi liên tiếp sẽ ngắt mạch nguồn đó một thời gian ngắn; tất cả đều lỗi thì ném ngoại lệ tổng hợp |
| Giá realtime | FiinTrade PriceDepth (tuỳ chọn, đứng đầu khi bật), SSI iBoard (VCI là lựa chọn thứ hai qua `REALTIME_SOURCE_PRIORITY`), TVSI MQTT (tuỳ chọn) | Snapshot toàn thị trường (HOSE/HNX/UPCoM mỗi sàn một request), tra từng mã trúng cache trong tiến trình | Snapshot lỗi thì trả `None` và hạ cấp về giá đóng cửa lịch sử; một sàn lỗi không ảnh hưởng hai sàn còn lại |
| Nến ngày chỉ số | FiinTrade (khi có origin), VCI (Vietcap) | `VNINDEX` / `VN30` / `VN100` / `HNXIndex` / `HNX30` / `UPCOMINDEX` (VCI gọi là `HNXUpcomIndex`, SSI là `HNXUPCOMINDEX`, FiinTrade là `UpcomIndex`), dùng cùng API nến ngày với cổ phiếu | FiinTrade lỗi thì sang VCI, rồi SSI. **Yahoo không tham gia** vì không có lịch sử chỉ số Việt Nam |
| Báo cáo tài chính (fundamentals) | VCI — Vietcap IQ (`iq.vietcap.com.vn`, mặc định bật), FireAnt (tuỳ chọn) | `VciFetcher.get_financial_report`: 3 báo cáo `financial-statement` + `statistics-financial`, cache 6 giờ/mã; điền `earnings.financial_report` và khối `growth` | IQ tắt / lỗi / không có số thì dùng BCTC FireAnt nếu bật; không có nguồn nào thì khối `growth` là `failed` / `not_supported`, `earnings` giữ phần cổ tức; phân tích vẫn chạy. Tắt bằng `VCI_FINANCIALS_ENABLED=false` |
| Định giá, cổ tức, sự kiện, giao dịch nội bộ | FiinTrade (khi có origin), FireAnt (tuỳ chọn) | FiinTrade PriceDepth / GetStockEvents | Thiếu FiinTrade hoặc FiinTrade lỗi/rỗng thì FireAnt bù (chỉ điền trường còn trống); không có cả hai thì `earnings`/`institution` là `not_supported` |
| Dòng tiền từng mã | FiinTrade (số theo kỳ), FireAnt (chuỗi theo phiên, tuỳ chọn) | `get_stock_money_flow`: số theo kỳ từ nguồn đầu tiên có dữ liệu; FireAnt thêm khoá `daily` | FireAnt lỗi thì chỉ mất `daily`; không có FiinTrade thì FireAnt tự tính kỳ 1/5/20 phiên (`period_source: fireant_daily`) |
| Điểm lại thị trường | FiinTrade (chỉ số, độ rộng, dòng tiền khối ngoại/tự doanh; khi có origin), VCI (chỉ số), SSI (độ rộng thị trường) | `MARKET_REVIEW_REGION=vn` | FiinTrade lỗi thì chuyển sang VCI/SSI; một chỉ số lỗi chỉ bỏ qua chỉ số đó; độ rộng lỗi thì báo cáo thiếu khối độ rộng; dòng tiền lỗi thì bỏ mục Fund Flows; mã dẫn dắt / đột biến KL / diễn biến trong phiên lỗi thì bỏ phần tương ứng của mục Market Drivers |

## Chuỗi hạ cấp

```mermaid
flowchart LR
    Q[Yêu cầu mã Việt Nam] --> K{Nến ngày hay realtime?}
    K -->|Nến ngày| FT{Có FIINTRADE_ORIGIN<br/>và chưa tắt?}
    FT -->|Có| F[FiinTradeFetcher<br/>HOSE/HNX/UPCOM, ETF, chỉ số]
    F -->|Thành công| OK
    F -->|Rỗng UPCOM / lỗi| V
    FT -->|Không| V[VciFetcher]
    V -->|Thành công| OK[Trả về và ghi source]
    V -->|Lỗi/rỗng| S1[SsiFetcher API biểu đồ]
    S1 -->|Thành công| OK
    S1 -->|Lỗi| VS{VNSTOCK_ENABLED?}
    VS -->|Có và đã cài| VN2[VnstockFetcher]
    VS -->|Không| FA{FIREANT_ENABLED?}
    VN2 -->|Lỗi| FA
    FA -->|Có| F2[FireAntFetcher<br/>cổ phiếu, ETF, chỉ số trừ VN100]
    F2 -->|Thành công| OKNB
    F2 -->|Lỗi/rỗng| Y
    FA -->|Không| Y[YfinanceFetcher<br/>chỉ cổ phiếu HOSE]
    Y -->|Thành công| OKNB[Trả về nhưng không ghi stock_daily]
    Y -->|Lỗi/không phải HOSE/chỉ số| FAIL[Ném ngoại lệ tổng hợp]
    K -->|Realtime| S2[SsiFetcher snapshot toàn thị trường]
    S2 -->|Thành công| OK
    S2 -->|Lỗi| NONE[Trả None, hạ cấp về giá đóng cửa lịch sử]
```

⚠️ **Đơn vị giá**: nến ngày VCI và snapshot SSI dùng "đồng" (HPG báo `21300`), API biểu đồ SSI và `vnstock` dùng "nghìn đồng" (báo `21.3`); hai nguồn sau được nhân 1000 khi chuẩn hoá. Sai đơn vị **không ném lỗi** mà làm MA, % thay đổi và giá cắt lỗ lệch 1000 lần, vì vậy `tests/test_vn_source_drift.py` kiểm tra độ khớp giá đóng cửa giữa các nguồn và độ lớn tuyệt đối, chạy định kỳ cùng `network-smoke`.

### FiinTrade (tuỳ chọn, đứng trước VCI)

API biểu đồ `GET wlgw-technical.fiintrade.vn/TradingView/GetStockChartData` chỉ trả dữ liệu khi header `Origin` nằm trong whitelist của đối tác (không có thì 403). Vì vậy fetcher **mặc định bật nhưng chỉ chạy khi có `FIINTRADE_ORIGIN`**; tắt hẳn bằng `FIINTRADE_ENABLED=false`. Repo không chứa origin cụ thể nào, nên máy chưa điền origin vẫn chạy chuỗi VCI → SSI như cũ. Chỉ dùng khi tổ chức của bạn được FiinTrade cho phép gọi API từ máy chủ.

Đo thực tế (2026-10-21, 263 phiên từ 2025-10-01, so với VCI):

| Mã | Close | Volume | Ghi chú |
| --- | --- | --- | --- |
| FPT (HOSE) | Trùng 100% | Lệch < 1% ở 13 phiên | FiinTrade có vẻ gồm cả lô lẻ |
| PVS (HNX) | Trùng 100% | Lệch ±1% | |
| VNINDEX / HNXIndex | Trùng 100% | Thấp hơn ~10-15% | FiinTrade chỉ tính khớp lệnh |
| UpcomIndex | Trùng tới 11/08/2025; **lệch từ 12/08/2025** (265/369 phiên, tới ~1,6 điểm; 16/10: 124,87 vs 125,97) | Lệch | Vẫn lấy từ FiinTrade trước (quyết định 2026-10-22), lỗi mới sang VCI. Xem ghi chú dưới bảng |
| Mã UPCOM và mã có organCode khác ticker (VHM, ACV, MBS, MCH, VEA, FRT; đo 2026-10-22) | Trùng 100% | | Phải gửi `organCode` (xem dưới); gửi ticker thì API trả `status=Failed` |

- **UPCoM-Index có hai chuỗi giá trị** (kiểm 2026-10-22):
  - Nến ngày FiinTrade (`GetStockChartData`), `GetLatestIndices` và bảng điện SSI: 126,24 ngày 21/10.
  - VCI, SSI biểu đồ và điểm cuối (14:55) chuỗi trong ngày của chính FiinTrade (`GetIndexSeries`): 126,60.
  - Giá mở cửa luôn trùng. Close nến ngày FiinTrade không trùng thời điểm nào trong chuỗi trong ngày, nên được tính theo cách khác (có thể từ giá đóng cửa bình quân gia quyền của cổ phiếu UPCOM). Chưa xác nhận được số chính thức của HNX.
  - Hệ thống lấy FiinTrade trước. **Rủi ro**: ngày nào FiinTrade lỗi và VCI bù vào thì nến UPCoM-Index ngày đó theo cách tính VCI. Nơi triển khai đã lưu lịch sử UPCoM-Index từ VCI trước khi bật FiinTrade sẽ có chuỗi trộn từ 12/08/2025, nên xoá các dòng đó để tải lại.
- **API theo từng mã nhận `organCode`, không phải ticker.** Danh mục `wlgw-core.fiintrade.vn/Master/GetListOrganization` có 1.547 mã (HOSE 431, HNX 299, UPCOM 817, gồm cả ETF), trong đó 647 mã có `organCode` khác ticker (VHM → `NHN`, ACV → `ACVN`, MBS → `TLSC`, FRT → `FPTR`). Fetcher tra bảng này (cache 24 giờ; tải lỗi thì tạm gửi ticker và 5 phút sau thử lại). Mã vẫn không tra được thì trả rỗng để manager chuyển sang VCI **mà không ngắt mạch** FiinTrade.
- Giá đã điều chỉnh quyền và trùng cơ sở với VCI, nên nến ngày **được ghi** `stock_daily` (khác Yahoo). Trường `rateAdjusted` khác 0 tại ngày GDKHQ.
- API không có giá trị giao dịch, giá tham chiếu hay trần/sàn: `amount` được ước lượng bằng `(high+low)/2 × volume` (giống API biểu đồ SSI).
- Nến hôm nay trong phiên là nến dở (`tradingDate` có kèm giờ). Fetcher quy về ngày giao dịch; tầng phân tích vẫn xử lý nến dở như với VCI.
- Volume chỉ số thấp hơn VCI. Nếu một ngày FiinTrade lỗi và VCI bù vào, `volume_ratio` của chỉ số ngày đó có thể cao hơn thực tế khoảng 10-15%.

#### Giá trong phiên và định giá (`PriceDepth/GetPriceDepth`)

Khi bật, FiinTrade đứng đầu chuỗi giá realtime (token `fiintrade` trong `REALTIME_SOURCE_PRIORITY`; không ghi thì tự đứng đầu, ghi rõ vị trí thì giữ đúng vị trí). Tick TVSI MQTT vẫn được dùng trước nếu còn mới. Có cổ phiếu và ETF cả ba sàn (tra `organCode`); chỉ số rơi sang VCI. Trước khi khớp lệnh (ví dụ phiên ATO của HOSE) `matchPrice = 0` nên giá rơi sang SSI, nhưng khối định giá vẫn lấy P/E, P/B, vốn hoá từ FiinTrade.

Ngoài giá/OHLC/khối lượng/giá trị khớp, nguồn này điền thêm: giá tham chiếu/trần/sàn, giao dịch thoả thuận, khối ngoại mua/bán/ròng, room ngoại còn lại, tỷ lệ sở hữu nước ngoài, tỷ lệ dư mua 3 bước giá, KL bình quân 1 tháng và các chỉ tiêu định giá. Các chỉ tiêu định giá nằm trong `extraInfo` dưới dạng mã nội bộ, ý nghĩa được **suy ra** bằng đối chiếu chéo:

| Mã | Ý nghĩa | Kiểm chứng |
| --- | --- | --- |
| `rtd11` | Vốn hoá (VND) → `total_mv` | FPT 108.240 tỷ = 57.400 × ~1,886 tỷ CP |
| `rtd14` | EPS 4 quý → `eps_ttm` | giá / `rtd14` = `rtd21` |
| `rtd21` | P/E → `pe_ratio` | FPT 10,78 |
| `rtd25` | P/B → `pb_ratio` | |
| `rtq12` | ROE (tỷ lệ) → `roe` (%) | FPT 26,5% |
| `rtd35` | Beta (ước đoán) → `beta` | TCB 1,14 / FPT 0,67 / HPG 1,03 |

- `turnover_rate` tính trên **tổng số cổ phiếu** (= vốn hoá / giá), không phải free-float; `circ_mv` và `volume_ratio` để trống.
- Khối định giá trong `fundamental_context` lấy thẳng từ FiinTrade (tick MQTT và snapshot SSI không có định giá), nên P/E, P/B, vốn hoá trong prompt không còn N/A với mã HOSE/HNX.

#### Cổ tức và sự kiện doanh nghiệp (`TradingView/GetStockEvents`)

- **`exrightDate` là ngày đăng ký cuối cùng**, không phải ngày GDKHQ: nó luôn đứng sau ngày có `rateAdjusted` của API biểu đồ đúng một phiên. Fetcher suy ra GDKHQ = ngày làm việc liền trước (chưa trừ ngày lễ vì repo chưa có lịch nghỉ lễ). Với FPT, GDKHQ suy ra (28/11/2025, 27/05/2026, 18/09/2026) trùng đúng ngày điều chỉnh giá.
- Khối `earnings` (`partial`, vì chưa có báo cáo tài chính): cổ tức tiền mặt 12 tháng theo GDKHQ (`ttm_cash_dividend_per_share`, lợi suất theo giá hiện tại, số đợt), phát hành/thưởng 365 ngày, 4 kỳ công bố KQKD gần nhất. Số liệu `revenue`/`profit` của sự kiện `Earning` **không dùng** vì chưa rõ là loại lợi nhuận nào.
- Khối `institution`: giao dịch nội bộ 90 ngày (tối đa 10 dòng, cộng KL ròng đã thực hiện), tỷ lệ sở hữu và room ngoại.
- Mã không tra được (danh sách sự kiện rỗng hoàn toàn): hai khối trên thành `not_supported` thay vì báo "cổ tức = 0".
- Sự kiện được cache theo mã 6 giờ. Lỗi API chỉ làm hai khối này `failed`, khối định giá không bị ảnh hưởng.

#### Điểm lại thị trường (máy chủ `wlgw-market.fiintrade.vn`)

| Endpoint | Dùng cho | Ghi chú |
| --- | --- | --- |
| `MarketInDepth/GetLatestIndices` | Chỉ số chính + độ rộng | 29 chỉ số trong một request (~0,3s), cache 30 giây để chỉ số và độ rộng dùng chung |
| `MoneyFlow/GetForeign?ComGroupCode=VNINDEX` | Khối ngoại HOSE theo kỳ | ~3s; cache 5 phút |
| `MoneyFlow/GetProprietaryV2?ComGroupCode=VNINDEX` | Tự doanh HOSE theo kỳ | ~1,5s; cache 5 phút; top list lọc bỏ chứng quyền |
| `MoneyFlow/GetContribution?ComGroupCode=VNINDEX&Type=Total` | Mã kéo/đè điểm VN-Index 1 / 5 / 20 phiên | Top 15 mỗi chiều, repo giữ 5; dùng `ticker` (organCode là mã nội bộ, `NHN` = VHM) |
| `TopMover/GetTopBreakout?ComGroupCode=All&TimeRange=OneWeek&Rate=OnePointFive` | Mã có KL phiên ≥ 1,5 lần bình quân 1 tuần, cả 3 sàn | Tối đa 30 mã; repo lọc chứng quyền, xếp theo giá trị giao dịch, giữ 10. `TimeRange=OneDay` không được hỗ trợ |
| `MarketInDepth/GetIndexSeries?ComGroupCode=VNINDEX&TimeRange=OneDay` | Diễn biến VN-Index theo phút | Có giá trị khớp lũy kế, không có OHLC; repo chỉ rút mốc mở / hết phiên sáng / cao / thấp / cuối và tỷ trọng giá trị từ 14:30 |

Ba endpoint cuối dùng chung cache 2 phút (`get_market_drivers`), mỗi endpoint fail-open riêng.

Đối chiếu ngày 21/10/2026:
- VNINDEX/VN30/HNX-Index trùng SSI và VCI.
- Giá trị chỉ số của VCI đúng bằng khớp lệnh + thoả thuận của FiinTrade (VNINDEX 20.290 = 17.071 + 3.219 tỷ), nên `amount` chỉ số giữ đúng ngữ nghĩa cũ.
- Độ rộng 3 sàn: FiinTrade 458 tăng / 225 giảm / 187 đứng, trần 43 / sàn 26, khớp lệnh 18.696 tỷ; SSI 478 / 232 / 190, 45 / 27, 18.767 tỷ (SSI đếm cả ETF).

Lưu ý ngữ nghĩa:
- Khối ngoại ròng = mua − bán. Trường `foreignNetBuyValue` ở khối tổng là **tổng các mã mua ròng**, không phải ròng thị trường.
- Tự doanh công bố sau phiên. Khoảng ngày của kỳ mới nhất đổi theo thời điểm gọi: trong phiên là phiên trước (20/10 → 20/10), sau khi công bố lại gộp hai phiên (20/10 → 21/10). Vì vậy prompt luôn kèm khoảng ngày và dặn model không gọi đó là "hôm nay".
- Kỳ "1 tuần" của khối ngoại kết thúc ở phiên trước, không gồm hôm nay.
- `GetContribution`: `percentPriceChange` ở khối 5/20 phiên vẫn là % của phiên hiện tại (TCB −0,73% nhưng đóng góp +1,83 điểm trong 5 phiên), nên repo chỉ giữ % giá cho kỳ 1 phiên.
- Cao/thấp từ `GetIndexSeries` lấy theo mẫu từng phút nên có thể lệch nhẹ so với OHLC chính thức (22/10/2026: 1.763,25 so với 1.763,55).

### Vai trò của Yahoo Finance (dự phòng thứ ba)

Yahoo cung cấp dữ liệu Việt Nam qua hậu tố `.VN` và chỉ được gọi khi cả VCI lẫn SSI đều lỗi. Lý do giữ lại: hạ tầng của Yahoo nằm ngoài Việt Nam, che được trường hợp các API công khai trong nước cùng lúc không truy cập được.

Độ phủ đo thực tế (2026-09-21, 20 mẫu ngẫu nhiên mỗi sàn):

| Sàn | Độ phủ | Ghi chú |
| --- | --- | --- |
| HOSE | 20/20 | `HPG.VN`, `FPT.VN`..., giá tính bằng đồng |
| HNX | **0/20** | Mọi kiểu hậu tố (`.HN` / `.HNX` / `.VN` / `.HA`) đều rỗng |
| UPCoM | **0/20** | Chỉ vài mã vốn hoá lớn (ví dụ `MCH.VN`) có dữ liệu |
| Chỉ số | **Không dùng được** | `^VNINDEX.VN` hỏi một năm chỉ trả 1 nến; `^VN30.VN` / `^HNXINDEX.VN` / `^UPCOM.VN` rỗng |

Vì vậy `data_capability_service` chỉ khai báo `kline.daily` cho Yahoo, không khai báo `quote.realtime`, `index.daily` hay `market.overview`; khi hỏi chỉ số Việt Nam, `_convert_stock_code` ném `DataFetchError` ngay mà không gửi request.

⚠️ **Mốc điều chỉnh giá khác nhau nên nến ngày Yahoo không ghi DB**: `save_daily_data` UPSERT theo `(code, date)`, nhưng Yahoo và VCI điều chỉnh quyền khác nhau. Ví dụ MBB (82 phiên): sau 2026-08-11 hai nguồn khớp hoàn toàn, còn trước 2026-07-09 lệch hệ số cố định **1.043938** — đó là bậc thang tại ngày giao dịch không hưởng quyền, không phải nhiễu. Ghi lẫn hai nguồn sẽ tạo khoảng trống giả ~4.4%, làm MA, tỷ lệ khối lượng và hỗ trợ/kháng cự sai lệch mà không báo lỗi. `should_persist_daily_data()` (`data_provider/base.py`) chặn việc ghi này: nến ngày từ Yahoo chỉ phục vụ lần phân tích hiện tại, dựng ngữ cảnh trong bộ nhớ qua `_build_analysis_context_from_daily_df()`.

⚠️ **Đừng đặt `YFINANCE_PRIORITY` trước `SSI_PRIORITY`**: Yahoo thiếu HNX, UPCoM và toàn bộ chỉ số; dùng làm nguồn chính sẽ khiến hàng loạt mã lỗi.

⚠️ **Không có lịch giao dịch**: `exchange-calendars` không có HOSE/HNX/UPCoM; kiểm tra ngày giao dịch chỉ loại thứ Bảy / Chủ nhật (fail-open), nên dịp nghỉ lễ dài vẫn gửi request.

### FireAnt (tuỳ chọn, mặc định tắt)

`restv2.fireant.vn` là API nội bộ của web FireAnt. Mọi request cần `Authorization: Bearer <token khách>`; token nhúng cứng trong bundle `/_next/static/chunks/pages/_app-<hash>.js` của web (JWT `client_id=fireant.tradestation`, không gắn tài khoản, hết hạn 17/11/2029). **Đây không phải API key được cấp**, nên nguồn mặc định tắt và chỉ chạy khi đặt `FIREANT_ENABLED=true`; người triển khai tự đánh giá điều khoản sử dụng. Toàn bộ code nằm trong `data_provider/fireant_fetcher.py`.

Lấy token: tải `FIREANT_WEB_URL/ma-chung-khoan/FPT` → tìm bundle `_app` → regex JWT → chọn token còn hạn, có `client_id`, ưu tiên quyền `symbols-read`. Token chỉ giữ trong bộ nhớ tới trước hạn 1 ngày, không ghi log, không ghi đĩa. `401` thì lấy lại token đúng một lần rồi thử lại; vẫn `401` hoặc không tìm thấy token thì nguồn báo không khả dụng 5 phút và manager chuyển nguồn. `FIREANT_TOKEN` ghi đè token khi cần. Token có cả quyền ghi (`orders-write`, `posts-write`) nên `_get_json` là điểm gọi mạng duy nhất và chỉ gửi GET.

| Endpoint | Dùng cho |
| --- | --- |
| `/symbols/{s}/historical-quotes?startDate&endDate&offset&limit` | Nến ngày dự phòng; dòng tiền theo phiên (khối ngoại, tự doanh, cung cầu, room) |
| `/symbols/{s}/fundamental` | Định giá: P/E, EPS, vốn hoá, beta, số CP, CP tự do chuyển nhượng (`circ_mv`), sở hữu nước ngoài |
| `/symbols/{s}/financial-indicators` | P/B, ROE |
| `/symbols/{s}/financial-data?type=Q|Y&count=` | BCTC dự phòng; CAR ngân hàng |
| `/events/search?symbol&orderBy=1&type=0&startDate&endDate` | Cổ tức tiền (`type` 1), cổ tức cổ phiếu (2), phát hành thêm (3) |
| `/symbols/{s}/holder-transactions` | Giao dịch nội bộ / cổ đông lớn (`type` 0 = mua, 1 = bán); bỏ qua với ETF |

Đo thực tế (2026-11-05):

- **Giá**: API trả giá chưa điều chỉnh kèm `adjRatio` và `unit` (1000 với cổ phiếu/ETF, 1 với chỉ số). Giá đã điều chỉnh = giá × `unit` / `adjRatio`; đối chiếu VCI 274 phiên trùng 100% (TCB qua đợt thưởng 50%, PVS, E1VFVN30, HNXIndex, UPCoM-Index từ 12/08/2025), kể cả qua ngày GDKHQ cổ tức tiền.
- **Khối lượng / giá trị**: cổ phiếu dùng `dealVolume` và `totalValue − putthroughValue` (khớp lệnh, giống VCI); chỉ số dùng tổng `totalVolume` / `totalValue`.
- **UPCoM-Index** (`UPINDEX`): lệch VCI trong 05/05–11/08/2025 (49 phiên), trùng từ 12/08/2025.
- **Không ghi `stock_daily`**: dù close trùng VCI, FireAnt vẫn nằm trong `_NON_PERSISTABLE_DAILY_SOURCES` cho tới khi kiểm thử drift (`tests/test_vn_source_drift.py::FireAntDriftTestCase`) chạy định kỳ ổn định.
- **Lỗi dữ liệu đã biết, đã né**: sau đợt thưởng, `financial-indicators` chia EPS/BVPS trước thưởng cho giá sau thưởng (TCB P/E 5,42 thay vì 8,13) nên P/B từ nguồn này bị bỏ khi P/E cùng nguồn lệch > 20%; `profile` chậm cập nhật số CP nên không dùng; ETF không có NAV và số chứng chỉ quỹ cố định; tự doanh của mã UPCoM có nhiều phiên bằng 0 nên đánh dấu `prop_coverage: "uncertain"` và không cộng dồn; EPS quý của `financial-data` là EPS 4 quý nên bỏ ở kỳ quý.
- **CAR ngân hàng**: Vietcap IQ có CAR theo năm nhưng để 0 ở các quý. Khi kỳ mới nhất (quý) thiếu CAR, lấy CAR của kỳ gần nhất có số từ FireAnt và ghi `bank_ratios.car_period` (prompt và báo cáo hiện "CAR 14.61% (2025)").

## Cờ bật/tắt nguồn

Mỗi nguồn có một cờ trong `.env`, đọc qua `data_provider/source_flags.py` lúc khởi tạo `DataFetcherManager` (đổi cờ phải khởi động lại). Nhận `true/false/1/0/yes/no/on/off`; để trống hoặc giá trị lạ thì dùng mặc định (giá trị lạ có cảnh báo một lần).

| Cờ | Mặc định | Khi `false` |
| --- | --- | --- |
| `FIINTRADE_ENABLED` | `true` (vẫn cần `FIINTRADE_ORIGIN`) | Không khởi tạo FiinTrade |
| `VCI_ENABLED` | `true` | Mất nến ngày, chỉ số, giá realtime chỉ số của VCI; BCTC Vietcap IQ tắt theo |
| `VCI_FINANCIALS_ENABLED` | `true` | Chỉ tắt BCTC Vietcap IQ |
| `SSI_ENABLED` | `true` | Mất snapshot realtime toàn sàn, độ rộng SSI, nến ngày dự phòng SSI |
| `VNSTOCK_ENABLED` | `false` | (mặc định tắt) |
| `FIREANT_ENABLED` | `false` | (mặc định tắt) |
| `YFINANCE_ENABLED` | `true` | Mất nguồn dự phòng cuối cho nến ngày HOSE |

- Nguồn bị tắt không được khởi tạo, bị loại khỏi chuỗi giá realtime và hiện `unconfigured` kèm cảnh báo `disabled_by_flag` trong `GET /api/v1/data/overview`.
- Tắt hết nguồn nến ngày thì log lỗi một lần lúc khởi động; Web/API vẫn lên, còn `get_daily_data` báo lỗi tổng hợp.
- `scripts/generate_vn_index.py` gọi VCI trực tiếp nên không theo cờ.
- Workflow `00-daily-analysis.yml` nhận các cờ này từ `vars`/`secrets` và in trạng thái từng nguồn.

## Hợp đồng chỉ đọc về năng lực dữ liệu

Web/API cung cấp `GET /api/v1/data/overview` (bí danh `GET /api/v1/data/capabilities`) để trình bày năng lực nguồn, chất lượng tập dữ liệu và thứ tự ưu tiên theo một cấu trúc chỉ đọc. Endpoint chỉ đọc cấu hình và snapshot fetcher của `DataFetcherManager`, không gọi API thị trường và không trả về khoá bí mật.

- `providers`: `enabled`, `configured`, `status`, `markets`, `datasets`, `dataset_markets` và cảnh báo không nhạy cảm của từng provider.
- `datasets`: `status/source/fallback_from/stale/warnings` của `quote.realtime`, `kline.daily`, `index.daily`, `market.overview`, `news.events`, `alert.monitor`, `portfolio.account`...
- `priorities`: thứ tự nguồn hiện tại theo từng tình huống.

`unknown` nghĩa là chưa thăm dò lúc chạy, `unconfigured` nghĩa là thiếu cấu hình bắt buộc, `degraded` nghĩa là nguồn ưu tiên trước không dùng được nhưng nguồn sau vẫn phục vụ.

## Cấu hình khuyến nghị

Không cần cấu hình gì để chạy: VCI + SSI là mặc định. Các tuỳ chọn trong `.env.example` (bảng cờ đầy đủ ở [Cờ bật/tắt nguồn](#cờ-bậttắt-nguồn)):

```env
# Thứ tự priority (số nhỏ hơn được thử trước)
# VCI_PRIORITY=0
# SSI_PRIORITY=1
# Thứ tự nguồn giá realtime (token: ssi / vci)
# REALTIME_SOURCE_PRIORITY=ssi
# FiinTrade: mặc định bật khi có origin trong whitelist của FiinTrade, đứng trước VCI
# FIINTRADE_ORIGIN=
# FIINTRADE_ENABLED=true
# Báo cáo tài chính Vietcap IQ (mặc định bật; false để tắt)
# VCI_FINANCIALS_ENABLED=true
# vnstock tuỳ chọn: chỉ bật khi chấp nhận giấy phép Personal Use và telemetry của vnstock
# pip install -r requirements-vn-optional.txt
# VNSTOCK_ENABLED=false
# Tắt chủ động nguồn có sẵn khi cần (mặc định true)
# VCI_ENABLED=true
# SSI_ENABLED=true
# YFINANCE_ENABLED=true
# FireAnt tuỳ chọn (token khách của web, không phải API key được cấp)
# FIREANT_ENABLED=false
```

## Gợi ý thông điệp cho người dùng

| Tình huống | Thông điệp gợi ý |
| --- | --- |
| Một nguồn lỗi nhưng fallback thành công | Lần này dùng nguồn dự phòng, phân tích vẫn tiếp tục; báo cáo ghi rõ nguồn đã dùng. |
| Nhiều nguồn lỗi nhưng còn cache | Nguồn realtime không khả dụng, dùng dữ liệu thành công gần nhất; độ tin cậy kết luận giảm. |
| Mọi nguồn đều lỗi và không có cache | Dữ liệu hiện không khả dụng, vui lòng thử lại sau; kiểm tra kết nối tới `trading.vietcap.com.vn` và `iboard-query.ssi.com.vn`. |

### Ghi chú báo cáo khi thiếu bằng chứng tin tức (đã triển khai)

Báo cáo phân biệt **chưa tìm kiếm tin** với **đã tìm nhưng không có kết quả** và hiển thị cảnh báo tương ứng ở dashboard, brief, báo cáo từng mã, báo cáo ngày, Markdown lịch sử, ảnh chia sẻ và chi tiết báo cáo trên Web; báo cáo tiếng Việt và tiếng Anh dùng câu chữ riêng. Cảnh báo không phụ thuộc đầu ra của mô hình: dù LLM vẫn viết `market_sentiment` / `hot_topics`, hễ tìm kiếm không có kết quả là vẫn cảnh báo.

Căn cứ là `AnalysisResult.news_result_count`:

| Giá trị | Ý nghĩa | Có cảnh báo |
| --- | --- | --- |
| `None` | Chưa tìm kiếm (chưa cấu hình kênh tìm kiếm) | **Có** |
| `0` | Đã tìm nhưng không có kết quả (bị giới hạn, mọi nguồn lỗi...) | **Có** |
| `> 0` | Có tin tức | Không |

Bản ghi mới lưu giá trị ba trạng thái này cùng kết quả phân tích; bản ghi cũ không có trường này được coi là "không rõ" và giữ nguyên cách hiển thị.

## Tài liệu chính thức

- Vietcap (VCI): https://trading.vietcap.com.vn/
- SSI iBoard: https://iboard.ssi.com.vn/
- vnstock (giấy phép): https://vnstocks.com/onboard/giay-phep-su-dung
- Yahoo Finance: https://finance.yahoo.com/
