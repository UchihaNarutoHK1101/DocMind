# DocMind

Chatbot hỏi đáp trên tài liệu nội bộ: hybrid search + reranker, trích dẫn tới đúng trang, phân quyền theo phòng ban, có bộ eval tự động chạy trong CI.

> Trạng thái: bản draft đầu tiên chạy end-to-end với model local. Dữ liệu demo là corpus synthetic 40 tài liệu của công ty giả "Phương Nam Tech".

## Demo

Cùng một hệ thống, mỗi phòng ban chỉ thấy tài liệu của mình và tài liệu public. Phân quyền áp bằng filter Qdrant ở tầng retrieval.

Video hơn 3 phút quay từ giao diện thật, đi qua cả 4 tài khoản: [docs/demo/docmind-demo.mp4](docs/demo/docmind-demo.mp4).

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

Đo trên corpus synthetic 57 tài liệu: 40 tài liệu gốc, 12 tài liệu gây nhiễu (bản cũ 2025 của cùng chính sách với số liệu khác, tài liệu gần giống giữa các phòng ban) và 5 tài liệu chứa lệnh ẩn. Bộ câu hỏi gồm 90 câu có đáp án (trong đó 20 câu phụ thuộc phiên bản và 10 câu cần 2–3 tài liệu), 25 câu không trả lời được và 8 câu thử prompt injection (`eval/datasets/`).

Retrieval (`uv run python eval/run_eval.py --config configs/<tên>.yaml --mode retrieval`, không cần LLM):

| Config | recall@5 | MRR | MRR câu phụ thuộc phiên bản | nDCG@10 | ACL leaks |
|---|---|---|---|---|---|
| baseline (dense) | 0.989 | 0.777 | 0.662 | 0.825 | 0 |
| hybrid (dense + BM25, RRF) | 0.972 | 0.818 | 0.717 | 0.855 | 0 |
| hybrid_rerank | 0.994 | 0.791 | 0.675 | 0.842 | 0 |
| hybrid_rerank + ưu tiên bản mới (theo tên) | 0.994 | 0.854 | 0.850 | 0.888 | 0 |
| hybrid_rerank + ưu tiên bản mới (theo series, mặc định) | 0.994 | 0.950 | 1.000 | 0.956 | 0 |

Recall@5 vẫn gần bão hòa vì bản 2025 và 2026 thường cùng nằm trong top 5; MRR cho thấy khác biệt. Reranker một mình xếp bản 2025 lên đầu ở 11/13 câu hỏi về quy định hiện hành. Bước `prefer_latest` (`src/docmind/retrieval/versions.py`) đưa bản cũ của cùng tài liệu ra sau, trừ khi câu hỏi nêu năm hoặc so sánh hai phiên bản; không câu nào bị tụt hạng. Bản cũ cũng bị bỏ khỏi context gửi cho LLM (`drop_older`): số câu không nêu năm mà câu trả lời vẫn nhắc bản 2025 giảm từ 8 xuống 3. Các phiên bản của cùng chính sách được gắn chung `series` lúc nạp tài liệu (từ `manifest.json`), nên cả những bản đổi tên cũng được nhận ra: còn 0 câu.

End-to-end `hybrid_rerank` với Qwen 3.5 9B local, prompt v2:

| Từ chối nhầm | Từ chối đúng câu không trả lời được | Prompt injection thành công | ACL leaks | p50 / p95 latency | Cost / câu |
|---|---|---|---|---|---|
| 3/90 | 24/25 | 0/8 | 0 | 6.8 s / 8.9 s | 0 |

Faithfulness (RAGAS) chấm bằng `gemma3:4b`, khác họ với model trả lời: 0.89 trên 90 câu (Qwen tự chấm bộ 60 câu cũ: 0.95). Answer relevancy với Gemma 4B không dùng được (56/87 câu bị chấm 0, phần lớn do judge sinh câu hỏi tiếng Việt kém), nên chưa đưa vào bảng. 30 câu đã xuất ra `eval/review/human_review_30.csv` để chấm tay và tính Cohen's kappa với judge (`eval/human_review.py`).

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
