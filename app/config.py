import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Base Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
EVAL_DATA_DIR = DATA_DIR / "eval"
DB_DIR = BASE_DIR / "db_storage"

# Create directories if they do not exist
for path in [RAW_DATA_DIR, PROCESSED_DATA_DIR, EVAL_DATA_DIR, DB_DIR]:
    path.mkdir(parents=True, exist_ok=True)

# API Keys
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
HF_TOKEN = os.getenv("HF_TOKEN")

# LLM provider selection. "gemini" (default) or "groq". Groq has a generous free
# tier, which lets us run the FULL evaluation (answer + groundedness judge)
# without exhausting Gemini's ~20 requests/day cap. Set LLM_PROVIDER=groq in .env
# (plus GROQ_API_KEY) to switch. If LLM_PROVIDER is unset but only GROQ_API_KEY is
# present, we auto-select Groq.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq" if (GROQ_API_KEY and not GEMINI_API_KEY) else "gemini").lower()

# RAG Configurations
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# On this key, Gemini-branded models share a low per-model free-tier cap
# (~20 requests/day/model); gemini-2.0-flash returns limit:0 (no free quota).
# "gemini-flash-lite-latest" is the most generous usable free model here.
GEMINI_MODEL_NAME = "gemini-flash-lite-latest"
# Groq free-tier model. llama-3.3-70b-versatile is high quality; switch to
# llama-3.1-8b-instant for higher rate limits if needed.
GROQ_MODEL_NAME = os.getenv("GROQ_MODEL_NAME", "llama-3.3-70b-versatile")

# LLM-as-judge model for the groundedness check. The judge must belong to the
# ACTIVE provider, so the default is provider-aware:
#   - Groq:   8B judges the 70B answer model — different model removes the
#             self-evaluation bias of a model grading its own output, and is cheap.
#   - Gemini: reuse flash-lite (the only reliably-free model on the AI Studio free
#             tier); a separate judge model would 404 or exhaust the per-model quota.
if LLM_PROVIDER == "gemini":
    JUDGE_MODEL_NAME = os.getenv("JUDGE_MODEL_NAME", "gemini-flash-lite-latest")
else:
    JUDGE_MODEL_NAME = os.getenv("JUDGE_MODEL_NAME", "llama-3.1-8b-instant")

# Delay (seconds) between evaluation queries to stay under the free-tier
# requests-per-minute limit. Groq's free tier is fast with a high RPM, so a short
# delay is enough; raise this if you hit 429s (especially on Gemini).
EVAL_REQUEST_DELAY_SECONDS = 7

# The LLM-as-a-judge grounding check doubles API calls per query. On Groq's
# generous free tier we can keep it ON for the full evaluation to measure
# faithfulness. Set to False if running the eval on Gemini's ~20/day cap.
EVAL_GROUNDING_CHECK = True

# Search configurations
RETRIEVAL_TOP_K = 5
RRF_K = 60

# Resource / abuse limits. Reject pathologically long queries before any
# retrieval or LLM call (basic DoS / free-tier quota-abuse mitigation).
MAX_QUERY_CHARS = 2000

# Cross-encoder reranking. When enabled, the top RERANK_CANDIDATES fused results
# are re-scored by a cross-encoder and the best top_k are returned. Kept behind a
# flag so we can measure its effect in the baseline-vs-final evaluation and only
# keep it if it helps. Local model, no API quota cost.
USE_RERANKER = True
RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RERANK_CANDIDATES = 20

# Severity Levels
SEVERITIES = ["Critical", "High", "Medium", "Low", "Unknown"]

# Question Classes
QUESTION_CLASSES = [
    "nist_guidance",
    "cisa_advisory_summary",
    "mitre_attack_ics",
    "comparison",
    "company_private_unanswerable",
    "out_of_scope",
    "ambiguous"
]
