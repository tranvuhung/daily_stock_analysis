# Hợp đồng khuyến nghị đầu tư đa chiến lược: ngữ nghĩa Baseline, hội tụ Phase 1, ranh giới Phase 2/3/4

Trang này là tài liệu chuyên đề của Issue #1964 "Khuyến nghị đầu tư đa chiến lược", dùng để ghi lại **ranh giới hội tụ ngữ nghĩa** trong hệ thống khi có từ 2 quan điểm chiến lược/kỹ năng (skill) trở lên: tập bằng chứng hợp lệ, cô lập quan điểm không hợp lệ, phân nhóm phe, mức đồng thuận, tính nhất quán giữa các bề mặt tiêu thụ. Baseline chịu trách nhiệm ranh giới hợp đồng và kiểm kê hiện trạng; Phase 1 chỉ hoàn thành, trong phạm vi hợp đồng Baseline, việc phân loại tập bằng chứng hợp lệ, tổng hợp tất định `strategy_synthesis`, hội tụ prompt của DecisionAgent, tính nhất quán của bốn renderer và bao phủ phản ví dụ E2E; Phase 1.5 bổ sung, trên hợp đồng Phase 1, suy luận cộng tác có kiểm soát v0 (mediator_v0), chỉ ghi lại vấn đề xung đột, phản hồi của chiến lược, điều chỉnh softened và lý do chiết giảm độ tin cậy; Phase 1.6 bổ sung LLM mediator v1 có thể inject (llm_mediator_v1), chỉ cho phép sửa đổi có cấu trúc hợp lệ theo schema, và fallback về v0 khi thiếu, lỗi hoặc vượt giới hạn; Phase 1.7 bổ sung strategy self-review v2 có thể inject (self_review_v2), chỉ cho phép các chiến lược tham gia xung đột tự rà soát theo schema cố định, và khi bất kỳ bên tham gia nào vượt giới hạn thì toàn bộ lượt fallback về baseline; Phase 1.8 bổ sung phép chiếu sửa đổi v3 (revision_projection), chỉ xem trước tín hiệu tổng hợp, độ tin cậy và trạng thái xung đột sau khi chấp nhận các sửa đổi softened, không ghi đè `final_signal` có thẩm quyền; Phase 1.9 bổ sung suy luận cộng tác nhiều vòng có thể cấu hình v4 (multi_round_v4), tiếp tục sửa đổi có cấu trúc theo `max_rounds` và giữ lại `round_history`, khi bất kỳ vòng nào vượt giới hạn thì quay về kết quả đã được xác thực của vòng trước; Phase 2 chỉ bổ sung, theo hợp đồng Phase 1/1.5/1.6/1.7/1.8/1.9, điều phối song song 2–4 chiến lược và điều phối theo giai đoạn; Phase 3 chỉ bổ sung, trên Phase 2, hiển thị đầy đủ đa ngôn ngữ ở frontend; Phase 4 chỉ bổ sung, trong cùng `CONTRACT_VERSION = "1.0"`, vòng phản hồi trọng số dựa trên Skill Outcome thực. Mọi ràng buộc của Baseline có hiệu lực vĩnh viễn với các Phase sau; Phase N không được âm thầm hạ cấp các ranh giới đã được chốt cứng trong Baseline.

## Ranh giới mẫu Skill opinion (Issue #1904 P2 PR1)

`AgentRuntimeFacts.skill_opinions` chỉ chiếu các trường ít nhạy cảm của SkillAgent riêng lẻ: `skill_id`, `signal` canonical, `confidence` và thời điểm của opinion. `skill_consensus` / `strategy_consensus`, DecisionAgent, các Agent cơ sở và Invalid Opinion đều không được vào tập này; nếu trong cùng một lần chạy có nhiều quan điểm hợp lệ cho cùng một `skill_id`, chỉ giữ lại quan điểm cuối cùng. Khi phân tích lần đầu, SkillAgent bắt buộc từ chối confidence không phải số, không hữu hạn hoặc nằm ngoài `[0, 1]`; AgentOpinion giữ lại cờ hợp lệ của đầu vào để RuntimeFacts kiểm tra phòng thủ, cấm clamp đầu vào không hợp lệ rồi tiếp tục dùng làm mẫu hợp lệ.

Sau khi lịch sử phân tích được lưu thành công, Pipeline ghi sidecar `skill_opinion_samples` theo kiểu best-effort. Việc kiểm tra sự tồn tại của lịch sử cha và chèn mẫu bắt buộc nằm trong cùng một transaction ghi nguyên tử của SQLite; việc xoá lịch sử tái sử dụng cùng transaction ghi và locked retry; dù chèn hay xoá chạy trước, đều không được để lại mẫu mồ côi. Khoá idempotent là `(analysis_history_id, skill_id, sample_schema_version)`; chạy lặp lại không được ghi đè mẫu bất biến đã lưu lần đầu. Ghi thất bại chỉ ghi lại loại lỗi ít nhạy cảm, không được làm thất bại luồng chính của báo cáo, bản ghi lịch sử hay DecisionSignal.

Hiện tại `sample_schema_version=skill-opinion-sample-v1`. `skill_version` và `horizon` chỉ được giữ làm vị trí tương thích với giá trị rỗng: định nghĩa Skill và đầu ra SkillAgent hiện có không có hợp đồng phiên bản và chu kỳ đáng tin cậy, nên ở giai đoạn này không được đoán hay giả mạo từ `raw_data` của LLM. PR1 không tạo outcome, không cung cấp thống kê hiệu quả skill, không triển khai `get_skill_summary()`, cũng không thay đổi trọng số của `AgentMemory` / `SkillAggregator`.

## Ranh giới Skill Opinion Outcome (Issue #1904 P2)

`skill_opinion_outcomes` biểu diễn kết quả hậu nghiệm độc lập của một `skill_opinion_sample` bất biến dưới một `horizon` và một `engine_version`, khoá duy nhất là `(skill_opinion_sample_id, horizon, engine_version)`. Horizon ban đầu chỉ cho phép `1d`, `3d`, `5d`, `10d`; `limit` của mỗi lần chạy giới hạn số outcome key `sample × horizon` cần xử lý, không phải số sample. Horizons rỗng tường minh, bộ lọc skill/stock để trống và limit vượt giới hạn bắt buộc fail closed, không được thoái hoá thành chạy toàn bộ.

Mỗi outcome chỉ dùng `signal` canonical của chính sample đó, không được đọc quyết định Agent cuối cùng, `skill_consensus` hay signal của skill khác. `strong_buy` / `buy` được đánh giá theo bullish, `strong_sell` / `sell` theo bearish; lợi nhuận theo hướng phải lớn hơn 0 nghiêm ngặt mới là `hit`, lợi nhuận bằng 0 là `miss`. `hold` được lưu là `observational` sau khi cửa sổ giá đầy đủ, không tạo ra tính đúng về hướng.

Ngày phân tích lịch sử lấy từ `enhanced_context.date`, chỉ khi thiếu mới fallback về ngày tạo bản ghi lịch sử. Backtest và Outcome dùng chung việc phân giải danh tính cổ phiếu, việc dựng lại snapshot thị trường cũ được hỗ trợ và việc xác định session khởi đầu có thẩm quyền: ưu tiên dùng `market_phase_summary.effective_daily_bar_date` hợp lệ và nhất quán với thị trường; khi thiếu trường này, chỉ suy ra khi phase và lịch giao dịch chứng minh được điểm khởi đầu, nếu không thì fail closed, không cho phép chọn một nến ngày local tuỳ ý sớm hơn. Outcome chỉ chấp nhận `expected_start_date` đã qua bước xác định. Để tương thích với lịch sử sẵn có, Backtest có thể phát lại chỉ đọc qua `backtest_start_date` tường minh khi bar local chính xác tương ứng với `effective_daily_bar_date` không phải session đã tồn tại; fallback này không thuộc mẫu Outcome có thẩm quyền, không kích hoạt refill ngày không hợp lệ, cũng không vào thống kê Skill Outcome hay hiệu chỉnh trọng số. Resolver cửa sổ dùng chung ưu tiên cửa sổ đầy đủ tại điểm khởi đầu được chỉ định, và bar khởi đầu cùng các forward bars bắt buộc đến từ cùng một stored code shape, không được ghép giữa các ứng viên.

Với Outcome, khi session khởi đầu có thẩm quyền đã được xác định nhưng bar khởi đầu tương ứng chưa được ghi, hoặc nến ngày local trong tương lai chưa đủ, thì lưu thành `pending` có thể thử lại. Các key ứng viên được điều phối công bằng theo thời điểm thử gần nhất (khi chưa có outcome thì theo thời điểm tạo sample); mỗi lần thử lại sẽ làm mới `pending.updated_at` và chuyển nó xuống cuối hàng đợi, tránh việc các key thiếu liên tục được thêm mới làm "chết đói" các lần thử lại cũ, cũng tránh việc thử lại ngược lại chặn mẫu mới. Các metadata không hợp lệ vĩnh viễn như `effective_daily_bar_date` hỏng hoặc muộn hơn ngày phân tích, thị trường của cổ phiếu xung đột với thị trường của snapshot, và không thể chứng minh điểm khởi đầu từ phase và lịch giao dịch đáng tin cậy, được lưu thành trạng thái cuối `unable`, không được ngụy trang thành `missing_start_bar` để thử lại liên tục. Trong cùng một engine version chỉ `pending` được cập nhật; `evaluated`, `observational`, `unable` đều không được ghi đè; thay đổi quy tắc bắt buộc tăng engine version. Việc xoá lịch sử dọn dẹp tường minh theo thứ tự outcome → sample → history trong cùng một transaction ghi, không được phụ thuộc vào công tắc khoá ngoại của SQLite.

Giai đoạn cốt lõi Outcome (#2116) dựa trên #2073 đã merge, chỉ cung cấp phần cốt lõi Outcome evaluator, repository và service, khi đó chưa bao gồm thống kê hiệu quả, mức đủ mẫu, xếp hạng hay điều chỉnh trọng số. Giai đoạn thống kê chỉ đọc sau đó được định nghĩa riêng ở mục dưới; giai đoạn này vẫn không thêm API quản trị, Schema, OpenAPI hay kích hoạt tự động trong Pipeline chính, cũng không điều chỉnh trọng số lúc chạy. Nếu sau này cần điểm vào vận hành, phải được xem xét độc lập dựa trên bên gọi thực tế và hợp đồng quyền hạn.

### Thống kê hiệu quả Skill Opinion Outcome

Thống kê Outcome là bề mặt dữ liệu chỉ đọc, chia bucket độc lập theo `skill_id + horizon + engine_version`. Không bucket nào được mượn horizon khác của cùng skill, skill khác, engine version khác hay mẫu toàn cục để mở khoá chỉ số. Ngưỡng cố định hiện tại là `evaluated >= 30`; chỉ các `hit` / `miss` sinh ra từ signal của chính opinion skill riêng lẻ mới được tính vào evaluated, `pending`, `observational` và `unable` chỉ được giữ số đếm, không tính vào mức đủ mẫu.

Khi thiếu mẫu, `sample_status` của bucket là `observational`, số đếm vẫn được trả về, nhưng `hit_rate_pct`, `miss_rate_pct`, `avg_directional_return_pct` và `unable_rate_pct` đều là `null`, không được xuất xếp hạng hay suy ra trọng số. Khi đủ mẫu, tỷ lệ hit/miss lấy `hit + miss` làm mẫu số, lợi nhuận theo hướng trung bình chỉ dùng các evaluated rows; tỷ lệ unable lấy các bản ghi trạng thái cuối `evaluated + observational + unable` làm mẫu số, `pending` tạm thời không được làm loãng tỷ lệ thất bại vĩnh viễn.

Bản thân giai đoạn thống kê chỉ đọc (PR #2119) không sửa `BacktestService.get_skill_summary()`, `AgentMemory` hay `SkillAggregator`, cũng không thêm API, kích hoạt tự động trong Pipeline hay hiển thị trên Web; Phase 4 ở phần sau của trang này tích hợp độc lập trọng số lúc chạy thận trọng trên hợp đồng thống kê đó. Triển khai kết hợp hiện tại vẫn chỉ tiêu thụ chỉ đọc các Outcome đã được lưu bền vững, không chịu trách nhiệm tự động kích hoạt evaluator.

## Thuật ngữ và ranh giới

Repository hiện có nhiều bề mặt dữ liệu mang tên opinion / signal / consensus / synthesis; Baseline bắt buộc khử nhập nhằng trước, tránh viết nhầm cấu trúc runtime hiện có thành phase tương lai.

| Thuật ngữ | Ý nghĩa hiện tại | Bên tiêu thụ chính hiện tại | Ranh giới Baseline |
| --- | --- | --- | --- |
| `AgentOpinion` | Lớp dữ liệu quan điểm trong `src/agent/protocols.py` do mọi Agent (gồm SkillAgent, TechnicalAgent, IntelAgent, RiskAgent, DecisionAgent) tạo ra, gồm `agent_name` / `signal` / `confidence` / `reasoning` / `key_levels` / `raw_data`. | Orchestrator, Aggregator, DecisionAgent, Disagreement, Renderer | Được ghi nhận là vật mang quan điểm gốc; Baseline không thêm trường, cũng không tách `AgentOpinion` thành hai loại. |
| `StrategyOpinion` | View chuẩn hoá nội bộ trong `src/agent/protocols.py`, gồm `skill_id` / `signal` / `original_signal` / `invalid_signal`; chỉ dùng bên trong Aggregator/Synthesizer. | `SkillAggregator`, `ConflictDetector`, `StrategySynthesizer` | Được ghi nhận là view chuẩn hoá cho tính toán nội bộ, không vào `ctx.opinions`, không vào payload công khai, không vào prompt của DecisionAgent. |
| Signal / Canonical Signal | Nhãn chuẩn hoá của tín hiệu giao dịch; giá trị Canonical chỉ giới hạn trong năm chuỗi chữ thường `strong_buy` / `buy` / `hold` / `sell` / `strong_sell`. | Toàn chuỗi | Được ghi nhận là dạng đầu vào duy nhất được phép cho mọi tính toán phía sau; alias chữ hoa, `"strong buy"`, giá trị gốc của enum Signal đều phải được chuyển thành canonical qua `normalize_strategy_signal()` trước khi tham gia tính toán. |
| Valid Opinion / Invalid Opinion | Quan điểm thoả `is_valid_strategy_signal(signal) == True` và không bị đánh dấu `invalid_signal=True` là Valid, còn lại là Invalid. | Phân loại ở Orchestrator, Aggregator, DecisionAgent | Được ghi nhận là phán định hợp lệ/không hợp lệ ở tầng hợp đồng; Baseline chỉ định nghĩa hàm phán định và ngữ nghĩa, không định trước vị trí phân loại. |
| Evidence Chain | **Tập quan điểm hợp lệ** đi vào prompt của DecisionAgent và tính toán số học của `strategy_synthesis`. | DecisionAgent, Aggregator | Được ghi nhận là bề mặt đầu vào của quyết định; Baseline quy định Evidence Chain chỉ gồm Valid Opinion, Invalid không được trộn vào. |
| Diagnostics | Vị trí thu nhận chẩn đoán cho quan điểm không hợp lệ, chỉ dùng cho log, debug và số đếm "còn N chiến lược phân tích thất bại" mà người dùng nhìn thấy. | Hiển thị ở Renderer, log | Được ghi nhận là bề mặt chẩn đoán; Baseline quy định Invalid bắt buộc phải vào Diagnostics, không được âm thầm chuyển thành `hold` rồi trộn vào Evidence Chain. |
| `strategy_synthesis` | Payload cấp cao nhất `dashboard.strategy_synthesis`, gồm `final_signal` / `consensus_level` / `conflict_severity` / `supporting_skills` / `opposing_skills` / `summary_params`. | Các renderer Markdown, Notification, History | Được ghi nhận là payload công khai ít nhạy cảm; Baseline quy định payload này là **nguồn tổng hợp có thẩm quyền duy nhất**, dashboard của LLM không được ghi đè ngược lại. |
| `disagreement_summary` | `ctx.meta["agent_disagreement_summary"]`, tóm tắt bất đồng giữa các Agent ở mức ít nhạy cảm, đến từ `build_agent_disagreement_summary()`. | Prompt của DecisionAgent, log | Được ghi nhận là bề mặt gợi ý cho đường quyết định; Baseline quy định chỉ dựng bucket từ Valid Opinion, Invalid không được vào `bullish_agents` / `bearish_agents` / `neutral_agents`. |
| Consensus Level | `strategy_synthesis.consensus_level`, nhận giá trị `high` / `medium` / `low` / `insufficient`. | Hiển thị ở Renderer, phán định nội bộ Aggregator | Được ghi nhận là enum mức đồng thuận; Baseline quy định khi ≤ 1 valid hoặc `sum(confidence) == 0` thì bắt buộc là `insufficient`, không được xuất `high`. |

## Phạm vi và phi mục tiêu của Baseline

Mục tiêu của Baseline là để Phase 1/2/3/4 đều thiết kế thay đổi runtime dựa trên cùng một hợp đồng ngữ nghĩa, thay vì mỗi vòng PR lại định nghĩa lại "quan điểm hợp lệ", "đồng thuận", "bên ủng hộ".

- Baseline bao phủ ranh giới hội tụ ngữ nghĩa của bảy bề mặt tiêu thụ SkillAgent → Orchestrator → Aggregator → Synthesizer → DecisionAgent → Disagreement → Renderer.
- Baseline cố định enum Canonical Signal, hàm phán định Valid/Invalid, nguyên tắc tách Evidence Chain / Diagnostics, ngữ nghĩa hai phe động, bậc ngưỡng đồng thuận, schema payload `strategy_synthesis`, danh sách bất biến và ma trận phản ví dụ; Phase 1 là bản hiện thực hoá bằng code đầu tiên của các ranh giới này.
- Baseline không đưa vào điều phối song song, không đưa vào hiển thị đầy đủ đa ngôn ngữ ở frontend, không đưa vào phản hồi backtest trọng số; những phần này để lại cho Phase 2/3/4.
- Baseline không thay đổi các trường `AgentOpinion` hiện có, không thêm trường cơ sở dữ liệu, không thay đổi cấu trúc trả về của API (`strategy_synthesis` đã được thêm trong PR trước đó), không thêm mục cấu hình.
- Baseline không mở rộng hợp đồng thành opinion registry tổng quát; cấu trúc `AgentOpinion` do code hiện có duy trì, hợp đồng này chỉ quy chuẩn **quy trình xử lý ngữ nghĩa** của nó.

## Hợp đồng nội bộ Baseline

### Canonical Signal và phán định Valid

Canonical Signal là **dạng đầu vào duy nhất cho chấm điểm/gia quyền/phân nhóm** được Baseline cho phép. Điểm vào chuẩn hoá là hai hàm trong `src/agent/protocols.py`:

- `normalize_strategy_signal(signal)` trả về bộ ba `(canonical, invalid, original)`. Hàm chấp nhận enum `Signal`, chuỗi hoa/thường, alias `"strong buy"` / `"strong-buy"`, ánh xạ thống nhất vào tập canonical. Khi không ánh xạ được thì `invalid=True`, `canonical` thoái hoá thành `default` (mặc định `"hold"`) nhưng **bắt buộc** phải đi kèm `invalid=True` khi truyền xuống phía sau, không được dùng riêng lẻ.
- `is_valid_strategy_signal(signal)` là **nguồn sự thật duy nhất** cho phán định hợp lệ trên toàn chuỗi của Baseline: bất kỳ module nào phán đoán "opinion này có đủ tư cách vào Evidence Chain hay không" đều phải gọi hàm này.

Baseline cấm duy trì một bảng ánh xạ canonical thứ hai ngoài `_STRATEGY_SIGNAL_ALIASES`; `strategy_signal_score(canonical)` bên trong ConflictDetector và Synthesizer chỉ chấp nhận giá trị canonical, cấm tra bảng bằng `op.original_signal` hay biến thể hoa/thường.

### Tách Evidence Chain và Diagnostics

Baseline quy định:

- **Evidence Chain là và chỉ là tập Valid Opinion**. Prompt của DecisionAgent, tính toán số học của `strategy_synthesis` và việc dựng bucket của `disagreement_summary` đều phải đọc từ cùng một Evidence Chain.
- **Invalid Opinion bắt buộc phải vào Diagnostics** (`ctx.meta["invalid_opinions"]` hoặc trường tương đương), chỉ dùng cho log, chẩn đoán và số đếm "còn N chiến lược phân tích thất bại" mà người dùng nhìn thấy.
- Hai tập **loại trừ lẫn nhau và hợp lại thì đầy đủ**: một opinion hoặc ở Evidence Chain, hoặc ở Diagnostics, không được đồng thời xuất hiện ở cả hai hay không xuất hiện ở đâu.
- Invalid Opinion **không được** âm thầm chuyển thành `hold` / giữ nguyên giá trị `confidence` / trộn ẩn danh vào các bucket `bullish_agents` / `bearish_agents` / `neutral_agents`.

Cấu trúc Diagnostics:

```python
ctx.meta["invalid_opinions"] = [
    {
        "agent_name": str,          # agent_name gốc
        "raw_signal": str | None,   # literal signal gốc (chưa chuẩn hoá)
        "confidence": float,        # confidence gốc, chỉ để chẩn đoán, không tham gia bất kỳ tính toán nào
        "reason": str,              # "missing_signal" | "unrecognized_signal" | "invalid_flag"
    },
    ...
]
```

Baseline chỉ quy định cấu trúc này, không quy định **vị trí trong code** nơi phân loại xảy ra — Phase 1 sẽ đặt việc phân loại ở Orchestrator.

### Hai phe động (Supporting / Opposing)

Cho tín hiệu cuối cùng `final_signal` và canonical score `final_score = strategy_signal_score(final_signal)`, với mỗi Valid Opinion `op` tính `op_score = strategy_signal_score(op.signal)`:

- **Khi `final_signal == "hold"` (tức `final_score == 3.0`)**:
  - `op_score == 3.0` → `supporting_skills`
  - `op_score != 3.0` → `opposing_skills` (thu nhận như ý kiến phản đối và bất đồng, bảo đảm các quan điểm đứng ngoài quan sát và bất đồng không bị âm thầm loại bỏ, tránh mất bối cảnh phản đối khi hiển thị)

- **Khi `final_signal` là tín hiệu có hướng (`strong_buy` / `buy` / `sell` / `strong_sell`)**:
  - Cùng hướng (cùng tăng hoặc cùng giảm) và `abs(op_score - final_score) ≤ 1.0` → `supporting_skills`
  - Ngược hướng và `abs(op_score - final_score) ≥ 2.0` → `opposing_skills`
  - Các trường hợp còn lại (`abs(diff) < 2.0` và không cùng hướng) → `opposing_skills` (gộp vào phe phản đối, loại bỏ phe thứ ba `neutral_skills`)

Baseline nêu rõ **`neutral_skills` không phải trường chính thức của payload**. Mỗi Valid Opinion phải rơi vào **đúng một** trong `supporting_skills` hoặc `opposing_skills`, tổng số kết quả phân nhóm phải bằng `summary_params.opinion_count`.

### Ngưỡng mức đồng thuận

Baseline cố định việc phán định mức đồng thuận theo bậc số mẫu valid:

| Số lượng valid | consensus_level | Mô tả |
| --- | --- | --- |
| 0 | `insufficient` | Không có bằng chứng để tổng hợp, final_signal bắt buộc là `hold`, `confidence=0.0` |
| 1 | `insufficient` | Một mẫu đơn lẻ không cấu thành "đồng thuận", kể cả khi hoàn toàn khớp với final cũng không được xuất `high` |
| ≥ 2, `sum(confidence) == 0` | `insufficient` | Độ tin cậy của bằng chứng hợp lệ bằng 0, không có cơ sở để xác lập đồng thuận |
| ≥ 2, `sum(confidence) > 0` | Đi vào phán định aligned_ratio | Xem bảng dưới |

Phán định Aligned Ratio (valid ≥ 2 và `sum(confidence) > 0`):

| Điều kiện | consensus_level |
| --- | --- |
| `conflict_severity == "high"` | `low` |
| `aligned_ratio ≥ 2/3` và `conflict_count == 0` (tương đương `conflict_severity == "none"`) | `high` |
| `conflict_severity == "medium"` và `aligned_ratio < 0.5` | `low` |
| Còn lại | `medium` |

Trong đó `aligned = số lượng valid cùng hướng với final_signal và khoảng cách score ≤ 1.0`, `aligned_ratio = aligned / len(valid)`.

Baseline cấm dùng các kiểu dự phòng như `sum(...) or 1.0` để che trọng số bằng 0 thành mẫu số 1; trọng số bằng 0 bắt buộc đi tường minh vào nhánh `insufficient`, và để `final_signal` lùi về `hold`.

### Schema payload `strategy_synthesis`

```json
{
  "final_signal": "hold",                 // canonical signal
  "weighted_score": 3.0,                  // giữ 4 chữ số thập phân
  "confidence": 0.72,                     // độ tin cậy sau chiết giảm
  "original_confidence": 0.80,            // độ tin cậy gia quyền trước chiết giảm
  "conflict_count": 0,
  "conflict_severity": "none",            // none | low | medium | high
  "conflicts": [ /* danh sách dict do ConflictDetector xuất ra */ ],
  "supporting_skills": [ /* opinion item */ ],
  "opposing_skills":   [ /* opinion item */ ],
  "consensus_level": "high",              // high | medium | low | insufficient
  "summary_key": "strategy_synthesis.no_conflicts",   // tên key tóm tắt i18n động, xác định theo trạng thái đồng thuận và xung đột
  "summary_params": {
    "opinion_count": 2,                   // số mẫu valid (kích thước Evidence Chain)
    "total_opinion_count": 4,             // valid + invalid (tổng đầu vào gốc trước phân loại)
    "invalid_opinion_count": 2,           // độ dài Diagnostics
    "final_signal": "hold",
    "consensus_level": "high",
    "conflict_severity": "none",
    "conflict_count": 0
  },
  "deliberation": {                       // tuỳ chọn; chỉ kích hoạt khi có material conflicts
    "status": "completed",
    "mode": "multi_round_v4",
    "rounds": 2,
    "agenda": [ /* conflict agenda item */ ],
    "responses": [ /* per-agenda participant response */ ],
    "summary": {
      "resolution_status": "partially_resolved",
      "resolved_conflict_count": 0,
      "unresolved_conflict_count": 1,
      "minority_view_preserved": true,
      "confidence_adjustment": -0.06,
      "confidence_adjustment_reason_key": "deliberation.confidence.high_partially_resolved"
    },
    "round_history": [
      {
        "round": 1,
        "source_mode": "mediator_v0",
        "status": "baseline",
        "changed_response_count": 2,
        "confidence_adjustment": -0.06
      },
      {
        "round": 2,
        "source_mode": "multi_round_v4",
        "status": "accepted",
        "changed_response_count": 1,
        "confidence_adjustment": -0.09
      }
    ]
  },
  "revision_projection": {                // tuỳ chọn; preview chỉ được tạo khi có deliberation
    "status": "computed",
    "mode": "preview_only",
    "source_mode": "mediator_v0",
    "projected_signal": "hold",
    "projected_weighted_score": 3.0,
    "projected_confidence": 0.6696,
    "projected_original_confidence": 0.72,
    "projected_conflict_count": 1,
    "projected_conflict_severity": "medium",
    "projected_consensus_level": "low",
    "changed_skill_count": 2,
    "changed_skills": ["trend_v1", "theme_v1"],
    "final_signal_overridden": false
  }
}
```

Cấu trúc Opinion Item (mỗi phần tử của `supporting_skills` / `opposing_skills`):

```json
{
  "skill_id": "trend_v1",
  "agent_name": "skill_trend_v1",
  "signal": "hold",              // canonical
  "confidence": 0.80,            // giữ 4 chữ số thập phân
  "reasoning": "...",
  "score_adjustment": 0,
  "conditions_met": []
}
```

Baseline nêu rõ `strategy_synthesis` là **kết quả tổng hợp có thẩm quyền duy nhất do thuật toán tất định của SkillAggregator tạo ra**. `_collect_strategy_synthesis()` của Orchestrator bắt buộc ưu tiên dùng synthesis trong `ctx.get_data("skill_consensus")`, chỉ khi SkillAggregator không tạo ra mới được phép fallback về opinion `skill_consensus` trong `ctx.opinions`. **Dashboard do LLM trả về không được ghi đè hay sửa `dashboard.strategy_synthesis`**; khi `normalize_dashboard_payload` nhận đầu ra LLM thì phải bóc bỏ trường `strategy_synthesis` phía LLM, tránh ảo giác của LLM làm ô nhiễm kết quả tổng hợp có thẩm quyền.

### Strategy Deliberation v0 (Phase 1.5)

`strategy_synthesis.deliberation` là khối suy luận cộng tác tuỳ chọn, chỉ được tạo khi xuất hiện xung đột cường độ trung bình-cao hoặc loại xung đột then chốt được chỉ định rõ. v0 dùng `mediator_v0` tất định, không gọi LLM, không để các chiến lược trò chuyện tự do, không sửa opinion gốc, không tính lại `final_signal`. Trách nhiệm của nó là chuyển xung đột thành các vấn đề có thể kiểm toán, đồng thời ghi lại phản hồi của chiến lược, điều chỉnh nhẹ và lý do chiết giảm độ tin cậy tổng hợp.

Điều kiện kích hoạt:

- `len(valid_opinions) >= 2`
- và tồn tại conflict có `severity in {"medium", "high"}`, hoặc conflict type thuộc `directional_opposition` / `high_confidence_dissent`

Revision của v0 chỉ cho phép:

- `unchanged`: giữ nguyên quan điểm ban đầu.
- `softened`: chỉ hạ confidence, hoặc chuyển `strong_buy -> buy`, `strong_sell -> sell`; `buy` / `sell` / `hold` không đảo chiều, chỉ có thể hạ confidence.

v0 cấm rõ ràng:

- `reversed`: không được đảo chiều quan điểm.
- Tính lại `final_signal`.
- Đưa vào debate nhiều vòng, điều phối song song, hiển thị frontend hay mục cấu hình mới.

`deliberation.summary.confidence_adjustment` chỉ là mức chiết giảm thận trọng bổ sung của `StrategySynthesizer` sau khi đã chiết giảm theo conflict severity ban đầu. Xung đột cao được giảm nhẹ một phần mặc định khoảng `-0.06`, chưa giảm nhẹ khoảng `-0.08`; xung đột trung bình được giảm nhẹ một phần mặc định khoảng `-0.04`, chưa giảm nhẹ khoảng `-0.05`. Trường này bắt buộc được giữ trong payload, để renderer hoặc Web UI sau này hiển thị "vì sao độ tin cậy tiếp tục bị hạ".

### LLM Mediator v1 (Phase 1.6)

`llm_mediator_v1` là chế độ tăng cường có thể inject của `StrategyDeliberation`, không phải hành vi runtime mặc định. Bên gọi có thể inject `LLMDeliberationMediator` vào `StrategySynthesizer(deliberation_mediator=...)`; nó tạo agenda baseline v0 trước, rồi gửi opinions/conflicts/baseline payload có cấu trúc ít nhạy cảm cho LLM callable. LLM chỉ được trả về đối tượng JSON cùng schema; khi trả về văn bản, JSON hỏng, thiếu trường, ID trôi hoặc revision vượt giới hạn thì bắt buộc fallback vô điều kiện về v0.

Schema guard của v1:

- `agenda` bắt buộc giữ tập `agenda_id` của v0; không được thêm, xoá hay thay thế bên tham gia.
- `responses` bắt buộc bao phủ tập `(agenda_id, skill_id)` của v0; không được thêm chiến lược không tham gia.
- `revision` chỉ cho phép `unchanged` / `softened`; `reversed` tiếp tục bị cấm.
- Response đã là `softened` trong baseline v0 phải tiếp tục là `softened`, không được khôi phục original signal, và `revised_confidence` không được cao hơn giá trị đã xác thực của baseline.
- Response là `unchanged` trong baseline v0 có thể giữ nguyên, cũng có thể tiếp tục `softened` theo quy tắc ban đầu; không được đảo signal hay nâng confidence.
- `summary.confidence_adjustment` không được lạc quan hơn baseline v0, và mức chiết giảm bổ sung một lần có cận dưới là `-0.10`, tránh việc LLM huỷ bỏ chiết giảm tất định.

Khi đầu ra v1 qua kiểm tra thì `deliberation.mode="llm_mediator_v1"`; nếu không thì giữ đầu ra `mediator_v0`. v1 vẫn không gọi strategy agent tự rà soát, không debate nhiều vòng, không tính lại `final_signal`, cũng không thêm mục cấu hình.

### Strategy Self-Review v2 (Phase 1.7)

`self_review_v2` là chế độ tự rà soát có thể inject của `StrategyDeliberation`, không phải hành vi runtime mặc định. Bên gọi có thể inject `StrategySelfReviewMediator` vào `StrategySynthesizer(deliberation_mediator=...)`; nó lấy baseline deliberation trước (có thể là `mediator_v0` hoặc `llm_mediator_v1` đã qua kiểm tra), rồi gọi callable tự rà soát theo `(agenda_id, skill_id)` của từng baseline response. Trong tương lai callable này có thể do strategy agent thực sự tham gia xung đột thực hiện; hợp đồng hiện tại chỉ quy định đầu vào/đầu ra và hành vi hạ cấp.

Self-review guard của v2:

- Mỗi baseline response phải trả về và chỉ trả về JSON response của chính nó; không được sửa phản hồi của chiến lược khác.
- `agenda_id` / `skill_id` trả về phải hoàn toàn khớp với baseline response.
- `revision` vẫn chỉ cho phép `unchanged` / `softened`; `reversed` tiếp tục bị cấm.
- Khi baseline đã `softened` thì không được đổi lại `unchanged`, khôi phục original signal hay nâng `revised_confidence` của baseline.
- Khi baseline là `unchanged` thì có thể giữ nguyên, cũng có thể tiếp tục `softened` theo quy tắc ban đầu; không được đảo signal hay nâng confidence.
- Khi v2 tính lại summary từ các responses đã qua kiểm tra, `confidence_adjustment` cuối cùng không được lạc quan hơn baseline đầu vào.
- Bất kỳ bên tham gia nào bị thiếu, JSON hỏng, ID trôi, sửa vượt quyền hoặc cố `reversed` thì toàn bộ lượt self-review fallback về baseline deliberation, cấm trộn các phần tự rà soát hợp lệ một phần.

Khi đầu ra v2 qua kiểm tra thì `deliberation.mode="self_review_v2"`. v2 vẫn chỉ làm một vòng, không thêm điều phối song song, không tính lại `final_signal`, không thay đổi opinion gốc, cũng không thêm mục cấu hình.

### Revision Projection v3 (Phase 1.8)

`strategy_synthesis.revision_projection` là khối xem trước tuỳ chọn, chỉ được `StrategySynthesizer` tính khi có `deliberation`. Nó đọc các `responses` đã qua schema guard v0/v1/v2, áp các phản hồi có `revision="softened"` lên bản sao `StrategyOpinion` tạm thời, rồi dùng confidence-weighted score để xem trước kết quả tổng hợp mới.

Ranh giới đầu ra của v3:

- `revision_projection.mode` cố định là `preview_only`.
- `source_mode` ghi nguồn của phép chiếu: `mediator_v0` / `llm_mediator_v1` / `self_review_v2`.
- `projected_signal` / `projected_weighted_score` / `projected_confidence` chỉ mô tả kết quả xem trước sau khi chấp nhận các sửa đổi softened.
- `projected_conflict_count` / `projected_conflict_severity` / `projected_consensus_level` được phát hiện lại dựa trên bản sao sửa đổi tạm thời, không ghi lại conflicts gốc.
- `changed_skill_count` / `changed_skills` chỉ đếm các chiến lược thực sự softened.
- `final_signal_overridden` bắt buộc cố định là `false`, để nêu rõ v3 không ghi đè tín hiệu cuối cùng có thẩm quyền.

v3 cấm rõ ràng:

- Ghi ngược `projected_signal` vào `final_signal` cấp cao nhất.
- Ghi ngược `projected_weighted_score` vào `weighted_score` cấp cao nhất.
- Ghi ngược `projected_confidence` vào `confidence` cấp cao nhất.
- Xuất projection rỗng trong tình huống không có `deliberation`.
- Chấp nhận văn bản tự do, tín hiệu đảo chiều hay phản hồi chiến lược mới chưa qua guard v0/v1/v2.

Tại điểm vào phép chiếu, v3 còn đối chiếu lại `original_signal`, softened signal được phép và cận trên của `revised_confidence`; kể cả khi bên gọi inject kết quả tuỳ chỉnh không dùng guard của mediator tích hợp, cũng không áp response quyết liệt hơn lên bản sao opinion tạm thời.

### Configurable Multi-Round Deliberation v4 (Phase 1.9)

`multi_round_v4` là chế độ tăng cường nhiều vòng có thể inject của `StrategyDeliberation`, không phải hành vi runtime mặc định. Bên gọi có thể inject `MultiRoundDeliberationMediator` vào `StrategySynthesizer(deliberation_mediator=...)`, và cấu hình qua tham số khởi tạo:

- `fallback`: baseline mediator của vòng đầu, có thể là `mediator_v0`, `llm_mediator_v1` hoặc `self_review_v2`.
- `max_rounds`: giới hạn tổng số vòng, phạm vi `1–4`; `1` tương đương chỉ giữ fallback baseline.
- `stop_when_stable`: có dừng sớm khi một vòng không có response nào thay đổi hay không, mặc định bật.
- `round_completion(round_index, messages)`: callable sửa đổi có cấu trúc cho vòng tiếp theo, chỉ được trả về JSON cùng schema.

Round guard của v4:

- Mỗi vòng phải giữ tập `agenda_id` và tập response `(agenda_id, skill_id)` của vòng trước; không được thêm, xoá hay thay thế bên tham gia.
- `revision` vẫn chỉ cho phép `unchanged` / `softened`; `reversed` tiếp tục bị cấm.
- Response đã `softened` ở vòng trước không được quay lại `unchanged`.
- Response đã `softened` ở vòng trước không được đổi `revised_signal`, cũng không được nâng `revised_confidence`.
- Response `unchanged` ở vòng trước có thể tiếp tục `unchanged`, cũng có thể `softened` theo quy tắc ban đầu.
- `summary.confidence_adjustment` không được là số dương, cũng không được lạc quan hơn vòng trước; cận dưới mỗi vòng vẫn được kẹp ở `-0.10` theo guard của v1.
- Bất kỳ vòng nào có JSON hỏng, ID trôi, revision vượt giới hạn, huỷ softened hoặc nâng confidence thì dừng các vòng sau và trả về kết quả đã xác thực của vòng trước; nếu thất bại ngay vòng 2 thì giữ fallback baseline.

Đầu ra của v4:

- Khi chấp nhận ít nhất một vòng sửa đổi bổ sung, `deliberation.mode="multi_round_v4"`.
- `deliberation.rounds` ghi tổng số vòng thực sự được chấp nhận.
- `deliberation.round_history` ghi `round`, `source_mode`, `status`, `changed_response_count` và `confidence_adjustment` của baseline và từng vòng đã được chấp nhận.
- v4 vẫn không tính lại `final_signal` cấp cao nhất, không thay đổi opinion gốc, không ghi đè trực tiếp `weighted_score` hay `confidence` cấp cao nhất; confidence cấp cao nhất chỉ tiếp tục đọc `deliberation.summary.confidence_adjustment` cuối cùng để chiết giảm thận trọng.

### Các bất biến then chốt

Ranh giới ngữ nghĩa của Baseline hội tụ thành chín bất biến. Mọi triển khai của Phase N phải đồng thời thoả mãn cả chín bất biến này, vi phạm bất kỳ điều nào đều bị coi là phá vỡ hợp đồng.

| ID | Bất biến | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| I-1 | Tính loại trừ của Evidence Chain | Bất kỳ module nào đọc Evidence Chain | Mỗi phần tử trong tập phải có `is_valid_strategy_signal == True`; không cho phép Invalid xuất hiện |
| I-2 | Cấm chuyển đổi âm thầm | Signal bị thiếu hoặc không nhận diện được | Đưa vào Diagnostics, không được chuyển thành `hold` rồi trộn vào Evidence Chain hay dựng bucket |
| I-3 | Không có bằng chứng → insufficient | Tín hiệu hợp lệ bất kỳ nhưng `sum(confidences) == 0`, hoặc số valid = 0 | `final_signal="hold"`, `weighted_confidence=0.0`, `consensus_level="insufficient"`; cấm xuất `strong_sell` hay bất kỳ tín hiệu có hướng nào |
| I-4 | Mẫu đơn → insufficient | Đúng 1 valid opinion | `consensus_level="insufficient"`, kể cả khi hoàn toàn khớp với final |
| I-5 | Nhất quán khi final là hold | `final_signal == "hold"` và có ≥ 2 valid opinion là hold | Toàn bộ opinion hold phải vào `supporting_skills`; quan hệ giữa consensus_level và số lượng supporting_skills phải tự nhất quán (khi `high` thì supporting bao phủ ≥ 2/3) |
| I-6 | Ngữ nghĩa payload và renderer nhất quán | Giá trị `dashboard.strategy_synthesis` | Văn bản thực tế của các renderer (Markdown / Notification / History) phải hoàn toàn nhất quán với payload, không được xuất hiện tổ hợp tự mâu thuẫn kiểu "Mức đồng thuận: cao + Chiến lược ủng hộ: không có" |
| I-7 | Chấm điểm Canonical-First | Chấm điểm, gia quyền, phán định xung đột, phân nhóm bên trong Aggregator / ConflictDetector / Synthesizer | Phải dùng giá trị canonical chữ thường do `normalize_strategy_signal()` trả về; cấm dùng chuỗi gốc như chữ hoa `"BUY"`, alias để tra trực tiếp `strategy_signal_score` |
| I-8 | Placeholder rỗng đa ngôn ngữ | Hiển thị khi `supporting_skills` / `opposing_skills` rỗng | Phải tra bảng `labels.none_label` theo `report_language`; cấm hardcode literal tiếng Trung `"无"` (không có) / tiếng Anh `"None"` / tiếng Hàn `"없음"` trong code hay template |
| I-9 | Deliberation đơn điệu thận trọng | v1/v2/v4 sửa đổi dựa trên baseline đã xác thực của tầng trước, v3 áp dụng projection | Không được huỷ `softened` đã có, khôi phục original signal, nâng baseline revised confidence hay nâng baseline confidence adjustment; kết quả vượt giới hạn fallback về tầng trước |

## Hội tụ ngữ nghĩa Phase 1 (phạm vi bàn giao của PR này)

Phase 1 là bản hiện thực hoá bằng code đầu tiên của hợp đồng Baseline. Phase 1 **không thêm điều khoản hợp đồng mới**, chỉ đưa các ranh giới đã được Baseline chốt cứng vào code cụ thể: phân loại ở Orchestrator, hội tụ tính toán ở Aggregator/Synthesizer, hội tụ prompt của DecisionAgent, hội tụ Disagreement, tính nhất quán của bốn renderer, bao phủ phản ví dụ E2E.

Các điểm vào liên quan đến Phase 1:

- `src/agent/protocols.py`: thêm nguồn sự thật duy nhất `is_valid_strategy_signal()`, `normalize_strategy_signal()` giữ bit trạng thái invalid.
- `src/agent/skills/engine.py`: `StrategyEngine.process()` hoàn thành phân loại có thẩm quyền duy nhất qua `partition_only()`, rồi để `process_partition()` điều khiển tổng hợp và hợp nhất; Valid được giữ trong Evidence Chain, Invalid được ghi vào Diagnostics.
- `src/agent/orchestrator.py`: gọi `_run_strategy_engine(ctx)` trước khi DecisionAgent chạy; đường thoát sớm do timeout / budget-skip gọi `_apply_partition_fallback(ctx)`, chỉ phân loại, không tổng hợp, tránh Invalid chảy ngược vào chuỗi bằng chứng.
- `src/agent/skills/aggregator.py`: `StrategyEngine` giao `valid_skill_opinions` cho `SkillAggregator.calculate()`; tính toán số học chỉ dùng valid opinion, với `valid_weight_sum == 0` thì đi tường minh vào nhánh `insufficient`.
- `src/agent/skills/synthesis.py`: `ConflictDetector` / `StrategySynthesizer` tính toán bằng canonical signal; `_group_opinions()` được triển khai theo §"Hai phe động"; `_consensus_level()` được triển khai theo §"Ngưỡng mức đồng thuận"; `summary_params` bổ sung `invalid_opinion_count` / `total_opinion_count`.
- `src/agent/agents/decision_agent.py`: `build_user_message()` tiêu thụ trực tiếp `ctx.opinions`, không lọc lần hai nữa; hiển thị trung thực số lượng `ctx.meta["invalid_opinions"]` trong prompt.
- `src/agent/disagreement.py`: `build_agent_disagreement_summary()` tiêu thụ trực tiếp `ctx.opinions` (vì StrategyEngine đã hoàn thành phân loại và Orchestrator đã ghi lại), Invalid hoàn toàn không xuất hiện trong ba bucket `bullish_agents` / `bearish_agents` / `neutral_agents`.
- `src/services/report_renderer.py`, `templates/report_markdown.j2`, `src/notification.py`, `src/services/history_service.py`: đọc `strategy_synthesis.supporting_skills` / `opposing_skills` / `consensus_level` / `summary_params.invalid_opinion_count`; danh sách rỗng được xuất qua `labels.none_label`; không tiêu thụ `neutral_skills` nữa.
- `src/report_language.py`: `labels.none_label` đầy đủ trong ba ngôn ngữ zh/en/ko; văn bản mức đồng thuận và số đếm chẩn đoán đầy đủ.
- `tests/test_multi_agent.py`: thêm ma trận phản ví dụ E2E-A..G, khẳng định trên toàn chuỗi từ đầu vào SkillAgent → phân loại/tổng hợp ở StrategyEngine → prompt của DecisionAgent → dashboard payload → văn bản thực tế của renderer.

Phase 1 không thay đổi trường `AgentOpinion`, không thay đổi cấu trúc trả về của API, không thay đổi schema cơ sở dữ liệu, không thêm mục cấu hình, không thay đổi cách thực thi của các skill hiện có.

## Phase 2 Điều phối song song

Phase 2 chỉ bổ sung, theo hợp đồng Phase 1/1.5/1.6/1.7/1.8/1.9, điều phối song song 2–4 chiến lược và điều phối theo giai đoạn:

- `src/agent/skills/scheduler.py::AgentSkillScheduler` dùng thread pool để thực thi song song các specialist skill agents; mỗi skill chạy với một bản sao `AgentContext`, và truyền trạng thái `ContextVar` như target date đã được pipeline chính đóng băng sang worker qua một `copy_context()` độc lập; luồng chính hợp nhất các opinion có cấu trúc theo thứ tự định tuyến, tránh việc nhiều skill cùng ghi vào `ctx.opinions` dùng chung.
- Điểm vào cuối cùng của specialist chọn tối đa 4 chiến lược; `AGENT_SKILL_CONCURRENCY` điều khiển số worker chạy đồng thời, mặc định `3`, phạm vi `1–4`. Với giá trị mặc định, chiến lược thứ 4 vào concurrency wave kế tiếp, không bị tầng định tuyến âm thầm loại bỏ.
- `AGENT_SKILL_AGENT_TIMEOUT_S` tiếp tục là giới hạn timeout độc lập cho từng skill; khi bật tổng ngân sách Pipeline, `_run_stage_agent()` vẫn lấy giá trị nhỏ hơn giữa ngân sách còn lại của Pipeline và giới hạn độc lập của skill.
- Một skill bị timeout hoặc lỗi thì đi đường Diagnostics (`reason="skill_timeout"` / `"skill_error"`), vào `ctx.meta["invalid_opinions"]`, không chặn các skill khác và luồng chính.
- Phase 2 không thay đổi nguyên tắc tách Evidence Chain / Diagnostics của Baseline, không thay đổi ngữ nghĩa phe, không thay đổi ngưỡng đồng thuận, không thay đổi schema payload `strategy_synthesis`.
- Phase 2 không thay đổi logic hiển thị của renderer; timeout/error/no-opinion của scheduler và lỗi kiểm tra signal được thống nhất đưa vào Diagnostics có thẩm quyền của StrategyEngine, `invalid_opinion_count` / `total_opinion_count` bao phủ các skill thất bại này.
- `ctx.meta["skill_scheduler"]` chỉ là chẩn đoán runtime, ghi chế độ điều phối, số song song, timeout từng skill, số được điều phối, số hoàn thành và số invalid; không được tham gia chấm điểm tổng hợp.

## Phase 3 Hiển thị đầy đủ đa ngôn ngữ ở frontend (PR này không làm)

Phase 3 chỉ bổ sung, trên Phase 2, việc hiển thị đầy đủ đa ngôn ngữ của `strategy_synthesis` ở frontend (`apps/dsa-web/`, `apps/dsa-desktop/`):

- Trang chi tiết báo cáo trên Web hiển thị `final_signal` / `consensus_level` / `supporting_skills` / `opposing_skills` / `conflicts` / `invalid_opinion_count`.
- Bản desktop tái sử dụng logic hiển thị của Web.
- Bảng label đa ngôn ngữ tái sử dụng ba ngôn ngữ zh/en/ko đã có trong `src/report_language.py`; frontend chỉ làm phép chiếu, không định nghĩa lại.
- Phase 3 không thay đổi hợp đồng Baseline, không thêm trường payload, không thêm endpoint API.

## Phase 4 Vòng phản hồi trọng số Skill Outcome

Phase 4, trong cùng `CONTRACT_VERSION = "1.0"`, chỉ dùng Skill Outcome riêng lẻ thực sự
và có thể quy trách nhiệm để điều chỉnh trọng số tương đối lúc chạy. Thống kê trọng số tiếp tục
chia bucket nghiêm ngặt theo `skill_id + horizon + engine_version`; mỗi horizon phải độc lập thoả
`evaluated >= 30`, không được ghép mẫu giữa các horizon, skill hay engine version để mở khoá trọng số.

Một bucket đủ mẫu dùng tiên nghiệm đối xứng `Beta(15, 15)` để co tỷ lệ trúng:

```text
n = hit + miss
posterior_hit_rate = (hit + 15) / (n + 30)
direction_score = 2 * posterior_hit_rate - 1
unable_rate = unable / (evaluated + observational + unable)
bucket_score = clamp(direction_score - 0.25 * unable_rate, -1, 1)
evidence_strength = n / (n + 30)
```

`pending` không vào mẫu số của unable rate, `observational` / `unable` không được bù cho
ngưỡng evaluated. Opinion hiện tại không có horizon đáng tin cậy, nên chỉ thực hiện trung bình
mô hình gia quyền theo độ mạnh bằng chứng trên các bucket đã tự thoả ngưỡng:

```text
combined_score =
    sum(bucket_score * evidence_strength)
    / sum(evidence_strength)
performance_factor = exp(ln(1.2) * combined_score)
effective_weight = opinion.confidence * performance_factor
```

`performance_factor` bị giới hạn trong khoảng đối xứng theo phép nhân `[1 / 1.2, 1.2]`. Khi không có
bucket đủ mẫu, đọc thống kê thất bại, bucket hỏng, giá trị không hữu hạn hoặc
`AGENT_SKILL_AUTOWEIGHT=false` thì bắt buộc trả về hệ số trung tính `1.0`; lỗi trọng số không được làm
gián đoạn phân tích. Runtime không còn dùng summary toàn cục hoặc không thể quy trách nhiệm của `BacktestService` để giả mạo
hiệu quả Skill. Giai đoạn này chỉ tiêu thụ chỉ đọc các Outcome đã lưu bền vững, không thêm điểm vào Pipeline, API
hay kích hoạt định kỳ cho evaluator.

`avg_directional_return_pct` hiện vẫn là chỉ số mô tả chỉ đọc, không tham gia trọng số. Khi chỉ có giá trị trung bình mà
không có độ phân tán hay sai số chuẩn, đưa trực tiếp vào công thức sẽ tạo ra độ chính xác giả; sau này nếu muốn dùng lợi nhuận, bắt buộc
phải xây dựng trước hợp đồng lợi nhuận điều chỉnh theo rủi ro có phiên bản.

Phase 4 không thay đổi canonical signal / phán định valid / ngưỡng đồng thuận / ngữ nghĩa phe của Baseline;
thay đổi trọng số chỉ ảnh hưởng `weighted_score` và `confidence`, không ảnh hưởng đường phán định `consensus_level`.
`AGENT_ARCH=single` không đi qua `SkillAggregator`, giữ tương thích.

## Kiểm kê bề mặt tiêu thụ

Bảy bề mặt tiêu thụ của Baseline phải phân công nghiêm ngặt theo bảng dưới, không được vượt ranh giới tiêu thụ dữ liệu nội bộ của nhau.

### SkillAgent

Các skill tạo `AgentOpinion` qua `src/agent/skills/skill_agent.py`. Baseline cho phép skill xuất literal signal bất kỳ (gồm chữ hoa, alias, enum `Signal`), cũng cho phép skill tạo `signal=None` / thiếu trường do thiếu dữ liệu — các trường hợp này được xử lý bởi bước phân loại phía sau, bản thân skill không tự lọc.

### StrategyEngine / Orchestrator (phân loại và đấu nối)

Phase 1 để Orchestrator gọi `_run_strategy_engine(ctx)` trước khi DecisionAgent chạy:

- `StrategyEngine.partition_only()` duyệt mọi quan điểm có `agent_name` khớp `is_skill_agent_name()`, và dùng `normalize_strategy_signal()` để giữ canonical signal.
- Invalid bị loại khỏi Evidence Chain, ghi vào `StrategyResult.invalid_records`; Orchestrator sau đó gán nó cho `ctx.meta["invalid_opinions"]`.
- `StrategyEngine.process_partition()` chỉ giao `valid_skill_opinions` cho Aggregator/Synthesizer; consensus opinion và `skill_consensus` được tạo ra sẽ do `_run_strategy_engine()` ghi lại vào context một lần.
- Khi timeout / budget-skip xảy ra trước khi engine chạy đầy đủ, `_apply_partition_fallback()` tái sử dụng `partition_only()`, chỉ hoàn thành phân loại và ghi lại Diagnostics, không tạo consensus.

Baseline quy định `StrategyEngine.partition_only()` là **triển khai phân loại có thẩm quyền duy nhất**. Aggregator / DecisionAgent / Disagreement không còn tự định nghĩa quy tắc Valid/Invalid, mà tiêu thụ trực tiếp Evidence Chain đã được engine hội tụ; wrapper cũ còn giữ trong Orchestrator chỉ dùng để tương thích với các lời gọi/test nội bộ hiện có, không thuộc chuỗi runtime bình thường.

### SkillAggregator

Trong runtime bình thường, `StrategyEngine` gọi `SkillAggregator.calculate(valid_skill_opinions)`. Aggregator chuyển đầu vào thành `StrategyOpinion` nội bộ, tính toán số học chỉ dùng valid opinion, và nghiêm ngặt dùng canonical signal để tra `strategy_signal_score`; điểm vào tương thích kể cả khi nhận đầu vào chưa phân loại cũng không được để Invalid tham gia trọng số. Với ba trạng thái sau thì đi tường minh vào nhánh `insufficient`:

- `len(valid) == 0`: `final_signal="hold"`, `confidence=0.0`.
- `len(valid) == 1`: xuất `final_signal` theo canonical signal của opinion đó, nhưng `consensus_level="insufficient"`.
- `len(valid) ≥ 2` và `sum(confidence) == 0`: `final_signal="hold"`, `confidence=0.0`.

`strategy_synthesis` được tạo ra sẽ được `StrategyEngine` đặt vào `StrategyResult.skill_consensus_data`, rồi Orchestrator gắn vào `ctx.set_data("skill_consensus", {...})`; `_collect_strategy_synthesis()` đọc từ đây làm nguồn tổng hợp có thẩm quyền cho dashboard.

### DecisionAgent

`build_user_message()` đọc quan điểm từ `ctx.opinions` để ghi vào prompt. Vì việc phân loại ở Orchestrator đã bảo đảm `ctx.opinions` chỉ chứa Valid, DecisionAgent **không còn** lọc lần hai. Phần hiển thị "còn N chiến lược phân tích thất bại" trong prompt đọc trực tiếp độ dài của `ctx.meta["invalid_opinions"]`.

Dashboard JSON do DecisionAgent xuất ra không được ghi đè `dashboard.strategy_synthesis`; nếu phản hồi của LLM có chứa trường này, `normalize_dashboard_payload()` bắt buộc phải bóc bỏ, giữ lại kết quả tổng hợp có thẩm quyền phía Aggregator.

### Disagreement

`build_agent_disagreement_summary()` chỉ dựng ba bucket `bullish_agents` / `bearish_agents` / `neutral_agents` từ `ctx.opinions`. Vì `ctx.opinions` đã chỉ chứa Valid, Invalid hoàn toàn không xuất hiện trong ba bucket, cũng không bị `_normalize_signal()` âm thầm dự phòng thành `hold`.

Độ dài của `ctx.meta["invalid_opinions"]` được công khai riêng cho prompt của DecisionAgent dưới dạng `disagreement_summary.diagnostics.invalid_count`, để LLM tham khảo khi tạo văn bản `data_limitations`.

### Renderer (bốn renderer)

Mọi renderer đọc `dashboard.strategy_synthesis` để hiển thị:

- `final_signal` / `consensus_level` / `conflict_severity` / `conflict_count`.
- `supporting_skills` / `opposing_skills` (không còn tiêu thụ `neutral_skills`).
- `summary_params.invalid_opinion_count` → hiển thị theo ngôn ngữ "còn N chiến lược không hợp lệ/phân tích thất bại".

Placeholder cho danh sách rỗng bắt buộc được xuất qua `labels.none_label` (tra bảng theo `report_language`). Văn bản cuối cùng mà bốn renderer hiển thị phải hoàn toàn nhất quán với payload, không được xuất hiện mâu thuẫn nội tại kiểu "Mức đồng thuận: cao + Chiến lược ủng hộ: không có".

Bản ghi lịch sử và bên gọi bên ngoài có thể còn giữ shape lỏng lẻo từ trước khi hợp đồng được triển khai. Bốn renderer bắt buộc phải qua `normalize_strategy_synthesis_payload()` trước, coi giá trị cấp cao nhất không phải dict là thiếu, và lọc các phần tử không phải dict trong danh sách chiến lược/xung đột; `strategy_invalid_opinion_count()` đọc thống nhất số đếm chẩn đoán, chỉ chuyển đổi hẹp với chuỗi số nguyên dương thập phân thuần, các giá trị hỏng khác hạ cấp về 0. Cấm giữ logic đọc viết tay song song trong History, Notification hay template.

### Diagnostics

`ctx.meta["invalid_opinions"]` chỉ được phép tiêu thụ bởi ba loại sau:

- Log: ghi `agent_name` / `raw_signal` / `reason`, để chẩn đoán lỗi.
- Prompt của DecisionAgent: làm nguồn đếm cho "còn N chiến lược phân tích thất bại".
- Renderer: làm nguồn của `summary_params.invalid_opinion_count`.

Cấm để `confidence` trong Diagnostics tham gia bất kỳ phép tính gia quyền nào; cấm nhét `raw_signal` trở lại `ctx.opinions`.

## Ma trận phản ví dụ

Phase 1 bắt buộc cung cấp bao phủ phản ví dụ E2E như dưới đây. E2E được định nghĩa là: đi vào từ đầu vào SkillAgent, qua phân loại ở Orchestrator → SkillAggregator → prompt của DecisionAgent → dashboard payload cuối cùng → văn bản xuất thực tế của bốn renderer. Cấm dùng unit test cục bộ để giả làm E2E.

| Mã | Đầu vào | Điểm khẳng định | Bất biến được bao phủ |
| --- | --- | --- | --- |
| E2E-A | 1 valid `buy/0.8` + 2 invalid `moon/0.9` | ① Prompt của DecisionAgent không chứa literal `moon`, không chứa `agent_name` invalid, không chứa ngữ cảnh `0.9`; ② độ dài `ctx.meta["invalid_opinions"]` = 2; ③ `strategy_synthesis.summary_params.opinion_count == 1`, `invalid_opinion_count == 2`; ④ `consensus_level == "insufficient"`; ⑤ văn bản xuất của bốn renderer chứa "còn 2 chiến lược không hợp lệ/phân tích thất bại" (theo ngôn ngữ); ⑥ trong `disagreement_summary.bullish_agents` / `neutral_agents` / `bearish_agents` đều không xuất hiện hold/0.9 chuyển từ moon | I-1, I-2, I-4 |
| E2E-B | 2 valid `hold/0.0` | `final_signal="hold"`, `weighted_confidence=0.0`, `consensus_level="insufficient"`, **tuyệt đối không** xuất hiện `strong_sell`; mọi renderer hiển thị "Không đủ bằng chứng (đứng ngoài quan sát)" (theo ngôn ngữ) | I-3 |
| E2E-C | 1 valid `buy/0.0` + 1 valid `hold/0.0` | Tình huống trọng số bằng 0 hỗn hợp: `final="hold"`, `confidence=0.0`, `consensus="insufficient"`, không có `strong_sell` | I-3 |
| E2E-D | 2 valid `hold/0.8` | ① `final_signal="hold"`, `consensus_level="high"`; ② độ dài `supporting_skills` = 2, độ dài `opposing_skills` = 0; ③ văn bản thực tế của bốn renderer đồng thời chứa "đồng thuận cao" và tên hai skill, không được xuất hiện tổ hợp "Chiến lược ủng hộ: không có" đi cùng "Mức đồng thuận: cao" | I-5, I-6 |
| E2E-E | 1 valid `buy/0.8` + 9 invalid | `consensus_level="insufficient"` (**không được** high); bốn renderer hiển thị "Đánh giá dựa trên 1 chiến lược hợp lệ (còn 9 chiến lược không hợp lệ/phân tích thất bại)" | I-4, I-6 |
| E2E-F | 2 valid opinion, trong đó một cái có `signal="BUY"` (chữ hoa) | Khi Aggregator tính `weighted_score` nội bộ phải dùng canonical `buy` để tra điểm (4.0), **không được** vì tra bảng chữ hoa thất bại mà ra 0; `strategy_synthesis.final_signal` xuất canonical chữ thường | I-7 |
| E2E-G | `supporting_skills` rỗng + `report_language="en"` | Đầu ra của bốn renderer không xuất hiện `"无"` tiếng Trung (không có), mà là `"None"` (hoặc `labels.none_label` của ngôn ngữ tương ứng) | I-8 |

## Neo mã nguồn

| Miền | Neo |
| --- | --- |
| Chuẩn hoá Signal và phán định Valid | `src/agent/protocols.py::normalize_strategy_signal`, `is_valid_strategy_signal`, `strategy_signal_score` |
| Mặt tiền phân loại và tổng hợp của StrategyEngine | `src/agent/skills/engine.py::StrategyEngine.partition_only`, `process`, `process_partition` |
| Đấu nối Orchestrator và phân loại khi thoát sớm | `src/agent/orchestrator.py::_run_strategy_engine`, `_apply_partition_fallback` |
| SkillAggregator | `src/agent/skills/aggregator.py::SkillAggregator.calculate`, `aggregate` (điểm vào tương thích) |
| ConflictDetector / StrategySynthesizer | `src/agent/skills/synthesis.py::ConflictDetector`, `StrategySynthesizer` |
| Prompt của DecisionAgent | `src/agent/agents/decision_agent.py::build_user_message` |
| Disagreement | `src/agent/disagreement.py::build_agent_disagreement_summary` |
| Gắn kết quả tổng hợp vào Dashboard | `src/agent/orchestrator.py::_collect_strategy_synthesis` |
| Renderer · Markdown | `src/services/report_renderer.py::render`, `templates/report_markdown.j2` |
| Renderer · Notification | `src/notification.py` (render dòng tổng hợp chiến lược) |
| Renderer · History | `src/services/history_service.py` (khối tổng hợp chiến lược trong chi tiết lịch sử) |
| Đa ngôn ngữ và chống hỏng payload lỏng lẻo | `src/report_language.py::_REPORT_LABELS`, `normalize_strategy_synthesis_payload`, `strategy_invalid_opinion_count`, `localize_strategy_synthesis_summary`, `labels.none_label` |
| Ma trận phản ví dụ E2E | `tests/test_multi_agent.py::TestP1SemanticConvergence`, `TestStrategyEngineE2E` |

## Tương thích và rollback

### Hành vi đã loại bỏ (sau khi Phase 1 được triển khai)

| Hành vi cũ | Sau hợp đồng |
| --- | --- |
| `normalize_strategy_signal` âm thầm trả `default="hold"` cho tín hiệu không xác định và trộn vào chuỗi bằng chứng | Tín hiệu không xác định bắt buộc đưa vào Diagnostics, không được phép xuất hiện trong `ctx.opinions` |
| Aggregator dùng `sum(...) or 1.0` để che trọng số bằng 0 | Phán định tường minh `valid_weight_sum == 0`, đi nhánh `insufficient`, `final_signal="hold"` |
| Renderer hardcode `"无"` (không có) để hiển thị phe rỗng | Tra bảng `labels.none_label` theo ngôn ngữ |
| DecisionAgent tự lọc invalid ở tầng prompt | Phân loại hoàn thành ở Orchestrator, DecisionAgent tiêu thụ trực tiếp `ctx.opinions` |
| `strategy_synthesis` xuất `neutral_skills` | Sau hợp đồng trường này không tồn tại, renderer không còn tiêu thụ |
| Dashboard của LLM ghi đè `strategy_synthesis` | Tổng hợp có thẩm quyền đến từ Aggregator, trường phía LLM bị `normalize_dashboard_payload` bóc bỏ |

### Các trường đã thêm

- `ctx.meta["invalid_opinions"]`: vị trí thu nhận Diagnostics (cấu trúc xem "Tách Evidence Chain và Diagnostics").
- `strategy_synthesis.summary_params.invalid_opinion_count`: độ dài Diagnostics.
- `strategy_synthesis.summary_params.total_opinion_count`: tổng số gốc của valid + invalid.

### Cách rollback

| Biện pháp | Tác dụng | Không thể làm gì |
| --- | --- | --- |
| Revert phiên bản các commit liên quan đến Phase 1 | Gỡ bỏ thay đổi phân loại ở Orchestrator, hội tụ Aggregator/Synthesizer, tính nhất quán renderer | Không thể chỉ revert một phần bất biến; hợp đồng hội tụ như một tổng thể |
| Chỉ giữ tài liệu hợp đồng, revert code | Giữ văn bản Baseline, quay về hành vi cũ | Chỉ có ý nghĩa tài liệu, không có lợi ích runtime; không khuyến nghị |
| Revert độc lập Phase 2/3/4 | Thay đổi runtime của từng Phase được revert độc lập | Không thể revert Baseline, mọi Phase đều phải luôn thoả mãn chín bất biến của Baseline (I-1 đến I-9) |

Baseline không thêm mục cấu hình, vì vậy không có công tắc rollback cấp env; đây là lựa chọn có chủ ý — ranh giới hợp đồng phải luôn có hiệu lực cố định trong code, không hạ cấp qua biến môi trường.
