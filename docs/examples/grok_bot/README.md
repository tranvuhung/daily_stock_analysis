# Ví dụ Skill cho Grok Bot

Gói Skill tối thiểu dành cho [Grok Bot](https://x.ai/bot) ra mắt 2026-08-11. Chỉ gọi REST sẵn có của DSA, không đưa vào API, biến môi trường hay MCP server mới.

Sao chép [`SKILL.md`](SKILL.md) vào thư mục Skills của Bot, đặt `DSA_BASE_URL` (ví dụ `http://127.0.0.1:8000`), và trước đó cho DSA chạy lâu dài bằng `python main.py --serve-only` hoặc Docker.

Ranh giới đầy đủ, DecisionSignal Routine và giới hạn xác thực xem tại [Tích hợp Grok Bot](../../grok-bot-integration.md). Người dùng openclaw xem [openclaw Skill](../../openclaw-skill-integration.md), hợp đồng giống nhau.
