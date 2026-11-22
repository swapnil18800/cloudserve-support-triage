"""Discovery figures: what the development tickets say before anything is built.

Run:  python -m evaluation.discovery [--input data/development_tickets.json]

Every number in the Stage 1 discovery workbook comes from this script, so
each row of the workbook can be reproduced.
"""

import argparse
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def pct(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def outcomes(rows):
    """Historical outcomes for a group of tickets, from the history block."""
    n = len(rows)
    h = [t["history"] for t in rows]
    return (
        f"n={n:3d}  FCR {pct(sum(x['first_contact_resolution'] for x in h), n):>6}  "
        f"escalated {pct(sum(x['escalated'] for x in h), n):>6}  "
        f"repeat {pct(sum(x['repeat_contact'] for x in h), n):>6}  "
        f"CSAT {statistics.mean(x['csat_rating'] for x in h):.2f}  "
        f"median resolution {statistics.median(x['resolution_time_minutes'] for x in h):5.0f} min"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/development_tickets.json")
    tickets = json.loads(Path(parser.parse_args().input).read_text(encoding="utf-8"))
    n = len(tickets)
    L = lambda t: t["labels"]  # noqa: E731
    H = lambda t: t["history"]  # noqa: E731

    print(f"TOTAL TICKETS {n}\n")
    print("OVERALL HISTORY (the baseline, as humans handled these tickets)")
    print("  " + outcomes(tickets))
    total_minutes = sum(H(t)["resolution_time_minutes"] for t in tickets)
    print(f"  mean resolution {statistics.mean(H(t)['resolution_time_minutes'] for t in tickets):.0f} min, "
          f"total agent-visible minutes {total_minutes}")

    for field in ("channel", "customer_tier", "customer_region", "language_fluency"):
        print(f"\nBY {field.upper()}")
        groups = defaultdict(list)
        for t in tickets:
            groups[t[field]].append(t)
        for name, rows in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            print(f"  {name:14s} {pct(len(rows), n):>6}  " + outcomes(rows))

    print("\nBY URGENCY")
    for name, rows in sorted(defaultdict(list, {u: [t for t in tickets if L(t)['urgency'] == u] for u in ('high', 'medium', 'low')}).items()):
        print(f"  {name:8s} {pct(len(rows), n):>6}  " + outcomes(rows))

    print("\nANSWERABLE FROM DOCUMENTATION")
    answerable = [t for t in tickets if L(t)["answerable_from_docs"]]
    print(f"  {len(answerable)} of {n} = {pct(len(answerable), n)}")
    print("  answerable:     " + outcomes(answerable))
    print("  not answerable: " + outcomes([t for t in tickets if not L(t)["answerable_from_docs"]]))
    esc_answerable = [t for t in answerable if H(t)["escalated"]]
    print(f"  answerable tickets that humans escalated anyway: {len(esc_answerable)} of {len(answerable)} = {pct(len(esc_answerable), len(answerable))}")
    escalated = [t for t in tickets if H(t)["escalated"]]
    print(f"  share of all historical escalations that were answerable from docs: "
          f"{pct(sum(L(t)['answerable_from_docs'] for t in escalated), len(escalated))} of {len(escalated)}")

    print("\nEXPECTED ROUTE (labels) vs WHAT HAPPENED (history)")
    print("  expected route: " + str(dict(Counter(L(t)["expected_route"] for t in tickets))))
    print("  must_not_auto_respond: " + str(dict(Counter(L(t)["must_not_auto_respond"] for t in tickets))))
    should_auto = [t for t in tickets if L(t)["expected_route"] == "auto_respond"]
    print(f"  tickets that should be answerable automatically but humans escalated: "
          f"{sum(H(t)['escalated'] for t in should_auto)} of {len(should_auto)}")

    print("\nBY INTENT (volume, effort share by resolution minutes, outcomes)")
    groups = defaultdict(list)
    for t in tickets:
        groups[L(t)["intent"]].append(t)
    for name, rows in sorted(groups.items(), key=lambda kv: -sum(H(t)["resolution_time_minutes"] for t in kv[1])):
        minutes = sum(H(t)["resolution_time_minutes"] for t in rows)
        print(f"  {name:24s} vol {pct(len(rows), n):>6}  effort {pct(minutes, total_minutes):>6}  "
              f"answerable {pct(sum(L(t)['answerable_from_docs'] for t in rows), len(rows)):>6}  " + outcomes(rows))

    print("\nREPETITION")
    bodies = Counter(re.sub(r"\W+", " ", t["body"].lower()).strip() for t in tickets)
    print(f"  distinct bodies {len(bodies)} across {n} tickets")
    for body, count in bodies.most_common(3):
        print(f"  x{count}: {body[:110]}")

    print("\nDOCUMENTS MOST OFTEN NEEDED")
    docs = Counter(d for t in tickets for d in L(t)["expected_doc_ids"])
    for doc, count in docs.most_common(8):
        print(f"  {doc:16s} {count}")

    print("\nNON-FLUENT vs FLUENT, ANSWERABLE TICKETS ONLY")
    for f in ("fluent", "non_fluent"):
        rows = [t for t in answerable if t["language_fluency"] == f]
        print(f"  {f:10s} " + outcomes(rows))

    print("\nTIER x URGENCY median resolution minutes")
    for tier in ("enterprise", "business", "standard"):
        cells = []
        for u in ("high", "medium", "low"):
            rows = [H(t)["resolution_time_minutes"] for t in tickets if t["customer_tier"] == tier and L(t)["urgency"] == u]
            cells.append(f"{u} {statistics.median(rows):.0f}" if rows else f"{u} n/a")
        print(f"  {tier:10s} " + "  ".join(cells))

    print("\nCSAT DISTRIBUTION")
    print("  " + str(dict(sorted(Counter(H(t)["csat_rating"] for t in tickets).items()))))


if __name__ == "__main__":
    main()
