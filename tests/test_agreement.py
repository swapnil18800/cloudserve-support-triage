from evaluation.agreement import kappa


def test_kappa_is_one_when_assessors_always_agree():
    assert kappa([("yes", "yes"), ("partly", "partly"), ("yes", "yes")]) == 1.0


def test_kappa_is_undefined_when_neither_assessor_varies():
    assert kappa([(True, True), (True, True)]) is None
