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
HF_TOKEN = os.getenv("HF_TOKEN")

# RAG Configurations
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# On this key, Gemini-branded models share a low per-model free-tier cap
# (~20 requests/day/model); gemini-2.0-flash returns limit:0 (no free quota).
# "gemini-flash-lite-latest" is the most generous usable free model here.
GEMINI_MODEL_NAME = "gemini-flash-lite-latest"

# Delay (seconds) between evaluation queries to stay under the free-tier
# requests-per-minute limit.
EVAL_REQUEST_DELAY_SECONDS = 5

# The LLM-as-a-judge grounding check doubles API calls per query. Keep it ON for
# the interactive app/demo, but OFF during bulk evaluation so the full test set
# fits inside the free-tier daily request cap (1 call/query instead of 2).
EVAL_GROUNDING_CHECK = False

# Search configurations
RETRIEVAL_TOP_K = 5
RRF_K = 60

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
