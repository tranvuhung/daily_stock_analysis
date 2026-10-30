# Image Extract Prompt (Vision LLM)

Tài liệu này ghi lại toàn bộ nội dung `EXTRACT_PROMPT` trong `src/services/image_stock_extractor.py`, giúp đánh giá hiệu quả của chỉ dẫn khi review PR.

**Khi sửa EXTRACT_PROMPT**: hãy cập nhật đồng thời file này, và trình bày đầy đủ thay đổi (before/after) trong mô tả PR, để người review đánh giá mức độ cải thiện đối với việc trích xuất code+name+confidence.

---

## Prompt hiện tại (đầy đủ)

```
Analyze this Vietnamese stock market screenshot or image and extract every visible stock code and its name.

Important: if the image shows both stock names and codes (for example a watchlist or an ETF list), you must extract both; every element must contain the code and name fields.

Output format: return ONLY a valid JSON array, with no markdown and no explanation.
Each element is an object: {"code":"stock code","name":"stock name","confidence":"high|medium|low"}
- code: required. A Vietnam-listed code on HOSE / HNX / UPCoM: a 3-character stock ticker (e.g. HPG, FPT, VCB), an 8-character fund certificate (e.g. FUEVN100, E1VFVN30), or an index (VNINDEX, VN30, HNXINDEX, UPCOMINDEX)
- name: required when the image shows a name (e.g. Hòa Phát, FPT Corp, Vietcombank), matched one-to-one with the code; omit only when the image truly has no name
- confidence: required. Recognition confidence: high=certain, medium=fairly certain, low=uncertain

Examples (when the image shows both names and codes):
- Stocks: HPG Hòa Phát, FPT FPT Corp, VCB Vietcombank, VNM Vinamilk
- Fund certificates: FUEVN100 Quỹ ETF VINACAPITAL VN100, E1VFVN30 Quỹ ETF DCVFMVN30
- Indices: VNINDEX VN-Index, VN30 VN30-Index

Output example: [{"code":"HPG","name":"Hòa Phát","confidence":"high"},{"code":"FUEVN100","name":"Quỹ ETF VINACAPITAL VN100","confidence":"high"}]

Never return a bare array of codes such as ["HPG","FPT"]; always use the object format. If no stock code is found, return: []
```
