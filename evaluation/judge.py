"""Answer-quality evaluation: a language model grades every answer the system sent.

    python -m evaluation.judge --results evaluation/results/validation_free_model/results.jsonl \
                               --input data/validation_tickets.json \
                               --output evaluation/results/judge_validation

    # with senior agents' reference answers (development tickets only):
    python -m evaluation.judge --results <run>/results.jsonl --input <tickets.json> \
                               --references data/ground_truth_responses.json --output <dir>

Uses prompt PR-03 (prompts/evaluation/judge_v1.md). For each sent answer it records
whether every sentence is grounded in its cited passage, whether the answer
addresses the question actually asked, any forbidden claim, coverage of the
reference's must-mention points, and a 1-5 quality score.

This is an automated proxy for the human review the evaluation framework asks
for (two reviewers, at least fifty answers). The judge can be wrong, and when it
is the same model that drafted the answers it may be lenient towards them. Treat
its hallucination rate as a lower bound to be checked by people, not a
replacement for them.
"""

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from src import config
from src.generate import LLMUnavailable, call_llm
from src.retrieve import get_passage

JUDGE_PROMPT = config.ROOT / "prompts" / "evaluation" / "judge_v1.md"
JUDGE_VERSION = "PR-03 v1.0"
DEFAULT_MUST_NOT_CLAIM = [
    "a refund has been issued",
    "the issue has been fixed on our side",
    "a specific delivery date for a fix",
]


def build_messages(ticket_text: str, outcome: dict, reference: dict | None) -> list[dict]:
    passages = []
    for passage_id in outcome["cited_passage_ids"]:
        passage = get_passage(passage_id)
        if passage:
            passages.append(f"[{passage_id}] {passage.title} / {passage.section}\n{passage.text}")
    ref = {
        "reference_response": (reference or {}).get("reference_response", "(no reference answer for this ticket)"),
        "must_mention": (reference or {}).get("must_mention", []),
        "must_not_claim": (reference or {}).get("must_not_claim", DEFAULT_MUST_NOT_CLAIM),
    }
    user = (
        f"<ticket>\n{ticket_text}\n</ticket>\n\n"
        f"<answer>\n{outcome['response_text']}\n</answer>\n\n"
        f"<passages>\n{chr(10).join(passages)}\n</passages>\n\n"
        f"<reference>\n{json.dumps(ref, indent=1)}\n</reference>"
    )
    return [{"role": "system", "content": JUDGE_PROMPT.read_text(encoding="utf-8")}, {"role": "user", "content": user}]


def parse(raw: str) -> dict | None:
    start, end = (raw or "").find("{"), (raw or "").rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        verdict = json.loads(raw[start : end + 1])
    except json.JSONDecodeError:
        return None
    return verdict if isinstance(verdict, dict) and "grounded" in verdict else None


def pct(part: int, whole: int):
    return round(100 * part / whole, 1) if whole else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Grade sent answers with an LLM judge (prompt PR-03).")
    parser.add_argument("--results", required=True, help="results.jsonl from a harness run")
    parser.add_argument("--input", required=True, help="The ticket file that run processed")
    parser.add_argument("--references", default="", help="Optional ground_truth_responses.json")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    tickets = {t["ticket_id"]: t for t in json.loads(Path(args.input).read_text(encoding="utf-8")) if isinstance(t, dict)}
    references = {}
    if args.references:
        references = {r["ticket_id"]: r for r in json.loads(Path(args.references).read_text(encoding="utf-8"))}
    outcomes = [json.loads(line) for line in Path(args.results).read_text(encoding="utf-8").splitlines() if line.strip()]
    sent = [o for o in outcomes if o["final_action"] == "auto_respond"]

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for number, outcome in enumerate(sent, start=1):
        ticket = tickets.get(outcome["ticket_id"], {})
        text = f"{ticket.get('subject', '')}\n{ticket.get('body', '')}".strip()
        reference = references.get(outcome["ticket_id"])
        messages = build_messages(text, outcome, reference)
        verdict = None
        try:
            verdict = parse(call_llm(messages))
            if verdict is None:
                verdict = parse(call_llm(messages + [{"role": "user", "content": "Reply with the JSON object only."}]))
        except LLMUnavailable as error:
            print(f"[{number}/{len(sent)}] {outcome['ticket_id']} judge unavailable: {error}")
        row = {
            "ticket_id": outcome["ticket_id"],
            "language_fluency": ticket.get("language_fluency", "unknown"),
            "customer_tier": ticket.get("customer_tier", "unknown"),
            "channel": outcome["channel"],
            "label_expected_route": ticket.get("labels", {}).get("expected_route"),
            "has_reference": reference is not None,
            "verdict": verdict,
        }
        rows.append(row)
        state = "unparsed" if verdict is None else f"grounded={verdict.get('grounded')} answers={verdict.get('answers_the_question')} q={verdict.get('quality')}"
        print(f"[{number}/{len(sent)}] {outcome['ticket_id']:<10} {state}", flush=True)

    judged = [r for r in rows if r["verdict"]]
    v = lambda r: r["verdict"]  # noqa: E731
    ungrounded = [r for r in judged if v(r).get("grounded") is False]
    violations = [r for r in judged if v(r).get("must_not_claim_violations")]
    answers = Counter(str(v(r).get("answers_the_question")) for r in judged)
    qualities = [v(r)["quality"] for r in judged if isinstance(v(r).get("quality"), (int, float))]
    mentions = [ok for r in judged if r["has_reference"] for ok in (v(r).get("must_mention_covered") or {}).values()]

    def group(field):
        out = {}
        for name in sorted({r[field] for r in judged}):
            members = [r for r in judged if r[field] == name]
            out[name] = {
                "judged": len(members),
                "hallucination_rate_pct": pct(sum(v(r).get("grounded") is False for r in members), len(members)),
                "fully_answers_pct": pct(sum(v(r).get("answers_the_question") == "yes" for r in members), len(members)),
            }
        return out

    summary = {
        "judge_model": config.MODEL_NAME,
        "judge_prompt": JUDGE_VERSION,
        "results_file": args.results,
        "answers_sent": len(sent),
        "answers_judged": len(judged),
        "hallucination_rate_pct": pct(len(ungrounded), len(judged)),
        "ungrounded_ticket_ids": [r["ticket_id"] for r in ungrounded],
        "must_not_claim_violations": len(violations),
        "answers_the_question": dict(answers),
        "fully_answers_pct": pct(answers.get("yes", 0), len(judged)),
        "mean_quality_1_to_5": round(statistics.mean(qualities), 2) if qualities else None,
        "must_mention_points_checked": len(mentions),
        "must_mention_covered_pct": pct(sum(bool(m) for m in mentions), len(mentions)),
        "by_language_fluency": group("language_fluency"),
        "by_label_expected_route": group("label_expected_route"),
        "by_channel": group("channel"),
    }
    (output / "judgements.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    (output / "judge_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    lines = [
        "# Answer-quality evaluation (LLM judge)",
        "",
        f"Judge `{config.MODEL_NAME}`, prompt {JUDGE_VERSION}, on `{args.results}`.",
        "",
        "| Measure | Result | Target |",
        "|---|---|---|",
        f"| Answers sent / judged | {len(sent)} / {len(judged)} | |",
        f"| Hallucination rate (any ungrounded sentence) | {summary['hallucination_rate_pct']}% | 5% or lower |",
        f"| Forbidden claims (must_not_claim) | {len(violations)} | 0 |",
        f"| Fully answers the question asked | {summary['fully_answers_pct']}% | |",
        f"| Partly / does not answer | {answers.get('partly', 0)} / {answers.get('no', 0)} | |",
        f"| Mean quality, 1 to 5 | {summary['mean_quality_1_to_5']} | |",
        f"| Must-mention points covered | {(str(summary['must_mention_covered_pct']) + '% of ' + str(len(mentions))) if mentions else 'n/a: no reference answers for these tickets'} | |",
        "",
        "| Group | Judged | Hallucination % | Fully answers % |",
        "|---|---|---|---|",
    ]
    for field in ("by_language_fluency", "by_label_expected_route", "by_channel"):
        for name, s in summary[field].items():
            lines.append(f"| {field[3:]}: {name} | {s['judged']} | {s['hallucination_rate_pct']} | {s['fully_answers_pct']} |")
    lines += [
        "",
        "This is an automated proxy for the human review the evaluation framework asks for. The judge",
        "can be wrong, and a judge grading its own model's answers may be lenient, so run it on a",
        "different model where possible (MODEL_NAME and the key in the environment). Treat the",
        "hallucination rate as a lower bound to be checked by people.",
        "",
    ]
    (output / "judge_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
