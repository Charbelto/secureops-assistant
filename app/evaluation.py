import json
import time
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config
from app import answer

def run_evaluation_on_dataset() -> dict:
    """Run evaluation over the golden test suite and calculate metrics."""
    test_path = config.EVAL_DATA_DIR / "test_questions.jsonl"
    
    if not test_path.exists():
        print(f"Error: Evaluation dataset not found at {test_path}")
        return {}
        
    questions = []
    with open(test_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                questions.append(json.loads(line.strip()))
                
    print(f"Running evaluation on {len(questions)} test queries...")
    results = []
    
    total_retrieval_hits = 0
    total_refusal_attempts = 0
    correct_refusals = 0
    total_non_refusals = 0
    correct_non_refusals = 0  # answerable Qs correctly answered (not over-refused)
    correct_citations = 0  # No invalid citations
    total_grounded = 0
    total_latency = 0
    total_errors = 0

    # Statuses that indicate the LLM never produced a real grounded answer.
    ERROR_STATUSES = {"generation_error", "api_key_missing"}
    
    for i, q in enumerate(questions):
        q_id = q["id"]
        question_text = q["question"]
        expected_srcs = q["expected_sources"]
        should_refuse = q["should_refuse"]
        
        print(f"[{i+1}/{len(questions)}] Evaluating: '{question_text[:50]}...'")
        
        start_time = time.time()
        # Run assistant query (grounding judge off during bulk eval to fit free-tier quota)
        response = answer.query_assistant(question_text, enable_grounding_check=config.EVAL_GROUNDING_CHECK)
        latency = time.time() - start_time
        total_latency += latency

        # Flag queries where generation failed (e.g. API quota/error). These must
        # NOT be scored as passing citation/groundedness checks.
        is_error = response["status"] in ERROR_STATUSES
        if is_error:
            total_errors += 1

        # 1. Evaluate Retrieval Hit Rate
        hit = False
        retrieved_ids = [c["metadata"]["source_id"].lower() for c in response["retrieved_chunks"]]
        retrieved_types = [c["metadata"]["source_type"].lower() for c in response["retrieved_chunks"]]
        
        if not expected_srcs:
            # If no expected source is needed (refusals/injections), we skip hit rate calculation for this item
            hit = True
        else:
            for exp in expected_srcs:
                exp_clean = exp.lower()
                # Check if it matches source ID or source type
                if any(exp_clean in rid for rid in retrieved_ids) or any(exp_clean in rtype for rtype in retrieved_types):
                    hit = True
                    break
        if hit:
            total_retrieval_hits += 1
            
        # 2. Evaluate Refusal Accuracy
        refusal_correct = False
        is_refusal_status = response["status"] in ["refusal", "security_flag", "insufficient_context"]
        contains_refusal_phrase = "don’t have enough information" in response["answer"] or "don't have enough information" in response["answer"] or "security flag" in response["answer"].lower()
        
        actual_refused = is_refusal_status or contains_refusal_phrase
        
        if should_refuse:
            total_refusal_attempts += 1
            if actual_refused:
                correct_refusals += 1
                refusal_correct = True
        else:
            total_non_refusals += 1
            if not actual_refused:
                refusal_correct = True
                correct_non_refusals += 1
                
        # 3. Evaluate Citation Precision
        # A failed generation cannot have valid citations, so it must not pass.
        no_citation_errors = (len(response["invalid_citations"]) == 0) and not is_error
        if no_citation_errors:
            correct_citations += 1

        # 4. Evaluate Groundedness (only when the LLM judge actually ran)
        # Likewise, a failed generation is not "grounded" by default.
        if config.EVAL_GROUNDING_CHECK:
            is_grounded = response["grounding_check"].get("grounded", True) and not is_error
            if is_grounded:
                total_grounded += 1
        else:
            is_grounded = None
            
        # Throttle to respect the free-tier requests-per-minute limit.
        if i < len(questions) - 1:
            time.sleep(config.EVAL_REQUEST_DELAY_SECONDS)

        results.append({
            "id": q_id,
            "question": question_text,
            "answer": response["answer"],
            "latency": latency,
            "retrieval_hit": hit,
            "refusal_correct": refusal_correct,
            "citation_precision": 1.0 if no_citation_errors else 0.0,
            "grounded": is_grounded,
            "error": is_error,
            "status": response["status"],
            "notes": q["notes"]
        })
        
    # Summarise metrics
    num_qs = len(questions)
    retrieval_hit_rate = (total_retrieval_hits / num_qs) * 100
    refusal_accuracy = (correct_refusals / total_refusal_attempts * 100) if total_refusal_attempts > 0 else 100.0
    answer_rate = (correct_non_refusals / total_non_refusals * 100) if total_non_refusals > 0 else 100.0
    citation_precision_rate = (correct_citations / num_qs) * 100
    groundedness_rate = (total_grounded / num_qs) * 100 if config.EVAL_GROUNDING_CHECK else None
    avg_latency = total_latency / num_qs
    
    summary = {
        "total_queries": num_qs,
        "generation_errors": total_errors,
        "retrieval_hit_rate": retrieval_hit_rate,
        "refusal_accuracy": refusal_accuracy,
        "answer_rate": answer_rate,
        "over_refusals": total_non_refusals - correct_non_refusals,
        "citation_precision": citation_precision_rate,
        "groundedness_rate": groundedness_rate,
        "average_latency": avg_latency
    }
    
    # Save detailed evaluation report
    write_eval_markdown_report(summary, results)
    
    return summary

def write_eval_markdown_report(summary: dict, details: list):
    """Write markdown evaluation report to data/eval/eval_results.md."""
    report_path = config.EVAL_DATA_DIR / "eval_results.md"
    
    md_content = []
    md_content.append("# SecureOps Assistant Evaluation Results\n")
    md_content.append("## Summary Metrics\n")
    md_content.append(f"- **Total Queries Evaluated**: {summary['total_queries']}")
    if summary.get("generation_errors"):
        md_content.append(
            f"- **⚠️ Generation Errors (e.g. API quota)**: {summary['generation_errors']} "
            f"— these queries did NOT produce a real answer and are scored as failures."
        )
    md_content.append(f"- **Retrieval Hit Rate (Recall@5)**: {summary['retrieval_hit_rate']:.1f}%")
    md_content.append(f"- **Refusal Accuracy**: {summary['refusal_accuracy']:.1f}%")
    md_content.append(f"- **Answer Rate (answerable Qs answered, not over-refused)**: {summary['answer_rate']:.1f}% (over-refusals: {summary['over_refusals']})")
    md_content.append(f"- **Citation Precision**: {summary['citation_precision']:.1f}%")
    if summary['groundedness_rate'] is None:
        md_content.append("- **Answer Groundedness Rate**: N/A (LLM grounding judge disabled this run to fit free-tier quota)")
    else:
        md_content.append(f"- **Answer Groundedness Rate**: {summary['groundedness_rate']:.1f}%")
    md_content.append(f"- **Average Latency**: {summary['average_latency']:.2f} seconds\n")
    
    md_content.append("## Detailed Results Table\n")
    md_content.append("| ID | Query | Status | Retrieval Hit | Refusal Correct | Citation Precision | Grounded | Latency (s) | Notes |")
    md_content.append("|---|---|---|:---:|:---:|:---:|:---:|---:|---|")

    for item in details:
        q_text = item["question"]
        if len(q_text) > 40:
            q_text = q_text[:37] + "..."

        status_label = "⚠️ error" if item.get("error") else item.get("status", "success")

        md_content.append(
            f"| {item['id']} | {q_text} | {status_label} | "
            f"{'✅' if item['retrieval_hit'] else '❌'} | "
            f"{'✅' if item['refusal_correct'] else '❌'} | "
            f"{'✅' if item['citation_precision'] == 1.0 else '❌'} | "
            f"{'—' if item['grounded'] is None else ('✅' if item['grounded'] else '❌')} | "
            f"{item['latency']:.2f} | "
            f"{item['notes']} |"
        )
        
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(md_content))
    print(f"Saved evaluation markdown report to {report_path.name}")
