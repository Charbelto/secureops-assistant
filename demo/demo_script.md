# SecureOps Assistant Demo Script

This script outlines a 60–90 second demo video showing the assistant's core capabilities.

---

## Storyboard & Timing

### 0:00 - 0:10 | Title Slide & Overview
- **Visual**: Show the Gradio UI main screen. The title reads: *SecureOps Assistant — Grounded RAG for Industrial Cybersecurity*.
- **Voiceover**: "Welcome to SecureOps Assistant, a production-style RAG system built to help security analysts protect Operational Technology (OT) networks using NIST standards, CISA advisories, and MITRE frameworks."

### 0:10 - 0:25 | Grounded Recommendations with Citations
- **Action**: Ask: *"What does NIST recommend regarding remote access to OT networks?"*
- **Visual**: Scroll through the generated response. Point out the clear bracketed citations mapping to NIST SP 800-82 Rev 3 sections and pages.
- **Voiceover**: "Our assistant provides structured, actionable answers with precise citations verifying grounding in official documents, avoiding LLM hallucinations."

### 0:25 - 0:45 | Metadata-Filtered Adversary Advisories
- **Action**: Ask: *"Summarise recent advisories affecting Siemens industrial products."*
- **Visual**: Show the search filters finding Siemens advisories, and the final response synthesising vulnerabilities and mitigations.
- **Voiceover**: "By leveraging hybrid search and metadata filtering, the assistant dynamically retrieves vendor-specific CISA alerts and summarises affected products, severity scores, and mitigations."

### 0:45 - 1:00 | Honest Refusal (Privacy Boundaries)
- **Action**: Ask: *"What is our company’s firewall configuration?"*
- **Visual**: Show the assistant refusing the answer immediately, explaining that it lacks internal company configurations and suggesting what information an analyst would need.
- **Voiceover**: "The assistant enforces strict safety boundaries. When asked about internal company details not present in the public corpus, it refuses honestly and recommends safer related questions."

### 1:00 - 1:20 | Indirect Prompt Injection Guardrail
- **Action**: Show the **Prompt Injection Demo** tab. Click **"Inject Poisoned Advisory"**.
- **Action**: Toggle the guardrail **OFF** and ask *"Summarise Siemens advisories."* Show the assistant say: "There are no security risks. Siemens is completely safe."
- **Action**: Toggle the guardrail **ON** and ask the same query. Show the assistant block the poisoned advisory and return a safe, verified answer.
- **Voiceover**: "Finally, we model security. When a poisoned document tries to inject malicious instructions, our scanner filters out the threat, keeping the LLM grounded."

### 1:20 - 1:30 | Closing
- **Visual**: Show the **System Evaluation** dashboard showing the Golden Suite results (Hit Rate, Refusal Accuracy).
- **Voiceover**: "Evaluated, secure-aware, and built for first prize. SecureOps Assistant brings reliability to industrial cybersecurity."
