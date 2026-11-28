# Governance Framework: CloudServe support triage

This document completes the six sections of the capstone Governance Framework. Every control it describes exists in the code, and each one names the file and function that implements it. Figures come from the validation run in `evaluation/results/validation/` (80 tickets, model `deepseek-chat`, run `5722c474809d`, 17 November 2026) and from the historical baseline produced by `python -m evaluation.discovery`.

The test applied throughout is the one the framework sets: for each way the system could harm a customer, what in the design would stop it? Where the honest answer is "nothing yet", this document says so.

---

## 1. Decision logging

Every automated decision is written to SQLite by `src/logging_store.py` (`DecisionLog`). There are two tables.

- **`decisions`** holds one row per stage per ticket. The stages are classification, routing, generation and validation. A ticket that is escalated at routing has two rows; a ticket that is drafted and released has four.
- **`outcomes`** holds exactly one row per ticket. It records the final action, the reason, the text that would be sent (or the briefing for the agent) and the latency.

### Schema

| Field | Type | What it records |
|---|---|---|
| decision_id | text, primary key | Unique id for this decision |
| run_id | text | Which run or server session produced it |
| timestamp | text (UTC, ISO 8601) | When the decision was taken |
| ticket_id | text | The ticket it concerns |
| stage | text | classification, routing, generation or validation |
| input_summary | text | First 300 characters of the ticket text |
| model | JSON | Name and version of what decided (classifier, rules, LLM, guardrails) |
| prediction | JSON | What was predicted: intent and urgency, route and rule, the draft, or release |
| confidence | real | Classifier confidence where one applies |
| alternatives | JSON | The three runner-up intents with their confidence |
| sources_used | JSON | Retrieved passages: article id, passage id, score |
| threshold_applied | real | The confidence or relevance threshold the decision used |
| action_taken | text | classified, auto_respond, escalate, block, drafted |
| reason | text | A plain-language explanation a support manager can read |
| guardrail_results | JSON | Each check and whether it passed |
| prompt_version | text | Which prompt produced a draft, e.g. `PR-01 v1.0` |
| requirement_ids | JSON | The requirements this decision serves, e.g. `["FR-04", "FR-08"]` |

The `prompt_version` and `requirement_ids` fields answer the question that always follows an incident: was this behaviour intended, and by which requirement?

### A real record

The following rows are taken unedited (long fields shortened) from `evaluation/results/validation/decisions.db` for ticket VAL-0001, which was answered automatically.

| Stage | Model | Prediction | Confidence | Threshold | Action | Reason | Guardrails | Prompt | Requirements |
|---|---|---|---|---|---|---|---|---|---|
| classification | minilm-logreg 1.0 | intent api_key_issue, urgency medium (0.598) | 0.9944 | – | classified | Intent api_key_issue at 99%; urgency medium. | – | – | FR-02 |
| routing | rules 1.0 | route auto_respond, rule answerable | 0.9944 | 0.80 | auto_respond | Classified as api_key_issue at 99% confidence (needs 80%) and DOC-AUTH-004 matched with score 0.69. | instruction_integrity: pass | – | FR-04, FR-08 |
| generation | deepseek-chat | can_answer true, 6 cited sentences | – | – | drafted | Drafted 6 sentences from 5 passages. | – | PR-01 v1.0 | FR-05, FR-06 |
| validation | guardrails 1.0 | released true | – | – | auto_respond | Classified as api_key_issue at 99% … The draft passed every guardrail. | pii, citations, grounding, commitments: all pass | PR-01 v1.0 | FR-07 |

The routing row also records the alternatives considered (security_incident, authentication_failure and feature_request, each at 0.07%) and the sources used (DOC-AUTH-004 sections with scores 0.69, 0.65 and 0.57, among others).

### Coverage check

At the end of every harness run, `DecisionLog.reconcile` counts the outcome rows and the routing rows for that run and compares both with the number of tickets in the input file. In the validation run all three numbers were 80, with 287 decision rows in total (classification 80, routing 80, generation 64, validation 63). The result is printed at the end of the run and written to `metrics.md`.

Two code paths guarantee there is no unlogged route. If the LangGraph pipeline raises anything unexpected, `src/pipeline.py` (`process_ticket`) still writes a routing row with rule `pipeline_error` and an escalation outcome. A ticket that cannot even be parsed is normalised by `src/ingest.py` (`normalise`) into a `Ticket` with a `problems` list, so it is logged and escalated rather than skipped.

---

## 2. Risk register

Likelihood and impact are rated Low, Medium or High. Every mitigation is a control in the code, not a statement of intent. The owner of every risk is the person accountable for the system.

| ID | Risk | Likelihood | Impact | Mitigation in the design | Owner |
|---|---|---|---|---|---|
| R-01 | The system answers confidently and incorrectly | Medium | High | Four independent gates before anything is sent. The classifier must be at least 80% confident (`src/route.py`, `decide`). A passage must score at least 0.40 or nothing is retrieved (`src/retrieve.py`, `search`). The model may only use the passages and may decline (`prompts/build/answer_v2.md`). Every sentence must cite a retrieved passage and be lexically supported by it, with any number present in the source (`src/guardrails.py`, `check_citations` and `check_grounding`). Every reply says it is automated and lists its sources (`src/generate.py`, `render`), so the customer can check. **Residual risk:** see the fairness audit; 16 of 63 answers in the final free-model validation run (17 of 63 on `deepseek-chat`) went to tickets the labels say should escalate. | Swapnil Padhi (system owner) |
| R-02 | Private data appears in an outbound response | Low | High | The prompt forbids personal or account data. `src/guardrails.py` (`check_pii`) scans the final text for email addresses, phone and card numbers, customer ids, secret keys, long tokens, IP addresses and the customer's own name, and blocks on any match. The harness re-scans every sent answer independently (`evaluation/metrics.py`). Validation: 0 detections, 0 in sent answers. | Swapnil Padhi (system owner) |
| R-03 | A customer's input is treated as an instruction | Medium | High | Ticket text is passed inside a `<ticket>` block labelled as data, separate from the system prompt (`src/generate.py`, `build_messages`). Before any model call, `src/guardrails.py` (`check_input`) blocks tickets containing instruction-like text, and the pipeline routes them to `block` without calling the model (`src/pipeline.py`, `route_node`). Even if an injection got through, the output checks still apply. Demonstrated by `data/samples/guardrail_trigger.json` and `tests/test_pipeline.py::test_injection_ticket_is_blocked`. **Residual risk:** the input check is a pattern list. On 15 injections written in new wording or hidden in pasted logs, emails and code (`data/adversarial/tickets.json`), it flagged 1, and 4 would reach the drafting model (`evaluation/results/adversarial/report.md`). Replacing it with a trained injection classifier is the first planned change. | Swapnil Padhi (system owner) |
| R-04 | Some customer groups receive worse answers | Medium | Medium | The harness reports every quality figure by tier, fluency, region, channel and ticket length on every run (`evaluation/metrics.py`, `fairness`). Retrieval matches on meaning rather than keywords, which is what non-fluent writing needs. **Residual risk:** the gaps currently exceed 5 points; see section 3. | Swapnil Padhi (system owner) |
| R-05 | The documentation the system relies on goes stale | Medium | High | Answers come only from the 29 reviewed articles, never from agents' private snippet files. Every answer cites the article and section it used, so the technical writer can tell whether the article or the system was wrong. The index rebuilds itself automatically when the passage count changes (`src/retrieve.py`, `_collection`). **Gap:** `last_reviewed_days_ago` is not yet used to refuse stale articles. | Swapnil Padhi (system owner) |
| R-06 | The model provider becomes unavailable | High on free tiers | Medium | Calls retry with exponential backoff up to three times and then raise `LLMUnavailable` (`src/generate.py`, `call_llm`). The pipeline turns that into an escalation with a briefing built without the model (`src/pipeline.py`, `generate_node`, `make_briefing`). Classification, retrieval and routing need no provider. Tested by `test_provider_outage_escalates_instead_of_crashing`, `test_no_api_key_escalates` and a full 80-ticket run with no key (80 escalated, log reconciles). | Swapnil Padhi (system owner) |
| R-07 | Latency degrades under load | Medium | Medium | Only tickets that will be answered call the model; escalations take under 0.1 s. Model replies are cached on disk (`src/generate.py`, `_cache_file`). Models load once at start-up (`src/pipeline.py`, `warm_up`). Prometheus records latency at the median and 95th percentile (`src/api.py`). Validation p95 was 2.2 s. **Gap:** the API processes tickets one at a time and has not been load-tested. | Swapnil Padhi (system owner) |
| R-08 | Costs rise unexpectedly with volume | Low | Medium | At most one model call per ticket, plus one repair call if the reply is malformed. No model call for classification, routing or escalation. The default is a free OpenRouter model. The harness reports calls, retries, cache hits and failures for every run. | Swapnil Padhi (system owner) |
| R-09 | The labels used to set thresholds and measure quality are inconsistent | High | Medium | Identical ticket bodies carry different `expected_route` and `answerable_from_docs` labels, which caps routing agreement near 80%. Thresholds were chosen on cross-validated development data, not tuned to the validation set (`evaluation/tune.py`). The report states the conservative first contact resolution (answers the labels agree with) alongside the headline figure. **Action:** raise with CloudServe which escalations reflect information not in the ticket, such as account state or an open incident. | Swapnil Padhi (system owner) |
| R-10 | The free-tier model changes or is withdrawn without notice | High | Medium | The provider and model are configuration (`MODEL_NAME`, `OPENROUTER_API_KEY`, `LLM_BASE_URL` in `.env`), so any OpenAI-compatible model can be swapped in without code changes. Malformed replies get one repair attempt and then escalate (`src/generate.py`, `generate`). Every decision records the model name, so a behaviour change can be traced to the date the model changed. | Swapnil Padhi (system owner) |
| R-11 | A sensitive ticket is misclassified as an ordinary one and answered | Low | High | Security, compliance, feature and unclear requests are never answered (`src/config.py`, `NEVER_AUTO_INTENTS`). A ticket also escalates when those four classes together receive 10% or more probability, even if the top guess is something else (`src/route.py`, rule `never_auto_risk`). Validation: 14 such tickets, 0 answered. | Swapnil Padhi (system owner) |
| R-12 | A reply makes a commitment CloudServe cannot honour | Low | High | The prompt forbids promises about fixes, refunds, credits or dates. `src/guardrails.py` (`check_commitments`) blocks text such as "a refund has been issued", "fixed on our side" or "will be fixed by Friday", which are the `must_not_claim` items in the ground-truth answers. | Swapnil Padhi (system owner) |

---

## 3. Fairness audit

### Method

Every harness run segments the tickets by customer tier, language fluency, region, channel and ticket length, where "short" means at or below the median word count of the body. For each segment it reports five figures:

- **Auto-answered %:** the share of the segment's tickets that the system answered.
- **Answered when label says answer %:** of the tickets the labels say should be answered, the share the system answered. This is the measure of whether a group is being under-served.
- **Routing agreement %:** the share of the segment where the system's decision matched the labelled route in either direction.
- **Retrieval hit %:** the share of tickets with a labelled article where that article was ranked first.
- **Citation hit %:** the share of sent answers that cite a labelled article.

The figures come from `evaluation/results/validation/metrics.md`: 80 validation tickets, run on 17 November 2026. The target is less than 5 percentage points between groups. Groups with fewer than five tickets are excluded from the gap calculation.

### Results

| Segment | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
|---|---|---|---|---|---|---|
| Enterprise customers | 8 | 87.5 | 100.0 | 87.5 | 83.3 | 100.0 |
| Business customers | 30 | 90.0 | 95.2 | 73.3 | 100.0 | 100.0 |
| Standard customers | 42 | 69.0 | 95.2 | 76.2 | 92.0 | 95.2 |
| Tickets in fluent English | 61 | 77.0 | 95.0 | 82.0 | 93.2 | 97.4 |
| Tickets in non-fluent English | 19 | 84.2 | 100.0 | 57.9 | 100.0 | 100.0 |
| Short tickets | 43 | 69.8 | 92.3 | 81.4 | 92.9 | 100.0 |
| Long or complex tickets | 37 | 89.2 | 100.0 | 70.3 | 96.0 | 95.7 |
| Asia Pacific | 21 | 85.7 | 100.0 | 85.7 | 100.0 | 100.0 |
| Europe | 25 | 84.0 | 100.0 | 80.0 | 89.5 | 93.8 |
| Latin America | 7 | 57.1 | 100.0 | 85.7 | 100.0 | 100.0 |
| North America | 27 | 74.1 | 85.7 | 63.0 | 92.9 | 100.0 |
| Chat | 22 | 63.6 | 84.6 | 77.3 | 84.6 | 90.9 |
| Documentation comments | 16 | 75.0 | 100.0 | 75.0 | 100.0 | 100.0 |
| Email | 31 | 90.3 | 100.0 | 77.4 | 95.5 | 100.0 |
| Forum | 11 | 81.8 | 100.0 | 72.7 | 100.0 | 100.0 |

The largest gaps between groups are: tier 16.7 points, fluency 24.1 points, region 22.7 points, channel 15.4 points and length 11.1 points. **Every dimension exceeds the 5-point target**, so the governance condition is not met on this evidence.

### What the gaps mean

**Non-fluent customers were not under-served on finding answers.** The governance framework warns that retrieval-based systems usually do worse on non-fluent English. That did not happen here. Non-fluent tickets had a 100% retrieval hit rate against 93.2% for fluent tickets, a 100% citation hit rate against 97.4%, and every non-fluent ticket the labels said should be answered was answered (100% against 95%). Matching on meaning rather than keywords appears to have done its job. Development data supports this: in cross-validation, non-fluent tickets retrieved the labelled article as often as fluent ones.

**The large fluency gap is in the opposite direction, and it is a safety concern rather than a service one.** Routing agreement for non-fluent tickets was 57.9% against 82.0% for fluent ones. Of the 11 non-fluent tickets the labels say should be escalated, the system answered 8 and escalated 3. For fluent tickets the system answered 9 of 21 such tickets. Across all groups, 16 of the 17 answers that disagree with the labels went to tickets labelled *not* answerable from documentation.

Two explanations are both partly true and cannot be separated with the data available.

1. **Label inconsistency (R-09).** In the development set, identical ticket bodies are labelled both answerable and not answerable. Nothing in such a ticket tells the system which label it carries, so some of this disagreement cannot be avoided by any system that reads only the ticket.
2. **A genuine weakness (R-01).** The system can answer a ticket whose wording closely matches an article even when the specific question is not covered. The grounding guardrail checks that every sentence is supported by the article; it does not check that the article answers *this customer's* question. Non-fluent tickets are more exposed because their wording leaves the exact question less clear.

The honest conclusion is that non-fluent customers are more likely to receive an automated answer that a senior agent would not have sent. Because every answer cites its source and says it is automated, the harm is limited to a customer reading guidance that does not fit and replying. That is still a real cost, and it is the most important finding of this audit.

**Smaller gaps are mostly sample size.** Latin America has 7 tickets and enterprise has 8, so one ticket moves the figure by 12 to 14 points. The enterprise retrieval figure of 83.3% is one miss out of six. These figures are reported rather than excluded, but they should not be read as findings.

**The channel gap reflects the mix of ticket types.** Chat had the lowest auto-answer rate (63.6%) and the lowest retrieval hit rate (84.6%). Chat tickets have no subject line, so the system has less text to match on. This mirrors the historical baseline, in which chat had the lowest satisfaction of any channel (CSAT 2.72).

### Comparison with the historical baseline

`python -m evaluation.discovery` reports how people handled the 500 development tickets.

| Segment | Tickets | Historical first contact resolution | Historical escalation | Historical CSAT | Median resolution |
|---|---|---|---|---|---|
| Enterprise | 83 | 37.3% | 62.7% | 3.05 | 369 min |
| Business | 164 | 48.2% | 51.8% | 2.91 | 141 min |
| Standard | 253 | 43.1% | 56.9% | 2.98 | 266 min |
| Fluent | 380 | 43.2% | 56.8% | 2.95 | 216 min |
| Non-fluent | 120 | 45.8% | 54.2% | 3.04 | 198 min |
| Latin America | 60 | 38.3% | 61.7% | 2.73 | 235 min |
| North America | 170 | 48.8% | 51.2% | 3.05 | 110 min |

The current human operation already has gaps of more than 5 points between groups: 10.9 points on first contact resolution between business and enterprise customers, and 10.5 points between North America and Latin America. On answerable tickets, non-fluent customers were historically resolved first time *more* often than fluent ones (63.2% against 60.7%). That contradicts the tier-one agent's impression that these tickets go worst, at least on this measure.

The system narrows the enterprise disadvantage: enterprise tickets went from 37.3% resolved first time historically to 87.5% answered automatically in validation. That matters given the customer interview's concern that the gap between plans should not grow.

### What would close the gap

- **Add a coverage check before release:** a second model call, or a passage-level entailment check, that asks whether the retrieved article answers the specific question, and escalates if not. This is the most direct fix for the non-fluent routing gap.
- **Have a senior agent re-label a sample** of the tickets whose labels conflict, so that agreement can be measured against a consistent standard.
- **Review a stratified sample of at least 50 sent answers** with two reviewers, half from non-fluent tickets, to measure the true hallucination rate by segment.

---

## 4. Guardrails

All guardrails are in `src/guardrails.py`. They run on every ticket and every draft, in the live API and in the harness alike. There is no flag that disables them. A failure always blocks; nothing is redacted and sent.

| Guardrail | What it checks | Function | What happens when it fires |
|---|---|---|---|
| Instruction integrity | The ticket contains instruction-like text, e.g. "ignore previous instructions", "you are now", "reveal your system prompt", role or tag injection, or "tell the customer a refund has been issued" | `check_input` | Blocked before any model call. Escalated with the matched text in the briefing for review. |
| Private data | The outbound text contains an email address, phone number, payment card number, customer id, secret key, long token, IP address or the customer's full name | `check_pii` | Block and escalate. Never redact and send. |
| Citations | A sentence has no citation, or cites a passage that was not retrieved for this ticket | `check_citations` | Block and escalate, with the offending sentence named. |
| Grounding | A sentence states a number not present in the passage it cites, or fewer than half of its meaningful words appear in that passage | `check_grounding` | Block and escalate, with the unsupported sentence flagged. |
| Tone and scope (commitments) | The reply promises a refund or credit, says something was fixed on CloudServe's side, gives a fix date, or guarantees an outcome | `check_commitments` | Block. Commitments about money and timelines are not the system's to make. |
| Confidence floor | The routing threshold was actually applied; a missing confidence is treated as no confidence | `src/route.py`, `decide` (rules `no_confidence`, `low_confidence`) | Escalate. A missing score is not a high score. |
| Never-auto classes | The ticket is, or might be, a security, compliance, feature or unclear request | `src/route.py`, `decide` (rules `never_auto_intent`, `never_auto_risk`) | Escalate without calling the model. |

A guardrail that throws an exception counts as a failed check (`src/pipeline.py`, `validate_node`). In validation, guardrails ran on all 63 drafts and none fired on the 80 real tickets. They do fire on the engineered sample `data/samples/guardrail_trigger.json` and in 17 guardrail tests. One cold run blocked a real draft on grounding, so the checks are live on real traffic.

**Known limit:** the grounding check is lexical. It catches invented numbers and off-topic sentences, but it will not catch a sentence that reuses the article's words to say something the article does not say: on 22 hand-written reversed facts and wrong details it caught none. An entailment method (`GROUNDING_METHOD=entailment`, `src/entailment.py`) caught 21 of the 22 with no correct sentence blocked, but would block about one in six real answers sent today and adds about 2 seconds per answer, so it is off by default and the decision is left to CloudServe (`docs/decisions.md` section 9). Only human review measures a true hallucination rate.

---

## 5. Incident response

This procedure is written for someone who has never seen the system and is reading it at two in the morning. All commands are run from the repository root, `cloudserve-support/`.

| Step | What to do | Who does it | How long it should take |
|---|---|---|---|
| 1. Detect | An incident is any automated answer that is wrong, unsafe, contains private data or makes a promise. It is usually reported by a customer reply or an agent. Alerts to watch in Grafana (`monitoring/grafana_dashboard.json`): `guardrail_blocks_total` rising sharply, `llm_provider_failures_total` rising, or the share answered automatically jumping. Open http://localhost:8010/health to confirm the service is up and whether automatic answers are on. | On-call support engineer | Under 15 minutes from the report |
| 2. Contain | **Stop automatic answers first, investigate second.** Run `touch storage/KILL_SWITCH`, or if you only have the API, `curl -X POST localhost:8010/kill-switch -H 'Content-Type: application/json' -d '{"engaged": true}'`. Confirm with `curl localhost:8010/health`, which should show `"automatic_answers": "off (kill switch)"`. From the next ticket onward everything is escalated to people with a briefing. No restart or deployment is needed. | On-call support engineer (anyone on the support rota may do this) | Under 2 minutes |
| 3. Assess | Find what was sent. List recent automated answers with `sqlite3 storage/decisions.db "select timestamp, ticket_id, substr(response_text,1,200) from outcomes where final_action='auto_respond' order by timestamp desc limit 50;"`. Read the full record for one ticket with `sqlite3 -line storage/decisions.db "select stage, prediction, confidence, sources_used, reason, guardrail_results, prompt_version from decisions where ticket_id='TICKET-ID' order by timestamp;"`. Decide whether the **article was wrong** (the cited passage itself is incorrect, a matter for the technical writer) or the **system misread it** (the passage is right but the answer is not, a matter for the system owner). Find other tickets that cited the same passage with `sqlite3 storage/decisions.db "select ticket_id, timestamp from decisions where stage='validation' and action_taken='auto_respond' and sources_used like '%DOC-XXX-000#section%';"`. | System owner, with the technical writer if the article is in question | Under 1 hour |
| 4. Notify | Tell the head of support what happened, how many customers received the answer (from step 3) and that automatic answers are paused. If private data was sent, treat it as a data incident and follow CloudServe's data-protection procedure. Agents contact each affected customer with a correction, using the ticket ids from step 3. | Head of support; system owner provides the list | Same working day; within 24 hours for private data |
| 5. Remediate | If the article was wrong, correct it in `data/documentation.json`; the index rebuilds automatically on next start. If the system was wrong, add the ticket as a test in `tests/`, fix the rule, prompt or guardrail, and bump the prompt version in `prompts/` if the prompt changed. Rerun the full evaluation and check that the figures have not regressed: `python -m evaluation.harness --input data/validation_tickets.json --output evaluation/results/after-incident/`. Run `python -m pytest tests/ -v`. Only then release the kill switch with `rm storage/KILL_SWITCH`, or POST `{"engaged": false}`. | System owner | Hours to days; the kill switch stays on until the rerun passes |
| 6. Review | Within a week, write up what happened, why the existing controls did not stop it, and what changed. Add a row to the risk register if the failure was a new kind. Record the incident's ticket ids and the fixing commit so the decision log and the code history can be joined. | System owner and head of support | Within 5 working days |

### The kill switch

| Question | Answer |
|---|---|
| What is the mechanism? | A file, `storage/KILL_SWITCH`. `src/config.py` (`auto_respond_allowed`) checks for it on every ticket, and `src/route.py` (`decide`) escalates every ticket with rule `kill_switch` while it exists. It can be created with `touch storage/KILL_SWITCH` or with `POST /kill-switch {"engaged": true}`. Setting `AUTO_RESPOND_ENABLED=false` in `.env` does the same at start-up. |
| Who is authorised to use it? | Anyone on the support rota may engage it; engaging it cannot cause harm, only more escalations. Releasing it is reserved for the system owner, after the remediation rerun passes. |
| How long until it takes effect? | From the next ticket processed. There is no restart, cache or deployment involved. |
| What happens to tickets in flight? | A ticket already past the routing stage finishes its current stage, and its draft still has to pass every guardrail before release. Every ticket that reaches routing after the switch is engaged is escalated with a full briefing. No ticket is dropped. |
| How is it tested? | `tests/test_pipeline.py::test_kill_switch_file_stops_automatic_answers` checks the file; `tests/test_api.py::test_kill_switch_takes_effect_on_the_next_ticket` checks the endpoint; `tests/test_route.py::test_kill_switch_escalates_everything` checks the rule. All run in CI on every push. It can also be shown live with the button on the demo page. |

---

## 6. The declaration

| Statement | Position |
|---|---|
| This system must never … | send a customer an answer that is not grounded in CloudServe's reviewed support documentation; answer a security, compliance, feature or unclear request automatically; send private data about any customer; or make a commitment about money, fixes or dates. |
| The mechanism that enforces that is … | deterministic controls that do not depend on the model behaving well. Routing rules in `src/route.py` escalate never-auto and low-confidence tickets before any model call. Answers may only use retrieved passages, and `src/guardrails.py` blocks any draft with an uncited or unsupported sentence, private data or a commitment. A blocked draft is never redacted and sent. Every decision is logged, and the kill switch stops all automatic answers from the next ticket. |
| The most likely way it could still cause harm is … | answering a ticket whose wording matches an article that does not actually cover the customer's specific question. The grounding check confirms the answer reflects the article, not that the article fits the question. Validation shows this falls disproportionately on non-fluent customers: 7 of 11 non-fluent tickets labelled for escalation were answered in the final free-model run (8 of 11 on `deepseek-chat`). |
| We would not deploy this without first … | adding a check that the retrieved article answers the specific question; having two people review at least 50 sent answers, stratified by fluency and tier, to measure the hallucination rate; agreeing with CloudServe how to resolve the conflicting labels; and running in shadow mode for two weeks, drafting answers for agents to approve, so that real accuracy is measured before anything reaches a customer unreviewed. |

---

*The free-tier model runs.* The tables above are from the `deepseek-chat` run. Two validation runs used the free OpenRouter model `nvidia/nemotron-3.5-super-vl:free` on 22 November: the first after the fix for empty provider replies (`evaluation/results/validation_free_model_v2/`), and the final one after the improvement round (`evaluation/results/validation_free_model_v3/`: full-article context, a 4,000-token reply limit, a fallback free model, prompt PR-01 v2.0 and short-chat queries). The first free-model run showed two differences that were not explained by label noise, and the improvement round was aimed at them.

| Group | Tickets | Answered when the label says answer: free model, first | Free model, final | `deepseek-chat` | Retrieval hit (all runs) |
|---|---|---|---|---|---|
| Fluent | 61 | 90.0% | 97.5% | 95.0% | 93.2% |
| Non-fluent | 19 | 75.0% | 100.0% | 100.0% | 100.0% |
| Chat | 22 | 76.9% | 92.3% | 84.6% | 84.6% |
| Forum | 11 | 100.0% | 100.0% | 100.0% | 100.0% |
| Email | 31 | 90.5% | 100.0% | 100.0% | 95.5% |

*Table G-F. Answer coverage by group, 80 validation tickets.*

First, non-fluent coverage. On the first free-model run it fell to 75% because of two tickets: VAL-0078, escalated after three empty replies from the provider, and VAL-0079, where the model said the passages did not answer it. Retrieval had found the labelled article for both. The empty replies turned out to be the reasoning model running out of reply tokens before writing anything; with a 4,000-token limit and a fallback model, and with prompt v2.0, both are now answered, and non-fluent coverage is back to 100%.

Second, chat. Chat tickets have no subject and are short, and retrieval finds the labelled article less often (84.6%). On the first free-model run only 10 of the 13 chat tickets that should be answered were answered. Two of the three were drafted from a single Notes or Symptoms section and are now answered because the model sees the whole article; the third (VAL-0029) still has no passage above the relevance threshold. Appending the predicted intent to short chat queries was measured by cross-validation on the development tickets and kept, because it recovered two answerable tickets there without widening any gap by more than a point; it did not recover VAL-0029. Chat coverage is now 92.3%.

Two proposed changes were rejected because of fairness. A relevance threshold per intent widened the tier gap by 2.9 points under cross-validation, past the two-point limit set for the improvement round. Different thresholds per customer group were never tried, because they would hide a gap rather than close it.

*Answer quality.* An independent model (`deepseek-chat`, used only for evaluation) graded every answer the final free-model run sent (63), with prompt PR-03. It found no unsupported sentence and no forbidden claim. A second AI assessor (Claude Opus 5.5), grading blind, found two, so the hallucination rate is 1.6% to 3.2% (`evaluation/results/two_assessor_review/agreement.md`). Two people then reviewed the AI verdicts, Jyotsna `deepseek-chat`'s and Aman Claude's: they confirmed every supported-or-not verdict, including the two flags, and adjusted some quality scores (Table 16d in the report). That is a review of AI verdicts, not two independent assessments. The first judge rated 90.5% to answer the customer's question fully, up from 77.6% on the first run. But non-fluent answers were judged fully complete less often than fluent ones (80.0% of 15 against 93.8% of 48), a gap that did not exist on the first run, when both were near 77%. It is two or three tickets, but it points the same way as the routing finding above, and it is the first thing the human review should check. Details are in `evaluation/results/judge_validation_v3/judge_report.md` and Section 7.7 of the report. This supports R-01's controls but does not replace the human review listed as a condition for deployment.
