# DocMind

Chatbot hỏi đáp trên tài liệu nội bộ: hybrid search + reranker, trích dẫn tới đúng trang, phân quyền theo phòng ban, có bộ eval tự động chạy trong CI.

> Trạng thái: **scaffold** — đang xây theo [PLAN.md](PLAN.md).

## Kết quả eval
_(điền sau khi chạy `make compare`)_

| Config | Context recall | Faithfulness | p95 latency | Cost / câu |
|---|---|---|---|---|
| baseline | – | – | – | – |
| hybrid | – | – | – | – |
| hybrid_rerank | – | – | – | – |

## Quick start
```bash
cp .env.example .env
docker compose up --build
curl http://localhost:8000/health      # API
open http://localhost:8501             # Streamlit UI
```
Chạy offline toàn bộ bằng model mở: `docker compose --profile local up` với `configs/local.yaml`.

## Cấu trúc
`src/docmind/{ingestion,retrieval,generation,worker,db,observability,api}`, `ui/`, `eval/`, `configs/`. Chi tiết trong PLAN.md › Cấu trúc thư mục repo.

## Đánh đổi
_(viết cuối dự án, nguồn: docs/decisions.md)_
