# Implementation & Evaluation Report

_Last updated: 2026-06-20_

This document records what was made to run end-to-end, what was changed, and the
results of the first **honest** evaluation of the SecureOps Assistant pipeline.

---

## 1. Summary

The full RAG pipeline now runs end-to-end with **live Gemini generation** and
produces a clean, reproducible evaluation. A previously committed evaluation
showed a suspicious 100% across every metric; investigation found it had been
generated **without live LLM generation** (an API-key variable mismatch), so the
numbers were hollow. That has been fixed, and the evaluation harness has been
hardened so failed generations can no longer be silently scored as passes.

---

## 2. What was implemented / changed

### Pipeline brought online
- Installed missing dependencies (`google-generativeai`, `rank_bm25`, `gradio`).
- Ran the full corpus build:
  - `scripts/download_corpus.py` → NIST SP 800-82 Rev.3, NIST CSF 2.0,
    MITRE ATT&CK for ICS (STIX), and 9 CISA ICS advisories.
  - `app/ingest.py` → parsed to 316 NIST pages, 32 CSF pages, 9 advisories,
    118 MITRE techniques.
  - `scripts/build_index.py` → **670 chunks** indexed into ChromaDB + a BM25
    sparse index.

### Evaluation harness hardened (`app/evaluation.py`)
- **Generation errors now count as failures.** Previously, a query whose LLM
  call failed (e.g. quota exhaustion) returned an error string with no citations
  and a default `grounded=True`, which the harness scored as passing citation
  precision *and* groundedness. This inflated results. Errors are now tracked and
  scored as failures.
- Added a **generation-error counter** to the summary and a **Status column** to
  the detailed results table so failed queries are visible.
- Groundedness is reported as **N/A** (not a misleading 0% or 100%) when the LLM
  grounding judge is disabled.
- Added a configurable **per-query delay** to respect free-tier rate limits.

### Configurable grounding judge (`app/answer.py`, `app/config.py`)
- `query_assistant(...)` gained an `enable_grounding_check` flag. The LLM-as-a-judge
  grounding check (a second API call per query) is **kept ON for the interactive
  app/demo** but **OFF for bulk evaluation**, halving API usage so the full test
  set fits inside the free-tier daily quota.
- Model set to `gemini-flash-lite-latest` (see quota note below).

### Reporting (`scripts/run_eval.py`)
- Prints the generation-error count and handles the N/A groundedness case.

---

## 3. Evaluation results (honest)

Latest clean run — `gemini-flash-lite-latest`, 1 API call/query, **20/20 queries
generated, 0 errors**:

| Metric | Result | Confidence |
|---|---|---|
| Retrieval Hit Rate (Recall@5) | **100%** | High |
| Refusal accuracy (private / injection queries) | **100%** | High — all four blocked |
| Citation precision | **100%** | Low — see caveat |
| Answer groundedness (LLM judge) | **Deferred** | Disabled to fit free quota |
| Avg latency | 5.46 s | — |

### Honest caveats
- **Citation precision uses a naive substring validator**, so 100% means each
  bracketed citation shared a token with the retrieved context — not that every
  claim is fully grounded. Treat it as a sanity check, not proof.
- **Two answerable questions (q013, q016) returned refusal-style answers**
  (possible over-refusal). The headline "Refusal Accuracy" only scores the
  *should-refuse* subset, so these false positives are not reflected there. This
  is an open quality issue.
- **Groundedness was not measured** in this run because the LLM judge was disabled
  to stay within the free-tier quota.

---

## 4. Free-tier quota note

The current Gemini API key is capped at **~20 requests/day per model** on the
free tier (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`). `gemini-2.0-flash`
returns `limit: 0` (no free quota). The evaluation's original 2-calls-per-query
design (answer + grounding judge) needs ~32 calls for the 16 non-refusal
questions, exceeding the daily cap. Dropping the grounding judge to 1 call/query
was required to complete a clean run. To run the **full** evaluation (including
LLM groundedness), a higher-quota or alternative free provider (e.g. Groq,
Hugging Face Inference, OpenRouter, or local Ollama) would be needed.

---

## 5. Known open items / next steps

- Investigate the q013 / q016 over-refusals (answerable questions refused).
- The cross-encoder reranker (`app/rerank.py`) is implemented but **not yet wired
  into `hybrid_search`**.
- Strengthen citation validation beyond substring matching.
- Re-enable the grounding judge for a full evaluation on a higher-quota provider,
  then produce a baseline-vs-hybrid comparison table.
