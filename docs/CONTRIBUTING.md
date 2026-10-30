# Hướng dẫn đóng góp

Cảm ơn bạn đã quan tâm đến dự án! Chúng tôi hoan nghênh mọi hình thức đóng góp.

## 🐛 Báo lỗi (Bug)

1. Tìm kiếm trong [Issues](https://github.com/ZhuLinsen/daily_stock_analysis/issues) trước để xác nhận vấn đề chưa được báo cáo
2. Dùng mẫu Bug Report để tạo Issue mới
3. Cung cấp chi tiết các bước tái hiện và thông tin môi trường

## 💡 Đề xuất tính năng

1. Tìm kiếm trong Issues trước để xác nhận đề xuất chưa được nêu ra
2. Dùng mẫu Feature Request để tạo Issue mới
3. Mô tả chi tiết tình huống sử dụng và tính năng mong muốn

## 🔧 Gửi mã nguồn

### Môi trường phát triển

```bash
# Clone repository
git clone https://github.com/ZhuLinsen/daily_stock_analysis.git
cd daily_stock_analysis

# Tạo môi trường ảo
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Cài đặt phụ thuộc
pip install -r requirements.txt

# Cấu hình biến môi trường
cp .env.example .env
```

### Quy trình gửi đóng góp

1. Fork repository này
2. Tạo nhánh tính năng: `git checkout -b feature/your-feature`
3. Commit thay đổi: `git commit -m 'feat: add some feature'`
4. Push nhánh: `git push origin feature/your-feature`
5. Tạo Pull Request

### Quy ước commit

Tuân theo quy ước [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: Tính năng mới
fix: Sửa lỗi (Bug)
docs: Cập nhật tài liệu
style: Định dạng mã (không ảnh hưởng chức năng)
refactor: Tái cấu trúc
perf: Tối ưu hiệu năng
test: Liên quan đến kiểm thử
chore: Liên quan đến build/công cụ
```

Ví dụ:
```
feat: thêm hỗ trợ lệnh slash cho Discord
fix: sửa logic thử lại khi bị giới hạn tốc độ 429
docs: cập nhật hướng dẫn triển khai trong README
```

### Quy ước mã nguồn

- Mã Python tuân theo PEP 8
- Hàm và lớp cần có docstring
- Thêm chú thích cho logic quan trọng
- Tính năng mới cần cập nhật tài liệu liên quan

### Kiểm tra tự động CI

Sau khi gửi PR, CI sẽ tự động chạy các kiểm tra sau:

Khi chỉ sửa `docs/**` thông thường, Markdown không thuộc nhóm quản trị hoặc `LICENSE`, CI giữ lại bước phát hiện thay đổi gọn nhẹ, kiểm tra quản trị và tổng hợp cổng kiểm tra (gate), nhưng bỏ qua 3 shard kiểm thử backend, Docker, Web và đóng gói desktop. Các tài liệu hợp đồng, đặc tả API tĩnh và Markdown fixture được kiểm thử offline đọc trực tiếp vẫn kích hoạt kiểm thử backend. Các tài sản quản trị như `AGENTS.md`, `.github/instructions/**`, `.claude/skills/**` vẫn được `ai-governance` kiểm tra; các tệp văn bản ảnh hưởng đến lúc chạy như cấu hình, phụ thuộc, workflow vẫn chạy đầy đủ các kiểm tra tương ứng.

| Mục kiểm tra | Mô tả | Bắt buộc đạt |
|--------|------|:--------:|
| backend-gate | `scripts/ci_gate.sh` (py_compile + lỗi nghiêm trọng của flake8 + script cốt lõi cục bộ + pytest offline) | ✅ |
| docker-build | Build Docker image và smoke test import các mô-đun then chốt | ✅ |
| web-gate | Chạy `npm run lint` + `npm run build` khi frontend thay đổi | ✅ (khi được kích hoạt) |
| pr-review | Tạm dừng tự động kích hoạt theo PR, chỉ giữ lại việc maintainer chạy thủ công theo số PR qua `workflow_dispatch`; đọc metadata và diff của PR qua GitHub API, không checkout hay thực thi mã của PR từ fork | ❌ (mục hỗ trợ) |
| network-smoke | Chạy định kỳ/thủ công `pytest -m network` + `python main.py --stocks HPG --no-market-review --no-notify` (không chặn) | ❌ (mục quan sát) |

**Chạy kiểm tra cục bộ:**

```bash
# backend gate (khuyến nghị)
pip install -r requirements.txt
pip install flake8 pytest
./scripts/ci_gate.sh

# Frontend gate (nếu có sửa apps/dsa-web)
cd apps/dsa-web
npm ci
npm run lint
npm run build
```

## 📋 Hướng đóng góp ưu tiên

Xem [README](../README.md) để nắm các năng lực cốt lõi và điểm vào chính hiện tại của dự án:

- 🔔 Kênh thông báo mới
- 🤖 Hỗ trợ mô hình AI mới (GPT-4, Claude)
- 📊 Tích hợp nguồn dữ liệu mới
- 🐛 Sửa lỗi và tối ưu hiệu năng
- 📖 Hoàn thiện và dịch tài liệu

## ❓ Giải đáp thắc mắc

Nếu có bất kỳ câu hỏi nào, bạn có thể:
- Tạo Issue để thảo luận
- Xem các Issue và Discussion đã có

Một lần nữa cảm ơn sự đóng góp của bạn! 🎉
