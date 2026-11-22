# Evaluation run

Input `data/validation_tickets.json`, 80 tickets, run `b5c487fbfb47`, started 2026-11-22T12:19:58+00:00, took 507.5 s. Model `nvidia/nemotron-3.5-super-vl:free`, prompt PR-01 v2.0.

## Volume

| Measure | Count |
| --- | --- |
| Tickets processed | 80 |
| Answered automatically | 63 |
| Escalated to a person | 17 |
| Blocked by guardrails | 0 |

Why tickets were not answered: never_auto_intent 14, no_documentation 2, model_cannot_answer 1.

## Business

| Measure | Baseline | Target | This run |
| --- | --- | --- | --- |
| First contact resolution | 42% | 60% or better | 78.8% |
| Escalation rate | 58% | 30% or lower | 21.2% |
| Mean time to first reply | 8 to 12 hours | under 5 minutes | 6.274 s |
| Median time to first reply |  |  | 5.71 s |
| Repeat contacts | not measured | halved | not measurable offline |
| Customer satisfaction | 3.2 / 5 | 4.0 | needs human review |

First contact resolution here means the system sent an answer and no person was involved. It does not prove the answer solved the problem. Counting only answers the labels agree should have been sent, it is **58.8%**; treat that as the conservative figure.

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

Urgency: accuracy 43.8% on 80 tickets.

Routing agrees with the labels on 78.8% of 80 tickets.

|  | Label: answer | Label: escalate |
| --- | --- | --- |
| System answered | 47 | 16 |
| System escalated or blocked | 1 | 16 |

Retrieval: the labelled article was ranked first for 94.3% of 53 tickets and retrieved at all for 96.2%. 10 tickets had no passage above the relevance threshold.

Citations: 119 in sent answers; 100.0% resolve to real passages and 100.0% were among the passages retrieved for that ticket. 97.9% of 48 sent answers cite an article the labels expect (target 95%).

Latency, all tickets: median 5.71 s, 95th percentile 13.756 s (target under 3 s). Answered tickets only: median 6.282 s, 95th percentile 13.756 s.

Model provider: calls 65, cache_hits 0, retries 0, failures 0, format_repairs 1, empty_replies 0, truncated_replies 0, fallbacks 0, fallback_answers 0, tickets_escalated_because_provider_failed 0, sent_answers_by_model {'nvidia/nemotron-3.5-super-vl:free': 63}.

## Governance

Decision log: 80 outcomes and 80 routing decisions for 80 tickets. Reconciles: **yes**. 287 decision rows in total (classification 80, generation 64, routing 80, validation 63).

Guardrails ran on 63 drafts. Activations: none. Private data detections: 0. Private data found on re-scanning sent answers: **0** (must be 0).

Never-auto tickets in the input: 14. Answered automatically: **0** (must be 0).

Calibration: mean stated confidence 98.5%, observed accuracy 100.0%, gap -1.5 points (limit 5).

| Confidence band | Tickets | Stated % | Observed % | Gap pts |
| --- | --- | --- | --- | --- |
| 0.8-1.0 | 80 | 98.5 | 100.0 | -1.5 |

### Fairness

**customer_tier**: largest gap 23.8 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| business | 30 | 93.3 | 100.0 | 76.7 | 100.0 | 100.0 |
| enterprise | 8 | 75.0 | 100.0 | 100.0 | 83.3 | 100.0 |
| standard | 42 | 69.0 | 95.2 | 76.2 | 92.0 | 95.2 |

**language_fluency**: largest gap 20.4 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| fluent | 61 | 78.7 | 97.5 | 83.6 | 93.2 | 97.5 |
| non_fluent | 19 | 78.9 | 100.0 | 63.2 | 100.0 | 100.0 |

**customer_region**: largest gap 15.3 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| asia_pacific | 21 | 85.7 | 100.0 | 85.7 | 100.0 | 100.0 |
| europe | 25 | 84.0 | 100.0 | 80.0 | 89.5 | 93.8 |
| latin_america | 7 | 57.1 | 100.0 | 85.7 | 100.0 | 100.0 |
| north_america | 27 | 74.1 | 92.9 | 70.4 | 92.9 | 100.0 |

**channel**: largest gap 15.4 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| chat | 22 | 68.2 | 92.3 | 81.8 | 84.6 | 91.7 |
| docs_comment | 16 | 75.0 | 100.0 | 75.0 | 100.0 | 100.0 |
| email | 31 | 90.3 | 100.0 | 77.4 | 95.5 | 100.0 |
| forum | 11 | 72.7 | 100.0 | 81.8 | 100.0 | 100.0 |

**length**: largest gap 10.7 points (**over 5**)

| Group | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
| --- | --- | --- | --- | --- | --- | --- |
| long | 37 | 86.5 | 100.0 | 73.0 | 96.0 | 95.7 |
| short | 43 | 72.1 | 96.2 | 83.7 | 92.9 | 100.0 |

## Limits of these figures

- Hallucination rate and customer satisfaction need people to review a sample. The grounding guardrail is an automatic check, not a substitute.
- Response time is processing time on one machine with no queue. It is not a production measurement.
- 'Citation hit' and 'retrieval hit' compare against the labelled article. Some labels point at a different article from the one whose text matches the ticket.
- Routing agreement is capped near 80% on this data: about a fifth of tickets are labelled escalate although tickets with the same wording are labelled answer, so nothing in the ticket predicts them.
- Small groups (for example one region with a handful of tickets) move several points on one ticket.
