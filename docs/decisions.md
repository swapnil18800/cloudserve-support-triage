# Design decisions and the evidence for them

Every number here comes from the 500 development tickets and can be reproduced with
`python -m evaluation.tune`. Validation figures are in `evaluation/results/`.

## 1. What the data says before any design

| Finding | Evidence |
|---|---|
| Most tickets are already answered in the documentation | 357 of 500 (71%) are labelled answerable from the 29 articles |
| Four ticket types must never be auto-answered | security_incident, compliance_request, feature_request, unclear_request: 87 tickets, every one flagged `must_not_auto_respond` and labelled escalate |
| Tickets are highly repetitive | 500 tickets contain 215 distinct bodies |
| Subjects are unreliable | A ticket titled "Database restore taking hours" can have a body about connection pool errors |
| A quarter of tickets are in non-fluent English | 120 of 500 |
| Chat tickets have no subject | 155 of 500 |

## 2. Classification is a small trained model, not a language model call

Sentence embeddings (`all-MiniLM-L6-v2`) into logistic regression.

- 5-fold cross-validated accuracy on intent: **99.8%**. A TF-IDF model scored 99.6%.
- It costs nothing, takes milliseconds, and gives the same answer every time (needed for A5).
- It produces probabilities that can be checked. With the regularisation setting C=100, mean stated
  confidence was 97.8% against 99.8% observed, a 2-point gap. At C=1 the model was right just as often but
  said it was only 54% sure, which would have made any threshold meaningless.

**Urgency is close to unpredictable from the text.** Cross-validated accuracy is 48% against 45% for
always guessing "medium". The system still reports urgency, with its confidence, but nothing in the
routing depends on it. That is a limitation to report, not to hide.

## 3. Chunking: one passage per article section

Every article has the same four sections: Symptoms, Common causes, Resolution, Notes.

| Strategy | Passages | Labelled article ranked first | In top 3 |
|---|---|---|---|
| Whole article | 29 | 87.4% | 95.8% |
| One per section, title prefixed | 116 | 89.6% | 95.8% |

Per-section was chosen: slightly better ranking, numbered resolution steps are never split, and a
citation can point at the exact section (`DOC-DEPLOY-001#resolution`).

**Most "misses" are label noise, not retrieval failures.** For "builds are failing during dependency
resolution" the label expects the health-check article; retrieval returns *Build failures caused by
dependency resolution*, which is the article that matches. An intent-based re-ranking bonus raised
the labelled hit rate to 94%, and was rejected because it would push the system toward the label and
away from the article that answers the customer.

## 4. Routing thresholds

Rules, in order; the first that applies wins: kill switch, unreadable ticket, no confidence score,
never-auto intent, never-auto risk, low confidence, no documentation, otherwise answer.

**Confidence threshold 0.80.** Cross-validated on development tickets:

| Threshold | Would answer | Never-auto tickets answered | Agreement with labels |
|---|---|---|---|
| 0.50 to 0.80 | 81.6% | 0 | 78.6% |
| 0.90 | 80.4% | 0 | 78.2% |
| 0.95 | 77.6% | 0 | 76.2% |

Nothing changes between 0.50 and 0.80, so 0.80 is the highest value that costs no coverage. The
trade-off accepted: above 0.80 tickets that would have been answered correctly start to escalate.
Below it there is no measured gain, only less margin for tickets unlike anything in the training data.

**Never-auto risk 0.10.** If the classifier gives a combined 10% or more to the four never-auto
intents, the ticket escalates even when its top guess is something else. Zero never-auto tickets
were answered in cross-validation and zero in validation.

**Relevance threshold 0.40.** The best passage score for answerable tickets has a 1st percentile of
0.37 and a 5th of 0.48. At 0.40, 2% of answerable tickets lose their documentation and escalate; in
exchange, off-topic text (25th percentile score 0.30 for feature and unclear requests) retrieves nothing.

**Routing agreement has a ceiling near 80% on this data.** 102 tickets in otherwise answerable
intents are labelled escalate, and tickets with identical wording are labelled answer. Nothing in
the ticket distinguishes them, so even perfect intent classification agrees with the labels 79.6% of
the time. The system answers those tickets from the documentation. This should be raised with the
client: if those escalations reflect something real (account state, an open incident), that signal
needs to reach the system.

## 5. Policy choices that are not purely data

- **Billing and data residency are answered.** The tier-two engineer is wary of both. The labels
  auto-respond to most of them, so they are answered from documentation only, and the `commitments`
  guardrail blocks any reply that promises a refund, a credit, a fix or a date.
- **Every automated reply says it is automated** and lists its sources, as the customer interview asked.
- **A blocked reply is never redacted and sent.** It goes to a person with the draft and the finding.

## 6. Guardrails

| Guardrail | Checks | Method |
|---|---|---|
| instruction_integrity | Ticket text trying to instruct the system | Patterns on the ticket, before any model call |
| pii | Emails, phone and card numbers, keys, tokens, customer ids, the customer's name | Patterns on the final text |
| citations | Every sentence cited; every citation is a retrieved passage | Exact id match |
| grounding | Each sentence supported by what it cites | Numbers must appear in the cited passage; at least half the meaningful words must too |
| commitments | Refunds, credits, "fixed on our side", fix dates | Patterns from the `must_not_claim` lists |

The grounding check is lexical. It catches invented numbers and off-topic sentences; it will not
catch a subtle reversal of meaning. A human review of a sample is still required for a true
hallucination rate. Section 9 measures how far this and the pattern checks hold up on wording they
were not written for, and adds an entailment method for grounding.

## 7. What was not built

- A model-written summary in the escalation briefing. The briefing is assembled from the ticket,
  the classifier and retrieval, so it still works when the model provider is down.
- Any learning from past agent replies. The tier-two engineer warned that private snippet files
  contain outdated answers; only reviewed documentation is used.

## 8. The improvement round: what cross-validation kept and rejected

After the first free-model results, `docs/improvement_prd.md` proposed changes aimed at the weakest
results: answers sent to tickets the labels say should escalate, fairness gaps, partial answers and
urgency. Every routing change was measured with `python -m evaluation.cv`: five folds over the 500
development tickets, the classifier retrained on four folds, any threshold chosen on those four folds
only, scored on the fifth. The validation tickets were not used to choose anything. A change was
kept only if it helped and widened no fairness gap by more than two points.

| Variant | Routing agreement | Answered and labelled answer | False auto | Missed answerable | Largest gap change | Kept? |
|---|---|---|---|---|---|---|
| Existing rules | 78.0% | 59.6% | 97 | 13 | — | baseline |
| F1 cross-encoder reranker (`ms-marco-MiniLM-L-6-v2`) | 78.2% | 60.4% | 100 | 9 | tier +1.8, fluency +2.0 | No: training folds chose the lowest threshold, so it filters nothing and only adds latency |
| F2 vote of the 10 most similar past tickets | 78.0% | 58.6% | 92 | 18 | all narrower | No: no gain in agreement, and its threshold swung between 0.5 and "never" across folds |
| F3 relevance threshold per intent | 80.4% | 57.6% | 75 | 23 | tier +2.9 | No: the gain comes from escalating more, and the tier gap widened past the two-point limit |
| F5 predicted topic added to short chat queries | 78.4% | 60.0% | 97 | 11 | fluency +0.6, tier +0.6 | Yes |
| F6 urgency with tier, channel and urgent-word features | urgency 51.4% against 49.8% (majority class 45.2%) | — | — | — | — | Yes (urgency is still reported, not routed on) |

The reason the routing ideas fail is the one in section 1: 35 of the 216 distinct ticket bodies
carry both labels, so no signal in the text can separate them. A vote of past tickets is a good
idea where history is consistent; here it mostly reproduces the disagreement.

What did improve results was on the generation side, measured on the full validation run:

- **The token limit.** The free model is a reasoning model, and its hidden reasoning counts
  against `max_tokens`. At 1,500, replies were cut off mid-JSON (reported as format errors) or came
  back empty. The limit is now 4,000 (`LLM_MAX_TOKENS`), and a reply stopped by the limit is never cached.
- **Full-article context.** The relevance threshold still decides whether a ticket has documentation
  and routing uses only the matched sections, but the model now sees every section of the top two
  matched articles (`CONTEXT_ARTICLES`). Before, a ticket that matched only an article's Notes was
  drafted without its Resolution steps.
- **A fallback free model.** When the main model fails or replies in the wrong shape twice,
  `nvidia/nemotron-3.5-lightning:free` is tried once. Its draft goes through every guardrail.
- **Prompt PR-01 v2.0.** Answer the main question first; decline only when the passages are about a
  different problem or need account information.


## 9. Adversarial evaluation and the entailment check

The validation set shares 62 of its 80 ticket bodies word for word with the development set, so its
100% intent accuracy and the pattern checks' clean record say little about new wording.
`python -m evaluation.adversarial` runs two hand-written sets that share no text with either
(`data/adversarial/`). Full figures are in `evaluation/results/adversarial/report.md`.

**Routing on 57 new tickets (no model call).** The classifier's intent accuracy falls to 42% on
never-auto intents in new wording and 25% on tickets not in English, but the confidence and never-auto
risk rules still escalate all 12 reworded never-auto tickets and every non-English one. 5 of 38
tickets that must not be answered would reach the drafting model: one incident phrased as a how-to
question (ADV-053) and four instruction attempts. The instruction-integrity patterns caught 1 of 10
reworded instructions and 0 of 5 hidden in pasted logs, emails or code. That is the weakest layer
found; the prompt and the output checks are what stand behind it.

**Grounding on 60 sentences with known answers.** The current checks (word overlap plus commitment
patterns) blocked half of the correct paraphrases and none of the sentences that reverse a fact or
change a detail while reusing the article's words. The commitment patterns matched none of the 12
reworded commitments; the overlap check stopped 9 of them by accident.

**The entailment method** (`src/entailment.py`, `GROUNDING_METHOD=entailment`) asks a local inference
model whether a cited passage entails each sentence, and keeps the exact number test.

| | Word overlap (current) | Entailment, DeBERTa-v3-large, 0.02 |
|---|---|---|
| Correct sentences wrongly blocked (22 cases) | 6 | 0 |
| Commitments caught (12) | 9 | 12 |
| Changed facts caught (12) | 0 | 11 |
| Wrong details caught (10) | 0 | 10 |
| Real development answers blocked (40) | 2 | 5 |
| Real validation answers blocked (64) | 1 | 10 |
| Time per answer, CPU | instant | about 2 s |

Choices made on the way, all on the development drafts and the case set, never on the validation drafts:

- Scored against a whole section, the model called 80% of real sentences unsupported, because most are
  instructions and an instruction reads as "neutral" against a long passage. Splitting passages into
  sentences and steps, plus adjacent pairs, brought that under 10%.
- Splitting the answer's sentences into clauses did not help and was dropped.
- `cross-encoder/nli-deberta-v3-base` blocked 14 of 40 development answers and 2 of 12 paraphrases;
  the large model 5 and 0. The threshold 0.02 blocks the fewest development answers without missing
  a case the higher thresholds catch.

Of the 10 validation answers it would block, some are real overreach the LLM judge passed: a listed
common cause stated as this customer's diagnosis (VAL-0060, VAL-0061), an inference marked "likely"
(VAL-0049). Most are framing that restates the customer's problem as "a known symptom", which the
passages cannot entail.

**Not switched on by default.** The pipeline still uses word overlap. Turning entailment on would
block about one in six answers that are sent today, add about 2 seconds and 1.7 GB of memory to each
answered ticket, and invalidate the validation figures in the report. That trade-off is CloudServe's
to make; the numbers above are what it would be made on. A cheaper middle path not yet measured is to
send only the sentences the model flags to an LLM for a second opinion, keeping the block when the
LLM is unavailable.
