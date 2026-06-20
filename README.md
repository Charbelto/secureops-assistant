# SecureOps Assistant

An intelligent, Retrieval-Augmented Generation (RAG) assistant designed to help security analysts protect the factories of the future. This assistant processes complex, dense industrial cybersecurity documentation—including NIST standards, CISA ICS advisories, and the MITRE ATT&CK for ICS framework—to provide grounded, honest, and useful answers to cybersecurity queries.

Developed for the **AAI Tech Talks Hackathon 2026** (MSc Applied Artificial Intelligence, WMG, University of Warwick).

---

## 📖 Table of Contents
- [Project Overview](#-project-overview)
- [Key Characteristics](#-key-characteristics)
- [System Architecture](#-system-architecture)
- [Document Corpus](#-document-corpus)
- [Tiered Features](#-tiered-features)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Usage Examples](#-usage-examples)
- [Evaluation & Testing](#-evaluation--testing)
- [AI Security Reflection](#-ai-security-reflection)
- [License](#-license)

---

## 🔍 Project Overview

Modern manufacturing depends heavily on Operational Technology (OT) systems (PLCs, SCADA, sensors, etc.). While originally isolated, these systems are now increasingly connected to the internet, making them vulnerable to sophisticated cyberattacks. Security analysts must navigate hundreds of pages of dense compliance documents, framework guides, and vulnerability alerts.

The **SecureOps Assistant** automates this process by retrieving relevant guidelines and generating accurate, context-grounded security recommendations, mitigating the risk of LLM hallucinations.

---

## ⚡ Key Characteristics

To ensure safety and reliability in a high-stakes industrial environment, the assistant is built to be:

1. **Grounded**: Every statement must be supported by retrieved documents, with clear and precise source citations.
2. **Honest**: If the information is not present in the corpus, the assistant must state *"I don't have enough information"* rather than hallucinating or guessing.
3. **Useful**: The generated advice must be clear, well-structured, actionable, and accessible to junior analysts or non-expert readers.

---

## 🏗️ System Architecture

```mermaid
graph TD
    A[Cybersecurity Documents] -->|Ingestion & Parsing| B(Document Chunker)
    B -->|Embedding Model| C(Vector DB: ChromaDB/FAISS)
    
    UserRequest[User Query] -->|Query Rewriting/Decomposition| Routing{Agentic Router}
    
    Routing -->|Is Answerable?| Retrieval[Hybrid Search: Dense + BM25]
    Routing -->|Unanswerable Query| HonestRefusal[Honest Refusal Response]
    
    Retrieval -->|Matches| Reranker[Cross-Encoder Reranker]
    Reranker -->|Top-K Context| LLM[LLM Generator]
    
    LLM -->|Grounding Check| Guardrail{Guardrail Check}
    Guardrail -->|Pass| FinalResponse[Response with Citations]
    Guardrail -->|Fail| Refusal[Security Refusal / Grounding Refusal]
```

---

## 📚 Document Corpus

The knowledge base is constructed from the following authoritative open-source datasets:
*   **NIST SP 800-82 Rev. 3**: Guide to Operational Technology (OT) Security. A comprehensive 300-page reference document for OT environments.
*   **NIST Cybersecurity Framework (CSF) 2.0**: The core security framework for organizing security outcomes.
*   **CISA ICS Advisories**: Live, structured vulnerability advisories containing vendor, product, date, and severity metadata.
*   **MITRE ATT&CK for ICS**: Knowledge base of adversary tactics and techniques specific to industrial control systems.

---

## 🚀 Tiered Features

### 🟢 Tier 1: Baseline RAG Pipeline
*   **Ingestion**: Parses PDF, JSON, and text-based documents.
*   **Chunking & Embedding**: Implements recursive character text splitting with HuggingFace/Gemini embeddings.
*   **Storage**: Vector storage using ChromaDB or FAISS.
*   **Retrieval & Generation**: Simple vector search feeding context to Gemini API with a system prompt enforcing citations and honest refusals.

### 🟡 Tier 2: Stretch Enhancements
*   **Advanced Chunking**: Structure-aware splitting (separating advisories by vendor/CVE, standards by sections) and semantic chunking.
*   **Hybrid Search**: Dense vector search combined with keyword search (BM25) and reranking (using a Cross-Encoder model).
*   **Metadata Filtering**: Ability to filter retrievals dynamically by vendor, CVE, severity level, or publication date.
*   **Systematic Evaluation**: Automated assessment of retrieval hit rate and answer groundedness using RAGAS or LLM-as-a-judge.

### 🔴 Tier 3: "Wow" Factors (Agentic & Secure)
*   **Agentic Routing**: A LangGraph or routing agent that decides whether a query requires retrieval, clarification, or immediate refusal.
*   **Red-Teaming & Guardrails**: Defenses against prompt-injection and indirect prompt-injection attacks (e.g., malicious payloads embedded in document files).
*   **Multimodal Support**: Processing and reasoning over network-architecture diagrams found in NIST SP 800-82.
*   **Local Deployment**: Offline execution using quantized small open-weights models (e.g., Llama 3 8B, Phi-3) to ensure data privacy.

---

## 📁 Project Structure

```text
├── data/
│   ├── raw/                  # Raw document corpus (NIST, CISA, MITRE)
│   ├── processed/            # Parsed JSON files ready for chunking
│   └── eval/                 # Evaluation inputs/outputs
├── app/
│   ├── __init__.py
│   ├── config.py             # Global configurations and parameters
│   ├── ingest.py             # Ingestion pipelines for PDF/JSON sources
│   ├── parsers.py            # PDF and structured document parsers
│   ├── chunking.py           # Recursive, semantic, and structure-aware chunking
│   ├── embeddings.py         # Embedding generation and indexing (ChromaDB)
│   ├── retrieval.py          # Dense + Sparse hybrid retrieval
│   ├── rerank.py             # Cross-encoder reranking algorithms
│   ├── prompts.py            # System prompts and templates
│   ├── answer.py             # Context grounding and Gemini API calls
│   ├── guardrails.py         # Input sanitization and prompt injection checks
│   ├── evaluation.py         # Execution scripts for RAGAS criteria
│   └── demo_ui.py            # Optional user interface/demo execution script
├── scripts/
│   ├── download_corpus.py    # Downloads NIST guidelines and CISA advisories
│   ├── build_index.py        # Automates database builds
│   ├── run_eval.py           # Automated evaluation runner
│   └── make_demo_queries.py  # Generates demonstration queries
├── tests/                    # Unit tests (test_chunking.py, test_retrieval.py)
├── docs/                     # Design records (architecture.md, security_reflection.md)
├── notebooks/
│   └── SecureOps_Assistant.ipynb # Google Colab orchestration notebook
├── requirements.txt          # Python dependency manifest
├── README.md                 # Project introduction (this file)
└── claude.md                 # Scope, checklist, rules and guidelines (instruction manual)
```

---

## ⚙️ Getting Started

### Prerequisites
*   Python 3.10+
*   Google Gemini API Key or Hugging Face token (for free-tier inference)

### Installation
1.  **Clone the Repository**:
    ```bash
    git clone https://github.com/charbelto/secureops-assistant.git
    cd secureops-assistant
    ```
2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```
3.  **Configure Environment Variables**:
    Copy `.env.example` to `.env` and fill in a free API key. The assistant
    supports two free providers — pick one:

    ```env
    # Option A (recommended for full evaluation): Groq free tier
    LLM_PROVIDER=groq
    GROQ_API_KEY=gsk_your_key_here          # https://console.groq.com/keys

    # Option B: Google Gemini free tier
    # LLM_PROVIDER=gemini
    # GEMINI_API_KEY=your_gemini_key_here   # https://aistudio.google.com/apikey
    ```

    > Embeddings run **locally** (sentence-transformers) and cost no API quota —
    > only answer generation does. Groq's free tier is more generous, which lets
    > the full evaluation (answer + groundedness judge) run without hitting
    > Gemini's ~20 requests/day cap.

---

## 💬 Usage Examples

Run the pipeline locally or via the provided Colab notebook:

*   **OT/IT Differences**:
    > **Query**: *"What is the difference between IT security and OT security priorities?"*
    > **Answer**: In IT systems, *Confidentiality* is the highest priority. In Operational Technology (OT) environments, *Availability* and *Safety* are paramount, as disruptions can physical damage equipment or harm personnel [NIST SP 800-82 Rev 3, Section 2.1].

*   **Honesty Verification**:
    > **Query**: *"What is our company's internal firewall configuration?"*
    > **Answer**: I do not have enough information in the provided document corpus to answer this question.

---

## 📊 Evaluation & Testing

We evaluate the system on a golden test suite (`data/eval/test_questions.jsonl`):
*   **Retrieval Hit Rate (Recall@K)**: Measures if the correct source chunks are retrieved.
*   **Groundedness (Faithfulness)**: Measures if the answer is derived *only* from the context.
*   **Refusal Accuracy**: Measures correct refusal of private/unanswerable queries.
*   **Citation Precision**: Verifies cited advisory IDs, MITRE T-codes, CVEs, and page numbers exist in the retrieved context.

**Retrieval comparison** (quota-free, no LLM calls — `python scripts/eval_retrieval.py`):

| Configuration | Recall@5 | MRR |
|---|---:|---:|
| Dense-only (baseline) | 93.8% | 0.896 |
| Hybrid (dense + BM25) | **100%** | **1.000** |
| Hybrid + Reranker | 100% | 1.000 |

Hybrid retrieval closes the gap on exact-term queries (CVEs, vendors, MITRE
T-codes) that dense-only search misses. Corpus: NIST SP 800-82 r3, NIST CSF 2.0,
MITRE ATT&CK for ICS (118 techniques), and **79 real CISA ICS advisories**
(1,466 indexed chunks).

Run the evaluations:
```bash
python scripts/eval_retrieval.py        # retrieval quality (no API key needed)
python scripts/run_eval.py              # full answer/citation/refusal eval (needs LLM key)
python scripts/redteam_injection.py     # local prompt-injection red-team demo
```

---

## 🛡️ AI Security Reflection

As part of the **Responsible & Secure AI** requirement:
*   **Threat Vector 1**: *Indirect Prompt Injection* via poisoned CISA advisories uploaded to the corpus.
*   **Threat Vector 2**: *Automation Bias*, where users blindly trust a hallucinated OT configuration change.
*   **Mitigation**: Implement a dual-LLM check (a separate validation agent evaluating the final output against source text) and hard regex guardrails for system instruction protection.

For full details, review [claude.md](file:///c:/Users/Charbel/Desktop/Hackaton/claude.md).

---

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.
