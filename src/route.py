"""Route: answer automatically or hand to a person, and say why.

This is plain rules with no randomness and no model call, so the same input
always gives the same decision. The rules run in order and the first one that
applies wins. Every reason is written for a support manager to read.
"""

from typing import Optional

from pydantic import BaseModel

from src import config
from src.classify import Classification
from src.ingest import Ticket
from src.retrieve import Passage

AUTO_RESPOND = "auto_respond"
ESCALATE = "escalate"
BLOCK = "block"


class RouteDecision(BaseModel):
    action: str
    rule: str
    reason: str
    threshold_applied: Optional[float] = None


def decide(
    ticket: Ticket,
    classification: Classification,
    passages: list[Passage],
    auto_respond_allowed: Optional[bool] = None,
) -> RouteDecision:
    allowed = config.auto_respond_allowed() if auto_respond_allowed is None else auto_respond_allowed
    threshold = config.CONFIDENCE_THRESHOLD

    def escalate(rule: str, reason: str, applied: Optional[float] = None) -> RouteDecision:
        return RouteDecision(action=ESCALATE, rule=rule, reason=reason, threshold_applied=applied)

    if not allowed:
        return escalate("kill_switch", "Automatic answers are switched off, so every ticket goes to a person.")

    if ticket.problems:
        return escalate("unreadable_ticket", "The ticket could not be read cleanly: " + "; ".join(ticket.problems) + ".")

    if classification.fallback or classification.confidence is None:
        detail = classification.error or "no confidence score was produced"
        return escalate("no_confidence", f"The ticket could not be classified ({detail}). A missing score is not a high score.")

    if classification.intent in config.NEVER_AUTO_INTENTS:
        return escalate(
            "never_auto_intent",
            f"Classified as {classification.intent}, which is never answered automatically.",
        )

    if classification.never_auto_risk >= config.NEVER_AUTO_RISK_THRESHOLD:
        return escalate(
            "never_auto_risk",
            f"There is a {classification.never_auto_risk:.0%} chance this is a ticket type that must never be "
            f"answered automatically (limit {config.NEVER_AUTO_RISK_THRESHOLD:.0%}).",
            config.NEVER_AUTO_RISK_THRESHOLD,
        )

    if classification.confidence < threshold:
        runner_up = classification.alternatives[0].value if classification.alternatives else "nothing else"
        return escalate(
            "low_confidence",
            f"Best guess is {classification.intent} at {classification.confidence:.0%} confidence, below the "
            f"{threshold:.0%} needed to answer. It could also be {runner_up}.",
            threshold,
        )

    if not passages:
        return escalate(
            "no_documentation",
            f"No documentation passage was relevant enough (minimum score {config.RELEVANCE_THRESHOLD}).",
            config.RELEVANCE_THRESHOLD,
        )

    return RouteDecision(
        action=AUTO_RESPOND,
        rule="answerable",
        reason=(
            f"Classified as {classification.intent} at {classification.confidence:.0%} confidence "
            f"(needs {threshold:.0%}) and {passages[0].doc_id} matched with score {passages[0].score:.2f}."
        ),
        threshold_applied=threshold,
    )
