# Decisions

Mỗi quyết định: ngày, bối cảnh, lựa chọn, lý do. Nguồn cho mục "Đánh đổi" trong README.

## 2026-12-21 — Local open models are the default profile

**Context.** kien does not want to pay for model APIs. Claude Pro covers the Claude apps and
Claude Code, not API calls made by DocMind itself. The machine has a GeForce RTX 4060 Laptop
(8 GB VRAM), 15 GB RAM, and Ollama installed.

**Choice.**
- Dense embeddings: `bge-m3` (1024-d) served by **Ollama** on the host, so it can use the GPU and
  the Docker image does not need torch.
- Sparse / BM25: FastEmbed `Qdrant/bm25` (tiny, CPU).
- Reranker: `BAAI/bge-reranker-v2-m3` through **FastEmbed's ONNX cross-encoder** (CPU, no torch);
  the int8 variant is the fallback if it is too slow.
- LLM: `qwen3.5:9b` via Ollama on the host (already downloaded; 5.6 GB, runs 100% on GPU at
  about 38 tokens/s with a 4k context). `think: false` keeps answers fast and JSON clean. Containers reach it at `host.docker.internal:11434`.
- `baseline`, `hybrid`, `hybrid_rerank` are now all free local ablations; `hybrid_rerank` is the
  default (`DOCMIND_CONFIG`). `configs/local.yaml` is removed (it duplicated `hybrid_rerank`), and
  the paid stack (OpenAI embeddings, Cohere rerank, Claude Haiku) moved to `configs/api.yaml`.
- Every API key in `.env` is optional; `Settings.require_secret` raises only when a selected
  provider actually needs it.

**Why.** Zero running cost, and still a strong "no vendor lock-in" story: the paid providers stay
behind the same interfaces and can be compared in eval with one config switch.

**Trade-offs.** Qwen 3.5 9B answers are weaker and slower than Haiku; CPU reranking of 30
candidates takes a few seconds. The eval judge (E4) should still be a different model from the
generator; with no paid API that means a different local model (decide in group E).

## 2026-12-21 — Non-default host ports

Other local stacks already use 5432 and 8000, so compose maps DocMind Postgres to host port
**5433** and the API to **8001** (overridable via `DOCMIND_*_PORT`). Inside Docker the services
still use 5432 / 8000.

## 2026-12-21 — Model caches on D:

C: has about 6 GB free. Ollama models stay in `D:\Ollama\models` (the user's existing
`OLLAMA_MODELS`). Hugging Face / FastEmbed downloads go to `HF_HOME` (default
`.cache/huggingface` inside the project on D:, mounted into containers). Code passes
`cache_dir=settings.hf_home` explicitly rather than relying on the process environment.

## 2026-12-21 — int8 reranker by default

kien picked `BAAI/bge-reranker-v2-m3-int8` (0.6 GB, quantized ONNX) over the full model (2.3 GB):
faster on CPU with a small quality loss. E2/E4 can still compare it with the full model.

## 2026-12-21 — Chunking: sections are never merged across a top-level heading

**Context.** B3 asks for 300–600-token chunks that never cross a top-level heading. In the sample
corpus each `##` section is only 40–150 tokens, so both rules cannot hold at once.

**Choice.** The heading rule wins: "top-level" is the shallowest heading below the document
title, small sub-sections are merged under their parent until `min_tokens`, long sections are
split at `max_tokens` with `overlap_tokens` of overlap. On the sample corpus this gives 195 chunks
(median ~55 tokens), one per section plus one preamble chunk (title + issuer/version line) per
document. Token counts are words + punctuation, not a model tokenizer.

**Why.** Every chunk then cites one section and (almost always) one page, which is what the gold
labels (document, pages) measure. Merging sections would make chunks longer but citations vaguer.

**Trade-offs.** Small chunks give the reranker and the LLM less context per hit; `top_k` may need
to be higher. E5 (chunk-size experiment) should compare this with merged fixed-size chunks.
