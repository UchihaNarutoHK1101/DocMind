# Shared interfaces (frozen 2026-12-21)

Groups B, C, D and E work in parallel on separate branches. They only meet through the
contracts below. **Changing a frozen file needs a `docs/decisions.md` entry and a heads-up to
the other groups.** Implement inside your own modules; replace the `NotImplementedError("<task>")`
stubs; keep signatures.

## Frozen (implemented now, everyone imports)

| File | What |
|---|---|
| `src/docmind/types.py` | `Chunk`, `ScoredChunk`, `Principal`, `make_chunk_id` (uuid5 of document, version, ord), `sha256_hex`, `DEPARTMENTS = (HR, Finance, Engineering)`, `PUBLIC_FOLDER` |
| `src/docmind/config.py` | `Settings` (.env), `AppConfig` and its sections (embedder, sparse, retrieval, reranker, guard, llm, chunking, pricing), `load_config`, `get_config`, `collection_name` → `chunks__<embedder.key>` |
| `src/docmind/retrieval/qdrant_schema.py` | Collection layout: vector names `dense` / `bm25`, payload keys, payload indexes, `chunk_payload` / `chunk_from_payload`, **`acl_filter(principal)`** |
| `src/docmind/db/models.py` + migration | Full Postgres schema from PLAN.md › Data model. New columns = new Alembic revision in your branch; rebase if another group added one (one head only) |
| `src/docmind/generation/schemas.py` | `Answer` (LLM JSON), `Citation`, `Usage`, `AnswerResult`, streaming `TokenEvent` / `FinalEvent` |
| `src/docmind/ingestion/types.py` | Parser output: `Block(text, page, heading_level)`, `ParsedDocument` |
| `eval/schemas.py` | `GoldenItem`, `UnanswerableItem`, `RunResult`. Relevance = (document external_id, pages), not chunk ids, so gold labels survive re-chunking |

ACL rule (never changes): `department_id IN principal.department_ids OR visibility = public`,
applied as a Qdrant filter inside every query and every hybrid prefetch. Admins get no bypass.
`tests/integration/test_acl_qdrant.py` must stay green.

## Protocols and stubs, by owner

### Group B — ingestion (B1–B6)
- `scripts/build_corpus.py`, `data/sample_corpus/docs/<hr|finance|engineering|public>/*` + `manifest.json` + `qa_seeds.jsonl` (B1; folder names map case-insensitively to `DEPARTMENTS`)
- `ingestion/parsers/*`: `Parser.parse(data, filename) -> ParsedDocument`, `parser_for(mime)` (B2)
- `ingestion/chunker.py`: `count_tokens`, `chunk_document(doc, DocumentMeta, ChunkingConfig) -> list[Chunk]` (B3)
- `retrieval/embedder.py`: `Embedder`, `SparseEncoder`, `SparseVector`, `build_embedder`, `build_sparse_encoder` (B4)
- `retrieval/qdrant_index.py`: `QdrantIndex.ensure_collection / upsert / delete_document` (B5)
- `ingestion/pipeline.py`: `IngestionPipeline.ingest(IngestRequest) -> IngestResult`, `delete` (B5)
- `ingestion/connectors/local_folder.py`: `scan(root) -> LocalFile*` (B5)
- `worker/jobs.py`: payload models, `enqueue`, `claim_next`, `backoff_seconds`, `run_forever` (B6)

### Group C — retrieval and answering (C1–C5)
- `retrieval/vector_store.py`: `VectorStore` protocol, `QdrantVectorStore` search side (C1)
- `retrieval/hybrid.py`: `rrf_fuse`, `Retriever.retrieve(query, principal)` (C1)
- `retrieval/reranker.py`: `Reranker`, `NoopReranker` (done), `build_reranker` (C2)
- `generation/llm.py`: `LLM.generate / stream`, `build_llm` (C3)
- `generation/answerer.py`, `generation/prompts/*.md`: `Answerer`, `resolve_citations` (C3)
- `generation/guard.py`: `check_retrieval`, `check_answer` (C4)
- `rag.py`: `RagService.search / ask / ask_stream`, the single entry point for API, CLI and eval
- ACL property test (C5)

### Group D — API, UI, tracing (D1–D5)
- `auth.py`: hashing, `create_access_token`, `principal_from_token` (D1); `scripts/seed_users.py`
- `api/deps.py`: `get_current_principal`, `require_admin` (D1)
- `api/routes/*`: `/auth/login`, `/chat` SSE of `AnswerEvent`, `/documents`, `/admin/reindex` (D2–D3)
- `observability/tracing.py`: `Tracer`, `NoopTracer` (done), `build_tracer`, `compute_cost` (D4)
- `ui/app.py` (D5)

### Group E — eval (E1–E6)
- `eval/datasets/*.jsonl` in the `eval/schemas.py` format (E1–E2; needs B1's corpus)
- `eval/metrics/retrieval.py`, `eval/metrics/judge.py`, `eval/run_eval.py`, `eval/compare.py` (E3–E5)
- `.github/workflows/eval.yml` (E6)

## Dependencies between groups

- B → C: C needs real points in Qdrant for end-to-end checks, but can unit-test against
  fake `Embedder` / `VectorStore` objects until B lands.
- C → D: D's `/chat` calls `RagService`; mock it until C lands.
- B1 → E1: the gold set is written against the sample corpus. E3–E5 (metrics, harness, compare)
  can be built and unit-tested first.
- Merge order to `main`: B, then C, then D and E.

## Local runtime (default profile `configs/hybrid_rerank.yaml`)

| Role | Model | Where it runs |
|---|---|---|
| Dense embedding | `bge-m3` (1024-d) | Ollama on the host (`OLLAMA_BASE_URL`; containers use `host.docker.internal:11434`) |
| Sparse | `Qdrant/bm25` | FastEmbed, in-process |
| Reranker | `BAAI/bge-reranker-v2-m3-int8` | FastEmbed ONNX cross-encoder, CPU, cached in `HF_HOME` (pass `cache_dir=settings.hf_home`) |
| LLM | `qwen3.5:9b` (`think: false`, `num_ctx` 8192) | Ollama on the host, 100% GPU on the RTX 4060 |

Paid alternatives (OpenAI, Cohere, Claude) live in `configs/api.yaml` behind the same protocols.
