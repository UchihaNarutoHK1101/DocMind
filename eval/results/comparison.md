| config | mode | n | recall@5 | recall@10 | MRR | nDCG@10 | ACL leaks | p50 ms | p95 ms | USD/q |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | retrieval | 60 | **0.992** | **0.992** | 0.900 | 0.912 | **0** | 134 | 204 | **0.0000** |
| hybrid | retrieval | 60 | 0.975 | 0.975 | 0.932 | 0.932 | **0** | **67** | **122** | **0.0000** |
| hybrid_rerank | retrieval | 60 | **0.992** | **0.992** | **0.933** | **0.942** | **0** | 2249 | 3363 | **0.0000** |

- baseline: commit e809caf, judge –
- hybrid: commit e809caf, judge –
- hybrid_rerank: commit e809caf, judge –
