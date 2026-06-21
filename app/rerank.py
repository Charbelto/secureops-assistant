import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

class LocalReranker:
    """Optional cross-encoder reranker for scoring query-passage pairs."""
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2", enabled: bool = False):
        self.enabled = enabled
        self.model = None
        
        if enabled:
            try:
                from sentence_transformers import CrossEncoder
                print(f"Loading reranker model: {model_name}...")
                self.model = CrossEncoder(model_name, device='cpu')
                print("Reranker loaded successfully.")
            except Exception as e:
                print(f"Failed to load cross-encoder model: {e}. Reranking will be disabled.")
                self.enabled = False

    def rerank(self, query: str, candidates: list) -> list:
        """Score and sort the candidates list based on query similarity."""
        if not self.enabled or not self.model or not candidates:
            return candidates
            
        try:
            pairs = [[query, candidate["content"]] for candidate in candidates]
            # Predict similarity scores
            scores = self.model.predict(pairs)
            
            # Map scores to candidates
            for candidate, score in zip(candidates, scores):
                candidate["rerank_score"] = float(score)
                
            # Sort by rerank score descending
            sorted_candidates = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
            return sorted_candidates
        except Exception as e:
            print(f"Error during reranking: {e}. Returning original candidates list.")
            return candidates
