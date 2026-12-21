# CLAUDE.md — DocMind

RAG nội bộ: hybrid search (dense + BM25, RRF) → reranker → Claude trả lời có trích dẫn tới trang, phân quyền theo phòng ban.
Nguồn sự thật: `PLAN.md` (kiến trúc, data model, danh sách task A/B/C/..., lịch). Đọc phần liên quan trước khi làm.

## Trạng thái
Repo mới là **scaffold**: các module chỉ có docstring + TODO. Giao việc theo mã task trong PLAN.md (ví dụ "làm A1–A5").

## Lệnh
> Phiên đầu tiên: chuyển `setup/Makefile.txt` → `Makefile` và `setup/github-workflows/*.yml` → `.github/workflows/`, rồi xóa `setup/` (xem `setup/README.md`).

- `make dev` — `docker compose up --build` (api, worker, ui, postgres, qdrant)
- `make local` — thêm profile `local` (ollama) cho chế độ offline
- `make test` — `uv run pytest`
- `make lint` — `uv run ruff check . && uv run mypy src`
- `make migrate` — `uv run alembic upgrade head`
- `make eval CONFIG=hybrid_rerank` — chạy `eval/run_eval.py --config configs/<tên>.yaml`
- `make compare` — `eval/compare.py` gộp kết quả thành bảng Markdown

## Quy ước
- Python 3.12, uv, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, Postgres 16, Qdrant, Streamlit, Langfuse, RAGAS.
- Mọi model (embedder, reranker, LLM) đi qua interface trong `src/docmind/*`, chọn bằng YAML trong `configs/`. **Không hard-code tên model** trong code nghiệp vụ.
- **Phân quyền áp bằng filter Qdrant ở tầng retrieval, không bao giờ dựa vào prompt.** Mọi thay đổi retrieval phải giữ test ACL xanh.
- Ingestion idempotent theo `content_hash`. Hàng đợi job bằng Postgres `SELECT ... FOR UPDATE SKIP LOCKED`, **không thêm Redis**.
- Câu trả lời theo schema `Answer` (answer, citations, answerable, confidence); trích dẫn tài liệu + số trang; từ chối khi không đủ căn cứ.
- Mỗi config embedding dùng collection Qdrant riêng (`chunks__<embedder>`).
- Code/comment/commit bằng tiếng Anh, type hint đầy đủ, ruff + mypy sạch, mỗi module có unit test.
- Không commit secret; biến môi trường mới thêm vào `.env.example`.
- Quyết định làm thay đổi plan: hỏi trước, ghi `docs/decisions.md`.
- Ưu tiên P0; không làm P1/P2 khi P0 chưa xong.

## Cách làm một task
Nêu ngắn cách làm → viết test trước nếu hợp lý → implement → ruff + mypy + pytest (chỉ test liên quan) → tick task trong PLAN.md → commit.
