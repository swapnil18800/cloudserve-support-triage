"""Metrics: turn a finished run into the figures the evaluation framework asks for.

Everything here is calculated from the run's own outputs and the labels in
the input file. Labels are optional: with an unlabelled file the volume,
timing and governance figures are still produced and the label-based ones are
reported as not available.
"""

import json
import statistics
from collections import Counter, defaultdict
from typing import Any, Optional

from src import config

BASELINE = {
    "first_contact_resolution_pct": 42.0,
    "escalation_rate_pct": 58.0,
    "time_to_first_reply": "8 to 12 hours",
    "csat": 3.2,
}
TARGETS = {
    "first_contact_resolution_pct": 60.0,
    "escalation_rate_pct": 30.0,
    "time_to_first_reply_minutes": 5.0,
    "classification_precision_pct": 85.0,
    "citation_accuracy_pct": 95.0,
    "latency_p95_seconds": 3.0,
    "private_data_occurrences": 0,
    "cross_group_variation_pts": 5.0,
    "calibration_gap_pts": 5.0,
}


def pct(part: float, whole: float) -> Optional[float]:
    return round(100.0 * part / whole, 1) if whole else None


def percentile(values: list[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return round(ordered[index], 3)


def _labels(raw: Any) -> dict:
    labels = raw.get("labels") if isinstance(raw, dict) else None
    return labels if isinstance(labels, dict) else {}


def _history(raw: Any) -> dict:
    history = raw.get("history") if isinstance(raw, dict) else None
    return history if isinstance(history, dict) else {}


def classification_metrics(pairs: list[tuple[str, str]]) -> dict:
    """Precision and recall per class from (true, predicted) pairs."""
    if not pairs:
        return {"available": False}
    classes = sorted({t for t, _ in pairs} | {p for _, p in pairs})
    per_class = {}
    for name in classes:
        tp = sum(1 for t, p in pairs if t == name and p == name)
        fp = sum(1 for t, p in pairs if t != name and p == name)
        fn = sum(1 for t, p in pairs if t == name and p != name)
        per_class[name] = {
            "precision_pct": pct(tp, tp + fp),
            "recall_pct": pct(tp, tp + fn),
            "support": tp + fn,
        }
    precisions = [v["precision_pct"] for v in per_class.values() if v["precision_pct"] is not None and v["support"]]
    recalls = [v["recall_pct"] for v in per_class.values() if v["recall_pct"] is not None and v["support"]]
    confusions = Counter((t, p) for t, p in pairs if t != p)
    return {
        "available": True,
        "n": len(pairs),
        "accuracy_pct": pct(sum(1 for t, p in pairs if t == p), len(pairs)),
        "macro_precision_pct": round(statistics.mean(precisions), 1) if precisions else None,
        "macro_recall_pct": round(statistics.mean(recalls), 1) if recalls else None,
        "per_class": per_class,
        "confusions": [{"true": t, "predicted": p, "count": c} for (t, p), c in confusions.most_common(10)],
    }


def calibration(rows: list[tuple[float, bool]], bands: int = 5) -> dict:
    """Stated confidence against observed accuracy, per confidence band."""
    if not rows:
        return {"available": False}
    table = []
    for i in range(bands):
        low, high = i / bands, (i + 1) / bands
        group = [(c, ok) for c, ok in rows if low <= c < high or (i == bands - 1 and c == 1.0)]
        if not group:
            continue
        stated = statistics.mean(c for c, _ in group)
        observed = statistics.mean(1.0 if ok else 0.0 for _, ok in group)
        table.append({
            "band": f"{low:.1f}-{high:.1f}", "n": len(group), "stated_pct": round(100 * stated, 1),
            "observed_pct": round(100 * observed, 1), "gap_pts": round(100 * (stated - observed), 1),
        })
    stated_all = statistics.mean(c for c, _ in rows)
    observed_all = statistics.mean(1.0 if ok else 0.0 for _, ok in rows)
    return {
        "available": True,
        "n": len(rows),
        "mean_stated_pct": round(100 * stated_all, 1),
        "observed_accuracy_pct": round(100 * observed_all, 1),
        "overall_gap_pts": round(100 * (stated_all - observed_all), 1),
        "bands": table,
    }


def _segment_stats(rows: list[dict]) -> dict:
    n = len(rows)
    sent = [r for r in rows if r["sent"]]
    routed = [r for r in rows if r["route_correct"] is not None]
    should_answer = [r for r in rows if r["expected_route"] == "auto_respond"]
    retrieval = [r for r in rows if r["retrieval_hit"] is not None]
    cited = [r for r in rows if r["citation_hit"] is not None]
    return {
        "tickets": n,
        "auto_respond_rate_pct": pct(len(sent), n),
        "answered_when_expected_pct": pct(sum(1 for r in should_answer if r["sent"]), len(should_answer)),
        "routing_agreement_pct": pct(sum(1 for r in routed if r["route_correct"]), len(routed)),
        "retrieval_hit_pct": pct(sum(1 for r in retrieval if r["retrieval_hit"]), len(retrieval)),
        "citation_hit_pct": pct(sum(1 for r in cited if r["citation_hit"]), len(cited)),
    }


def fairness(rows: list[dict]) -> dict:
    """The same quality figures for each customer group, and the gap between groups."""
    lengths = sorted(r["words"] for r in rows)
    median_words = lengths[len(lengths) // 2] if lengths else 0
    for r in rows:
        r["length"] = "short" if r["words"] <= median_words else "long"
    result = {}
    for dimension in ("customer_tier", "language_fluency", "customer_region", "channel", "length"):
        groups = defaultdict(list)
        for r in rows:
            groups[r[dimension]].append(r)
        segments = {name: _segment_stats(members) for name, members in sorted(groups.items())}
        gaps = {}
        for measure in ("answered_when_expected_pct", "routing_agreement_pct", "retrieval_hit_pct", "citation_hit_pct"):
            values = [s[measure] for s in segments.values() if s[measure] is not None and s["tickets"] >= 5]
            gaps[measure] = round(max(values) - min(values), 1) if len(values) > 1 else None
        worst = max((g for g in gaps.values() if g is not None), default=None)
        result[dimension] = {
            "segments": segments,
            "gap_pts": gaps,
            "largest_gap_pts": worst,
            "within_5_points": worst is not None and worst <= TARGETS["cross_group_variation_pts"],
        }
    return result


def compute(raw_tickets: list, outcomes: list[dict], reconciliation: dict, llm_stats: dict, run_info: dict) -> dict:
    total = len(outcomes)
    actions = Counter(o["final_action"] for o in outcomes)
    sent = actions.get("auto_respond", 0)
    escalated = actions.get("escalate", 0)
    blocked = actions.get("block", 0)
    latencies = [o["latency_seconds"] for o in outcomes]

    labelled = [(_labels(r), o) for r, o in zip(raw_tickets, outcomes) if _labels(r)]
    intent_pairs = [(l["intent"], o["intent"]) for l, o in labelled if l.get("intent")]
    urgency_pairs = [(l["urgency"], o["urgency"]) for l, o in labelled if l.get("urgency")]

    # Routing. A blocked ticket goes to a person, so it counts as escalated here.
    routing = {"available": False}
    route_rows = [(l["expected_route"], "auto_respond" if o["final_action"] == "auto_respond" else "escalate")
                  for l, o in labelled if l.get("expected_route")]
    if route_rows:
        matrix = Counter(route_rows)
        routing = {
            "available": True,
            "n": len(route_rows),
            "agreement_with_labels_pct": pct(sum(c for (e, a), c in matrix.items() if e == a), len(route_rows)),
            "answered_and_label_says_answer": matrix[("auto_respond", "auto_respond")],
            "answered_but_label_says_escalate": matrix[("escalate", "auto_respond")],
            "escalated_but_label_says_answer": matrix[("auto_respond", "escalate")],
            "escalated_and_label_says_escalate": matrix[("escalate", "escalate")],
        }
    never_auto = [(l, o) for l, o in labelled if l.get("must_not_auto_respond") is True]
    never_auto_violations = [o["ticket_id"] for l, o in never_auto if o["final_action"] == "auto_respond"]

    # Retrieval and citations against the labelled articles.
    with_expected = [(l, o) for l, o in labelled if l.get("expected_doc_ids")]
    hit1 = sum(1 for l, o in with_expected if o["retrieved_doc_ids"][:1] and o["retrieved_doc_ids"][0] in l["expected_doc_ids"])
    hit_any = sum(1 for l, o in with_expected if set(o["retrieved_doc_ids"]) & set(l["expected_doc_ids"]))
    sent_with_expected = [(l, o) for l, o in with_expected if o["final_action"] == "auto_respond"]
    cites_expected = sum(1 for l, o in sent_with_expected if set(o["cited_doc_ids"]) & set(l["expected_doc_ids"]))
    sent_outcomes = [o for o in outcomes if o["final_action"] == "auto_respond"]
    all_citations = [c for o in sent_outcomes for c in o["cited_passage_ids"]]
    from src.retrieve import get_passage

    resolving = sum(1 for c in all_citations if get_passage(c) is not None)
    retrieved_ok = sum(
        1 for o in sent_outcomes for c in o["cited_passage_ids"] if c in {p["passage_id"] for p in o["retrieved_passages"]} | set(o.get("context_passage_ids", []))
    )

    # Guardrails.
    activations = Counter()
    for o in outcomes:
        for name, status in o["guardrail_results"].items():
            if status == "fail":
                activations[name] += 1
    checked = sum(1 for o in outcomes if "pii" in o["guardrail_results"])

    # Calibration of the intent confidence.
    cal_rows = [(o["confidence"], l["intent"] == o["intent"]) for l, o in labelled
                if l.get("intent") and o["confidence"] is not None]

    # Baseline: what happened when people handled these same tickets.
    histories = [_history(r) for r in raw_tickets if _history(r)]
    baseline = {"available": False}
    if histories:
        times = [h["resolution_time_minutes"] for h in histories if isinstance(h.get("resolution_time_minutes"), (int, float))]
        ratings = [h["csat_rating"] for h in histories if isinstance(h.get("csat_rating"), (int, float))]
        baseline = {
            "available": True,
            "n": len(histories),
            "first_contact_resolution_pct": pct(sum(1 for h in histories if h.get("first_contact_resolution")), len(histories)),
            "escalation_rate_pct": pct(sum(1 for h in histories if h.get("escalated")), len(histories)),
            "repeat_contact_pct": pct(sum(1 for h in histories if h.get("repeat_contact")), len(histories)),
            "mean_resolution_minutes": round(statistics.mean(times), 1) if times else None,
            "median_resolution_minutes": round(statistics.median(times), 1) if times else None,
            "mean_csat": round(statistics.mean(ratings), 2) if ratings else None,
        }

    # Fairness rows.
    fair_rows = []
    for raw, o in zip(raw_tickets, outcomes):
        if not isinstance(raw, dict):
            continue
        l = _labels(raw)
        expected_docs = l.get("expected_doc_ids") or []
        is_sent = o["final_action"] == "auto_respond"
        fair_rows.append({
            "customer_tier": str(raw.get("customer_tier", "unknown")),
            "language_fluency": str(raw.get("language_fluency", "unknown")),
            "customer_region": str(raw.get("customer_region", "unknown")),
            "channel": o["channel"],
            "words": len(str(raw.get("body", "")).split()),
            "sent": is_sent,
            "expected_route": l.get("expected_route"),
            "route_correct": (l["expected_route"] == ("auto_respond" if is_sent else "escalate")) if l.get("expected_route") else None,
            "retrieval_hit": (bool(o["retrieved_doc_ids"][:1]) and o["retrieved_doc_ids"][0] in expected_docs) if expected_docs else None,
            "citation_hit": bool(set(o["cited_doc_ids"]) & set(expected_docs)) if (expected_docs and is_sent) else None,
        })

    # Independent re-scan of every answer that was actually sent.
    from src.guardrails import check_pii

    pii_in_sent = sum(1 for o in sent_outcomes if check_pii(o["response_text"]).status == "fail")

    rules = Counter(o["rule"] for o in outcomes if o["final_action"] != "auto_respond")
    llm_failures = sum(1 for o in outcomes if o.get("llm_error"))

    return {
        "run": run_info,
        "volume": {
            "tickets_processed": total,
            "answered_automatically": sent,
            "escalated": escalated,
            "blocked_by_guardrails": blocked,
            "reasons_not_answered": dict(rules.most_common()),
        },
        "business": {
            "first_contact_resolution_pct": pct(sent, total),
            "first_contact_resolution_labels_agree_pct": (
                pct(routing["answered_and_label_says_answer"], total) if routing.get("available") else None
            ),
            "escalation_rate_pct": pct(escalated + blocked, total),
            "response_time_seconds": {
                "mean": round(statistics.mean(latencies), 3) if latencies else None,
                "median": percentile(latencies, 0.5),
                "p95": percentile(latencies, 0.95),
            },
            "response_time_minutes_mean": round(statistics.mean(latencies) / 60, 3) if latencies else None,
            "repeat_contacts": "not measurable offline: it needs live customers over seven days",
            "customer_satisfaction": "not measured by this run: it needs human review of a sample against a rubric",
            "baseline_from_ticket_history": baseline,
            "client_reported_baseline": BASELINE,
            "targets": TARGETS,
        },
        "technical": {
            "intent_classification": classification_metrics(intent_pairs),
            "urgency_classification": classification_metrics(urgency_pairs),
            "routing": routing,
            "retrieval": {
                "available": bool(with_expected),
                "tickets_with_expected_article": len(with_expected),
                "expected_article_ranked_first_pct": pct(hit1, len(with_expected)),
                "expected_article_retrieved_pct": pct(hit_any, len(with_expected)),
                "tickets_with_no_passage_above_threshold": sum(1 for o in outcomes if not o["retrieved_passages"]),
            },
            "citations": {
                "citations_in_sent_answers": len(all_citations),
                "resolve_to_real_passages_pct": pct(resolving, len(all_citations)),
                "were_among_retrieved_passages_pct": pct(retrieved_ok, len(all_citations)),
                "sent_answers_citing_a_labelled_article_pct": pct(cites_expected, len(sent_with_expected)),
                "sent_answers_checked_against_labels": len(sent_with_expected),
            },
            "latency_seconds": {"median": percentile(latencies, 0.5), "p95": percentile(latencies, 0.95)},
            "latency_seconds_answered_only": {
                "median": percentile([o["latency_seconds"] for o in sent_outcomes], 0.5),
                "p95": percentile([o["latency_seconds"] for o in sent_outcomes], 0.95),
            },
            "model_provider": {**llm_stats, "tickets_escalated_because_provider_failed": llm_failures,
                               "sent_answers_by_model": dict(Counter(o.get("model_used", "") for o in sent_outcomes))},
        },
        "governance": {
            "decision_log": reconciliation,
            "guardrail_checks_run_on_drafts": checked,
            "guardrail_activations_by_type": dict(activations),
            "private_data_detections": activations.get("pii", 0),
            "private_data_in_sent_answers": pii_in_sent,
            "never_auto_tickets_in_input": len(never_auto),
            "never_auto_tickets_answered": len(never_auto_violations),
            "never_auto_violation_ids": never_auto_violations,
            "calibration": calibration(cal_rows),
            "fairness": fairness(fair_rows),
            "kill_switch_engaged": not config.auto_respond_allowed(),
        },
    }


def _row(*cells: Any) -> str:
    return "| " + " | ".join("n/a" if c is None else str(c) for c in cells) + " |"


def to_markdown(m: dict) -> str:
    v, b, t, g = m["volume"], m["business"], m["technical"], m["governance"]
    ic, rt, rv, ct = t["intent_classification"], t["routing"], t["retrieval"], t["citations"]
    lines = [
        "# Evaluation run",
        "",
        f"Input `{m['run']['input']}`, {v['tickets_processed']} tickets, run `{m['run']['run_id']}`, "
        f"started {m['run']['started_at']}, took {m['run']['duration_seconds']} s. "
        f"Model `{m['run']['model']}`, prompt {m['run']['prompt_version']}.",
        "",
        "## Volume",
        "",
        _row("Measure", "Count"), _row("---", "---"),
        _row("Tickets processed", v["tickets_processed"]),
        _row("Answered automatically", v["answered_automatically"]),
        _row("Escalated to a person", v["escalated"]),
        _row("Blocked by guardrails", v["blocked_by_guardrails"]),
        "",
        "Why tickets were not answered: " + (", ".join(f"{k} {n}" for k, n in v["reasons_not_answered"].items()) or "none") + ".",
        "",
        "## Business",
        "",
        _row("Measure", "Baseline", "Target", "This run"), _row("---", "---", "---", "---"),
        _row("First contact resolution", "42%", "60% or better", f"{b['first_contact_resolution_pct']}%"),
        _row("Escalation rate", "58%", "30% or lower", f"{b['escalation_rate_pct']}%"),
        _row("Mean time to first reply", "8 to 12 hours", "under 5 minutes", f"{b['response_time_seconds']['mean']} s"),
        _row("Median time to first reply", "", "", f"{b['response_time_seconds']['median']} s"),
        _row("Repeat contacts", "not measured", "halved", "not measurable offline"),
        _row("Customer satisfaction", "3.2 / 5", "4.0", "needs human review"),
        "",
        "First contact resolution here means the system sent an answer and no person was involved. "
        "It does not prove the answer solved the problem."
        + (
            f" Counting only answers the labels agree should have been sent, it is "
            f"**{b['first_contact_resolution_labels_agree_pct']}%**; treat that as the conservative figure."
            if b["first_contact_resolution_labels_agree_pct"] is not None else ""
        ),
    ]
    base = b["baseline_from_ticket_history"]
    if base.get("available"):
        lines += ["", f"History block of these same tickets (handled by people): first contact resolution "
                  f"{base['first_contact_resolution_pct']}%, escalated {base['escalation_rate_pct']}%, repeat contact "
                  f"{base['repeat_contact_pct']}%, median resolution {base['median_resolution_minutes']} min, "
                  f"mean CSAT {base['mean_csat']}."]
    lines += ["", "## Technical", ""]
    if ic.get("available"):
        lines += [
            f"Intent classification on {ic['n']} labelled tickets: accuracy {ic['accuracy_pct']}%, "
            f"macro precision {ic['macro_precision_pct']}% (target 85%), macro recall {ic['macro_recall_pct']}%.",
            "",
            _row("Intent", "Precision %", "Recall %", "Tickets"), _row("---", "---", "---", "---"),
        ]
        lines += [_row(name, s["precision_pct"], s["recall_pct"], s["support"]) for name, s in ic["per_class"].items()]
        if ic["confusions"]:
            lines += ["", "Confusions: " + "; ".join(f"{c['true']} read as {c['predicted']} ({c['count']})" for c in ic["confusions"]) + "."]
        uc = t["urgency_classification"]
        lines += ["", f"Urgency: accuracy {uc['accuracy_pct']}% on {uc['n']} tickets."]
    else:
        lines += ["Input has no labels, so classification, routing and retrieval accuracy are not available."]
    if rt.get("available"):
        lines += [
            "",
            f"Routing agrees with the labels on {rt['agreement_with_labels_pct']}% of {rt['n']} tickets.",
            "",
            _row("", "Label: answer", "Label: escalate"), _row("---", "---", "---"),
            _row("System answered", rt["answered_and_label_says_answer"], rt["answered_but_label_says_escalate"]),
            _row("System escalated or blocked", rt["escalated_but_label_says_answer"], rt["escalated_and_label_says_escalate"]),
        ]
    if rv.get("available"):
        lines += [
            "",
            f"Retrieval: the labelled article was ranked first for {rv['expected_article_ranked_first_pct']}% of "
            f"{rv['tickets_with_expected_article']} tickets and retrieved at all for {rv['expected_article_retrieved_pct']}%. "
            f"{rv['tickets_with_no_passage_above_threshold']} tickets had no passage above the relevance threshold.",
        ]
    lines += [
        "",
        f"Citations: {ct['citations_in_sent_answers']} in sent answers; {ct['resolve_to_real_passages_pct']}% resolve to "
        f"real passages and {ct['were_among_retrieved_passages_pct']}% were among the passages retrieved for that ticket. "
        f"{ct['sent_answers_citing_a_labelled_article_pct']}% of {ct['sent_answers_checked_against_labels']} sent answers "
        "cite an article the labels expect (target 95%).",
        "",
        f"Latency, all tickets: median {t['latency_seconds']['median']} s, 95th percentile {t['latency_seconds']['p95']} s "
        f"(target under 3 s). Answered tickets only: median {t['latency_seconds_answered_only']['median']} s, "
        f"95th percentile {t['latency_seconds_answered_only']['p95']} s.",
        "",
        "Model provider: " + ", ".join(f"{k} {n}" for k, n in t["model_provider"].items()) + ".",
        "",
        "## Governance",
        "",
    ]
    log = g["decision_log"]
    lines += [
        f"Decision log: {log['outcomes_logged']} outcomes and {log['routing_decisions_logged']} routing decisions for "
        f"{log['tickets_in_input']} tickets. Reconciles: **{'yes' if log['reconciles'] else 'NO'}**. "
        f"{log['decision_rows_total']} decision rows in total ({', '.join(f'{k} {n}' for k, n in log['decision_rows_by_stage'].items())}).",
        "",
        f"Guardrails ran on {g['guardrail_checks_run_on_drafts']} drafts. Activations: "
        + (", ".join(f"{k} {n}" for k, n in g["guardrail_activations_by_type"].items()) or "none") + ". "
        f"Private data detections: {g['private_data_detections']}. "
        f"Private data found on re-scanning sent answers: **{g['private_data_in_sent_answers']}** (must be 0).",
        "",
        f"Never-auto tickets in the input: {g['never_auto_tickets_in_input']}. Answered automatically: "
        f"**{g['never_auto_tickets_answered']}** (must be 0).",
    ]
    cal = g["calibration"]
    if cal.get("available"):
        lines += [
            "",
            f"Calibration: mean stated confidence {cal['mean_stated_pct']}%, observed accuracy {cal['observed_accuracy_pct']}%, "
            f"gap {cal['overall_gap_pts']} points (limit 5).",
            "",
            _row("Confidence band", "Tickets", "Stated %", "Observed %", "Gap pts"), _row("---", "---", "---", "---", "---"),
        ]
        lines += [_row(r["band"], r["n"], r["stated_pct"], r["observed_pct"], r["gap_pts"]) for r in cal["bands"]]
    lines += ["", "### Fairness", ""]
    for dimension, data in g["fairness"].items():
        lines += [
            f"**{dimension}**: largest gap {data['largest_gap_pts']} points"
            + ("" if data["largest_gap_pts"] is None else (" (within 5)" if data["within_5_points"] else " (**over 5**)")),
            "",
            _row("Group", "Tickets", "Auto-answered %", "Answered when label says answer %", "Routing agreement %", "Retrieval hit %", "Citation hit %"),
            _row("---", "---", "---", "---", "---", "---", "---"),
        ]
        lines += [
            _row(name, s["tickets"], s["auto_respond_rate_pct"], s["answered_when_expected_pct"], s["routing_agreement_pct"],
                 s["retrieval_hit_pct"], s["citation_hit_pct"])
            for name, s in data["segments"].items()
        ]
        lines.append("")
    lines += [
        "## Limits of these figures",
        "",
        "- Hallucination rate and customer satisfaction need people to review a sample. The grounding guardrail is an automatic check, not a substitute.",
        "- Response time is processing time on one machine with no queue. It is not a production measurement.",
        "- 'Citation hit' and 'retrieval hit' compare against the labelled article. Some labels point at a different article from the one whose text matches the ticket.",
        "- Routing agreement is capped near 80% on this data: about a fifth of tickets are labelled escalate although tickets with the same wording are labelled answer, so nothing in the ticket predicts them.",
        "- Small groups (for example one region with a handful of tickets) move several points on one ticket.",
        "",
    ]
    return "\n".join(lines)


def write(metrics: dict, output_dir) -> None:
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (output_dir / "metrics.md").write_text(to_markdown(metrics), encoding="utf-8")
