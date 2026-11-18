"""Ingest: turn a raw ticket from any channel into one internal Ticket.

Nothing here may raise on bad input. A ticket that cannot be read properly
still becomes a Ticket, with `problems` filled in, so that the router can
escalate it and the decision log can record it. Dropping a ticket silently
is the one thing this module must never do.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field

CHANNELS = ("email", "chat", "docs_comment", "forum")
UNKNOWN = "unknown"


class Ticket(BaseModel):
    """The single shape every later stage works with."""

    ticket_id: str
    channel: str = Field(description="email, chat, docs_comment, forum or unknown")
    subject: str = Field(description="Original subject. Empty for chat tickets.")
    body: str = Field(description="Original body text, unchanged apart from trimming.")
    text: str = Field(description="Subject and body joined. What classify and retrieve read.")
    received_at: Optional[datetime] = None
    customer_id: str = UNKNOWN
    customer_name: str = ""
    customer_tier: str = UNKNOWN
    customer_region: str = UNKNOWN
    language_fluency: str = UNKNOWN
    problems: list[str] = Field(
        default_factory=list,
        description="Why this ticket could not be read cleanly. Empty means fine.",
    )


def _as_text(value: Any) -> str:
    """Any value to a clean string. None, numbers and odd characters are all safe."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    text = str(value).replace("\x00", "")
    return text.strip()


def _as_time(value: Any) -> Optional[datetime]:
    text = _as_text(value)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def normalise(raw: Any, position: int = 0) -> Ticket:
    """Build a Ticket from one raw record. Never raises.

    `position` is the record's index in the input file. It is only used to
    invent an id for a record that arrived without one.
    """
    problems: list[str] = []

    if not isinstance(raw, dict):
        problems.append("ticket is not a JSON object")
        raw = {}

    ticket_id = _as_text(raw.get("ticket_id"))
    if not ticket_id:
        ticket_id = f"MISSING-ID-{position:04d}"
        problems.append("ticket_id missing")

    channel = _as_text(raw.get("channel")).lower()
    if channel not in CHANNELS:
        problems.append(f"unrecognised channel: {channel or 'none'}")
        channel = UNKNOWN

    subject = _as_text(raw.get("subject"))
    body = _as_text(raw.get("body"))
    if not body and not subject:
        problems.append("ticket has no subject and no body")

    received_at = _as_time(raw.get("received_at"))
    if received_at is None:
        problems.append("received_at missing or unreadable")

    # Chat has no subject, so the joined text must not depend on one.
    text = f"{subject}\n{body}".strip() if subject else body

    return Ticket(
        ticket_id=ticket_id,
        channel=channel,
        subject=subject,
        body=body,
        text=text,
        received_at=received_at,
        customer_id=_as_text(raw.get("customer_id")) or UNKNOWN,
        customer_name=_as_text(raw.get("customer_name")),
        customer_tier=_as_text(raw.get("customer_tier")).lower() or UNKNOWN,
        customer_region=_as_text(raw.get("customer_region")).lower() or UNKNOWN,
        language_fluency=_as_text(raw.get("language_fluency")).lower() or UNKNOWN,
        problems=problems,
    )


def normalise_all(raw_tickets: Any) -> list[Ticket]:
    """Normalise a whole input file. One Ticket out for every record in."""
    if not isinstance(raw_tickets, list):
        return [normalise(raw_tickets, 0)]
    return [normalise(raw, i) for i, raw in enumerate(raw_tickets)]


if __name__ == "__main__":
    # Day-one checkpoint: print one normalised ticket from each channel.
    import json
    import sys
    from pathlib import Path

    tickets = normalise_all(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    for channel in CHANNELS:
        first = next((t for t in tickets if t.channel == channel), None)
        print(f"--- {channel}")
        print(first.model_dump_json(indent=2) if first else "no ticket on this channel")
    unreadable = [t.ticket_id for t in tickets if t.problems]
    print(f"\n{len(tickets)} tickets read, {len(unreadable)} with problems {unreadable[:5]}")
