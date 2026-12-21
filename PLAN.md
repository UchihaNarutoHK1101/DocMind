# DocMind: Kế hoạch triển khai RAG doanh nghiệp

2026-12-20 · kien

## Tổng quan và mục tiêu

DocMind là chatbot hỏi đáp trên tài liệu nội bộ, trả lời có trích dẫn tới đúng trang, chỉ cho mỗi người thấy tài liệu phòng ban mình, và có bộ eval tự động chứng minh chất lượng bằng số. Mục tiêu là có bản deploy chạy được, repo sạch và 2 con số eval để ghi CV trước ngày 04/01/2027.

**Ngân sách thời gian:** làm song song 3 dự án trong 15 ngày (21/12 đến 04/01), nên DocMind nhận khoảng 1/3 thời gian, tức 2 đến 3 giờ mỗi ngày, tổng khoảng 35 đến 40 giờ. Kế hoạch chia theo mức: MVP phải xong trước 30/12, phần stretch chỉ làm khi MVP đã deploy.

**Thứ nhà tuyển dụng AI Automation muốn thấy ở dự án này:**

- Hiểu RAG sâu hơn mức “gọi API rồi nhét vào prompt”: hybrid search, reranker, chunking có cấu trúc
- Biết đo chất lượng: bộ câu hỏi vàng, faithfulness, context recall, so sánh cấu hình bằng số
- Tư duy production: phân quyền, đồng bộ tăng dần, tracing chi phí, CI, Docker, deploy thật

**Dòng CV mục tiêu (điền số thật sau khi chạy eval):**

> DocMind: RAG nội bộ với hybrid search (BM25 + vector) và reranker, phân quyền theo phòng ban, trích dẫn tới trang. Bộ eval 60 câu chạy trong CI; reranker tăng context recall từ X% lên Y%, faithfulness đạt Z, p95 latency N giây, chi phí khoảng $0.00M mỗi câu hỏi.

## Kiến trúc hệ thống

Hệ thống có hai luồng dùng chung Postgres và Qdrant: luồng ingest chạy nền qua worker, luồng truy vấn đi qua API theo thứ tự tìm kiếm, rerank rồi sinh câu trả lời.

_[Sơ đồ: kiến trúc DocMind · luồng ingest và luồng truy vấn — xem bản plan gốc]_

Luồng truy vấn: user đăng nhập lấy JWT, API tra phòng ban trong Postgres, hybrid search chạy dense và BM25 song song trên Qdrant kèm filter phòng ban, gộp bằng RRF lấy top 30, reranker giữ top 5, LLM trả lời theo schema có trích dẫn. Nếu điểm rerank cao nhất dưới ngưỡng, hệ thống từ chối thay vì đoán. Mỗi bước là một span trên Langfuse.

## Tech stack

Stack chọn theo nguyên tắc: mỗi thành phần có bản miễn phí để deploy thật, và không trùng hoàn toàn với InvoiceFlow và HireAgent để CV thể hiện được nhiều công cụ.

| Lớp | Lựa chọn | Lý do / ghi chú |
|---|---|---|
| Ngôn ngữ, quản lý gói | Python 3.12, uv, ruff, mypy | Nhanh, chuẩn hiện tại cho dự án AI |
| API | FastAPI + Pydantic v2 | Streaming SSE cho câu trả lời, OpenAPI tự sinh |
| Parse tài liệu | PyMuPDF (pymupdf4llm) cho PDF, python-docx, Markdown | Giữ số trang và heading để trích dẫn |
| Embedding | OpenAI text-embedding-3-small (1536 chiều) qua lớp abstraction | Rẻ, hỗ trợ tiếng Việt ổn; đổi model bằng config |
| Vector DB + BM25 | [Qdrant](https://qdrant.tech/documentation/search-tuning/hybrid-search/): dense vector + sparse BM25 (FastEmbed), gộp bằng RRF qua Query API | Một DB làm cả hybrid, có Qdrant Cloud free 1 GB |
| Reranker | Cohere Rerank (multilingual) qua API; dự phòng bge-reranker-v2-m3 chạy local | Bật/tắt bằng config để so sánh trong eval |
| LLM sinh câu trả lời | Claude Haiku 5.5 (mặc định, rẻ), Claude Sonnet 5.5 (cấu hình chất lượng cao) | Output có cấu trúc: câu trả lời + danh sách chunk_id được trích |
| Metadata, user, ACL, job | PostgreSQL 16 + SQLAlchemy 2 + Alembic | Hàng đợi job bằng `SELECT ... FOR UPDATE SKIP LOCKED`, không cần thêm Redis |
| Đồng bộ nguồn | Google Drive API (changes.watch webhook + poll dự phòng); Notion là stretch | Incremental theo content hash |
| Auth | JWT đơn giản, user seed sẵn theo phòng ban | Đủ để demo phân quyền, không tốn thời gian làm OAuth |
| Eval | RAGAS (faithfulness, context recall, context precision) + LLM-as-judge tự viết cho “từ chối đúng” | Chạy trong GitHub Actions, xuất bảng so sánh cấu hình |
| Tracing | [Langfuse Cloud](https://langfuse.com/pricing) gói Hobby miễn phí | Latency, token, chi phí từng bước retrieve/rerank/generate |
| Giao diện | Streamlit | Tiết kiệm thời gian vì HireAgent đã dùng Next.js; ghi rõ trong mục đánh đổi |
| Hạ tầng | Docker Compose (local), GitHub Actions, Railway (API, worker, UI, Postgres) + Qdrant Cloud | Một lệnh `docker compose up` chạy được toàn bộ |

Nếu muốn giảm chi phí về 0 đồng: thay OpenAI embedding bằng `BAAI/bge-m3` qua FastEmbed và bỏ Cohere, chấp nhận image Docker nặng hơn.

## Model mã nguồn mở có thể tải về chạy local

Mọi thành phần model đều có bản local, nên DocMind nên có profile `LOCAL=1` chạy 100% offline. Đây vừa là điểm cộng CV (kiến trúc “không khóa nhà cung cấp”, dữ liệu không rời công ty) vừa tạo thêm một trục so sánh trong experiments. Tài liệu nội bộ Việt Nam chủ yếu là tiếng Việt, nên ưu tiên model đã fine-tune tiếng Việt.

| Vai trò | Model | Kích thước / phần cứng | Ghi chú |
|---|---|---|---|
| Embedding đa ngôn ngữ | [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | 568M tham số, chạy CPU được, GPU nhanh hơn nhiều | Sinh cả dense và sparse, thay được BM25 |
| Embedding tiếng Việt | [AITeamVN/Vietnamese_Embedding](https://huggingface.co/AITeamVN/Vietnamese_Embedding) | Fine-tune từ bge-m3, cùng kích thước | Ứng viên mạnh nhất cho tài liệu tiếng Việt |
| Embedding nhẹ | intfloat/multilingual-e5-small | 118M, chạy CPU thoải mái | Baseline rẻ, dùng khi deploy RAM thấp |
| Reranker đa ngôn ngữ | [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | 568M, CPU chậm với top-50 (vài giây) | Thay thế Cohere Rerank |
| Reranker tiếng Việt | [AITeamVN/Vietnamese_Reranker](https://huggingface.co/AITeamVN/Vietnamese_Reranker), [ViRanker](https://huggingface.co/nrl-ai/viranker-mirror) | Cùng cỡ bge-m3 | So sánh với bge-reranker-v2-m3 trên bộ eval tiếng Việt |
| LLM local | Qwen3 4B hoặc 8B qua Ollama (hoặc bản Qwen mới nhất trên Ollama) | 4B chạy được trên laptop 16 GB RAM, bản quantized Q4 | Tiếng Việt khá; chỉ dùng cho profile local, không dùng làm judge |
| Parse PDF nâng cao (stretch) | Docling (IBM) | Chạy CPU, chậm hơn PyMuPDF | Hiểu bảng và layout tốt hơn, dùng cho PDF scan |
| OCR (stretch) | PaddleOCR hoặc VietOCR | CPU được | Chỉ cần nếu có tài liệu scan |

**Cách tải và chạy:** embedding và reranker qua `sentence-transformers` hoặc `FlagEmbedding` (tải tự động từ Hugging Face, cache trong volume Docker); LLM qua `ollama pull qwen3:4b`. Trên Railway không có GPU nên bản deploy dùng API, bản local dùng model mở, cùng một interface `Embedder`, `Reranker`, `LLM`.

Tham khảo benchmark embedding tiếng Việt: [VN-MTEB](https://arxiv.org/abs/2507.21500).

## Cấu trúc thư mục repo

Một monorepo Python, chia theo tầng: `ingestion` (đưa tài liệu vào), `retrieval` (tìm), `generation` (trả lời), `eval` (đo). Mỗi tầng có interface riêng để đổi model bằng config mà không sửa code.

```
docmind/
├── README.md                  # sơ đồ, demo GIF, bảng kết quả eval, mục "đánh đổi"
├── CLAUDE.md                  # quy ước code cho Claude Code
├── pyproject.toml             # uv, ruff, mypy, pytest
├── docker-compose.yml         # api, worker, ui, postgres, qdrant (+ ollama profile local)
├── .env.example
├── .github/workflows/
│   ├── ci.yml                 # lint, type check, unit test
│   └── eval.yml               # chạy eval nhỏ trên PR, comment bảng kết quả
├── configs/
│   ├── baseline.yaml          # dense only, không rerank
│   ├── hybrid.yaml            # dense + BM25, RRF
│   ├── hybrid_rerank.yaml     # + reranker (cấu hình production)
│   └── local.yaml             # toàn bộ model mã nguồn mở
├── src/docmind/
│   ├── config.py              # Pydantic Settings, nạp YAML
│   ├── api/
│   │   ├── main.py            # FastAPI app
│   │   ├── deps.py            # auth JWT, lấy user + phòng ban
│   │   └── routes/            # chat.py, documents.py, webhooks.py, admin.py
│   ├── ingestion/
│   │   ├── parsers/           # pdf.py, docx.py, markdown.py
│   │   ├── chunker.py         # chunk theo heading, giữ số trang
│   │   ├── pipeline.py        # parse → chunk → embed → upsert, idempotent theo hash
│   │   └── connectors/        # gdrive.py, notion.py (stretch), local_folder.py
│   ├── retrieval/
│   │   ├── embedder.py        # interface + OpenAI / bge-m3 / Vietnamese_Embedding
│   │   ├── vector_store.py    # Qdrant: dense + sparse, filter ACL
│   │   ├── hybrid.py          # RRF fusion
│   │   └── reranker.py        # interface + Cohere / bge-reranker / Vietnamese_Reranker
│   ├── generation/
│   │   ├── prompts/           # answer.md, refuse.md (version hóa prompt)
│   │   ├── answerer.py        # sinh câu trả lời có cấu trúc + citations
│   │   └── guard.py           # ngưỡng điểm rerank để từ chối trả lời
│   ├── worker/
│   │   └── jobs.py            # vòng lặp lấy job SKIP LOCKED, retry, backoff
│   ├── db/
│   │   ├── models.py          # SQLAlchemy
│   │   └── migrations/        # Alembic
│   └── observability/
│       └── tracing.py         # Langfuse span, tính chi phí
├── ui/
│   └── app.py                 # Streamlit: login, chat, citation mở PDF tới trang
├── eval/
│   ├── datasets/
│   │   ├── golden_vi.jsonl    # 60 câu hỏi tự soạn, có đáp án + chunk đúng
│   │   └── unanswerable.jsonl # 15 câu không có trong tài liệu
│   ├── run_eval.py            # chạy 1 config, xuất JSON kết quả
│   ├── compare.py             # so sánh nhiều config → bảng Markdown + biểu đồ
│   ├── metrics/               # retrieval.py (recall@k, MRR, nDCG), judge.py
│   └── results/               # kết quả đã commit, dùng cho README
├── data/
│   └── sample_corpus/         # 30–50 tài liệu mẫu chia 3 phòng ban
├── scripts/
│   ├── seed_users.py
│   ├── build_corpus.py
│   └── download_models.sh     # tải model local trước khi chạy offline
└── tests/
    ├── unit/                  # chunker, RRF, ACL filter, guard
    └── integration/           # API end-to-end với Qdrant + Postgres trong Docker
```

## Data model

Postgres giữ nguồn sự thật (user, quyền, tài liệu, job, lịch sử hỏi đáp); Qdrant chỉ giữ vector và payload để lọc. Quyền được áp ở bước retrieval bằng filter của Qdrant, không bao giờ dựa vào prompt.

**Postgres**

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `departments` | id, name | Ví dụ: HR, Finance, Engineering |
| `users` | id, email, password_hash, role (`member` / `admin`) |  |
| `user_departments` | user_id, department_id | Một người có thể thuộc nhiều phòng |
| `sources` | id, kind (`gdrive` / `notion` / `upload`), config_json, sync_cursor, last_synced_at | `sync_cursor` = pageToken của Drive changes |
| `documents` | id, source_id, external_id, title, mime, department_id, visibility (`department` / `public`), content_hash, version, status, updated_at | Unique (source_id, external_id); đổi hash mới re-index |
| `chunks` | id (uuid, trùng point id Qdrant), document_id, ord, page_start, page_end, heading_path, text, token_count | Giữ text để hiển thị citation và chạy BM25 lại khi cần |
| `jobs` | id, type (`ingest` / `delete` / `sync`), payload_json, status, attempts, next_run_at, last_error | Hàng đợi SKIP LOCKED, tối đa 5 lần retry, sau đó `dead` |
| `conversations`, `messages` | message: role, content, citations_json, trace_id, latency_ms, cost_usd, feedback (+1/−1) | `trace_id` nối sang Langfuse |
| `audit_log` | user_id, action, target, at | Ai hỏi gì, xem tài liệu nào |

**Qdrant collection `chunks`**

- Vector `dense` (kích thước theo embedder) và vector sparse `bm25`
- Payload: `chunk_id`, `document_id`, `department_id`, `visibility`, `page_start`, `title`, `doc_version`
- Payload index trên `department_id` và `visibility`; filter mỗi truy vấn: `department_id IN user.departments OR visibility = public`
- Mỗi config embedding dùng một collection riêng (`chunks__bge_m3`, `chunks__oai_small`) để experiments không đè nhau

**Schema câu trả lời của LLM (Pydantic)**

```
class Answer(BaseModel):
    answer: str                 # có đánh dấu [1], [2]
    citations: list[int]        # chỉ số chunk trong context đã dùng
    answerable: bool            # False khi không đủ căn cứ
    confidence: Literal["high", "medium", "low"]
```

## Tính năng theo mức ưu tiên

P0 là MVP bắt buộc xong trước 30/12; P1 làm nếu P0 đã deploy; P2 chỉ ghi vào README là “hướng phát triển” nếu không kịp.

| Ưu tiên | Tính năng | Tiêu chí xong |
|---|---|---|
| P0 | Ingest PDF/DOCX/MD từ thư mục hoặc upload, chunk theo heading, giữ số trang | 40 tài liệu mẫu vào Qdrant, chạy lại không sinh trùng |
| P0 | Hybrid search dense + BM25, gộp RRF | Unit test RRF; recall@10 đo được |
| P0 | Reranker bật/tắt bằng config | 3 config chạy được cùng một lệnh eval |
| P0 | Trả lời có trích dẫn [n] tới tài liệu + trang, streaming | UI bấm citation hiện đoạn gốc và số trang |
| P0 | Từ chối khi không đủ căn cứ (ngưỡng điểm rerank + cờ `answerable`) | ≥ 80% câu trong `unanswerable.jsonl` bị từ chối |
| P0 | Phân quyền theo phòng ban qua JWT + filter Qdrant | Test: user HR không bao giờ nhận chunk Finance |
| P0 | Bộ eval 60 + 15 câu, RAGAS + retrieval metrics, chạy trong CI | Bảng so sánh 3 config commit vào `eval/results/` |
| P0 | Tracing Langfuse: latency, token, chi phí từng bước | Dashboard có trace thật, ảnh chụp trong README |
| P0 | Docker Compose + deploy Railway + Qdrant Cloud | URL demo công khai chạy được |
| P1 | Đồng bộ Google Drive incremental (changes.watch webhook + poll 10 phút dự phòng) | Sửa file trên Drive, trong 1 phút câu trả lời đổi theo |
| P1 | Profile local 100% model mở (bge-m3, bge-reranker, Qwen qua Ollama) | `docker compose --profile local up` chạy offline |
| P1 | Workflow eval trên PR tự comment bảng kết quả, fail nếu faithfulness tụt > 5 điểm | PR mẫu có comment của bot |
| P1 | Query rewriting cho câu hỏi nối tiếp trong hội thoại | “Còn phòng Finance thì sao?” trả lời đúng ngữ cảnh |
| P1 | Feedback 👍/👎 gửi về Langfuse score |  |
| P2 | Connector Notion |  |
| P2 | Semantic cache cho câu hỏi lặp lại |  |
| P2 | Parse PDF scan bằng Docling/OCR, bảng biểu |  |
| P2 | Contextual retrieval (thêm tóm tắt tài liệu vào đầu mỗi chunk trước khi embed) | Thêm 1 dòng trong bảng experiments |

**Corpus mẫu:** không dùng tài liệu thật của công ty nào. Tự tạo 30 đến 50 tài liệu cho một công ty giả (sổ tay nhân sự, quy trình công tác phí, chính sách bảo mật, hướng dẫn onboarding kỹ thuật), kết hợp văn bản pháp luật công khai như Bộ luật Lao động 2019 để có tài liệu dài, nhiều trang.

## Lịch theo ngày (21/12/2026 đến 04/01/2027)

Mỗi ngày khoảng 2,5 giờ cho DocMind, phần còn lại dành cho HireAgent và InvoiceFlow. MVP đóng băng ngày 30/12; sau mốc đó chỉ thêm P1, experiments và đóng gói. Nếu trễ, cắt theo thứ tự: Drive sync, profile local, eval trên PR.

| Ngày | Việc chính | Kết quả cuối ngày |
|---|---|---|
| T2 21/12 | Khởi tạo repo, uv, ruff, Docker Compose (Postgres, Qdrant), config YAML, CLAUDE.md | `docker compose up` chạy, CI lint xanh |
| T3 22/12 | Tạo corpus mẫu 40 tài liệu / 3 phòng ban; parser PDF, DOCX, MD; chunker theo heading giữ trang | Unit test chunker pass |
| T4 23/12 | Embed + upsert Qdrant (dense + sparse BM25), idempotent theo hash; bảng `jobs` + worker | Ingest toàn bộ corpus, chạy lại không trùng |
| T5 24/12 | Hybrid search RRF + filter phân quyền; CLI `docmind search` | Test ACL pass |
| T6 25/12 | Soạn bộ eval: LLM sinh nháp câu hỏi từ chunk, tự duyệt lại 60 câu + 15 câu không trả lời được; metric recall@k, MRR | Số recall đầu tiên của baseline và hybrid |
| T7 26/12 | Reranker (Cohere + bge-reranker); answerer có schema + citation; guard từ chối | Trả lời đúng định dạng từ CLI |
| CN 27/12 | FastAPI: `/chat` streaming SSE, `/documents`, auth JWT, seed user; Langfuse tracing | Trace đầu tiên trên Langfuse |
| T2 28/12 | Streamlit UI (login, chat, citation); RAGAS đầy đủ cho 3 config | Bảng kết quả eval v1 trong `eval/results/` |
| T3 29/12 | Dockerfile hoàn chỉnh, `ci.yml`, `eval.yml`; deploy Railway + Qdrant Cloud | URL demo công khai |
| T4 30/12 | **MVP freeze.** Sửa lỗi, test tích hợp, dọn code | Mọi P0 đạt tiêu chí |
| T5 31/12 | P1: đồng bộ Google Drive (webhook + poll dự phòng) | Sửa file trên Drive, câu trả lời cập nhật |
| T6 01/01 | Ngày nhẹ: chạy experiments model local (bge-m3, Vietnamese_Embedding, reranker tiếng Việt) trong nền | Kết quả nhóm E3, E4 |
| T7 02/01 | Experiments chunk size, top-k, ngưỡng từ chối; vẽ biểu đồ; chốt config production | Bảng experiments cuối cùng |
| CN 03/01 | README, sơ đồ kiến trúc, quay video demo 2 phút, mục “đánh đổi” | README hoàn chỉnh |
| T2 04/01 | Điền số thật vào dòng CV, kiểm tra lại demo, tag `v1.0` | Nộp CV |

## Danh sách task

Mỗi task cỡ 30 đến 90 phút, đủ nhỏ để giao từng cái cho Claude Code. Thứ tự trong mỗi nhóm là thứ tự làm.

**A. Nền tảng (P0)**

- [x] A1. Khởi tạo repo theo cấu trúc trên, `pyproject.toml` với uv, ruff, mypy, pytest
- [x] A2. `docker-compose.yml`: postgres, qdrant, api, worker, ui; healthcheck
- [x] A3. `config.py` nạp YAML + `.env`, chọn config bằng `DOCMIND_CONFIG`
- [x] A4. Model SQLAlchemy + migration Alembic đầu tiên
- [x] A5. `ci.yml`: lint, mypy, unit test

**B. Ingestion (P0)**

- B1. Script tạo corpus mẫu 40 tài liệu, 3 phòng ban + 1 nhóm public
- [x] B2. Parser PDF (PyMuPDF, giữ số trang), DOCX, Markdown
- [x] B3. Chunker theo heading, 300–600 token, overlap 50, lưu `heading_path` và trang
- [x] B4. Interface `Embedder` + bản OpenAI; sparse BM25 bằng FastEmbed
- [x] B5. Pipeline idempotent theo `content_hash`, xóa chunk cũ khi tài liệu đổi
- [x] B6. Worker job SKIP LOCKED, retry backoff, trạng thái `dead` sau 5 lần

**C. Retrieval và trả lời (P0)**

- [x] C1. Qdrant hybrid query (prefetch dense + sparse, RRF) với filter phân quyền
- [x] C2. Interface `Reranker` + Cohere + bge-reranker-v2-m3
- [x] C3. Prompt trả lời có citation, output theo schema `Answer`
- [x] C4. Guard từ chối: điểm rerank cao nhất < ngưỡng hoặc `answerable=False`
- [x] C5. Test: user phòng A không bao giờ nhận chunk phòng B (property test với nhiều câu hỏi)

**D. API, UI, quan sát (P0)**

- [x] D1. Auth JWT, seed 6 user (2 mỗi phòng, 1 admin)
- [x] D2. `/chat` streaming SSE, lưu `messages` kèm latency, cost, trace_id
- [x] D3. `/documents` upload + liệt kê theo quyền; `/admin/reindex`
- [x] D4. Langfuse span cho retrieve, rerank, generate; tính chi phí theo bảng giá trong config
- [x] D5. Streamlit: đăng nhập, chat, bấm citation xem đoạn gốc + trang, nút 👍/👎

**E. Eval (P0)**

- [x] E1. `golden_vi.jsonl`: 60 câu (question, reference_answer, relevant_chunk_ids, department, loại câu)
- [x] E2. `unanswerable.jsonl`: 15 câu không có trong corpus hoặc thuộc phòng ban khác
- [x] E3. Metric retrieval: recall@5, recall@10, MRR, nDCG@10
- [x] E4. RAGAS faithfulness, context recall, context precision, answer relevancy; judge = model khác model sinh
- [x] E5. `compare.py` xuất bảng Markdown + biểu đồ PNG; cache kết quả để CI rẻ
- [x] E6. `eval.yml` chạy bản 20 câu trên mỗi PR

**F. Deploy và đóng gói (P0)**

- F1. Railway: api, worker, ui, Postgres; Qdrant Cloud; biến môi trường
- F2. Rate limit đơn giản + giới hạn chi phí ngày cho demo công khai
- F3. README, sơ đồ, video demo, mục đánh đổi

**G. Mở rộng (P1)**

- G1. Google Drive connector: OAuth service account, `changes.watch`, lưu pageToken, gia hạn channel
- G2. Profile local: bge-m3, bge-reranker, Qwen qua Ollama; `scripts/download_models.sh`
- G3. Eval trên PR tự comment, chặn merge khi tụt chất lượng
- G4. Query rewriting cho hội thoại nhiều lượt

## Eval và số liệu ghi CV

Bộ eval là phần tạo khác biệt lớn nhất của dự án: phần lớn CV intern có RAG nhưng không có số đo. Mỗi con số ghi CV phải tái hiện được bằng một lệnh `make eval CONFIG=...`.

**Bộ dữ liệu eval**

- 60 câu có đáp án, chia 4 loại: tra cứu 1 đoạn (25), tổng hợp nhiều đoạn (15), câu có số liệu / ngày tháng (10), câu dùng từ đồng nghĩa khác tài liệu (10)
- 15 câu không trả lời được: 10 câu không có trong corpus, 5 câu có trong tài liệu của phòng ban mà user không có quyền
- Sinh nháp bằng LLM từ chunk ngẫu nhiên, sau đó tự duyệt và sửa tay từng câu; ghi rõ quy trình này trong README

**Metric**

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Retrieval | recall@5, recall@10, MRR, nDCG@10 | Chunk đúng có nằm trong top-k không, xếp hạng cao không |
| Generation (RAGAS) | faithfulness, answer relevancy | Câu trả lời có bịa ngoài context không, có đúng câu hỏi không |
| Context (RAGAS) | context recall, context precision | Context đưa cho LLM đủ và gọn không |
| Citation | citation accuracy (LLM-as-judge) | Mỗi [n] có thật sự chứa ý được nêu không |
| Từ chối | refusal rate trên `unanswerable`, false refusal trên `golden` | Từ chối đúng lúc, không từ chối bừa |
| Bảo mật | ACL leak rate (phải = 0) | Chunk ngoài quyền xuất hiện trong context |
| Vận hành | p50 / p95 latency, token và USD mỗi câu (từ Langfuse) | Chi phí thật của từng config |

**Quy tắc để số đáng tin:** judge dùng model khác model sinh câu trả lời; ghi lại seed, version prompt và commit hash trong mỗi file kết quả; chạy mỗi config 2 lần và báo cáo trung bình; kiểm tra tay 15 câu ngẫu nhiên xem judge có chấm đúng không (ghi tỉ lệ đồng thuận vào README).

**3 con số nên đưa lên CV:** mức tăng context recall hoặc recall@5 khi thêm hybrid + reranker; faithfulness của config production; chi phí và p95 latency mỗi câu. Thêm “0 rò rỉ quyền trên N truy vấn kiểm thử” nếu còn chỗ.

## Experiments và benchmark

Mỗi experiment đổi đúng một biến, giữ nguyên phần còn lại, chạy trên cùng bộ eval. Kết quả gộp thành một bảng ablation trong README, đây là thứ nhà tuyển dụng hay hỏi khi phỏng vấn: “tại sao bạn chọn cấu hình này?”.

**Ma trận experiment**

| Mã | Biến thay đổi | Các giá trị | Metric chính | Ưu tiên |
|---|---|---|---|---|
| E1 | Phương pháp retrieval | BM25 only, dense only, hybrid RRF | recall@5, MRR | P0 |
| E2 | Reranker | không, Cohere, bge-reranker-v2-m3 | context precision, faithfulness, latency | P0 |
| E3 | Embedding model | OpenAI 3-small, bge-m3, Vietnamese_Embedding, multilingual-e5-small | recall@5, chi phí index | P1 |
| E4 | Reranker tiếng Việt | bge-reranker-v2-m3, Vietnamese_Reranker, ViRanker | nDCG@10 | P1 |
| E5 | Chunk size | 256, 512, 1024 token; theo heading vs cắt cố định | context recall, faithfulness | P1 |
| E6 | Số chunk đưa vào LLM | top 3, 5, 8 sau rerank | faithfulness, token, chi phí | P1 |
| E7 | Ngưỡng từ chối | quét ngưỡng điểm rerank | đường refusal rate vs false refusal | P1 |
| E8 | LLM sinh | Haiku 5.5, Sonnet 5.5, Qwen local | faithfulness, latency, USD/câu | P2 |
| E9 | Contextual retrieval | có / không thêm tóm tắt tài liệu vào chunk | recall@5 | P2 |

**Benchmark công khai để kiểm chứng ngoài bộ eval tự soạn**

Bộ eval tự soạn nhỏ và dễ bị nghi là “tự chấm cho mình”, nên chạy thêm retrieval trên ít nhất một bộ công khai. Chỉ cần lấy một mẫu con (ví dụ 500 câu) để chạy trong vài phút.

| Benchmark | Ngôn ngữ | Dùng để đo |
|---|---|---|
| Zalo AI 2021 Legal Text Retrieval | Tiếng Việt, văn bản luật | Retrieval trên tài liệu dài, sát với tài liệu nội bộ (E1, E3, E4) |
| UIT-ViQuAD 2.0 | Tiếng Việt, có câu không trả lời được | Kiểm tra khả năng từ chối (E7) |
| [VN-MTEB](https://arxiv.org/abs/2507.21500) (nhóm retrieval) | Tiếng Việt | So sánh embedding với số đã công bố (E3) |
| BEIR: SciFact hoặc FiQA | Tiếng Anh | Đối chiếu với kết quả BM25 / dense quen thuộc trong paper |

Tải các bộ này qua Hugging Face Datasets; kiểm tra license trước khi commit mẫu vào repo (chỉ commit script tải, không commit dữ liệu).

**Benchmark vận hành**

- Load test 50 câu hỏi đồng thời bằng Locust hoặc k6: p50/p95 latency, lỗi
- Thời gian ingest 100 trang PDF, thời gian từ lúc sửa file trên Drive đến lúc câu trả lời cập nhật
- Chi phí index toàn bộ corpus và chi phí trung bình mỗi câu cho từng config

**Cách trình bày:** một bảng ablation (hàng = config, cột = metric) và một biểu đồ “chất lượng vs chi phí” (trục x = USD mỗi câu, trục y = faithfulness), đánh dấu config production đã chọn.

## Deploy, README và demo

**Deploy:** Railway chạy 3 service từ cùng một image (api, worker, ui) cộng Postgres add-on; Qdrant Cloud free cluster; Langfuse Cloud. Demo công khai cần 3 lớp bảo vệ chi phí: tài khoản demo cố định (hiển thị sẵn trên trang login), rate limit 20 câu/giờ mỗi user, và trần chi phí ngày trong config (vượt thì trả lỗi thân thiện). Kiểm tra lại giá và giới hạn gói free của Railway, Qdrant và Langfuse ngay khi deploy vì chúng hay đổi.

**README theo thứ tự:**

1. Một câu mô tả + GIF demo 15 giây + link demo + tài khoản thử
2. Bảng kết quả eval (3 config chính) ngay phía trên, trước cả phần cài đặt
3. Sơ đồ kiến trúc (Mermaid hoặc ảnh)
4. Tính năng và cách chạy: `docker compose up`, `make eval`, profile local
5. Experiments: bảng ablation + biểu đồ chất lượng vs chi phí
6. **Những gì tôi đánh đổi**: Streamlit thay Next.js, Postgres làm queue thay Redis, JWT tự làm thay SSO, bộ eval 75 câu tự soạn và giới hạn của nó
7. Hướng phát triển (các mục P2)

**Video demo 2 phút:**

| Thời điểm | Nội dung |
|---|---|
| 0:00–0:15 | Vấn đề: nhân viên tìm chính sách nội bộ mất thời gian |
| 0:15–0:50 | User HR hỏi, câu trả lời có citation, bấm mở đúng trang |
| 0:50–1:10 | User Engineering hỏi cùng câu về tài liệu Finance, bị từ chối đúng |
| 1:10–1:30 | Sửa file trên Google Drive, hỏi lại, câu trả lời cập nhật |
| 1:30–1:50 | Langfuse trace và bảng eval trong CI |
| 1:50–2:00 | Con số chính và link repo |

## Prompt khởi động Claude Code

Dán prompt dưới vào Claude Code trong thư mục rỗng `docmind/`. Sau phiên đầu, mỗi ngày giao tiếp bằng câu ngắn: “Làm task B2 và B3 theo PLAN.md”. Nên lưu cả doc này thành `PLAN.md` trong repo để Claude Code đọc được.

```
Bạn là kỹ sư chính của dự án DocMind: hệ thống RAG nội bộ doanh nghiệp, dùng làm portfolio
xin thực tập AI Automation. Hạn hoàn thành: 04/01/2027. Kế hoạch đầy đủ nằm trong PLAN.md.

Bối cảnh và ràng buộc:
- Python 3.12, uv, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, Postgres 16, Qdrant,
  Streamlit, Langfuse, RAGAS. Docker Compose cho local, deploy Railway + Qdrant Cloud.
- Mọi model (embedder, reranker, LLM) đi qua interface trong src/docmind/*, chọn bằng file
  YAML trong configs/. Không hard-code tên model trong code nghiệp vụ.
- Phân quyền theo phòng ban PHẢI áp dụng bằng filter Qdrant ở tầng retrieval, không bao giờ
  dựa vào prompt. Mọi thay đổi ở retrieval phải giữ test ACL xanh.
- Ingestion idempotent theo content_hash. Hàng đợi job bằng Postgres SKIP LOCKED, không thêm Redis.
- Câu trả lời theo schema Answer (answer, citations, answerable, confidence) và trích dẫn
  tới tài liệu + số trang. Từ chối khi không đủ căn cứ.
- Không commit secret. Biến môi trường mới phải thêm vào .env.example.
- Code có type hint đầy đủ, ruff + mypy sạch, mỗi module có unit test. Commit nhỏ, message rõ.

Cách làm việc:
1. Đọc PLAN.md. Tạo CLAUDE.md tóm tắt quy ước trên, lệnh chạy test/lint/eval, và cấu trúc thư mục.
2. Mỗi lần tôi giao task (ví dụ "B2"), hãy: nêu ngắn cách làm, viết test trước nếu hợp lý,
   implement, chạy ruff + mypy + pytest, rồi tick task trong PLAN.md và commit.
3. Nếu một quyết định thiết kế làm thay đổi kế hoạch, hỏi tôi trước và ghi vào
   docs/decisions.md (bối cảnh, lựa chọn, lý do) để sau này viết mục "đánh đổi" trong README.
4. Ưu tiên P0. Không làm P1/P2 khi P0 chưa xong.

Phiên hôm nay: làm nhóm task A (A1 đến A5). Kết thúc khi `docker compose up` chạy được
Postgres + Qdrant + API trả /health, và CI lint/test xanh. Báo lại những gì đã làm và bước tiếp theo.
```

**Prompt mẫu cho các ngày sau**

- 22/12: “Tạo corpus mẫu (B1), sau đó làm B2 và B3. Corpus là công ty giả tên Phương Nam Tech, 3 phòng HR, Finance, Engineering.”
- 25/12: “Làm E1–E3. Sinh nháp 90 câu hỏi từ chunk, xuất ra file để tôi duyệt; chưa ghi vào golden_vi.jsonl.”
- 28/12: “Chạy eval cho baseline, hybrid, hybrid_rerank; tạo bảng so sánh trong eval/results/ và giải thích kết quả.”
