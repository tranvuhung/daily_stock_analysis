# Đánh giá Agent Trajectory (bản tối thiểu, Refs #1956)

## Định vị

`evals/agent_trajectory/` cung cấp một **pipeline đánh giá quỹ đạo tối thiểu chạy được offline**: dùng `tool_calls_log + AgentResult` thật để chạy một mẫu golden, xuất báo cáo JSON có cấu trúc và tóm tắt văn bản ngắn dễ đọc. Kết quả đánh giá là **reporter chứ không phải gate** —— vi phạm chỉ số chỉ phản ánh trong báo cáo, không làm tiến trình thất bại và cũng không đưa vào cổng chặn CI.

- Tầng chỉ số (`metrics.py`) là hàm thuần: chỉ tiêu thụ log quỹ đạo và mẫu golden, không import `src/`, không truy cập mạng, không gọi LLM, có thể kiểm thử đơn vị offline.
- Entry point (`run_eval.py`) dựng executor thật qua `build_agent_executor()`, dùng cùng hook bắt thực thi với `src/core/pipeline.py`, tiêu thụ sản phẩm thật.
- Entry point chỉ hỗ trợ **chạy agent đơn** (`AGENT_ARCH=single`, mặc định): khi `AGENT_ARCH=multi` thì factory trả về orchestrator, quỹ đạo của nó là phần ghép số bước cục bộ của từng stage, `total_steps` là số stage, không tương thích với hợp đồng chỉ số của runner đơn——entry point báo lỗi rõ ràng và thoát trước khi dựng (mã thoát 1).
- Entry point dùng registry công cụ thật để kiểm tra golden: `expected_tools` viết sai hoặc đã lỗi thời sẽ bị coi là mẫu không hợp lệ (mã thoát 1), thay vì lặng lẽ tiếp tục chấm điểm theo tỷ lệ trúng thấp.
- Lần này cố định **hợp đồng chỉ số tối thiểu**; guard theo cổ phiếu, `arguments_summary` của Codex và các ngữ nghĩa mở rộng khác được để rõ ràng cho PR sau (xem «Không thuộc phạm vi» ở cuối tài liệu).

## Bắt đầu nhanh

```bash
# Chạy một mẫu (LLM thật, phụ thuộc mô hình đã cấu hình cục bộ)
python evals/agent_trajectory/run_eval.py --sample HPG_technical

# Chạy toàn bộ mẫu và xuất JSON có cấu trúc (khoá theo id mẫu)
python evals/agent_trajectory/run_eval.py --all --json-out eval_report.json
```

Tham số:

| Tham số | Giải thích |
| --- | --- |
| `--sample ID` / `--all` | Bắt buộc chọn một trong hai: chạy một mẫu golden hoặc toàn bộ |
| `--golden-path PATH` | Đường dẫn JSON golden tuỳ chỉnh (mặc định `golden_samples.json` cạnh module) |
| `--json-out PATH` | Ghi báo cáo JSON có cấu trúc (khi `--all` là object khoá theo id) |

Mã thoát: `0` chạy thành công (kể cả có vi phạm); `1` tải golden (kể cả `expected_tools` không có trong registry công cụ thật) / chọn mẫu / tải registry công cụ thất bại / dựng executor (kể cả từ chối `AGENT_ARCH=multi`) / chạy thất bại (kể cả executor trả về `success=false`, như chưa cấu hình provider, lỗi LLM, timeout, cạn max_steps, phân tích dashboard thất bại); `2` dùng sai cú pháp.

## Hợp đồng chỉ số tối thiểu được cố định

Với mỗi mục `tool_calls_log` (hợp đồng runner: mỗi mục gồm `step / tool / arguments / success / duration / result_length / cached`, tuỳ chọn `timeout` / `guarded`), chỉ thống kê:

| Chỉ số | Định nghĩa |
| --- | --- |
| `expected_hit_rate` / `missing_expected` | Công cụ kỳ vọng được tính trúng theo **tên công cụ** (bản này không xét theo chiều cổ phiếu); `expected_total` là số kỳ vọng sau khi khử trùng lặp |
| `optional_tools_used` | Công cụ thực tế được gọi nằm ngoài tập kỳ vọng; khi `allow_optional_tools=false` thì ghi là vi phạm |
| `redundant_calls` | Mỗi lần xuất hiện của cùng cặp (tool, args-key) sau lần xuất hiện đầu tiên (bất kể thành công hay thất bại). args-key = `json.dumps(arguments, sort_keys=True, default=str)`, cùng ý tưởng với khoá cache runtime |
| `retries` | Thử lại cùng cặp (tool, args-key) ngay sau một lần **thất bại**; `retries ⊆ redundant_calls`. Thành công sẽ xoá trạng thái thất bại của cặp đó: `fail → success → success` chỉ tính 1 lần retry (lần success sau chỉ tính là dư thừa) |
| `failed_calls` | Số mục có `success=false` |
| `cached_calls` | Số mục có `cached=true` (ngữ nghĩa runner: dùng lại kết quả thất bại không thể thử lại) |
| `distinct_steps` / `max_steps_touched` | Lấy giá trị lớn hơn giữa step trong log và `AgentResult.total_steps` (vòng trả lời thuần cuối cùng không sinh lượt gọi công cụ, log sẽ đánh giá thấp); `max_steps_touched` là heuristic `max(step) >= allowed_max_steps` |

## Schema mẫu golden

`golden_samples.json` là một mảng, các trường:

| Trường | Kiểu | Giải thích |
| --- | --- | --- |
| `id` | string | id mẫu duy nhất (bắt buộc) |
| `task_description` | string | Văn bản tác vụ giao cho executor (bắt buộc) |
| `stock_code` | string | Truyền nguyên dạng vào runner context (`{"stock_code": ...}`); chuỗi rỗng = không có context; không tham gia chấm điểm |
| `expected_tools` | string[] | Tên công cụ kỳ vọng (bắt buộc, không rỗng, không trùng lặp) |
| `allowed_max_steps` | int | Heuristic ngân sách số bước (mặc định 10, >= 1) |
| `allow_optional_tools` | bool | Có chấp nhận công cụ ngoài kỳ vọng hay không (mặc định true) |

Kiểm tra: đường tải (`load_golden_samples`) từ chối trực tiếp mẫu không hợp lệ; đường dựng trực tiếp (`compute_trajectory_metrics`) báo từng vi phạm với câu chữ hoàn toàn giống validator, hợp đồng của hai đường được giữ nhất quán theo cấu trúc. `known_tool_names` có thể được inject registry công cụ thật để kiểm tra thành viên (bản thân tầng metrics không import `src/`); entry point `run_eval.py` sẽ tự động inject registry công cụ thật.

## Schema báo cáo JSON

Một mẫu:

```json
{
  "sample_id": "HPG_technical",
  "task_description": "…",
  "stock_code": "HPG",
  "metrics": { "expected_hit_rate": …, "expected_total": …, "…": "… tổng cộng 11 trường" },
  "violations": ["…"]
}
```

Khi `--all --json-out` thì lớp ngoài là object khoá theo `{sample_id: <object ở trên>}`.

## Không thuộc phạm vi (PR sau)

- Xét trúng theo chiều cổ phiếu và ngữ nghĩa chặn của guard (`guarded` / vi phạm gọi vượt ranh giới)
- Nhận diện phương ngữ `arguments_summary` của Codex App Server
- Bất kỳ `.env` / cấu hình runtime và cổng chặn CI nào (PR này không thay đổi `src/`, không ảnh hưởng luồng phân tích hiện có)
