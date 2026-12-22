# DocMind

Chatbot hỏi đáp trên tài liệu nội bộ: hybrid search + reranker, trích dẫn tới đúng trang, phân quyền theo phòng ban, có bộ eval tự động chạy trong CI.

> Trạng thái: bản draft đầu tiên chạy end-to-end với model local. Dữ liệu demo là corpus synthetic 40 tài liệu của công ty giả "Phương Nam Tech".

## Demo

Cùng một hệ thống, mỗi phòng ban chỉ thấy tài liệu của mình và tài liệu public. Phân quyền áp bằng filter Qdrant ở tầng retrieval.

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

## Kết quả eval

Đo trên corpus synthetic 40 tài liệu, 60 câu có đáp án và 15 câu không trả lời được (`eval/datasets/`). Bộ câu hỏi còn dễ nên recall gần bão hòa.

Retrieval (`uv run python eval/run_eval.py --config configs/<tên>.yaml --mode retrieval`, không cần LLM):

| Config | recall@5 | recall@10 | MRR | nDCG@10 | ACL leaks | p95 latency |
|---|---|---|---|---|---|---|
| baseline (dense) | 0.992 | 0.992 | 0.900 | 0.912 | 0 | 0.2 s |
| hybrid (dense + BM25, RRF) | 0.975 | 0.975 | 0.932 | 0.932 | 0 | 0.1 s |
| hybrid_rerank | 0.992 | 0.992 | 0.933 | 0.942 | 0 | 3.4 s |

End-to-end `hybrid_rerank` với Qwen 3.5 9B local (RAGAS, judge cũng là Qwen nên có thể hơi lạc quan):

| Faithfulness | Answer relevancy | Từ chối nhầm | Từ chối câu không trả lời được | p95 latency | Cost / câu |
|---|---|---|---|---|---|
| 0.95 | 0.84 | 0% | 15/15 | 9.9 s | 0 |

## Quick start
```bash
cp .env.example .env
ollama pull bge-m3 && ollama pull qwen3.5:9b   # model local, miễn phí
docker compose up --build
curl http://localhost:8001/health      # API
open http://localhost:8501             # Streamlit UI
```
Mặc định mọi model chạy local (Ollama + FastEmbed), không cần API key. Dùng API trả phí: `DOCMIND_CONFIG=configs/api.yaml`.

## Cấu trúc
`src/docmind/{ingestion,retrieval,generation,worker,db,observability,api}`, `ui/`, `eval/`, `configs/`. Chi tiết trong PLAN.md › Cấu trúc thư mục repo.

## Đánh đổi
_(viết cuối dự án, nguồn: docs/decisions.md)_
