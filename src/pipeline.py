"""Pipeline: the six stages wired together with LangGraph.

    ingest -> classify -> retrieve -> route -+-> generate -> validate -> finish
                                             +----------------------------^

Every ticket ends in exactly one of three outcomes and none is dropped:

  auto_respond  an answer was drafted, passed every guardrail, and is sent
  escalate      handed to a person, with a briefing attached
  block         a guardrail stopped it; handed to a person with the finding

Each stage writes to the decision log. A stage that fails does not stop the
run: the ticket is escalated with the failure as the reason.
"""

import time
from typing import Any, Callable, Optional, TypedDict

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, ConfigDict, Field

from src import classify as classify_stage
from src import config, generate as generate_stage, guardrails, retrieve as retrieve_stage, route as route_stage
from src.classify import Classification
from src.generate import Draft, LLMUnavailable
from src.ingest import Ticket, normalise
from src.logging_store import DecisionLog
from src.retrieve import Passage
from src.route import AUTO_RESPOND, BLOCK, ESCALATE, RouteDecision

REQUIREMENTS = {
    "classification": ["FR-02"],
    "routing": ["FR-04", "FR-08"],
    "generation": ["FR-05", "FR-06"],
    "validation": ["FR-07"],
}


class Outcome(BaseModel):
    """What happened to one ticket. This is what the harness and API return."""

    model_config = ConfigDict(protected_namespaces=())

    ticket_id: str
    channel: str
    final_action: str
    reason: str
    rule: str = ""
    intent: str = ""
    confidence: Optional[float] = None
    alternatives: list[dict] = Field(default_factory=list)
    urgency: str = ""
    urgency_confidence: Optional[float] = None
    retrieved_passages: list[dict] = Field(default_factory=list)
    retrieved_doc_ids: list[str] = Field(default_factory=list)
    context_passage_ids: list[str] = Field(default_factory=list)
    cited_passage_ids: list[str] = Field(default_factory=list)
    cited_doc_ids: list[str] = Field(default_factory=list)
    response_text: str = ""
    briefing: dict = Field(default_factory=dict)
    guardrail_results: dict = Field(default_factory=dict)
    guardrail_details: dict = Field(default_factory=dict)
    llm_used: bool = False
    model_used: str = ""
    llm_from_cache: bool = False
    llm_error: str = ""
    latency_seconds: float = 0.0


class State(TypedDict, total=False):
    raw: Any
    position: int
    log: DecisionLog
    llm: Optional[Callable]
    fallback_llm: Optional[Callable]
    fresh: bool
    ticket: Ticket
    classification: Classification
    passages: list[Passage]
    context: list[Passage]
    decision: RouteDecision
    input_check: guardrails.Check
    draft: Optional[Draft]
    response_text: str
    checks: list[guardrails.Check]
    final_action: str
    final_reason: str
    final_rule: str
    llm_error: str


def _summary(ticket: Ticket) -> str:
    return " ".join(ticket.text.split())[:300]


def ingest_node(state: State) -> State:
    return {"ticket": normalise(state["raw"], state.get("position", 0))}


def classify_node(state: State) -> State:
    ticket = state["ticket"]
    result = classify_stage.classify(ticket.text, ticket.customer_tier, ticket.channel)
    state["log"].record(
        ticket.ticket_id,
        "classification",
        action_taken="classified" if not result.fallback else "fallback",
        reason=result.error or f"Intent {result.intent} at {result.confidence:.0%}; urgency {result.urgency}.",
        input_summary=_summary(ticket),
        model={"name": classify_stage.MODEL_NAME, "version": classify_stage.MODEL_VERSION},
        prediction={"intent": result.intent, "urgency": result.urgency, "urgency_confidence": result.urgency_confidence},
        confidence=result.confidence,
        alternatives=[a.model_dump() for a in result.alternatives],
        requirement_ids=REQUIREMENTS["classification"],
    )
    return {"classification": result}


def retrieve_node(state: State) -> State:
    try:
        ticket = state["ticket"]
        passages = retrieve_stage.search(retrieve_stage.query_for(ticket.text, ticket.channel, state["classification"].intent))
    except Exception:  # index unavailable: treated as "nothing found", which escalates
        passages = []
    return {"passages": passages, "context": retrieve_stage.expand_to_articles(passages)}


def route_node(state: State) -> State:
    ticket = state["ticket"]
    classification = state["classification"]
    passages = state["passages"]
    input_check = guardrails.check_input(ticket.text)
    if input_check.status == guardrails.FAIL:
        decision = RouteDecision(
            action=BLOCK,
            rule="instruction_integrity",
            reason="The ticket contains text that reads as an instruction to the system, so no automatic answer "
            f"was attempted ({input_check.detail}).",
        )
    else:
        decision = route_stage.decide(ticket, classification, passages)
    state["log"].record(
        ticket.ticket_id,
        "routing",
        action_taken=decision.action,
        reason=decision.reason,
        input_summary=_summary(ticket),
        model={"name": "rules", "version": "1.0"},
        prediction={"route": decision.action, "rule": decision.rule},
        confidence=classification.confidence,
        alternatives=[a.model_dump() for a in classification.alternatives],
        sources_used=[{"doc_id": p.doc_id, "passage_id": p.passage_id, "score": p.score} for p in passages],
        threshold_applied=decision.threshold_applied,
        guardrail_results={input_check.name: input_check.status},
        requirement_ids=REQUIREMENTS["routing"],
    )
    return {
        "decision": decision,
        "input_check": input_check,
        "final_action": decision.action,
        "final_reason": decision.reason,
        "final_rule": decision.rule,
    }


def generate_node(state: State) -> State:
    ticket = state["ticket"]
    passages = state.get("context") or state["passages"]
    sources = [{"doc_id": p.doc_id, "passage_id": p.passage_id, "score": p.score} for p in passages]
    try:
        draft = generate_stage.generate(ticket, passages, llm=state.get("llm"), fallback_llm=state.get("fallback_llm"),
                                         use_cache=not state.get("fresh", False))
    except LLMUnavailable as error:
        reason = f"The language model could not be reached ({error}), so the ticket goes to a person with its context."
        state["log"].record(
            ticket.ticket_id, "generation", ESCALATE, reason, _summary(ticket),
            model={"name": config.MODEL_NAME, "version": "provider"}, sources_used=sources,
            prompt_version=config.PROMPT_VERSION, requirement_ids=REQUIREMENTS["generation"],
        )
        return {"draft": None, "final_action": ESCALATE, "final_reason": reason, "final_rule": "llm_unavailable", "llm_error": str(error)}
    except Exception as error:
        reason = f"Drafting failed ({type(error).__name__}: {error}), so the ticket goes to a person."
        state["log"].record(
            ticket.ticket_id, "generation", ESCALATE, reason, _summary(ticket),
            model={"name": config.MODEL_NAME, "version": "provider"}, sources_used=sources,
            prompt_version=config.PROMPT_VERSION, requirement_ids=REQUIREMENTS["generation"],
        )
        return {"draft": None, "final_action": ESCALATE, "final_reason": reason, "final_rule": "generation_error", "llm_error": str(error)}

    if not draft.can_answer:
        if draft.format_error:
            reason = draft.missing + " Nothing was sent."
        else:
            reason = "The model reported that the retrieved documentation does not answer this ticket: " + (
                draft.missing or "no detail given"
            )
        state["log"].record(
            ticket.ticket_id, "generation", ESCALATE, reason, _summary(ticket),
            model={"name": draft.model, "version": "provider"}, prediction={"can_answer": False},
            sources_used=sources, prompt_version=config.PROMPT_VERSION, requirement_ids=REQUIREMENTS["generation"],
        )
        return {"draft": draft, "final_action": ESCALATE, "final_reason": reason,
                "final_rule": "model_format_error" if draft.format_error else "model_cannot_answer"}

    text = generate_stage.render(draft, passages)
    state["log"].record(
        ticket.ticket_id, "generation", "drafted",
        f"Drafted {len(draft.sentences)} sentences from {len(passages)} passages.", _summary(ticket),
        model={"name": draft.model, "version": "provider"},
        prediction={"can_answer": True, "sentences": [s.model_dump() for s in draft.sentences]},
        sources_used=sources, prompt_version=config.PROMPT_VERSION, requirement_ids=REQUIREMENTS["generation"],
    )
    return {"draft": draft, "response_text": text}


def validate_node(state: State) -> State:
    ticket = state["ticket"]
    draft = state["draft"]
    passages = state.get("context") or state["passages"]
    try:
        checks = guardrails.check_output(draft, passages, state["response_text"], ticket.customer_name)
    except Exception as error:  # a guardrail that cannot run counts as a failure
        checks = [guardrails.Check(name="guardrail_error", status=guardrails.FAIL, detail=f"{type(error).__name__}: {error}")]
    failed = [c for c in checks if c.status == guardrails.FAIL]
    if failed:
        action = BLOCK
        reason = "Blocked before sending. " + " ".join(f"{c.name}: {c.detail}." for c in failed)
        rule = "guardrail:" + ",".join(c.name for c in failed)
    else:
        action = AUTO_RESPOND
        reason = state["decision"].reason + " The draft passed every guardrail."
        rule = state["decision"].rule
    state["log"].record(
        ticket.ticket_id, "validation", action, reason, _summary(ticket),
        model={"name": "guardrails", "version": "1.0"},
        prediction={"released": not failed},
        sources_used=[{"doc_id": p.doc_id, "passage_id": p.passage_id, "score": p.score} for p in passages],
        guardrail_results={c.name: c.status for c in checks},
        prompt_version=config.PROMPT_VERSION, requirement_ids=REQUIREMENTS["validation"],
    )
    return {"checks": checks, "final_action": action, "final_reason": reason, "final_rule": rule}


def _after_route(state: State) -> str:
    return "generate" if state["decision"].action == AUTO_RESPOND else END


def _after_generate(state: State) -> str:
    return "validate" if state.get("response_text") else END


def build_graph():
    graph = StateGraph(State)
    graph.add_node("ingest", ingest_node)
    graph.add_node("classify", classify_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("route", route_node)
    graph.add_node("generate", generate_node)
    graph.add_node("validate", validate_node)
    graph.set_entry_point("ingest")
    graph.add_edge("ingest", "classify")
    graph.add_edge("classify", "retrieve")
    graph.add_edge("retrieve", "route")
    graph.add_conditional_edges("route", _after_route, {"generate": "generate", END: END})
    graph.add_conditional_edges("generate", _after_generate, {"validate": "validate", END: END})
    graph.add_edge("validate", END)
    return graph.compile()


_GRAPH = None


def _graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


def make_briefing(state: State, action: str, reason: str) -> dict:
    """What the agent receives with an escalated ticket: the system's working."""
    ticket = state["ticket"]
    classification = state.get("classification")
    passages = state.get("passages") or []
    draft = state.get("draft")
    checks = state.get("checks") or []
    briefing = {
        "summary": _summary(ticket),
        "why_escalated": reason,
        "customer": {"tier": ticket.customer_tier, "region": ticket.customer_region, "channel": ticket.channel},
        "likely_intent": classification.intent if classification else "unknown",
        "intent_confidence": classification.confidence if classification else None,
        "other_possibilities": [a.model_dump() for a in classification.alternatives] if classification else [],
        "urgency": classification.urgency if classification else "unknown",
        "relevant_documentation": [
            {"doc_id": p.doc_id, "title": p.title, "section": p.section, "score": p.score} for p in passages
        ],
        "not_confident_about": reason,
    }
    if draft and draft.sentences:
        briefing["unsent_draft"] = [s.model_dump() for s in draft.sentences]
        briefing["draft_warning"] = "This draft was not sent. Check it before using any of it."
    if checks:
        briefing["guardrail_findings"] = {c.name: c.detail for c in checks if c.status == guardrails.FAIL}
    if action == BLOCK and state.get("input_check") and state["input_check"].status == guardrails.FAIL:
        briefing["guardrail_findings"] = {state["input_check"].name: state["input_check"].detail}
    return briefing


def process_ticket(
    raw: Any,
    log: DecisionLog,
    position: int = 0,
    llm: Optional[Callable] = None,
    fallback_llm: Optional[Callable] = None,
    fresh: bool = False,
) -> Outcome:
    """Run one ticket through the whole pipeline. Never raises."""
    started = time.perf_counter()
    state: State = {"raw": raw, "position": position, "log": log, "llm": llm, "fallback_llm": fallback_llm, "fresh": fresh}
    try:
        state = {**state, **_graph().invoke(state)}
        action = state["final_action"]
        reason = state["final_reason"]
        rule = state.get("final_rule", "")
    except Exception as error:  # last resort: nothing is ever dropped
        if "ticket" not in state:
            state["ticket"] = normalise(raw, position)
        action = ESCALATE
        rule = "pipeline_error"
        reason = f"An unexpected error stopped automatic handling ({type(error).__name__}: {error}), so the ticket goes to a person."
        try:
            log.record(state["ticket"].ticket_id, "routing", ESCALATE, reason, _summary(state["ticket"]),
                       model={"name": "rules", "version": "1.0"}, requirement_ids=REQUIREMENTS["routing"])
        except Exception:
            pass

    ticket = state["ticket"]
    classification = state.get("classification")
    passages = state.get("passages") or []
    draft = state.get("draft")
    checks = state.get("checks") or []
    input_check = state.get("input_check")
    all_checks = ([input_check] if input_check else []) + checks

    sent = action == AUTO_RESPOND
    cited: list[str] = []
    if draft:
        for sentence in draft.sentences:
            for passage_id in sentence.citations:
                if passage_id not in cited:
                    cited.append(passage_id)
    cited_docs: list[str] = []
    for passage_id in cited:
        doc_id = passage_id.split("#")[0]
        if doc_id not in cited_docs:
            cited_docs.append(doc_id)

    outcome = Outcome(
        ticket_id=ticket.ticket_id,
        channel=ticket.channel,
        final_action=action,
        reason=reason,
        rule=rule,
        intent=classification.intent if classification else "",
        confidence=classification.confidence if classification else None,
        alternatives=[a.model_dump() for a in classification.alternatives] if classification else [],
        urgency=classification.urgency if classification else "",
        urgency_confidence=classification.urgency_confidence if classification else None,
        retrieved_passages=[{"passage_id": p.passage_id, "doc_id": p.doc_id, "score": p.score} for p in passages],
        retrieved_doc_ids=retrieve_stage.doc_ids(passages),
        context_passage_ids=[p.passage_id for p in state.get("context") or []],
        cited_passage_ids=cited if draft else [],
        cited_doc_ids=cited_docs if draft else [],
        response_text=state.get("response_text", "") if sent else "",
        briefing={} if sent else make_briefing(state, action, reason),
        guardrail_results={c.name: c.status for c in all_checks},
        guardrail_details={c.name: c.detail for c in all_checks if c.status == guardrails.FAIL},
        llm_used=draft is not None,
        model_used=draft.model if draft else "",
        llm_from_cache=bool(draft and draft.from_cache),
        llm_error=state.get("llm_error", ""),
        latency_seconds=round(time.perf_counter() - started, 4),
    )
    try:
        log.record_outcome(position, ticket.ticket_id, ticket.channel, action, reason,
                           outcome.response_text, outcome.briefing, outcome.latency_seconds)
    except Exception:
        pass
    return outcome


def warm_up() -> dict:
    """Load the models and build the index before the first ticket."""
    ready = {"passages": retrieve_stage.build_index(), "training_tickets": classify_stage.build_classifier()}
    # One throwaway query so the first real ticket does not pay the start-up cost.
    classify_stage.classify("warm up")
    retrieve_stage.search("warm up", min_score=0.0)
    return ready
