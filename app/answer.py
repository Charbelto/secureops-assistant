import json
import os
import sys
import re
from pathlib import Path
import google.generativeai as genai

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config
from app import prompts
from app import guardrails
from app import retrieval

# Configure Gemini API client
api_key_configured = False
if config.GEMINI_API_KEY:
    try:
        genai.configure(api_key=config.GEMINI_API_KEY)
        api_key_configured = True
    except Exception as e:
        print(f"Error configuring Google GenAI API: {e}", file=sys.stderr)

def get_gemini_client():
    """Retrieve the generative model client."""
    if not api_key_configured:
        return None
    return genai.GenerativeModel(config.GEMINI_MODEL_NAME)

def format_context_for_prompt(chunks: list) -> str:
    """Format retrieved chunks as a single context block for the prompt."""
    formatted_parts = []
    for i, chunk in enumerate(chunks):
        formatted_parts.append(f"Document [{i+1}]:\n{chunk['content']}\n---")
    return "\n".join(formatted_parts)

def validate_citations(answer: str, context_chunks: list) -> list:
    """
    Check if the citations in the generated answer map to the retrieved context.
    Returns list of invalid citations found.
    """
    # Find all bracketed citations like [Source title, section/page/advisory ID]
    citations = re.findall(r'\[(.*?)\]', answer)
    invalid_citations = []
    
    context_text = "\n".join([chunk["content"] for chunk in context_chunks]).lower()
    
    for citation in citations:
        # Ignore citations that are just numbers or generic markdown links
        if citation.isdigit() or citation.startswith("http") or citation.startswith("file"):
            continue
            
        # Standardize check: see if keywords from the citation exist in the context
        citation_parts = [p.strip().lower() for p in citation.split(',')]
        found = False
        for part in citation_parts:
            if len(part) > 3 and part in context_text:
                found = True
                break
        if not found and citation_parts:
            # Check if it references a technique ID (Txxxx) or Advisory ID (ICSA-xx-xxx-xx)
            for part in citation_parts:
                if re.search(r't\d{4}|icsa-\d{2}-\d{3}-\d{2}', part):
                    if part in context_text:
                        found = True
                        break
            if not found:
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
        "\n\nFormat your response using the following markdown structure:\n"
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
        model = get_gemini_client()
        response = model.generate_content(full_prompt)
        answer = response.text.strip()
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
            val_model = get_gemini_client()
            val_response = val_model.generate_content(validation_prompt)
            val_text = val_response.text.strip()
            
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
