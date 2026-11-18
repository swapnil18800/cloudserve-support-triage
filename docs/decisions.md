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
hallucination rate.

## 7. What was not built

- A model-written summary in the escalation briefing. The briefing is assembled from the ticket,
  the classifier and retrieval, so it still works when the model provider is down.
- Any learning from past agent replies. The tier-two engineer warned that private snippet files
  contain outdated answers; only reviewed documentation is used.
