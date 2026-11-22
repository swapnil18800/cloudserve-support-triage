# Evaluation run

Input `evaluation/results/judge_dev/reference_sample.json`, 40 tickets, run `9ada913b670f`, started 2026-11-22T12:28:27+00:00, took 234.3 s. Model `nvidia/nemotron-3.5-super-vl:free`, prompt PR-01 v2.0.

## Volume

| Measure | Count |
| --- | --- |
| Tickets processed | 40 |
| Answered automatically | 38 |
| Escalated to a person | 0 |
| Blocked by guardrails | 2 |

Why tickets were not answered: guardrail:grounding 2.

## Business

| Measure | Baseline | Target | This run |
| --- | --- | --- | --- |
| First contact resolution | 42% | 60% or better | 95.0% |
| Escalation rate | 58% | 30% or lower | 5.0% |
| Mean time to first reply | 8 to 12 hours | under 5 minutes | 5.713 s |
| Median time to first reply |  |  | 5.714 s |
| Repeat contacts | not measured | halved | not measurable offline |
| Customer satisfaction | 3.2 / 5 | 4.0 | needs human review |

First contact resolution here means the system sent an answer and no person was involved. It does not prove the answer solved the problem. Counting only answers the labels agree should have been sent, it is **95.0%**; treat that as the conservative figure.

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

Urgency: accuracy 52.5% on 40 tickets.

Routing agrees with the labels on 95.0% of 40 tickets.

|  | Label: answer | Label: escalate |
| --- | --- | --- |
| System answered | 38 | 0 |
| System escalated or blocked | 2 | 0 |

Retrieval: the labelled article was ranked first for 95.0% of 40 tickets and retrieved at all for 97.5%. 0 tickets had no passage above the relevance threshold.

Citations: 81 in sent answers; 100.0% resolve to real passages and 100.0% were among the passages retrieved for that ticket. 94.7% of 38 sent answers cite an article the labels expect (target 95%).

Latency, all tickets: median 5.714 s, 95th percentile 11.992 s (target under 3 s). Answered tickets only: median 5.426 s, 95th percentile 11.735 s.

Model provider: calls 30, cache_hits 10, retries 0, failures 0, format_repairs 0, empty_replies 0, truncated_replies 0, fallbacks 0, fallback_answers 0, tickets_escalated_because_provider_failed 0, sent_answers_by_model {'nvidia/nemotron-3.5-super-vl:free': 38}.

## Governance

Decision log: 40 outcomes and 40 routing decisions for 40 tickets. Reconciles: **yes**. 160 decision rows in total (classification 40, generation 40, routing 40, validation 40).

Guardrails ran on 40 drafts. Activations: grounding 2. Private data detections: 0. Private data found on re-scanning sent answers: **0** (must be 0).

Never-auto tickets in the input: 0. Answered automatically: **0** (must be 0).

Calibration: mean stated confidence 99.0%, observed accuracy 100.0%, gap -1.0 points (limit 5).

| Confidence band | Tickets | Stated % | Observed % | Gap pts |
| --- | --- | --- | --- | --- |
| 0.8-1.0 | 40 | 99.0 | 100.0 | -1.0 |

### Fairness

**customer_tier**: largest gap 10.0 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| business | 12 | 100.0 | 100.0 | 100.0 | 91.7 | 91.7 |
| enterprise | 10 | 90.0 | 90.0 | 90.0 | 100.0 | 100.0 |
| standard | 18 | 94.4 | 94.4 | 94.4 | 94.4 | 94.1 |

**language_fluency**: largest gap 6.7 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| fluent | 30 | 93.3 | 93.3 | 93.3 | 96.7 | 96.4 |
| non_fluent | 10 | 100.0 | 100.0 | 100.0 | 90.0 | 90.0 |

**customer_region**: largest gap 8.3 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| asia_pacific | 8 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| europe | 16 | 93.8 | 93.8 | 93.8 | 93.8 | 93.3 |
| latin_america | 4 | 100.0 | 100.0 | 100.0 | 75.0 | 75.0 |
| north_america | 12 | 91.7 | 91.7 | 91.7 | 100.0 | 100.0 |

**channel**: largest gap 11.1 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| chat | 9 | 88.9 | 88.9 | 88.9 | 100.0 | 100.0 |
| docs_comment | 8 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| email | 19 | 94.7 | 94.7 | 94.7 | 89.5 | 88.9 |
| forum | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

**length**: largest gap 11.1 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| long | 18 | 88.9 | 88.9 | 88.9 | 94.4 | 93.8 |
| short | 22 | 100.0 | 100.0 | 100.0 | 95.5 | 95.5 |

## Limits of these figures

- Hallucination rate and customer satisfaction need people to review a sample. The grounding guardrail is an automatic check, not a substitute.
- Response time is processing time on one machine with no queue. It is not a production measurement.
- 'Citation hit' and 'retrieval hit' compare against the labelled article. Some labels point at a different article from the one whose text matches the ticket.
- Routing agreement is capped near 80% on this data: about a fifth of tickets are labelled escalate although tickets with the same wording are labelled answer, so nothing in the ticket predicts them.
- Small groups (for example one region with a handful of tickets) move several points on one ticket.
