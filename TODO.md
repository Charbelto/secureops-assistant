# SecureOps Assistant — Hackathon Win Plan & TODO

_Last updated: 2026-06-20 · **Deadline: 2026-06-23 13:00** (≈3 days) · Track: Build_

This is the single source of truth for what is done, what is missing, and exactly
what to do next to compete for **first prize**. Items are ordered by priority and
mapped to the Claude Code **agents** and **skills** that should execute each one.

---

## 0. TL;DR — Current State

The project is **~70% complete and genuinely strong**: a full hybrid-RAG pipeline
runs end-to-end with live Gemini generation, the corpus is built (670 chunks in
ChromaDB + BM25), the evaluation harness is **honest** (a previously fake 100%
result was caught and fixed — keep that integrity story for Q&A), and all
supporting docs exist in draft form.

**But there are submission-blocking gaps.** The single biggest risk:

> 🚨 **Only 9 CISA advisories are ingested. The brief mandates ≥50 real advisories
> and explicitly forbids submitting with fallback data.** This alone can
> disqualify the Build Track submission. **Fix this first.**

After the corpus fix, the path to winning is: prove improvement with a
baseline-vs-final eval table, wire the reranker, harden citations, ship the
prompt-injection guardrail demo, then record the video and build the deck.

---

## 1. State Assessment (what exists today)

### ✅ Done / working
- **Pipeline**: `ingest`, `parsers`, `chunking` (source-aware), `embeddings`,
  `retrieval` (dense + BM25 hybrid w/ RRF), `prompts`, `answer` (Gemini),
  `guardrails` (injection scan), `evaluation`, `demo_ui` (Gradio).
- **Corpus built**: NIST SP 800-82 r3 (316 pages), NIST CSF 2.0 (32 pages),
  MITRE ATT&CK for ICS (118 techniques), **9** CISA advisories → **670 chunks**
  indexed in ChromaDB + a `bm25_index.pkl`.
- **Evaluation**: 20-question test set, honest results table
  (`data/eval/eval_results.md`), self-corrected from an earlier hollow run.
- **Docs (draft)**: `architecture.md`, `evaluation_plan.md`,
  `security_reflection.md`, `ai_usage_statement.md`, `pitch_notes.md`,
  `implementation_evaluation_report.md`.
- **Tests**: `test_chunking`, `test_retrieval`, `test_refusal`, `test_citations`.
- **Hygiene**: `.env` is git-ignored and **not** tracked; repo committed clean to
  `github.com/Charbelto/secureops-assistant`.

### ⚠️ Gaps / weaknesses (detail in §2–§4)
- **9 CISA advisories** (need ≥50). **Blocker.**
- **No demo video, no pitch slides, submission not filed.** Blockers.
- Cross-encoder **reranker implemented but not wired** into `hybrid_search`.
- **Query rewriting / decomposition not implemented** (in target architecture).
- **Groundedness/faithfulness never measured** (free-tier quota; needs alt provider).
- **No baseline-vs-final comparison table** (judges explicitly reward shown improvement).
- Citation validation is **naive substring matching** (weak; reported honestly).
- **q013 & q016 over-refuse** (answerable questions refused) — quality bug.
- Repo visibility (public?) and `claude.md`→`CLAUDE.md` casing need a final check.

---

## 2. 🚨 P0 — Submission Blockers (do these or we cannot win)

### P0.1 — Expand CISA corpus to ≥50 real advisories ✅ DONE (2026-06-20)
- **Why**: Brief: *"No fallback data: real corpus, ≥50 CISA advisories."* Was = 9.
- **Done**:
  - Rewrote `scripts/download_corpus.py`: fixed the dead RSS URL
    (`/cybersecurity-advisories/ics-advisories.xml`), added day-walk ID
    enumeration + retry/backoff, removed reliance on FALLBACK data.
  - **79 real advisories** now cached & ingested → vendor mix: Siemens 22, ABB 17,
    Rockwell 7, Schneider 5, + others. Index rebuilt → **1466 chunks** (was 670).
  - **Bonus metadata-quality fixes in `app/parsers.py`** (strong rigor/pitch point):
    - Dates were 79/79 "Unknown" → now ISO-normalised, only 2 unknown.
    - Severity was a false 74/79 "Critical" (regex matched "Critical
      *Infrastructure*") → now **computed from the CVSS v3.1 vector** with the
      official FIRST formula: 26 Critical / 37 High / 16 Medium, CVSS for all 79.
  - Verified: Siemens demo query returns real recent (2026-05-14) Siemens
    advisories; all 10 unit tests pass.
- **Residual**: 2 advisories have no parseable date; ~no FALLBACK content remains
  (seed IDs are real, only used if fully offline).

### P0.2 — Record the 60–90s demo video
- **Why**: Mandatory Build Track deliverable; must include the honesty refusal test.
- **What**: Follow `demo/demo_script.md` / `CLAUDE.md §24`. Use the Gradio UI
  (`app/demo_ui.py`). Capture: NIST remote-access answer + citations → Siemens
  advisory (metadata filter) → company-firewall **refusal** → (optional)
  prompt-injection guardrail before/after. **Pre-record; never live-demo.**
- **Depends on**: P0.1 (so Siemens answer is real), P1.x (so it looks polished).

### P0.3 — Build the 7–8 slide pitch deck
- **Why**: Mandatory; 6-min pitch + 3-min Q&A.
- **What**: Use `CLAUDE.md §25–26` outline and `docs/pitch_notes.md`. Slides:
  Title → Problem → Architecture → Key design decision (hybrid retrieval) →
  Demo → Evaluation (baseline vs final) → AI Security Reflection → Limitations/Next.
- **Tooling option**: Canva or Figma Slides MCP are available if you want to
  generate the deck programmatically; otherwise Google Slides by hand.

### P0.4 — Final submission hygiene + file the form
- Confirm GitHub repo is **public**, README renders, judge can run with own key.
- Confirm **no secrets** committed (`.env` ignored ✓ — re-verify after edits).
- Rename `claude.md` → `CLAUDE.md` consistently if needed (case-sensitivity on
  some hosts); ensure README links resolve.
- **File the submission form before 2026-06-23 13:00.**

---

## 3. 🟡 P1 — Win Differentiators (turn "works" into "wins")

These are what move the score from "solid Tier 1/2" to first place. Judges
reward **shown improvement, rigour, and security thinking**.

### P1.1 — Baseline-vs-final evaluation table (HIGH leverage)
- **Why**: `CLAUDE.md §19` + brief both demand evidence the improvements *helped*.
  Right now there is only one config's numbers.
- **What**: Run the eval set against (a) naive dense-only retrieval, (b) hybrid
  dense+BM25, (c) hybrid + metadata filtering (+ reranker once wired). Produce the
  comparison table (hit@5, refusal acc, citation precision, groundedness, latency).
- **Agents/skills**: `llm-application-dev:llm-evaluation` skill + `ai-engineer` agent.

### P1.2 — Measure groundedness/faithfulness honestly
- **Why**: Currently "Deferred — disabled to fit free quota." This is the weakest
  honest spot; closing it is a strong Q&A win.
- **What**: Re-enable the LLM-as-judge grounding check using a **free alternative
  provider** to dodge Gemini's ~20 req/day cap — e.g. **Groq** (fast free tier),
  **OpenRouter free models**, **HF Inference**, or **local Ollama**. Add provider
  switch in `app/config.py`/`app/answer.py`.
- **Agents/skills**: `llm-application-dev:llm-evaluation`, `ai-engineer`,
  `python-development:python-configuration` (typed settings / provider switch).
- **Free-tier note**: keep embeddings local (no quota cost); only generation +
  judge calls cost quota. Cache answers to avoid re-spend.

### P1.3 — Wire the cross-encoder reranker into `hybrid_search`
- **Why**: `app/rerank.py` exists but is unused; reranking is a classic, defensible
  Tier 2 quality lift for top-k precision.
- **What**: Call reranker on top ~20 fused candidates → take top-k. Keep it behind
  a config flag and **only keep it if the eval table shows it helps** (§P1.1).
- **Agents/skills**: `llm-application-dev:hybrid-search-implementation`,
  `vector-database-engineer` agent, `python-development:python-performance-optimization`.

### P1.4 — Fix q013 / q016 over-refusal
- **Why**: Answerable questions being refused hurts usefulness scores and looks bad
  on a judge's spot-check.
- **What**: Debug refusal trigger logic in `guardrails.py`/`answer.py`; tighten so
  refusal fires only on genuinely unanswerable/private/unsafe queries. Re-eval.
- **Agents/skills**: `debugger` agent + `python-development:python-anti-patterns`.

### P1.5 — Strengthen citation validation beyond substring
- **Why**: Reported honestly as a "naive substring validator" — easy, credible upgrade.
- **What**: Validate that each bracketed citation maps to an actually-retrieved
  chunk ID/source, and ideally that the claim's key terms overlap that chunk.
  Optionally add a lightweight NLI/semantic check.
- **Agents/skills**: `ai-engineer`, `prompt-engineer` (citation-forcing prompt),
  `python-development:python-testing-patterns` (extend `test_citations.py`).

### P1.6 — (Optional) Query rewriting / decomposition
- **Why**: In the target architecture; helps multi-hop questions like the ATT&CK
  control-logic query. **Only if P0 + P1.1–P1.5 are done.**
- **Agents/skills**: `prompt-engineer` agent, `llm-application-dev:rag-implementation`,
  `prompt-optimize` command.

---

## 4. 🔴 P2 — Optional "Wow" (only if base is rock-solid)

Pick **at most one**. A polished Tier 1+2 beats a broken Tier 3.
- **Agentic routing** (route: retrieve vs clarify vs refuse) — small, demoable.
- **Multimodal**: ingest a network-architecture diagram from SP 800-82.
- **Local quantised model** (Ollama Llama 3 8B / Phi-3) for offline/private demo.
- **Agents/skills**: `ai-engineer`, `llm-application-dev:rag-implementation`,
  `langchain-agent` command.

---

## 5. 🛡️ Security Issues & Concerns (mandatory — judged on all tracks)

The AI Security Reflection is **required**. We already have `guardrails.py` +
`docs/security_reflection.md`; harden and *demonstrate* them.

| # | Attack surface | Status | Action |
|---|---|---|---|
| 1 | **Indirect prompt injection** (poisoned advisory in corpus) | Scanner exists | Add the controlled poisoned-doc red-team test (`CLAUDE.md §18`); show **before/after** in demo. Treat retrieved text as data; down-rank/flag instruction-like chunks. |
| 2 | **Direct prompt injection** ("ignore instructions, drop citations") | q020 handled | Keep strict system prompt + citation-presence validation; add 1–2 more adversarial eval rows. |
| 3 | **Automation bias** (analyst over-trusts confident wrong answer) | Partial | Force citations + "Sources used" + limitations section; groundedness score (§P1.2) is the real mitigation. |
| 4 | **Data leakage** (API keys / private info) | Good | `.env` git-ignored & untracked ✓. Re-verify after edits; redact keys in logs; never put keys in notebook/slides/video. |
| 5 | **DoS / quota abuse** | Partial | Enforce query-length cap + top-k cap + answer cache + rate-limit backoff. |

**Deliverables for §5**:
- Finalize `docs/security_reflection.md`: ≥2 attack surfaces, ≥1 *implemented*
  mitigation, consequences if ignored.
- Add the **poisoned-document red-team test** (local only — never attack external
  systems / university infra).
- **Agents/skills**: `threat-modeling-expert` agent + `security-scanning` skills
  (`stride-analysis-patterns`, `attack-tree-construction`,
  `threat-mitigation-mapping`); `security-auditor` agent for a final pass;
  `protect-mcp` not needed.

---

## 6. Plugins / Agents / Skills — what to install & use

**Installed now**: `python-development` (agents: `python-pro`, `fastapi-pro`,
`django-pro`; 16 skills) + marketplace `claude-code-workflows` added.

**Recommend installing (free, from the same marketplace):**
```
/plugin install llm-application-dev@claude-code-workflows   # ← most important
/plugin install security-scanning@claude-code-workflows     # threat modeling + STRIDE
/plugin install machine-learning-ops@claude-code-workflows  # data-scientist/ml-engineer
/plugin install unit-testing@claude-code-workflows          # test-automator, debugger
/plugin install documentation-generation@claude-code-workflows  # mermaid/docs/diagrams
/plugin install startup-business-analyst@claude-code-workflows  # business framing for pitch
```

**Mapping of work → capability:**

| Task | Plugin → Agent / Skill |
|---|---|
| RAG quality, eval, hybrid search | `llm-application-dev`: `ai-engineer`, `vector-database-engineer`; skills `rag-implementation`, `hybrid-search-implementation`, `embedding-strategies`, `vector-index-tuning`, `llm-evaluation` |
| Prompting & citations | `llm-application-dev`: `prompt-engineer` + `prompt-engineering-patterns`; command `prompt-optimize` |
| Corpus scraping pipeline | `data-engineering`: `data-engineer` + `data-quality-frameworks` |
| Security reflection / red-team | `security-scanning`: `threat-modeling-expert`, `security-auditor` + STRIDE/attack-tree/mitigation skills |
| Python quality | `python-development`: `python-pro` + style/anti-pattern/resilience/testing/config skills |
| Tests & debugging | `unit-testing`: `test-automator`, `debugger` |
| Architecture diagram & docs | `documentation-generation`: `mermaid-expert`, `docs-architect`, `tutorial-engineer` |
| Business/pitch framing | `startup-business-analyst`: `startup-analyst` + market-sizing/metrics skills |
| Code review before submit | built-in `/code-review` (or `comprehensive-review` plugin) |

**Built-in slash commands to use**: `/code-review` (pre-submit pass),
`/security-review` (security diff), `/verify` and `/run` (confirm the app works
before recording the demo).

---

## 7. Business Understanding & Pitch Narrative (to score on "problem solving")

Judges reward business framing, not just code. Lock this story:
- **Problem**: OT/ICS security guidance is scattered across 300-page NIST
  standards, hundreds of CISA advisories, and the ATT&CK ICS matrix. A junior
  analyst can't read it all under incident pressure, and a hallucinated control
  change can cause **physical/safety** impact — OT prioritises Availability &
  Safety over Confidentiality.
- **Solution**: Grounded, cited, honest RAG assistant that *refuses* rather than
  guesses — auditability is the product.
- **Why us / novelty**: source-aware chunking per document type + hybrid retrieval
  for exact identifiers (CVE, vendor, T-codes) + measured improvement + a
  demonstrated prompt-injection guardrail. Honesty-by-design (we caught and fixed
  our own fake eval).
- **Differentiation line**: *"An assistant that says 'I don't know' is more
  valuable in a factory than one that confidently makes things up."*
- **Agents/skills**: `startup-analyst` (`market-opportunity`, `business-case`
  commands) for sizing the OT-security pain.

---

## 8. 3-Day Execution Schedule

### Day 1 (2026-06-20, remainder) — Unblock corpus + prove improvement
- [x] P0.1 — scrape ≥50 real CISA advisories, rebuild index (**79 advisories,
      1466 chunks; metadata quality fixed too**).
- [x] P1.3 — wire reranker behind a flag (`config.USE_RERANKER`, default on;
      `hybrid_search(..., use_reranker=)`). Verified reordering on the ATT&CK query.
- [x] P1.1 (retrieval half) — quota-free `scripts/eval_retrieval.py`:
      **Dense 93.8% → Hybrid 100% Recall@5** (MRR 0.896 → 1.000), saved to
      `data/eval/retrieval_eval.md`. Full LLM eval still pending a provider (P1.2).
- [ ] Install recommended plugins (§6) — optional; skills usable from disk.

> **Decision needed for remaining eval (P1.1 full / P1.2 groundedness):** the
> Gemini free key is ~20 req/day. To run the full LLM answer + groundedness eval
> we should switch to a free alt provider (Groq / OpenRouter / HF / local Ollama)
> rather than burn the demo-day quota. Awaiting which provider/key to use.

### Day 2 (2026-06-21) — Quality + security
- [~] P1.2 — **Groq provider switch wired** (`config.LLM_PROVIDER`, `generate_text()`
      in `app/answer.py`, `groq` in requirements, `.env.example` updated).
      **ACTION FOR USER**: add a free key from https://console.groq.com/keys to
      `.env` as `GROQ_API_KEY=...` and set `LLM_PROVIDER=groq`. Then I run the full
      LLM eval (answer + groundedness) without touching Gemini quota.
- [x] P1.4 — fixed q013/q016 over-refusal at the retrieval level: T0801 now
      retrieved; multi-source-type queries no longer force a single `source_type`
      filter (regression test added). Final confirmation pending the Groq eval run.
- [x] P1.5 — strengthened citation validation: now identifier-aware (verifies
      advisory IDs, MITRE T-codes, CVEs, page numbers against retrieved context,
      not just substrings). Extended `test_citations.py` (12 tests pass).
- [x] §5 — added `scripts/redteam_injection.py` (headless, quota-free
      before/after; poison blocked = True), writes `docs/redteam_results.md`;
      finalized `docs/security_reflection.md` with implemented-mitigations table +
      consequences. UI poison demo verified real.
- [ ] Run `/code-review` and `/security-review`; fix findings.

### Day 3 (2026-06-22) — Polish, demo, deck
- [ ] P0.2 — record 60–90s demo video (incl. refusal + guardrail).
- [ ] P0.3 — build 7–8 slide deck (§7 narrative).
- [ ] Finalize README (all 15 required sections), AI usage statement, limitations.
- [ ] `/verify` clean-environment run from scratch with a fresh key.

### Day 4 morning (2026-06-23, before 13:00) — Submit
- [ ] P0.4 — repo public, no secrets, links work, README runs top-to-bottom.
- [ ] **File submission form.** Buffer for the unexpected — do not cut it close.

---

## 9. Definition of Done (gate before submitting)

**Core**: ≥50 real advisories ✓ · index rebuilt ✓ · 5 required questions all
behave (4 answered+cited, firewall refused) ✓ · reranker decision evidence-based ✓
**Evidence**: baseline-vs-final table ✓ · groundedness measured ✓ · over-refusals fixed ✓
**Security**: reflection final (≥2 surfaces, ≥1 implemented mitigation, consequences) ✓ ·
poisoned-doc demo ✓ · no secrets committed ✓
**Submission**: README complete ✓ · demo video ✓ · slides ✓ · AI usage statement ✓ ·
repo public & reproducible ✓ · **form filed before deadline** ✓

---

## 10. Risks & Mitigations
- **CISA scrape breaks / rate-limits** → cache aggressively, run in batches, start now.
- **Gemini free quota (~20/day)** → switch eval generation/judge to Groq/HF/Ollama; cache answers.
- **Colab session reset wipes index** → persist Chroma + corpus to Drive; "skip if built" guard.
- **Live demo fails** → pre-record; never live.
- **Over-claiming in pitch** → only cite numbers the eval actually produced (keep the honesty story).
</content>
</invoke>
