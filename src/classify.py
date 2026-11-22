"""Classify: intent and urgency for a ticket, with a confidence for each.

Design decision. This is a small trained model (sentence embeddings into
logistic regression), not a language model call. It is free, takes
milliseconds, gives the same answer every time, and produces probabilities
that can be checked against how often it is actually right. It is trained on
the labelled development tickets the first time it is needed and saved to
storage/, so a clean checkout needs no separate training step.
"""

import json
import pickle
import re
from functools import lru_cache
from typing import Optional

from pydantic import BaseModel, Field

from src import config
from src.embedder import embed

MODEL_NAME = "minilm-logreg"
MODEL_VERSION = "1.1"


class Alternative(BaseModel):
    value: str
    confidence: float


class Classification(BaseModel):
    intent: str
    confidence: Optional[float] = Field(description="Probability the intent is right, 0 to 1.")
    alternatives: list[Alternative] = Field(default_factory=list, description="Runner-up intents.")
    never_auto_risk: float = Field(
        default=0.0, description="Total probability given to the never-auto-answer intents."
    )
    urgency: str = "medium"
    urgency_confidence: Optional[float] = None
    fallback: bool = Field(default=False, description="True when the classifier could not run.")
    error: str = ""


def fallback(error: str) -> Classification:
    """What is returned when classification is impossible. Always escalates."""
    return Classification(
        intent=config.FALLBACK_INTENT,
        confidence=0.0,
        never_auto_risk=1.0,
        urgency="high",
        urgency_confidence=0.0,
        fallback=True,
        error=error,
    )


URGENT_WORDS = re.compile(
    r"\b(production|prod|down|outage|all (of our )?users|data loss|lost data|urgent|asap|immediately|"
    r"critical|deadline|today|blocked|cannot (log|sign)|security|breach)\b",
    re.IGNORECASE,
)


def urgency_features(text: str, tier: str = "", channel: str = ""):
    """Extra urgency signals beside the embedding: plan, channel, urgent words, length.

    Cross-validated on the development tickets this raised urgency accuracy from
    49.8% to 51.4% (evaluation/cv.py). Urgency is still reported, not used for routing.
    """
    import numpy as np

    flags = [tier == v for v in ("standard", "business", "enterprise")]
    flags += [channel == v for v in ("email", "chat", "docs_comment", "forum")]
    words = len(URGENT_WORDS.findall(text or ""))
    return np.array(flags + [min(words, 3) / 3, len(text or "") > 400], dtype=float)


def train(tickets: list[dict]) -> dict:
    """Fit the intent and urgency models on labelled tickets."""
    import numpy as np
    from sklearn.linear_model import LogisticRegression

    texts = [f"{t.get('subject', '')}\n{t.get('body', '')}".strip() for t in tickets]
    vectors = embed(texts)
    intent_model = LogisticRegression(C=100, max_iter=5000)
    intent_model.fit(vectors, [t["labels"]["intent"] for t in tickets])
    extras = np.array([urgency_features(x, t.get("customer_tier", ""), t.get("channel", "")) for x, t in zip(texts, tickets)])
    urgency_model = LogisticRegression(C=1, max_iter=5000)
    urgency_model.fit(np.hstack([vectors, extras]), [t["labels"]["urgency"] for t in tickets])
    return {"intent": intent_model, "urgency": urgency_model, "trained_on": len(tickets), "version": MODEL_VERSION}


@lru_cache(maxsize=1)
def _models() -> dict:
    if config.CLASSIFIER_PATH.exists():
        try:
            models = pickle.loads(config.CLASSIFIER_PATH.read_bytes())
            if models.get("version") == MODEL_VERSION:
                return models
        except Exception:
            pass  # unreadable or from another library version: retrain below
    tickets = json.loads(config.TRAIN_TICKETS_PATH.read_text(encoding="utf-8"))
    models = train(tickets)
    config.CLASSIFIER_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.CLASSIFIER_PATH.write_bytes(pickle.dumps(models))
    return models


def build_classifier() -> int:
    """Train now rather than on the first ticket. Returns training set size."""
    return _models()["trained_on"]


def classify(text: str, tier: str = "", channel: str = "") -> Classification:
    """Never raises. A ticket that cannot be classified gets the fallback."""
    if not text or not text.strip():
        return fallback("ticket has no text to classify")
    try:
        models = _models()
        vector = embed([text])
        intent_probs = models["intent"].predict_proba(vector)[0]
        ranked = sorted(zip(models["intent"].classes_, intent_probs), key=lambda pair: -pair[1])
        import numpy as np

        urgency_input = np.hstack([vector, urgency_features(text, tier, channel)[None, :]])
        urgency_probs = models["urgency"].predict_proba(urgency_input)[0]
        urgency, urgency_conf = max(zip(models["urgency"].classes_, urgency_probs), key=lambda pair: pair[1])
    except Exception as error:  # model missing, corrupt, out of memory
        return fallback(f"classifier failed: {type(error).__name__}: {error}")

    risk = sum(float(p) for name, p in ranked if name in config.NEVER_AUTO_INTENTS)
    return Classification(
        intent=str(ranked[0][0]),
        confidence=round(float(ranked[0][1]), 4),
        alternatives=[Alternative(value=str(n), confidence=round(float(p), 4)) for n, p in ranked[1:4]],
        never_auto_risk=round(risk, 4),
        urgency=str(urgency),
        urgency_confidence=round(float(urgency_conf), 4),
    )
