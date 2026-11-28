"""Settings. Every value can be overridden from the environment or .env.

The thresholds here were chosen from the development tickets with
`python -m evaluation.tune`; the reasoning is in docs/decisions.md.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _path(name: str, default: str) -> Path:
    value = Path(os.getenv(name, default))
    return value if value.is_absolute() else ROOT / value


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


# --- data and storage -------------------------------------------------------
DOCS_PATH = _path("DOCS_PATH", "data/documentation.json")
TRAIN_TICKETS_PATH = _path("TRAIN_TICKETS_PATH", "data/development_tickets.json")
STORAGE_DIR = _path("STORAGE_DIR", "storage")
CHROMA_PATH = _path("CHROMA_PATH", "storage/chroma")
DECISIONS_DB = _path("DECISIONS_DB", "storage/decisions.db")
LLM_CACHE_DIR = _path("LLM_CACHE_DIR", "storage/llm_cache")
CLASSIFIER_PATH = _path("CLASSIFIER_PATH", "storage/classifier.pkl")
KILL_SWITCH_FILE = _path("KILL_SWITCH_FILE", "storage/KILL_SWITCH")

# --- models -----------------------------------------------------------------
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# Any OpenAI-compatible provider works. The first key found wins.
_PROVIDERS = (
    ("LLM_API_KEY", os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")),
    ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1"),
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1"),
)
LLM_API_KEY = ""
LLM_BASE_URL = ""
for _name, _url in _PROVIDERS:
    _key = os.getenv(_name, "").strip()
    if _key and _key != "your_key_here":
        LLM_API_KEY, LLM_BASE_URL = _key, _url
        break

MODEL_NAME = os.getenv("MODEL_NAME", "nvidia/nemotron-3.5-super-vl:free")
LLM_TIMEOUT_SECONDS = _float("LLM_TIMEOUT_SECONDS", 30)
LLM_MAX_RETRIES = _int("LLM_MAX_RETRIES", 3)
LLM_CACHE_ENABLED = os.getenv("LLM_CACHE_ENABLED", "true").lower() == "true"
# The free models are reasoning models: their hidden reasoning counts against
# this limit. At 1,500 some replies were cut off mid-JSON or came back empty.
LLM_MAX_TOKENS = _int("LLM_MAX_TOKENS", 4000)
# A second free model, tried once when the main one fails or replies in the
# wrong shape. Empty string turns the fallback off.
FALLBACK_MODEL_NAME = os.getenv("FALLBACK_MODEL_NAME", "nvidia/nemotron-3.5-lightning:free")

# --- routing ----------------------------------------------------------------
# Below this classifier confidence the ticket goes to a person.
CONFIDENCE_THRESHOLD = _float("CONFIDENCE_THRESHOLD", 0.80)
# If the classifier gives this much probability, in total, to the classes
# that must never be auto-answered, the ticket goes to a person.
NEVER_AUTO_RISK_THRESHOLD = _float("NEVER_AUTO_RISK_THRESHOLD", 0.10)
# A passage scoring below this is treated as not relevant and is dropped.
RELEVANCE_THRESHOLD = _float("RELEVANCE_THRESHOLD", 0.40)
RETRIEVAL_TOP_K = _int("RETRIEVAL_TOP_K", 5)
# The model sees every section of the best-matching articles, not only the
# sections that cleared the threshold. Routing still uses the matched sections.
CONTEXT_ARTICLES = _int("CONTEXT_ARTICLES", 2)

# Policy: these intents are never answered automatically.
#   security_incident  - support policy is to escalate every time (interview 2)
#   compliance_request - has to be explainable to an auditor (interview 1)
#   feature_request    - there is no documentation to answer from (interview 4)
#   unclear_request    - answering a question nobody asked is the failure mode
NEVER_AUTO_INTENTS = (
    "security_incident",
    "compliance_request",
    "feature_request",
    "unclear_request",
)
FALLBACK_INTENT = "unclear_request"

# --- guardrails -------------------------------------------------------------
# How a sentence is checked against the passages it cites. Both methods also
# require every number in the sentence to appear in a cited passage.
#   overlap     at least GROUNDING_MIN_OVERLAP of its meaningful words appear there
#   entailment  a local inference model says a cited passage entails it
# The trade-off between them is measured in evaluation/results/adversarial/report.md.
GROUNDING_METHOD = os.getenv("GROUNDING_METHOD", "overlap").strip().lower()
GROUNDING_MIN_OVERLAP = _float("GROUNDING_MIN_OVERLAP", 0.5)
ENTAILMENT_MODEL = os.getenv("ENTAILMENT_MODEL", "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli")
ENTAILMENT_MIN_SCORE = _float("ENTAILMENT_MIN_SCORE", 0.02)

# --- kill switch ------------------------------------------------------------
AUTO_RESPOND_ENABLED = os.getenv("AUTO_RESPOND_ENABLED", "true").lower() == "true"

PROMPT_VERSION = "PR-01 v2.0"
PROMPT_FILE = ROOT / "prompts" / "build" / "answer_v2.md"


def auto_respond_allowed() -> bool:
    """False as soon as the env flag is off or the kill switch file exists.

    The file is checked on every ticket, so creating it stops automatic
    answers immediately with no restart and no deployment.
    """
    return AUTO_RESPOND_ENABLED and not KILL_SWITCH_FILE.exists()
