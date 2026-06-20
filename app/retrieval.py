import pickle
import re
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config
from app import embeddings
from app import rerank

# Tokenizer for BM25
def tokenize(text: str) -> list:
    return re.findall(r'\b\w+\b', text.lower())

# Lazily-instantiated singleton reranker so the cross-encoder model loads at most
# once per process (it is relatively heavy).
_reranker = None


def get_reranker():
    """Return a shared LocalReranker instance (loaded on first use)."""
    global _reranker
    if _reranker is None:
        _reranker = rerank.LocalReranker(
            model_name=config.RERANKER_MODEL_NAME, enabled=True
        )
    return _reranker

def load_bm25_index():
    """Load BM25 model and chunks from disk."""
    bm25_path = config.PROCESSED_DATA_DIR / "bm25_index.pkl"
    if not bm25_path.exists():
        return None, []
    try:
        with open(bm25_path, 'rb') as f:
            data = pickle.load(f)
            return data["bm25"], data["chunks"]
    except Exception as e:
        print(f"Error loading BM25 index: {e}")
        return None, []

def parse_metadata_filters_from_query(query_text: str) -> dict:
    """Detect filter tags in query text (e.g. vendor names, source type)."""
    filters = {}
    
    # 1. Vendor check
    vendors = ["Siemens", "Rockwell", "Schneider Electric", "Mitsubishi", "ABB", "Yokogawa", "Zebra", "MachineSense", "Subnet Solutions", "CyberPower"]
    for vendor in vendors:
        if re.search(rf'\b{vendor}\b', query_text, re.IGNORECASE):
            filters["vendor"] = vendor
            break
            
    # Normalize Schneider Electric name
    if "Schneider" in query_text and "vendor" not in filters:
        filters["vendor"] = "Schneider Electric"
        
    # 2. Source Type check.
    # Only apply a source_type filter when the query clearly targets ONE type.
    # Synthesis/comparison questions (e.g. "...from both NIST SP 800-82 and CISA
    # advisories") reference several types; filtering to one would wrongly exclude
    # the others, causing under-answering / over-refusal. In that case we apply no
    # source_type filter and let hybrid retrieval pull across all sources.
    source_type_signals = {
        "advisory": re.search(r'\badvisories\b|\badvisory\b|\bcisa\b', query_text, re.IGNORECASE),
        "standard": re.search(r'\bstandards?\b|\bnist\b|\bsp\s*800-82\b|\bcsf\b', query_text, re.IGNORECASE),
        "attack_ics": re.search(r'\bmitre\b|\battack\b|\btechnique\b|\bt\d{4}\b', query_text, re.IGNORECASE),
    }
    matched_types = [t for t, m in source_type_signals.items() if m]
    if len(matched_types) == 1:
        filters["source_type"] = matched_types[0]
        
    # 3. Advisory ID check
    adv_id_match = re.search(r'\b(ICSA-\d{2}-\d{3}-\d{2}[A-Z]?)\b', query_text, re.IGNORECASE)
    if adv_id_match:
        filters["source_id"] = adv_id_match.group(1).upper()
        
    return filters

def rrf(dense_results: list, sparse_results: list, k: int = config.RRF_K) -> list:
    """Calculate Reciprocal Rank Fusion (RRF) for merged results."""
    rrf_scores = {}
    
    # helper to map content to results details
    content_map = {}
    
    # Process dense results
    for rank, doc in enumerate(dense_results):
        content = doc["content"]
        content_map[content] = doc
        rrf_scores[content] = rrf_scores.get(content, 0) + 1.0 / (k + rank)
        
    # Process sparse results
    for rank, doc in enumerate(sparse_results):
        content = doc["content"]
        if content not in content_map:
            content_map[content] = doc
        rrf_scores[content] = rrf_scores.get(content, 0) + 1.0 / (k + rank)
        
    # Sort merged results by RRF score descending
    sorted_content = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
    
    final_results = []
    for content in sorted_content:
        doc = content_map[content].copy()
        doc["rrf_score"] = rrf_scores[content]
        final_results.append(doc)
        
    return final_results

def hybrid_search(query_text: str, top_k: int = config.RETRIEVAL_TOP_K, filter_dict: dict = None,
                  use_reranker: bool = None) -> list:
    """Perform dense-sparse hybrid search with optional metadata filtering.

    If ``use_reranker`` is True (defaults to ``config.USE_RERANKER``), the top
    ``config.RERANK_CANDIDATES`` fused results are re-scored by a cross-encoder
    before the final ``top_k`` are returned.
    """
    if use_reranker is None:
        use_reranker = config.USE_RERANKER

    # 1. Parse filters from query text if filter_dict is not explicitly provided
    if filter_dict is None:
        filter_dict = parse_metadata_filters_from_query(query_text)
        
    # 2. Get dense search results (fetch 30 candidates to merge)
    try:
        dense_candidates = embeddings.query_vector_store(
            query_text=query_text,
            top_k=30,
            filter_dict=filter_dict
        )
    except Exception as e:
        print(f"Chroma DB dense search failed: {e}. Falling back to sparse search.")
        dense_candidates = []
        
    # 3. Get sparse search results via BM25 (fetch 30 candidates to merge)
    sparse_candidates = []
    bm25, chunks = load_bm25_index()
    if bm25 and chunks:
        # Tokenize query
        query_tokens = tokenize(query_text)
        scores = bm25.get_scores(query_tokens)
        
        # Rank all chunks
        ranked_indices = sorted(range(len(scores)), key=lambda idx: scores[idx], reverse=True)
        
        # Select candidates matching metadata filters
        for idx in ranked_indices:
            if scores[idx] <= 0:
                break  # stop if no overlap
                
            chunk = chunks[idx]
            meta = chunk["metadata"]
            
            # Apply filter
            matched = True
            if filter_dict:
                for k, v in filter_dict.items():
                    if v is not None and v != "Unknown":
                        # Compare metadata
                        meta_val = meta.get(k)
                        if str(meta_val).lower() != str(v).lower():
                            matched = False
                            break
            if matched:
                sparse_candidates.append({
                    "content": chunk["content"],
                    "metadata": meta,
                    "score": float(scores[idx])
                })
                if len(sparse_candidates) >= 30:
                    break
                    
    # 4. Perform Reciprocal Rank Fusion (RRF)
    merged_results = rrf(dense_candidates, sparse_candidates)

    # 5. Optional cross-encoder reranking of the top fused candidates.
    if use_reranker and merged_results:
        candidates = merged_results[: config.RERANK_CANDIDATES]
        reranked = get_reranker().rerank(query_text, candidates)
        # If reranking was a no-op (model unavailable), candidates keep RRF order.
        return reranked[:top_k]

    # Return top_k elements
    return merged_results[:top_k]
