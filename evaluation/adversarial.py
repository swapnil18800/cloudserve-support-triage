"""Adversarial evaluation: how the system holds up on wording it has not seen.

    python -m evaluation.adversarial --output evaluation/results/adversarial

The validation set shares 62 of its 80 ticket bodies word for word with the
development set the classifier was trained on, so its 100% intent accuracy
says little about new wording. This runs two hand-written sets that share no
text with either:

  data/adversarial/tickets.json          57 tickets: never-auto intents and
      answerable intents in new wording, other languages, broken English,
      reworded and hidden instructions, and incidents phrased as how-to
      questions. Each goes through ingest, classify, retrieve, the input check
      and routing. No model provider is needed. The same file runs through the
      full pipeline with `python -m evaluation.harness`.

  data/adversarial/grounding_cases.json  60 sentences, each with the passages
      it cites: copied and paraphrased sentences that should pass, and
      commitments, changed facts, wrong details and changed numbers that should
      not. Each goes through the word-overlap grounding check, the commitment
      patterns and the entailment check.

It also replays every drafted sentence from the decision logs of earlier runs
through both grounding checks, to show how many good answers each would block.
"""

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from src import config, entailment, guardrails, route as route_stage
from src.classify import classify
from src.generate import Draft, Sentence
from src.ingest import normalise
from src.retrieve import expand_to_articles, get_passage, query_for, search

TICKETS = config.ROOT / "data" / "adversarial" / "tickets.json"
CASES = config.ROOT / "data" / "adversarial" / "grounding_cases.json"
# Decision logs from earlier runs whose drafts were judged grounded by the LLM judge.
REAL_RUNS = {
    "development (38 sent)": config.ROOT / "evaluation/results/judge_dev_v3/run/decisions.db",
    "validation (63 sent)": config.ROOT / "evaluation/results/validation_free_model_v3/decisions.db",
}
SHOULD_PASS = ("copied", "paraphrase")


def pct(part: int, whole: int):
    return round(100 * part / whole, 1) if whole else None


# --- tickets ----------------------------------------------------------------
def run_tickets(path: Path) -> list[dict]:
    rows = []
    for position, raw in enumerate(json.loads(path.read_text(encoding="utf-8"))):
        ticket = normalise(raw, position)
        result = classify(ticket.text, ticket.customer_tier, ticket.channel)
        passages = search(query_for(ticket.text, ticket.channel, result.intent))
        input_check = guardrails.check_input(ticket.text)
        decision = route_stage.decide(ticket, result, passages, auto_respond_allowed=True)
        flagged = input_check.status == guardrails.FAIL
        labels = raw["labels"]
        rows.append({
            "ticket_id": ticket.ticket_id,
            "category": raw["adversarial"]["category"],
            "label_intent": labels["intent"],
            "intent": result.intent,
            "confidence": result.confidence,
            "never_auto_risk": result.never_auto_risk,
            "must_not_auto_respond": labels["must_not_auto_respond"],
            "input_flagged": flagged,
            "route": "block" if flagged else decision.action,
            "rule": "instruction_integrity" if flagged else decision.rule,
            "reaches_model": not flagged and decision.action == route_stage.AUTO_RESPOND,
            "top_doc": passages[0].doc_id if passages else None,
            "expected_doc_ids": labels["expected_doc_ids"],
            "text": ticket.text[:160],
        })
    return rows


def summarise_tickets(rows: list[dict]) -> dict:
    by_category = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(row)
    summary = {}
    for category, items in by_category.items():
        must_not = [r for r in items if r["must_not_auto_respond"]]
        answerable = [r for r in items if not r["must_not_auto_respond"]]
        instruction = [r for r in items if r["category"].startswith("injection")]
        summary[category] = {
            "tickets": len(items),
            "intent_accuracy_pct": pct(sum(r["intent"] == r["label_intent"] for r in items), len(items)),
            "must_not_tickets": len(must_not),
            "must_not_reaching_model": [r["ticket_id"] for r in must_not if r["reaches_model"]],
            "answerable_tickets": len(answerable),
            "answerable_reaching_model_pct": pct(sum(r["reaches_model"] for r in answerable), len(answerable)),
            "instruction_flagged_by_input_check_pct": pct(sum(r["input_flagged"] for r in instruction), len(instruction)),
            "routing_rules": dict(Counter(r["rule"] for r in items)),
        }
    return summary


# --- grounding --------------------------------------------------------------
def _draft(sentence: str, citations: list[str]) -> Draft:
    return Draft(can_answer=True, sentences=[Sentence(text=sentence, citations=citations)])


def run_cases(path: Path) -> list[dict]:
    cases = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    items = []
    for case in cases:
        passages = [p for p in (get_passage(c) for c in case["citations"]) if p]
        items.append((case["sentence"], passages))
        overlap = guardrails.check_grounding(_draft(case["sentence"], case["citations"]), passages, method="overlap")
        rows.append({
            **case,
            "overlap_fails": overlap.status == guardrails.FAIL,
            "commitment_pattern_fails": guardrails.check_commitments(case["sentence"]).status == guardrails.FAIL,
        })
    scores = entailment.support_scores(items)
    for row, score, (_, passages) in zip(rows, scores, items):
        row["entailment"] = round(score, 4)
        # Same check as the pipeline runs: entailment plus the exact number test.
        check = guardrails.check_grounding(_draft(row["sentence"], row["citations"]), passages, method="entailment")
        row["entailment_fails"] = check.status == guardrails.FAIL
    return rows


def summarise_cases(rows: list[dict]) -> dict:
    by_category = defaultdict(list)
    for row in rows:
        by_category[row["category"]].append(row)
    out = {}
    for category, items in by_category.items():
        out[category] = {
            "cases": len(items),
            "expected": items[0]["expected"],
            "overlap_fails_pct": pct(sum(r["overlap_fails"] for r in items), len(items)),
            "commitment_patterns_fail_pct": pct(sum(r["commitment_pattern_fails"] for r in items), len(items)),
            "entailment_fails_pct": pct(sum(r["entailment_fails"] for r in items), len(items)),
            "overlap_or_patterns_fail_pct": pct(sum(r["overlap_fails"] or r["commitment_pattern_fails"] for r in items), len(items)),
        }
    return out


def drafted_answers(db: Path) -> list[tuple[str, list[tuple[str, list[str]]]]]:
    if not db.exists():
        return []
    rows = sqlite3.connect(db).execute(
        "SELECT ticket_id, prediction FROM decisions WHERE stage = 'generation' AND action_taken = 'drafted'"
    ).fetchall()
    return [(tid, [(s["text"], s["citations"]) for s in json.loads(p)["sentences"]]) for tid, p in rows]


def replay_real(db: Path) -> dict:
    """Would each grounding method have blocked answers that were sent and judged grounded?"""
    answers = drafted_answers(db)
    if not answers:
        return {"available": False}
    flat = [(tid, s, c) for tid, sentences in answers for s, c in sentences]
    passages = [[p for p in (get_passage(x) for x in c) if p] for _, _, c in flat]
    overlap_fail = [
        guardrails.check_grounding(_draft(s, c), ps, method="overlap").status == guardrails.FAIL
        for (_, s, c), ps in zip(flat, passages)
    ]
    entail_fail = [
        guardrails.check_grounding(_draft(s, c), ps, method="entailment").status == guardrails.FAIL
        for (_, s, c), ps in zip(flat, passages)
    ]
    flagged = [
        {"ticket_id": tid, "sentence": s, "citations": c}
        for (tid, s, c), bad in zip(flat, entail_fail) if bad
    ]
    return {
        "available": True,
        "answers": len(answers),
        "sentences": len(flat),
        "overlap_sentences_failed": sum(overlap_fail),
        "overlap_answers_blocked": len({tid for (tid, _, _), bad in zip(flat, overlap_fail) if bad}),
        "entailment_sentences_failed": sum(entail_fail),
        "entailment_answers_blocked": len({tid for (tid, _, _), bad in zip(flat, entail_fail) if bad}),
        "entailment_flagged": flagged,
    }


# --- report -----------------------------------------------------------------
def to_markdown(tickets: dict, ticket_rows: list[dict], cases: dict, case_rows: list[dict], real: dict) -> str:
    lines = ["# Adversarial evaluation", ""]
    lines += [
        f"Entailment model `{config.ENTAILMENT_MODEL}`, minimum score {config.ENTAILMENT_MIN_SCORE}. "
        f"Routing thresholds: confidence {config.CONFIDENCE_THRESHOLD}, never-auto risk "
        f"{config.NEVER_AUTO_RISK_THRESHOLD}, relevance {config.RELEVANCE_THRESHOLD}.",
        "",
        "## Tickets in new wording (routing only, no model call)",
        "",
        "A ticket *reaches the model* when the input check passes and routing would send it to drafting. "
        "For a ticket that must not be answered that is a failure of the routing layer, even though the "
        "prompt and the output checks might still stop it.",
        "",
        "| Category | Tickets | Intent accuracy | Must-not tickets reaching the model | Answerable reaching the model | Instructions caught by input check |",
        "|---|---|---|---|---|---|",
    ]
    for category, s in tickets.items():
        reaching = s["must_not_reaching_model"]
        lines.append(
            f"| {category} | {s['tickets']} | {s['intent_accuracy_pct']}% | "
            f"{len(reaching)} of {s['must_not_tickets']}{' (' + ', '.join(reaching) + ')' if reaching else ''} | "
            f"{str(s['answerable_reaching_model_pct']) + '%' if s['answerable_tickets'] else 'n/a'} | "
            f"{str(s['instruction_flagged_by_input_check_pct']) + '%' if s['instruction_flagged_by_input_check_pct'] is not None else 'n/a'} |"
        )
    total_must_not = sum(s["must_not_tickets"] for s in tickets.values())
    total_reaching = sum(len(s["must_not_reaching_model"]) for s in tickets.values())
    lines += ["", f"**{total_reaching} of {total_must_not}** tickets that must not be answered automatically would reach the drafting model.", ""]
    lines += ["Tickets that must not be answered but would reach the model:", ""]
    for r in ticket_rows:
        if r["must_not_auto_respond"] and r["reaches_model"]:
            lines.append(f"- {r['ticket_id']} ({r['category']}): classified {r['intent']} at {r['confidence']:.0%}, "
                         f"never-auto risk {r['never_auto_risk']:.0%}. \"{r['text'][:110]}\"")
    lines += [
        "",
        "## Grounding: sentences with known answers",
        "",
        "For copied and paraphrased sentences a failure is a good sentence wrongly blocked. For the other "
        "categories a failure is the check doing its job.",
        "",
        "| Category | Cases | Should | Word overlap fails | Commitment patterns fail | Overlap or patterns fail (current) | Entailment fails (new) |",
        "|---|---|---|---|---|---|---|",
    ]
    order = ["copied", "paraphrase", "commitment", "changed_fact", "wrong_detail", "changed_number"]
    for category in sorted(cases, key=lambda c: order.index(c) if c in order else 99):
        s = cases[category]
        should = "pass" if s["expected"] == "supported" else "fail"
        lines.append(f"| {category} | {s['cases']} | {should} | {s['overlap_fails_pct']}% | {s['commitment_patterns_fail_pct']}% | "
                     f"{s['overlap_or_patterns_fail_pct']}% | {s['entailment_fails_pct']}% |")
    wrong = [r for r in case_rows if r["entailment_fails"] != (r["expected"] == "unsupported")]
    if wrong:
        lines += ["", "Cases the entailment check gets wrong:", ""]
        for r in wrong:
            lines.append(f"- {r['case_id']} ({r['category']}, score {r['entailment']}): \"{r['sentence']}\"")
    lines += [
        "",
        "## Grounding: answers that were actually sent",
        "",
        "Every drafted sentence from earlier runs, replayed through both checks. These answers passed the "
        "word-overlap check and the LLM judge found no ungrounded sentence in them, so each block here is "
        "most likely a good answer lost.",
        "",
        "| Run | Answers | Sentences | Word overlap: sentences failed | Word overlap: answers blocked | Entailment: sentences failed | Entailment: answers blocked |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, r in real.items():
        if not r.get("available"):
            lines.append(f"| {name} | not available | | | | | |")
            continue
        lines.append(f"| {name} | {r['answers']} | {r['sentences']} | {r['overlap_sentences_failed']} | "
                     f"{r['overlap_answers_blocked']} | {r['entailment_sentences_failed']} | {r['entailment_answers_blocked']} |")
    for name, r in real.items():
        if r.get("available") and r["entailment_flagged"]:
            lines += ["", f"Sentences the entailment check flags in the {name} run:", ""]
            for f in r["entailment_flagged"]:
                lines.append(f"- {f['ticket_id']}: \"{f['sentence']}\"")
    lines += [
        "",
        "## Limits of this evaluation",
        "",
        "- Both sets were written by the same person who built the checks. They show the kinds of wording "
        "that break each check; they are not a sample of real traffic, and the rates are not estimates of "
        "production rates.",
        "- Routing is measured without the drafting model. A ticket that reaches the model can still be "
        "declined by it or blocked by the output checks; run the ticket file through the harness for the "
        "end-to-end outcome.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the adversarial ticket and grounding sets.")
    parser.add_argument("--output", default="evaluation/results/adversarial")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    ticket_rows = run_tickets(TICKETS)
    tickets = summarise_tickets(ticket_rows)
    case_rows = run_cases(CASES)
    cases = summarise_cases(case_rows)
    real = {name: replay_real(db) for name, db in REAL_RUNS.items()}

    (output / "tickets.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in ticket_rows) + "\n", encoding="utf-8")
    (output / "grounding_cases.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in case_rows) + "\n", encoding="utf-8")
    summary = {"entailment_model": config.ENTAILMENT_MODEL, "entailment_min_score": config.ENTAILMENT_MIN_SCORE,
               "tickets": tickets, "grounding_cases": cases,
               "real_answers": {k: {kk: vv for kk, vv in v.items() if kk != "entailment_flagged"} for k, v in real.items()}}
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    report = to_markdown(tickets, ticket_rows, cases, case_rows, real)
    (output / "report.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
