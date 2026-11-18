from src.classify import Alternative, Classification, fallback
from src.ingest import normalise
from src.retrieve import Passage
from src.route import AUTO_RESPOND, ESCALATE, decide

TICKET = normalise({"ticket_id": "T-1", "channel": "chat", "body": "429 errors", "received_at": "2026-03-14T09:22:00Z"})
PASSAGE = Passage(passage_id="DOC-API-001#resolution", doc_id="DOC-API-001", title="Rate limits", section="resolution", text="...", score=0.7)
CONFIDENT = Classification(
    intent="rate_limit", confidence=0.97, never_auto_risk=0.01,
    alternatives=[Alternative(value="quota_or_overage", confidence=0.02)],
)


def test_confident_ticket_with_documentation_is_answered():
    assert decide(TICKET, CONFIDENT, [PASSAGE], auto_respond_allowed=True).action == AUTO_RESPOND


def test_same_input_gives_same_decision():
    first = decide(TICKET, CONFIDENT, [PASSAGE], auto_respond_allowed=True)
    second = decide(TICKET, CONFIDENT, [PASSAGE], auto_respond_allowed=True)
    assert first == second


def test_low_confidence_escalates():
    unsure = CONFIDENT.model_copy(update={"confidence": 0.55})
    assert decide(TICKET, unsure, [PASSAGE], auto_respond_allowed=True).rule == "low_confidence"


def test_never_auto_intent_escalates_even_when_confident():
    security = CONFIDENT.model_copy(update={"intent": "security_incident", "confidence": 0.99})
    assert decide(TICKET, security, [PASSAGE], auto_respond_allowed=True).rule == "never_auto_intent"


def test_possible_never_auto_ticket_escalates():
    risky = CONFIDENT.model_copy(update={"never_auto_risk": 0.15})
    assert decide(TICKET, risky, [PASSAGE], auto_respond_allowed=True).rule == "never_auto_risk"


def test_no_documentation_escalates():
    assert decide(TICKET, CONFIDENT, [], auto_respond_allowed=True).rule == "no_documentation"


def test_missing_confidence_is_not_treated_as_high():
    missing = CONFIDENT.model_copy(update={"confidence": None})
    assert decide(TICKET, missing, [PASSAGE], auto_respond_allowed=True).rule == "no_confidence"


def test_classifier_fallback_escalates():
    assert decide(TICKET, fallback("boom"), [PASSAGE], auto_respond_allowed=True).action == ESCALATE


def test_kill_switch_escalates_everything():
    assert decide(TICKET, CONFIDENT, [PASSAGE], auto_respond_allowed=False).rule == "kill_switch"


def test_unreadable_ticket_escalates():
    empty = normalise({"ticket_id": "T-2", "channel": "chat", "body": "", "received_at": "2026-03-14T09:22:00Z"})
    assert decide(empty, CONFIDENT, [PASSAGE], auto_respond_allowed=True).rule == "unreadable_ticket"


def test_reason_is_plain_language():
    reason = decide(TICKET, CONFIDENT, [PASSAGE], auto_respond_allowed=True).reason
    assert "rate_limit" in reason and "97%" in reason
