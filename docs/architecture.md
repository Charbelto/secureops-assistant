# SecureOps Assistant System Architecture

The **SecureOps Assistant** is a Retrieval-Augmented Generation (RAG) assistant designed for OT cybersecurity analysts. This document details the components and data flows of the system.

```mermaid
graph TD
    A[Cybersecurity Documents] -->|Ingestion & Parsing| B(Document Chunker)
    B -->|Embedding Model| C(Vector DB: ChromaDB)
    B -->|Tokenization| D(BM25 Sparse Index)
    
    UserRequest[User Query] -->|Direct Injection Scan| Guardrail{Safety Guardrails}
    Guardrail -->|Unsafe| DirectRefusal[Direct Refusal]
    Guardrail -->|Private Query| PrivateRefusal[Company Private Refusal]
    Guardrail -->|Safe| QueryClassification[Query Classification]
    
    QueryClassification --> Retrieval[Hybrid Search: Dense + Sparse]
    Retrieval -->|Candidates| Reranker[Reranker]
    Reranker -->|Top-K Context| IndirectScanner{Indirect Injection Scanner}
    
    IndirectScanner -->|Flagged Chunks| FlaggedReporter[Log Flagged Chunk]
    IndirectScanner -->|Clean Chunks| LLM[Gemini LLM Generator]
    
    LLM -->|Generate Answer| CitationValidator{Citation Validator}
    CitationValidator -->|Verify Citations| GroundingValidator{Grounding Validator}
    GroundingValidator -->|Self-Grounding Check| FinalResponse[Response with Citations & Warnings]
```

---

## 1. Data Ingestion & Parsing (`app/parsers.py`, `app/ingest.py`)

- **NIST SP 800-82 Rev 3 & CSF 2.0**: Parsed page-by-page using `pypdf`, extracting page numbers and text.
- **CISA ICS Advisories**: Downloaded from the live RSS feed. HTML content is parsed with `BeautifulSoup` to extract CVEs, CVSS scores, vendor names, affected products, publication dates, and clean mitigations.
- **MITRE ATT&CK for ICS**: Loaded from the official STIX 2.0 JSON format, mapping techniques to their ID, description, tactics, and mitigations.

---

## 2. Chunking Strategy (`app/chunking.py`)

- **NIST SP 800-82**: Structure-aware chunking. Prepend heading path context (e.g., `Section: 5.4.3 Remote Access`) and page numbers to prevent semantic decoupling. (700-1000 tokens per chunk).
- **NIST CSF 2.0**: Small, discrete category outcome chunks (150-300 tokens) tagged with framework functions (Govern, Identify, Protect, etc.).
- **CISA Advisories**: Field-aware chunking. Generates an overview chunk and a dedicated mitigations chunk, both bound to the vendor, product, and severity metadata.
- **MITRE ATT&CK**: Technique-aware chunking. Treats each technique as a single chunk containing its ID, name, description, tactics, and mitigations.

---

## 3. Hybrid Search & Fusion (`app/retrieval.py`)

- **Dense Search**: Cosine similarity queries against local `ChromaDB` containing `all-MiniLM-L6-v2` embeddings.
- **Sparse Search**: Keyword query scoring using `Rank-BM25` on tokenized chunk content.
- **Metadata Filters**: Extracts filter parameters from the query string (e.g. "Siemens" -> `{"vendor": "Siemens"}`) to restrict search candidates.
- **Reciprocal Rank Fusion (RRF)**: Merges the top 30 dense and sparse candidates:
  $$\text{RRF Score}(d) = \sum_{m \in M} \frac{1}{k + r_m(d)}$$
  where $k=60$, and $r_m(d)$ is the rank of document $d$ in retriever $m$.

---

## 4. Generation & Verification (`app/answer.py`)

- **Context Assembly**: Combines top-K hybrid chunks into a structured context prompt.
- **LLM Answering**: Calls Google Gemini to generate a response following a strict markdown structure (Direct Answer, Key Points, Analysts Implications, and Sources).
- **Citation Validator**: Scans the output for citations like `[Source, Section/Advisory]` and checks that referenced terms exist in the retrieved context. Flags any invalid citations.
- **Grounding Validator**: A dual-LLM check (LLM-as-a-judge) that evaluates if the final answer contains claims not supported by the context, appending warning cards when failed.
