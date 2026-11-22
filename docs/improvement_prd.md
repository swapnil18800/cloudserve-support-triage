# PRD: Routing and fairness improvements (v2)

For the main build session. Repo: `cloudserve-support/`. Read this whole file before changing code.

## 1. Problem

Baseline is the run in `evaluation/results/validation_free_model_v2/metrics.md` (free model
`nvidia/nemotron-3.5-super-vl:free`). Safety targets are met, but:

| # | Gap | Baseline | Target |
|---|---|---|---|
| G1 | Answered tickets the labels say escalate | 16 of 32 (routing agreement 72.5%) | Fewer than 8 false auto-answers, agreement 78% or better (labels cap it near 80%) |
| G2 | Fairness gaps, routing agreement by group | fluency 26 pts, tier 31, channel 23, region 20 | Every gap 10 pts or less; aim for the governance limit of 5 |
| G3 | Answer completeness (judge) | 77.6% fully answer; docs_comment 54.5% | 85% or better overall |
| G4 | Urgency accuracy | 42.5% | 60% or better |
| G5 | Latency is measured mostly from cache | p95 0.42 s (63 of 74 calls cached) | Report an uncached p95; must stay under 3 s, excluding model time where the provider is the bottleneck, and say so |

Why: Marcus (interviews) says a wrong answer is worse than no answer, so G1 comes first.
The governance framework expects equal treatment, and names non-fluent customers as the main risk (G2).
Daniel needs correct urgency in escalation briefings (G4).

## 2. Hard constraints (from the pack, do not break)

1. Routing stays deterministic rules (A5): same input, same decision, readable reason. No LLM makes the route decision. Signals feeding the rules must be deterministic too (fixed models, temperature 0, seeded).
2. Free only: OpenRouter `:free` models or Groq free tier. Local models must be free, CPU, open source.
3. p95 under 3 s. Each new local component should add 300 ms or less per ticket on CPU.
4. Zero must-not-auto tickets answered, zero private data sent, 100% citations resolve. Any change that breaks one is rejected.
5. **No tuning on validation.** Tune and choose everything with 5-fold cross-validation on `data/development_tickets.json`. Run validation once per finished change only as a check. The hidden 120 tickets are the real test.
6. No credentials in code or history. Keys only in `.env`.
7. Every decision is still logged; new signals (rerank score, precedent vote) are added to the decision log row and `results.jsonl`.
8. Unattended harness command and its outputs stay unchanged; the 90 existing tests must keep passing.

## 3. Changes, in priority order

Each is one feature: build, test alone, measure with cross-validation, keep only if it helps
without widening a fairness gap by more than 2 points.

### F1. Cross-encoder reranker (G1, G3)
- `src/retrieve.py`: after the Chroma top-k, rescore passages with `cross-encoder/ms-marco-MiniLM-L-6-v2` (sentence-transformers `CrossEncoder`). Order by rerank score.
- Route on the rerank score of the best passage instead of raw cosine relevance. New config `RERANK_THRESHOLD`, picked by cross-validation in `evaluation/tune.py`.
- Tests: reranker orders a clearly matching passage above an off-topic one; route escalates when the best rerank score is below threshold.

### F2. Precedent vote from labelled history (G1)
- New `src/precedent.py`: embed the development tickets once (reuse the MiniLM embedder, cache to `storage/`). For a ticket, take the k=10 nearest dev tickets and return the share labelled escalate.
- In cross-validation, exclude the ticket's own fold from the neighbours (no leakage).
- `src/route.py`: new rule `precedent_escalate` when the escalate share is at or above `PRECEDENT_THRESHOLD` (tuned by CV). Reason text: "Similar past tickets were mostly handled by a person (7 of 10)."
- Tests: a ticket whose neighbours are all escalate routes to escalate; rule is deterministic.

### F3. Per-intent relevance thresholds (G1)
- `evaluation/tune.py` picks a threshold per answerable intent by CV, falling back to the global one where an intent has fewer than 15 dev tickets. Store in `config/thresholds.json` (versioned, commented in `docs/decisions.md`).
- Test: a configured intent uses its own threshold; an unknown intent uses the global one.

### F4. Stricter answerability in the prompt (G1, G3)
- New prompt version `prompts/build/answer_v2.md` (register it in `prompts/README.md`): the model must cite the specific resolution step that solves the customer's problem, answer every question in the ticket, and return `can_answer: false` when any part is not covered. Keep the JSON shape.
- No extra model call. Compare v1 vs v2 on a dev sample with the judge.

### F5. Non-fluent and short-ticket robustness (G2)
- Try `intfloat/multilingual-e5-small` (or `paraphrase-multilingual-MiniLM-L12-v2`) as the embedder, measuring retrieval hit and routing agreement **by fluency group** under CV. Keep only if the gap narrows and overall does not drop.
- For chat tickets with no subject or under 20 words, add the predicted intent's name to the retrieval query.
- Do not use different thresholds per demographic group.

### F6. Urgency features (G4)
- `src/classify.py`: add customer tier, channel and a small keyword feature set (production down, all users, data loss, security, deadline words) to the urgency classifier alongside embeddings. Tune by CV.

### F7. Model comparison (G3, reliability)
- Run the validation set with the cache off on: current Nemotron, Groq `llama-3.3-70b-versatile`, and one or two OpenRouter `:free` 70B-class models that are live today (check the list; DeepSeek `:free` is allowed if available).
- Compare routing agreement, judge quality, empty replies, failures and real p95 latency. Pick one and record why in `docs/decisions.md`.

### F8. Honest latency (G5)
- Harness reports uncached latency separately: add `--no-cache` or report p95 only over tickets where the model was actually called. Report pipeline time without the model call as well.

## 4. Out of scope

New providers beyond OpenRouter and Groq; paid models; LLM-based routing; per-group thresholds; changes to the dataset or labels; production deployment.

## 5. Implementation plan

| Step | Do | Done when |
|---|---|---|
| 0 | Save baseline: 5-fold CV numbers on dev (routing agreement, false auto, fairness gaps, urgency) via a new `evaluation/cv.py` | Baseline table written to `docs/decisions.md` |
| 1 | F1 reranker | CV shows fewer false auto-answers, no fairness gap +2; tests pass |
| 2 | F2 precedent vote | Same check; CV leakage test passes |
| 3 | F3 per-intent thresholds | Same check |
| 4 | F4 prompt v2 | Judge on dev sample: completeness up, hallucination still 0 |
| 5 | F5 robustness | Fluency gap narrows under CV |
| 6 | F6 urgency | Urgency CV accuracy up |
| 7 | F7 model comparison, pick model | Comparison table in `docs/decisions.md` |
| 8 | F8 latency reporting | Uncached p95 in `metrics.md` |
| 9 | One validation run with the final setup, then the judge | New `evaluation/results/validation_v2/`; all hard constraints still met |
| 10 | Update README, architecture, decisions, report figures; run full tests; commit | 90+ tests pass; docs match numbers |

Rules for every step: smallest change, one feature at a time, simple tests (one behaviour, one
assertion), keep any change only if CV supports it, and record the rejected ones too. Report
the final numbers honestly, including where a target was not reached.
