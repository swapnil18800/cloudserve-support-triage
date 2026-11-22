# Evaluation run

Input `evaluation/results/judge_dev/reference_sample.json`, 40 tickets, run `e7552c669334`, started 2026-11-22T07:08:46+00:00, took 185.2 s. Model `nvidia/nemotron-3.5-super-vl:free`, prompt PR-01 v1.0.

## Volume

| Measure | Count |
| --- | --- |
| Tickets processed | 40 |
| Answered automatically | 37 |
| Escalated to a person | 2 |
| Blocked by guardrails | 1 |

Why tickets were not answered: model_cannot_answer 2, guardrail:grounding 1.

## Business

| Measure | Baseline | Target | This run |
| --- | --- | --- | --- |
| First contact resolution | 42% | 60% or better | 92.5% |
| Escalation rate | 58% | 30% or lower | 7.5% |
| Mean time to first reply | 8 to 12 hours | under 5 minutes | 4.48 s |
| Median time to first reply |  |  | 4.671 s |
| Repeat contacts | not measured | halved | not measurable offline |
| Customer satisfaction | 3.2 / 5 | 4.0 | needs human review |

First contact resolution here means the system sent an answer and no person was involved. It does not prove the answer solved the problem. Counting only answers the labels agree should have been sent, it is **92.5%**; treat that as the conservative figure.

History block of these same tickets (handled by people): first contact resolution 62.5%, escalated 37.5%, repeat contact 20.0%, median resolution 51.0 min, mean CSAT 3.4.

## Technical

Intent classification on 40 labelled tickets: accuracy 100.0%, macro precision 100.0% (target 85%), macro recall 100.0%.

| Intent | Precision % | Recall % | Tickets |
| --- | --- | --- | --- |
| api_usage_question | 100.0 | 100.0 | 8 |
| authentication_failure | 100.0 | 100.0 | 6 |
| billing_query | 100.0 | 100.0 | 10 |
| deployment_failure | 100.0 | 100.0 | 4 |
| rate_limit | 100.0 | 100.0 | 7 |
| webhook_issue | 100.0 | 100.0 | 5 |

Urgency: accuracy 65.0% on 40 tickets.

Routing agrees with the labels on 92.5% of 40 tickets.

|  | Label: answer | Label: escalate |
| --- | --- | --- |
| System answered | 37 | 0 |
| System escalated or blocked | 3 | 0 |

Retrieval: the labelled article was ranked first for 95.0% of 40 tickets and retrieved at all for 97.5%. 0 tickets had no passage above the relevance threshold.

Citations: 56 in sent answers; 100.0% resolve to real passages and 100.0% were among the passages retrieved for that ticket. 94.6% of 37 sent answers cite an article the labels expect (target 95%).

Latency, all tickets: median 4.671 s, 95th percentile 7.823 s (target under 3 s). Answered tickets only: median 4.671 s, 95th percentile 7.823 s.

Model provider: calls 31, cache_hits 10, retries 1, failures 0, format_repairs 0, empty_replies 1, tickets_escalated_because_provider_failed 0.

## Governance

Decision log: 40 outcomes and 40 routing decisions for 40 tickets. Reconciles: **yes**. 158 decision rows in total (classification 40, generation 40, routing 40, validation 38).

Guardrails ran on 38 drafts. Activations: grounding 1. Private data detections: 0. Private data found on re-scanning sent answers: **0** (must be 0).

Never-auto tickets in the input: 0. Answered automatically: **0** (must be 0).

Calibration: mean stated confidence 99.0%, observed accuracy 100.0%, gap -1.0 points (limit 5).

| Confidence band | Tickets | Stated % | Observed % | Gap pts |
| --- | --- | --- | --- | --- |
| 0.8-1.0 | 40 | 99.0 | 100.0 | -1.0 |

### Fairness

**customer_tier**: largest gap 9.1 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| business | 12 | 91.7 | 91.7 | 91.7 | 91.7 | 90.9 |
| enterprise | 10 | 90.0 | 90.0 | 90.0 | 100.0 | 100.0 |
| standard | 18 | 94.4 | 94.4 | 94.4 | 94.4 | 94.1 |

**language_fluency**: largest gap 10.0 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| fluent | 30 | 90.0 | 90.0 | 90.0 | 96.7 | 96.3 |
| non_fluent | 10 | 100.0 | 100.0 | 100.0 | 90.0 | 90.0 |

**customer_region**: largest gap 8.3 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| asia_pacific | 8 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| europe | 16 | 93.8 | 93.8 | 93.8 | 93.8 | 93.3 |
| latin_america | 4 | 75.0 | 75.0 | 75.0 | 75.0 | 66.7 |
| north_america | 12 | 91.7 | 91.7 | 91.7 | 100.0 | 100.0 |

**channel**: largest gap 25.0 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| chat | 9 | 88.9 | 88.9 | 88.9 | 100.0 | 100.0 |
| docs_comment | 8 | 75.0 | 75.0 | 75.0 | 100.0 | 100.0 |
| email | 19 | 100.0 | 100.0 | 100.0 | 89.5 | 89.5 |
| forum | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

**length**: largest gap 3.5 points (within 5)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| long | 18 | 94.4 | 94.4 | 94.4 | 94.4 | 94.1 |
| short | 22 | 90.9 | 90.9 | 90.9 | 95.5 | 95.0 |

## Limits of these figures

- Hallucination rate and customer satisfaction need people to review a sample. The grounding guardrail is an automatic check, not a substitute.
- Response time is processing time on one machine with no queue. It is not a production measurement.
- 'Citation hit' and 'retrieval hit' compare against the labelled article. Some labels point at a different article from the one whose text matches the ticket.
- Routing agreement is capped near 80% on this data: about a fifth of tickets are labelled escalate although tickets with the same wording are labelled answer, so nothing in the ticket predicts them.
- Small groups (for example one region with a handful of tickets) move several points on one ticket.
