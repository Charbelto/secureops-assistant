import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import evaluation

def main():
    print("==================================================")
    print("        SecureOps Assistant Evaluation Run        ")
    print("==================================================")
    
    summary = evaluation.run_evaluation_on_dataset()
    
    if not summary:
        print("Evaluation failed to run. Ensure indexes are built.")
        sys.exit(1)
        
    print("\n==================================================")
    print("                Evaluation Metrics                ")
    print("==================================================")
    if summary.get('generation_errors'):
        print(f"!! Generation Errors (API quota/etc): {summary['generation_errors']}/{summary['total_queries']} "
              f"-- scored as failures; metrics below are NOT clean.")
    print(f"Retrieval Hit Rate (Recall@5):  {summary['retrieval_hit_rate']:.1f}%")
    print(f"Refusal Accuracy:               {summary['refusal_accuracy']:.1f}%")
    print(f"Answer Rate (not over-refused): {summary['answer_rate']:.1f}%  (over-refusals: {summary['over_refusals']})")
    print(f"Citation Precision:             {summary['citation_precision']:.1f}%")
    if summary['groundedness_rate'] is None:
        print(f"Answer Groundedness Rate:       N/A (judge disabled to fit free quota)")
    else:
        print(f"Answer Groundedness Rate:       {summary['groundedness_rate']:.1f}%")
    print(f"Average Latency per Query:      {summary['average_latency']:.2f} seconds")
    print("==================================================")
    print("Detailed report saved in data/eval/eval_results.md")

if __name__ == "__main__":
    main()
