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

- ~~Investigate the q013 / q016 over-refusals~~ → **Fixed** (see §6).
- ~~Cross-encoder reranker not wired into `hybrid_search`~~ → **Wired** (see §6).
- ~~Strengthen citation validation beyond substring matching~~ → **Done** (see §6).
- ~~Re-enable grounding judge on a higher-quota provider + baseline-vs-hybrid
  table~~ → **Done** (Groq provider added; retrieval table produced; see §6).
- Remaining: complete one clean full LLM eval run (rate-limit-safe) to lock the
  final headline table; record demo video; build pitch slides.

---

## 6. Session update — 2026-06-20 (corpus, retrieval, security, provider)

### 6.1 Corpus expansion (submission blocker fixed)
- The old CISA RSS URL (`/news-events/ics-advisories/feed`) now returns 404,
  which is why only **9** advisories had been ingested — below the brief's
  mandatory **≥50 real advisories**.
- Rewrote `scripts/download_corpus.py`: switched to the working feed
  (`/cybersecurity-advisories/ics-advisories.xml`) plus day-walk ID enumeration
  with retry/backoff; removed reliance on fallback data.
- Result: **79 real CISA advisories** (Siemens 22, ABB 17, Rockwell 7, Schneider
  5, others). Index rebuilt: **670 → 1,466 chunks**.

### 6.2 Metadata quality fixes (`app/parsers.py`)
- **Dates**: were 79/79 `Unknown` (regex didn't match the current label-on-its-
  own-line layout) → now ISO-normalised, only 2 unknown.
- **Severity**: was a false 74/79 `Critical` (the keyword fallback matched
  "Critical **Infrastructure**") → now **computed from the CVSS v3.1 vector**
  using the official FIRST formula. Distribution: 26 Critical / 37 High /
  16 Medium; a CVSS base score is now present for all 79 advisories.
- The computed CVSS base score is also surfaced in advisory **chunk text**
  (`app/chunking.py`) so "what is the CVSS score?" answers are grounded.

### 6.3 Retrieval improvements
- Cross-encoder reranker wired into `hybrid_search` behind `config.USE_RERANKER`
  (`use_reranker` param for A/B), with a lazily-loaded singleton.
- Metadata filter fix: queries referencing **multiple** source types (e.g.
  "...from both NIST SP 800-82 and CISA advisories") no longer get force-filtered
  to a single `source_type` — this was the root cause of the **q016 over-refusal**.
  The **q013 over-refusal** was resolved by the larger/better index (T0801 now
  retrieved). Regression test added.

### 6.4 Quota-free retrieval evaluation (`scripts/eval_retrieval.py`)
Retrieval-only comparison (no LLM calls), Recall@5 / MRR on 16 answerable Qs:

| Configuration | Recall@5 | MRR |
|---|---:|---:|
| Dense-only (baseline) | 93.8% | 0.896 |
| Hybrid (dense + BM25) | **100%** | **1.000** |
| Hybrid + Reranker | 100% | 1.000 |

### 6.5 Citation validation hardened (`app/answer.py`)
Replaced naive substring matching with an **identifier-aware** validator that
verifies cited advisory IDs, MITRE technique IDs, CVEs, and page numbers against
what was actually retrieved (catches invented identifiers). Context blocks now
carry an explicit citation handle and the prompt forbids "[Document N]" style
citations. `tests/test_citations.py` extended (12 tests pass overall).

### 6.6 Security red-team (`scripts/redteam_injection.py`)
Headless, local-only indirect-prompt-injection test: a poisoned advisory is
injected into the retrieval context and the scanner detects + excludes it
(poison blocked = True). Writes `docs/redteam_results.md`;
`docs/security_reflection.md` updated with an implemented-mitigations table and
consequences.

### 6.7 Multi-provider LLM + resilience
- Added a provider switch (`config.LLM_PROVIDER` = `gemini` | `groq`) with a
  provider-agnostic `generate_text()`; `groq` added to `requirements.txt`;
  `.env.example` documents both. Groq's free tier allows running the **full** eval
  (answer + groundedness judge) without Gemini's ~20/day cap.
- Added exponential backoff on rate-limit (429 / TPM) errors in `generate_text`.

### 6.8 Full LLM evaluation (Groq, `llama-3.3-70b-versatile`)
- **First clean run** (grounding judge ON): Retrieval **100%**, Refusal **100%**,
  Citation Precision **90%**, Groundedness **95%**, avg latency ~18s.
- That run surfaced 3 genuine issues — q009 (CVSS score not in chunk text),
  q013 & q014 (model citing "[Document N]"). **All three were fixed and verified
  individually** (valid citations + grounded=True after the fix).
- A subsequent full re-run hit Groq's free-tier **tokens-per-minute** limit and
  produced an artifactual 25% (errored generations are honestly scored as
  failures); backoff was added. **A single clean full re-run is still pending** to
  lock the post-fix headline numbers — the per-query verification already
  confirms the fixes work.

> Integrity note: as before, we do not report inflated numbers. The 25% run is a
> rate-limit artifact and was intentionally **not** committed; the table above
> reflects the last clean run plus per-query confirmation of the fixes.
