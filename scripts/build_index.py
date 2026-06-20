import pickle
import sys
import re
from pathlib import Path
from rank_bm25 import BM25Okapi

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config
from app import chunking
from app import embeddings

def tokenize(text: str) -> list:
    """Basic tokenizer for BM25 search."""
    return re.findall(r'\b\w+\b', text.lower())

def main():
    print("Building search indexes...")
    
    # 1. Generate all chunks
    chunks = chunking.process_and_chunk_all()
    if not chunks:
        print("Error: No chunks found. Have you run scripts/download_corpus.py and app/ingest.py first?")
        sys.exit(1)
        
    # 2. Build Chroma Vector Index
    embeddings.build_vector_store(chunks)
    
    # 3. Build BM25 Sparse Index
    print("Building BM25 sparse index...")
    tokenized_corpus = [tokenize(chunk["content"]) for chunk in chunks]
    bm25 = BM25Okapi(tokenized_corpus)
    
    # Save BM25 index and chunks for retrieval lookup
    bm25_path = config.PROCESSED_DATA_DIR / "bm25_index.pkl"
    with open(bm25_path, 'wb') as f:
        pickle.dump({
            "bm25": bm25,
            "chunks": chunks
        }, f)
        
    print(f"BM25 index successfully saved to {bm25_path.name}")
    print("Index build step complete.")

if __name__ == "__main__":
    main()
