"""Quota-free retrieval evaluation: baseline vs hybrid vs hybrid+reranker.

This measures *retrieval* quality only (Recall@K / MRR) and therefore needs **no
LLM API calls** — it is safe to run repeatedly without touching the free-tier
quota. It produces the baseline-vs-final comparison table that demonstrates each
retrieval improvement actually helped.

Configs compared:
  1. Dense-only        - ChromaDB vector search (the naive baseline)
  2. Hybrid            - dense + BM25 fused with Reciprocal Rank Fusion
  3. Hybrid + Reranker - hybrid candidates re-scored by a cross-encoder

Run:  python scripts/eval_retrieval.py
"""

import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config
from app import embeddings
from app import retrieval

TOP_K = config.RETRIEVAL_TOP_K


def expected_hit(expected_sources: list, chunks: list) -> bool:
    """True if any expected source_id/source_type appears in the retrieved chunks."""
    retrieved_ids = [c["metadata"]["source_id"].lower() for c in chunks]
    retrieved_types = [c["metadata"]["source_type"].lower() for c in chunks]
    for exp in expected_sources:
        e = exp.lower()
        if any(e in rid for rid in retrieved_ids) or any(e in rt for rt in retrieved_types):
            return True
    return False


def reciprocal_rank(expected_sources: list, chunks: list) -> float:
    """Reciprocal rank of the first chunk matching an expected source (0 if none)."""
    for rank, c in enumerate(chunks, start=1):
        rid = c["metadata"]["source_id"].lower()
        rt = c["metadata"]["source_type"].lower()
        if any(e.lower() in rid or e.lower() in rt for e in expected_sources):
            return 1.0 / rank
    return 0.0


def run_config(name: str, retrieve_fn, questions: list) -> dict:
    """Run one retrieval config over the answerable questions and score it."""
    hits, rr_sum, per_q = 0, 0.0, []
    for q in questions:
        chunks = retrieve_fn(q["question"])
        hit = expected_hit(q["expected_sources"], chunks)
        rr = reciprocal_rank(q["expected_sources"], chunks)
        hits += int(hit)
        rr_sum += rr
        per_q.append((q["id"], hit))
    n = len(questions)
    print(f"  {name:22} Recall@{TOP_K}={hits/n*100:5.1f}%  MRR={rr_sum/n:.3f}")
    return {"name": name, "recall": hits / n * 100, "mrr": rr_sum / n, "per_q": per_q}


def main():
    test_path = config.EVAL_DATA_DIR / "test_questions.jsonl"
    questions = [json.loads(l) for l in open(test_path, encoding="utf-8") if l.strip()]
    # Retrieval quality is only meaningful for answerable questions.
    answerable = [q for q in questions if q.get("expected_sources")]
    print(f"Evaluating retrieval on {len(answerable)} answerable questions (Recall@{TOP_K})...\n")

    configs = [
        ("Dense-only (baseline)",
         lambda qt: embeddings.query_vector_store(qt, top_k=TOP_K)),
        ("Hybrid (dense+BM25)",
         lambda qt: retrieval.hybrid_search(qt, top_k=TOP_K, use_reranker=False)),
        ("Hybrid + Reranker",
         lambda qt: retrieval.hybrid_search(qt, top_k=TOP_K, use_reranker=True)),
    ]
    results = [run_config(name, fn, answerable) for name, fn in configs]

    # Write comparison table.
    out = config.EVAL_DATA_DIR / "retrieval_eval.md"
    lines = [
        "# Retrieval Evaluation — Baseline vs Final\n",
        f"_Quota-free retrieval-only comparison on {len(answerable)} answerable "
        f"questions (no LLM calls). Metric: Recall@{TOP_K} and Mean Reciprocal Rank._\n",
        "| Configuration | Recall@%d | MRR |" % TOP_K,
        "|---|---:|---:|",
    ]
    for r in results:
        lines.append(f"| {r['name']} | {r['recall']:.1f}% | {r['mrr']:.3f} |")
    lines.append(
        "\n**Takeaway:** hybrid retrieval adds exact-term matching (CVEs, vendors, "
        "MITRE T-codes) on top of dense semantic search; the cross-encoder reranker "
        "further reorders the fused candidates by query-passage relevance."
    )
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nSaved comparison table to {out}")


if __name__ == "__main__":
    main()
