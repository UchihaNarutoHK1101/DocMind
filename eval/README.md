# eval

| File | What |
|---|---|
| `datasets/golden_vi.jsonl` | 60 questions with reference answers: 25 lookup, 15 synthesis (two sections), 10 numeric, 10 paraphrase |
| `datasets/unanswerable.jsonl` | 15 questions: 10 not in the corpus, 5 answered only in another department's documents |
| `datasets/ci_ids.txt` | 20-question stratified subset for CI (8 lookup, 5 synthesis, 4 numeric, 3 paraphrase) |
| `build_datasets.py` | builds both datasets from `data/sample_corpus/qa_seeds.jsonl`; `--check` fails if stale |
| `metrics/retrieval.py` | recall@5, recall@10, MRR, nDCG@10 |
| `metrics/judge.py` | RAGAS faithfulness, answer relevancy, context recall / precision with a local judge |
| `run_eval.py` | runs one config, writes `results/<config>__<timestamp>.json` |
| `compare.py` | Markdown table + PNG of several runs; regression gate against a baseline |

## How the datasets were made

1. `scripts/build_corpus.py` generates the 40 documents and one seed question per section
   (`qa_seeds.jsonl`: question, answer, page, and an evidence span copied from the document).
2. `build_datasets.py` holds the hand-reviewed choices: which seeds are lookup / numeric
   questions, paraphrase questions reworded by hand with other vocabulary than the document,
   15 synthesis questions written by hand over two sections (sometimes two documents) of one
   department, and the unanswerable set.
3. Every gold reference was checked to match exactly one indexed chunk, and every
   "not in corpus" topic was checked to appear in no indexed chunk.

The asking user's department is the document's department; for public documents it rotates
over HR, Finance and Engineering.

## Relevance

A retrieved chunk is relevant when it is from the referenced document, its page range overlaps
a referenced page, and it contains the reference `quote` (the seed's evidence span, compared
after lower-casing and collapsing whitespace and table pipes). DOCX and Markdown have no pages,
so the quote is what keeps relevance at section level. Gold labels survive re-chunking as long
as a chunk does not cut through a quote.

## Running

```bash
uv run python scripts/ingest_folder.py --config configs/hybrid_rerank.yaml   # index once per embedder
uv run python eval/run_eval.py --config configs/hybrid_rerank.yaml --mode retrieval
uv run python eval/run_eval.py --config configs/hybrid_rerank.yaml --ragas       # answers + judge
uv run python eval/compare.py                                                   # comparison.md/.png
```

The judge defaults to `qwen3.5:9b` on Ollama (`--judge-model`), which is also the generator in
the local profile. PLAN.md wants a different judge model; until a second model is pulled, read
faithfulness as "self-judged". `context_recall_gold` (share of gold references present in the
contexts given to the LLM) is computed without a judge; RAGAS `context_recall` often fails to
parse with a 9B judge and then counts fewer items (`context_recall_n` in the summary).

CI (`.github/workflows/eval.yml`) runs the CI subset in retrieval mode and compares it with
`results/ci_baseline.json` (copy a local run of the same command there to set the baseline).
