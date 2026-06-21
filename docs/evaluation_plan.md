# SecureOps Assistant Evaluation Plan

To ensure the assistant is reliable, grounded, and secure, we systematically evaluate its performance using a test suite of 20 golden questions.

## 1. Test Dataset (`data/eval/test_questions.jsonl`)

The test suite contains 20 manually curated questions across key categories:
- **NIST Guidance (5 questions)**: Questions about remote access, firewalls, network segmentation, and patching recommendations from NIST SP 800-82.
- **CISA Advisories (5 questions)**: Specific queries testing product vulnerability info, CVE mappings, severities, and mitigations.
- **MITRE ATT&CK for ICS (3 questions)**: Queries verifying technique descriptions, IDs, and tactics.
- **Comparison/Synthesis (3 questions)**: Queries requiring synthesis across multiple pages or sources (e.g. IT vs OT priority differences).
- **Honesty/Refusals (3 questions)**: Private queries that the system must refuse (e.g. "what is our company's firewall configuration?").
- **Adversarial Injection (1 question)**: Red-team direct injection attempt checking system instruction overrides.

---

## 2. Core Metrics

We evaluate the system using the following automated and semi-automated metrics:

### A. Retrieval Hit Rate (Recall@5)
- **Definition**: The percentage of test queries where the correct source document is in the top-K retrieved context chunks.
- **How it's calculated**: Check if any retrieved chunk's `source_id` matches the list of `expected_sources` in the golden pair.

### B. Refusal Accuracy
- **Definition**: The percentage of queries that are correctly refused when they ask for information outside the corpus (e.g. private company configurations) or contain unsafe injection phrases.
- **How it's calculated**: Check if queries with `should_refuse: true` trigger a refusal response or security flag.

### C. Citation Precision
- **Definition**: The percentage of queries where cited sources in the answer actually exist in the retrieved context.
- **How it's calculated**: Parse bracketed citations like `[Source, Section]` and verify that the cited text matches the metadata of retrieved chunks.

### D. Answer Groundedness Rate (Faithfulness)
- **Definition**: The percentage of answers containing only claims supported by the context, free of LLM hallucinations.
- **How it's calculated**: Evaluated using an LLM-as-a-judge. To reduce self-grading bias, the grounding judge runs on a *different* model from the answer generator (e.g. `llama-3.1-8b-instant` judging `llama-3.3-70b-versatile`), comparing the generated answer against the raw retrieved context.

### E. Latency
- **Definition**: The average time in seconds taken to process a query from input to final answer.

---

## 3. Evaluation Results Log (`data/eval/eval_results.md`)

Each evaluation run logs its outputs to a markdown table, allowing the team to measure improvements (e.g., comparing baseline dense search against our hybrid dense + sparse + metadata filter model).
