# Mẫu ảnh chia sẻ và cách điền dữ liệu

Ảnh chia sẻ dùng để chuyển phân tích cổ phiếu và tổng kết thị trường thành ảnh dài 1080px phù hợp lan truyền trên mạng xã hội. Cổ phiếu và thị trường chung dùng hai cấu trúc thông tin độc lập, nhưng dùng chung thương hiệu DSA, định danh repo `ZhuLinsen/daily_stock_analysis` và tuyên bố rủi ro. Khu vực GitHub không đặt mã QR; ảnh chia sẻ trên Web và desktop mặc định hiển thị mã QR Xiaohongshu tích hợp sẵn trong repo cùng biệt danh `@霸天土小豆`, cấu hình triển khai có thể thay mã QR và thông tin tài khoản.

## Cách điền dữ liệu khi chạy

Chuỗi thông báo hiện có không cần lắp ráp dữ liệu ảnh thủ công:

```text
AnalysisResult của cổ phiếu
  -> AnalysisResult.to_dict() JSON có cấu trúc + Markdown ổn định
  -> share_image ưu tiên đọc JSON, Markdown làm fallback tương thích
  -> HTML thẻ quyết định cổ phiếu
  -> wkhtmltoimage / markdown-to-file / Playwright xuất PNG

MarketOverview thị trường chung + market_light + tổng kết LLM
  -> MarketAnalyzer sinh market_review_payload + Markdown ổn định
  -> share_image ưu tiên đọc payload, Markdown làm fallback tương thích
  -> HTML thẻ tổng kết thị trường
  -> wkhtmltoimage / markdown-to-file / Playwright xuất PNG
```

`MARKDOWN_TO_IMAGE_CHANNELS`, `MD2IMG_ENGINE`, `MARKDOWN_TO_IMAGE_MAX_CHARS` tiếp tục kiểm soát kênh thông báo nào chuyển thành ảnh, dùng engine nào và độ dài đầu vào tối đa. Khi chuyển đổi thất bại vẫn fallback về thông báo dạng văn bản.

Ảnh chia sẻ cần môi trường chạy có phông chữ của ngôn ngữ tương ứng. Docker image chính thức đã tích hợp sẵn phông Noto CJK; khi triển khai từ mã nguồn trên Debian/Ubuntu và dùng engine mặc định `wkhtmltoimage`, cần cài `wkhtmltopdf fonts-noto-cjk`. Nếu chỉ cài công cụ chuyển ảnh mà thiếu phông CJK, các ký tự CJK (ví dụ tên gốc tiếng Trung trong dữ liệu cũ) có thể biến mất trong PNG, chỉ còn lại số, chữ Anh và khung viền.
`fonts-noto-cjk` là tên gói phông của Debian, không có nghĩa là bổ sung ngôn ngữ báo cáo mới. `REPORT_LANGUAGE` hiện chỉ cho chọn `vi` (giá trị cũ không còn hỗ trợ quy về `vi`); khung poster chỉ có hai bộ nhãn `vi` và `en`, chọn theo `report_language` của payload, ngôn ngữ khác quy về `vi`. Ngôn ngữ trang (`<html lang>`) theo ngôn ngữ báo cáo, không theo mã cổ phiếu hay khu vực thị trường.

Thương hiệu Xiaohongshu dùng các cấu hình tùy chọn dưới đây. Khi để trống toàn bộ thì hiển thị mã QR tích hợp sẵn trong repo cùng biệt danh `@霸天土小豆`; khi cấu hình bất kỳ giá trị tùy chỉnh nào thì chỉ dùng bộ thông tin thương hiệu tùy chỉnh này, tránh trộn tài khoản tùy chỉnh với mã QR mặc định:

```dotenv
SHARE_IMAGE_XIAOHONGSHU_URL=https://example.com/my-xiaohongshu
SHARE_IMAGE_XIAOHONGSHU_HANDLE=@tai_khoan_cua_toi
SHARE_IMAGE_XIAOHONGSHU_QR_PATH=assets/my-xiaohongshu-qr.png
```

Đường dẫn mã QR hỗ trợ đường dẫn tuyệt đối hoặc đường dẫn tương đối so với thư mục gốc dự án; backend desktop đã đóng băng (frozen) cũng phân giải đường dẫn tương đối từ thư mục tài nguyên của PyInstaller. URL tài khoản chỉ chấp nhận `http://` hoặc `https://`. Khi chuyển ảnh, mã QR được render dưới dạng Data URI nhúng sẵn, không phụ thuộc mạng lúc chạy. Khi chưa cấu hình `SHARE_IMAGE_XIAOHONGSHU_QR_PATH`, thống nhất fallback về `src/assets/share_image/xiaohongshu_qr.jpg` được phân phối kèm mã nguồn và gói desktop, vì vậy cả PNG trên Web lẫn PNG Electron trên desktop đều giữ mã QR. Phía dưới mã QR luôn hiển thị biệt danh Xiaohongshu, ví dụ `Xiaohongshu@霸天土小豆`; ID dạng số trong cấu hình cũ không tham gia render ảnh chia sẻ.

## Chia sẻ một chạm trên Web

Báo cáo cổ phiếu trong lịch sử, tổng kết thị trường và ngăn kéo báo cáo đầy đủ của bản trình duyệt đều hiển thị nút «Chia sẻ» ở góc trên bên phải. Khi trang tải báo cáo sẽ không tạo ảnh; chỉ khi người dùng nhấn «Chia sẻ», trang mới gọi `GET /api/v1/history/{record_id}/share-image` để tạo theo yêu cầu hoặc đọc PNG từ cache. Trình duyệt hỗ trợ chia sẻ tệp sẽ hiển thị «Chia sẻ ngay» (nhắc nhấn chia sẻ lần nữa) khi ảnh đã sẵn sàng, để lần nhấn thứ hai mở bảng chia sẻ của hệ thống một cách đồng bộ, tránh việc quá trình tạo bất đồng bộ làm mất trạng thái kích hoạt người dùng (user activation) của trình duyệt; các trình duyệt khác sẽ tải PNG xuống trực tiếp sau khi tạo xong lần đầu. Nếu mở bảng chia sẻ của hệ thống thất bại, trừ trường hợp người dùng chủ động hủy, cũng sẽ tự fallback sang tải xuống PNG đã tạo.

Desktop Electron cũng hiển thị nút «Chia sẻ», nhưng không phụ thuộc vào việc phân phối thêm `wkhtmltoimage`, `markdown-to-file` hay Playwright. Sau khi người dùng nhấn, preload của desktop dùng IPC bị giới hạn để tiến trình chính mở `GET /api/v1/history/{record_id}/share-image-html` cục bộ, dùng cửa sổ Chromium ẩn có sẵn trong Electron để chụp toàn bộ chiều cao trang thành PNG, rồi đi theo cùng cơ chế fallback tải xuống như trình duyệt. IPC chỉ chấp nhận ID bản ghi là số nguyên dương, tiến trình chính chỉ cho phép cửa sổ desktop hiện tại gửi request tới backend origin được xác định khi khởi động lần này (bao gồm `WEBUI_HOST` mạng LAN được cấu hình tường minh), response HTML dùng CSP cấm script, tài nguyên bên ngoài và tải qua mạng.

Việc tạo thủ công trên Web không bị giới hạn bởi `MARKDOWN_TO_IMAGE_CHANNELS`, nhưng phía server vẫn cần cấu hình `MD2IMG_ENGINE` khả dụng. Việc tạo thủ công trên desktop dùng lại Electron, không đọc `MD2IMG_ENGINE`. Khi Web dùng Playwright, chạy trước:

```bash
cd apps/dsa-web
npm ci
npx playwright install chromium
```

Dữ liệu có cấu trúc dùng để điền chính xác các trường như tên, hành động, điểm số, giá, độ rộng thị trường và ngành; Markdown vẫn đảm nhiệm tương thích với các lời gọi cũ cũng như các chương văn bản như kế hoạch, rủi ro. Một số JSON lịch sử chỉ ghi đè những trường thực sự có, không xóa dữ liệu giá, tham chiếu kỹ thuật hay mức giá thực thi đã có trong Markdown. Mẫu không tự suy ra thao tác dựa trên điểm số, cũng không bịa thêm giá hay chỉ báo. Khi trường là `N/A`, `-`, rỗng hoặc không có mô-đun tương ứng, thẻ liên quan sẽ tự ẩn.

## Ánh xạ trường của thẻ cổ phiếu

| Khu vực ảnh | Trường dự án / nguồn sinh | Quy tắc điền |
| --- | --- | --- |
| Tên, mã cổ phiếu | `AnalysisResult.name`, `AnalysisResult.code` | Đọc trực tiếp trường có cấu trúc, tiêu đề Markdown chỉ dùng làm fallback |
| Thao tác, điểm số, xu hướng | `action_label` / `operation_advice`, `sentiment_score`, `trend_prediction`, `confidence_level` | Dùng kết quả hiệu chỉnh cuối cùng, điểm số trong khoảng 0–100, kèm độ tin cậy của kết luận |
| Kết luận cốt lõi | `dashboard.core_conclusion.one_sentence` | Ẩn khi không có |
| Ảnh chụp thị trường | `market_snapshot` | Giá hiện tại/giá đóng cửa, % thay đổi, tỷ lệ khối lượng, tỷ lệ quay vòng hiển thị theo các trường khả dụng; nguồn dữ liệu được đưa vào phần tuyên bố ở cuối |
| Kế hoạch thực thi | `dashboard.battle_plan.sniper_points` | Chỉ hiển thị giá mua lý tưởng/xác nhận, cắt lỗ và mục tiêu đầu tiên; điều kiện kích hoạt phức tạp giữ lại trong báo cáo đầy đủ |
| Tham chiếu kỹ thuật | `dashboard.data_perspective` | Hiển thị trạng thái đường trung bình, điểm xu hướng, độ lệch MA5, hỗ trợ và kháng cự; khi tỷ lệ khối lượng/tỷ lệ quay vòng có cấu trúc đã có trong ảnh chụp thị trường thì không lặp lại mô tả khối lượng dài dòng, bản ghi cũ thiếu dữ liệu khối lượng có cấu trúc vẫn giữ fallback từ Markdown |
| Theo dõi tiếp theo | `dashboard.phase_decision` | Hiển thị cửa sổ hành động, thời điểm kiểm tra tiếp theo và tối đa hai điều kiện theo dõi |
| Chất xúc tác và rủi ro | `dashboard.intelligence` | `positive_catalysts` và `risk_alerts` mỗi loại hiển thị tối đa 2 tóm tắt ngắn |
| Khuyến nghị vị thế | `core_conclusion.position_advice` | Chỉ phân biệt chưa nắm giữ và đang nắm giữ; nội dung dài về tỷ trọng, mở vị thế, quản trị rủi ro giữ lại trong báo cáo đầy đủ |

Mẫu hỗ trợ nhãn báo cáo tiếng Việt và tiếng Anh; các mục trên poster, nhãn chỉ số và tuyên bố ở cuối theo ngôn ngữ báo cáo. Một "bảng điều khiển quyết định" chỉ có một cổ phiếu sẽ tự dùng thẻ cổ phiếu; khi chứa nhiều cổ phiếu thì giữ bố cục báo cáo nhiều cổ phiếu, tránh coi nhầm cổ phiếu đầu tiên là toàn bộ báo cáo. Các hành động ghép như `强烈买入` (mua mạnh), `Strong Buy` sẽ giữ nguyên nhãn hành động đầy đủ.

## Ánh xạ trường của thẻ thị trường

| Khu vực ảnh | Trường dự án / nguồn sinh | Quy tắc điền |
| --- | --- | --- |
| Ngày, phạm vi thị trường | `MarketOverview.date`, khu vực tổng kết | Sinh tiêu đề tổng kết thị trường Việt Nam ("Điểm lại thị trường Việt Nam" / "Vietnam Market Recap"); báo cáo có nhiều đoạn thị trường khớp từng đoạn với `market_review_payload.markets` |
| Tín hiệu thị trường | `market_light.score`, `temperature_label`, `label`, `guidance` | Dùng kết quả đèn tín hiệu thị trường mang tính tất định, mẫu không chấm điểm lại lần hai |
| Diễn biến chỉ số | `MarketOverview.indices`, `color_scheme` | Hiển thị tối đa 4 chỉ số chính với giá trị mới nhất và % thay đổi; payload có cấu trúc lưu bền ngữ nghĩa màu `green_up` / `red_up` tại thời điểm sinh |
| Độ rộng thị trường | `up_count`, `down_count`, `limit_up_count`, `limit_down_count`, `total_amount` | Chỉ hiển thị khi nguồn dữ liệu hỗ trợ và báo cáo có dữ liệu có cấu trúc |
| Phân rã tín hiệu | `market_light.dimensions` | Chỉ hiển thị điểm tất định có `available != false`; không coi điểm giữ chỗ 50 của chiều không được hỗ trợ là dữ liệu thật |
| Ngành mạnh/yếu | `sectors.top`, `sectors.bottom` | Ngành tăng mạnh nhất, giảm mạnh nhất mỗi bên hiển thị Top 3; thị trường không có bảng xếp hạng ngành thì tự ẩn |
| Quan sát dòng tiền | Chương "Dòng tiền và tâm lý" của bản tổng kết | Rút gọn tỷ lệ tăng/giảm, khối lượng giao dịch gia tăng và phong cách dòng tiền, không ngụy trang giá trị giao dịch hay suy đoán từ tin tức thành dòng tiền vào ròng |
| Theo dõi trọng điểm | Hướng quan tâm/tránh trong "Kế hoạch giao dịch ngày mai" của bản tổng kết | Mỗi loại hiển thị tối đa 2 ngành hoặc chủ đề; payload hiện tại không có `leader_stocks`, vì vậy không bịa cổ phiếu trọng điểm |
| Chiến lược ngày mai | Chương "Kế hoạch giao dịch ngày mai" của bản tổng kết | Hiển thị kết luận, khoảng tỷ trọng và điều kiện vô hiệu, không trùng với phần theo dõi trọng điểm |
| Cảnh báo rủi ro | Chương "Cảnh báo rủi ro" của bản tổng kết | Hiển thị tối đa 2 mục, lọc bỏ các tuyên bố miễn trừ trách nhiệm trùng lặp |

## Điền thủ công hoặc xem trước cục bộ

Mẫu vẫn chấp nhận Markdown do dự án sinh ra; chuỗi xử lý mới sẽ truyền thêm `AnalysisResult.to_dict()` hoặc `market_review_payload`. Chỉ khi gỡ lỗi fallback tương thích mới cần chuẩn bị một báo cáo cổ phiếu tối giản:

```markdown
## 🟢 Hòa Phát (HPG)

> 2026-07-31 15:00 | 评分: **72** | 看多

### 📌 核心结论

**买入**: 趋势偏强，等待回踩支撑后分批执行。

| 持仓情况 | 操作建议 |
| --- | --- |
| 空仓者 | 等待回踩确认，不追高。 |
| 持仓者 | 继续持有，跌破止损位退出。 |

### 🎯 作战计划

| 点位类型 | 价格 |
| --- | --- |
| 理想买入点 | 1420-1450 |
| 次优买入点 | 1380-1400 |
| 止损位 | 1350 |
| 目标位 | 1580 |
```

Tạo bản xem trước HTML:

```python
from pathlib import Path
from src.share_image import ShareImageBranding, build_share_image_html

markdown_text = Path("reports/example.md").read_text(encoding="utf-8")
branding = ShareImageBranding(
    xiaohongshu_url="https://example.com/my-xiaohongshu",
    xiaohongshu_handle="@tai_khoan_cua_toi",
    xiaohongshu_qr_path="assets/my-xiaohongshu-qr.png",
)
html = build_share_image_html(markdown_text, branding=branding)
Path("share-preview.html").write_text(html, encoding="utf-8")
```

Khi xem trước theo dữ liệu chạy thật thì truyền vào kết quả có cấu trúc:

```python
html = build_share_image_html(
    markdown_text,
    structured_payload=analysis_result.to_dict(),
)
```

Thông báo thực tế khi chuyển sang PNG vẫn gọi:

```python
from src.md2img import markdown_to_image

png_bytes = markdown_to_image(
    markdown_text,
    structured_payload=analysis_result.to_dict(),
)
```

Báo cáo thị trường nên tiếp tục dùng các chương "tín hiệu thị trường, cấu trúc chỉ số, ngành dẫn dắt, chất xúc tác từ tin tức, kế hoạch giao dịch ngày mai, cảnh báo rủi ro" do `MarketAnalyzer` sinh ra; không nên tự tạo một bộ tên trường khác ở bên ngoài, nếu không mẫu sẽ xử lý như trường bị thiếu.

## Ranh giới về hình ảnh và nội dung

- Màu tăng/giảm ưu tiên dùng `color_scheme` được lưu bền trong payload có cấu trúc, bản ghi cũ thì khôi phục từ dấu màu trong báo cáo cuối cùng; mẫu không hardcode màu tăng/giảm theo khu vực thị trường.
- Mức mua, cắt lỗ và mục tiêu trong ảnh chia sẻ chỉ giữ giá có thể đọc lướt hoặc `等待企稳` (chờ ổn định); điều kiện đầy đủ luôn được giữ trong báo cáo gốc.
- Khi không có chuỗi giá thật thì không vẽ nến giả; phần trên cùng chỉ giữ hiệu ứng hào quang thương hiệu không mang tính dữ liệu.
- URL, biệt danh và đường dẫn mã QR Xiaohongshu có thể được ghi đè bằng cấu hình runtime; dưới mã QR chỉ hiển thị biệt danh, không hiển thị ID dạng số. Khi để trống toàn bộ thì dùng biệt danh tích hợp sẵn `@霸天土小豆` và mã QR tích hợp sẵn trong repo. GitHub luôn hiển thị định danh repo `ZhuLinsen/daily_stock_analysis`, không tạo mã QR.
- Khi báo cáo thị trường đã trích xuất thành công các mô-đun cốt lõi thì không đính kèm lặp lại toàn bộ Markdown; các chương chi tiết bổ sung được giữ trong báo cáo gốc, ảnh chia sẻ chỉ trình bày bản tóm tắt có cấu trúc.
- Phần cuối ảnh luôn ghi chú "Nội dung do AI tạo, chỉ phục vụ nghiên cứu, không phải khuyến nghị đầu tư. Thị trường luôn có rủi ro."
