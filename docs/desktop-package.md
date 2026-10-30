# Hướng dẫn đóng gói ứng dụng desktop (Electron + React UI)

Dự án này có thể đóng gói thành ứng dụng desktop, dùng Electron làm vỏ desktop và React UI của `apps/dsa-web` làm giao diện.

## Kiến trúc

- React UI (build bằng Vite) được dịch vụ FastAPI cục bộ phục vụ
- Khi khởi động, Electron tự bật dịch vụ backend, chờ `/api/health` sẵn sàng rồi mới nạp UI
- Ở chế độ portable/cài đặt trên Windows, file cấu hình người dùng `.env` và cơ sở dữ liệu nằm cùng thư mục với exe; bản đóng gói macOS dùng thư mục dữ liệu người dùng của Electron để lưu cấu hình runtime
- Ứng dụng desktop tự chọn một cổng khả dụng trong dải `8000-8100` trên máy và đồng bộ cổng thực tế đã chọn cho backend tích hợp; ứng dụng desktop không dựa vào `WEBUI_PORT` trong `.env` để quyết định địa chỉ kết nối của cửa sổ, tránh việc người dùng đổi cổng xong mà Electron vẫn chờ cổng cũ dẫn tới hết thời gian khởi động
- Nút "Chia sẻ" của báo cáo dùng một cửa sổ Chromium ẩn có sẵn trong Electron để render HTML giới hạn do backend cục bộ xuất ra, rồi lưu thành PNG; gói cài đặt desktop không cần mang theo `wkhtmltoimage`, `markdown-to-file` hay trình duyệt Playwright.

## Phát triển cục bộ

Khởi động một lệnh (chế độ phát triển):

```bash
powershell -ExecutionPolicy Bypass -File scripts\run-desktop.ps1
```

Hoặc chạy thủ công:

1) Build React UI (xuất ra `static/`)

```bash
cd apps/dsa-web
npm install
npm run build
```

2) Khởi động ứng dụng Electron (tự bật backend)

```bash
cd apps/dsa-desktop
npm install
npm run dev
```

Lần chạy đầu tiên sẽ tự sao chép `.env.example` để tạo `.env`.

## Đóng gói (Windows)

### Điều kiện tiên quyết

- Node.js 18+
- Python 3.10+
- Bật Developer Mode của Windows (electron-builder cần tạo symbolic link)
  - Settings -> Privacy & security -> For developers -> Developer Mode

### Đóng gói một lệnh

```bash
powershell -ExecutionPolicy Bypass -File scripts\build-all.ps1
```

Script này lần lượt thực hiện:
1. Build React UI
2. Cài dependency Python
3. Đóng gói backend bằng PyInstaller
4. Đóng gói ứng dụng desktop bằng electron-builder

Gói cài đặt Windows hiện dùng quy trình cài đặt dạng wizard của NSIS, chỉ hỗ trợ cài cho người dùng hiện tại và đã tắt nâng quyền quản trị; khi cài có thể tự chọn thư mục đích (ví dụ ổ khác ổ C). Trình cài đặt dùng callback NSIS `.onVerifyInstDir` để chặn ngay ở tầng trình cài đặt việc chọn các thư mục hệ thống được bảo vệ như `Program Files`, `Windows` — khi chọn các đường dẫn này, nút "Next" sẽ tự bị vô hiệu hoá. Sau khi cài xong, ứng dụng desktop vẫn theo logic hiện có để tạo/đọc `.env`, `data/stock_analysis.db` (gồm `data/stock_analysis.db-wal` / `data/stock_analysis.db-shm`) và `logs/desktop.log` bên cạnh thư mục cài đặt. Khuyến nghị dùng thư mục cài đặt per-user mặc định. Nếu không muốn cài đặt, vẫn có thể tiếp tục phân phối gói không cần cài đặt `win-unpacked`.

## GitHub CI tự động đóng gói và phát hành Release

Repo đã hỗ trợ dùng GitHub Actions để tự động build ứng dụng desktop và tải lên GitHub Releases:

- Workflow: `.github/workflows/desktop-release.yml`
- Cách kích hoạt:
  - Tự động kích hoạt sau khi push tag ngữ nghĩa (ví dụ `v3.2.12`)
  - Kích hoạt thủ công trên trang Actions và chỉ định `release_tag`
- Sản phẩm:
  - Gói cài đặt Windows: tệp đính kèm Release và `apps/dsa-desktop/dist/` cục bộ thống nhất tên `daily-stock-analysis-windows-installer-<tag>.exe`
  - Metadata tự động cập nhật của Windows: tệp đính kèm Release giữ thêm `latest.yml` và `*.blockmap`, để bản desktop đã cài tải và kiểm tra cập nhật ở nền; người dùng thông thường không cần tải thủ công các metadata này. Sau khi tải xong, khi người dùng xác nhận "重启安装" (khởi động lại và cài đặt), ứng dụng desktop sẽ dừng backend tích hợp trước, sao lưu các file runtime, rồi chạy trình cài đặt ở chế độ im lặng.
  - Gói Windows không cần cài đặt: `daily-stock-analysis-windows-noinstall-<tag>.zip`
  - macOS Intel: `daily-stock-analysis-macos-x64-<tag>.dmg`
  - macOS Apple Silicon: `daily-stock-analysis-macos-arm64-<tag>.dmg`

### macOS báo "Ứng dụng bị hỏng, không thể mở"

DMG cho macOS hiện chưa được ký và notarize bằng chứng chỉ Apple Developer. Cấu hình build sẽ tạo rõ ràng ứng dụng unsigned, dọn chữ ký dở dang trước lần chạy đầu của sản phẩm PyInstaller, và dùng hook `afterPack` của electron-builder để dọn lại toàn bộ `.app` trước khi tạo DMG; CI cũng kiểm tra `.app` gốc của Electron và `.app` sau khi mount DMG, chặn việc phát hành lại sản phẩm có chữ ký hỏng như `code has no resources but signature indicates they must be present`. Cách xử lý này chỉ giảm nhẹ lỗi chữ ký dở dang của v3.27.0, **không giúp ứng dụng được Apple tin cậy**. Sau khi tải qua trình duyệt, macOS Gatekeeper vẫn có thể báo "không thể xác minh nhà phát triển", chặn khởi động, hoặc yêu cầu người dùng xác nhận thủ công.

Hãy kiểm tra theo thứ tự sau:

1. Chỉ tải tệp đính kèm từ [GitHub Releases](https://github.com/ZhuLinsen/daily_stock_analysis/releases) của dự án, và xác nhận kiến trúc gói cài đặt khớp với máy Mac: chip Apple (M1/M2/M3/M4, v.v.) dùng `daily-stock-analysis-macos-arm64-<tag>.dmg`, chip Intel dùng `daily-stock-analysis-macos-x64-<tag>.dmg`. Không bỏ qua Gatekeeper với gói cài đặt đăng lại từ bên thứ ba hoặc không rõ nguồn gốc.
2. Mở DMG, kéo `Daily Stock Analysis` vào "Applications" rồi thử khởi động một lần. Nếu bị chặn, vào "System Settings -> Privacy & Security", xác nhận tên ứng dụng ở mục cảnh báo bảo mật, rồi bấm "Open Anyway" và xác nhận lại theo hướng dẫn của hệ thống. Với macOS cũ hơn, mục tương ứng là "System Preferences -> Security & Privacy -> General".
3. Chỉ khi đã xác nhận gói cài đặt đến từ Release chính thức nói trên và "Open Anyway" vẫn không cho qua, hãy mở "Terminal" để xoá thuộc tính cách ly tải xuống của ứng dụng, rồi khởi động lại:

```bash
xattr -dr com.apple.quarantine "/Applications/Daily Stock Analysis.app"
open "/Applications/Daily Stock Analysis.app"
```

Nếu ứng dụng không nằm trong `/Applications`, hãy thay đường dẫn trong lệnh bằng đường dẫn `.app` thực tế. Không chạy `xattr` trên toàn bộ thư mục "Applications", cũng không chạy lệnh này với ứng dụng không rõ nguồn gốc. Các phiên bản macOS khác nhau vẫn có thể từ chối ứng dụng unsigned; xoá quarantine không đảm bảo sẽ cho qua. Muốn loại bỏ triệt để cảnh báo này về lâu dài cần đưa bước ký Apple Developer và notarization (công chứng) vào quy trình phát hành, việc này không thuộc các bước cho qua tạm thời ở trên.

Maintainer có thể dùng các lệnh sau để phân biệt "từ chối unsigned như dự kiến" với "chữ ký dở dang không được phép phát hành":

```bash
codesign -d "/Applications/Daily Stock Analysis.app"
spctl --assess --type execute --verbose=4 "/Applications/Daily Stock Analysis.app"
```

Với sản phẩm unsigned hiện tại, `codesign -d` dự kiến chứa `code object is not signed at all`, `spctl` dự kiến từ chối; nếu đầu ra là `code has no resources but signature indicates they must be present` hoặc thông tin chữ ký hỏng khác, phải coi là chặn phát hành.

Quy trình phát hành khuyến nghị:

1. Merge code vào `main`
2. Workflow tự động gắn tag tạo phiên bản (hoặc tạo tag thủ công)
3. Workflow `desktop-release` tự động build và đính kèm gói cài đặt của hai nền tảng vào GitHub Release tương ứng

## Kiểm chứng tái lập được trước khi phát hành (luồng cập nhật desktop)

Luồng tự động cập nhật của ứng dụng desktop phụ thuộc vào sản phẩm cài đặt Windows NSIS cùng metadata `latest.yml` và `*.blockmap`. CI desktop hiện chưa bao phủ luồng phát hành được của sản phẩm đóng gói `desktop-release`, nên trước khi gửi PR, khuyến nghị bổ sung kiểm chứng cục bộ như sau:

Ghi chú: danh sách này tập trung vào bản cài đặt Windows NSIS và metadata phát hành của `electron-updater`. Môi trường Linux hiện tại không thể trực tiếp tạo gói cài đặt Windows và metadata updater (`latest.yml` / `*.blockmap`); các luồng này cần được rà soát lại trên runner phát hành Windows hoặc máy Windows.

Nếu không thể hoàn tất kiểm chứng trên trong môi trường không phải Windows, hãy ghi rõ trong phần nghiệm thu của PR người rà soát luồng phát hành Windows, khung thời gian rà soát và kết quả kiểm tra sản phẩm `desktop-release` (tính nhất quán phiên bản và khả năng tải về giữa release/tag với `daily-stock-analysis-windows-installer-<tag>.exe`, `latest.yml`, `*.blockmap`).

1. Build sản phẩm tĩnh của Web trước (cửa sổ chính và lối vào trang cài đặt của ứng dụng desktop phụ thuộc vào nó)

```bash
cd apps/dsa-web
npm ci
npm run lint
npm run build
```

2. Quay lại ứng dụng desktop, cài đủ dependency, chạy unit test preload, rồi đóng gói Electron

```bash
cd ../dsa-desktop
npm ci
npm test
npm run build
```

Trong môi trường rà soát phát hành Windows, có thể chạy thêm:

```powershell
./scripts/verify-desktop-updater-artifacts.ps1 -ReleaseTag v$(node -p "require('./apps/dsa-desktop/package.json').version")
```

> Nếu dự kiến môi trường chạy hiện tại không hỗ trợ tạo trình cài đặt Windows NSIS, hãy ghi rõ giới hạn nền tảng trong ghi chú bàn giao và yêu cầu người rà soát luồng phát hành Windows được chỉ định bổ sung kiểm chứng này.

3. Kiểm tra metadata cập nhật đã được tạo hay chưa

```bash
ls -1 dist | sort
ls -1 dist/*.yml dist/*.blockmap 2>/dev/null || true
```

4. Bắt buộc đối chiếu phiên bản với tệp đính kèm phát hành (có thể rà soát trên môi trường Windows hoặc runner tạo được sản phẩm NSIS)

```bash
RELEASE_TAG="v$(node -p \"require('./package.json').version\")"
REPO="ZhuLinsen/daily_stock_analysis"

for f in dist/*latest.yml dist/*.blockmap dist/daily-stock-analysis-windows-installer-*.exe; do
  [ -f \"$f\" ] && echo \"[FOUND] $f\"
done

if [ -f dist/latest.yml ]; then
  echo \"---- Đoạn phiên bản trong latest.yml ----\"
  grep -E \"^version:|^files:|^sha512:\" dist/latest.yml
fi

echo \"---- Danh sách Release (kiểm tra thủ công)----\"
echo \"Release Tag: $RELEASE_TAG\"
echo \"Địa chỉ Release: https://github.com/$REPO/releases/tag/$RELEASE_TAG\"
echo \"Cần kiểm tra file đính kèm có gồm:\"
echo \"- daily-stock-analysis-windows-installer-*.exe\"
echo \"- latest.yml\"
echo \"- *.blockmap\"
echo \"và đảm bảo version trong latest.yml khớp phiên bản ngữ nghĩa của tag, path/url khớp tên file cài đặt đính kèm\"
```

5a. "Đầu ra có thể rà soát" nên ghi lại trong mô tả PR (Windows):

```bash
echo "release-tag=${RELEASE_TAG}"
echo "latest.yml version:"
grep -E "^version:" dist/latest.yml
echo "latest.yml files:"
sed -n '1,80p' dist/latest.yml
echo "packaging artifacts:"
ls -1 dist/*.yml dist/*.blockmap dist/*installer*.exe 2>/dev/null | sort
```

Danh sách rà soát luồng phát hành Windows (đội phát hành/maintainer thực hiện sau PR):

- Số phiên bản của release/tag và `daily-stock-analysis-windows-installer-<tag>.exe` khớp nhau;
- `latest.yml`, `daily-stock-analysis-windows-installer-<tag>.exe`, `*.blockmap` cùng xuất hiện dưới cùng một tag và tải về được;
- `version` trong `latest.yml` khớp ngữ nghĩa với Release tag (so sánh sau khi bỏ tiền tố `v`), và `path` / `files.url` khớp với tên tệp đính kèm gói cài đặt;
- Nếu thiếu các file trên hoặc `release-tag` không khớp, cần đánh dấu là chặn và bổ sung quy trình đóng gói `desktop-release`.

5. Tính nhất quán giữa sản phẩm Windows/NSIS và tệp đính kèm phát hành cần được kiểm chứng thủ công trên môi trường Windows (có thể kích hoạt quy trình phát hành bằng tay), và sau khi nâng cấp cần đối chiếu việc giữ lại các file runtime:

   1. Trước và sau khi cài, ghi lại SHA256 của `.env`, `data/stock_analysis.db`, `data/stock_analysis.db-wal`, `data/stock_analysis.db-shm`, `logs/desktop.log` trong thư mục cài đặt;
   2. Xác nhận sau lần khởi động kế tiếp của ứng dụng desktop, các file trên vẫn tồn tại và khớp với bản ghi trước khi cài;
   3. Nếu không khớp, có thể sau khi thoát ứng dụng kiểm tra xem `.dsa-desktop-update-backup` trong thư mục dữ liệu người dùng đã được dọn sạch chưa, và kết hợp log mới nhất để lần theo nguyên nhân.

Trên nền tảng Windows, khuyến nghị chạy bằng PowerShell:

```bash
Get-FileHash .env,data\\stock_analysis.db,data\\stock_analysis.db-wal,data\\stock_analysis.db-shm,logs\\desktop.log -Algorithm SHA256
```

Ghi chú: trước bước "重启安装" (khởi động lại và cài đặt) của bản cài Windows NSIS, ứng dụng đã dừng backend tích hợp, sao lưu các file runtime nói trên bên cạnh thư mục cài đặt, và chạy trình cài đặt cập nhật ở chế độ im lặng, nhằm tránh việc wizard cài đặt ghi đè trước tiến trình desktop vẫn đang chạy, đồng thời giảm rủi ro mất file trong quá trình cập nhật; nếu khôi phục thất bại, ứng dụng desktop sẽ hiển thị lỗi cài đặt cập nhật và giữ đường dẫn tải thủ công để xử lý quay lui. Lần sửa này chỉ thay đổi luồng cài đặt cập nhật trên Windows và cách xử lý vòng đời tiến trình backend tích hợp, không liên quan tới ngữ nghĩa lưu cài đặt, chiến lược dọn dẹp runtime của model hay hành vi di chuyển cấu hình.

### Đóng gói từng bước

1) Build React UI

```bash
cd apps/dsa-web
npm install
npm run build
```

2) Đóng gói backend Python bằng các script hiện có

- Windows:

```bash
powershell -ExecutionPolicy Bypass -File scripts\build-backend.ps1
```

- macOS:

```bash
bash scripts/build-backend-macos.sh
```

Script cài dependency rồi chạy PyInstaller (thu thập dữ liệu `litellm` / `tiktoken`). Sau khi build, file thực thi đóng băng được kiểm tra import `orjson`, số lượng chiến lược trong `strategies/` và tham chiếu static asset. Các bước thu thập engine lọc cổ phiếu, Futu SDK và dữ liệu AkShare đã bị gỡ cùng với các tính năng/nguồn tương ứng; job CI `desktop-futu-package-*` cũng đã bị xoá.

3) Đóng gói ứng dụng desktop Electron

```bash
cd apps/dsa-desktop
npm install
npm run build
```

Sản phẩm đóng gói nằm ở `apps/dsa-desktop/dist/`. Trình cài đặt Windows sẽ tạo `daily-stock-analysis-windows-installer-<tag>.exe`, có thể chọn thư mục cài đặt trong wizard.

## Cấu trúc thư mục

Ở chế độ gói cài đặt Windows, trình cài đặt chỉ hỗ trợ cài cho người dùng hiện tại và đã tắt nâng quyền quản trị, người dùng có thể chọn thư mục cài đặt trong wizard; trình cài đặt sẽ chặn ở tầng trình cài đặt việc chọn các thư mục hệ thống được bảo vệ như `Program Files`, `Windows` (khi chọn, nút "Next" tự bị vô hiệu hoá). Sau khi cài xong, ứng dụng sẽ tạo/đọc `.env`, `data/stock_analysis.db` (gồm `data/stock_analysis.db-wal` / `data/stock_analysis.db-shm`) và `logs/desktop.log` bên cạnh thư mục cài đặt. Hãy giữ vị trí cài đặt per-user mặc định hoặc chọn một thư mục khác mà người dùng có quyền ghi.

Ở chế độ không cần cài đặt `win-unpacked`, cấu trúc thư mục như sau:

```
win-unpacked/
  Daily Stock Analysis.exe    <- nhấp đúp để khởi động
  .env                        <- file cấu hình người dùng (tự tạo ở lần khởi động đầu)
  data/
    stock_analysis.db         <- file chính của cơ sở dữ liệu
    stock_analysis.db-wal     <- file nhật ký WAL (sao lưu/khôi phục khi cập nhật)
    stock_analysis.db-shm     <- file meta dùng chung của WAL (sao lưu/khôi phục khi cập nhật)
  logs/
    desktop.log               <- log runtime
  resources/
    .env.example              <- mẫu cấu hình
    backend/
      stock_analysis.exe      <- dịch vụ backend
```

## Giải thích file cấu hình

- `.env` của ứng dụng desktop Windows nằm cùng thư mục với exe
- `.env`, `data/` và `logs/` của bản đóng gói macOS nằm trong thư mục dữ liệu người dùng của Electron, tránh bị mất khi thay `.app`
- Lần khởi động đầu tự sao chép từ `.env.example` để tạo
- Khi nâng cấp từ phiên bản cũ, nếu `.env`, `data/stock_analysis.db` hoặc file log bên trong gói `.app` cũ vẫn truy cập được, phiên bản mới sẽ tự di chuyển chúng sang thư mục dữ liệu người dùng khi file đích chưa tồn tại; file đích đã có sẽ không bị ghi đè
- Người dùng cần sửa `.env` để cấu hình các mục sau:
  - `GEMINI_API_KEY` hoặc `OPENAI_API_KEY`: bắt buộc cho phân tích AI
  - `STOCK_LIST`: danh sách cổ phiếu theo dõi (phân tách bằng dấu phẩy)
  - Các cấu hình tuỳ chọn khác tham khảo `.env.example`

### Sao lưu / khôi phục cấu hình `.env`

- Cả WebUI lẫn ứng dụng desktop đều thấy nút `Xuất .env` và `Nhập .env` tại `Cài đặt hệ thống -> Sao lưu cấu hình`
- WebUI khi không chạy trong desktop cần bật xác thực quản trị và đăng nhập trước; khi chưa bật xác thực, các nút bị vô hiệu hoá và API trả về `403`
- `Xuất .env` xuất file sao lưu `.env` **đã lưu** hiện tại; bản nháp cục bộ trên trang chưa bấm "Lưu cấu hình" sẽ không được xuất
- `Nhập .env` đọc các cặp khoá-giá trị trong file sao lưu và gộp vào cấu hình hiện tại, sau khi nhập sẽ kích hoạt nạp lại cấu hình ngay
- Nhập là "ghi đè theo khoá" chứ không phải thay toàn bộ file: khoá xuất hiện trong file sao lưu sẽ ghi đè giá trị hiện tại, khoá không xuất hiện giữ nguyên
- Nếu trang hiện tại còn bản nháp chưa lưu, trước khi nhập sẽ hỏi xác nhận, tránh trộn lẫn bản nháp cục bộ với cấu hình đã lưu
- Khi Web mặc định `ADMIN_AUTH_ENABLED=false`, trang cài đặt hiển thị nút ở trạng thái vô hiệu hoá và nhắc bật xác thực quản trị trước; ứng dụng desktop không bị cấu hình này ảnh hưởng, vẫn dùng trực tiếp được khả năng sao lưu/khôi phục cấu hình.

> Khuyến nghị: người dùng macOS nâng cấp từ phiên bản cũ vẫn nên chạy `Xuất .env` một lần trước khi nâng cấp để phòng hờ; nếu `.app` cũ đã bị thay toàn bộ, các file cũ trong gói không thể tự khôi phục, chỉ có thể nhập lại từ bản sao lưu.

### Thông tin phiên bản trên trang cài đặt

- "Phiên bản ứng dụng máy tính" trong `Cài đặt hệ thống -> Thông tin phiên bản` do `app.getVersion()` của tiến trình chính Electron cung cấp, và được expose cho frontend qua preload bridge
- Chế độ phát triển `npm run dev` và chế độ đóng gói `npm run build` / gói cài đặt đều dùng chung một luồng chèn phiên bản, không còn duy trì số phiên bản hardcode riêng trong `preload.js`
- `README.md` tiếp tục giữ hướng dẫn cài đặt và chạy; các chi tiết runtime như thế này của ứng dụng desktop được duy trì tập trung trong tài liệu chuyên đề này, tránh tài liệu nhập môn phình to

### Truy cập WebUI của ứng dụng desktop Windows qua mạng LAN

- Ứng dụng desktop mặc định vẫn dùng `WEBUI_HOST=127.0.0.1` chỉ cho phép truy cập từ máy này, tránh vô tình để lộ dịch vụ backend sau khi cài
- Nếu muốn các thiết bị khác trong cùng mạng LAN truy cập, đặt `WEBUI_HOST=0.0.0.0` trong `.env` của ứng dụng desktop hoặc tại `Cài đặt hệ thống -> Địa chỉ WebUI`, lưu rồi khởi động lại ứng dụng desktop
- Ứng dụng desktop tự chọn cổng khả dụng trong `8000-8100` và truyền cho backend; thường vẫn là `8000`, nếu cổng bị chiếm, có thể xem `Using port ...` và `Backend launch command=...` trong `logs/desktop.log`
- Windows Firewall hoặc security group của máy chủ vẫn cần mở cổng lắng nghe thực tế; trước khi mở ra bên ngoài, khuyến nghị bật đồng thời `ADMIN_AUTH_ENABLED`
- Ngay cả khi backend bind `0.0.0.0`, bản thân cửa sổ desktop vẫn dùng địa chỉ truy cập được từ máy này để kiểm tra sức khoẻ và nạp trang

### Nhắc nhở cập nhật ứng dụng desktop

- Sau khi giao diện chính nạp xong, ứng dụng kiểm tra ở nền bản chính thức mới nhất trên GitHub Releases và so sánh phiên bản ngữ nghĩa với `app.getVersion()` hiện tại
- Bản cài Windows NSIS tự tải phiên bản mới qua nguồn cập nhật GitHub tích hợp; tải xong sẽ bật nhắc nhở một lần, người dùng xác nhận thì khởi động lại im lặng và cài đặt
- Cài đặt im lặng khi tự động cập nhật dùng lại thư mục cài đặt hiện tại; nếu lúc cài người dùng chọn thư mục không mặc định hoặc thư mục có dấu cách, các lần tự động cập nhật sau vẫn ghi đè vào cùng thư mục
- Runtime desktop hiển thị lối vào cập nhật ở góc trên bên phải toàn cục, cho phép xem trạng thái, kiểm tra thủ công, mở trang Release hoặc thực hiện "重启安装" (khởi động lại và cài đặt) sau khi bản cập nhật đã tải xong; WebUI trên trình duyệt thông thường không hiển thị lối vào này
- Khu vực "Cập nhật ứng dụng máy tính" trong `Cài đặt hệ thống -> Thông tin phiên bản` vẫn dùng được làm lối vào chi tiết và phương án dự phòng; lối vào toàn cục và trang cài đặt dùng chung một trạng thái cập nhật, khi đang kiểm tra, đang tải hoặc đang cài thì lối vào ở cả hai phía đều bị vô hiệu hoá, không phát lại yêu cầu kiểm tra thủ công
- Đường kiểm tra thủ công ở tiến trình chính cũng có chống lặp in-flight, tránh gửi đồng thời nhiều request tới GitHub Releases
- Gói Windows không cần cài đặt, chế độ phát triển và macOS DMG vẫn giữ đường tương thích "nhắc nhở + chuyển tới trang tải", không chặn việc khởi động ứng dụng desktop vì lỗi mạng
- Khi kiểm tra phiên bản thất bại, GitHub API hết thời gian, thiếu metadata cập nhật hoặc tải/cài đặt bất thường, lỗi sẽ được ghi vào `logs/desktop.log`, và trạng thái lỗi được hiển thị khi kiểm tra thủ công ở trang cài đặt hoặc lối vào góc trên bên phải

## Câu hỏi thường gặp

### Sau khi khởi động cứ hiển thị "Preparing backend..."

1. Kiểm tra `logs/desktop.log` để xem thông tin lỗi
2. Xác nhận file `.env` tồn tại và cấu hình đúng
3. Xác nhận các cổng 8000-8100 không bị chiếm; ứng dụng desktop tự chọn một cổng khả dụng trong số đó, không cần sửa `WEBUI_PORT` thủ công qua `.env`
4. Nếu log cho thấy cổng Electron đang chờ khác với cổng backend thực sự lắng nghe, ưu tiên nâng cấp lên phiên bản có bản sửa đồng bộ cổng của ứng dụng desktop

### Backend khởi động báo ModuleNotFoundError

PyInstaller thiếu module khi đóng gói, cần bổ sung đồng thời `--hidden-import` trong script build backend của cả Windows và macOS, và chạy kiểm tra import runtime trên sản phẩm đóng băng. Script hiện tại cài, đóng băng và dò rõ ràng `orjson` mà đường chạy LiteLLM cần; nếu log chứa `No module named 'orjson'`, hãy nâng cấp lên phiên bản đã sửa và build lại, không được chỉ cài dependency thủ công vào thư mục đã phát hành.

### UI hiển thị trắng

Xác nhận `static/index.html` tồn tại; nếu không có, cần build lại React UI.

### Di chuyển cấu hình sau khi nâng cấp trên macOS

Phiên bản cũ từng ghi `.env` runtime, cơ sở dữ liệu và log bên trong gói `.app`. Phiên bản mới chuyển sang dùng thư mục dữ liệu người dùng của Electron, và di chuyển một lần khi các file trong gói `.app` cũ vẫn truy cập được. Quy tắc di chuyển là "chỉ sao chép khi đích chưa tồn tại", tránh ghi đè cấu hình người dùng đã lưu trong phiên bản mới.

Nếu `.app` cũ đã bị thay toàn bộ, `.env` trong gói cũ không thể được phiên bản mới tự khôi phục. Khi đó có thể dùng file `.env` đã xuất trước khi nâng cấp để nhập thủ công tại `Cài đặt hệ thống -> Sao lưu cấu hình`; sau khi di chuyển hoặc cấu hình lại một lần, các phiên bản sau sẽ tiếp tục dùng thư mục dữ liệu người dùng, không còn bị mất khi thay `.app`.

## Phân phối cho người dùng

Hiện có hai cách phân phối trên Windows:

1. Gói cài đặt: phân phối `daily-stock-analysis-windows-installer-<tag>.exe` trong `apps/dsa-desktop/dist/`, người dùng có thể tự chọn thư mục đích khi cài
2. Gói không cần cài đặt: nén toàn bộ thư mục `apps/dsa-desktop/dist/win-unpacked/` rồi gửi cho người dùng

Khi dùng gói không cần cài đặt `win-unpacked`, người dùng chỉ cần:

1. Giải nén thư mục
2. Sửa `.env` để cấu hình API Key và danh sách cổ phiếu
3. Nhấp đúp `Daily Stock Analysis.exe` để khởi động
