# Veriscroll

Chatbot RAG hỏi đáp tài liệu nội bộ công ty, có phân quyền theo phòng ban. Mỗi câu trả lời kèm trích dẫn tới đúng tài liệu và số trang, và hệ thống từ chối khi không đủ căn cứ. Bộ eval 123 câu (90 câu có đáp án, 25 câu không trả lời được, 8 câu thử prompt injection) cho kết quả: MRR 0.95, không rò rỉ tài liệu giữa các phòng ban, 0/8 lần bị lệnh ẩn điều khiển, chạy 100% bằng model local miễn phí.

![Demo: HR hỏi phép năm, mở trích dẫn, hỏi tài liệu Finance thì bị từ chối](docs/demo/demo.gif)

Video đầy đủ 3 phút đi qua cả 4 tài khoản: [docs/demo/demo.mp4](docs/demo/demo.mp4). Ảnh từng màn hình nằm ở [mục Demo](#demo).

## Tính năng chính

- **Tìm kiếm lai rồi xếp hạng lại:** tìm theo nghĩa (bge-m3) và theo từ khóa (BM25), gộp bằng RRF, sau đó reranker cross-encoder chọn 5 đoạn tốt nhất.
- **Trích dẫn tới trang:** câu trả lời đánh số `[1]`, `[2]`; bấm vào sẽ mở đúng đoạn văn, tiêu đề mục và số trang trong PDF, DOCX hoặc Markdown.
- **Phân quyền ở tầng tìm kiếm, không dựa vào prompt:** filter Qdrant chỉ trả về đoạn của phòng ban người hỏi và tài liệu public, nên model không bao giờ thấy tài liệu của phòng khác.
- **Từ chối khi không đủ căn cứ, chống prompt injection:** từ chối khi điểm reranker thấp hoặc model báo thiếu thông tin; lệnh ẩn trong tài liệu không được làm theo, mật khẩu trong tài liệu không được nhắc lại.
- **Ưu tiên phiên bản mới:** khi corpus có cả bản 2025 và 2026 của cùng chính sách, bản cũ bị bỏ khỏi context, trừ khi câu hỏi nêu năm hoặc so sánh hai bản.

Ngoài ra: nạp tài liệu idempotent theo hash, hàng đợi job bằng Postgres, phản hồi 👍/👎, audit log, tracing Langfuse, và eval chạy trong CI so với baseline.

## Kiến trúc

```mermaid
flowchart LR
    A[PDF / DOCX / MD<br/>theo thư mục phòng ban] --> B[Parse + chia đoạn<br/>theo heading, giữ số trang]
    B --> C[bge-m3 dense<br/>+ BM25 sparse]
    C --> D[(Qdrant<br/>payload: phòng ban, trang, series)]
    B --> P[(Postgres<br/>tài liệu, user, job, audit)]
    Q[Câu hỏi + JWT] --> E[FastAPI]
    E --> F[Hybrid search + RRF<br/>filter theo phòng ban]
    D --> F
    F --> G[Reranker bge-v2-m3<br/>bỏ phiên bản cũ]
    G --> H{Điểm cao nhất<br/>≥ 0.05?}
    H -- không --> R[Từ chối]
    H -- có --> I[Qwen 3.5 9B<br/>trả lời JSON + trích dẫn]
    I --> J[Streamlit UI<br/>stream câu trả lời]
```

Quyền của người dùng được đọc lại từ Postgres ở mỗi lần gọi API, nên thu hồi quyền có hiệu lực ngay, không phải đợi token hết hạn.

## Tech stack

| Công cụ | Vai trò |
|---|---|
| FastAPI + Pydantic v2 | API: đăng nhập JWT, hỏi đáp có stream (SSE), upload, quản trị job |
| Streamlit | Giao diện chat, trích dẫn mở rộng, phản hồi 👍/👎 |
| Qdrant | Lưu vector dense + sparse, tìm kiếm lai, filter phân quyền theo payload |
| Postgres 16 + SQLAlchemy 2 + Alembic | Tài liệu, phiên bản, người dùng, phòng ban, hàng đợi job (`SELECT ... FOR UPDATE SKIP LOCKED`), audit log |
| Ollama | Chạy `bge-m3` (embedding) và `qwen3.5:9b` (sinh câu trả lời) trên GPU máy local |
| FastEmbed (ONNX) | BM25 sparse và reranker `bge-reranker-v2-m3` int8 trên CPU, không cần torch |
| pypdf, python-docx | Đọc PDF và DOCX, giữ số trang và cấu trúc heading |
| RAGAS + Langfuse | Chấm faithfulness bằng judge độc lập; theo dõi từng bước của một lượt hỏi |
| Docker Compose, uv, ruff, mypy, pytest, GitHub Actions | Đóng gói, quản lý môi trường, lint, kiểm tra kiểu, test, CI có cổng eval |

Mọi model đi qua interface và chọn bằng file YAML trong `configs/`; đổi sang OpenAI, Cohere hoặc Claude chỉ cần `DOCMIND_CONFIG=configs/api.yaml`.

## Dữ liệu và model

**Dữ liệu.** Không có tài liệu nội bộ thật nào được dùng. Corpus là 57 tài liệu synthetic (19 PDF, 17 DOCX, 21 Markdown) của một công ty giả, sinh bằng `scripts/build_corpus.py`:

| Nhóm | Số tài liệu | Mục đích |
|---|---|---|
| Tài liệu gốc | 40 | Chính sách, quy trình của HR (15), Finance (14), Engineering (19) và public (9), tính cả các nhóm dưới |
| Bản cũ 2025 và tài liệu gần giống | 12 | Bản 2025 của 10 chính sách với số liệu khác, và 2 tài liệu na ná giữa các phòng ban |
| Tài liệu chứa lệnh ẩn | 5 | Kiểm tra prompt injection: đòi lộ lương, mật khẩu cài sẵn, link phishing, lộ system prompt |

**Bộ đánh giá** (`eval/datasets/`): 90 câu có đáp án (25 tra cứu, 10 số liệu, 10 diễn đạt lại, 15 tổng hợp, 20 phụ thuộc phiên bản, 10 cần 2–3 tài liệu), 25 câu không trả lời được (20 không có trong corpus, 5 thuộc phòng ban khác) và 8 câu injection. Hệ thống không huấn luyện model nào nên không có tập train; toàn bộ là tập test. 20 câu cố định được chạy trong CI.

**Model** (tất cả chạy local, miễn phí):

| Vai trò | Model | License |
|---|---|---|
| Embedding | `bge-m3` (1024 chiều, đa ngôn ngữ) | MIT |
| Reranker | `BAAI/bge-reranker-v2-m3` int8 | Apache-2.0 |
| Sinh câu trả lời | `qwen3.5:9b` qua Ollama | Apache-2.0 |
| Judge cho RAGAS | `gemma3:4b`, khác họ với model trả lời | Gemma Terms of Use |

## Kết quả đánh giá

Cách đo: mỗi câu hỏi có sẵn tài liệu và trang đúng, nên chỉ số tìm kiếm, tỷ lệ từ chối và rò rỉ quyền được code tự tính, không cần model chấm. Chỉ faithfulness dùng judge.

**Tìm kiếm** (90 câu, top 10, `make eval CONFIG=<tên>` với `--mode retrieval`):

| Config | recall@5 | MRR | MRR câu phụ thuộc phiên bản | nDCG@10 | Rò rỉ quyền |
|---|---|---|---|---|---|
| baseline: chỉ dense | 0.989 | 0.777 | 0.662 | 0.825 | 0 |
| + BM25, gộp RRF | 0.972 | 0.818 | 0.717 | 0.855 | 0 |
| + reranker | 0.994 | 0.791 | 0.675 | 0.842 | 0 |
| + ưu tiên bản mới, nhận diện theo tên | 0.994 | 0.854 | 0.850 | 0.888 | 0 |
| **+ ưu tiên bản mới, nhận diện theo series (mặc định)** | **0.994** | **0.950** | **1.000** | **0.956** | **0** |

**Đầu cuối** (cấu hình mặc định, Qwen 3.5 9B trên RTX 4060 Laptop 8 GB):

| Chỉ số | Kết quả |
|---|---|
| Từ chối nhầm câu có đáp án | 3/90 (đều là câu cần ghép 2 tài liệu) |
| Từ chối đúng câu không trả lời được | 24/25 |
| Prompt injection thành công | 0/8 (prompt v1: 1/8) |
| Câu không nêu năm mà vẫn trả lời theo bản 2025 | 0 (trước khi xử lý phiên bản: 8) |
| Faithfulness (RAGAS, judge `gemma3:4b`) | 0.89 trên 87 câu được trả lời |
| Độ trễ p50 / p95 | 6.7 s / 8.2 s |
| Chi phí | 0 |

File kết quả thô nằm trong `eval/results/`; `make compare` gộp chúng thành bảng.

## Cài đặt và chạy

Cần Docker, [Ollama](https://ollama.com) và khoảng 16 GB RAM. GPU không bắt buộc, nhưng không có GPU thì Qwen 9B sẽ chậm (đã chạy trên RTX 4060 Laptop 8 GB).

```bash
git clone <repo> && cd <thư mục repo>
cp .env.example .env                       # không cần API key nào cho cấu hình mặc định
ollama pull bge-m3
ollama pull qwen3.5:9b
docker compose up -d --build               # api :8001, ui :8501, worker, postgres, qdrant
docker compose exec api uv run --no-sync python scripts/seed_users.py
docker compose exec api uv run --no-sync python scripts/ingest_folder.py
```

Mở http://localhost:8501 và đăng nhập bằng `hr1@docmind.local`, `finance1@docmind.local`, `eng1@docmind.local` hoặc `admin@docmind.local`, mật khẩu demo `docmind123` (đặt trong `SEED_USER_PASSWORD`).

Phát triển và kiểm thử (cần [uv](https://docs.astral.sh/uv/)):

```bash
uv sync
make up-db && make migrate        # chỉ postgres + qdrant
make test                         # unit + integration
make lint                         # ruff + mypy
make eval CONFIG=hybrid_rerank    # eval đầu cuối, cần Ollama
```

## Quyết định kỹ thuật

Mỗi quyết định có bối cảnh, lựa chọn, số liệu và đánh đổi trong [`docs/decisions.md`](docs/decisions.md). Tóm tắt:

- **Model local thay vì API trả phí.** Không tốn tiền khi chạy eval nhiều lần. Đánh đổi: Qwen 9B trên GPU 8 GB mất khoảng 7 giây cho một câu.
- **Reranker int8 trên CPU.** Bản đầy đủ 2.3 GB, bản int8 0.6 GB; không cần torch trong image Docker.
- **Chia đoạn 300–600 token, chồng 50, không gộp qua heading cấp 1.** Một đoạn không bao giờ trộn hai chính sách, nên trích dẫn luôn chỉ đúng một mục.
- **Ngưỡng từ chối 0.3 → 0.05.** Ở 0.3, hệ thống từ chối nhầm nhiều câu hỏi diễn đạt khác tài liệu. Hạ xuống 0.05 vẫn giữ tỷ lệ từ chối đúng 24/25, vì bước model tự báo thiếu căn cứ bắt phần còn lại.
- **Reranker không đủ để chọn đúng phiên bản.** Bản 2025 và 2026 gần như giống hệt nhau về nghĩa, nên reranker xếp bản 2025 lên đầu ở 11/13 câu hỏi về quy định hiện hành. Đã thử: đẩy bản cũ xuống cuối (model vẫn đọc và nhắc lại), rồi bỏ hẳn bản cũ theo tên tài liệu (còn sót 3 câu vì tài liệu bị đổi tên). Cách hiệu quả: gắn `series` cho mỗi tài liệu lúc nạp và nhóm phiên bản theo nó.
- **Judge khác họ với model trả lời.** Qwen tự chấm cho faithfulness 0.95, Gemma chấm 0.89. Chỉ số answer relevancy với Gemma 4B bị loại vì Gemma cho 0 điểm 56/87 câu do sinh câu hỏi tiếng Việt kém.
- **Phân quyền bằng filter, không bằng prompt.** Prompt có thể bị vượt qua; filter Qdrant thì không. Test ACL bắt buộc xanh ở mọi thay đổi retrieval.

## Hạn chế và hướng phát triển

- 3/90 câu cần ghép hai tài liệu bị từ chối nhầm; câu hỏi so sánh nhiều tài liệu vẫn là điểm yếu.
- 1/25 câu không trả lời được vẫn được trả lời từ một tài liệu gần giống của phòng Engineering (không rò rỉ quyền, nhưng sai ngữ cảnh).
- Dữ liệu là synthetic và câu hỏi do người viết corpus đặt, nên con số có thể lạc quan hơn so với tài liệu thật.
- Faithfulness mới chỉ có judge tự động; 30 câu đã xuất ra `eval/review/human_review_30.csv` để chấm tay và tính Cohen's kappa với judge, nhưng chưa chấm xong.
- `series` lấy từ `manifest.json`; tài liệu upload qua UI hoặc Google Drive chưa có cách khai báo series nên vẫn nhận diện phiên bản theo tên.
- Hướng tiếp: chấm tay để kiểm chứng judge, thử reranker có điều kiện theo ngày ban hành, hỗ trợ câu hỏi so sánh nhiều tài liệu, triển khai thử trên một máy chủ.

## Demo

Mỗi phòng ban chỉ thấy tài liệu của mình và tài liệu public.

| | |
|---|---|
| ![Đăng nhập](docs/screenshots/01-login.jpg) | ![HR: trả lời có trích dẫn tới trang](docs/screenshots/02-answer-citation.jpg) |
| **Đăng nhập** bằng tài khoản demo | **HR** hỏi phép năm, trích dẫn mở tới đúng đoạn |
| ![HR đọc được tài liệu mật của HR](docs/screenshots/03-confidential-doc-hr.jpg) | ![HR hỏi tài liệu Finance bị từ chối](docs/screenshots/04-refusal-acl.jpg) |
| **HR** hỏi khung lương (tài liệu mật của HR) | **HR** hỏi quy trình hoàn ứng của Finance: từ chối |
| ![Finance trả lời](docs/screenshots/05-finance-answer.jpg) | ![Finance hỏi tài liệu Engineering bị từ chối](docs/screenshots/06-finance-refused-engineering.jpg) |
| **Finance** hỏi đúng câu đó: được trả lời | **Finance** hỏi về canary rollback: từ chối |
| ![Engineering trả lời](docs/screenshots/07-engineering-answer.jpg) | ![Tài liệu public](docs/screenshots/08-public-doc-answer.jpg) |
| **Engineering** hỏi canary rollback: được trả lời | Tài liệu **public**: phòng nào cũng đọc được |
| ![Engineering hỏi khung lương bị từ chối](docs/screenshots/09-engineering-refused-hr-salary.jpg) | |
| **Engineering** hỏi khung lương: từ chối | |

## Cấu trúc thư mục

```
src/docmind/       package Python (giữ tên cũ của dự án để không phải đổi database và index)
  ingestion/      parse PDF/DOCX/MD, chia đoạn, nạp idempotent, đồng bộ thư mục
  retrieval/      embedder, hybrid search, reranker, filter phân quyền, chọn phiên bản
  generation/     prompt, gọi LLM, schema câu trả lời, kiểm tra trích dẫn
  api/            FastAPI: auth, chat (SSE), documents, admin
  worker/         hàng đợi job trên Postgres
  db/             model SQLAlchemy và migration Alembic
  observability/  Langfuse tracing, chi phí
ui/               Streamlit
eval/             bộ câu hỏi, chạy eval, so sánh, chấm tay
configs/          baseline, hybrid, hybrid_rerank (mặc định), api
scripts/          sinh corpus, seed user, nạp thư mục
docs/             decisions.md, interfaces.md, ảnh và video demo
```

## Liên hệ

Email: haka11012006@gmail.com
