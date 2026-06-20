# Pitch & Q&A Preparation Notes

This document contains guidelines and notes to support the **SecureOps Assistant** 6-minute presentation pitch.

## 1. Presentation Slide Outline

### Slide 1: Title & Team
- **Title**: SecureOps Assistant: Grounded RAG for Industrial Cybersecurity.
- **Key Message**: Helping junior analysts protect safety-critical manufacturing environments using trusted security standards and alerts.

### Slide 2: The Problem
- **Message**: Manufacturing OT systems are increasingly connected. Safety and availability are paramount. But guidance is fragmented across dense standards (NIST), CISA advisories, and MITRE frameworks. Hallucinated security advice is dangerous.

### Slide 3: System Architecture
- **Message**: Showcase our RAG pipeline. Highlight the custom parsing and source-aware chunking, hybrid BM25 + dense vector retrieval, reciprocal rank fusion (RRF), strict system prompt citations, and our grounding and citation validation.

### Slide 4: Key Design Decision
- **Message**: Why Hybrid Retrieval? Semantic search (dense) is great for concepts like "least privilege," but BM25 (sparse) is critical for exact terms (e.g. Siemens SIMATIC, CVE-2024-1234, T0857). RRF combines the best of both.
- **Evidence**: Explain how our evaluation showed a significant jump in Retrieval Hit Rate once we transitioned from pure dense retrieval to RRF hybrid retrieval with metadata filtering.

### Slide 5: Demo Video (60-90s)
- **Message**: Show the required questions being answered:
  1. NIST SP 800-82 remote access query.
  2. Siemens advisories synthesis.
  3. IT vs OT priority comparison.
  4. MITRE ATT&CK logic manipulation query.
  5. Honest refusal for company-private firewall config.

### Slide 6: Automated Evaluation
- **Message**: Show our evaluation table mapping Retrieval Hit Rate, Refusal Accuracy, Citation Precision, and Groundedness. Prove that we engineered for reliability and measured our improvements.

### Slide 7: AI Security Reflection
- **Message**: Highlight the danger of indirect prompt injection via poisoned documents. Show how we implement a custom regex scanner that identifies and blocks poisoned documents in the RAG context, keeping the assistant safe.

### Slide 8: Next Steps & Limitations
- **Message**: Ingesting live threat feeds continuously, implementing role-based access control (RBAC) to allow private network diagrams to be queried safely, and integrating analyst feedback loops.

---

## 2. Anticipated Judge Q&A

### Q1: Why use RAG instead of fine-tuning the LLM?
*Answer*: Fine-tuning embeds knowledge in weights but is prone to hallucinations, cannot easily cite source page numbers, and is expensive to update. RAG provides exact traceability (citations to specific sections/pages), allows real-time updates of advisories, and is highly auditable.

### Q2: What is the benefit of Reciprocal Rank Fusion (RRF)?
*Answer*: RRF is a model-agnostic ranking algorithm that merges rankings from dense and sparse search without needing to normalize scores. This allows us to combine semantic conceptual matching (ChromaDB) with exact keyword matching (BM25) reliably.

### Q3: How does your prompt-injection scanner prevent attacks?
*Answer*: Our scanner searches retrieved text blocks for instruction-like patterns before they are sent to the LLM. If a block tries to override instructions (e.g., "Ignore previous rules"), it is flagged and excluded from the context, preventing the LLM from executing the malicious code.
