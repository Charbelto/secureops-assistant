# Plan — Reproducible End‑to‑End Notebook

**File to produce:** `notebooks/SecureOps_Assistant.ipynb`
**Goal (from the brief, §7):** a *public, reproducible Colab notebook that builds the corpus and runs the
assistant end‑to‑end — a judge must be able to run it.* The full system already exists as Python modules
under `app/` and `scripts/`; this task surfaces that working system **inside the notebook** with visible,
rendered outputs.

---

## 1. Current state

* **`app/` + `scripts/` are complete and working** — ingestion, source‑aware chunking, hybrid
  (dense + BM25 + RRF) retrieval with a cross‑encoder reranker, metadata filtering, grounded answer
  generation with citation validation + an LLM‑as‑judge grounding check, guardrails (direct/indirect prompt
  injection + honest private‑data refusal), evaluation, and a Gradio UI.
* **Committed corpus is reproducible offline.** `.gitignore` force‑includes the parsed JSON
  (`data/processed/{nist_sp_800_82,nist_csf,cisa_advisories,mitre_attack_ics}.json` = 316 NIST pages, 32 CSF
  pages, 77 CISA advisories, 97 MITRE techniques). The Chroma DB + BM25 pickle are *not* committed and are
  rebuilt from that JSON in ~1–2 min.
* **The notebook is the weak link.** Today it is a thin wrapper that just `!python scripts/...` — no inline
  evidence of retrieval, no rendered cited answers, no visible guardrail or evaluation. Judges grade
  *Technical quality*, *Responsible & Secure AI* and *Communication*; a notebook that *shows* the system
  working is worth far more than one that shells out to scripts.

## 2. Design decisions

1. **Import the real `app/` package; do not duplicate pipeline logic.** The notebook becomes a narrated
   driver over the production code, so there is zero notebook‑vs‑script drift and it proves the team
   understands its own system (Engineering Judgement / Q&A). The only new code is thin *presentation*
   helpers (render an answer as Markdown, retrieval results as a DataFrame) and an *idempotent* index‑build
   wrapper.
2. **Build offline from committed JSON by default.** The default path rebuilds the index from the committed
   processed JSON — fast and not dependent on cisa.gov being reachable. A clearly‑marked **optional** cell
   re‑downloads + re‑ingests from source for full from‑scratch reproducibility.
3. **Render every stage inline.** Cited answers as rendered Markdown; retrieved evidence + metadata as
   DataFrames; guardrail before/after; evaluation as a table. This maps 1:1 to the pitch arc.
4. **Restart‑safe & free‑tier‑aware.** Index build is idempotent (skips if already built, `force=True` to
   rebuild). Guardrail demos use deterministic, zero‑API‑cost paths. The full evaluation (≈20 LLM calls) is
   gated behind a `RUN_FULL_EVAL` flag and otherwise renders the committed results.
5. **Groq default, Gemini optional.** Provider + key are set via `getpass`/Colab Secrets **before** any
   `from app import …` (because `app.config`/`app.answer` read the provider at import time).

## 3. Notebook outline (cells)

0. **Title + overview + ASCII architecture diagram** (maps to pitch slide 3).
1. **Setup** — (a) `pip install` slim deps incl. `groq`, `openpyxl`; (b) clone repo + `cd` if `app/` absent;
   (c) select provider + enter key with `getpass` (Colab Secrets aware), set `os.environ` *first*.
2. **Build the knowledge base** — (a) corpus source table (markdown); (b) **optional** full
   re‑download/re‑ingest (`scripts/download_corpus.py` + `app/ingest.py`); (c) load processed JSON → show
   per‑source counts as a DataFrame; (d) idempotent `build_indexes()` → Chroma + BM25, show chunk counts.
3. **Retrieval engine** — run `retrieval.hybrid_search` on a sample query → top‑k as a DataFrame
   (source, section/page, RRF/rerank score, preview); then a **metadata‑filtered** Siemens‑advisory example.
4. **Grounded answers — the 5 required questions** — a `render_answer()` helper (Markdown answer + sources
   table + status/grounding badge + any flagged chunks / invalid citations), then:
   Q1 NIST remote access · Q2 Siemens advisories · Q3 IT vs OT priorities · Q4 MITRE control‑logic · Q5
   company firewall → **honest refusal**.
5. **Security: prompt‑injection guardrail (Tier 3)** — (a) direct injection user query → blocked before any
   LLM call; (b) indirect injection: run `guardrails.scan_indirect_injection` on crafted poisoned + clean
   chunks → show the poisoned one flagged/excluded. Reference `scripts/redteam_injection.py` +
   `docs/redteam_results.md` + the Gradio red‑team tab for the full end‑to‑end before/after.
6. **Evaluation** — render committed `data/eval/eval_results.md` (real numbers) + a parsed summary table;
   `RUN_FULL_EVAL=False` toggle to regenerate live via `evaluation.run_evaluation_on_dataset()`.
7. **Optional interactive Gradio UI** (`demo.launch(share=True)`).
8. **Summary / where things live / known limitations.**

## 4. Reproducibility & Colab notes

* Top‑to‑bottom run on a fresh Colab T4: install (~2 min) → clone → key → build index (~1–2 min) →
  retrieval + 5 answers (~1–2 min) → guardrails (instant) → eval (rendered committed results).
* Idempotent build + cached corpus survive Colab session resets.
* No secrets in the notebook; `.env` is git‑ignored; keys entered via `getpass`.

## 5. Acceptance criteria

* [ ] Runs top‑to‑bottom on a clean clone with only an API key.
* [ ] All 5 required questions answered/refused with rendered citations.
* [ ] Retrieval evidence + metadata filtering shown as tables.
* [ ] Direct + indirect injection guardrail demonstrated inline.
* [ ] Evaluation metrics table rendered.
* [ ] No pipeline logic duplicated — notebook imports `app/`.
* [ ] No secrets committed.

## 6. Out of scope

No changes to `app/`/`scripts/` logic (preserve working code). Demo video, slides and the
download‑from‑scratch network path are out of scope here (the optional cell exposes the latter).
