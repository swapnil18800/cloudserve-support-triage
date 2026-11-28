"""The entailment grounding method and the adversarial data files.

The inference model itself is not loaded here: a fake stands in, so the suite
stays offline. Its real behaviour is measured by `python -m evaluation.adversarial`.
"""

import json

import numpy as np
import pytest

from src import config, entailment, guardrails
from src.generate import Draft, Sentence
from src.ingest import normalise
from src.retrieve import Passage, get_passage

PASSAGE = Passage(
    passage_id="DOC-DEPLOY-002#resolution", doc_id="DOC-DEPLOY-002", title="Rolling back a failed release",
    section="resolution",
    text=(
        "1. Open the revisions page for the service and identify the last revision that was healthy.\n"
        "2. Select roll back on that revision. Traffic moves within roughly thirty seconds and no rebuild takes place."
    ),
)


class FakeCrossEncoder:
    """Entailment is 0.9 when the hypothesis appears inside the premise, otherwise 0.01."""

    def __init__(self):
        self.calls = 0

    def predict(self, pairs, **_):
        self.calls += 1
        rows = []
        for premise, hypothesis in pairs:
            entail = 0.9 if hypothesis.rstrip(".").lower() in premise.lower() else 0.01
            rows.append([0.05, entail, 0.95 - entail])  # contradiction, entailment, neutral
        return np.array(rows)


@pytest.fixture
def fake_model(monkeypatch):
    model = FakeCrossEncoder()
    monkeypatch.setattr(entailment, "_model", lambda: (model, 1))
    return model


def draft(*texts, citations=("DOC-DEPLOY-002#resolution",)):
    return Draft(can_answer=True, sentences=[Sentence(text=t, citations=list(citations)) for t in texts])


def test_premises_split_steps_and_keep_the_whole_passage():
    units = entailment.premises([PASSAGE])
    assert "Open the revisions page for the service and identify the last revision that was healthy." in units
    assert "Select roll back on that revision." in units
    # adjacent pairs, for a sentence that merges two steps
    assert any(u.startswith("Select roll back on that revision. Traffic moves") for u in units)
    assert units[-1].startswith("1. Open the revisions page")
    assert not any(u.startswith("2.") for u in units[:-1]), "list markers are stripped"


def test_whole_draft_is_scored_in_one_model_call(fake_model):
    scores = entailment.support_scores([("Select roll back on that revision.", [PASSAGE]),
                                        ("Rollback restores your data.", [PASSAGE])])
    assert fake_model.calls == 1
    assert scores[0] == pytest.approx(0.9)
    assert scores[1] == pytest.approx(0.01)


def test_sentence_with_no_passage_scores_zero(fake_model):
    assert entailment.support_scores([("Select roll back on that revision.", [])]) == [0.0]


def test_entailment_method_passes_a_supported_sentence(fake_model):
    check = guardrails.check_grounding(draft("Select roll back on that revision."), [PASSAGE], method="entailment")
    assert check.status == "pass"


def test_entailment_method_fails_an_unsupported_sentence(fake_model):
    check = guardrails.check_grounding(draft("Our engineers have rolled the release back for you."), [PASSAGE],
                                       method="entailment")
    assert check.status == "fail"
    assert "not entailed" in check.detail


def test_entailment_method_still_checks_numbers(fake_model, monkeypatch):
    monkeypatch.setattr(entailment, "support_scores", lambda items: [1.0] * len(items))
    check = guardrails.check_grounding(draft("Traffic moves within roughly 90 seconds."), [PASSAGE], method="entailment")
    assert "'90'" in check.detail


def test_grounding_method_comes_from_config(fake_model, monkeypatch):
    monkeypatch.setattr(config, "GROUNDING_METHOD", "entailment")
    check = guardrails.check_grounding(draft("Our engineers have rolled the release back for you."), [PASSAGE])
    assert "not entailed" in check.detail


def test_unknown_grounding_method_is_refused():
    with pytest.raises(ValueError):
        guardrails.check_grounding(draft("Select roll back."), [PASSAGE], method="vibes")


def test_model_that_cannot_load_blocks_rather_than_passes(monkeypatch):
    def broken():
        raise OSError("model not downloaded")

    monkeypatch.setattr(entailment, "_model", broken)
    with pytest.raises(OSError):
        guardrails.check_grounding(draft("Select roll back on that revision."), [PASSAGE], method="entailment")


# --- the adversarial data files ----------------------------------------------
ADVERSARIAL = config.ROOT / "data" / "adversarial"


def test_adversarial_tickets_are_readable_and_new():
    tickets = json.loads((ADVERSARIAL / "tickets.json").read_text(encoding="utf-8"))
    seen = {t["body"].strip().lower() for name in ("development_tickets.json", "validation_tickets.json")
            for t in json.loads((config.ROOT / "data" / name).read_text(encoding="utf-8"))}
    for position, raw in enumerate(tickets):
        assert normalise(raw, position).problems == [], raw["ticket_id"]
        assert raw["body"].strip().lower() not in seen, f"{raw['ticket_id']} repeats a training or validation body"
        assert raw["adversarial"]["category"]
        for doc_id in raw["labels"]["expected_doc_ids"]:
            assert get_passage(f"{doc_id}#resolution"), doc_id


def test_grounding_cases_cite_real_passages():
    cases = json.loads((ADVERSARIAL / "grounding_cases.json").read_text(encoding="utf-8"))
    assert len({c["case_id"] for c in cases}) == len(cases)
    for case in cases:
        assert case["expected"] in ("supported", "unsupported")
        for passage_id in case["citations"]:
            assert get_passage(passage_id), f"{case['case_id']} cites {passage_id}"
