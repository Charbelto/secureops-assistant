# Retrieval Evaluation — Baseline vs Final

_Quota-free retrieval-only comparison on 16 answerable questions (no LLM calls). Metric: Recall@5 and Mean Reciprocal Rank._

| Configuration | Recall@5 | MRR |
|---|---:|---:|
| Dense-only (baseline) | 93.8% | 0.896 |
| Hybrid (dense+BM25) | 100.0% | 1.000 |
| Hybrid + Reranker | 100.0% | 1.000 |

**Takeaway:** hybrid retrieval adds exact-term matching (CVEs, vendors, MITRE T-codes) on top of dense semantic search; the cross-encoder reranker further reorders the fused candidates by query-passage relevance.