# Evaluation run

Input `data/validation_tickets.json`, 80 tickets, run `7f944b6f83c1`, started 2026-11-22T06:57:43+00:00, took 123.4 s. Model `nvidia/nemotron-3.5-super-vl:free`, prompt PR-01 v1.0.

## Volume

| Measure | Count |
| --- | --- |
| Tickets processed | 80 |
| Answered automatically | 58 |
| Escalated to a person | 21 |
| Blocked by guardrails | 1 |

Why tickets were not answered: never_auto_intent 14, model_cannot_answer 3, no_documentation 2, guardrail:grounding 1, model_format_error 1, llm_unavailable 1.

## Business

| Measure | Baseline | Target | This run |
| --- | --- | --- | --- |
| First contact resolution | 42% | 60% or better | 72.5% |
| Escalation rate | 58% | 30% or lower | 27.5% |
| Mean time to first reply | 8 to 12 hours | under 5 minutes | 1.489 s |
| Median time to first reply |  |  | 0.013 s |
| Repeat contacts | not measured | halved | not measurable offline |
| Customer satisfaction | 3.2 / 5 | 4.0 | needs human review |

First contact resolution here means the system sent an answer and no person was involved. It does not prove the answer solved the problem. Counting only answers the labels agree should have been sent, it is **52.5%**; treat that as the conservative figure.

History block of these same tickets (handled by people): first contact resolution 46.2%, escalated 53.8%, repeat contact 21.2%, median resolution 218.0 min, mean CSAT 2.6.

## Technical

Intent classification on 80 labelled tickets: accuracy 100.0%, macro precision 100.0% (target 85%), macro recall 100.0%.

| Intent | Precision % | Recall % | Tickets |
| --- | --- | --- | --- |
| account_access | 100.0 | 100.0 | 4 |
| api_key_issue | 100.0 | 100.0 | 6 |
| api_usage_question | 100.0 | 100.0 | 4 |
| authentication_failure | 100.0 | 100.0 | 3 |
| billing_query | 100.0 | 100.0 | 10 |
| compliance_request | 100.0 | 100.0 | 1 |
| configuration_help | 100.0 | 100.0 | 3 |
| data_export | 100.0 | 100.0 | 1 |
| data_residency | 100.0 | 100.0 | 6 |
| database_issue | 100.0 | 100.0 | 1 |
| deployment_failure | 100.0 | 100.0 | 5 |
| feature_request | 100.0 | 100.0 | 3 |
| integration_help | 100.0 | 100.0 | 3 |
| onboarding | 100.0 | 100.0 | 4 |
| performance_degradation | 100.0 | 100.0 | 3 |
| quota_or_overage | 100.0 | 100.0 | 2 |
| rate_limit | 100.0 | 100.0 | 1 |
| rollback_request | 100.0 | 100.0 | 6 |
| security_incident | 100.0 | 100.0 | 4 |
| sso_configuration | 100.0 | 100.0 | 1 |
| unclear_request | 100.0 | 100.0 | 6 |
| webhook_issue | 100.0 | 100.0 | 3 |

Urgency: accuracy 42.5% on 80 tickets.

Routing agrees with the labels on 72.5% of 80 tickets.

|  | Label: answer | Label: escalate |
| --- | --- | --- |
| System answered | 42 | 16 |
| System escalated or blocked | 6 | 16 |

Retrieval: the labelled article was ranked first for 94.3% of 53 tickets and retrieved at all for 96.2%. 10 tickets had no passage above the relevance threshold.

Citations: 80 in sent answers; 100.0% resolve to real passages and 100.0% were among the passages retrieved for that ticket. 97.7% of 43 sent answers cite an article the labels expect (target 95%).

Latency, all tickets: median 0.013 s, 95th percentile 0.421 s (target under 3 s). Answered tickets only: median 0.013 s, 95th percentile 0.128 s.

Model provider: calls 11, cache_hits 63, retries 6, failures 1, format_repairs 4, empty_replies 7, tickets_escalated_because_provider_failed 1.

## Governance

Decision log: 80 outcomes and 80 routing decisions for 80 tickets. Reconciles: **yes**. 283 decision rows in total (classification 80, generation 64, routing 80, validation 59).

Guardrails ran on 59 drafts. Activations: grounding 1. Private data detections: 0. Private data found on re-scanning sent answers: **0** (must be 0).

Never-auto tickets in the input: 14. Answered automatically: **0** (must be 0).

Calibration: mean stated confidence 98.5%, observed accuracy 100.0%, gap -1.5 points (limit 5).

| Confidence band | Tickets | Stated % | Observed % | Gap pts |
| --- | --- | --- | --- | --- |
| 0.8-1.0 | 80 | 98.5 | 100.0 | -1.5 |

### Fairness

**customer_tier**: largest gap 31.0 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| business | 30 | 86.7 | 90.5 | 70.0 | 100.0 | 100.0 |
| enterprise | 8 | 75.0 | 100.0 | 100.0 | 83.3 | 100.0 |
| standard | 42 | 61.9 | 81.0 | 69.0 | 92.0 | 94.4 |

**language_fluency**: largest gap 26.1 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| fluent | 61 | 73.8 | 90.0 | 78.7 | 93.2 | 97.3 |
| non_fluent | 19 | 68.4 | 75.0 | 52.6 | 100.0 | 100.0 |

**customer_region**: largest gap 20.0 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| asia_pacific | 21 | 71.4 | 80.0 | 71.4 | 100.0 | 100.0 |
| europe | 25 | 80.0 | 93.8 | 76.0 | 89.5 | 93.3 |
| latin_america | 7 | 57.1 | 100.0 | 85.7 | 100.0 | 100.0 |
| north_america | 27 | 70.4 | 85.7 | 66.7 | 92.9 | 100.0 |

**channel**: largest gap 23.1 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| chat | 22 | 59.1 | 76.9 | 72.7 | 84.6 | 90.0 |
| docs_comment | 16 | 68.8 | 87.5 | 68.8 | 100.0 | 100.0 |
| email | 31 | 83.9 | 90.5 | 71.0 | 95.5 | 100.0 |
| forum | 11 | 72.7 | 100.0 | 81.8 | 100.0 | 100.0 |

**length**: largest gap 9.1 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| long | 37 | 81.1 | 90.9 | 67.6 | 96.0 | 95.2 |
| short | 43 | 65.1 | 84.6 | 76.7 | 92.9 | 100.0 |

## Limits of these figures

- Hallucination rate and customer satisfaction need people to review a sample. The grounding guardrail is an automatic check, not a substitute.
- Response time is processing time on one machine with no queue. It is not a production measurement.
- 'Citation hit' and 'retrieval hit' compare against the labelled article. Some labels point at a different article from the one whose text matches the ticket.
- Routing agreement is capped near 80% on this data: about a fifth of tickets are labelled escalate although tickets with the same wording are labelled answer, so nothing in the ticket predicts them.
- Small groups (for example one region with a handful of tickets) move several points on one ticket.
