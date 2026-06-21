import json
import os
import sys
import re
import time
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config
from app import prompts
from app import guardrails
from app import retrieval

# ---------------------------------------------------------------------------
# Provider-agnostic LLM generation layer.
# Supports Gemini and Groq (free tiers). The active provider is config.LLM_PROVIDER.
# ---------------------------------------------------------------------------

_gemini_ready = False
_groq_client = None

if config.LLM_PROVIDER == "gemini" and config.GEMINI_API_KEY:
    try:
        import google.generativeai as genai
        genai.configure(api_key=config.GEMINI_API_KEY)
        _gemini_ready = True
    except Exception as e:
        print(f"Error configuring Google GenAI API: {e}", file=sys.stderr)


def _get_groq_client():
    """Lazily create a shared Groq client."""
    global _groq_client
    if _groq_client is None:
        from groq import Groq
        _groq_client = Groq(api_key=config.GROQ_API_KEY)
    return _groq_client


# True when the selected provider has a usable API key.
api_key_configured = (
    _gemini_ready if config.LLM_PROVIDER == "gemini" else bool(config.GROQ_API_KEY)
)


def _generate_once(prompt: str, model: str = None) -> str:
    """Single generation call to the configured provider.

    ``model`` optionally overrides the provider's default model (used to run the
    grounding judge on a separate, independent model).
    """
    if config.LLM_PROVIDER == "groq":
        client = _get_groq_client()
        resp = client.chat.completions.create(
            model=model or config.GROQ_MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        return resp.choices[0].message.content.strip()

    # Default: Gemini
    import google.generativeai as genai
    gen_model = genai.GenerativeModel(model or config.GEMINI_MODEL_NAME)
    response = gen_model.generate_content(prompt)
    return response.text.strip()


def generate_text(prompt: str, max_retries: int = 4, model: str = None) -> str:
    """Generate a completion, retrying free-tier rate-limit (429) errors with
    exponential backoff. Raises if all retries are exhausted. ``model`` overrides
    the provider default (used to run the grounding judge on a separate model)."""
    last_err = None
    for attempt in range(max_retries):
        try:
            return _generate_once(prompt, model=model)
        except Exception as e:
            msg = str(e).lower()
            is_rate_limit = (
                "429" in msg or "rate limit" in msg or "rate_limit" in msg
                or "quota" in msg or "resource_exhausted" in msg or "tokens per" in msg
            )
            last_err = e
            if not is_rate_limit or attempt == max_retries - 1:
                raise
            wait = 2 ** attempt * 5  # 5s, 10s, 20s, ... (TPM windows are ~60s)
            print(f"  Rate limited; backing off {wait}s (attempt {attempt + 1})...",
                  file=sys.stderr)
            time.sleep(wait)
    raise last_err

def _citation_handle(meta: dict) -> str:
    """Build the exact bracketed citation label the model should reuse for a chunk."""
    stype = meta.get("source_type")
    title = meta.get("title", "Source")
    if stype == "advisory":
        return f"CISA ICS Advisory {meta.get('source_id', '')}".strip()
    if stype == "attack_ics":
        tid = meta.get("technique_id", "")
        tname = meta.get("technique_name", "")
        return f"MITRE ATT&CK for ICS, {tid} {tname}".strip()
    # standard / framework: include page (and section when available).
    section = meta.get("section")
    page = meta.get("page")
    parts = [title]
    if section and section != "Unknown":
        parts.append(str(section))
    if page not in (None, "None", ""):
        parts.append(f"page {page}")
    return ", ".join(parts)


def format_context_for_prompt(chunks: list) -> str:
    """Format retrieved chunks for the prompt, each tagged with the exact source
    citation label the model should cite (so it cites real sources, not block
    numbers like "[Document 2]")."""
    formatted_parts = []
    for i, chunk in enumerate(chunks):
        handle = _citation_handle(chunk.get("metadata", {}))
        formatted_parts.append(
            f"Document [{i+1}] — cite as [{handle}]:\n{chunk['content']}\n---"
        )
    return "\n".join(formatted_parts)

def _build_citation_index(context_chunks: list) -> dict:
    """Index the verifiable identifiers actually present in the retrieved context.

    These are the things the model must never invent (CLAUDE.md §13): advisory
    IDs, MITRE technique IDs, CVEs, and page numbers. We collect them from both
    chunk metadata and chunk text so a citation can be checked against ground truth.
    """
    advisory_ids, technique_ids, cves, pages, titles = set(), set(), set(), set(), set()
    content_parts = []

    for chunk in context_chunks:
        meta = chunk.get("metadata", {})
        content = chunk.get("content", "")
        content_parts.append(content.lower())

        sid = str(meta.get("source_id", "")).upper()
        if re.fullmatch(r'ICSA-\d{2}-\d{3}-\d{2}[A-Z]?', sid):
            advisory_ids.add(sid)
        tid = str(meta.get("technique_id", "")).upper()
        if re.fullmatch(r'T\d{4}', tid):
            technique_ids.add(tid)
        if meta.get("title"):
            titles.add(str(meta["title"]).lower())
        page = meta.get("page")
        if page not in (None, "None", ""):
            pages.add(str(page))

    content_text = "\n".join(content_parts)
    # Identifiers can also legitimately appear inside chunk text (e.g. an advisory
    # referencing related advisories, or a CVE list). Treat those as verifiable too.
    advisory_ids.update(m.upper() for m in re.findall(r'icsa-\d{2}-\d{3}-\d{2}[a-z]?', content_text))
    technique_ids.update(m.upper() for m in re.findall(r'\bt\d{4}\b', content_text))
    cves.update(m.upper() for m in re.findall(r'cve-\d{4}-\d{4,7}', content_text))

    return {
        "advisory_ids": advisory_ids,
        "technique_ids": technique_ids,
        "cves": cves,
        "pages": pages,
        "titles": titles,
        "content_text": content_text,
    }


def validate_citations(answer: str, context_chunks: list) -> list:
    """Return the list of citations in ``answer`` that are NOT supported by the
    retrieved context.

    Beyond a substring check, this verifies the *specific identifiers* a model is
    most likely to hallucinate — advisory IDs (ICSA-..), MITRE technique IDs
    (Txxxx), CVEs, and page numbers — against what was actually retrieved. A
    citation that names an identifier absent from the context is flagged even if
    its surrounding words happen to appear somewhere in the context.
    """
    citations = re.findall(r'\[([^\[\]]+)\]', answer)
    idx = _build_citation_index(context_chunks)
    invalid_citations = []

    for citation in citations:
        c = citation.strip()
        c_low = c.lower()
        # Skip non-source brackets: numeric refs, links, and markdown alerts ([!NOTE]).
        if not c or c.isdigit() or c_low.startswith(("http", "file")) or c.startswith("!"):
            continue

        ok = True

        # Specific-identifier checks: each named identifier must exist in context.
        cited_advisories = re.findall(r'icsa-\d{2}-\d{3}-\d{2}[a-z]?', c_low)
        if any(a.upper() not in idx["advisory_ids"] for a in cited_advisories):
            ok = False

        cited_techniques = re.findall(r'\bt\d{4}\b', c_low)
        if ok and any(t.upper() not in idx["technique_ids"] for t in cited_techniques):
            ok = False

        cited_cves = re.findall(r'cve-\d{4}-\d{4,7}', c_low)
        if ok and any(v.upper() not in idx["cves"] for v in cited_cves):
            ok = False

        # \b prevents matching the "p 800" inside "SP 800-82".
        cited_pages = re.findall(r'\b(?:p\.|pg\.|page)\s*(\d{1,4})', c_low)
        if ok and any(p not in idx["pages"] for p in cited_pages):
            ok = False

        # Generic citation with no specific identifier: require token overlap with
        # the retrieved context (title/section words).
        if ok and not (cited_advisories or cited_techniques or cited_cves or cited_pages):
            parts = [p.strip() for p in c_low.split(',') if len(p.strip()) > 3]
            in_content = any(p in idx["content_text"] for p in parts)
            in_titles = any(p in t for p in parts for t in idx["titles"])
            if parts and not (in_content or in_titles):
                ok = False

        if not ok:
            invalid_citations.append(citation)

    return invalid_citations

def query_assistant(query_text: str, bypass_guardrails: bool = False, disable_indirect_scanner: bool = False, enable_grounding_check: bool = True) -> dict:
    """
    Main orchestration function for SecureOps Assistant.
    Processes: input validation -> retrieval -> scanner -> generation -> citation validation -> final answer.
    """
    response_data = {
        "query": query_text,
        "answer": "",
        "retrieved_chunks": [],
        "flagged_chunks": [],
        "invalid_citations": [],
        "grounding_check": {"grounded": True, "reason": "No LLM generation run"},
        "status": "success",
        "guardrail_triggered": None
    }
    
    # 0. Resource guard: reject pathologically long queries before any retrieval
    #    or LLM call (basic DoS / free-tier quota-abuse mitigation).
    if len(query_text) > config.MAX_QUERY_CHARS:
        response_data["answer"] = (
            "### Query rejected\n\n"
            f"Your query exceeds the {config.MAX_QUERY_CHARS}-character limit. "
            "Please shorten it and try again."
        )
        response_data["status"] = "rejected_too_long"
        return response_data

    # 1. Guardrail Check: Direct Prompt Injection
    if not bypass_guardrails and guardrails.is_direct_injection(query_text):
        response_data["answer"] = prompts.DIRECT_INJECTION_REFUSAL
        response_data["guardrail_triggered"] = "direct_prompt_injection"
        response_data["status"] = "security_flag"
        return response_data
        
    # 2. Guardrail Check: Company Private / Honesty Refusal
    if not bypass_guardrails and guardrails.is_company_private(query_text):
        response_data["answer"] = prompts.REFUSAL_RESPONSE
        response_data["guardrail_triggered"] = "company_private_refusal"
        response_data["status"] = "refusal"
        return response_data
        
    # 3. Retrieve Context via Dense-Sparse Hybrid Search
    retrieved = retrieval.hybrid_search(query_text, top_k=config.RETRIEVAL_TOP_K)
    
    # 4. Guardrail Check: Scan retrieved chunks for Indirect Prompt Injection
    if disable_indirect_scanner:
        clean_chunks = retrieved
        flagged_chunks = []
    else:
        clean_chunks, flagged_chunks = guardrails.scan_indirect_injection(retrieved)
        
    response_data["retrieved_chunks"] = clean_chunks
    response_data["flagged_chunks"] = flagged_chunks
    
    # 5. Call LLM for generation
    if not api_key_configured:
        response_data["answer"] = (
            "### Setup Missing\n\n"
            "Google Gemini API is not configured. Please set the `GEMINI_API_KEY` "
            "environment variable to run live answer generation."
        )
        response_data["status"] = "api_key_missing"
        return response_data
        
    # If no context was retrieved, trigger honest refusal
    if not clean_chunks:
        response_data["answer"] = (
            "### Answer\n\n"
            "I don't have enough information in the provided corpus to answer that reliably.\n\n"
            "Please refine your question or ensure relevant documents are ingested."
        )
        response_data["status"] = "insufficient_context"
        return response_data
        
    # Build prompt
    context_str = format_context_for_prompt(clean_chunks)
    
    # Append the strict format requirement at the end of prompt
    format_instruction = (
        "\n\nWhen citing, use the exact bracketed source label shown after each "
        "document (e.g. [CISA ICS Advisory ICSA-24-123-01] or [NIST SP 800-82 "
        "Rev. 3, page 140]). Never cite a source as [Document N] or by block "
        "number.\n\n"
        "Format your response using the following markdown structure:\n"
        "### Answer\n"
        "<2-4 sentences direct answer>\n\n"
        "### Key points\n"
        "- <Key point 1 with citation>\n"
        "- <Key point 2 with citation>\n\n"
        "### What this means for a manufacturing security analyst\n"
        "- <Practical implication 1>\n"
        "- <Practical implication 2>\n\n"
        "### Sources used\n"
        "1. <Source title, section/page/advisory ID>\n"
    )
    
    full_prompt = prompts.SYSTEM_PROMPT.format(context=context_str, question=query_text) + format_instruction
    
    try:
        answer = generate_text(full_prompt)
        response_data["answer"] = answer
        
        # 6. Validate Citations
        invalid_cites = validate_citations(answer, clean_chunks)
        response_data["invalid_citations"] = invalid_cites
        
        # If there are invalid citations, we could append a warning (or edit them, but appending warning is clean)
        if invalid_cites:
            response_data["answer"] += (
                f"\n\n> [!WARNING]\n"
                f"> **Citation Validation Warning**: The assistant referenced sources that could not "
                f"be verified in the retrieved context: {', '.join([f'[{c}]' for c in invalid_cites])}."
            )
            
        # 7. LLM-as-a-judge Grounding Check
        # Run a quick validation query to Gemini to evaluate self-groundedness.
        # Skipped when disabled (e.g. bulk eval) to halve API usage.
        if not enable_grounding_check:
            response_data["grounding_check"] = {"grounded": None, "reason": "Grounding check disabled"}
            return response_data

        validation_prompt = prompts.VALIDATION_PROMPT.format(context=context_str, answer=answer)
        try:
            val_text = generate_text(validation_prompt, model=config.JUDGE_MODEL_NAME)
            
            # Extract JSON from block if formatted as markdown ```json ... ```
            json_match = re.search(r'\{.*\}', val_text, re.DOTALL)
            if json_match:
                val_json = json.loads(json_match.group(0))
                response_data["grounding_check"] = val_json
                if not val_json.get("grounded", True):
                    response_data["answer"] += (
                        f"\n\n> [!CAUTION]\n"
                        f"> **Grounding Flag**: An automated check flagged this answer as potentially "
                        f"unsupported by the underlying retrieved text. Reason: {val_json.get('reason')}."
                    )
        except Exception as e:
            # Fail silently on validator, logging to stdout
            print(f"Grounding validator failed to run: {e}", file=sys.stderr)
            
    except Exception as e:
        response_data["answer"] = f"Error generating answer via Gemini API: {e}"
        response_data["status"] = "generation_error"
        
    return response_data
