# DocMind handoff (2026-12-21)

All P0 groups (A–E) are implemented and merged on the local branch `integrate/all`
(worktree `D:\Intern Project\Docmind-wt\api`). **`main` has not been updated** and nothing
has been pushed: fast-forward main when you are happy with it:

```
cd "D:\Intern Project\docmind"
git merge --ff-only integrate/all
```

## Status

| Group | Status |
|---|---|
| A. Repo, docker compose, config, data model, CI | done |
| B. Parsers, chunker, embedders, idempotent pipeline, worker (SKIP LOCKED) | done |
| C. Hybrid search + RRF + ACL filter, reranker, cited answers, refusal guard, ACL tests | done |
| D. JWT auth + seed users, `/chat` SSE, `/chat/feedback`, `/documents`, `/admin/*`, Langfuse tracing, Streamlit UI | done |
| E. Eval datasets, retrieval metrics, RAGAS judge, harness, compare, CI gate | code done, **full eval not run yet** |
| F. Deploy (Railway + Qdrant Cloud) | not started (needs accounts) |
| P1 / P2 | not started |

Checks on `integrate/all`: `ruff check`, `ruff format --check`, `mypy src` clean;
`pytest`: 204 passed, 1 skipped (`test_ui_app.py` skips when the `ui` extra is not installed).

## End-to-end smoke (real models, local API)

Sample corpus: 40 files → 195 chunks in `chunks__bge_m3` (`scripts/ingest_folder.py`, 14.6 s).
Logged in as `hr1@docmind.local` (HR):

| Question | Result |
|---|---|
| Giờ làm việc chính thức của công ty là mấy giờ? (HR) | Correct: 8:30–17:30, Mon–Fri, cites *Sổ tay nhân viên*, page 2. 11.5 s (retrieve 2.2 s, rerank 4.4 s, generate 4.9 s) |
| Hạn nộp đề nghị hoàn ứng chi phí là bao lâu? (Finance only) | Refused (`low_retrieval_score`); contexts were HR docs only, no Finance chunk leaked |
| Nhân viên được nghỉ phép năm bao nhiêu ngày? (stream) | SSE tokens + final answer citing *Chính sách nghỉ phép năm 2026*; feedback 👍 accepted |
| `GET /documents` | only HR + public documents |

Not smoke-tested: the Streamlit UI in a browser (only its unit test), and the full eval.

## How to run

Prerequisites: Docker Desktop, `uv`, Ollama on the host with `bge-m3` and `qwen3.5:9b`.
Copy `.env.example` to `.env` and set a long random `JWT_SECRET`.

```
make up-db        # postgres :5433, qdrant :6333
make migrate
make seed         # departments + 6 demo users
uv run python scripts/ingest_folder.py   # index data/sample_corpus
make dev          # api :8001, ui :8501, worker, postgres, qdrant (rebuild images)
```

Without Docker for the app: `uv run uvicorn docmind.api.main:app --port 8001` and
`uv sync --extra ui && uv run streamlit run ui/app.py`.

Demo users (password `docmind123`, or `SEED_USER_PASSWORD`): `hr1`, `hr2`, `finance1`,
`finance2`, `eng1`, `admin` — all `@docmind.local`; admin is in Engineering and gets no ACL bypass.

Eval: `make eval CONFIG=hybrid_rerank` (also `baseline`, `hybrid`), then `make compare`.

## Known issues / next steps

- Run the full eval for `baseline`, `hybrid`, `hybrid_rerank` and record the numbers in the README;
  `guard.min_rerank_score: 0.3` is a guess (TODO E7).
- Latency ≈ 11 s per answer locally; the reranker on CPU (~4 s for 30 candidates) is the
  biggest step after the LLM. Lower `retrieval.fusion_k` or use GPU to speed up.
- The `docmind-api-1` container running on :8001 is an old image; rebuild with `make dev`.
- Department ids in the dev database are high (e.g. HR = 49) because integration tests consume
  sequence values; harmless.
- Default `JWT_SECRET=change-me` is too short for HS256; change it before any demo.
- `/admin/reindex` sends `force=true` so documents are re-embedded after an embedding model
  change; uploads use `force=false` (idempotent by content hash).
- pytest may need `--basetemp=<folder>` on this machine if the default temp folder is not writable.
