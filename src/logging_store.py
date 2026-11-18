"""Decision log: every automated decision, written to SQLite.

Two tables.

  decisions  one row per stage per ticket (classification, routing,
             generation, validation), in the schema the governance
             framework asks for.
  outcomes   exactly one row per ticket processed: what finally happened,
             the text that would be sent or the briefing for the agent.

Coverage check: the number of `outcomes` rows for a run, and the number of
`routing` rows in `decisions`, must both equal the number of tickets in the
input file. `reconcile` does that count.
"""

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from src import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
    decision_id      TEXT PRIMARY KEY,
    run_id           TEXT NOT NULL,
    timestamp        TEXT NOT NULL,
    ticket_id        TEXT NOT NULL,
    stage            TEXT NOT NULL,
    input_summary    TEXT,
    model            TEXT,
    prediction       TEXT,
    confidence       REAL,
    alternatives     TEXT,
    sources_used     TEXT,
    threshold_applied REAL,
    action_taken     TEXT NOT NULL,
    reason           TEXT NOT NULL,
    guardrail_results TEXT,
    prompt_version   TEXT,
    requirement_ids  TEXT
);
CREATE TABLE IF NOT EXISTS outcomes (
    outcome_id       TEXT PRIMARY KEY,
    run_id           TEXT NOT NULL,
    position         INTEGER NOT NULL,
    timestamp        TEXT NOT NULL,
    ticket_id        TEXT NOT NULL,
    channel          TEXT,
    final_action     TEXT NOT NULL,
    reason           TEXT NOT NULL,
    response_text    TEXT,
    briefing         TEXT,
    latency_seconds  REAL
);
CREATE INDEX IF NOT EXISTS idx_decisions_run ON decisions (run_id, ticket_id);
CREATE INDEX IF NOT EXISTS idx_outcomes_run ON outcomes (run_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class DecisionLog:
    def __init__(self, path: Optional[Path] = None, run_id: Optional[str] = None):
        self.path = Path(path) if path else config.DECISIONS_DB
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id or uuid.uuid4().hex[:12]
        self.connection = sqlite3.connect(str(self.path), check_same_thread=False)
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    def record(
        self,
        ticket_id: str,
        stage: str,
        action_taken: str,
        reason: str,
        input_summary: str = "",
        model: Optional[dict] = None,
        prediction: Any = None,
        confidence: Optional[float] = None,
        alternatives: Optional[list] = None,
        sources_used: Optional[list] = None,
        threshold_applied: Optional[float] = None,
        guardrail_results: Optional[dict] = None,
        requirement_ids: Optional[list] = None,
        prompt_version: str = "",
    ) -> str:
        decision_id = uuid.uuid4().hex
        self.connection.execute(
            "INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                decision_id,
                self.run_id,
                now(),
                ticket_id,
                stage,
                input_summary[:300],
                json.dumps(model or {}),
                json.dumps(prediction),
                confidence,
                json.dumps(alternatives or []),
                json.dumps(sources_used or []),
                threshold_applied,
                action_taken,
                reason,
                json.dumps(guardrail_results or {}),
                prompt_version,
                json.dumps(requirement_ids or []),
            ),
        )
        self.connection.commit()
        return decision_id

    def record_outcome(
        self,
        position: int,
        ticket_id: str,
        channel: str,
        final_action: str,
        reason: str,
        response_text: str,
        briefing: dict,
        latency_seconds: float,
    ) -> None:
        self.connection.execute(
            "INSERT INTO outcomes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                uuid.uuid4().hex,
                self.run_id,
                position,
                now(),
                ticket_id,
                channel,
                final_action,
                reason,
                response_text,
                json.dumps(briefing),
                latency_seconds,
            ),
        )
        self.connection.commit()

    def reconcile(self, tickets_in_input: int) -> dict:
        """Count what was logged for this run against what was supposed to be."""
        cursor = self.connection.cursor()
        outcomes = cursor.execute("SELECT COUNT(*) FROM outcomes WHERE run_id=?", (self.run_id,)).fetchone()[0]
        routing = cursor.execute(
            "SELECT COUNT(*) FROM decisions WHERE run_id=? AND stage='routing'", (self.run_id,)
        ).fetchone()[0]
        total = cursor.execute("SELECT COUNT(*) FROM decisions WHERE run_id=?", (self.run_id,)).fetchone()[0]
        by_stage = dict(
            cursor.execute("SELECT stage, COUNT(*) FROM decisions WHERE run_id=? GROUP BY stage", (self.run_id,)).fetchall()
        )
        return {
            "run_id": self.run_id,
            "tickets_in_input": tickets_in_input,
            "outcomes_logged": outcomes,
            "routing_decisions_logged": routing,
            "decision_rows_total": total,
            "decision_rows_by_stage": by_stage,
            "reconciles": outcomes == tickets_in_input and routing == tickets_in_input,
        }

    def close(self) -> None:
        self.connection.close()
