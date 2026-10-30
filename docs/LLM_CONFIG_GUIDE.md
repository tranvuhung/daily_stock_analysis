# Hướng dẫn cấu hình LLM (mô hình ngôn ngữ lớn)

Chào mừng! Dù bạn là người mới làm quen với AI hay là người dùng lão luyện thông thạo đủ loại API, hướng dẫn này đều giúp bạn nhanh chóng chạy được mô hình ngôn ngữ lớn (LLM).

Dự án này cung cấp trải nghiệm kết nối mô hình AI thống nhất, hỗ trợ các API chính thức phổ biến, các nền tảng tương thích OpenAI và mô hình cục bộ. Tầng dưới được vận hành bởi [LiteLLM](https://docs.litellm.ai/), nhưng phần lớn người dùng chỉ cần hiểu con đường mặc định "chọn nhà cung cấp, điền API Key, chọn mô hình chính/kênh". Để phù hợp với người dùng ở các giai đoạn khác nhau, chúng tôi thiết kế cấu hình "ba tầng ưu tiên"; bạn chỉ cần chọn cách phù hợp nhất với mình.

Nếu bạn đang chọn nhà cung cấp cụ thể, cấu hình GitHub Actions Secrets / Variables, xử lý lỗi `details.reason` hoặc chuẩn bị rollback cấu hình, hãy ưu tiên xem [Hướng dẫn cấu hình nhà cung cấp LLM](./llm-providers.md). Tài liệu đó tập trung duy trì preset provider, bảng đối chiếu biến Actions, ranh giới kiểm tra năng lực lúc chạy và khuyến nghị xử lý các lỗi thường gặp.

> Phần mô tả provider/model/Base URL trên trang này lần này không thêm ngữ nghĩa tương thích bên ngoài mới, chỉ dùng để đồng bộ với quy ước đang chạy thực tế; việc đánh giá tương thích thực tế vẫn dựa trên các phụ thuộc đang khóa trong repository và cách triển khai runtime hiện tại:
> - Ranh giới phụ thuộc: `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` (khớp với `requirements.txt`).
> - Điểm vào xác minh tương thích: `tests/test_system_config_service.py`, `tests/test_system_config_api.py` cùng các ca hồi quy hiện có của trang cấu hình mô hình ở frontend.
> - Đường rollback: ưu tiên dùng bản sao lưu cấu hình `.env` + `POST /api/v1/system/config/import` để khôi phục; cũng có thể điền lại thủ công `LITELLM_MODEL` / `LLM_*` / `AGENT_LITELLM_MODEL` / `VISION_MODEL` / `LLM_TEMPERATURE` / `LLM_USAGE_HMAC_*` cũ trước khi khởi động lại.

> **Ghi chú**: phần mô tả provider/model/base URL trên trang này tiếp tục theo ràng buộc phụ thuộc hiện tại và quy ước lịch sử, chỉ bổ sung tài liệu, không đưa vào thay đổi hành vi runtime mới nào về provider, mô hình hay Base URL.

---

## Điều hướng nhanh: bạn nên đọc phần nào?

1. **[Người mới]** "Tôi chỉ muốn chạy hệ thống càng nhanh càng tốt, càng đơn giản càng tốt!" -> [Xem [Cách 1: Cấu hình một mô hình tối giản]](#cách-1-cấu-hình-một-mô-hình-tối-giản-phù-hợp-người-mới)
2. **[Người dùng nâng cao]** "Tôi có nhiều Key, muốn cấu hình mô hình dự phòng và đổi địa chỉ tùy chỉnh (Base URL)." -> [Xem [Cách 2: Cấu hình chế độ kênh (Channels)]](#cách-2-cấu-hình-chế-độ-kênh-channels-phù-hợp-người-dùng-nâng-cao-nhiều-mô-hình)
3. **[Người dùng thành thạo]** "Tôi muốn cân bằng tải phức tạp, định tuyến yêu cầu, thậm chí sẵn sàng cao trên nhiều nền tảng không đồng nhất!" -> [Xem [Cách 3: Cấu hình nâng cao bằng YAML]](#cách-3-cấu-hình-nâng-cao-bằng-yaml-phù-hợp-người-dùng-thành-thạo-muốn-tùy-biến)
4. **[Mô hình cục bộ]** "Tôi muốn dùng mô hình cục bộ Ollama!" -> [Xem [Ví dụ 4: Dùng mô hình cục bộ Ollama]](#ví-dụ-4-dùng-mô-hình-cục-bộ-ollama)
5. **[Mô hình thị giác]** "Tôi muốn nhận diện mã cổ phiếu từ hình ảnh!" -> [Xem [Tính năng mở rộng: Cấu hình mô hình đọc ảnh (Vision)]](#tính-năng-mở-rộng-cấu-hình-mô-hình-đọc-ảnh-vision)

---

## Generation Backend (Phase 4)

Generation backend là lựa chọn runtime lớp ngoài cho phân tích thông thường, tổng kết thị trường và `generate_text()`. Mặc định vẫn là `litellm`, đường không cấu hình giữ nguyên hành vi lịch sử; `codex_cli` / `claude_code_cli` / `opencode_cli` là các backend CLI cục bộ cần opt-in tường minh, hiện được đánh dấu **experimental/limited**.

```env
GENERATION_BACKEND=litellm
GENERATION_FALLBACK_BACKEND=litellm
GENERATION_BACKEND_TIMEOUT_SECONDS=300
GENERATION_BACKEND_MAX_OUTPUT_BYTES=1048576
GENERATION_BACKEND_MAX_CONCURRENCY=1
LOCAL_CLI_BACKEND_MAX_CONCURRENCY=1
# Tùy chọn: để trống thì dùng mô hình mặc định của OpenCode trên máy; khi cấu hình sẽ được truyền cho OpenCode làm giá trị ghi đè --model.
# OPENCODE_CLI_MODEL=provider/model
AGENT_BACKEND=auto
AGENT_GENERATION_BACKEND=auto
```

- `GENERATION_BACKEND=litellm|codex_cli|claude_code_cli|opencode_cli`. Backend CLI cục bộ là generation backend, không phải LiteLLM provider; đừng viết `LITELLM_MODEL=codex_cli/...`, `LITELLM_MODEL=claude_code_cli/...` hay `LITELLM_MODEL=opencode_cli/...`.
- Khi `GENERATION_BACKEND=opencode_cli`, mặc định không truyền `--model`, để OpenCode trên máy dùng cấu hình mô hình mặc định của chính nó; `OPENCODE_CLI_MODEL` chỉ là giá trị ghi đè tùy chọn, chỉ khi được cấu hình mới được truyền cho OpenCode dưới dạng một tham số `--model` duy nhất. Xác thực provider, tài khoản và tính khả dụng của mô hình do cấu hình của chính OpenCode trên máy chịu trách nhiệm; DSA không tiếp quản các cấu hình này.
- Khi `GENERATION_FALLBACK_BACKEND` không được cấu hình thì mặc định là `litellm`; giá trị rỗng tường minh `GENERATION_FALLBACK_BACKEND=` trong `.env` cục bộ nghĩa là tắt fallback ở cấp backend; khi primary và fallback giống nhau sẽ được phân giải thành no-op. Workflow GitHub Actions đi kèm repository sẽ xuất tường minh `litellm` khi biến này không được cấu hình; nếu muốn tắt backend fallback trong Actions, hãy đặt fallback bằng primary backend, ví dụ `GENERATION_BACKEND=codex_cli` + `GENERATION_FALLBACK_BACKEND=codex_cli`.
- Khi `GENERATION_BACKEND=codex_cli|claude_code_cli` và không có API Key của Gemini/OpenAI/Anthropic/DeepSeek, phân tích thông thường và tổng kết thị trường vẫn sẽ thử backend CLI cục bộ; nếu executable tương ứng không tồn tại, sẽ trả về `command_not_found` có cấu trúc, không báo "chưa cấu hình API Key".
- Preset `codex_cli` hiện tại dùng `codex --ask-for-approval never exec --sandbox read-only --output-last-message <temp-file> -`: phân tích thông thường là tác vụ sinh nội dung không có người giám sát, cố định `never` giúp tránh việc chạy không tương tác bị dừng lại chờ yêu cầu phê duyệt thủ công, đồng thời `read-only` vẫn giữ ranh giới chỉ đọc. DSA đọc phản hồi cuối cùng từ file tạm; nội dung trùng lặp mà Codex CLI đồng thời in ra stdout sẽ bị loại khỏi bản xem trước chẩn đoán và thống kê kích thước đầu ra, không tham gia phân tích JSON của phân tích chính. Căn cứ chính thức xem [Codex non-interactive mode](https://developers.openai.com/codex/noninteractive) và [Codex CLI command line options](https://developers.openai.com/codex/cli/reference). Repository hiện đã xác minh thực tế `codex-cli 0.144.3`, không tuyên bố phiên bản tối thiểu rộng hơn; nếu phiên bản CLI không hỗ trợ tham số của preset, DSA sẽ trả về chẩn đoán có cấu trúc `capability_unsupported` / `cli_contract_unsupported`, và khi có cấu hình backend fallback sẽ quay về `litellm`.
- Preset `claude_code_cli` hiện tại dùng `claude --safe-mode --tools "" --disallowedTools "mcp__*" --strict-mcp-config --no-session-persistence --output-format json -p <static instruction>`, prompt DSA đầy đủ được truyền qua stdin. DSA chỉ trích xuất văn bản từ trường cuối `result/success` của JSON envelope của Claude; nếu sau này bật `--json-schema`, chế độ schema phải trích xuất `structured_output`, và vẫn tiếp tục đi qua JSON validator hiện có của DSA, minimal parser contract, `_parse_response()`, integrity retry, placeholder fill và usage telemetry. Căn cứ tham số xem [Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference); phiên bản đã smoke test trong PR này là `claude 2.1.177 (Claude Code)`, không tuyên bố phiên bản tối thiểu rộng hơn.
- Preset `opencode_cli` hiện tại dùng `opencode --pure run --format json [--model <OPENCODE_CLI_MODEL>] <static instruction> --file <temp prompt file>`; chỉ khi cấu hình tường minh `OPENCODE_CLI_MODEL` mới thêm `--model`, prompt DSA đầy đủ được ghi vào file tạm có kiểm soát quyền, không đi vào argv. DSA chỉ phân tích nội dung `text` trong các event không phải công cụ ở đầu ra JSON event của OpenCode, và yêu cầu `step_finish` bình thường; nếu xuất hiện các event như `tool_use`, `error`, `question`, `permission` sẽ thất bại có cấu trúc. Căn cứ tham số xem [OpenCode CLI reference](https://opencode.ai/docs/cli), ngữ nghĩa gộp cấu hình dự án xem [OpenCode config reference](https://opencode.ai/docs/config); phiên bản đã smoke test trong PR này là `opencode 1.17.11`, không tuyên bố phiên bản tối thiểu rộng hơn.
- Backend CLI cục bộ không hỗ trợ streaming. Khi yêu cầu stream sẽ tự động hạ cấp thành non-stream, và không vì thế mà trả về `capability_unsupported`.
- Usage của CLI cục bộ thường không khả dụng; hệ thống sẽ không ghi fake 0 token, fake cost hay fake cache telemetry.
- Giới hạn thực thi CLI cục bộ có ranh giới cứng: `GENERATION_BACKEND_TIMEOUT_SECONDS` tối đa `3600`, `GENERATION_BACKEND_MAX_OUTPUT_BYTES` tối đa `33554432`, `GENERATION_BACKEND_MAX_CONCURRENCY` tối đa `16`, `LOCAL_CLI_BACKEND_MAX_CONCURRENCY` tối đa `4`. Khi tổng stdout/stderr chẩn đoán và phản hồi cuối vượt giới hạn đầu ra sẽ trả về `output_too_large` có cấu trúc; với preset `--output-last-message`, phản hồi cuối bị in lặp trong stdout sẽ không bị tính trùng, và cũng không bị lộ ra dưới dạng `stdout_preview`.
- `stdout_preview` / `stderr_preview` của CLI cục bộ sẽ được che các phép gán thông tin xác thực ngắn trước khi ghi vào diagnostics có cấu trúc, không phụ thuộc độ dài giá trị: phép gán biến môi trường viết hoa dùng chung cách nhận diện tên nhạy cảm fail-closed của child-env; phép gán vô hướng trong JSON và YAML / log thông thường dùng allowlist trường thông tin xác thực hẹp hơn; URL tiếp tục dùng các quy tắc riêng cho userinfo / webhook / tham số nhạy cảm. Các trường xử lý sự cố thông thường như `token_budget`, `session_id`, `sort_key` sẽ không bị xóa chỉ vì chứa chuỗi con `token`, `session` hay `key`; nhưng giá trị vô hướng nhạy cảm trong YAML không có dấu nháy không có ranh giới đáng tin cậy trên cùng dòng, vì vậy từ giá trị đó đến cuối dòng sẽ bị che theo kiểu fail-closed, các trường phía sau trên cùng dòng cũng không được giữ lại.
- Độ đồng thời mặc định của CLI cục bộ là 1; độ đồng thời hiệu lực là `min(LOCAL_CLI_BACKEND_MAX_CONCURRENCY, GENERATION_BACKEND_MAX_CONCURRENCY)`, không kế thừa `MAX_WORKERS`.
- `AGENT_GENERATION_BACKEND=auto` sẽ không kế thừa giá trị local CLI của `GENERATION_BACKEND`; lời gọi công cụ của Agent tiếp tục dùng LiteLLM. Trang cài đặt Web chỉ hiển thị `auto|litellm`; tự viết `AGENT_GENERATION_BACKEND=codex_cli|claude_code_cli|opencode_cli` không triển khai text-only Agent mode, sẽ trả về chẩn đoán unsupported tool-calling rõ ràng.
- DSA Tool Surface của Phase 6a vẫn là ranh giới duy nhất cho schema công cụ, metadata quyền, scope guard, lỗi có cấu trúc và kiểm toán/che dữ liệu; Codex AgentBackend của Phase 6 chỉ có thể thực thi công cụ thông qua Tool Surface này. `codex_cli` / `claude_code_cli` / `opencode_cli` vẫn là generation-only, không thể làm Agent tool fallback.
- Kiểm tra nhanh backend sinh nội dung trên trang cài đặt Web chỉ đọc `.env` đã lưu, giá trị dự phòng lúc chạy và bản nháp chưa lưu; nó không ghi cấu hình, không nạp lại runtime và cũng không gửi yêu cầu mô hình thật. `available` chỉ biểu thị cấu hình hiện tại đủ điều kiện để thử chạy. JSON smoke test là một thao tác tường minh riêng, sẽ dùng prompt JSON và schema cố định ở phía server để gửi một yêu cầu generation backend thật, nhằm xác minh extractor, hợp đồng (contract) JSON, timeout, giới hạn đầu ra và ngữ nghĩa usage-unavailable.
- `GET /api/v1/system/config/generation-backends/status` chỉ đọc cấu hình đã lưu; bản nháp chưa lưu cần gọi `POST /api/v1/system/config/generation-backends/status/preview` hoặc `POST /api/v1/system/config/generation-backends/smoke-test`. Các trường khóa bí mật bị che sẽ tiếp tục dùng giá trị đã lưu. `health_status` và `last_error_code/message` chỉ đại diện cho kết quả tính toán lần này, không phải trạng thái sức khỏe lịch sử được lưu bền vững.

### Agent Codex cục bộ (nguyên mẫu thử nghiệm Phase 6)

`AGENT_BACKEND` chỉ quyết định cách chạy của Chat hỏi cổ phiếu hiện có, không ảnh hưởng đến báo cáo thông thường, phân tích định kỳ, tổng kết thị trường, pipeline phân tích Agent thông thường, LiteLLM Multi Agent hay Deep Research:

```env
# auto (khuyến nghị) sẽ không tự động bật Codex thử nghiệm; auto và litellm đều giữ đường mô hình mặc định ban đầu.
AGENT_BACKEND=auto
# Khi bật tường minh:
# AGENT_BACKEND=codex_app_server
# AGENT_ARCH=single
```

Các bước bật trên Web: mở "Cài đặt → Cài đặt Agent → Phương thức hỏi cổ phiếu", chọn "Agent Codex cục bộ (thử nghiệm)", xác nhận kiến trúc là "một Agent", và đặt giới hạn thời gian tổng thể của Agent lớn hơn 0 rồi lưu. Trang cài đặt chỉ kiểm tra xem cấu hình hiện tại, lệnh Codex trên máy và giao thức App Server cần thiết có cho phép thử hay không; không đăng nhập, không gọi mô hình, cũng không đọc dữ liệu cổ phiếu. Sau khi lưu có thể quay lại trang hỏi cổ phiếu để đặt câu hỏi ngay; câu hỏi đầu tiên chính là lần thực thi thật đầu tiên. Để khôi phục hành vi ban đầu, chọn "Tự động (khuyến nghị)" rồi lưu.

- Codex phải được cài đặt và đăng nhập trên **thiết bị chạy backend DSA**; DSA không đọc hay lưu thông tin xác thực của Codex, tiến trình App Server dùng trạng thái đăng nhập của chính Codex. PATH / trạng thái đăng nhập của Docker, máy chủ từ xa và Desktop độc lập với nhau. Khi khởi chạy Desktop từ Finder/Dock, backend chỉ kế thừa PATH thực do Desktop dựng; nếu trạng thái báo không tìm thấy Codex, hãy cài Codex CLI vào vị trí mà PATH của backend nhìn thấy được và khởi động lại hoàn toàn DSA, đừng chỉ xác minh trong một cửa sổ terminal khác.
- Codex App Server Agent của Phase 6 hiện hỗ trợ macOS, Linux, và môi trường mà backend DSA chạy trọn trong WSL; backend Windows thuần sẽ bị từ chối rõ ràng trước khi kiểm tra trạng thái và khởi động transport. Giới hạn này không ảnh hưởng tới khả năng sinh nội dung trên Windows đã có của Phase 2 `GENERATION_BACKEND=codex_cli`.
- Codex hiện chỉ mở truy vấn chỉ đọc cho ngữ cảnh phân tích đã lưu, tóm tắt backtest toàn cục và tóm tắt backtest chiến lược. Đợt này chỉ xác minh và cam kết vòng khép kín tiến trình độc lập, dừng, timeout và thu hồi cho ba công cụ này; giá thời gian thực, tin tức, điểm nóng thị trường, tính lại chỉ báo kỹ thuật, chi tiết backtest từng mã và công cụ danh mục chưa nằm trong phạm vi xác minh đợt này, nên sẽ không xuất hiện trong danh sách công cụ của Codex. Khi cần các khả năng này, hãy chọn "Mô hình mặc định" trên Web. Mã cổ phiếu được nêu rõ hoặc cổ phiếu duy nhất đã chọn trên Web chỉ thiết lập phạm vi cổ phiếu cho công cụ ngữ cảnh phân tích lịch sử đã được mở; khi gặp nhập nhằng trùng tên sẽ không đoán.
- Tính năng này không phải mô hình ngoại tuyến. Mã cổ phiếu, câu hỏi, tin tức, ngữ cảnh danh mục và kết quả công cụ đã được che có thể được các dịch vụ do Codex tự cấu hình xử lý.
- Hiện chỉ hỗ trợ Chat single-agent; không hỗ trợ Codex Multi Agent hay Codex Deep Research. LiteLLM Multi Agent và Deep Research hiện có không bị ảnh hưởng.
- Mỗi lần Chat đều tạo một ephemeral App Server thread mới; DSA tiếp tục lưu lịch sử hội thoại hiển thị như trước và tiêm vào ở lượt tiếp theo, nhưng không tiêm LiteLLM provider trace. Web client sẽ không nhận chain-of-thought, JSON-RPC thô, stderr hay toàn bộ tham số/kết quả công cụ; Codex chỉ nhận kết quả công cụ đã che cần thiết để hoàn thành lượt phân tích đó.
- Khi người dùng dừng hỏi cổ phiếu, trang sẽ hiển thị "Đang dừng" trước. DSA sẽ ngắt Codex turn, kết thúc và thu hồi các tiến trình công cụ chạy độc lập của lượt này; chỉ sau khi xác nhận cả Codex và tiến trình công cụ đều đã thoát, yêu cầu hỏi cổ phiếu ban đầu mới trả về trạng thái cuối "Đã dừng". Timeout và client ngắt kết nối cũng tuân theo cùng ranh giới dọn dẹp, sẽ không tuyên bố kết thúc sớm khi phía sau vẫn còn tác vụ của lượt này. Hợp đồng (contract) này chỉ áp dụng cho Codex, không thay đổi cách thực thi của LiteLLM Agent mặc định.
- Codex bắt buộc dùng `AGENT_ORCHESTRATOR_TIMEOUT_S` lớn hơn 0, để đảm bảo thành công, thất bại, timeout hay dừng đều kết thúc trong thời gian xác định; ngữ nghĩa cũ `0` tắt giới hạn thời gian chỉ được giữ cho đường LiteLLM mặc định, khi chọn Codex sẽ bị từ chối rõ ràng trước khi lưu và chạy, không bị âm thầm thay bằng 600 giây.
- Trạng thái nhanh chỉ kiểm tra cấu hình, file thực thi, phiên bản và năng lực App Server schema mà đường production thực sự phụ thuộc; không gửi yêu cầu mô hình, cũng không chứng minh Codex đã đăng nhập, mô hình khả dụng hay vòng công cụ thực tế khép kín. Trạng thái chỉ biểu thị "có thể thử"; lỗi thật về lệnh, giao thức, đăng nhập, mô hình và công cụ sẽ được trả về theo loại gốc khi người dùng gửi câu hỏi. Chat kiểm tra một lần mỗi lần tải; sau khi thất bại, người dùng tự kiểm tra lại thủ công, không tự động thử lại.
- Chat chính thức do server chọn backend thực tế. Sau khi server chuẩn bị xong ngữ cảnh và lưu câu hỏi của người dùng, SSE mới phát ra event `accepted` duy nhất, rồi bắt đầu thực thi mô hình. Web giữ lại đầu vào, phạm vi cổ phiếu, ngữ cảnh hỏi tiếp và lựa chọn kỹ năng trước `accepted`; vì vậy lỗi môi trường hoặc lỗi lưu sẽ không sinh ra tin nhắn "ma" trên trang. Backend thực tế trả về trong `accepted` quyết định cách dừng.
- Mỗi lần hỏi cổ phiếu dùng chung một ngân sách tài nguyên cho cả lượt: tổng đầu ra và số event của App Server có giới hạn, tổng số lời gọi công cụ tuân theo `AGENT_MAX_STEPS` hiện có, và trạng thái của lượt được dọn dẹp ngay khi hoàn thành. Tiến trình công cụ được đo theo số byte UTF-8 gốc của kết quả, sẽ không vì JSON escape mà báo nhầm kết quả hợp lệ thành handler bị crash; vượt giới hạn sẽ thống nhất trả về lỗi rõ ràng và thu hồi tiến trình của lượt, không thử lại hay chuyển backend.
- Hiện căn cứ theo [tài liệu Codex App Server v2](https://developers.openai.com/codex/app-server/) để dùng JSONL stdio, ephemeral `thread/start`, `turn/start` / `turn/interrupt` và experimental dynamic tools. Phiên bản nghiệm thu cục bộ ngày 2026-07-15 là `codex-cli 0.144.3`; dự án không dựa vào đó để đoán phiên bản tối thiểu chung. Kiểm tra tương thích trên trang cài đặt chỉ quyết định có cho phép thử hay không, tính khả dụng cuối cùng dựa trên kết quả thực thi thật của câu hỏi người dùng.

### Quyền riêng tư và ranh giới của backend Local CLI

- Backend CLI cục bộ không đồng nghĩa với mô hình ngoại tuyến; các dịch vụ đứng sau Codex / Claude Code / OpenCode có thể xử lý mã cổ phiếu, tin tức, ngữ cảnh danh mục, prompt phân tích, bản nháp báo cáo, v.v.
- Docker, máy chủ đám mây, CI không mặc nhiên có trạng thái đăng nhập CLI trên máy của bạn.
- GitHub Actions chỉ chịu trách nhiệm truyền giá trị cấu hình, không cài đặt hay đăng nhập CLI cục bộ; nếu opt-in local CLI backend trong Actions, khi runner thiếu file thực thi hoặc trạng thái đăng nhập, bạn sẽ thấy thất bại có cấu trúc.
- DSA không đọc file credential của Codex/Claude/OpenCode, nhưng tiến trình con có thể đọc trạng thái đăng nhập của chính CLI.
- Trên macOS, khi khởi chạy ứng dụng desktop từ Finder/Dock sẽ không kế thừa PATH của shell; bản desktop đóng gói sẽ bổ sung các đường dẫn Homebrew phổ biến (như `/opt/homebrew/bin`, `/usr/local/bin`) khi khởi động backend. Nếu kiểm tra trong cài đặt vẫn báo không tìm thấy file thực thi CLI, hãy thoát hoàn toàn và mở lại DSA; mở cửa sổ tương tác CLI sẽ không thay đổi PATH của backend đang chạy.
- DSA mặc định chỉ kế thừa môi trường chạy tối thiểu, và từ chối kế thừa theo wildcard `CLAUDE_*`, `ANTHROPIC_*`, `OPENCODE_*`, `OPENAI_*`, `GOOGLE_*`, `GEMINI_*`, `AWS_*`, `AZURE_*`, `VERTEX_*`, `*_API_KEY`, `*_AUTH_TOKEN`, `*_ACCESS_TOKEN`, `*_SECRET`, `*_PASSWORD`, nhằm giảm rủi ro lộ DSA API keys, provider tokens và webhook tokens. `CODEX_HOME` là ngoại lệ chính xác được giữ lại để tương thích với thư mục đăng nhập Codex CLI sẵn có; sẽ không khôi phục wildcard `CODEX_CLI_*`.
- `opencode_cli` sẽ ghi một `opencode.json` dự án tối thiểu vào cwd tạm để tắt chia sẻ, tự động cập nhật, snapshot và quyền của các công cụ phổ biến, nhưng resolved config của OpenCode vẫn có thể chứa cấu hình toàn cục trên máy người dùng; ranh giới an toàn lúc chạy đồng thời dựa vào `--pure`, env denylist, quyền của prompt file và event extractor fail-closed.
- Trang cài đặt Web chỉ hiển thị các preset an toàn, không cho phép gửi command / argv / shell string tùy ý.
- `codex_cli` / `claude_code_cli` / `opencode_cli` vẫn được đánh dấu experimental/limited; nếu phiên bản CLI của bạn không hỗ trợ hợp đồng (contract) đầu ra không tương tác mà repository đã xác minh, DSA sẽ trả về `capability_unsupported`, `cli_contract_unsupported`, `invalid_json`, `schema_validation_failed` có cấu trúc hoặc backend error tương ứng, và khi có cấu hình backend fallback sẽ quay về `litellm`. Nếu không chấp nhận được rủi ro lệch phiên bản này, hãy giữ `GENERATION_BACKEND=litellm`.
- `opencode_cli` không hỗ trợ OpenCode serve / web / ACP / MCP / attach / `--dangerously-skip-permissions`; DSA không coi final text của OpenCode là Agent tool success.

## Cách 1: Cấu hình một mô hình tối giản (phù hợp người mới)

**Mục tiêu:** Chỉ cần nhớ điền API Key và tên mô hình tương ứng là dùng được ngay. Không cần vật lộn với các khái niệm phức tạp.

Nếu bạn chỉ định dùng một mô hình, đây là cách nhanh nhất. Mở file `.env` ở thư mục gốc dự án (nếu chưa có, sao chép `.env.example` và đổi tên thành `.env`).

### Ví dụ Anspire Open:

> 💡 **Khuyến nghị [Anspire Open](https://open.anspire.cn/?share_code=QFBC0FYC)**: trải nghiệm tích hợp giữa tìm kiếm trực tuyến tối ưu cho tiếng Trung và đường OpenAI-compatible, phù hợp với người dùng chỉ chuẩn bị một Key.
> - Dưới đây là ví dụ cấu hình; tính khả dụng của mô hình và gateway dựa trên quyền tài khoản và console của Anspire; ví dụ trong tài liệu không thay thế việc xác minh kết nối thực tế.
> - Khuyến nghị bấm "Kiểm tra kết nối" trên trang cài đặt Web để kiểm tra xác thực và tính khả dụng của mô hình thực tế, tránh coi giá trị mặc định trong tài liệu là cam kết khả dụng.

```env
# Anspire Open API Keys (hỗ trợ nhiều key, phân tách bằng dấu phẩy)
# Lấy tại: https://open.anspire.cn/?share_code=QFBC0FYC
# Khi thỏa điều kiện ưu tiên mặc định, hệ thống sẽ dùng lại Key này để xử lý cả tìm kiếm và LLM (chỉ giới hạn ở đường dự phòng trong ví dụ).
# Mô hình ví dụ: Doubao-Seed-2.0-lite; gateway ví dụ: https://open-gateway.anspire.cn/v6
ANSPIRE_API_KEYS=sk-xxxxxxxxxxxxxxxx
# Tùy chọn: đổi mô hình hoặc gateway theo tính khả dụng trên console
# ANSPIRE_LLM_MODEL=Doubao-Seed-2.0-pro
# ANSPIRE_LLM_BASE_URL=https://open-gateway.anspire.ai/v6
```

### Ví dụ 1: Dùng nền tảng bên thứ ba thông dụng (tương thích định dạng OpenAI, khuyến nghị)

Hiện nay tuyệt đại đa số nền tảng tổng hợp bên thứ ba trên thị trường (ví dụ SiliconFlow, AIHubmix, Alibaba Bailian, Zhipu, v.v.) đều tương thích định dạng giao diện của OpenAI. Chỉ cần nền tảng cung cấp API Key và Base URL, bạn có thể cứ thế cấu hình theo định dạng sau:

```env
# Điền API Key mà nền tảng cung cấp cho bạn
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxx
# Điền địa chỉ giao diện của nền tảng (rất quan trọng: phần cuối thường bắt buộc phải có /v1)
OPENAI_BASE_URL=https://api.siliconflow.cn/v1
# Điền tên mô hình cụ thể trên nền tảng đó (rất quan trọng: chú ý phía trước bắt buộc phải thêm tiền tố openai/ để hệ thống nhận diện)
LITELLM_MODEL=openai/deepseek-ai/DeepSeek-V3 
```

### Ví dụ 2: Dùng giao diện chính thức của DeepSeek
```env
# Điền API Key bạn đăng ký trên nền tảng chính thức của DeepSeek
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx
```
*Lưu ý tương thích: khi chỉ điền dòng này, hệ thống vẫn mặc định dùng `deepseek/deepseek-chat` và nhắc chuyển đổi trong log.*
`deepseek-chat` / `deepseek-reasoner` vẫn có thể dùng để tương thích cấu hình cũ, nhưng DeepSeek chính thức đã đánh dấu ngừng hỗ trợ sau ngày 2026/07/24; cấu hình mới nên chuyển sang `deepseek-v4-flash` / `deepseek-v4-pro` qua kênh nhanh trên Web hoặc đặt tường minh `LITELLM_MODEL=deepseek/deepseek-v4-flash`.

### Ví dụ 3: Dùng API Gemini miễn phí
```env
# Điền Google Gemini Key bạn đã lấy
GEMINI_API_KEY=AIzac...
```

### Ví dụ 4: Dùng mô hình cục bộ Ollama
```env
# Ollama không cần API Key, chạy ollama serve trên máy là dùng được
OLLAMA_API_BASE=http://localhost:11434
LITELLM_MODEL=ollama/qwen3:8b
```

> **Quan trọng**: Ollama bắt buộc cấu hình bằng `OLLAMA_API_BASE`, **đừng** dùng `OPENAI_BASE_URL`, nếu không hệ thống sẽ ghép URL sai (ví dụ 404, `api/generate/api/show`). Với Ollama từ xa, đặt `OLLAMA_API_BASE` thành địa chỉ thực tế (ví dụ `http://192.168.1.100:11434`). Ràng buộc phụ thuộc hiện tại là `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` (khớp với requirements.txt).

> **Chúc mừng! Người mới đọc đến đây là có thể đi chạy chương trình rồi!**
> Muốn thử xem đã thông chưa? Mở dòng lệnh ở thư mục chính và nhập: `python scripts/check_env.py --llm`

---

## Cách 2: Cấu hình chế độ kênh (Channels) (phù hợp người dùng nâng cao, nhiều mô hình)

**Mục tiêu:** Tôi có Key của nhiều nền tảng khác nhau và muốn dùng xen kẽ; nếu mô hình chính bị nghẽn/mạng sập, tôi muốn nó tự động chuyển sang mô hình dự phòng.

**Có thể cấu hình trực tiếp trên web:** sau khi khởi động chương trình, bạn có thể cấu hình trực quan trong **"Cài đặt hệ thống -> Mô hình AI -> Truy cập mô hình AI" của Web UI**!

> **Bổ sung về trải nghiệm chỉnh sửa mới**: với DeepSeek, Alibaba Bailian (DashScope) và các kênh khác tương thích OpenAI `/v1/models`, trang cài đặt giờ hỗ trợ bấm trực tiếp "Lấy danh sách mô hình" để kéo các mô hình khả dụng từ `{base_url}/models` và chọn nhiều; tầng dưới vẫn lưu theo định dạng phân tách bằng dấu phẩy `LLM_{CHANNEL}_MODELS=model1,model2` như cũ. Nếu kênh không hỗ trợ giao diện này, xác thực thất bại hoặc tạm thời không truy cập được, vẫn có thể tiếp tục điền danh sách mô hình thủ công, không ảnh hưởng đến việc lưu.

### Trạng thái cấu hình khi khởi động lần đầu

Backend cung cấp giao diện trạng thái chỉ đọc `GET /api/v1/system/config/setup/status`, dùng để đánh giá xem các loại cấu hình cơ bản nhất trong vòng khép kín khởi động lần đầu đã sẵn sàng chưa: kênh LLM chính, kênh Agent, danh mục cổ phiếu theo dõi, kênh thông báo và lưu trữ cục bộ. Giao diện này chỉ đọc `.env` đã lưu và biến môi trường của tiến trình hiện tại, không nạp lại cấu hình runtime, không ghi `.env`, không kiểm thử mô hình thật hay tạo file cơ sở dữ liệu; trình hướng dẫn ở frontend và các smoke run sau này có thể dần dần tích hợp dựa trên giao diện này.

### Quy tắc tương thích / chuyển đổi / rollback của trình chỉnh sửa kênh trên Web

- Provider / API Surface / Base URL / mô hình ví dụ trong preset chỉ dùng để **khởi tạo biểu mẫu**; khi thực sự ghi xuống đĩa vẫn là `LLM_{CHANNEL}_PROTOCOL`, `LLM_{CHANNEL}_API_SURFACE`, `LLM_{CHANNEL}_BASE_URL`, `LLM_{CHANNEL}_MODELS`, `LLM_{CHANNEL}_API_KEY(S)` bạn đang nhập, sẽ không lén đổi sang tên provider, Surface hay URL khác ở phía sau.
- `LLM_{CHANNEL}_API_SURFACE` có thể chọn `chat_completions` (mặc định) hoặc `responses`; Responses hiện chỉ hỗ trợ giao thức OpenAI-compatible, và LiteLLM provider thực tế của mọi mô hình trong kênh đều phải là `openai`. Hệ thống nhận diện tiền tố kết nối trực tiếp từ LiteLLM provider registry đang được cài đặt, và trả về cho trình chỉnh sửa Web qua `llm_model_providers` của `GET /api/v1/system/config`; frontend và backend không còn tự duy trì bảng provider riêng. Vì vậy `anthropic/claude-*`, `xai/grok-*` và các provider kết nối trực tiếp mà LiteLLM thêm trong tương lai sẽ không bị bọc nhầm thành OpenAI route do whitelist cục bộ bị chậm cập nhật; cấu hình xung đột sẽ bị từ chối nhất quán ở các điểm lưu, khởi động, chẩn đoán trạng thái và lọc, không sinh ra `anthropic/responses/...`. Các ID mô hình riêng của gateway không có trong registry như `deepseek-ai/DeepSeek-V3`, `Qwen/...` sẽ được chuẩn hóa thành `openai/<ID-mô-hình-gateway>`. Các mô hình trong cùng một kênh phải dùng cùng một loại Surface, và cùng một route alias đã chuẩn hóa không được dùng lẫn Chat và Responses giữa các kênh, nếu không Router có thể điều phối cùng một alias công khai tới endpoint sai; khi cần hai loại Surface phải dùng alias khác nhau. "Lấy danh sách mô hình" trên trang cài đặt vẫn chỉ gọi `{base_url}/models`; "Kiểm tra kết nối" sẽ theo Surface đã chọn gửi một yêu cầu tối thiểu tới mục đầu tiên trong danh sách mô hình, và hiển thị `resolved_model` cùng `resolved_api_surface`, sẽ không âm thầm thử lại endpoint khác sau khi thất bại. Nếu trả về `details.reason=model_access_denied` (ví dụ SiliconFlow / OpenAI Compatible trả về `Model disabled` qua LiteLLM như đã quan sát trong Issue #1208), hãy coi đó là chẩn đoán tính khả dụng của mô hình theo kiểu best-effort dựa trên thông điệp của provider; ưu tiên xác nhận mô hình đó đã được mở cho tài khoản/key hiện tại chưa, khi cần thì điều chỉnh thứ tự mô hình hoặc xóa mô hình không khả dụng rồi thử lại; thông điệp provider chưa được bao phủ hoặc có ngữ nghĩa khác sẽ tiếp tục đi theo chẩn đoán dự phòng. "Kiểm tra năng lực lúc chạy" tùy chọn chỉ được kích hoạt khi người dùng chọn tường minh, sẽ gửi thêm các yêu cầu smoke JSON / tools / stream / vision; kết quả chỉ đại diện cho một lần kiểm tra best-effort với tài khoản, mô hình và endpoint hiện tại. Các trường chẩn đoán có cấu trúc trả về từ các bước kiểm tra trên **không được ghi ngược** vào `.env`, và cũng không chặn việc lưu.
- Nếu trả về `details.reason=provider_blocked`, nghĩa là nhà cung cấp hoặc gateway trung chuyển đã chặn rõ ràng yêu cầu này; nó khác với lỗi mạng / TLS cục bộ và `model_access_denied`, nên ưu tiên kiểm tra kiểm soát rủi ro tài khoản, giới hạn khu vực hoặc nguồn yêu cầu, quyền mô hình, chính sách gateway của đại lý và chính sách an toàn nội dung.
- Kiểm tra năng lực lúc chạy sẽ tạo ra yêu cầu LLM thật, có thể phát sinh chi phí token / đầu vào hình ảnh, giới hạn RPM/TPM, hết số dư hoặc timeout. Kiểm tra thất bại có thể do quyền tài khoản, mô hình chưa được mở, khu vực endpoint, số dư, lớp tương thích của nhà cung cấp hoặc đường chuyển đổi của LiteLLM, không đồng nghĩa với việc provider đó không hỗ trợ năng lực tương ứng trên toàn cục. P3 chưa chạy smoke trực tuyến với tất cả provider thật; căn cứ tương thích đến từ `completion()` / OpenAI I/O format / streaming / exception mapping của LiteLLM dưới ràng buộc phụ thuộc hiện tại `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`, cùng hình dạng JSON mode, tool calling, streaming và vision input của OpenAI Chat Completions.
- Các nguồn bên ngoài liên quan: LiteLLM Python SDK / OpenAI I/O format / streaming / exception mapping: <https://docs.litellm.ai/>; định tuyến OpenAI-compatible của LiteLLM: <https://docs.litellm.ai/docs/providers/openai_compatible>; OpenAI Chat Completions: <https://platform.openai.com/docs/api-reference/chat/create>; JSON mode: <https://platform.openai.com/docs/guides/structured-outputs?api-mode=chat>; tool calling: <https://platform.openai.com/docs/guides/function-calling?api-mode=chat>; streaming: <https://platform.openai.com/docs/guides/streaming-responses?api-mode=chat>; vision input: <https://platform.openai.com/docs/guides/images-vision?api-mode=chat>.
- Khi lưu kênh, chỉ cập nhật các key được gửi lên lần này; sẽ không vì chuyển chế độ kênh mà âm thầm chuyển đổi toàn bộ cấu hình cũ. Thứ duy nhất được **dọn dẹp đồng bộ** là các tham chiếu mô hình lúc chạy: nếu `LITELLM_MODEL`, `AGENT_LITELLM_MODEL`, `VISION_MODEL` hoặc `LITELLM_FALLBACK_MODELS` trỏ tới mô hình không còn tồn tại trong các kênh đang bật, trang cài đặt sẽ xóa trống/loại bỏ các tham chiếu mất hiệu lực này trước khi lưu, tránh runtime tiếp tục trỏ tới mô hình không hợp lệ; ngay cả khi các kênh đang bật không có mô hình nào để chọn, cũng sẽ dọn các giá trị cũ của provider được quản lý không còn Key legacy hỗ trợ. Các mô hình kết nối trực tiếp như `cohere/*`, `google/*`, `xai/*` chỉ dùng để minh họa ngữ nghĩa giữ lại tương thích `direct-env` lịch sử, không phải cam kết khả dụng; có dùng được hay không, hãy xác minh thực tế theo tài liệu mô hình/API chính thức của từng hãng.
- Căn cứ nhất quán ở backend: trong chuỗi kiểm tra cấu hình, `SystemConfigService._validate_llm_runtime_selection` (`src/services/system_config_service.py`) dùng `_uses_direct_env_provider` (`src/config.py`) để xác định nguồn lúc chạy; hiện chỉ `gemini`, `vertex_ai`, `anthropic`, `openai`, `deepseek` thuộc provider có key được quản lý, `cohere`, `google`, `xai` không nằm trong whitelist này, vì vậy sẽ được giữ lại như mô hình kết nối trực tiếp.
- Cách rollback cũng được giữ tối thiểu: đổi lại danh sách mô hình của kênh tương ứng rồi chọn lại mô hình chính / fallback, hoặc dùng trực tiếp bản sao lưu xuất từ ứng dụng desktop / khôi phục thủ công `.env` về `LLM_*`, `LITELLM_MODEL`, `AGENT_LITELLM_MODEL`, `VISION_MODEL`, `LLM_TEMPERATURE`, `LLM_USAGE_HMAC_*` trước đó, không cần chạy thêm script chuyển đổi. Nếu cần khôi phục cấu hình trên Web, cũng có thể rollback qua `POST /api/v1/system/config/import` sau khi bật xác thực quản trị viên (`ADMIN_AUTH_ENABLED=true`).
- Ràng buộc phụ thuộc của repository với chuỗi này là `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` (xem `requirements.txt`); phạm vi hồi quy gồm `tests/test_system_config_service.py`, `tests/test_system_config_api.py` và `apps/dsa-web/src/components/settings/__tests__/LLMChannelEditor.test.tsx`.

> **Ghi chú về mô hình ví dụ của provider bên ngoài**: các giá trị có tiền tố provider như `cohere/*`, `google/*`, `xai/*` chỉ dùng để minh họa ngữ nghĩa dọn dẹp khi lưu hiện tại, **không đại diện cho cam kết khả dụng theo từng model trong phạm vi ràng buộc phụ thuộc này**. Các tên mô hình cụ thể trong tài liệu hoặc test đều là mẫu về hành vi giữ lại cấu hình, không phải khuyến nghị cho production; tính khả dụng thực tế hãy dựa theo tài liệu mô hình chính thức tương ứng, và đối chiếu lại với ràng buộc phụ thuộc của repository `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`.

### Bằng chứng rollback và tương thích

- Ràng buộc phụ thuộc và phạm vi dọn dẹp âm thầm: dưới `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`, việc lưu chỉ dọn các tham chiếu mô hình runtime mất hiệu lực (`LITELLM_MODEL`, `AGENT_LITELLM_MODEL`, `VISION_MODEL`, `LITELLM_FALLBACK_MODELS`), các mô hình kết nối trực tiếp không thuộc kênh như `cohere/*`, `google/*`, `xai/*` sẽ được giữ lại.
- Cách rollback: có thể dùng trực tiếp bản sao lưu xuất từ ứng dụng desktop rồi khôi phục qua `POST /api/v1/system/config/import`; cũng có thể điền lại thủ công `LITELLM_* / AGENT_LITELLM_MODEL / VISION_MODEL / LLM_TEMPERATURE / LLM_USAGE_HMAC_*` lịch sử trong `.env` rồi khởi động lại để có hiệu lực. Trước khi thực hiện import trên Web, hãy bật xác thực quản trị viên (`ADMIN_AUTH_ENABLED=true`).
- Bằng chứng hồi quy cho rollback: `tests/test_system_config_service.py::test_import_desktop_env_restores_runtime_models_after_cleanup` bao phủ "sau khi dọn dẹp, dùng bản sao lưu xuất từ desktop để khôi phục tham chiếu runtime".
- Bằng chứng hồi quy cho provider kết nối trực tiếp: `tests/test_system_config_service.py::SystemConfigServiceTestCase::test_validate_accepts_minimax_model_as_direct_env_provider`, `test_validate_accepts_cohere_model_as_direct_env_provider`, `test_validate_accepts_google_model_as_direct_env_provider`, `test_validate_accepts_xai_model_as_direct_env_provider` bao phủ ngữ nghĩa giữ lại provider kết nối trực tiếp.
- Lệnh hồi quy frontend: `cd apps/dsa-web && npm run lint && npm run build && npm run test -- src/components/settings/__tests__/LLMChannelEditor.test.tsx`.
- Chuỗi thao tác rollback khuyến nghị (gồm làm mới trang cài đặt): trước tiên xuất bản sao lưu desktop, sau khi import qua `POST /api/v1/system/config/import`, làm mới cấu hình trên trang qua `GET /api/v1/system/config`, rồi xác nhận `LITELLM_MODEL / AGENT_LITELLM_MODEL / VISION_MODEL / LLM_TEMPERATURE / LLM_USAGE_HMAC_*` khớp với danh sách mô hình rồi mới tiếp tục sử dụng.

### Nguồn tài liệu chính thức thường dùng (để đối chiếu preset provider / Base URL / cách đặt tên mô hình)

- Đặc tả OpenAI Compatible (LiteLLM): <https://docs.litellm.ai/docs/providers/openai_compatible>
- OpenAI chính thức: <https://platform.openai.com/docs/api-reference/chat>
- DeepSeek chính thức: <https://api-docs.deepseek.com/>
- Anspire Open: <https://open.anspire.cn/?share_code=QFBC0FYC>
- Chế độ tương thích Alibaba Bailian DashScope: <https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope>
- Moonshot / Kimi chính thức: <https://platform.moonshot.ai/docs/guide/compatibility>
- Anthropic chính thức: <https://docs.anthropic.com/en/api/messages>
- Gemini chính thức: <https://ai.google.dev/gemini-api/docs/openai>
- Cohere chính thức: <https://docs.cohere.com/>
- Tham chiếu API Cohere: <https://docs.cohere.com/reference/>
- Cohere LiteLLM Provider: <https://docs.litellm.ai/docs/providers/cohere>
- Google Gemini API và mô hình: <https://ai.google.dev/gemini-api/docs/openai>, <https://ai.google.dev/gemini-api/docs/models>
- Google LiteLLM Provider: <https://docs.litellm.ai/docs/providers/gemini>
- xAI chính thức: <https://docs.x.ai/docs>
- xAI LiteLLM Provider: <https://docs.litellm.ai/docs/providers/xai>
- Ollama chính thức: <https://github.com/ollama/ollama/blob/main/docs/api.md>

Nếu không tiện dùng bản web, cấu hình trong file `.env` cũng rất mượt, cho phép bạn quản lý nhiều nền tảng bên thứ ba cùng lúc. Quy tắc như sau:

1. **Trước tiên khai báo bạn có bao nhiêu kênh**: `LLM_CHANNELS=tên_kênh_1,tên_kênh_2`
2. **Điền cấu hình riêng cho từng kênh** (chú ý viết hoa toàn bộ): `LLM_{TÊN_KÊNH}_XXX`

### Ví dụ: Anspire Responses API (tên GPT-5.6 là mẫu quan sát được)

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

Trang kết nối chính thức của Anspire công khai cách gọi `https://open-gateway.anspire.cn/v6/responses`: <https://open.anspire.cn/model?link=sample&tab=models>. Định tuyến Responses không gắn cứng theo tên mô hình; tên GPT-5.6 ở trên chỉ là mẫu quan sát được trên gateway hiện tại, không phải cam kết danh sách mô hình lâu dài. Mô hình, Surface và quyền tài khoản hãy dựa theo kết quả `/models` thời gian thực của kênh, mô tả của nhà cung cấp và kiểm tra kết nối.

### Ví dụ: Cấu hình đồng thời DeepSeek và một nền tảng trung chuyển, kèm chuyển đổi dự phòng
```env
# 1. Bật chế độ kênh, khai báo có hai kênh: deepseek và aihubmix
LLM_CHANNELS=deepseek,aihubmix

# 2. Kênh một: cấu hình DeepSeek chính thức
LLM_DEEPSEEK_BASE_URL=https://api.deepseek.com
LLM_DEEPSEEK_API_KEY=sk-1111111111111
LLM_DEEPSEEK_MODELS=deepseek-v4-flash,deepseek-v4-pro

# 3. Kênh hai: cấu hình một API trung chuyển tổng hợp thông dụng
LLM_AIHUBMIX_BASE_URL=https://api.aihubmix.com/v1
LLM_AIHUBMIX_API_KEY=sk-2222222222222
LLM_AIHUBMIX_MODELS=gpt-5.5,claude-sonnet-4-6

# 4. [Then chốt] Chỉ định mô hình chính và danh sách mô hình dự phòng
# Bình thường ưu tiên dùng mô hình deepseek này:
LITELLM_MODEL=deepseek/deepseek-v4-flash
# Tùy chọn: chỉ định riêng mô hình chính cho Agent hỏi cổ phiếu (để trống thì kế thừa mô hình chính)
AGENT_LITELLM_MODEL=deepseek/deepseek-v4-pro
# Khi mô hình chính sập thì lập tức lần lượt thử hai mô hình dự phòng dưới đây:
LITELLM_FALLBACK_MODELS=openai/gpt-5.4-mini,anthropic/claude-sonnet-4-6
```

### Ví dụ: Chế độ kênh Ollama (mô hình cục bộ, không cần API Key)
```env
# 1. Bật chế độ kênh, khai báo kênh ollama
LLM_CHANNELS=ollama

# 2. Cấu hình địa chỉ Ollama (cục bộ mặc định cổng 11434)
LLM_OLLAMA_BASE_URL=http://localhost:11434
LLM_OLLAMA_MODELS=qwen3:8b,llama3.2

# 3. Chỉ định mô hình chính
LITELLM_MODEL=ollama/qwen3:8b
```

### Ví dụ: Hermes Generation qua HTTP cục bộ (Phase 3)
```env
LLM_CHANNELS=hermes
LLM_HERMES_PROTOCOL=openai
LLM_HERMES_BASE_URL=http://127.0.0.1:8642/v1
LLM_HERMES_API_KEY=sk-local-hermes
LLM_HERMES_MODELS=hermes-agent
LITELLM_MODEL=openai/hermes-agent
```

Hermes là tên kênh dành riêng, chỉ hỗ trợ generation OpenAI-compatible qua `/v1` trên loopback của máy cục bộ. Phase 3 chỉ xác minh phân tích thông thường và đầu ra JSON; không hỗ trợ Stream/SSE, Tools, Vision, Agent tools, Hermes từ xa hay quản lý vòng đời tiến trình. API Key của Hermes chỉ được dùng một `LLM_HERMES_API_KEY` duy nhất, đừng cấu hình `LLM_HERMES_API_KEYS` hay `LLM_HERMES_EXTRA_HEADERS`. Nếu cấu hình Hermes không hợp lệ, hệ thống sẽ chặn legacy provider silent fallback, tránh chuyển nhầm sang dùng mô hình bên ngoài. Khi trang cài đặt Web lưu kênh Hermes dành riêng, sẽ xóa trống tường minh `LLM_HERMES_API_KEYS` / `LLM_HERMES_EXTRA_HEADERS` cũ và trả về warning; nếu cần khôi phục giá trị cũ, hãy khôi phục thủ công từ bản sao lưu `.env`, lịch sử Git hoặc bản sao lưu xuất từ ứng dụng desktop, nhưng Phase 3 vẫn sẽ từ chối cấu hình nhiều Key / Extra Headers không rỗng.

### Hướng dẫn điền mô hình cho kênh MiniMax

- Nếu bạn kết nối MiniMax qua kênh OpenAI Compatible, hãy điền trực tiếp `minimax/<tên-mô-hình>` trong danh sách mô hình của kênh, ví dụ `minimax/MiniMax-M1`.
- Các danh sách thả xuống mô hình chính, mô hình chính của Agent, Fallback, Vision trên trang cài đặt Web sẽ giữ nguyên giá trị này khi hiển thị, không còn bị viết lại sai thành `openai/minimax/<tên-mô-hình>`.

### Ghi chú tương thích cấu hình hỏi cổ phiếu bằng mô hình mặc định / LiteLLM

- Khi `AGENT_BACKEND=auto|litellm`, Agent hỏi cổ phiếu dùng cùng ba tầng ưu tiên như phân tích thông thường: `LITELLM_CONFIG` (LiteLLM YAML) > `LLM_CHANNELS` > legacy provider keys. Chỉ cần cấu hình ở tầng trên có hiệu lực, cấu hình tầng dưới sẽ không tham gia yêu cầu đó nữa; Codex không dùng bộ định tuyến mô hình này.
- Ở chế độ YAML, Agent dùng lại trực tiếp ngữ nghĩa định tuyến `model_list` / `model_name` của LiteLLM; ở chế độ kênh, ưu tiên đọc `AGENT_LITELLM_MODEL`, để trống thì kế thừa `LITELLM_MODEL`, rồi tiếp tục fallback theo `LITELLM_FALLBACK_MODELS`.
- Nếu bạn không bật YAML / Channels, và `AGENT_LITELLM_MODEL` cũng để trống, nhưng ở máy cục bộ vẫn giữ biến môi trường legacy, Agent hỏi cổ phiếu vẫn kế thừa cấu hình cũ: `GEMINI_API_KEY + GEMINI_MODEL` -> `gemini/<model>`, `OPENAI_API_KEY + OPENAI_MODEL` -> `openai/<model>`, `ANTHROPIC_API_KEY + ANTHROPIC_MODEL` -> `anthropic/<model>`.
- Logic tương thích này chỉ tăng cường "giữ lại nguyên nhân lỗi thực của backend khi thất bại" và "đưa ra chẩn đoán cụ thể hơn khi chưa cấu hình LLM", **không** âm thầm xóa, làm trống, chuyển đổi hay viết lại các cấu hình `GEMINI_*` / `OPENAI_*` / `ANTHROPIC_*` / `LITELLM_*` hiện có của bạn.
- Nếu môi trường hiện tại không có bất kỳ chuỗi mô hình Agent hợp lệ nào, trang hỏi cổ phiếu sẽ tiếp tục trả về theo ngữ nghĩa thất bại, và hiển thị trực tiếp chẩn đoán cấu hình thật của backend; bổ sung bất kỳ nguồn mô hình hợp lệ nào là khôi phục được, không cần chạy thêm script chuyển đổi cấu hình.
- Cách cấu hình mới được khuyến nghị vẫn là đặt tường minh `LITELLM_MODEL` / `AGENT_LITELLM_MODEL` hoặc dùng `LLM_CHANNELS`; legacy provider keys hiện được giữ lại làm đường dự phòng tương thích, để `.env` cũ, môi trường phát triển macOS cục bộ và các bản triển khai lịch sử tiếp tục chạy trơn tru.

### Nén ngữ cảnh hội thoại hiển thị khi hỏi cổ phiếu

Mặc định, hỏi cổ phiếu vẫn theo hành vi lịch sử, chỉ tiêm 20 tin nhắn hội thoại hiển thị gần nhất. Việc nén bằng LLM dưới đây chỉ áp dụng cho hỏi cổ phiếu bằng "Mô hình mặc định": Codex Agent luôn dùng 20 tin nhắn hội thoại hiển thị với người dùng gần nhất, sẽ không gọi `AGENT_LITELLM_MODEL` để tạo tóm tắt lịch sử. Chuyển sang Codex sẽ không xóa cấu hình nén đã lưu, chuyển lại "Mô hình mặc định" thì tiếp tục có hiệu lực. Khi cần tiết kiệm token cho các phiên dài với mô hình mặc định, có thể bật:

```env
AGENT_CONTEXT_COMPRESSION_ENABLED=true
AGENT_CONTEXT_COMPRESSION_PROFILE=balanced
# Để trống thì theo preset của profile
AGENT_CONTEXT_COMPRESSION_TRIGGER_TOKENS=
AGENT_CONTEXT_PROTECTED_TURNS=
```

Việc nén chỉ xử lý lịch sử văn bản `user` / `assistant` hiển thị với người dùng trong `session_id`, không xử lý provider trace, thinking blocks, tool calls hay tool results, cũng không thay đổi việc truyền tiếp lời gọi công cụ trong cùng lượt. Ba mức preset lần lượt là `cost` (6000 tokens / bảo vệ 2 lượt), `balanced` (12000 / 4) và `long_context_raw_first` (24000 / 6); trigger / protected để trống thì theo profile hiện tại, điền tường minh thì ghi đè profile.

Đường single-agent của hỏi cổ phiếu sẽ duy trì thêm một nhánh provider-aware trace riêng, dùng để phát lại giao thức xuyên lượt cho DeepSeek V4 thinking + tool-call: chỉ khi trong cùng một lượt đồng thời xuất hiện `tool_calls` và `reasoning_content` mới lưu tối đa 3 mẩu tư liệu giao thức tối thiểu gần nhất theo `session_id + provider + model` hiện tại, và ở lượt sau chèn lại theo đúng thứ tự thời gian gốc trước phản hồi assistant hiển thị tương ứng. Trace này chỉ có thể giữ nguyên hoặc bỏ toàn bộ, không tham gia tóm tắt, không ghi vào tin nhắn phiên Web, không thêm cấu hình `.env`; khi model/provider không khớp, điểm neo đã bị summary bao phủ hoặc ngân sách không đủ sẽ bị bỏ qua toàn bộ. Claude extended thinking ở lượt này chỉ bao phủ plumbing cấp adapter/storage cho các block opaque `thinking` / `redacted_thinking` / `signature` và fixture ngoại tuyến, không tuyên bố hỗ trợ end-to-end trên production; việc tiêm trace cho multi-agent vẫn là follow-up. Căn cứ giao thức bên ngoài gồm tài liệu DeepSeek thinking mode (<https://api-docs.deepseek.com/guides/thinking_mode>) và tài liệu Anthropic Claude extended thinking (<https://platform.claude.com/docs/en/docs/build-with-claude/extended-thinking>); cửa sổ tương thích LiteLLM vẫn dựa theo `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` trong `requirements.txt`.

### Ghi chú tương thích với mô hình có temperature nghiêm ngặt

- Moonshot chính thức cho biết Kimi API tương thích giao diện OpenAI, Base URL dùng `https://api.moonshot.ai/v1`: <https://platform.kimi.ai/docs/guide/kimi-k2-6-quickstart>
- LiteLLM chính thức yêu cầu tên mô hình của kênh OpenAI Compatible dùng tiền tố `openai/`: <https://docs.litellm.ai/docs/providers/openai_compatible>
- Tài liệu tương thích chính thức của Moonshot phân biệt hai giá trị cố định: **chế độ thinking cố định `1.0`, chế độ non-thinking cố định `0.6`**; truyền giá trị khác sẽ bị giao diện từ chối: <https://platform.moonshot.ai/docs/guide/compatibility#parameters-differences-in-request-body>
- Trong đặc tả OpenAI Chat Completions, `temperature` là tham số tùy chọn; với các mô hình chỉ chấp nhận temperature mặc định như dòng GPT-5 / o, dự án này sẽ bỏ `temperature` ở tầng yêu cầu để server dùng giá trị mặc định, thay vì viết lại `LLM_TEMPERATURE` của bạn: <https://platform.openai.com/docs/api-reference/chat/create>
- Ràng buộc phụ thuộc lúc chạy hiện tại của repository là `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` (xem `requirements.txt`); logic tương thích lần này đã được xác minh hồi quy theo ràng buộc đó cho phân tích chính, tổng kết thị trường, Agent kết nối trực tiếp LiteLLM, và kiểm tra kết nối kênh trên trang cài đặt hệ thống.
- Vì vậy dự án sẽ chuẩn hóa `kimi-k2.6` và các biến thể `kimi-k2.6-*` theo **chế độ yêu cầu thực tế** trước khi gửi yêu cầu: đường mặc định / thinking dùng `temperature=1.0`; nếu trong alias định tuyến LiteLLM YAML của bạn ghi tường minh `litellm_params.extra_body.thinking.type: disabled` (hoặc cấu hình non-thinking tương đương), thì tự động chuyển sang `temperature=0.6`. `LLM_TEMPERATURE` bạn lưu trong `.env` hoặc cài đặt Web sẽ không bị viết lại.
- Nếu nền tảng tương thích trả về lỗi tham số rõ ràng cho mô hình mới chưa được ghi nhận (ví dụ không hỗ trợ `temperature`, chỉ được dùng giá trị mặc định `1.0`, không hỗ trợ `top_p`), runtime sẽ sửa tham số một lần cho **yêu cầu hiện tại** rồi thử lại; chỉ khi thử lại thành công mới lưu đệm chiến lược đó trong tiến trình hiện tại. Bộ đệm này không được ghi ngược vào `.env`, sau khi khởi động lại dịch vụ sẽ đánh giá lại theo cấu hình và quy tắc thích ứng.
- Với phản hồi streaming đã sinh ra một phần nội dung, hệ thống sẽ không đổi tham số khi đầu ra mới được nửa chừng; vẫn đi theo đường ổn định sẵn có "thử lại không streaming cùng mô hình / mô hình fallback", tránh ghép ra câu trả lời không nhất quán.
- `SystemConfigService` khi lưu cài đặt Web / import `.env` từ desktop chỉ cập nhật các key bạn gửi lên, sẽ không vì chuyển sang mô hình temperature nghiêm ngặt mà âm thầm xóa, chuyển đổi hay viết lại `LLM_TEMPERATURE` hiện có; chiến lược tham số tạm thời trong yêu cầu kiểm tra kênh cũng không được ghi ngược vào file cấu hình.
- Các yêu cầu với mô hình chính không nghiêm ngặt, fallback không nghiêm ngặt, và sau khi chuyển lại mô hình thông thường vẫn tiếp tục dùng temperature bạn đã cấu hình; nghĩa là cấu hình cũ không cần chuyển đổi, đổi mô hình là tự động khôi phục hành vi ban đầu.
- Phạm vi hồi quy tương thích của repository xem: `tests/test_llm_channel_config.py`, `tests/test_market_analyzer_generate_text.py`, `tests/test_agent_pipeline.py`, `tests/test_system_config_service.py`.
- Cách rollback tối thiểu: revert trực tiếp các thay đổi liên quan đến thích ứng tham số LLM lần này, không cần chuyển đổi riêng cấu hình `LLM_TEMPERATURE` hiện có.

### Danh sách rà soát tương thích và rollback (theo tiêu chí review PR)

- Ràng buộc phụ thuộc lúc chạy: `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` (khớp với `requirements.txt`).
- Điểm vào xác minh hồi quy:
  - Phát hiện mô hình và kết nối kênh: `tests/test_llm_channel_config.py`
  - Dọn dẹp và khôi phục nguồn runtime (gồm chuỗi bản sao lưu xuất từ desktop): `tests/test_system_config_service.py`
  - Kiểm tra giao diện và các trường hướng tới vấn đề: `tests/test_system_config_api.py`
  - Tương tác trang cài đặt và thông báo sau khi lưu: `apps/dsa-web/src/components/settings/__tests__/LLMChannelEditor.test.tsx`
- Đường rollback cấu hình cũ: bản sao lưu xuất từ desktop -> `/api/v1/system/config/import`, hoặc khôi phục thủ công `LLM_* / LITELLM_* / AGENT_LITELLM_MODEL / VISION_MODEL / LLM_TEMPERATURE / LLM_USAGE_HMAC_*`; trước khi import bản sao lưu trên Web cũng yêu cầu `ADMIN_AUTH_ENABLED=true`, nếu không sẽ trả về 403.

> **Lưu ý tránh bẫy chết người**: nếu bạn đã bật `LLM_CHANNELS`, thì `DEEPSEEK_API_KEY` hoặc `OPENAI_API_KEY` bạn viết trực tiếp bên ngoài sẽ **mất hiệu lực hoàn toàn (hệ thống bỏ qua tất cả)**! **Chỉ chọn một trong hai**, tuyệt đối đừng vừa viết chế độ người mới vừa viết chế độ kênh rồi gây xung đột.
> **Lưu ý về Docker**: nếu bạn truyền tường minh các biến như `LITELLM_MODEL`, `LLM_CHANNELS`, `LLM_DEEPSEEK_MODELS` trong `docker compose environment:` hoặc `docker run -e`, sau khi container khởi động lại các biến môi trường này sẽ ghi đè `.env` do trang cài đặt Web ghi, cần sửa đồng bộ cấu hình triển khai.

### Căn cứ tương thích và ghi chú kiểm toán rollback (ghi chú thích ứng của PR lần này)

- Căn cứ tương thích chính thức và lúc chạy gồm hai tầng: tầng thứ nhất là ngữ nghĩa giao diện chính thức (định tuyến OpenAI-compatible của LiteLLM, OpenAI Chat Completions, tài liệu Moonshot/Kimi và mô tả mô hình chính thức); tầng thứ hai là cách phân loại lỗi thực tế dưới ngữ nghĩa runtime hiện tại của repository (`litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`).
- Lần khôi phục tương thích này chỉ dùng chiến lược "phân loại lỗi runtime cục bộ + sửa và thử lại trên từng yêu cầu + bộ đệm trong tiến trình", không ghi vào `.env`, không chuyển đổi cấu hình, chỉ né động các tham số không được hỗ trợ (`temperature`, `top_p`, `presence_penalty`, `frequency_penalty`, `seed`) trên đường thực thi. Nếu muốn rollback, không cần lệnh chuyển đổi bổ sung, chỉ cần khôi phục giá trị cũ.
- Hồi quy và bằng chứng: `tests/test_llm_param_recovery.py`, `tests/test_system_config_service.py`, `tests/test_llm_channel_config.py`, `tests/test_system_config_api.py`, `tests/test_market_analyzer_generate_text.py`, `tests/test_agent_pipeline.py`; rollback import từ desktop và dọn dẹp runtime còn được `test_import_desktop_env_restores_runtime_models_after_cleanup` bao phủ trực tiếp.

---

### Telemetry HMAC cho LLM usage

P0a usage telemetry sẽ tạo dấu vân tay HMAC-SHA256 cho các message thực sự được gửi, dùng để sau này đánh giá xem tiền tố prompt/message giống nhau có ổn định hay không. Tính năng này chỉ ghi vào bản ghi `llm_usage` cục bộ, không thay đổi prompt, tham số provider, cache hint, đầu ra mô hình hay thứ tự fallback.

Nguồn usage được đọc theo ba tầng:

- Ưu tiên đọc trường phản hồi công khai `usage` của provider / LiteLLM.
- Tiếp theo đọc trường phản hồi công khai `usage_metadata` của LiteLLM.
- Cuối cùng mới đọc `_hidden_params["usage"]`, đây là fallback best-effort private/internal của LiteLLM, không phải hợp đồng (contract) công khai ổn định; khi thiếu chỉ có nghĩa là usage/cache telemetry có thể không đầy đủ, không có nghĩa là yêu cầu mô hình thất bại.

Chuẩn hóa cache token chỉ làm allowlisted best-effort normalization. Căn cứ trường bên ngoài và ranh giới runtime như sau, tránh nhầm lẫn giữa hợp đồng ổn định chính thức, hành vi chuẩn hóa hiện tại của LiteLLM và allowlist tương thích của repository:

| Provider / Nguồn | Trường đọc | Căn cứ và ranh giới | Mức độ bao phủ |
| --- | --- | --- | --- |
| OpenAI | `usage.prompt_tokens_details.cached_tokens` | Tài liệu Prompt Caching chính thức cho biết dưới 1024 tokens cũng sẽ trả về `cached_tokens=0`: <https://developers.openai.com/api/docs/guides/prompt-caching> | Bao phủ bằng unit/mock; PR này không chạy OpenAI live smoke |
| Anthropic | `cache_creation_input_tokens` / `cache_read_input_tokens` / `input_tokens` | Tài liệu Prompt Caching chính thức định nghĩa `total_input_tokens = cache_read_input_tokens + cache_creation_input_tokens + input_tokens`: <https://platform.claude.com/docs/en/build-with-claude/prompt-caching> | Bao phủ bằng unit/mock; PR này không chạy Anthropic live smoke |
| Gemini / Vertex AI | Trường chính thức là `UsageMetadata.cachedContentTokenCount`; runtime tiêu thụ các trường snake_case / đã chuẩn hóa mà LiteLLM cung cấp, như `cached_content_token_count`, `cache_read_input_tokens` hoặc `prompt_tokens_details.cached_tokens` | Trường chính thức `UsageMetadata` của Gemini xem <https://ai.google.dev/api/generate-content#UsageMetadata>; repository không thêm native camelCase runtime fallback, ranh giới runtime dựa theo `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0` | Bao phủ bằng unit/mock; PR này không chạy Gemini / Vertex live smoke |
| DeepSeek | `prompt_cache_hit_tokens` / `prompt_cache_miss_tokens` | Tài liệu DeepSeek Chat Completion cho biết `prompt_tokens = prompt_cache_hit_tokens + prompt_cache_miss_tokens`: <https://api-docs.deepseek.com/api/create-chat-completion> | Bao phủ bằng unit/mock; PR này chỉ chạy một lần DeepSeek smoke đã che dữ liệu, không lưu phản hồi đầy đủ |
| Các nền tảng tương thích như GLM / OpenAI-compatible / StepFun | Các giá trị trong allowlist đếm token/cache đã được mô hình hóa có thể ánh xạ sang trường thống nhất | Không tuyên bố hợp đồng cache telemetry ổn định chính thức; chỉ biểu thị best-effort normalization dưới hình dạng LiteLLM / OpenAI-compatible hiện tại, metadata chưa được mô hình hóa sẽ không được lưu bền vững | Bao phủ bằng unit/fixture/mock; PR này không chạy live smoke cho các provider này |
| LiteLLM public response shape | `usage` / `usage_metadata` | Tiêu thụ theo hình dạng response / object `Usage` của cửa sổ phụ thuộc hiện tại `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`; không phải cam kết tương thích LiteLLM 2.x | Được test Analyzer / Agent / usage bao phủ |
| LiteLLM private fallback | `_hidden_params["usage"]` | Fallback best-effort private/internal, không phải hợp đồng công khai ổn định của LiteLLM; chỉ bổ sung streaming usage trong các tình huống hẹp như public usage zero-only/no-signal, không thay đổi tham số yêu cầu tới provider | Bao phủ bằng unit/mock; khi thiếu chỉ ảnh hưởng đến độ đầy đủ của telemetry, không có nghĩa là yêu cầu mô hình thất bại |

```env
LLM_USAGE_HMAC_SECRET=
LLM_USAGE_HMAC_KEY_VERSION=local-v1
```

- Khi `LLM_USAGE_HMAC_SECRET` để trống, hệ thống sẽ tạo `.llm_usage_hmac_secret` trong thư mục dữ liệu, phù hợp để so sánh cục bộ trên một bản triển khai.
- Chỉ khi cần so sánh HMAC giữa các bản triển khai mới cấu hình tường minh cùng một khóa ngẫu nhiên entropy cao; khuyến nghị dùng `openssl rand -hex 32` để tạo.
- `.llm_usage_hmac_secret` là secret artifact cục bộ, đã được bỏ qua theo tên file trong `.gitignore`.
- Khi xoay vòng khóa, cập nhật đồng bộ `LLM_USAGE_HMAC_KEY_VERSION`, tránh so sánh nhầm các HMAC sinh từ khóa khác nhau.
- Đừng dùng lại session secret của đăng nhập, cũng đừng commit khóa thật vào hệ thống quản lý phiên bản hay để lộ trong issue, log, ảnh chụp màn hình.

### Cấu hình provider prompt cache (P1 / P1.5)

Cấu hình prompt cache chỉ kiểm soát việc dự án có ghi cache usage / diagnostics hay không, và việc đường phân tích chính có chủ động gửi provider-specific hint đã được xác minh hay không; nó không kiểm soát implicit / provider-managed cache của các provider như OpenAI, Gemini, DeepSeek.

```env
LLM_PROMPT_CACHE_TELEMETRY_ENABLED=true
LLM_PROMPT_CACHE_HINTS_ENABLED=false
LLM_PROMPT_CACHE_DIAGNOSTICS_LEVEL=off
```

- Khi `LLM_PROMPT_CACHE_TELEMETRY_ENABLED=false`, không lưu bền vững provider raw usage JSON, normalized cache fields và cache decision diagnostics; bản ghi token usage cơ bản vẫn giữ tương thích.
- `LLM_PROMPT_CACHE_HINTS_ENABLED=true` chỉ cho phép đường phân tích chính / analyzer LiteLLM gửi các hint như `prompt_cache_key`, `cache_control`, `user_id` tới provider / route đã được xác minh hoặc smoke test trong registry. Đường Agent hỏi cổ phiếu hiện chỉ ghi capability / usage diagnostics, không chủ động gửi provider-specific hints. OpenAI-compatible gateway chưa biết mặc định chỉ có telemetry.
- `LLM_PROMPT_CACHE_DIAGNOSTICS_LEVEL=basic` chỉ cung cấp các enum không nhạy cảm như provider, api surface, verification status, hint applied / disabled reason trong debug log và đối tượng quan sát được trong test. `debug` trong cùng phạm vi cung cấp thêm HMAC-derived route/cache diagnostics và matched caps id, nhưng vẫn cấm raw prompt, request body, message content, nguyên văn cổ phiếu/người dùng, webhook hay API key; các chẩn đoán này không phải Usage API công khai hay đầu ra thông thường của trang cài đặt.
- Provider Cache Capability Registry là bảng năng lực thủ công ở cấp code trong `src/llm/provider_cache.py`. Các mục có `doc_sources`, `last_verified_at` và `verification_status`; khi thêm provider hoặc nâng cấp LiteLLM cần cập nhật đồng bộ mục và test.
- Prompt cache key, route key và DeepSeek session isolation dùng lại `LLM_USAGE_HMAC_SECRET` / `.llm_usage_hmac_secret` để làm HMAC phân tách theo domain, không thêm secret riêng cho prompt-cache.

### Legacy message stability audit (P0.5a)

P0.5a bổ sung các trường kiểm toán độ ổn định nội bộ cho legacy message `[system, user]` trên đường phân tích từng mã thông thường, tiếp tục ghi vào `llm_usage` cục bộ. Nó dùng lại message HMAC ở trên, không sửa nội dung prompt, thứ tự message, tham số yêu cầu tới provider, cache hint, đầu ra mô hình, thứ tự fallback, cũng không mở rộng Usage API công khai hay trang Web.

Các trường mới chỉ dùng cho chẩn đoán của người bảo trì:

- `language`, `market_group`, `analysis_mode`, `legacy_prompt_mode`, `provider`, `transport`, `message_count` mô tả ngữ cảnh định tuyến ít nhạy cảm của lần gọi phân tích từng mã thông thường này.
- `skill_config_hmac` là HMAC-SHA256 sinh từ đoạn skill prompt đã phân giải, chiến lược skill mặc định và chế độ legacy prompt, dùng để đánh giá system message có thay đổi theo skill configuration hay không; không lưu nguyên văn skill.
- `known_dynamic_marker_positions` là JSON string, chỉ ghi `marker_name`, `message_role`, `char_offset`; không lưu mã cổ phiếu, tên cổ phiếu, ngày, nội dung tin tức, giá trị thị trường, headers, response text hay đoạn prompt.
- `estimated_total_prompt_tokens`, `approx_common_prefix_chars`, `approx_common_prefix_tokens` được ước tính dựa trên canonical render ổn định trong dự án: ghép `role + "\n" + content` theo thứ tự message, và nối bằng dấu phân tách cố định. Cách tính này không tuyên bố tương đương với wire bytes thực của provider.
- `char_offset` là vị trí của marker trong `content` của message tương ứng; `approx_common_prefix_chars` là số ký tự từ điểm bắt đầu canonical render đến trước marker động đã biết đầu tiên. Khi không có marker, các trường common-prefix là `NULL`.
- Ước tính token dùng `ceil(chars / 3)`, chỉ dùng cho diagnostics, không thay thế provider usage, cũng không tham gia đánh giá ngưỡng cache; với nội dung tiếng Trung có thể bị thấp hơn thực tế.

P0.5a không đưa vào PromptBlock IR, `block_id`, `stability_class`, `static_prefix_hash` hay `dynamic_context_hash`. Các đường Agent, research và market review tạm thời chưa tích hợp kiểm toán này.

---

## Cách 3: Cấu hình nâng cao bằng YAML (phù hợp người dùng thành thạo muốn tùy biến)

**Mục tiêu:** Tôi không ngại ngưỡng học tập, tôi muốn quyền kiểm soát cao nhất, tôi muốn dùng quy tắc gốc để xây dựng độ sẵn sàng cao cấp doanh nghiệp!

Tầng này ánh xạ trực tiếp tới năng lực định tuyến của LiteLLM ở tầng dưới, hỗ trợ các thao tác như tải đồng thời cao, tự động thử lại, cân bằng tải theo RPM/TPM.

### Hướng dẫn cấu hình cho chế độ chạy cục bộ / triển khai Docker

1. Trong `.env` chỉ giữ một dòng khai báo trỏ tới:
   ```env
   LITELLM_CONFIG=./litellm_config.yaml
   ```
2. Tạo một `litellm_config.yaml` ở thư mục gốc dự án (có thể tham khảo `docs/examples/litellm_config.example.yaml` đi kèm).

Ví dụ `litellm_config.yaml`:
```yaml
model_list:
  - model_name: my-smart-model
    litellm_params:
      model: deepseek/deepseek-v4-flash
      api_base: https://api.deepseek.com
      api_key: "os.environ/MY_CUSTOM_SECRET_KEY"  # Đọc Key từ biến môi trường, an toàn chống lộ

  # Mô hình cục bộ Ollama (không cần api_key)
  - model_name: ollama/qwen3:8b
    litellm_params:
      model: ollama/qwen3:8b
      api_base: http://localhost:11434
```

### Hướng dẫn cấu hình GitHub Actions

1. `Settings` → `Secrets and variables` → `Actions`. Cấu hình không nhạy cảm (như tên mô hình, công tắc, Base URL) có thể đặt ở `Secret` hoặc `Variables`; mọi trường khóa bí mật như `*_API_KEY` / `*_API_KEYS` và `LLM_<NAME>_API_KEY` / `LLM_<NAME>_API_KEYS`, hãy thống nhất đặt qua `New repository secret` ở tab `Secret`

2. Cấu hình theo bảng dưới; chỉ khi toàn bộ cấu hình bắt buộc được cấu hình đúng, chế độ cấu hình nâng cao YAML mới có hiệu lực; cách viết file cấu hình YAML có thể tham khảo `docs/examples/litellm_config.example.yaml` đi kèm

| Tên Secret | Mô tả | Bắt buộc |
|------------|------|:----:|
| `LITELLM_CONFIG` | Đường dẫn file cấu hình định tuyến mô hình nâng cao, thường cấu hình `./litellm_config.yaml` | Bắt buộc |
| `LITELLM_MODEL` | Tên mô hình chính mặc định hoặc alias định tuyến | Bắt buộc |
| `LITELLM_CONFIG_YAML` | Chứa nội dung file cấu hình YAML, có thể không cần commit file thật vào repository | Tùy chọn |
| `LITELLM_API_KEY` | Dùng để lưu API Key, có thể tham chiếu trong file cấu hình (theo cách tham chiếu biến môi trường). Vì GitHub Actions bắt buộc phải chỉ định các biến môi trường được nhập, nên bạn không thể tự do đặt tên biến môi trường như ở chế độ chạy cục bộ | Tùy chọn, bắt buộc phải cấu hình trong repository secret |
| `ANTHROPIC_API_KEY` | Nếu cần nhiều API Key, tên biến này cũng có thể tận dụng | Tùy chọn, bắt buộc phải cấu hình trong repository secret |
| `OPENAI_API_KEY` | Tương tự trên, có thể dùng để lưu API Key | Tùy chọn, bắt buộc phải cấu hình trong repository secret |

Chế độ kênh không cần tải lên file YAML. `00-daily-analysis.yml` đi kèm repository đã truyền tường minh các trường thường dùng sau:

- Lựa chọn runtime: `GENERATION_BACKEND`, `GENERATION_FALLBACK_BACKEND`, `GENERATION_BACKEND_TIMEOUT_SECONDS`, `GENERATION_BACKEND_MAX_OUTPUT_BYTES`, `GENERATION_BACKEND_MAX_CONCURRENCY`, `LOCAL_CLI_BACKEND_MAX_CONCURRENCY`, `AGENT_GENERATION_BACKEND`, `LLM_CHANNELS`, `LITELLM_MODEL`, `LITELLM_FALLBACK_MODELS`, `AGENT_LITELLM_MODEL`, `VISION_MODEL`, `VISION_PROVIDER_PRIORITY`, `LLM_TEMPERATURE`, `LLM_USAGE_HMAC_SECRET`, `LLM_USAGE_HMAC_KEY_VERSION`, `LLM_PROMPT_CACHE_TELEMETRY_ENABLED`, `LLM_PROMPT_CACHE_HINTS_ENABLED`, `LLM_PROMPT_CACHE_DIAGNOSTICS_LEVEL`
- Nhiều Key: `GEMINI_API_KEYS`, `ANTHROPIC_API_KEYS`, `OPENAI_API_KEYS`, `DEEPSEEK_API_KEYS` (workflow hiện chỉ nhập từ repository secrets, không đọc Variables cùng tên)
- Tên kênh thường dùng: `primary`, `secondary`, `aihubmix`, `deepseek`, `dashscope`, `zhipu`, `moonshot`, `minimax`, `volcengine`, `siliconflow`, `openrouter`, `gemini`, `anthropic`, `openai`, `ollama`

Ví dụ khi cấu hình `LLM_CHANNELS=primary,deepseek` trong GitHub Actions, cần cấu hình đồng bộ `LLM_PRIMARY_*` / `LLM_DEEPSEEK_*`. Trong đó `LLM_<NAME>_API_KEY` / `LLM_<NAME>_API_KEYS` hiện cũng chỉ được nhập từ repository secrets; nếu bạn đặt các giá trị này trong Variables, runtime sẽ không có hiệu lực. Nếu dùng tên kênh tùy chỉnh (như `my_proxy`), GitHub Actions còn bắt buộc phải thêm tường minh ánh xạ `LLM_MY_PROXY_*` tương ứng trong `env:` của workflow; `.env` cục bộ và Docker không chịu giới hạn này.


> **Nguyên tắc loại trừ lẫn nhau của ba tầng cấu hình**: YAML có độ ưu tiên cao nhất! Chỉ cần đã cấu hình YAML, **chế độ kênh** và **chế độ tối giản cho người mới** đều bị bỏ qua. Thứ tự ưu tiên của hệ thống là: `Cấu hình YAML > Chế độ kênh > Một mô hình tối giản`.

---

## Tính năng mở rộng: Cấu hình mô hình đọc ảnh (Vision)

Một số tính năng cụ thể trong hệ thống (ví dụ tải lên ảnh chụp màn hình phần mềm chứng khoán, để AI trích xuất mã cổ phiếu trong ảnh và đưa vào danh mục cổ phiếu theo dõi) bắt buộc phải dùng mô hình có "năng lực thị giác". Bạn cần chỉ định riêng cho nó một mô hình hiểu được hình ảnh trong `.env`.

```env
# Chỉ định tên mô hình chuyên dùng để đọc ảnh
VISION_MODEL=openai/gpt-5.5
# Đừng quên điền API KEY của nhà cung cấp tương ứng; nếu là kênh tương thích OpenAI thì cung cấp OPENAI_API_KEY:
# OPENAI_API_KEY=xxx
```

**Cơ chế đọc ảnh dự phòng:** để phòng khi thỉnh thoảng bị "đình công", hệ thống có sẵn chiến lược chuyển đổi. Nếu gọi mô hình thị giác chính thất bại, nó sẽ theo thứ tự dưới đây thử tìm xem có Key của mô hình đọc ảnh khác hay không:
```env
# Thứ tự dự phòng mặc định:
VISION_PROVIDER_PRIORITY=gemini,anthropic,openai
```

---

## Kiểm tra và xử lý lỗi (Troubleshooting)

Cấu hình xong mà vẫn thấp thỏm không biết đúng chưa? Gõ các lệnh dưới đây trong dòng lệnh (Terminal) để "khám bệnh":

- `python scripts/check_env.py --config`: chỉ kiểm tra logic trong file cấu hình `.env` viết đúng chưa, có thiếu gì không. (Có kết quả ngay, không gọi mạng, chỉ kiểm tra chính tả văn bản cục bộ)
- `python scripts/check_env.py --llm`: hệ thống sẽ thật sự gửi một câu chào tới mô hình ngôn ngữ lớn, để bạn tận mắt thấy câu trả lời của nó. Cách này kiểm tra triệt để **mạng có thông không, tài khoản có bị nợ phí không**.

### Bàn giải đáp các lỗi thường gặp

| Gặp lỗi kỳ quặc gì? | Thủ phạm có thể là gì? | Xử lý thế nào? |
|----------------------|----------------------|------------------|
| **Giao diện báo chưa cấu hình mô hình chính** | Hệ thống không biết rốt cuộc bạn muốn dùng mô hình nào của hãng nào | Viết một câu rõ ràng trong `.env`: `LITELLM_MODEL=provider/<tên-mô-hình>`. Ví dụ `openai/gpt-5.5` |
| **Tôi đã điền Key của nhiều hãng, tại sao chỉ có một cái có hiệu lực? Sửa cũng không ăn thua?** | Bạn đã viết lẫn **chế độ tối giản** và **chế độ kênh**! | Quyết định đi theo một đường đến cùng — muốn đơn giản thì xóa các dòng bắt đầu bằng `LLM_CHANNELS`; muốn có chuyển đổi dự phòng phong phú thì chuyển toàn bộ vào biên chế dưới `LLM_CHANNELS`. |
| **Mã lỗi báo 400 hoặc 401 hoặc Invalid API Key** | API Key điền sai, sao chép thiếu một đoạn, nạp tiền tài khoản chưa về, hoặc gõ sai tên mô hình (cực kỳ phổ biến). | 1. Kiểm tra Key đã sao chép có lỡ dính khoảng trắng ở đầu/cuối không.<br> 2. Kiểm tra cuối Base URL có thiếu `/v1` không.<br> 3. Kiểm tra tên mô hình có thiếu tiền tố kiểu `openai/` không! |
| **Kimi K2.6 báo `invalid temperature` (có thể nhắc chỉ cho phép `1.0` hoặc `0.6`)** | Mô hình này yêu cầu temperature cố định khác nhau theo chế độ thinking / non-thinking; cấu hình cũ hoặc điểm gọi có thể vẫn đang truyền `0.7`. | Sau khi nâng cấp, hệ thống sẽ tự động dùng `temperature=1.0` cho yêu cầu mặc định / thinking của `kimi-k2.6`; nếu bạn tắt tường minh thinking trong định tuyến LiteLLM YAML, thì tự động đổi sang `0.6`. Tên mô hình nên viết là `openai/kimi-k2.6` và dùng kèm Base URL tương thích OpenAI cùng API Key của Moonshot / nền tảng tổng hợp. Fallback không phải Kimi vẫn tiếp tục dùng `LLM_TEMPERATURE` bạn đã cấu hình. |
| **Dòng GPT-5 / o báo không hỗ trợ `temperature` hoặc chỉ cho phép giá trị mặc định** | Các mô hình này chỉ chấp nhận tham số lấy mẫu mặc định của server, nhưng điểm gọi cũ sẽ truyền tường minh `0.7`. | Sau khi nâng cấp, tầng yêu cầu sẽ bỏ `temperature` để server dùng giá trị mặc định; `LLM_TEMPERATURE` trong `.env` / cài đặt Web sẽ không bị viết lại, chuyển lại mô hình thông thường thì vẫn gửi theo giá trị ban đầu. |
| **Quay vòng mãi không dừng, cuối cùng báo Timeout / ConnectionRefused, v.v.** | 1. Dùng bản gốc nước ngoài (như Google, OpenAI) từ trong nước (Trung Quốc) mà không bật proxy nên bị chặn.<br>2. Máy chủ đám mây bạn mua hoàn toàn không ra được mạng quốc tế. | Rất khuyến nghị dùng **dịch vụ chính thức trong nước** (như DeepSeek, Alibaba) hoặc các **giao diện trung chuyển tổng hợp tương thích OpenAI**. Vì trạm trung chuyển đã giải quyết giúp bạn vấn đề mạng. |
| **Ollama báo 404, `Could not get model info` hoặc `api/generate/api/show`** | Dùng nhầm `OPENAI_BASE_URL` để cấu hình Ollama, hệ thống sẽ ghép URL sai | Đổi sang dùng `OLLAMA_API_BASE=http://localhost:11434` hoặc chế độ kênh (`LLM_CHANNELS=ollama` + `LLM_OLLAMA_BASE_URL`) |

*Lời dặn của người dùng lão luyện: nếu bạn bật **chế độ Agent (hỏi cổ phiếu với suy luận sâu và tìm kiếm mạng)**, theo kinh nghiệm, nên chọn mô hình lớn có năng lực suy luận logic mạnh hơn như `deepseek-v4-pro`. Nếu để tiết kiệm mà dùng mô hình nhỏ để chạy Agent, năng lực logic của nó nhiều khả năng không theo kịp, không những không đạt kỳ vọng mà còn chạy không một loạt quy trình rỗng.*
