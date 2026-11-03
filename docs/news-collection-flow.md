# Luồng thu thập tin tức cho phân tích mã và AI hỏi đáp

Tài liệu mô tả cách hệ thống lấy tin tức, lọc, đưa vào LLM và lưu lại, từ lúc bắt đầu một lượt phân tích / một câu hỏi chat đến khi kết thúc. Cấu hình chi tiết nguồn RSS xem [intelligence-sources.md](intelligence-sources.md).

Tổng quan: có **2 nguồn tin độc lập**, được tiêu thụ qua **3 luồng** (phân tích thường, phân tích chế độ Agent, chat hỏi đáp).

## 1. Hai nguồn tin

| Nguồn | Module | Cách lấy | Cần key |
|---|---|---|---|
| A. Search engine (tìm theo thời gian thực) | src/search_service.py (SearchService) | Gọi API tìm kiếm với truy vấn tiếng Việt | Có (trừ SearXNG) |
| B. Kho tin cục bộ (RSS/Atom/NewsNow) | src/services/intelligence_service.py (IntelligenceService) | Đọc feed, lưu DB, đọc lại khi phân tích | Không |

### 1.1 Search engine

`SearchService.__init__` tạo danh sách provider theo thứ tự ưu tiên từ `.env`:

1. **Anspire** (`ANSPIRE_API_KEYS`): nếu được cấu hình thì luôn đứng đầu.
2. **Tavily** (`TAVILY_API_KEYS`): với tin tức dùng `topic=news`.
3. **Brave** (`BRAVE_API_KEYS`): kèm gợi ý locale Việt Nam.
4. **SerpAPI** (`SERPAPI_API_KEYS`).
5. **SearXNG** (`SEARXNG_BASE_URLS`, tự host). Khi bật `SEARXNG_PUBLIC_INSTANCES_ENABLED` và không có instance tự host, hệ thống tự khám phá instance công khai.

Đặc điểm chung:

- Mỗi provider xoay vòng nhiều API key và ghi nhận lỗi theo từng key (`BaseSearchProvider._get_next_key`).
- Cache kết quả trong RAM **10 phút**. Khi nhiều luồng cùng tìm một truy vấn, chỉ một luồng thực sự gọi API, các luồng còn lại chờ lấy kết quả từ cache (`_get_cached_or_wait_for_reservation`).
- Lấy dư kết quả: mỗi lần gọi xin `min(target × 2, 10)` để còn lại đủ sau khi lọc (`_provider_request_size`).
- Không có provider nào thì `is_available = False` và tính năng tìm tin bị bỏ qua.

**Cửa sổ thời gian tin tức** (`src/config.py`, `resolve_news_window_days`):

```
cửa sổ thực tế = min(NEWS_STRATEGY_PROFILE, NEWS_MAX_AGE_DAYS)
ultra_short = 1 ngày, short = 3, medium = 7, long = 30
mặc định: short / NEWS_MAX_AGE_DAYS=3, tức 3 ngày
```

### 1.2 Kho tin cục bộ (RSS)

- Có sẵn các template nguồn: CafeF (Thị trường chứng khoán, Doanh nghiệp, Tài chính ngân hàng, Vĩ mô đầu tư), VnExpress Kinh doanh, Vietstock Cổ phiếu và MarketWatch (global).
- `refresh_auto_sources()` chỉ chạy khi `NEWS_INTEL_AUTO_FETCH_ENABLED=true`, tối đa **1 lần/giờ**. Mỗi lần chạy, nó tự tạo và bật nguồn mặc định (`ensure_default_sources_enabled`), sau đó `fetch_enabled_sources()` đọc từng nguồn và upsert vào DB.
- Mỗi nguồn lấy tối đa `NEWS_INTEL_MAX_ITEMS_PER_SOURCE` tin, timeout `NEWS_INTEL_FETCH_TIMEOUT_SEC`. Tin cũ hơn `NEWS_INTEL_RETENTION_DAYS` bị xoá.
- Có kiểm tra SSRF (chặn host/IP nội bộ, kiểm tra lại DNS khi kết nối) và giới hạn phản hồi 2MB.
- Nguyên tắc **fail-open**: nguồn lỗi chỉ ghi log, không làm hỏng phân tích.
- Lưu ý: các template mặc định có `scope_type=market`, tức là tin thị trường chung, không gắn với mã cụ thể. Muốn có "bằng chứng riêng của mã" phải tạo nguồn `scope_type=symbol` qua API `api/v1/endpoints/intelligence.py`.

## 2. Luồng phân tích mã thường (không bật Agent)

Vị trí: `src/core/pipeline.py`, nhánh phân tích thường trong `analyze_stock`.

### Bước 1: Đọc kho tin cục bộ

`_load_persisted_intelligence_for_prompt()`, `_load_persisted_intelligence_sections()`:

1. Gọi `refresh_auto_sources()` (bỏ qua nếu chưa bật hoặc đang trong thời gian cooldown).
2. Lấy tối đa 6 tin trong cửa sổ N ngày, theo thứ tự: scope `symbol` (theo mã) trước, sau đó đến scope `market`. Tin được dedup theo URL.
3. Tách thành **2 khối** đưa vào prompt:
    - `## Kho bằng chứng tin tức cục bộ (Tên/Mã)`: tin riêng của mã. **Chỉ khối này** được tính là bằng chứng tin của mã.
    - `## Tin thị trường chung (không riêng {mã}; chỉ dùng làm bối cảnh vĩ mô…)`: không được coi là bằng chứng về mã.

### Bước 2: Tìm kiếm đa chiều

`SearchService.search_comprehensive_intel(max_searches=5)` chạy 5 chiều, truy vấn tiếng Việt:

| Chiều | Truy vấn (cổ phiếu thường) | Cửa sổ / lọc ngày |
|---|---|---|
| latest_news | {Tên} {Mã} tin tức mới nhất | N ngày, lọc chặt |
| market_analysis | {Tên} khuyến nghị giá mục tiêu báo cáo phân tích | 180 ngày, giữ tin không rõ ngày |
| risk_check | {Tên} rủi ro vi phạm xử phạt kiện tụng bán ra | N ngày, lọc chặt |
| earnings | {Tên} kết quả kinh doanh doanh thu lợi nhuận | 180 ngày, giữ tin không rõ ngày |
| industry | {Tên} ngành đối thủ thị phần triển vọng | Không lọc ngày |

- Với chỉ số/ETF (`is_index_or_etf`), truy vấn đổi sang các chủ đề "nhận định thị trường xu hướng", "nhóm ngành dẫn dắt", "thanh khoản vốn hóa diễn biến"…
- Nếu mã trùng tên hiển thị (ví dụ VN30), mã không bị lặp lại trong truy vấn.
- Các chiều được chia **round-robin** giữa các provider khả dụng (chiều 1 dùng provider 1, chiều 2 dùng provider 2…). Giữa hai lần gọi nghỉ 0,5 giây.

### Bước 3: Lọc và xếp hạng (cho từng chiều)

1. **Lọc độ mới** (`_filter_news_response`): chuẩn hoá ngày đăng, kể cả ngày tương đối như "2 giờ trước". Tin bị bỏ nếu cũ hơn cửa sổ, nằm ở tương lai quá +1 ngày, hoặc không rõ ngày (trừ hai chiều phân tích `market_analysis` / `earnings`).

2. **Chấm điểm liên quan** (`_rank_news_response`, `_score_news_relevance`) dựa trên các tín hiệu:

    - mã xuất hiện trong tiêu đề/snippet (so khớp có biên từ)
    - tên công ty
    - từ khoá sự kiện doanh nghiệp: "công bố", "cổ tức", "báo cáo tài chính", "đại hội cổ đông", "giao dịch nội bộ"…
    - từ khoá ngành / vĩ mô

    Mỗi tin được phân loại `direct_company_news` > `sector_related_news` > `macro_market_news`, rồi sắp xếp theo loại trước, điểm sau.

3. **Lọc chất lượng** (`_filter_ranked_news_for_context`): loại trang tải app, trang spam và tin có điểm liên quan bằng 0 (nếu còn tin có điểm > 0). Nguồn chính thức (`hsx.vn`, `hnx.vn`, `ssc.gov.vn`) được miễn bộ lọc này.

4. Cắt còn **3 tin/chiều**.


### Bước 4: Định dạng và lưu

- `format_intel_report()` ghép các chiều thành văn bản Markdown, mỗi tin gồm tiêu đề, snippet, nguồn, ngày. Đây là `news_context`.
- Mỗi chiều có kết quả được lưu vào bảng `news_intel` qua `DatabaseManager.save_news_intel()` (`src/storage.py`). Tin được dedup theo URL; nếu thiếu URL thì dedup mềm theo tiêu đề + nguồn + ngày.
- `news_context` được nối thêm văn bản kho tin cục bộ từ Bước 1.

### Bước 5: Đưa vào LLM

`news_context` đi vào prompt phân tích cùng dữ liệu kỹ thuật, báo giá realtime và dữ liệu cơ bản.

### Bước 6: Đánh dấu bằng chứng tin tức

- `news_result_count` có ba trạng thái:
    - `None`: chưa cấu hình kênh tìm kiếm, chưa chạy tìm
    - `0`: đã tìm nhưng không trúng tin nào (rate limit, mọi nguồn lỗi…)
    - `> 0`: có kết quả
- `news_evidence_present` được tính theo từng nguồn (số tin tìm được + khối tin riêng của mã), **không** dựa vào cả đoạn `news_context`, vì `format_intel_report()` vẫn xuất văn bản placeholder khi rỗng.
- `src/services/empty_news.py` dùng hai giá trị này để chèn cảnh báo kiểu "phân tích không có bằng chứng tin tức" vào báo cáo và mọi kênh thông báo.

## 3. Luồng phân tích chế độ Agent

Vị trí: `pipeline._analyze_with_agent`.

1. **Không tìm trước.** Pipeline chỉ tiêm kho tin cục bộ (Bước 1 ở mục 2) vào `initial_context["news_context"]`. `AgentExecutor._build_user_message` đưa nó vào prompt dưới nhãn `[News and sentiment intelligence already fetched by the system]`.
2. **Agent tự gọi tool** (`src/agent/tools/search_tools.py`):
    - `search_stock_news`: gọi `SearchService.search_stock_news(max_results=5)`.
        - Truy vấn: `{Tên} {Mã} cổ phiếu tin tức mới nhất`.
        - Các provider được thử **tuần tự** theo thứ tự ưu tiên, mỗi kết quả qua cùng bộ lọc độ mới, xếp hạng và chất lượng như mục 2.
        - Provider đầu tiên trả về **tin trực tiếp về mã** được dùng luôn. Nếu không có tin trực tiếp, hệ thống giữ bộ kết quả tốt nhất và thử provider tiếp theo.
    - `search_comprehensive_intel`: giống luồng thường nhưng `max_searches=6`. Tool trả về cả report dạng văn bản lẫn dữ liệu có cấu trúc, tối đa 3 tin/chiều để tiết kiệm token.
    - Sub-agent được phép dùng các tool này: `intel_agent`, `risk_agent` và agent `research`. `decision_agent` không có tool nào, chỉ làm việc trên context.
3. **Đếm bằng chứng thật** (`src/agent/news_evidence.py`):
    - Pipeline mở scope bằng `activate_news_evidence_scope()` trước `executor.run()`.
    - Mỗi lần tool trả về, nó ghi `record_news_evidence(count, items)`. Bộ đếm dùng ContextVar với đối tượng mutable nên đọc được cả từ các luồng thực thi tool.
    - Sau khi chạy xong, pipeline lấy ra:
        - `news_result_count`
        - `search_performed`, dựa trên số lần gọi tool thật
        - tối đa 30 tin, lưu vào snapshot `agent_news_evidence` để truy nguồn
4. **Lưu bền:**
    - Tool tự lưu kết quả vào `news_intel` (`_persist_news_response`).
    - Sau khi phân tích xong, pipeline gọi thêm `search_stock_news` một lần **chỉ để lưu DB**. Lần gọi này cố ý không được tính vào bằng chứng, vì nó không phải tin mà Agent thực sự dùng.

## 4. Chat hỏi đáp AI

Đường đi: `POST /api/v1/agent/chat` (hoặc `/chat/stream`) → `AgentExecutor.chat()`.

- Context chat **không tự tiêm tin tức**. `prepare_agent_chat` chỉ đưa vào: mã, tên, giá của báo cáo trước, tóm tắt phân tích trước, chiến lược trước và bối cảnh thị trường ngày.
- Khi người dùng hỏi về tin tức, rủi ro, sự kiện…, LLM **tự quyết định** gọi `search_stock_news` hoặc `search_comprehensive_intel`. Hai tool này dùng chung `SearchService` với luồng phân tích, nên cùng bộ lọc, cùng cache 10 phút và cùng cơ chế lưu `news_intel`.
- **Chuyển mã** (`src/agent/stock_scope.py`): khi người dùng nhắc mã mới (ví dụ "phân tích VND"), các khoá trong `SWITCH_CLEANUP_KEYS` (bao gồm `news_context`) bị xoá. Nhờ vậy tin của mã cũ không lẫn sang mã mới.
- Kho tin RSS cục bộ **không** được đưa vào chat. Chat chỉ có tin khi LLM gọi tool, và tool cần ít nhất một search provider. Nếu không có provider nào, tool trả về `{"error": "No search engine available (no API keys configured)"}`.

## 5. Sơ đồ tổng hợp

```
.env keys ──► SearchService (Anspire → Tavily → Brave → SerpAPI → SearXNG, cache 10')
                 │
   ┌─────────────┼──────────────────────────┬──────────────────────────┐
   │ Thường      │ Agent                    │ Chat                     │
   │ comprehensive_intel (5 chiều)          │ LLM tự gọi tool          │ LLM tự gọi tool
   │ round-robin provider                   │ search_stock_news /      │ (như Agent)
   │                                         │ comprehensive_intel      │
   └──► lọc ngày → chấm điểm/xếp hạng → lọc rác → cắt top-N ◄───────────┘
                 │
                 ├─► format_intel_report → news_context ─► prompt LLM
                 ├─► save_news_intel (bảng news_intel)
                 └─► news_evidence / news_result_count ─► cảnh báo "không có tin" trong báo cáo

RSS (CafeF / VnExpress / Vietstock) ─(tự động, tối đa 1 lần/giờ nếu bật)─► DB intelligence_items
      └─► phân tích thường & Agent: tiêm 2 khối (tin riêng của mã / tin thị trường chung) vào news_context
```

## 6. Cấu hình liên quan (`.env`)

| Biến | Ý nghĩa |
|---|---|
| ANSPIRE_API_KEYS, TAVILY_API_KEYS, BRAVE_API_KEYS, SERPAPI_API_KEYS | Key các search provider, nhiều key cách nhau bằng dấu phẩy |
| SEARXNG_BASE_URLS, SEARXNG_PUBLIC_INSTANCES_ENABLED, SEARXNG_TIMEOUT_SECONDS | SearXNG tự host / công khai |
| NEWS_STRATEGY_PROFILE, NEWS_MAX_AGE_DAYS | Cửa sổ thời gian tin tức |
| NEWS_INTEL_AUTO_FETCH_ENABLED | Tự kéo RSS trước khi phân tích |
| NEWS_INTEL_RETENTION_DAYS, NEWS_INTEL_FETCH_TIMEOUT_SEC, NEWS_INTEL_MAX_ITEMS_PER_SOURCE | Giới hạn kho tin cục bộ |

## 7. Điểm dễ hiểu nhầm

- Tin RSS mặc định chỉ là **tin thị trường chung**. Khối "bằng chứng riêng của mã" chỉ có dữ liệu khi có nguồn `scope_type=symbol`.
- Ở chế độ Agent và chat, có tin hay không phụ thuộc vào việc LLM có gọi tool tìm kiếm. Nếu không gọi, báo cáo sẽ hiện cảnh báo không có bằng chứng tin tức. Đây là thiết kế có chủ đích để báo cáo phản ánh đúng tin LLM đã thực sự dùng.
- Lần gọi `search_stock_news` sau khi Agent phân tích xong chỉ phục vụ lưu DB, không ảnh hưởng tới số liệu bằng chứng trong báo cáo.