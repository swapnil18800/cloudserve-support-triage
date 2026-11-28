"""Two independent assessors and their agreement, for the hallucination measure.

The evaluation framework asks for at least fifty sent answers to be assessed
independently by two people, with the agreement rate reported. This script
compares any two assessors' verdict files. It was run on two AI assessors
(deepseek-chat and Claude Opus 5.5, blind to each other), and on the two
reviewed files in which a person (Jyotsna, Aman) confirmed or adjusted each
AI's verdicts. That is a review of AI verdicts, not independent human
assessment, and each output says who the assessors were.

    # 1. a blind packet: ticket, answer and cited passages, no verdicts
    python -m evaluation.agreement packet --results <run>/results.jsonl \
        --input data/validation_tickets.json --output <dir>/packet.jsonl

    # 2. each assessor writes one JSON line per ticket with the PR-03 fields
    #    (ticket_id, grounded, ungrounded_sentences, answers_the_question, quality)

    # 3. agreement between the two
    python -m evaluation.agreement compare --a <dir>/assessor_a.jsonl --b <dir>/assessor_b.jsonl \
        --output <dir>/agreement.md
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from src.retrieve import get_passage


def sentences_with_citations(outcome: dict) -> list[dict]:
    """The sent answer as sentences, each with the passage ids its [n] marks point to."""
    import re

    ids = outcome.get("cited_passage_ids", [])
    lines = (outcome.get("response_text") or "").split("\n")
    body = lines[: lines.index("Sources")] if "Sources" in lines else lines
    out = []
    for line in [l for l in body if l.strip()][1:]:  # first line is the automated-answer notice
        marks = [int(n) for n in re.findall(r"\[(\d+)\]", line)]
        out.append({"text": re.sub(r"\s*\[\d+\]", "", line).strip(), "citations": [ids[n - 1] for n in marks if 0 < n <= len(ids)]})
    return out


def make_packet(results: str, tickets_file: str, output: str) -> int:
    tickets = {t["ticket_id"]: t for t in json.loads(Path(tickets_file).read_text()) if isinstance(t, dict)}
    rows = []
    for line in Path(results).read_text().splitlines():
        outcome = json.loads(line)
        if outcome["final_action"] != "auto_respond":
            continue
        ticket = tickets.get(outcome["ticket_id"], {})
        sentences = sentences_with_citations(outcome)
        cited = sorted({c for s in sentences for c in s["citations"]})
        rows.append({
            "ticket_id": outcome["ticket_id"],
            "ticket": f"{ticket.get('subject', '')}\n{ticket.get('body', '')}".strip(),
            "answer_sentences": sentences,
            "passages": {pid: get_passage(pid).text for pid in cited if get_passage(pid)},
        })
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    Path(output).write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return len(rows)


def load(path: str) -> dict:
    rows = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            rows[r["ticket_id"]] = r.get("verdict", r)
    return rows


def kappa(pairs: list[tuple]) -> float | None:
    """Cohen's kappa for two raters. None when chance agreement is total (no variation)."""
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return None if expected == 1 else round((observed - expected) / (1 - expected), 3)


def compare(a_path: str, b_path: str, output: str, a_name: str, b_name: str) -> str:
    a, b = load(a_path), load(b_path)
    common = sorted(set(a) & set(b))
    lines = [f"# Two-assessor review of {len(common)} sent answers", "",
             f"Assessor A: {a_name}. Assessor B: {b_name}.",
             "Neither assessor saw the other's verdicts.", "",
             "| Measure | Assessor A | Assessor B | Agreement | Cohen's kappa |", "|---|---|---|---|---|"]
    for field, label in (("grounded", "Every sentence supported (grounded)"), ("answers_the_question", "Answers the question (yes / partly / no)")):
        pairs = [(a[t].get(field), b[t].get(field)) for t in common]
        agree = sum(x == y for x, y in pairs)
        k = kappa(pairs)
        fa, fb = Counter(str(x) for x, _ in pairs), Counter(str(y) for _, y in pairs)
        lines.append(f"| {label} | {dict(fa)} | {dict(fb)} | {agree}/{len(pairs)} ({100 * agree / len(pairs):.1f}%) | "
                     f"{'undefined: no variation' if k is None else k} |")
    ungrounded_a = [t for t in common if a[t].get("grounded") is False]
    ungrounded_b = [t for t in common if b[t].get("grounded") is False]
    either = sorted(set(ungrounded_a) | set(ungrounded_b))
    qa = [a[t]["quality"] for t in common if isinstance(a[t].get("quality"), (int, float))]
    qb = [b[t]["quality"] for t in common if isinstance(b[t].get("quality"), (int, float))]
    lines += ["",
              f"Hallucination rate (any unsupported sentence): A {100 * len(ungrounded_a) / len(common):.1f}%, "
              f"B {100 * len(ungrounded_b) / len(common):.1f}%, either assessor {100 * len(either) / len(common):.1f}%.",
              f"Mean quality (1 to 5): A {sum(qa) / len(qa):.2f}, B {sum(qb) / len(qb):.2f}.", "",
              "## Answers either assessor flagged as not fully grounded", ""]
    for t in either:
        lines.append(f"- **{t}**: A {'flagged' if t in ungrounded_a else 'passed'}, B {'flagged' if t in ungrounded_b else 'passed'}. "
                     + " ".join(f"B quotes: \"{s}\"" for s in (b[t].get("ungrounded_sentences") or [])[:2])
                     + " ".join(f" A quotes: \"{s}\"" for s in (a[t].get("ungrounded_sentences") or [])[:2]))
    if not either:
        lines.append("None.")
    text = "\n".join(lines) + "\n"
    Path(output).write_text(text)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("packet")
    p.add_argument("--results", required=True)
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    c = sub.add_parser("compare")
    c.add_argument("--a", required=True)
    c.add_argument("--b", required=True)
    c.add_argument("--a-name", default="assessor A")
    c.add_argument("--b-name", default="assessor B")
    c.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.cmd == "packet":
        print(f"wrote {make_packet(args.results, args.input, args.output)} answers to {args.output}")
    else:
        print(compare(args.a, args.b, args.output, args.a_name, args.b_name))


if __name__ == "__main__":
    main()
