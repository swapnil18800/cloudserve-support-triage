"""Evaluation harness: one command, any ticket file, no supervision.

    python -m evaluation.harness --input data/validation_tickets.json --output evaluation/results/

Processes every ticket in the input file, in order. A ticket that misbehaves
is escalated and the run carries on; nothing is skipped and nothing is
retried by hand. When it finishes the output directory holds:

    results.jsonl   one line per ticket: what was decided, why, and the text
    decisions.db    the SQLite decision log for this run
    metrics.json    every figure, machine readable
    metrics.md      the same figures as a readable report
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from evaluation import metrics
from src import config, generate
from src.logging_store import DecisionLog
from src.pipeline import process_ticket, warm_up


def load_tickets(path: Path) -> list:
    data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
    if isinstance(data, dict):
        for key in ("tickets", "data", "items"):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    if not isinstance(data, list):
        return [data]
    return data


def run(input_path: str, output_path: str, limit: int = 0) -> dict:
    source = Path(input_path)
    output = Path(output_path)
    output.mkdir(parents=True, exist_ok=True)

    tickets = load_tickets(source)
    if limit:
        tickets = tickets[:limit]

    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    started = time.perf_counter()
    print(f"Loading models and index ... ", end="", flush=True)
    ready = warm_up()
    print(f"{ready['passages']} passages indexed, classifier trained on {ready['training_tickets']} tickets.")
    if not config.LLM_API_KEY:
        print("WARNING: no model API key found. Tickets that need a drafted answer will be escalated.")

    log = DecisionLog(output / "decisions.db")
    outcomes = []
    results_file = output / "results.jsonl"
    with results_file.open("w", encoding="utf-8") as handle:
        for position, raw in enumerate(tickets):
            outcome = process_ticket(raw, log, position).model_dump()
            outcomes.append(outcome)
            handle.write(json.dumps(outcome, ensure_ascii=False) + "\n")
            handle.flush()
            print(f"[{position + 1}/{len(tickets)}] {outcome['ticket_id']:<12} {outcome['final_action']:<12} "
                  f"{outcome['latency_seconds']:6.2f}s  {outcome['rule']}", flush=True)

    run_info = {
        "run_id": log.run_id,
        "input": str(source),
        "output": str(output),
        "started_at": started_at,
        "duration_seconds": round(time.perf_counter() - started, 1),
        "model": config.MODEL_NAME,
        "provider": config.LLM_BASE_URL or "none configured",
        "prompt_version": config.PROMPT_VERSION,
        "confidence_threshold": config.CONFIDENCE_THRESHOLD,
        "relevance_threshold": config.RELEVANCE_THRESHOLD,
        "llm_cache_enabled": config.LLM_CACHE_ENABLED,
    }
    report = metrics.compute(tickets, outcomes, log.reconcile(len(tickets)), dict(generate.STATS), run_info)
    metrics.write(report, output)
    log.close()

    volume = report["volume"]
    print(f"\nDone in {run_info['duration_seconds']} s. {volume['tickets_processed']} processed: "
          f"{volume['answered_automatically']} answered, {volume['escalated']} escalated, "
          f"{volume['blocked_by_guardrails']} blocked. Decision log reconciles: "
          f"{report['governance']['decision_log']['reconciles']}.")
    print(f"Report: {output / 'metrics.md'}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the support pipeline over a ticket file, unattended.")
    parser.add_argument("--input", required=True, help="Path to a JSON file of tickets.")
    parser.add_argument("--output", required=True, help="Directory to write results into.")
    parser.add_argument("--limit", type=int, default=0, help="Only process the first N tickets (for a quick check).")
    args = parser.parse_args()
    try:
        run(args.input, args.output, args.limit)
    except FileNotFoundError:
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as error:
        print(f"Input file is not valid JSON: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
