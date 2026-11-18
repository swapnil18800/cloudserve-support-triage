"""Where the thresholds in src/config.py come from.

Run:  python -m evaluation.tune

Uses the development tickets only, with 5-fold cross-validation, so every
prediction scored here was made by a model that never saw that ticket. It
prints the evidence for four decisions: how to chunk, how sharp the
classifier should be, the confidence threshold, and the relevance threshold.
"""

import json
import warnings

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from src import config
from src.embedder import embed
from src.retrieve import _embedding_text, chunk_document

warnings.filterwarnings("ignore")


def main() -> None:
    tickets = json.loads(config.TRAIN_TICKETS_PATH.read_text(encoding="utf-8"))
    docs = json.loads(config.DOCS_PATH.read_text(encoding="utf-8"))
    texts = [f"{t['subject']}\n{t['body']}".strip() for t in tickets]
    vectors = embed(texts)
    intents = np.array([t["labels"]["intent"] for t in tickets])
    never_auto = np.array([t["labels"]["must_not_auto_respond"] for t in tickets])
    expected_route = np.array([t["labels"]["expected_route"] for t in tickets])
    answerable = np.array([t["labels"]["answerable_from_docs"] for t in tickets])

    print("1. CHUNKING  (share of tickets whose expected article is ranked first / in top 3)")
    by_section = [(p.doc_id, _embedding_text(p)) for d in docs for p in chunk_document(d)]
    whole = [(d["doc_id"], d["content"]) for d in docs]
    for name, chunks in (("whole article", whole), ("one per section", by_section)):
        scores = vectors @ embed([text for _, text in chunks]).T
        ids = [doc_id for doc_id, _ in chunks]
        first = top3 = total = 0
        for i, t in enumerate(tickets):
            expected = t["labels"]["expected_doc_ids"]
            if not expected:
                continue
            ranked: list[str] = []
            for j in np.argsort(-scores[i]):
                if ids[j] not in ranked:
                    ranked.append(ids[j])
            total += 1
            first += ranked[0] in expected
            top3 += any(r in expected for r in ranked[:3])
        print(f"   {name:16s} passages={len(chunks):3d}  first={first / total:.1%}  top3={top3 / total:.1%}  (n={total})")
        if name == "one per section":
            best = scores.max(axis=1)

    print("\n2. CLASSIFIER SHARPNESS  (C controls how confident the model lets itself be)")
    folds = StratifiedKFold(5, shuffle=True, random_state=0)
    chosen = None
    for c in (1, 10, 100, 1000):
        probs = cross_val_predict(LogisticRegression(C=c, max_iter=5000), vectors, intents, cv=folds, method="predict_proba")
        classes = np.unique(intents)
        predicted = classes[probs.argmax(axis=1)]
        confidence = probs.max(axis=1)
        correct = predicted == intents
        print(f"   C={c:<5d} accuracy={correct.mean():.1%}  mean stated confidence={confidence.mean():.1%}  gap={confidence.mean() - correct.mean():+.1%}")
        if c == 100:
            chosen = (probs, classes, predicted, confidence, correct)

    probs, classes, predicted, confidence, correct = chosen
    print("\n3. CALIBRATION at C=100  (stated confidence against how often it was right)")
    for low in (0.0, 0.5, 0.7, 0.8, 0.9, 0.95):
        high = {0.0: 0.5, 0.5: 0.7, 0.7: 0.8, 0.8: 0.9, 0.9: 0.95, 0.95: 1.01}[low]
        group = (confidence >= low) & (confidence < high)
        if group.sum():
            print(f"   {low:.2f}-{min(high, 1):.2f}  n={group.sum():3d}  stated={confidence[group].mean():.1%}  observed={correct[group].mean():.1%}")

    risky = np.isin(classes, config.NEVER_AUTO_INTENTS)
    risk = probs[:, risky].sum(axis=1)
    predicted_never_auto = np.isin(predicted, config.NEVER_AUTO_INTENTS)
    print("\n4. CONFIDENCE THRESHOLD  (never-auto tickets that would be answered must be zero)")
    print("   threshold  would-answer  never-auto-answered  routing-accuracy")
    for threshold in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
        answer = (~predicted_never_auto) & (risk < config.NEVER_AUTO_RISK_THRESHOLD) & (confidence >= threshold)
        route = np.where(answer, "auto_respond", "escalate")
        print(f"   {threshold:.2f}       {answer.mean():6.1%}        {int((answer & never_auto).sum()):3d}                 {(route == expected_route).mean():.1%}")
    ceiling = (np.where(never_auto, "escalate", "auto_respond") == expected_route).mean()
    print(f"   Routing accuracy if intent were known perfectly: {ceiling:.1%}. The rest are tickets the")
    print("   labels escalate although their text matches tickets labelled auto-respond.")

    print("\n5. RELEVANCE THRESHOLD  (best passage score per ticket)")
    for name, mask in (("answerable from docs", answerable), ("feature / unclear requests", np.isin(intents, ["feature_request", "unclear_request"]))):
        q = np.percentile(best[mask], [1, 5, 25, 50])
        print(f"   {name:27s} n={mask.sum():3d}  p1={q[0]:.2f}  p5={q[1]:.2f}  p25={q[2]:.2f}  median={q[3]:.2f}")
    for threshold in (0.25, 0.30, 0.35, 0.40, 0.45):
        print(f"   at {threshold:.2f}: answerable tickets left with no passage = {(best[answerable] < threshold).mean():.1%}")


if __name__ == "__main__":
    main()
