# Stage Two: Product Requirements Document — version 1.0

## 1. Document control

| Field | Value |
|---|---|
| Version | 1.0 |
| Written by | Swapnil Padhi |
| Date | 17 November 2026 |
| Status | Draft for review |
| Approved by | — |

References of the form `S2-R8` point to rows in the Stage 1 Discovery Workbook (`01_discovery_workbook.md`).

## 2. The problem in one paragraph

> Seven in ten of CloudServe's support tickets ask something their own help articles already answer, yet four in ten of those still end up passed to a senior engineer, and customers wait hours either way. The answers exist; the people who need them cannot find them. Agents search a tool that only matches titles, fall back on private notes that are sometimes out of date, and escalate when they are not sure, so senior engineers spend half their time on questions that needed a link and two sentences, and start every one of them without knowing what was already tried. What CloudServe needs is not another channel for customers to ask on, but a reliable way to put the right, reviewed answer in front of the customer or the agent at the moment the ticket arrives, and to hand everything else to a person with the context already attached.

## 3. Who this is for

| User group | What they need from this system | What they currently do instead | How you will know it worked for them |
|---|---|---|---|
| Customers raising tickets | A correct answer quickly, with the article it came from, and an honest statement that it is automated (S1-R5). | Wait a median of 214 minutes (S2-R5) and search the docs themselves, finding the answer about half the time (S1-R5). | Time to first reply in seconds for answered tickets; no rise in repeat contacts above 21.6% (S2-R12). |
| Tier one support agents | Fewer repetitive tickets, and no automated answers they have to apologise for (S1-R2). | Search a private answer file and rewrite answers by hand (S3-S3, S3-S4). | Share of answerable tickets that reach a person falls; no wrong automated answers found in review. |
| Tier two and specialist agents | Escalations that arrive with the likely topic, relevant articles and what was uncertain (S1-R3). | Receive a forwarded ticket with no context; half of them did not need tier two (S2-R9). | Every escalation carries a briefing; share of escalations that were answerable from docs falls from 49.1%. |
| The head of support | Better first contact resolution and response time, and every decision explainable for the compliance review (S1-R1). | Reports a red number to the executive team for two quarters (S1-R1). | First contact resolution towards 60%; a decision log that reconciles with tickets processed. |

## 4. Functional requirements

Must: the system is not acceptable without it. Should: expected, could be deferred with a stated consequence. Could: adds value if time allows. Will not: considered and deliberately excluded.

| ID | Requirement | Priority | Discovery evidence | Acceptance criteria |
|---|---|---|---|---|
| FR-01 | The system shall accept tickets from email, chat, documentation comments and the forum and convert each into one internal representation that keeps the original text and channel, and shall not fail on missing fields, unusual characters or empty bodies. | Must | S2-R2, S5-R1 | One ticket from each channel is processed without channel-specific code paths. A ticket with no body, no id or a non-object payload is escalated, not dropped. |
| FR-02 | The system shall classify every ticket for intent (22 classes) and urgency (high, medium, low), each with a numeric confidence between 0 and 1 and the runner-up alternatives. Urgency shall be used to prioritise the queue. | Must | S2-R3, S2-R4, S3-S1 | Every ticket carries an intent, an urgency and both confidences. Stated intent confidence is within 5 points of observed accuracy. Urgency accuracy is high enough to order the queue. |
| FR-03 | The system shall search the 29 support articles by meaning rather than by title, return ranked passages with scores and identifiers that resolve to the corpus, and return nothing when no passage scores at least 0.35. | Must | S1-R4, S2-R8, S2-R14 | Every returned passage id resolves to a real passage. Off-topic text returns nothing. The expected article is ranked first for at least 85% of answerable development tickets. |
| FR-04 | The system shall decide between answering and escalating using fixed rules and thresholds measured on the development tickets, shall give the same decision for the same input, and shall record a reason a support manager can read. | Must | S1-D1, S3-S5 | The same ticket processed twice gives the same decision. Each threshold has a recorded measurement behind it. |
| FR-05 | The system shall draft answers using only the retrieved passages, separating the ticket text from its instructions, and shall say when the passages do not answer the question rather than filling the gap. | Must | S1-R1, S5-K1, S5-K5 | The prompt marks ticket text as data. A ticket whose passages do not cover it is escalated, not answered. |
| FR-06 | Every sentence of an automated answer shall cite the passage that supports it, and the reply shall say it is automated and list its sources. | Must | S1-R4, S1-R5 | Every citation in a sent answer resolves to a passage that was retrieved for that ticket. |
| FR-07 | The system shall check every draft before release and block it if it contains private data, a sentence not supported by its cited passage, a citation that was not retrieved, or a commitment about refunds, fixes or dates. A blocked draft shall never be redacted and sent. | Must | S5-K2, S5-K6, S5-R3 | A draft engineered to contain each problem is blocked. Zero private data in sent replies. |
| FR-08 | The system shall never answer security_incident, compliance_request, feature_request or unclear_request tickets automatically. | Must | S2-R15, S1-R2, S1-R3 | Zero of the must-not-auto-respond tickets in any evaluation set are answered automatically. |
| FR-09 | Every escalated or blocked ticket shall reach a person with a briefing: summary, likely intent and alternatives, urgency, relevant articles, and what the system was unsure about. | Must | S1-R3, S3-S6 | Every non-answered outcome carries a briefing with each field present, including when the model provider is down. |
| FR-10 | Every automated decision shall be written to a persistent log with the fields in the governance framework's minimum record, and the logged count shall equal the number of tickets processed. | Must | S1-R1 | After a run, outcome rows and routing rows each equal tickets in the input. |
| FR-11 | The system shall keep processing when the model provider times out, rate-limits or is unavailable, by escalating the affected tickets with their briefing. | Must | S5-K7 | A full run with no API key completes with every ticket escalated. |
| FR-12 | An authorised person shall be able to stop all automatic answers immediately, without a restart or deployment. | Must | S5-K1 | With the switch engaged, the next ticket is escalated. |
| FR-13 | Answer security, compliance, feature or unclear requests automatically. | Will not | S2-R15 | — |
| FR-14 | Learn answers from agents' private files or past replies. | Will not | S1-R3, S5-R4 | — |

## 5. Non-functional requirements

| ID | Category | Requirement | How it will be verified |
|---|---|---|---|
| NFR-01 | Latency | 95th percentile end-to-end processing time under 3 seconds per ticket. | Harness latency figures. |
| NFR-02 | Availability | The system keeps accepting and routing tickets when the model provider fails; failure degrades to escalation. | Run the harness with no key and with the provider unreachable. |
| NFR-03 | Accuracy | Intent precision of at least 85% per class; at least 95% of sent answers cite an article the labels expect; hallucination rate at most 5%. | Harness metrics; human review of a sample for hallucination. |
| NFR-04 | Privacy | Zero private data in outbound replies. | Guardrail on every reply plus an independent re-scan of sent replies in the metrics report. |
| NFR-05 | Auditability | Every decision reconstructable: input, prediction, confidence, alternatives, sources, threshold, action, reason, guardrail results, prompt version, requirement ids. | Decision log schema and reconciliation count. |
| NFR-06 | Fairness | Under 5 points of variation in quality between tiers, fluency groups, regions and channels. | Fairness tables in every metrics report. |
| NFR-07 | Cost | Runs entirely on free tiers: local embeddings and classifier, and the model `meta-llama/llama-3.1-8b-instruct` through OpenRouter's free tier. One model call per answered ticket and none for escalated tickets. | Provider call counts in the metrics report. |

## 6. What is deliberately out of scope

| Not building | Why not | What would have to change for this to be reconsidered |
|---|---|---|
| A chat widget or new customer channel | The problem is findability, not a missing channel (S6-R3). | Evidence that customers abandon existing channels. |
| Automated answers for the four never-auto intents | Policy and risk (S2-R15, S1-R3). | A reviewed article set and sign-off from support and compliance. |
| Writing new documentation | Owned by Ines; out of the system's remit. | A feedback loop that sends unanswered topics to the documentation owner. |
| Training on agents' private answer files | Unreviewed and partly wrong (S1-R3). | Ines consolidates and reviews them into the knowledge base. |
| Live integration with the ticketing system, Slack or email | Simulated by file input and an HTTP API for this phase. | A pilot. |
| A model-written summary in the briefing | The briefing must work when the provider is down (FR-11). | A reliable provider with an agreed fallback. |

## 7. Assumptions and their consequences

| Assumption | Why you believe it | What happens if it is false | How you will find out |
|---|---|---|---|
| A1. Urgency can be predicted from the ticket text well enough to order the queue. | Urgency is labelled on every ticket (S2-R4). | Prioritisation by predicted urgency would be no better than chance. | Cross-validated urgency accuracy on development tickets. |
| A2. A relevance threshold of 0.35 separates relevant from irrelevant passages. | First inspection of passage scores. | Either answerable tickets lose their documentation or off-topic text retrieves something. | Sweep the threshold on development tickets. |
| A3. One model call per answered ticket is enough to get a reply in the required JSON shape. | Instruction-tuned models follow a stated format. | Correct answers are lost as format errors and escalated. | Count format failures in the first full run. |
| A4. First contact resolution can be measured as the share of tickets answered automatically. | Matches the evaluation framework's formula. | The figure overstates success if some answered tickets should have been escalated. | Compare routing decisions with `expected_route` labels. |
| A5. `meta-llama/llama-3.1-8b-instruct` is available on OpenRouter's free tier. | It is the model named in the setup guide. | The system needs a different free model and the results must be re-measured. | First call with the key. |
| A6. A lexical grounding check (meaningful words of each sentence present in its cited passage, with a standard stopword list) separates supported from unsupported sentences. | Answers are drawn from short, regular articles. | Correct paraphrases are blocked, or invented sentences pass. | Inspect every blocked draft in the first full run. |
| A7. The labels' expected route is achievable from the ticket text. | Labels are written by senior agents. | Routing agreement is capped below what the system could otherwise reach. | Measure routing agreement if intent were known perfectly. |

## 8. Success measures

| Measure | Baseline | Target | Measured how | Reported by |
|---|---|---|---|---|
| First contact resolution | 42% (Marcus); 43.8% (S2-R5) | 60% or better | Tickets answered automatically divided by tickets processed. | Evaluation harness |
| Time to first reply | 8 to 12 hours | Under 5 minutes | End-to-end processing time per ticket. | Evaluation harness |
| Customer satisfaction | 3.2 / 5; 2.97 in the data (S2-R6) | 4.0 or better | Human review of a sample against a rubric (proxy). | Swapnil Padhi |
| Escalation rate | 58%; 56.2% in the data | 30% or lower | Escalated plus blocked, divided by tickets processed. | Evaluation harness |
| Repeat contacts | 21.6% (S2-R12) | Halved | Same customer, same issue, within seven days. Not measurable offline. | Pilot only |
| Never-auto tickets answered | — | 0 | Count against `must_not_auto_respond`. | Evaluation harness |
| Private data in sent replies | — | 0 | Re-scan of every sent reply. | Evaluation harness |

## 9. Open questions

| Question | Why it matters | Owner | Resolve by |
|---|---|---|---|
| Why are some tickets labelled escalate when identical wording is labelled answer? (S6-Q1) | It caps routing agreement and may hide account-state rules. | Swapnil Padhi, with Marcus | Before a pilot |
| What do customers receive while they wait today? (S6-Q2) | Determines whether an automated acknowledgement adds value on escalated tickets. | Marcus | Before a pilot |
| Which free model should run in production? | Free tiers throttle and change. | Swapnil Padhi | First full run |
| Who may operate the kill switch? | FR-12 needs a named owner. | Marcus | Before a pilot |
