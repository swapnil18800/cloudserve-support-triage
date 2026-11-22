from fastapi.testclient import TestClient

from src import api, config
from src.logging_store import DecisionLog
from tests.conftest import RATE_LIMIT_TICKET, SECURITY_TICKET


def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    api._state["log"] = DecisionLog(tmp_path / "decisions.db")
    return TestClient(api.app)


def test_health(tmp_path, monkeypatch):
    assert client(tmp_path, monkeypatch).get("/health").json()["status"] == "ok"


def test_ticket_from_each_channel_is_handled(tmp_path, monkeypatch):
    http = client(tmp_path, monkeypatch)
    for channel in ("email", "chat", "docs_comment", "forum"):
        response = http.post("/tickets", json={**SECURITY_TICKET, "channel": channel})
        assert response.status_code == 200
        assert response.json()["channel"] == channel


def test_bad_ticket_is_escalated_not_rejected(tmp_path, monkeypatch):
    response = client(tmp_path, monkeypatch).post("/tickets", json={"nonsense": True})
    assert response.json()["final_action"] == "escalate"


def test_kill_switch_takes_effect_on_the_next_ticket(tmp_path, monkeypatch):
    http = client(tmp_path, monkeypatch)
    http.post("/kill-switch", json={"engaged": True})
    assert http.post("/tickets", json=RATE_LIMIT_TICKET).json()["rule"] == "kill_switch"


def test_metrics_endpoint_exposes_ticket_counter(tmp_path, monkeypatch):
    http = client(tmp_path, monkeypatch)
    http.post("/tickets", json=SECURITY_TICKET)
    assert "tickets_processed_total" in http.get("/metrics").text


def test_demo_page_is_served(tmp_path, monkeypatch):
    assert "CloudServe" in client(tmp_path, monkeypatch).get("/").text


def test_samples_cover_all_four_channels(tmp_path, monkeypatch):
    tickets = [s["ticket"] for s in client(tmp_path, monkeypatch).get("/samples").json()]
    channels = {t["channel"] for t in tickets if isinstance(t, dict) and "channel" in t}
    assert {"email", "chat", "docs_comment", "forum"} <= channels


def test_a_citation_can_be_followed_to_its_passage(tmp_path, monkeypatch):
    response = client(tmp_path, monkeypatch).get("/passages/DOC-API-001%23resolution")
    assert response.json()["doc_id"] == "DOC-API-001"


def test_an_invented_citation_is_not_found(tmp_path, monkeypatch):
    assert client(tmp_path, monkeypatch).get("/passages/DOC-FAKE-999%23resolution").status_code == 404
