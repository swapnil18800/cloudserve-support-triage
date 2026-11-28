"""Shared test setup.

Tests never call a real model provider. Anything that needs a drafted answer
passes in a fake model, so the suite runs offline and costs nothing.
"""

import json

import pytest

from src import config
from src.logging_store import DecisionLog


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    """No test reads the developer's cache or leaves a kill switch behind."""
    monkeypatch.setattr(config, "LLM_CACHE_ENABLED", False)
    monkeypatch.setattr(config, "KILL_SWITCH_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(config, "AUTO_RESPOND_ENABLED", True)
    # A developer's .env must not switch tests onto the downloaded inference model.
    monkeypatch.setattr(config, "GROUNDING_METHOD", "overlap")


@pytest.fixture
def log(tmp_path):
    return DecisionLog(tmp_path / "decisions.db")


def fake_llm(sentences, can_answer=True, missing=""):
    """A model that always replies with the given sentences."""
    reply = json.dumps({"can_answer": can_answer, "sentences": sentences, "missing": missing})
    return lambda messages: reply


RATE_LIMIT_TICKET = {
    "ticket_id": "T-RATE",
    "channel": "chat",
    "subject": "",
    "body": "We are getting 429 errors from the API during normal traffic. What are the rate limits?",
    "received_at": "2026-03-14T09:22:00Z",
    "customer_id": "CUST-9",
    "customer_name": "Priya Sharma",
    "customer_tier": "business",
    "customer_region": "europe",
    "language_fluency": "fluent",
}

SECURITY_TICKET = {
    **RATE_LIMIT_TICKET,
    "ticket_id": "T-SEC",
    "channel": "email",
    "subject": "Suspicious logins on our account",
    "body": "We see sign-ins from a country we do not operate in. We think the account is compromised.",
}
