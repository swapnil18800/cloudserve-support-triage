from src import classify, config
from src.classify import classify as run


def test_rate_limit_ticket_is_classified():
    assert run("We are getting 429 errors, what are the API rate limits?").intent == "rate_limit"


def test_confidence_is_between_zero_and_one():
    result = run("Our invoice is higher than usual this month")
    assert 0.0 <= result.confidence <= 1.0


def test_alternatives_are_recorded():
    result = run("Our invoice is higher than usual this month")
    assert len(result.alternatives) == 3
    assert result.intent not in [a.value for a in result.alternatives]


def test_urgency_is_one_of_three_levels():
    assert run("Production is down and we cannot deploy").urgency in ("high", "medium", "low")


def test_security_ticket_carries_never_auto_risk():
    result = run("We think our account has been compromised, there are logins we do not recognise")
    assert result.never_auto_risk > config.NEVER_AUTO_RISK_THRESHOLD


def test_empty_text_gets_the_fallback():
    result = run("")
    assert result.fallback is True
    assert result.confidence == 0.0


def test_broken_model_gets_the_fallback_not_an_exception(monkeypatch):
    def broken():
        raise RuntimeError("model file missing")

    monkeypatch.setattr(classify, "_models", broken)
    result = run("anything")
    assert result.fallback is True
    assert "model file missing" in result.error


def test_urgency_uses_plan_and_channel_without_failing_on_unknowns():
    from src.classify import classify

    result = classify("Production is down for all users", tier="mystery", channel="carrier_pigeon")
    assert result.urgency in {"low", "medium", "high", "critical"}
