# Hướng dẫn cấu hình nhà cung cấp LLM

Tài liệu này dành cho người dùng cấu hình lần đầu, giải thích cách chọn phương thức cấu hình LLM, cách ánh xạ các preset trong mục «Mô hình AI» của trang cài đặt Web sang `.env` / GitHub Actions, và cách xử lý các lỗi kiểm tra thường gặp.

> Trang này không đưa vào provider bên ngoài, tên mô hình hay hành vi tương thích Base URL mới nào; chỉ tổng hợp tài liệu tham khảo cấu hình và nguồn chính thức. Khả năng tương thích thực tế vẫn căn cứ vào dependency runtime hiện tại của repo và kết quả kiểm thử.

> - Nền tảng runtime: `requirements.txt` hiện khoá `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`; ngữ nghĩa tương thích căn cứ vào cách triển khai trong ràng buộc phiên bản này.
> - Vòng kiểm chứng: regression của luồng cấu hình hệ thống xem `tests/test_system_config_service.py` và `tests/test_system_config_api.py`; regression tương tác của trang cấu hình phía `Web` xem các test case component hiện có.
> - Đường lùi: giữ nguyên biến cũ, không tự động migrate; có thể rollback bằng cách xuất bản sao lưu từ Web/desktop rồi gọi `POST /api/v1/system/config/import`, hoặc khôi phục thủ công các cấu hình `LLM_*` / `LITELLM_*` / `AGENT_*` / `VISION_MODEL` trước đó.

Mô hình khả dụng thực tế, hạn mức, giới hạn khu vực và giá cả căn cứ vào console của từng nhà cung cấp; nếu lấy danh sách mô hình thất bại, có thể nhập tên mô hình thủ công trên Web. Các nhãn năng lực provider, liên kết nguồn chính thức và lưu ý cấu hình hiển thị trên trang cài đặt Web đến từ provider template tĩnh, chỉ dùng để tham khảo cấu hình, không có nghĩa là năng lực runtime đã được kiểm chứng.

## Chọn phương thức cấu hình trước

| Phương thức | Phù hợp với ai | Biến chính | Ghi chú |
| --- | --- | --- | --- |
| Legacy tối giản | Người chỉ muốn nhanh chóng chạy được một mô hình | `LITELLM_MODEL` + provider key tương ứng | Ít biến nhất, phù hợp để bắt đầu nhanh ở máy cục bộ; không phù hợp với fallback phức tạp. |
| Channels | Người cần nhiều provider, nhiều key hoặc fallback | `LLM_CHANNELS` + `LLM_<CHANNEL>_*` | Đường mặc định được khuyến nghị; trang cài đặt Web cũng lưu cấu hình ở tầng này. |
| YAML | Người quen với routing, cân bằng tải và gateway doanh nghiệp của LiteLLM | `LITELLM_CONFIG` / `LITELLM_CONFIG_YAML` | Ưu tiên cao nhất; một khi có hiệu lực hợp lệ, Channels và legacy không còn tham gia request lần đó. |

Thứ tự ưu tiên giữ nguyên: `LITELLM_CONFIG` / `LITELLM_CONFIG_YAML` > `LLM_CHANNELS` > legacy provider keys. P4 chỉ bổ sung tài liệu, không migrate, không xoá trắng, không âm thầm ghi đè cấu hình cũ.

Cấu hình generation backend là hợp đồng lựa chọn runtime ở tầng ngoài hơn. Phase 4 hỗ trợ `GENERATION_BACKEND=litellm|codex_cli|claude_code_cli|opencode_cli`, nhưng backend CLI cục bộ không phải LiteLLM provider; đừng cấu hình thành `LITELLM_MODEL=codex_cli/...`, `LITELLM_MODEL=claude_code_cli/...` hay `LITELLM_MODEL=opencode_cli/...`. Preset `codex_cli` dùng `codex --ask-for-approval never exec --sandbox read-only --output-last-message <temp-file> -`, cố định chính sách phê duyệt không cần người trực và giữ ranh giới chỉ đọc; preset `claude_code_cli` dùng `claude --safe-mode --tools "" --disallowedTools "mcp__*" --strict-mcp-config --no-session-persistence --output-format json -p <static instruction>`, toàn bộ DSA prompt đi qua stdin, và chỉ trích văn bản cuối cùng từ trường `result/success` của JSON envelope, căn cứ tham số xem [Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference); preset `opencode_cli` dùng `opencode --pure run --format json [--model <OPENCODE_CLI_MODEL>] <static instruction> --file <temp prompt file>`, chỉ thêm `--model` khi cấu hình tường minh `OPENCODE_CLI_MODEL`, toàn bộ DSA prompt đi qua file tạm có kiểm soát quyền, và chỉ trích văn bản cuối cùng từ đầu ra JSON event text không có sự kiện công cụ, căn cứ tham số xem [OpenCode CLI reference](https://opencode.ai/docs/cli), ngữ nghĩa gộp cấu hình xem [OpenCode config reference](https://opencode.ai/docs/config). stdout/stderr chẩn đoán cùng với phản hồi cuối cùng chịu chung giới hạn tổng `GENERATION_BACKEND_MAX_OUTPUT_BYTES`, vượt giới hạn sẽ trả về `output_too_large` có cấu trúc. Giá trị rỗng `GENERATION_FALLBACK_BACKEND=` trong `.env` cục bộ sẽ tắt fallback ở cấp backend; khi không cấu hình thì mặc định fallback về `litellm`; workflow GitHub Actions mặc định khi không cấu hình biến này sẽ dùng tường minh `litellm`, nếu muốn tắt fallback có thể đặt bằng chính primary backend để đi vào nhánh self no-op. Gọi công cụ của Agent vẫn dùng LiteLLM; trang cài đặt Web chỉ hiển thị `AGENT_GENERATION_BACKEND=auto|litellm`, tự viết tay `codex_cli|claude_code_cli|opencode_cli` sẽ không bật text-only Agent mode mà chỉ trả về chẩn đoán unsupported tool-calling rõ ràng.

API trạng thái generation backend và panel Web hiển thị tách biệt kiểm tra nhẹ và smoke test: kiểm tra nhanh chỉ đọc `.env` đã lưu, giá trị dự phòng runtime và bản nháp hiện tại, không ghi cấu hình, không reload runtime, cũng không gửi request mô hình thật; chỉ JSON smoke test mới dùng JSON prompt và schema cố định để gửi request thật. `health_status` và `last_error_code/message` là kết quả tính toán của lần này, không biểu thị lỗi gần nhất trong lịch sử. `supports_tools=false` của preset CLI cục bộ chỉ có nghĩa là không hỗ trợ luồng gọi công cụ DSA Agent, không có nghĩa là không dùng được cho sinh văn bản thông thường.

Phase 6a Tool Surface là bề mặt công cụ nội bộ duy nhất của AgentBackend: thống nhất DSA tool schema, public descriptor, MCP-compatible descriptor, scope guard, lỗi có cấu trúc, tóm tắt kiểm toán và chẩn đoán đã che thông tin nhạy cảm. Lời gọi công cụ thuộc phạm vi cổ phiếu (stock-scoped) phải truyền tường minh `ToolAccessContext.stock_scope`; công cụ có tham số `stock_code` mà không khai báo stock scope sẽ fail-closed. Codex App Server adapter của Phase 6 chỉ thực thi công cụ qua Tool Surface này; nó không coi generation backend `codex_cli`, MCP server, SDK hay fallback văn bản cuối cùng là gọi công cụ Agent thành công.

## Ranh giới hỏi cổ phiếu với Codex App Server

`AGENT_BACKEND=codex_app_server` là cách chạy thử nghiệm cho Chat hỏi cổ phiếu hiện có, không phải kênh mô hình provider mới, cũng không thay đổi `GENERATION_BACKEND`. Sau khi chọn trên Web tại «Cài đặt → Agent → Phương thức sinh nội dung khi hỏi cổ phiếu», bắt buộc dùng `AGENT_ARCH=single` và giới hạn thời gian tổng lớn hơn 0. Trang cài đặt chỉ kiểm tra xem cấu hình, lệnh Codex và giao thức App Server cần thiết có cho phép thử hay không; sau khi lưu người dùng có thể đặt câu hỏi ngay, câu hỏi đầu tiên chính là lần thực thi thật đầu tiên. `auto` (khuyến nghị) và `litellm` luôn giữ nguyên đường hỏi cổ phiếu LiteLLM ban đầu.

- DSA dùng JSONL stdio, ephemeral thread và experimental dynamic tools của [Codex App Server v2](https://developers.openai.com/codex/app-server/), đồng thời xử lý huỷ Chat qua `turn/interrupt`. Phiên bản nghiệm thu ngày 2026-07-15 là `codex-cli 0.144.3`, không dựa vào đó để hardcode phiên bản tối thiểu.
- Codex phải được cài đặt và đăng nhập trên thiết bị chạy backend DSA; DSA không đọc hay lưu thông tin xác thực của Codex. PATH và trạng thái đăng nhập của Docker, máy chủ từ xa và Desktop độc lập với nhau.
- Phase 6 Codex App Server Agent hiện hỗ trợ backend DSA trên macOS, Linux và chạy hoàn toàn trong WSL, tạm chưa hỗ trợ Windows gốc; điều này không ảnh hưởng đến việc Phase 2 `codex_cli` GenerationBackend hỗ trợ Windows.
- Codex hiện chỉ mở truy vấn chỉ đọc cho ngữ cảnh phân tích đã lưu, tổng hợp backtest toàn cục và tổng hợp backtest chiến lược; kỳ này chỉ kiểm chứng vòng khép kín tiến trình độc lập, dừng, timeout và thu hồi của ba công cụ này. Giá realtime, tin tức, điểm nóng thị trường, tính lại chỉ báo kỹ thuật, chi tiết backtest từng mã và công cụ danh mục chưa nằm trong phạm vi kiểm chứng kỳ này nên sẽ không được mở cho Codex; khi cần các năng lực này hãy chọn «Mô hình mặc định». Mã cổ phiếu tường minh hoặc mã khớp duy nhất trên Web chỉ thiết lập phạm vi cổ phiếu cho công cụ ngữ cảnh phân tích lịch sử đã mở; các trường hợp mơ hồ như trùng tên giữa các thị trường sẽ không bị đoán.
- Nén lịch sử hỏi cổ phiếu bằng LLM chỉ dùng cho «Mô hình mặc định». Codex luôn dùng 20 lượt hội thoại gần nhất mà người dùng thấy được, không gọi `AGENT_LITELLM_MODEL` để tạo tóm tắt; cấu hình nén người dùng đã lưu sẽ được giữ lại và tiếp tục có hiệu lực khi chuyển về mô hình mặc định.
- Hiện chỉ hỗ trợ Chat single-agent, không hỗ trợ Codex Multi Agent / Codex Deep Research; Multi Agent và Deep Research hiện có của LiteLLM không bị ảnh hưởng.
- cheap status không gửi request mô hình, chỉ kiểm tra năng lực schema của App Server mà đường production phụ thuộc và không ràng buộc một phiên bản tối thiểu tuỳ tiện. `scripts/codex_app_server_gate_a.py` trong repo chỉ dùng cho người bảo trì nghiệm thu tính khả thi, không phải nút trên trang cài đặt hay API production; câu hỏi thật đầu tiên của người dùng thông thường chính là lần thực thi thật đầu tiên.
- Khi người dùng dừng hỏi cổ phiếu với Codex, Web sẽ hiển thị "Đang dừng" trước; backend ngắt Codex turn, đồng thời kết thúc và thu hồi các tiến trình công cụ chạy độc lập của lượt này. Chỉ khi cả Codex và tiến trình công cụ đều đã thoát, request SSE ban đầu mới trả về trạng thái cuối "Đã dừng". Timeout và client ngắt kết nối tuân theo cùng ranh giới dọn dẹp, sẽ không coi tác vụ vẫn đang chạy nền là đã kết thúc. Hành vi Agent LiteLLM mặc định giữ nguyên.
- Trạng thái cơ bản chỉ biểu thị máy này "có thể thử", không kiểm tra đăng nhập, mô hình hay vòng khép kín công cụ thật, cũng không cache bằng chứng thành công. Chat chính thức do server chọn backend thực tế; sau khi chuẩn bị ngữ cảnh và lưu tin nhắn người dùng xong mới phát sự kiện `accepted` duy nhất, rồi mới khởi động mô hình. Trước `accepted`, Web giữ lại đầu vào, phạm vi cổ phiếu, ngữ cảnh hỏi tiếp và lựa chọn kỹ năng, và dùng `accepted.backend` để quyết định cách dừng. Đầu ra tích luỹ, sự kiện và lời gọi công cụ của Codex đều chịu ràng buộc ngân sách của cả lượt, số lần gọi công cụ dùng theo `AGENT_MAX_STEPS`.
- Codex không phải mô hình offline; mã cổ phiếu, tin tức, ngữ cảnh danh mục và kết quả công cụ đã che thông tin nhạy cảm có thể được xử lý bởi dịch vụ mà Codex tự cấu hình.

Phiên bản smoke test của PR này là `claude 2.1.177 (Claude Code)` và `opencode 1.17.11`, không tuyên bố phiên bản tối thiểu rộng hơn. Nếu CLI người dùng cài không hỗ trợ các tham số preset cố định này hoặc hợp đồng đầu ra không tương tác, DSA sẽ trả về `capability_unsupported`, `cli_contract_unsupported`, `invalid_json`, `schema_validation_failed` có cấu trúc hoặc backend error tương ứng, và fallback về `litellm` khi có cấu hình backend fallback.

Backend CLI cục bộ không đồng nghĩa với mô hình offline. Docker, máy chủ cloud và CI không mặc nhiên có trạng thái đăng nhập CLI của máy cục bộ; trên macOS khi khởi động bản desktop từ Finder/Dock sẽ không kế thừa PATH của shell, bản desktop đóng gói sẽ bổ sung các đường dẫn Homebrew thường gặp khi khởi động backend, nếu kiểm tra cài đặt vẫn báo không tìm thấy file thực thi CLI thì cần thoát hoàn toàn rồi mở lại DSA. DSA không đọc file credential của Codex/Claude/OpenCode, cũng không tạo hay chuyển provider API key cho OpenCode; tiến trình con có thể dùng trạng thái đăng nhập hoặc cấu hình của máy cục bộ theo cơ chế riêng của CLI, mã cổ phiếu, tin tức, ngữ cảnh danh mục, prompt phân tích và bản nháp báo cáo có thể được xử lý bởi dịch vụ đứng sau CLI tương ứng. DSA mặc định chỉ kế thừa môi trường chạy tối thiểu, và từ chối kế thừa theo wildcard `CLAUDE_*`, `ANTHROPIC_*`, `OPENCODE_*`, env provider API key/token/base-url/model và webhook tokens, nhằm giảm rủi ro rò rỉ cấu hình của tiến trình cha; `CODEX_HOME` chỉ được giữ làm ngoại lệ exact-name để tương thích với thư mục đăng nhập Codex CLI sẵn có.

`opencode_cli` là generation backend experimental/limited, không hỗ trợ OpenCode serve / web / ACP / MCP / attach / `--dangerously-skip-permissions`. DSA mặc định dùng mô hình mặc định của OpenCode trên máy; `OPENCODE_CLI_MODEL` chỉ là giá trị ghi đè mô hình tuỳ chọn, chỉ khi cấu hình mới truyền cho OpenCode `--model`. DSA sẽ ghi một `opencode.json` dự án tối thiểu vào cwd tạm, nhưng resolved config của OpenCode vẫn có thể chứa cấu hình toàn cục trên máy người dùng; ranh giới an toàn runtime đồng thời dựa vào `--pure`, env denylist, quyền của prompt file và event extractor fail-closed.

## Đường đi trên trang cài đặt Web

Khuyến nghị ưu tiên dùng trang cài đặt Web để hoàn tất cấu hình Channels:

1. Mở mục «Mô hình AI» của trang cài đặt.
2. Tại «Quick add channel», chọn preset nhà cung cấp.
3. Điền API Key, khi cần nhấn «Fetch models».
4. Chọn mô hình chính, mô hình chính của Agent, mô hình dự phòng và mô hình Vision rồi lưu.
5. Nhấn «Test connection» để xác nhận xác thực, tên mô hình, hạn mức và định dạng phản hồi đều bình thường.
6. Nếu cần xác nhận năng lực JSON / tools / stream / vision, hãy tự tích chọn «Runtime capability check» rồi mới kích hoạt; kiểm tra này sẽ tạo request LLM thật, kết quả chỉ đại diện cho một lần kiểm tra best-effort của tài khoản, mô hình và endpoint hiện tại, không ghi ngược vào `.env`, cũng không chặn việc lưu.

## Ví dụ Channels

### Kênh chính thức DeepSeek

```env
LLM_CHANNELS=deepseek
LLM_DEEPSEEK_PROTOCOL=deepseek
LLM_DEEPSEEK_BASE_URL=https://api.deepseek.com
LLM_DEEPSEEK_API_KEY=sk-xxx
LLM_DEEPSEEK_MODELS=deepseek-v4-flash,deepseek-v4-pro
LITELLM_MODEL=deepseek/deepseek-v4-flash
```

### Gateway tổng hợp hoặc tự dựng tương thích OpenAI

```env
LLM_CHANNELS=my_proxy
LLM_MY_PROXY_PROTOCOL=openai
LLM_MY_PROXY_API_SURFACE=chat_completions
LLM_MY_PROXY_BASE_URL=https://your-proxy.example.com/v1
LLM_MY_PROXY_API_KEY=sk-xxx
LLM_MY_PROXY_MODELS=gpt-5.5,claude-sonnet-4-6
```

Base URL tương thích OpenAI chỉ điền đến entry point tương thích của nhà cung cấp, không nối thêm `/chat/completions`. `.env` cục bộ, Docker và script tự host có thể dùng trực tiếp channel tuỳ chỉnh; GitHub Actions cần workflow truyền tường minh các biến `LLM_MY_PROXY_*` cùng tên.
Ví dụ Xiaomi MiMo cũng tương tự: áp dụng cho `.env` cục bộ, Docker hoặc script tự host; nếu dùng `LLM_CHANNELS=mimo` trong GitHub Actions, cần tự bổ sung ánh xạ `LLM_MIMO_*` trong workflow mới có hiệu lực.

### Anspire Responses API (tên GPT-5.6 là mẫu quan sát)

Trang tích hợp chính thức của Anspire công bố cách gọi `https://open-gateway.anspire.cn/v6/responses`: <https://open.anspire.cn/model?link=sample&tab=models>. Nếu `/models` realtime, mô tả của nhà cung cấp và kiểm tra kết nối xác nhận mô hình mục tiêu dùng Responses, có thể đặt các mô hình vào cùng một kênh và đặt tường minh API Surface là `responses`. `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna` dưới đây là mẫu quan sát hiện tại của gateway, không phải cam kết về danh sách mô hình lâu dài:

```env
LLM_CHANNELS=anspire
LLM_ANSPIRE_PROTOCOL=openai
LLM_ANSPIRE_API_SURFACE=responses
LLM_ANSPIRE_BASE_URL=https://open-gateway.anspire.cn/v6
LLM_ANSPIRE_API_KEY=sk-xxx
LLM_ANSPIRE_MODELS=gpt-5.6-sol,gpt-5.6-terra,gpt-5.6-luna
LITELLM_MODEL=openai/gpt-5.6-sol
LITELLM_FALLBACK_MODELS=openai/gpt-5.6-terra,openai/gpt-5.6-luna
```

Năng lực ở đây không phụ thuộc vào cách đặt tên `gpt-5.6-*`: bất kỳ mô hình nào được nhà cung cấp tuyên bố rõ là Responses-only đều có thể dùng cùng cách cấu hình. Danh sách mô hình và quyền tài khoản có thể thay đổi, nên căn cứ vào kết quả `/models` của nhà cung cấp, tài liệu chính thức và kiểm tra kết nối thực tế. Mỗi kênh chỉ dùng được một API Surface; nếu muốn đồng thời dùng các mô hình Chat Completions của Anspire, hãy tạo một kênh tương thích OpenAI khác cho chúng, đừng trộn hai loại mô hình trong cùng một kênh. «Test connection» trên trang cài đặt Web sẽ dùng Surface đang chọn, runtime sẽ không âm thầm chuyển sang endpoint khác sau khi thất bại.

## Preset nhà cung cấp thường dùng

| Nhà cung cấp | Tên kênh | Giao thức | Base URL | Ví dụ mô hình |
| --- | --- | --- | --- | --- |
| AIHubmix | `aihubmix` | `openai` | `https://aihubmix.com/v1` | `gpt-5.5,claude-sonnet-4-6,gemini-3.1-pro-preview` |
| Anspire Open | `anspire` | `openai` | `https://open-gateway.anspire.cn/v6` (ví dụ) | `Doubao-Seed-2.0-lite,Doubao-Seed-2.0-pro,qwen3.5-flash,MiniMax-M2.7` (ví dụ) |
| OpenAI | `openai` | `openai` | `https://api.openai.com/v1` | `gpt-5.5,gpt-5.4-mini` |
| DeepSeek | `deepseek` | `deepseek` | `https://api.deepseek.com` | `deepseek-v4-flash,deepseek-v4-pro` |
| Gemini | `gemini` | `gemini` | Để trống | `gemini-3.1-pro-preview,gemini-3-flash-preview` |
| Anthropic Claude | `anthropic` | `anthropic` | Để trống | `claude-sonnet-4-6,claude-opus-4-7` |
| Kimi / Moonshot | `moonshot` | `openai` | `https://api.moonshot.cn/v1` | `kimi-k2.6,kimi-k2.5` |
| Tongyi Qianwen / DashScope | `dashscope` | `openai` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen3.6-plus,qwen3.6-flash` |
| Zhipu GLM | `zhipu` | `openai` | `https://open.bigmodel.cn/api/paas/v4` | `glm-5.1,glm-4.7-flash` |
| MiniMax | `minimax` | `openai` | `https://api.minimax.io/v1` | `MiniMax-M3,MiniMax-M2.7,MiniMax-M2.7-highspeed` |
| Xiaomi MiMo | `mimo` | `openai` | Do console chính thức cung cấp (Actions mặc định chưa ánh xạ) | Căn cứ tài liệu/console chính thức |
| Volcano Ark / Doubao | `volcengine` | `openai` | `https://ark.cn-beijing.volces.com/api/v3` | `doubao-seed-1-6-251015,doubao-seed-1-6-thinking-251015` |
| SiliconFlow | `siliconflow` | `openai` | `https://api.siliconflow.cn/v1` | `deepseek-ai/DeepSeek-V3.2,Qwen/Qwen3-235B-A22B-Thinking-2507` |
| OpenRouter | `openrouter` | `openai` | `https://openrouter.ai/api/v1` | `~anthropic/claude-sonnet-latest,~openai/gpt-latest` |
| Ollama | `ollama` | `ollama` | `http://127.0.0.1:11434` | `llama3.2,qwen2.5` |

## Nguồn chính thức và khả năng tương thích

| Nhà cung cấp | Nguồn chính thức | Ghi chú tương thích |
| --- | --- | --- |
| Anspire Open | [Anspire Open](https://open.anspire.cn/?share_code=QFBC0FYC) | `ANSPIRE_API_KEYS` có thể dùng cho gateway mô hình lớn và tìm kiếm khi chưa cấu hình nguồn tương thích OpenAI có ưu tiên cao hơn; ví dụ mặc định trên trang và trong `.env` là `openai/Doubao-Seed-2.0-lite` + `https://open-gateway.anspire.cn/v6`, có dùng được hay không căn cứ vào console và quyền mô hình. |
| OpenAI | [Danh sách mô hình](https://platform.openai.com/docs/models) | Trang mô hình chính thức khuyên bắt đầu từ `gpt-5.5`, kịch bản độ trễ thấp/chi phí thấp dùng `gpt-5.4-mini` hoặc `gpt-5.4-nano`. |
| DeepSeek | [Bắt đầu nhanh](https://api-docs.deepseek.com/) | Base URL OpenAI chính thức là `https://api.deepseek.com`; `deepseek-chat` / `deepseek-reasoner` sẽ bị ngừng hỗ trợ vào 2026-07-24, template hiện tại dùng trực tiếp `deepseek-v4-flash` / `deepseek-v4-pro`. |
| Gemini | [Danh sách mô hình](https://ai.google.dev/gemini-api/docs/models) | Gemini 3.1 Pro / Gemini 3 Flash vẫn là preview; nếu cần ổn định cho production, có thể đổi lại mô hình ổn định 2.5 trên console. |
| Anthropic Claude | [Tổng quan mô hình](https://docs.anthropic.com/en/docs/about-claude/models/all-models) | API ID hiện tại của Claude gồm `claude-sonnet-4-6`, `claude-opus-4-7`; Sonnet phù hợp hơn làm lựa chọn mặc định về hiệu năng/chi phí. |
| Kimi / Moonshot | [Bắt đầu nhanh Kimi K2.6](https://platform.kimi.com/docs/guide/kimi-k2-6-quickstart), [Danh sách mô hình](https://platform.kimi.com/docs/models) | Chính thức khuyến nghị `kimi-k2.6`; dòng `kimi-k2` sẽ ngừng vào 2026-05-25, `moonshot-v1-*` cũ chỉ được giữ làm lựa chọn cho workload cũ ổn định. |
| Tongyi Qianwen / DashScope | [Sinh văn bản](https://help.aliyun.com/zh/model-studio/text-generation-model/) | Bailian khuyến nghị `qwen3.6-plus`, sau khi xác nhận hiệu quả có thể dùng `qwen3.6-flash` để giảm chi phí. |
| Zhipu GLM | [Tổng quan mô hình](https://docs.bigmodel.cn/cn/guide/start/model-overview), [GLM-5.1](https://docs.bigmodel.cn/cn/guide/models/text/glm-5.1) | `glm-5.1` là mô hình chủ lực hiện tại; `glm-4.7-flash` làm ví dụ mô hình nhẹ/miễn phí. |
| MiniMax | [Tương thích OpenAI API](https://platform.minimax.io/docs/api-reference/text-chat), [Lấy danh sách mô hình](https://platform.minimax.io/docs/api-reference/models/openai/list-models), [Pricing](https://platform.minimax.io/docs/guides/pricing-paygo) | Base URL tương thích OpenAI chính thức là `https://api.minimax.io/v1`, và liệt kê `MiniMax-M3` (mặc định, hỗ trợ đầu vào hình ảnh, chính thức hỗ trợ ngữ cảnh đầu vào tối đa 1M, pricing phân biệt hai mức giá đầu vào `<=512K` và `>512K`), `MiniMax-M2.7`, `MiniMax-M2.7-highspeed`, cùng mô hình Legacy `MiniMax-M2.5`. Ước tính chi phí fallback của repo này đăng ký M3 thận trọng theo mức giá `<=512K`, và giữ định giá legacy của M2.5 để tương thích cấu hình người dùng cũ; kịch bản công cụ Coding ở khu vực Trung Quốc có thể dùng entry `.com`/chuyên dụng Anthropic, căn cứ vào console. |
| Xiaomi MiMo | Tài liệu / console chính thức | Hiện tích hợp theo cách tương thích OpenAI, Base URL, tên mô hình và quyền căn cứ vào tài liệu/console chính thức của MiMo; kênh `mimo` chưa được ánh xạ tường minh trong workflow mặc định của repo, nếu dùng trên Actions hãy bổ sung ánh xạ tuỳ chỉnh theo mục "Cấu hình GitHub Actions" của tài liệu này. |
| Volcano Ark / Doubao | [Suy luận trực tuyến (thông thường)](https://www.volcengine.com/docs/82379/2121998), [Danh sách mô hình](https://www.volcengine.com/docs/82379/1949118) | Ví dụ chính thức dùng `https://ark.cn-beijing.volces.com/api/v3` và `doubao-seed-1-6-251015`; nếu dùng Coding Plan, hãy đổi sang Base URL và tên mô hình chuyên dụng của nó, đừng áp dụng template suy luận trực tuyến trong bảng này. |
| SiliconFlow | [Danh sách mô hình](https://docs.siliconflow.cn/quickstart/models), [API lấy danh sách mô hình](https://docs.siliconflow.cn/cn/api-reference/models/get-model-list) | Mô hình trên nền tảng cập nhật liên tục và `/models` cần API Key; template chỉ đưa ví dụ các mô hình mới thường gặp, trước khi lưu nên nhấn «Fetch models» trên trang cài đặt Web để xác nhận tài khoản nhìn thấy mô hình. |
| OpenRouter | [Models API](https://openrouter.ai/docs/api/api-reference/models/get-models) | OpenRouter hỗ trợ các latest router alias như `~anthropic/claude-sonnet-latest`, `~openai/gpt-latest`; một lần live smoke thủ công ngày 2026-05-03 đã thông qua với Claude Sonnet latest làm ví dụ mặc định, GPT latest được giữ làm lựa chọn thay thế có thể chuyển theo quyền tài khoản. |
| LiteLLM | [OpenAI-Compatible Endpoints](https://docs.litellm.ai/docs/providers/openai_compatible) | Endpoint tương thích OpenAI cần viết mô hình runtime thành `openai/<model>`, Base URL chỉ điền đến entry point tương thích của nhà cung cấp, không nối thêm `/chat/completions`. |

Preset trên trang này chỉ đảm bảo hình dạng cấu hình nhất quán với quy tắc routing tương thích OpenAI của dependency hiện tại; khả năng kết nối thực tế vẫn phụ thuộc vào quyền tài khoản, khu vực, hạn mức và trạng thái kích hoạt mô hình của nhà cung cấp. Ràng buộc phiên bản LiteLLM hiện tại là `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` (xem `requirements.txt`), giữ phiên bản tối thiểu trước đây, loại trừ tường minh các phiên bản gặp sự cố trên PyPI, và thu hẹp cận trên về `<1.99.0` đã kiểm chứng, tránh việc phiên bản lớn trong tương lai tự động được dùng.

## Quy tắc tương thích OpenAI và LiteLLM

- `protocol` của channel cho provider tương thích OpenAI thường là `openai`.
- `LLM_<CHANNEL>_API_SURFACE` mặc định là `chat_completions`; mô hình Responses-only đặt tường minh là `responses`. Kênh Responses yêu cầu giao thức và LiteLLM provider thực tế của từng mô hình đều là `openai`; provider kết nối trực tiếp được lấy từ LiteLLM registry đang cài, và được API cấu hình hệ thống trả về cho trình soạn thảo Web làm nguồn sự thật chung. Vì vậy các tiền tố xung đột tường minh như `anthropic/`, `gemini/`, `xai/` và các tiền tố xung đột mới trong tương lai đều được nhận diện nhất quán ở mọi entry point cấu hình, còn các model ID có dấu gạch chéo riêng của gateway như `deepseek-ai/...`, `Qwen/...` sẽ được chuẩn hoá về `openai/<model>`. Cùng một alias công khai đã chuẩn hoá không được dùng lẫn Chat và Responses giữa các kênh, tránh Router cân bằng tải giữa các deployment khác Surface. Runtime giữ alias mô hình công khai `openai/<model>`, và gọi `/responses` thông qua cầu nối `openai/responses/<model>` của LiteLLM.
- Thiết kế này nhất quán với cách routing tường minh của các dự án phổ biến: [LiteLLM](https://github.com/BerriAI/litellm/blob/main/litellm/responses/main.py) cung cấp Chat-to-Responses bridge, [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/models/) dùng các lớp mô hình Responses/Chat độc lập, [LangChain](https://docs.langchain.com/oss/python/integrations/chat/openai) dùng `use_responses_api` để chọn tường minh và chỉ tự động route trong điều kiện đã biết. DSA không đoán endpoint sau khi request thất bại, tránh request kép, tính phí trùng và che giấu lỗi thật từ phía server.
- Tên mô hình runtime thường viết thành `openai/<model>`; ví dụ `gpt-5.5` trong gateway tuỳ chỉnh có thể được LiteLLM route dưới dạng `openai/gpt-5.5`.
- Các dạng `Qwen/...`, `deepseek-ai/...` là tiền tố tên tổ chức của nhà cung cấp hoặc kho mô hình, không đồng nghĩa với LiteLLM provider prefix; đừng vì chúng chứa dấu gạch chéo mà nhầm thành routing `provider/model`.
- Base URL chỉ điền entry point tương thích do nhà cung cấp chính thức hoặc gateway đưa ra, thường đến `/v1`, `/api/v3` hoặc đường dẫn do tài liệu nhà cung cấp chỉ định; đừng tự nối thêm `/chat/completions`.
- Nếu dùng chế độ YAML, cấu hình theo ngữ nghĩa gốc `model_list` / `litellm_params` của LiteLLM; khi YAML hợp lệ, ưu tiên cao hơn Channels.

## Cấu hình GitHub Actions

`.github/workflows/00-daily-analysis.yml` có sẵn trong repo chỉ truyền các biến môi trường được liệt kê tường minh trong workflow. Khi dùng chế độ kênh, trước tiên đặt `LLM_CHANNELS` trong Repository Variables hoặc Secrets, sau đó bổ sung `LLM_<CHANNEL>_*` tương ứng theo tên kênh.

| Trường | Vị trí khuyến nghị | Ghi chú |
| --- | --- | --- |
| `LLM_CHANNELS` | Variables hoặc Secrets | Tên kênh phân tách bằng dấu phẩy, ví dụ `deepseek,minimax,volcengine`. |
| `LLM_<CHANNEL>_PROTOCOL` | Variables hoặc Secrets | Không nhạy cảm, thường là `openai`, `deepseek`, `gemini`, `anthropic` hoặc `ollama`. |
| `LLM_<CHANNEL>_API_SURFACE` | Variables hoặc Secrets | Tuỳ chọn; `chat_completions` (mặc định) hoặc `responses`. Responses hiện chỉ hỗ trợ giao thức `openai`. |
| `LLM_<CHANNEL>_BASE_URL` | Variables hoặc Secrets | Khi không nhạy cảm ưu tiên đặt ở Variables; địa chỉ gateway riêng có thể đặt ở Secrets. |
| `LLM_<CHANNEL>_MODELS` | Variables hoặc Secrets | Danh sách mô hình không nhạy cảm, phân tách bằng dấu phẩy. |
| `LLM_<CHANNEL>_ENABLED` | Variables hoặc Secrets | Tuỳ chọn, khi không cấu hình mặc định bật; đặt `false` để bỏ qua kênh này. |
| `LLM_<CHANNEL>_API_KEY` / `LLM_<CHANNEL>_API_KEYS` | Secrets | Trường khoá bí mật bắt buộc đặt ở Repository Secrets; Variables cùng tên sẽ không được workflow đọc. |
| `LLM_<CHANNEL>_EXTRA_HEADERS` | Secrets hoặc Variables | Chuỗi JSON; chỉ cần chứa thông tin xác thực, tenant, tổ chức hoặc gateway riêng thì nên đặt ở Secrets. |
| `LITELLM_CONFIG` | Variables hoặc Secrets | Đường dẫn file YAML; khi dùng cùng `LITELLM_CONFIG_YAML`, workflow sẽ ghi vào đường dẫn này. |
| `LITELLM_CONFIG_YAML` | Ưu tiên Secrets | Bản thân nội dung YAML có thể chứa gateway riêng hoặc header, nên đặt ở Secrets. |
| `LLM_USAGE_HMAC_SECRET` | Secrets | Tuỳ chọn; chỉ khi cần so sánh usage message HMAC giữa các bản triển khai mới cấu hình cùng một khoá ngẫu nhiên entropy cao, ví dụ `openssl rand -hex 32`; đừng đặt ở Variables hay commit vào version control. |
| `LLM_USAGE_HMAC_KEY_VERSION` | Variables hoặc Secrets | Tuỳ chọn; khi xoay vòng `LLM_USAGE_HMAC_SECRET` hãy cập nhật đồng thời nhãn phiên bản, tránh so sánh nhầm HMAC sinh từ các khoá khác nhau. |

Workflow mặc định đã ánh xạ tường minh `primary`, `secondary`, `aihubmix`, `anspire`, `deepseek`, `dashscope`, `zhipu`, `moonshot`, `minimax`, `volcengine`, `siliconflow`, `openrouter`, `gemini`, `anthropic`, `openai`, `ollama`, `hermes`; `mimo` chưa được ánh xạ trong workflow mặc định. Nếu dùng `mimo` (hoặc bất kỳ tên kênh nào không có trong danh sách), ngoài việc cấu hình `LLM_<CHANNEL>_*` cùng tên trong Variables/Secrets, còn cần bổ sung ánh xạ env tương ứng trong workflow; `.env` cục bộ, Docker và script tự host không bị giới hạn này.

Khi rollback cấu hình tường minh của HMAC telemetry, có thể gỡ `LLM_USAGE_HMAC_SECRET` và khôi phục hoặc xoá `LLM_USAGE_HMAC_KEY_VERSION`; sau khi để trống, hệ thống sẽ quay về hành vi mặc định là sinh `.llm_usage_hmac_secret` cục bộ.

Base URL mặc định của Ollama `http://127.0.0.1:11434` chủ yếu dành cho máy cục bộ, Docker hoặc self-hosted runner truy cập được dịch vụ đó. GitHub-hosted runner thường không có dịch vụ Ollama cục bộ, cấu hình trực tiếp `LLM_CHANNELS=ollama` nhiều khả năng sẽ kết nối thất bại.

### Hermes local HTTP generation (Phase 3)

Hermes là preset generation HTTP cục bộ dạng reserved, chỉ được bật qua `LLM_CHANNELS=hermes`. Giao thức mặc định là `openai`, địa chỉ mặc định là `http://127.0.0.1:8642/v1`, mô hình mặc định là `hermes-agent`:

```env
LLM_CHANNELS=hermes
LLM_HERMES_PROTOCOL=openai
LLM_HERMES_BASE_URL=http://127.0.0.1:8642/v1
LLM_HERMES_API_KEY=sk-local-hermes
LLM_HERMES_MODELS=hermes-agent
LITELLM_MODEL=openai/hermes-agent
```

Phase 3 chỉ hỗ trợ phân tích thông thường / JSON generation, không hỗ trợ stream/SSE, tools, Vision, Agent tools, Hermes từ xa hay quản lý vòng đời tiến trình. `LLM_HERMES_API_KEY` nên đến từ `.env` cục bộ, cấu hình runtime hoặc GitHub Secrets; đừng ghi vào repo. Hermes chỉ cho phép endpoint loopback `/v1`, `localhost` sẽ được chuẩn hoá thành `127.0.0.1`, `LLM_HERMES_API_KEYS` và `LLM_HERMES_EXTRA_HEADERS` không được hỗ trợ. Khi trang cài đặt Web lưu kênh Hermes reserved sẽ xoá trắng hai trường cũ này và hiển thị warning; để khôi phục giá trị cũ hãy dùng bản sao lưu `.env`, lịch sử Git hoặc bản sao lưu xuất từ desktop, nhưng nhiều Key / Extra Headers không rỗng vẫn sẽ bị backend từ chối.

Trong GitHub Actions, `127.0.0.1` của GitHub-hosted runner là chính runner, không phải máy tính của người dùng. Chỉ self-hosted runner hoặc dịch vụ trên cùng máy mới truy cập được Hermes cục bộ; nếu không sẽ kết nối thất bại.

## Lỗi thường gặp và đề xuất xử lý

| `details.reason` / Hiện tượng | Nguyên nhân thường gặp | Đề xuất xử lý |
| --- | --- | --- |
| `missing_api_key` | API Key rỗng, hoặc `API_KEYS` sau khi tách theo dấu phẩy không còn đoạn nào không rỗng. | Điền ít nhất một key hợp lệ; trừ Ollama cục bộ hoặc dịch vụ tương thích localhost. |
| `api_key_rejected` | Nhà cung cấp trả về 401 / 403, key không hợp lệ, thiếu quyền hoặc dự án chưa được kích hoạt. | Sao chép lại key, kiểm tra dự án, tổ chức, khu vực và quyền mô hình của tài khoản. |
| `insufficient_balance` | Số dư không đủ, chưa kích hoạt thanh toán hoặc đã hết hạn mức gói. | Vào console của nhà cung cấp xác nhận số dư, trạng thái thanh toán và gói mô hình. |
| `quota_exceeded` | Hết hạn mức của tài khoản hoặc tổ chức. | Kiểm tra gói, hạn mức dự án, hạn mức tổ chức và trang thanh toán của nhà cung cấp. |
| `rate_limit` | Chạm giới hạn RPM / TPM / đồng thời. | Giảm đồng thời, đổi sang mô hình nhẹ, hoặc nâng hạn mức trên console. |
| `timeout` | Request quá thời gian, có thể do mạng chậm, nhà cung cấp phản hồi chậm hoặc dịch vụ cục bộ không phản hồi. | Kiểm tra proxy, tường lửa, Base URL, khởi động nguội của mô hình và cài đặt timeout. |
| `dns_error` | Không phân giải được tên miền. | Kiểm tra chính tả Base URL, DNS, proxy và mạng của môi trường chạy. |
| `tls_error` | Chứng chỉ TLS, proxy hoặc chứng chỉ trung gian bất thường. | Kiểm tra chuỗi chứng chỉ HTTPS, proxy công ty, chứng chỉ tự ký và thời gian hệ thống. |
| `connection_refused` | Cổng đích không có dịch vụ, hoặc dịch vụ cục bộ chưa khởi động. | Kiểm tra Base URL, cổng, tường lửa; với Ollama xác nhận máy cục bộ hoặc runner truy cập được dịch vụ. |
| `endpoint_not_found` | Đường dẫn `/models` hoặc chat endpoint không tồn tại. | Xác nhận Base URL đã điền đến entry point tương thích, không nối thừa hay thiếu đường dẫn nhà cung cấp yêu cầu. |
| `invalid_url` | base_url chứa dạng không được hỗ trợ (khoảng trắng/ký tự điều khiển, dấu gạch chéo ngược, `userinfo@host`, v.v.) hoặc ngữ nghĩa phân tích không an toàn. | Dọn dẹp `LLM_<CHANNEL>_BASE_URL` (khuyến nghị để trống/xoá biến này trước), giữ entry point mặc định của provider; nếu cần cố định gateway hãy điền theo ví dụ tương thích chính thức trước. |
| `model_access_denied` | Phân loại khả dụng mô hình best-effort dựa trên thông điệp provider đã quan sát: mô hình có thể bị vô hiệu hoá, chưa kích hoạt, tài khoản không nhìn thấy hoặc key hiện tại không có quyền truy cập. | Trước tiên xem "Model tested" trong kết quả kiểm tra, xác nhận mô hình đã được kích hoạt trên console của nhà cung cấp; khi cần điều chỉnh thứ tự mô hình, gỡ mô hình không dùng được, hoặc nhấn «Fetch models» để đối chiếu các mô hình tài khoản nhìn thấy. |
| `provider_blocked` | Nhà cung cấp hoặc gateway trung chuyển đã chặn rõ ràng request lần này, có thể do kiểm soát rủi ro tài khoản, khu vực, nguồn request, quyền mô hình, chính sách đại lý hoặc chính sách an toàn nội dung. | Trước tiên xem "Model tested" trong kết quả kiểm tra và log trên console của nhà cung cấp; kiểm tra trạng thái tài khoản/dự án, giới hạn khu vực hoặc nguồn, chính sách gateway và quy tắc an toàn nội dung, thay vì ưu tiên rà soát Base URL, TLS hay mạng cục bộ. |
| `provider_prefix_mismatch` | LiteLLM provider prefix không khớp với giao thức kênh. | Kênh tương thích OpenAI thường dùng `openai/<model>`; đừng nhầm `Qwen/...`, `deepseek-ai/...` là provider prefix. |
| `non_json` | Nhà cung cấp trả về không phải JSON hoặc proxy trả về trang lỗi HTML / văn bản. | Kiểm tra Base URL, đường dẫn gateway, trang lỗi của proxy và entry point tương thích Chat Completions. |
| `null_response` | LiteLLM không trả về đối tượng phản hồi phân tích được. | Kiểm tra provider có tương thích Chat Completions không, khi cần đổi mô hình hoặc endpoint rồi thử lại. |
| `null_content` | Chat completion trả về thành công nhưng `content` rỗng. | Đổi sang mô hình tương thích đầu ra văn bản, hoặc kiểm tra xem có đang ép phản hồi tool / vision không. |
| `malformed_choices` | Phản hồi thiếu cấu trúc `choices` tương thích. | Xác nhận endpoint là giao diện tương thích Chat Completions, không phải Embeddings, Responses hay entry point giao thức khác. |
| `capability_unsupported` | Tham số smoke JSON / tools / stream / vision không được mô hình hoặc endpoint hiện tại hỗ trợ. | Đổi sang mô hình hỗ trợ năng lực đó, hoặc coi kết quả là một lần chẩn đoán năng lực cho tài khoản, mô hình và endpoint hiện tại, không có nghĩa provider không hỗ trợ trên toàn cục. |
| `unknown_error` | Nhà cung cấp hoặc client ném ra ngoại lệ chưa phân loại chi tiết được. | Trước tiên xem lỗi gốc trong `details.message` / log, rồi rà soát lần lượt mạng, xác thực, tên mô hình và hạn mức. |

Logic phân loại đầy đủ căn cứ vào phần triển khai phân loại lỗi trong `src/services/system_config_service.py`.

`model_access_denied` không phải ánh xạ mã lỗi chính thức xuyên provider. Căn cứ có thể kiểm chứng lại của phân loại này gồm:

- Tài liệu xử lý lỗi chính thức của SiliconFlow yêu cầu khi rà soát lỗi giao diện phải ghi lại mã lỗi HTTP và `message`, giải thích 403 nghĩa là số dư không đủ hoặc không đủ quyền, các trường hợp khác tham khảo `message` báo lỗi, và khuyên đổi sang mô hình khác để xác nhận vấn đề có còn tồn tại không (tiếng Trung: <https://docs.siliconflow.cn/cn/faqs/error-code>; tiếng Anh: <https://docs.siliconflow.cn/en/faqs/error-code>).
- Mẫu thật đã che thông tin nhạy cảm trong Issue #1208 đến từ kiểm tra kênh SiliconFlow / OpenAI Compatible, qua LiteLLM trả về `litellm.APIError: APIError: OpenAIException - Model disabled.`.
- Bản ghi kiểm chứng trực tuyến (2026-05-06T16:21:21Z): dưới ràng buộc `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`, môi trường kiểm chứng cục bộ là Python `3.13.12`, LiteLLM `1.82.3`, Base URL `https://api.siliconflow.cn/v1`, mô hình `Qwen/Qwen3-235B-A22B-Thinking-2507`. Gọi trực tiếp SiliconFlow Chat Completions trả về HTTP `403`, thân phản hồi là `{"code":30003,"message":"Model disabled.","data":null}`; cùng mô hình đó qua LiteLLM `completion(model="openai/Qwen/Qwen3-235B-A22B-Thinking-2507")` trả về `APIError: OpenAIException - Model disabled.`.

Vì vậy runtime hiện tại coi `message` provider đã quan sát này là chẩn đoán khả dụng mô hình best-effort, chứ không tuyên bố đó là mã lỗi chính thức xuyên provider. Phần triển khai chỉ đi vào chẩn đoán này khi văn bản lỗi đồng thời chứa `model` và tín hiệu rõ ràng về quyền, vô hiệu hoá hoặc không khả dụng; thông điệp provider chưa được bao phủ hoặc có ngữ nghĩa khác sẽ tiếp tục đi theo chẩn đoán dự phòng sẵn có. `provider_blocked` cũng là chẩn đoán best-effort dựa trên thông điệp chặn rõ ràng, dùng để phân biệt việc bị chính sách của nhà cung cấp/gateway chặn với vấn đề mạng cục bộ, TLS hoặc mô hình không khả dụng.

## Ranh giới kiểm tra năng lực runtime

- Smoke JSON / tools / stream / vision phải được kích hoạt tường minh trên Web.
- Kiểm tra sẽ tạo request LLM thật, có thể phát sinh phí token / đầu vào hình ảnh, giới hạn RPM/TPM, số dư không đủ hoặc timeout.
- Kết quả kiểm tra chỉ đại diện cho một lần kết quả runtime best-effort của tài khoản, mô hình và endpoint hiện tại.
- Kết quả kiểm tra không ghi ngược vào `.env`, cũng không chặn việc lưu cấu hình.
- Kiểm tra năng lực thất bại không có nghĩa provider không hỗ trợ trên toàn cục; thất bại có thể đến từ quyền tài khoản, mô hình chưa kích hoạt, khu vực endpoint, số dư, lớp tương thích của nhà cung cấp hoặc đường chuyển đổi của LiteLLM.
- Triển khai hiện tại chưa chạy smoke trực tuyến với mọi provider thật, căn cứ tương thích là `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` (xem `requirements.txt`), [LiteLLM Python SDK / OpenAI I/O format](https://docs.litellm.ai/), [routing tương thích OpenAI của LiteLLM](https://docs.litellm.ai/docs/providers/openai_compatible), cùng hình dạng request [JSON mode](https://platform.openai.com/docs/guides/structured-outputs?api-mode=chat), [tool calling](https://platform.openai.com/docs/guides/function-calling?api-mode=chat), [streaming](https://platform.openai.com/docs/guides/streaming-responses?api-mode=chat) và [vision input](https://platform.openai.com/docs/guides/images-vision?api-mode=chat) của OpenAI Chat Completions.

## Cách rollback

- Trang cài đặt Web: xoá hoặc tắt channel tương ứng, chọn lại mô hình chính / mô hình Agent / fallback cũ.
- `.env`: khôi phục `LLM_*`, `LITELLM_MODEL`, `AGENT_LITELLM_MODEL`, `VISION_MODEL`, `LITELLM_FALLBACK_MODELS` từ bản sao lưu.
- Từ Channels quay về legacy: xoá hoặc để trống `LLM_CHANNELS`, giữ legacy provider key và `LITELLM_MODEL`.
- Từ YAML quay về Channels / legacy: gỡ `LITELLM_CONFIG` / `LITELLM_CONFIG_YAML`, sau khi khởi động lại cấu hình tầng dưới có hiệu lực trở lại.
- WebUI / desktop: dùng bản sao lưu cấu hình đã xuất trong cài đặt hệ thống để khôi phục.
- Rollback PR: revert docs PR tương ứng; P4 không liên quan đến migrate cấu hình, dữ liệu hay code.
