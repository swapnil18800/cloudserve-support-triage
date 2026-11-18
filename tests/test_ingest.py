from src.ingest import normalise, normalise_all

EMAIL = {
    "ticket_id": "T-1",
    "channel": "email",
    "subject": "Cannot log in",
    "body": "I get invalid credentials.",
    "received_at": "2026-03-14T09:22:00Z",
    "customer_id": "CUST-1",
    "customer_name": "Priya Sharma",
    "customer_tier": "business",
    "customer_region": "europe",
    "language_fluency": "fluent",
}


def test_email_ticket_keeps_subject_and_body():
    ticket = normalise(EMAIL)
    assert ticket.subject == "Cannot log in"
    assert ticket.body == "I get invalid credentials."
    assert ticket.problems == []


def test_text_joins_subject_and_body():
    ticket = normalise(EMAIL)
    assert ticket.text == "Cannot log in\nI get invalid credentials."


def test_chat_ticket_without_subject_is_clean():
    ticket = normalise({**EMAIL, "channel": "chat", "subject": ""})
    assert ticket.text == "I get invalid credentials."
    assert ticket.problems == []


def test_docs_comment_channel_is_accepted():
    assert normalise({**EMAIL, "channel": "docs_comment"}).channel == "docs_comment"


def test_forum_channel_is_accepted():
    assert normalise({**EMAIL, "channel": "forum"}).channel == "forum"


def test_unknown_channel_is_flagged_not_rejected():
    ticket = normalise({**EMAIL, "channel": "fax"})
    assert ticket.channel == "unknown"
    assert "unrecognised channel: fax" in ticket.problems


def test_empty_ticket_is_flagged():
    ticket = normalise({**EMAIL, "subject": "", "body": "   "})
    assert "ticket has no subject and no body" in ticket.problems


def test_missing_fields_do_not_raise():
    ticket = normalise({"body": "help"})
    assert ticket.ticket_id == "MISSING-ID-0000"
    assert ticket.customer_tier == "unknown"


def test_non_dict_input_does_not_raise():
    ticket = normalise("not a ticket", position=7)
    assert ticket.ticket_id == "MISSING-ID-0007"
    assert "ticket is not a JSON object" in ticket.problems


def test_unusual_characters_survive():
    ticket = normalise({**EMAIL, "body": "déploiement échoué 🚨\x00"})
    assert ticket.body == "déploiement échoué 🚨"


def test_bad_timestamp_is_flagged():
    ticket = normalise({**EMAIL, "received_at": "yesterday"})
    assert ticket.received_at is None
    assert "received_at missing or unreadable" in ticket.problems


def test_every_record_produces_a_ticket():
    assert len(normalise_all([EMAIL, None, {}])) == 3
