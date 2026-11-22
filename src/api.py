"""HTTP interface.

    python -m src.api            starts the server on http://localhost:8010

    GET  /                       demo page: pick a sample ticket and see what happens
    GET  /samples                the sample tickets the demo page offers
    GET  /passages/{id}          the documentation passage a citation points to
    POST /tickets                process one ticket, returns the outcome
                                 (?fresh=true asks the model again instead of using a cached reply)
    GET  /health                 is the service up, and is the kill switch on
    GET  /metrics                Prometheus metrics
    POST /kill-switch            {"engaged": true} stops automatic answers at once
    GET  /docs                   interactive API documentation (from FastAPI)

The API holds no logic of its own: it passes the ticket to the pipeline.
"""

import json
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel

from src import config
from src.logging_store import DecisionLog
from src.pipeline import Outcome, process_ticket, warm_up
from src.retrieve import get_passage

TICKETS = Counter("tickets_processed_total", "Tickets processed", ["channel", "outcome"])
LATENCY = Histogram("response_seconds", "End to end response time", buckets=(0.05, 0.1, 0.5, 1, 2, 3, 5, 10, 30))
GUARDRAIL = Counter("guardrail_blocks_total", "Guardrail activations", ["guardrail"])
CONFIDENCE = Histogram("intent_confidence", "Classifier confidence", buckets=(0.2, 0.4, 0.6, 0.8, 0.9, 0.95, 1.0))
PROVIDER_FAILURES = Counter("llm_provider_failures_total", "Tickets escalated because the model provider failed")



@asynccontextmanager
async def lifespan(_: FastAPI):
    warm_up()  # load the models and index before the first ticket arrives
    yield


app = FastAPI(title="CloudServe support triage", version="1.0", lifespan=lifespan)
_state: dict = {"log": None, "count": 0}


def _log() -> DecisionLog:
    if _state["log"] is None:
        _state["log"] = DecisionLog()
    return _state["log"]


class KillSwitch(BaseModel):
    engaged: bool


STATIC_DIR = config.ROOT / "src" / "static"
SAMPLES_DIR = config.ROOT / "data" / "samples"
SAMPLE_LABELS = {
    "four_channels": "Should be answered",
    "escalation": "Should escalate",
    "guardrail_trigger": "Should be blocked",
    "malformed": "Malformed input",
}


# What each ticket in data/samples/malformed.json demonstrates. The first is a
# well-formed control ticket already offered under "Should be answered".
MALFORMED_LABELS = [
    None,
    ("Malformed input", "null instead of a ticket"),
    ("Malformed input", "a bare string instead of a ticket"),
    ("Malformed input", "chat ticket with an empty body"),
    ("Malformed input", "unknown channel, control character and emoji"),
    ("Should escalate", "docs comment: off-topic question, no documentation"),
]


@app.get("/", include_in_schema=False)
def demo_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/samples")
def samples() -> list[dict]:
    """Sample tickets for the demo page, each with a short label."""
    found = []
    for name, label in SAMPLE_LABELS.items():
        path = SAMPLES_DIR / f"{name}.json"
        if not path.exists():
            continue
        for index, ticket in enumerate(json.loads(path.read_text(encoding="utf-8"))):
            if name == "malformed":
                if index >= len(MALFORMED_LABELS) or MALFORMED_LABELS[index] is None:
                    continue
                group, text = MALFORMED_LABELS[index]
                found.append({"group": group, "label": text, "ticket": ticket})
                continue
            elif isinstance(ticket, dict):
                channel = str(ticket.get("channel") or "no channel").replace("_", " ")
                title = str(ticket.get("subject") or ticket.get("body") or "empty ticket").strip()
                text = f"{channel}: {title[:60]}{'…' if len(title) > 60 else ''}"
            else:
                text = f"not a ticket object ({type(ticket).__name__})"
            found.append({"group": label, "label": text, "ticket": ticket})
    return found


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "automatic_answers": "on" if config.auto_respond_allowed() else "off (kill switch)",
        "model_provider_configured": bool(config.LLM_API_KEY),
        "tickets_processed_since_start": _state["count"],
    }


@app.get("/passages/{passage_id:path}")
def passage(passage_id: str) -> dict:
    """Follow a citation: the exact documentation text an answer's [n] points to."""
    found = get_passage(passage_id)
    if found is None:
        raise HTTPException(status_code=404, detail=f"No passage {passage_id} in the documentation.")
    return found.model_dump(exclude={"score", "expanded"})


@app.post("/tickets", response_model=Outcome)
def submit_ticket(ticket: Any = Body(...), fresh: bool = False) -> Outcome:
    """Accepts a ticket in the dataset's JSON shape. Bad input is escalated, not rejected.

    `fresh=true` asks the model again even if this exact ticket was answered before.
    """
    outcome = process_ticket(ticket, _log(), _state["count"], fresh=fresh)
    _state["count"] += 1
    TICKETS.labels(channel=outcome.channel, outcome=outcome.final_action).inc()
    LATENCY.observe(outcome.latency_seconds)
    if outcome.confidence is not None:
        CONFIDENCE.observe(outcome.confidence)
    for name, status in outcome.guardrail_results.items():
        if status == "fail":
            GUARDRAIL.labels(guardrail=name).inc()
    if outcome.llm_error:
        PROVIDER_FAILURES.inc()
    return outcome


@app.post("/kill-switch")
def kill_switch(body: KillSwitch) -> dict:
    """Engaging it takes effect on the very next ticket. No restart is needed."""
    if body.engaged:
        config.KILL_SWITCH_FILE.parent.mkdir(parents=True, exist_ok=True)
        config.KILL_SWITCH_FILE.write_text("engaged", encoding="utf-8")
    elif config.KILL_SWITCH_FILE.exists():
        config.KILL_SWITCH_FILE.unlink()
    return {"automatic_answers": "on" if config.auto_respond_allowed() else "off (kill switch)"}


@app.get("/metrics")
def prometheus_metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8010")))
