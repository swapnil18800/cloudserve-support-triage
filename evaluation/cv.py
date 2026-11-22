"""Five-fold cross-validation of routing changes on the 500 development tickets.

    python -m evaluation.cv

Every candidate change in docs/improvement_prd.md is measured here before it is
allowed into the system, and nothing is tuned on the validation tickets. Each
fold trains the classifier on the other four folds, chooses any threshold on
those four folds only, and is scored on the held-out fold. The routing
simulated here is the decision taken before any model call; the model can
still decline or a guardrail can still block afterwards, so the live
answered rate is a little lower than the simulated one.

Variants:
  base        the routing in src/route.py as it stood (confidence, never-auto, relevance 0.40)
  rerank      F1: route on a cross-encoder score of the best passage instead of cosine relevance
  precedent   F2: escalate when most of the 10 most similar past tickets were escalated
  per_intent  F3: a relevance threshold per intent instead of one global threshold
  short_query F5: for short chat tickets, add the predicted intent to the search query
Urgency (F6): embeddings alone against embeddings plus tier, channel and keyword flags.

Writes evaluation/results/cv/cv_report.md and cv_summary.json.
"""

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from src import config
from src.embedder import embed
from src.ingest import normalise
from src.retrieve import search

FOLDS = 5
SEED = 7
GROUPS = ("language_fluency", "customer_tier", "channel", "customer_region")
OUT = config.ROOT / "evaluation" / "results" / "cv"
URGENT_WORDS = re.compile(
    r"\b(production|prod|down|outage|all (of our )?users|data loss|lost data|urgent|asap|immediately|"
    r"critical|deadline|today|blocked|cannot (log|sign)|security|breach)\b",
    re.IGNORECASE,
)


def folds(n: int) -> list[int]:
    order = list(range(n))
    random.Random(SEED).shuffle(order)
    assignment = [0] * n
    for position, index in enumerate(order):
        assignment[index] = position % FOLDS
    return assignment


def route(intent_probs, classes, relevance, *, conf_t=None, rel_t=None, precedent=None, prec_t=None):
    """The pre-generation routing rules, as numbers. True means answer automatically."""
    conf_t = config.CONFIDENCE_THRESHOLD if conf_t is None else conf_t
    rel_t = config.RELEVANCE_THRESHOLD if rel_t is None else rel_t
    best = int(np.argmax(intent_probs))
    intent = classes[best]
    risk = sum(p for c, p in zip(classes, intent_probs) if c in config.NEVER_AUTO_INTENTS)
    if intent in config.NEVER_AUTO_INTENTS or risk >= config.NEVER_AUTO_RISK_THRESHOLD:
        return False, intent
    if intent_probs[best] < conf_t:
        return False, intent
    if relevance < rel_t:
        return False, intent
    if precedent is not None and prec_t is not None and precedent >= prec_t:
        return False, intent
    return True, intent


def score(tickets, decisions) -> dict:
    labels = [t["labels"]["expected_route"] == "auto_respond" for t in tickets]
    agree = [d == l for d, l in zip(decisions, labels)]
    gaps = {}
    for field in GROUPS:
        by = defaultdict(list)
        for t, ok in zip(tickets, agree):
            by[t.get(field, "unknown")].append(ok)
        rates = {g: 100 * sum(v) / len(v) for g, v in by.items() if len(v) >= 5}
        gaps[field] = round(max(rates.values()) - min(rates.values()), 1) if len(rates) > 1 else 0.0
    return {
        "routing_agreement_pct": round(100 * sum(agree) / len(agree), 1),
        "answered_pct": round(100 * sum(decisions) / len(decisions), 1),
        "answered_and_labelled_answer_pct": round(100 * sum(d and l for d, l in zip(decisions, labels)) / len(labels), 1),
        "false_auto": sum(d and not l for d, l in zip(decisions, labels)),
        "missed_answerable": sum(l and not d for d, l in zip(decisions, labels)),
        "never_auto_answered": sum(d and t["labels"]["must_not_auto_respond"] for d, t in zip(decisions, tickets)),
        "fairness_gap_pts": gaps,
        "largest_gap_pts": max(gaps.values()),
    }


def best_threshold(values, labels, eligible, grid):
    """The threshold on `values` (answer when value >= t) that maximises agreement on training tickets."""
    best_t, best_ok = grid[0], -1
    for t in grid:
        ok = sum((e and v >= t) == l for v, l, e in zip(values, labels, eligible))
        if ok > best_ok:
            best_t, best_ok = t, ok
    return best_t


def main() -> None:
    from sklearn.linear_model import LogisticRegression

    tickets = json.loads(config.TRAIN_TICKETS_PATH.read_text(encoding="utf-8"))
    texts = [normalise(t, i).text for i, t in enumerate(tickets)]
    vectors = embed(texts)
    fold_of = folds(len(tickets))
    labels = [t["labels"]["expected_route"] == "auto_respond" for t in tickets]
    print(f"{len(tickets)} development tickets, {FOLDS} folds")

    # Retrieval does not learn from labels, so it is computed once.
    retrieved = [search(text, top_k=config.RETRIEVAL_TOP_K, min_score=0.0) for text in texts]
    relevance = [r[0].score if r else 0.0 for r in retrieved]

    print("Scoring passages with the cross-encoder ...")
    from sentence_transformers import CrossEncoder

    encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    rerank = []
    for text, passages in zip(texts, retrieved):
        if not passages:
            rerank.append(-99.0)
            continue
        pairs = [(text, f"{p.title}. {p.text}") for p in passages]
        rerank.append(float(max(encoder.predict(pairs))))

    probs = [None] * len(tickets)
    classes = None
    precedent = [0.0] * len(tickets)
    urgency_base = [None] * len(tickets)
    urgency_rich = [None] * len(tickets)
    choices = defaultdict(list)
    decisions = defaultdict(lambda: [False] * len(tickets))

    def extra_features(t, text):
        tier = [t.get("customer_tier") == v for v in ("standard", "business", "enterprise")]
        chan = [t.get("channel") == v for v in ("email", "chat", "docs_comment", "forum")]
        words = len(URGENT_WORDS.findall(text))
        return np.array(tier + chan + [min(words, 3) / 3, len(text) > 400], dtype=float)

    rich = np.hstack([vectors, np.array([extra_features(t, x) for t, x in zip(tickets, texts)])])

    for k in range(FOLDS):
        train = [i for i in range(len(tickets)) if fold_of[i] != k]
        test = [i for i in range(len(tickets)) if fold_of[i] == k]
        intent_model = LogisticRegression(C=100, max_iter=5000).fit(vectors[train], [tickets[i]["labels"]["intent"] for i in train])
        classes = list(intent_model.classes_)
        fold_probs = intent_model.predict_proba(vectors[test])
        for i, p in zip(test, fold_probs):
            probs[i] = p

        u_labels = [tickets[i]["labels"]["urgency"] for i in train]
        base_u = LogisticRegression(C=1, max_iter=5000).fit(vectors[train], u_labels)
        rich_u = LogisticRegression(C=1, max_iter=5000).fit(rich[train], u_labels)
        for i, a, b in zip(test, base_u.predict(vectors[test]), rich_u.predict(rich[test])):
            urgency_base[i], urgency_rich[i] = a, b

        # Precedent: share of the 10 nearest training tickets labelled escalate.
        sims = vectors[test] @ vectors[train].T
        for row, i in enumerate(test):
            nearest = np.argsort(-sims[row])[:10]
            precedent[i] = sum(not labels[train[j]] for j in nearest) / 10

        # Training-fold versions of each signal, to choose thresholds without the test fold.
        train_probs = intent_model.predict_proba(vectors[train])
        train_sims = vectors[train] @ vectors[train].T
        np.fill_diagonal(train_sims, -1)  # a ticket is not its own precedent
        train_prec = [sum(not labels[train[j]] for j in np.argsort(-train_sims[r])[:10]) / 10 for r in range(len(train))]
        eligible = [route(p, classes, 1.0)[0] for p in train_probs]  # passes everything except relevance
        train_labels = [labels[i] for i in train]

        rel_t = config.RELEVANCE_THRESHOLD
        rr_t = best_threshold([rerank[i] for i in train], train_labels, eligible, list(np.arange(-8, 8.01, 0.25)))
        choices["rerank_threshold"].append(rr_t)
        base_ok = [e and relevance[i] >= rel_t for e, i in zip(eligible, train)]
        pr_t = best_threshold([-v for v in train_prec], train_labels, base_ok, [-x / 10 for x in range(11, -1, -1)])
        prec_t = -pr_t + 1e-9  # escalate when the share is above this
        choices["precedent_escalate_share_over"].append(round(prec_t, 2))

        # F3: per-intent relevance thresholds chosen on training tickets with at least 15 of that intent.
        train_intent = [classes[int(np.argmax(p))] for p in train_probs]
        per_intent = {}
        for name, n in Counter(train_intent).items():
            members = [j for j, x in enumerate(train_intent) if x == name]
            if n >= 15 and name not in config.NEVER_AUTO_INTENTS:
                per_intent[name] = best_threshold(
                    [relevance[train[j]] for j in members], [train_labels[j] for j in members],
                    [eligible[j] for j in members], [round(x, 2) for x in np.arange(0.30, 0.81, 0.05)],
                )
        choices["per_intent_thresholds"].append(per_intent)

        for i in test:
            decisions["base"][i] = route(probs[i], classes, relevance[i])[0]
            ok, intent = route(probs[i], classes, 1.0)
            decisions["rerank"][i] = ok and rerank[i] >= rr_t
            decisions["precedent"][i] = route(probs[i], classes, relevance[i], precedent=precedent[i], prec_t=prec_t)[0]
            decisions["per_intent"][i] = route(probs[i], classes, relevance[i], rel_t=per_intent.get(intent, rel_t))[0]
            decisions["rerank+precedent"][i] = decisions["rerank"][i] and precedent[i] < prec_t

    # F5: short chat tickets search with the predicted intent added. Retrieval is label-free, so this
    # only needs the out-of-fold intent.
    for i, (t, text) in enumerate(zip(tickets, texts)):
        intent = classes[int(np.argmax(probs[i]))]
        short = t.get("channel") == "chat" and len(text.split()) < 20
        rel = relevance[i]
        if short:
            found = search(f"{text}\n{intent.replace('_', ' ')}", top_k=config.RETRIEVAL_TOP_K, min_score=0.0)
            rel = found[0].score if found else 0.0
        decisions["short_query"][i] = route(probs[i], classes, rel)[0]

    results = {name: score(tickets, d) for name, d in decisions.items()}
    for name, groups in (("all", None),):
        pass
    urgency = {
        "majority_baseline_pct": round(100 * Counter(t["labels"]["urgency"] for t in tickets).most_common(1)[0][1] / len(tickets), 1),
        "embeddings_only_pct": round(100 * np.mean([u == t["labels"]["urgency"] for u, t in zip(urgency_base, tickets)]), 1),
        "embeddings_plus_tier_channel_keywords_pct": round(100 * np.mean([u == t["labels"]["urgency"] for u, t in zip(urgency_rich, tickets)]), 1),
    }
    summary = {"tickets": len(tickets), "folds": FOLDS, "seed": SEED, "variants": results, "urgency": urgency,
               "thresholds_chosen_per_fold": {k: v for k, v in choices.items()}}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cv_summary.json").write_text(json.dumps(summary, indent=2, default=float), encoding="utf-8")

    lines = ["# Cross-validated routing changes (500 development tickets, 5 folds)", "",
             "| Variant | Agreement % | Answered % | Answered and labelled answer % | False auto | Missed | Never-auto answered | Fluency gap | Tier gap | Channel gap | Region gap |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, r in results.items():
        g = r["fairness_gap_pts"]
        lines.append(f"| {name} | {r['routing_agreement_pct']} | {r['answered_pct']} | {r['answered_and_labelled_answer_pct']} | "
                     f"{r['false_auto']} | {r['missed_answerable']} | {r['never_auto_answered']} | {g['language_fluency']} | "
                     f"{g['customer_tier']} | {g['channel']} | {g['customer_region']} |")
    lines += ["", "| Urgency | Accuracy % |", "|---|---|"] + [f"| {k} | {v} |" for k, v in urgency.items()]
    lines += ["", f"Thresholds chosen on the training folds: rerank {choices['rerank_threshold']}, "
                  f"precedent escalate share over {choices['precedent_escalate_share_over']}.", ""]
    (OUT / "cv_report.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
