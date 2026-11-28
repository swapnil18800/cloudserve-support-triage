# Stage Five: Revision Log

Recording what the requirements got wrong and why.

## 1. Revision summary

| Field | Value |
|---|---|
| New version number | 2.0 |
| Date of revision | 22 Nov 2026 |
| Who carried out the revision | Swapnil Padhi |
| Who reviewed and agreed it | — (individual project; no one else reviewed it) |
| Number of requirements changed | 7 (FR-02, FR-03, FR-05, FR-07, FR-11, NFR-07, success measure for first contact resolution); FR-02, FR-03, FR-05 and FR-11 changed again in the improvement round on 22 Nov |
| Number of requirements added | 0 |
| Number of requirements removed | 0 (urgency was removed from routing, not from the system) |

## 2. The changes

| Requirement ID | What it said in version one | What it says now | What prompted the change | Agreed by |
|---|---|---|---|---|
| FR-02 Classification | Classify intent and urgency with calibrated confidence; urgency feeds routing and prioritisation | Classify intent and urgency with confidence. Urgency is reported, with its confidence, but no routing decision depends on it | Cross-validated urgency accuracy on the 500 development tickets was 48%, against 45% for always guessing "medium". On validation it was 42.5%. A signal that weak cannot be allowed to move a ticket | — |
| FR-03 Retrieval | Return passages above a relevance cut-off of 0.35 | Relevance cut-off 0.40, top 5 passages | `evaluation/tune.py`: the best-passage score for answerable tickets has a 1st percentile of 0.37 and a 5th of 0.48. At 0.40 only 2% of answerable tickets lose their documentation, and off-topic text (feature and unclear requests, 25th percentile 0.30) retrieves nothing | — |
| FR-05 Generation | One model call drafts the answer as JSON; anything unparseable escalates | One model call, plus one repair turn (PR-02) if the reply is not in the required shape; a second failure escalates with rule `model_format_error` | The first smoke test: `deepseek-chat` returned `sentences` as bare strings on DEV-0002, a correct answer in the wrong shape, which escalated for no good reason | — |
| NFR-07 Cost / model | Free tier; default model `meta-llama/llama-3.1-8b-instruct` via OpenRouter (as in the setup guide) | Free tier; default model `nvidia/nemotron-3.5-super-vl:free`, reply limit 1500 tokens | `llama-3.1-8b-instruct` is not a free model on OpenRouter. The free Gemma 4 models returned 429 on every call. Nemotron's replies were cut off at 700 tokens and failed to parse; at 1500 they parsed on every trial ticket | — |
| FR-07 Guardrails (grounding) | Block any sentence where fewer than half its meaningful words appear in the passages it cites | Same threshold, with connective words ("whether", "since", "another", "because", "common", "cause", "likely") no longer counted as meaningful | A correct SSO answer (VAL-0070) was blocked: "Check whether just-in-time provisioning is disabled on the connection, since that is another common cause" scored 44% support because its connective words were counted against it | — |
| Success measure: first contact resolution | First contact resolution = tickets answered automatically ÷ tickets processed | Reported twice: the headline figure, and a conservative figure counting only answers the labels agree should have been sent | Routing agreement with the labels is capped near 80% (79.6% even with perfect intent classification): 102 tickets in answerable intents are labelled escalate while identically worded tickets are labelled answer. Nothing in the ticket distinguishes them, so the headline figure overstates what the client can rely on | — |
| FR-11 Provider failure | Timeouts, rate limits and connection errors are retried with backoff, then the ticket escalates | Empty replies are treated the same way: retried, counted, never cached, then escalated | While building the answer-quality judge on 22 Nov, nearly half of the free model's judge replies came back blank. Checking the cache found 54 empty replies from the free model across runs, all cached, so reruns replayed them and some tickets were escalated as format errors. Fixed in `src/generate.py`, tested by `test_empty_provider_reply_is_retried_not_cached`; the validation run was repeated (72.5% answered instead of 70.0%) | — (individual project) |
| FR-05 Generation (context and limit) | The model sees the passages that cleared the threshold; reply limit 1500 tokens | The model sees the top two matched articles in full (routing still uses the matched sections); reply limit 4000; prompt PR-01 v2.0 | VAL-0005 and VAL-0047 were drafted from a Notes or Symptoms section without the Resolution steps, so the model declined or the draft failed grounding. VAL-0006 was cut off at exactly 1500 tokens mid-JSON: the free model is a reasoning model and its hidden reasoning counts against the limit | — (individual project) |
| FR-11 Provider failure (fallback) | Retry, then escalate | Retry, then try a second free model once (`nvidia/nemotron-3.5-lightning:free`), then escalate. A fallback draft passes through every guardrail | Malformed and empty replies were the largest single cause of answerable tickets being escalated | — (individual project) |
| FR-02, FR-03 (improvement round) | Urgency from the text only; the query is the ticket text | Urgency also uses plan, channel and urgent words; short chat tickets search with the predicted topic added | Five-fold cross-validation on the development tickets (`evaluation/cv.py`): urgency 49.8% → 51.4%; short-chat query recovered two answerable tickets with no fairness gap widening more than a point. Three other proposals (reranker, past-ticket vote, per-intent thresholds) were measured and rejected; see `docs/decisions.md` section 8 | — (individual project) |

## 3. Assumptions that turned out to be wrong

| Assumption from version one | Did it hold? | What you found instead | What you changed because of it |
|---|---|---|---|
| Intent decides the route: answerable intents can be answered, the rest escalate | Partly | It decides it for the four never-auto intents (all 87 escalate). For the other 18 intents, a fifth of tickets are labelled escalate with wording identical to tickets labelled answer | Retrieval relevance and the model's "cannot answer" now carry part of the decision; the conservative FCR figure was added |
| Urgency can be predicted from the ticket text well enough to prioritise | No | 48% cross-validated against a 45% baseline; the same wording carries different urgency labels | Urgency removed from routing (FR-02) |
| Retrieval will be worst on non-fluent tickets, as the governance guide warns | No, on this data | On validation, non-fluent tickets had a 100% retrieval hit rate against 93% for fluent | Kept the fairness segment in every report; the finding is reported, not assumed |
| The setup guide's default model works on the free tier | No | It is not free on OpenRouter; free models rate-limit or truncate | Model and token limit changed (NFR-07) |
| A capable model will follow the JSON format reliably | No | `deepseek-chat` returned bare strings once; Nemotron truncated at 700 tokens | Repair turn and higher limit (FR-05) |
| The relevance threshold can be set by eye at 0.35 | No | Measured distribution made 0.40 the better trade-off | FR-03 threshold changed |
| A lexical grounding check will not block correct answers | No | It blocked VAL-0070 because of connective words | Stopword list widened (FR-07) |
| Validation results show how the system handles new wording | No | 62 of 80 validation bodies repeat development text. On 57 newly written tickets, intent accuracy fell to 42% on reworded never-auto requests (all still escalated), and the injection patterns caught 1 of 15 injections | Adversarial set and `evaluation/adversarial.py` added; injection classifier is the first next step |
| A lexical grounding check catches answers that misstate the article | No | On 22 hand-written reversed facts and wrong details it caught none | Entailment method built and measured; left off by default because it would block one real answer in six (decisions.md section 9) |

## 4. What I decided not to change

| What looked wrong | Why you left it | What it would have cost to change | Revisit when? |
|---|---|---|---|
| Billing and data residency tickets are answered automatically, despite the tier-two engineer's caution about both | The labels auto-respond to most of them, and the documentation covers them. The real risk he named is commitments about money and location, and the `commitments` guardrail blocks any refund, credit, fix or date claim | Escalating them would cost about 10% of automatic answers | If any sent billing or residency answer is reported wrong in production, or the compliance review asks for it |
| Retrieval misses against the labels (about 10%) | Most are label noise: "builds failing during dependency resolution" is labelled with the health-check article, but the dependency-resolution article is the one that answers it. An intent-based re-ranking bonus lifted the labelled hit rate to 94% and was rejected because it pushes the system toward the label and away from the right article | A re-ranker tuned to the labels, which would make the metric look better and the answers worse | When labels are reviewed with the technical writer |
| Classifier confidence is very high (mean 98%) | It is also right: 100% on validation, 99.8% cross-validated, gap within 2 points | Nothing to fix; lowering confidence would make it less calibrated | If the hidden set or production tickets show new wording and the calibration gap grows past 5 points |
| Latency p95 is measured on one machine with no queue | It is the honest measure available offline | A load test environment | Before any production pilot |
| The escalation briefing uses the ticket text rather than a written summary | Built from a template so it still works when the model provider is down, which is exactly when escalations peak | One more model call per escalation and a new failure mode | When the provider has proven reliable over a pilot |

## 5. The reflection

| Question | Your answer |
|---|---|
| What did you most misunderstand about the problem when you wrote version one? | I assumed the labels were a clean target and that the system's job was to reproduce them. They are not. A fifth of the escalate labels sit on tickets that are word for word the same as tickets labelled answer, so something outside the ticket text, probably account state or an open incident, is deciding those escalations. Treating routing agreement as the score would have pushed me to overfit the noise; the useful question was what the client can rely on, which is why I now report a conservative resolution figure alongside the headline one. |
| Which piece of discovery work would have caught it earlier? | Counting duplicate bodies against their labels. I counted that 500 tickets contain only 215 distinct bodies, but I only checked whether duplicates shared an intent (they all do), not whether they shared a route. Grouping the duplicates by expected route in week one would have shown the ceiling before I chose any threshold. |
| What would you do differently if you started this project again on Monday? | I would pick and test the free model on day one rather than building on a paid one and switching at the end, because the switch changed the token limit and exposed format failures that the paid model had hidden. I would also start the human-reviewed answer sample as soon as the first unattended run finished, since it is the only way to measure hallucination properly and it cannot be done in a hurry. |
| What is still uncertain, and what would you need to resolve it? | Three things. Whether the automatic answers actually solve the customer's problem, which needs repeat-contact data from a live pilot over at least a week. The true hallucination rate, which needs fifty answers reviewed by two people using the PR-03 rubric. And what drives the escalate labels on otherwise answerable tickets, which needs a conversation with the support team about what they look at that is not in the ticket. |
