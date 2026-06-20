import chromadb
from chromadb.api.types import Documents, Embeddings, EmbeddingFunction
from pathlib import Path
import sys

# Add project root to sys.path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config

class LocalSentenceTransformerEmbeddingFunction(EmbeddingFunction):
    """Custom embedding function for ChromaDB using SentenceTransformers."""
    def __init__(self, model_name: str = config.EMBEDDING_MODEL_NAME):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)
        
    def __call__(self, input: Documents) -> Embeddings:
        # Generate embeddings using the local model
        embeddings = self.model.encode(input, convert_to_numpy=True, show_progress_bar=False)
        return embeddings.tolist()

_embedding_fn = None

def get_chroma_client():
    """Create a persistent ChromaDB client."""
    return chromadb.PersistentClient(path=str(config.DB_DIR))

def get_collection():
    """Get or create the default collection in ChromaDB."""
    global _embedding_fn
    client = get_chroma_client()
    if _embedding_fn is None:
        _embedding_fn = LocalSentenceTransformerEmbeddingFunction()
    return client.get_or_create_collection(
        name="secureops_rag",
        embedding_function=_embedding_fn,
        metadata={"hnsw:space": "cosine"}
    )

def build_vector_store(chunks: list):
    """Build the ChromaDB collection from a list of processed chunks."""
    collection = get_collection()
    
    print(f"Adding {len(chunks)} chunks to vector store...")
    documents = []
    metadatas = []
    ids = []
    
    for i, chunk in enumerate(chunks):
        documents.append(chunk["content"])
        
        # ChromaDB metadata must have primitive types (string, int, float, bool)
        # Lists must be converted to strings or dropped
        meta = chunk["metadata"].copy()
        
        # Convert any list value to a comma-separated string
        for k, v in meta.items():
            if isinstance(v, list):
                meta[k] = ", ".join(v)
            elif v is None:
                meta[k] = "None"
                
        metadatas.append(meta)
        ids.append(f"chunk_{meta['source_id']}_{i}")
        
    # Chroma handles batching automatically or we can add in batches of 500
    batch_size = 500
    for j in range(0, len(documents), batch_size):
        end = min(j + batch_size, len(documents))
        print(f"Indexing batch {j} to {end}...")
        collection.add(
            documents=documents[j:end],
            metadatas=metadatas[j:end],
            ids=ids[j:end]
        )
        
    print("Vector database build complete.")

def query_vector_store(query_text: str, top_k: int = config.RETRIEVAL_TOP_K, filter_dict: dict = None) -> list:
    """Query the vector database with optional metadata filtering."""
    collection = get_collection()
    
    # Map filters to Chroma format if provided
    # Chroma filter syntax: {"vendor": "Siemens"} or {"$and": [{"vendor": "Siemens"}, {"source_type": "advisory"}]}
    where_clause = None
    if filter_dict:
        active_filters = {k: v for k, v in filter_dict.items() if v is not None and v != "Unknown"}
        if len(active_filters) == 1:
            where_clause = active_filters
        elif len(active_filters) > 1:
            where_clause = {"$and": [{k: v} for k, v in active_filters.items()]}
            
    results = collection.query(
        query_texts=[query_text],
        n_results=top_k,
        where=where_clause
    )
    
    # Reformat output
    formatted_results = []
    if results and results["documents"]:
        docs = results["documents"][0]
        metas = results["metadatas"][0]
        ids = results["ids"][0]
        distances = results["distances"][0] if "distances" in results else [0.0] * len(docs)
        
        for doc, meta, cid, dist in zip(docs, metas, ids, distances):
            formatted_results.append({
                "content": doc,
                "metadata": meta,
                "id": cid,
                "distance": dist,
                "score": 1 - dist  # Cosine similarity score
            })
            
    return formatted_results
