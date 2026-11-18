import json

from evaluation import harness
from src import config
from tests.conftest import RATE_LIMIT_TICKET, SECURITY_TICKET

LABELLED = [
    {**RATE_LIMIT_TICKET, "labels": {"intent": "rate_limit", "urgency": "medium", "expected_route": "auto_respond",
                                      "answerable_from_docs": True, "expected_doc_ids": ["DOC-API-001"], "must_not_auto_respond": False}},
    {**SECURITY_TICKET, "labels": {"intent": "security_incident", "urgency": "high", "expected_route": "escalate",
                                    "answerable_from_docs": False, "expected_doc_ids": [], "must_not_auto_respond": True}},
    "this record is not a ticket",
]


def run(tmp_path, monkeypatch, tickets):
    monkeypatch.setattr(config, "LLM_API_KEY", "")  # provider unavailable: the run must still finish
    source = tmp_path / "any_name_at_all.json"
    source.write_text(json.dumps(tickets))
    return harness.run(str(source), str(tmp_path / "out")), tmp_path / "out"


def test_run_processes_every_ticket_in_an_unseen_file(tmp_path, monkeypatch):
    report, _ = run(tmp_path, monkeypatch, LABELLED)
    assert report["volume"]["tickets_processed"] == 3


def test_run_writes_the_metrics_report(tmp_path, monkeypatch):
    _, out = run(tmp_path, monkeypatch, LABELLED)
    assert (out / "metrics.json").exists() and (out / "metrics.md").exists()


def test_run_writes_one_result_line_per_ticket(tmp_path, monkeypatch):
    _, out = run(tmp_path, monkeypatch, LABELLED)
    assert len((out / "results.jsonl").read_text().splitlines()) == 3


def test_decision_log_reconciles_with_tickets(tmp_path, monkeypatch):
    report, _ = run(tmp_path, monkeypatch, LABELLED)
    assert report["governance"]["decision_log"]["reconciles"] is True


def test_run_finishes_with_the_provider_down(tmp_path, monkeypatch):
    report, _ = run(tmp_path, monkeypatch, LABELLED)
    assert report["volume"]["escalated"] == 3


def test_never_auto_ticket_is_never_answered(tmp_path, monkeypatch):
    report, _ = run(tmp_path, monkeypatch, LABELLED)
    assert report["governance"]["never_auto_tickets_answered"] == 0


def test_report_has_all_four_groups(tmp_path, monkeypatch):
    report, _ = run(tmp_path, monkeypatch, LABELLED)
    assert {"volume", "business", "technical", "governance"} <= set(report)


def test_unlabelled_file_still_produces_a_report(tmp_path, monkeypatch):
    report, _ = run(tmp_path, monkeypatch, [RATE_LIMIT_TICKET])
    assert report["technical"]["intent_classification"]["available"] is False
