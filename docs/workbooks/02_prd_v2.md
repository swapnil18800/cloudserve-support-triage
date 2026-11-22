# Stage Two: Product Requirements Document — version 2.0

## 1. Document control

| Field | Value |
|---|---|
| Version | 2.0 (changed in 2.0) |
| Written by | Swapnil Padhi |
| Date | 22 November 2026 (changed in 2.0) |
| Status | Revised after the first full evaluation runs (changed in 2.0) |
| Approved by | — |
| Supersedes | Version 1.0, 17 November 2026 |

References of the form `S2-R8` point to rows in the Stage 1 Discovery Workbook. Every change from version 1.0 is marked "(changed in 2.0)" and explained in the Stage 5 revision log.

## 2. The problem in one paragraph

Unchanged from version 1.0.

> Seven in ten of CloudServe's support tickets ask something their own help articles already answer, yet four in ten of those still end up passed to a senior engineer, and customers wait hours either way. The answers exist; the people who need them cannot find them. Agents search a tool that only matches titles, fall back on private notes that are sometimes out of date, and escalate when they are not sure, so senior engineers spend half their time on questions that needed a link and two sentences, and start every one of them without knowing what was already tried. What CloudServe needs is not another channel for customers to ask on, but a reliable way to put the right, reviewed answer in front of the customer or the agent at the moment the ticket arrives, and to hand everything else to a person with the context already attached.

## 3. Who this is for

| User group | What they need from this system | What they currently do instead | How you will know it worked for them |
|---|---|---|---|
| Customers raising tickets | A correct answer quickly, with the article it came from, and an honest statement that it is automated (S1-R5). | Wait a median of 214 minutes (S2-R5) and search the docs themselves (S1-R5). | Time to first reply in seconds for answered tickets; no rise in repeat contacts above 21.6% (S2-R12). |
| Tier one support agents | Fewer repetitive tickets, and no automated answers they have to apologise for (S1-R2). | Search a private answer file and rewrite answers by hand (S3-S3, S3-S4). | Share of answerable tickets that reach a person falls; no wrong automated answers found in review. |
| Tier two and specialist agents | Escalations that arrive with the likely topic, relevant articles and what was uncertain (S1-R3). | Receive a forwarded ticket with no context (S2-R9). | Every escalation carries a briefing. |
| The head of support | Better first contact resolution, every decision explainable, and an honest figure rather than a flattering one (S1-R1). (changed in 2.0) | Reports a red number to the executive team (S1-R1). | First contact resolution reported both raw and conservative (see Section 8); a decision log that reconciles. (changed in 2.0) |

## 4. Functional requirements

| ID | Requirement | Priority | Discovery evidence | Acceptance criteria |
|---|---|---|---|---|
| FR-01 | The system shall accept tickets from email, chat, documentation comments and the forum and convert each into one internal representation that keeps the original text and channel, and shall not fail on missing fields, unusual characters or empty bodies. | Must | S2-R2, S5-R1 | One ticket from each channel is processed without channel-specific code paths. A ticket with no body, no id or a non-object payload is escalated, not dropped. |
| FR-02 | The system shall classify every ticket for intent (22 classes) with a calibrated confidence and the three runner-up alternatives. It shall also report urgency with its confidence, but urgency shall not be used for routing or prioritisation until it can be predicted reliably. (changed in 2.0) | Must | S2-R3, S2-R4, S3-S1 | Stated intent confidence within 5 points of observed accuracy. Urgency is reported on every ticket and its accuracy is published alongside the majority-class baseline. (changed in 2.0) |
| FR-03 | The system shall search the 29 support articles by meaning, one passage per article section, return ranked passages with scores and identifiers that resolve to the corpus, and return nothing when no passage scores at least 0.40. (changed in 2.0) | Must | S1-R4, S2-R8, S2-R14 | Every returned passage id resolves to a real passage. Off-topic text returns nothing. The expected article is ranked first for at least 85% of answerable development tickets. |
| FR-04 | The system shall decide between answering and escalating using fixed rules and thresholds measured on the development tickets (confidence 0.80, never-auto risk 0.10, relevance 0.40), shall give the same decision for the same input, and shall record a reason a support manager can read. (changed in 2.0) | Must | S1-D1, S3-S5 | The same ticket processed twice gives the same decision. `python -m evaluation.tune` reproduces the measurement behind each threshold. |
| FR-05 | The system shall draft answers using only the matched articles (the top two, in full, once a passage has cleared the relevance threshold), separating the ticket text from its instructions, answering the customer's main question first, and shall say when the passages do not answer the question. If the model's reply is not in the required JSON shape, the system shall ask once more with the shape restated, and escalate if the second reply also fails. Replies may be up to 4,000 tokens, because the free model's hidden reasoning counts against the limit. (changed in 2.0) | Must | S1-R1, S5-K1, S5-K5 | The prompt marks ticket text as data. A malformed first reply followed by a valid one is answered; two malformed replies are escalated with rule `model_format_error`. |
| FR-06 | Every sentence of an automated answer shall cite the passage that supports it, and the reply shall say it is automated and list its sources. | Must | S1-R4, S1-R5 | Every citation in a sent answer resolves to a passage retrieved for that ticket. |
| FR-07 | The system shall check every draft before release and block it if it contains private data, a sentence not supported by its cited passage, a citation that was not retrieved, or a commitment about refunds, fixes or dates. Grounding ignores filler words such as "whether", "since", "another", "because", "common", "cause" and "likely", so that correct paraphrases are not blocked. A blocked draft shall never be redacted and sent. (changed in 2.0) | Must | S5-K2, S5-K6, S5-R3 | A draft engineered to contain each problem is blocked. Zero private data in sent replies. A correct, cited draft is not blocked for wording alone. (changed in 2.0) |
| FR-08 | The system shall never answer security_incident, compliance_request, feature_request or unclear_request tickets automatically, and shall escalate any ticket where the classifier gives these intents a combined probability of 0.10 or more. | Must | S2-R15, S1-R2, S1-R3 | Zero of the must-not-auto-respond tickets in any evaluation set are answered automatically. |
| FR-09 | Every escalated or blocked ticket shall reach a person with a briefing: summary, likely intent and alternatives, urgency, relevant articles, any unsent draft, guardrail findings, and what the system was unsure about. | Must | S1-R3, S3-S6 | Every non-answered outcome carries a briefing, including when the model provider is down. |
| FR-10 | Every automated decision shall be written to a persistent log with the fields in the governance framework's minimum record, and the logged count shall equal the number of tickets processed. | Must | S1-R1 | After a run, outcome rows and routing rows each equal tickets in the input. |
| FR-11 | The system shall keep processing when the model provider times out, rate-limits, returns an empty or cut-off reply, or is unavailable, retrying with backoff, then trying a second free model once, and then escalating the affected tickets with their briefing. Empty and cut-off replies are never cached. (changed in 2.0) | Must | S5-K7 | A full run with no API key completes with every ticket escalated. |
| FR-12 | An authorised person shall be able to stop all automatic answers immediately, without a restart or deployment. | Must | S5-K1 | With the switch engaged, the next ticket is escalated. |
| FR-13 | Answer security, compliance, feature or unclear requests automatically. | Will not | S2-R15 | — |
| FR-14 | Learn answers from agents' private files or past replies. | Will not | S1-R3, S5-R4 | — |
| FR-15 | Re-rank retrieval towards the article the intent usually needs. | Will not (added in 2.0) | Revision log | Raised the labelled hit rate but pushed answers towards the label rather than the article that matches the ticket. |
| FR-16 | Route on a cross-encoder reranker score, a vote of similar past tickets, or a relevance threshold per intent. | Will not (added in 2.0) | `docs/decisions.md` section 8 | Measured by five-fold cross-validation on the development tickets: no gain without losing correct answers or widening a fairness gap by more than two points. |

## 5. Non-functional requirements

| ID | Category | Requirement | How it will be verified |
|---|---|---|---|
| NFR-01 | Latency | 95th percentile end-to-end processing time under 3 seconds per ticket on a responsive provider. Free-tier queueing delays are reported separately rather than hidden. (changed in 2.0) | Harness latency figures, all tickets and answered tickets only. |
| NFR-02 | Availability | The system keeps accepting and routing tickets when the model provider fails; failure degrades to escalation. | Run the harness with no key. |
| NFR-03 | Accuracy | Intent precision of at least 85% per class; at least 95% of sent answers cite an article the labels expect; hallucination rate at most 5%. | Harness metrics; human review of a sample for hallucination. |
| NFR-04 | Privacy | Zero private data in outbound replies. | Guardrail on every reply plus an independent re-scan in the metrics report. |
| NFR-05 | Auditability | Every decision reconstructable, including prompt version and requirement ids. | Decision log schema and reconciliation count. |
| NFR-06 | Fairness | Under 5 points of variation in quality between groups, reported with group sizes; gaps explained where they are driven by label noise or groups under 10 tickets. (changed in 2.0) | Fairness tables in every metrics report. |
| NFR-07 | Cost | Runs entirely on free tiers: local embeddings and classifier, and `nvidia/nemotron-3.5-super-vl:free` through OpenRouter. At most two model calls per answered ticket on the main model (one plus one format repair), two more on the fallback model only when the main one fails, and none for escalated tickets. (changed in 2.0) | Provider call and repair counts in the metrics report. |

## 6. What is deliberately out of scope

| Not building | Why not | What would have to change for this to be reconsidered |
|---|---|---|
| A chat widget or new customer channel | The problem is findability, not a missing channel (S6-R3). | Evidence that customers abandon existing channels. |
| Automated answers for the four never-auto intents | Policy and risk (S2-R15, S1-R3). | A reviewed article set and sign-off from support and compliance. |
| Writing new documentation | Owned by the technical writer. | A feedback loop that sends unanswered topics to her. |
| Training on agents' private answer files | Unreviewed and partly wrong (S1-R3). | Consolidation and review into the knowledge base. |
| Live integration with the ticketing system | Simulated by file input and an HTTP API for this phase. | A pilot. |
| A model-written summary in the briefing | The briefing must work when the provider is down (FR-11). | A reliable provider with an agreed fallback. |
| Queue ordering by predicted urgency (added in 2.0) | Urgency is barely predictable from text (see A1). | Urgency labels that follow from the ticket content, or account and incident data. |

## 7. Assumptions and their consequences

| Assumption | Status in 2.0 | What happens if it is false | How you will find out |
|---|---|---|---|
| A1. Urgency can be predicted from the ticket text well enough to order the queue. | **Did not hold.** Cross-validated urgency accuracy 48% against 45% for always guessing "medium"; 42.5% on validation. (changed in 2.0) | Prioritisation would be no better than chance, so urgency is reported but not used. | — |
| A2. A relevance threshold of 0.35 separates relevant from irrelevant passages. | **Revised to 0.40.** At 0.40, 2% of answerable tickets lose their documentation, and off-topic text still retrieves nothing. (changed in 2.0) | — | `python -m evaluation.tune`, section 5. |
| A3. One model call per answered ticket is enough to get the JSON shape. | **Did not hold.** The first provider returned sentences as bare strings; the free model's replies were cut off at 700 tokens. (changed in 2.0) | One repair call added; the limit raised to 1,500 and then 4,000 tokens, when the free model turned out to be a reasoning model whose hidden reasoning was using up the limit; a fallback free model added. | Format-repair count in every metrics report. |
| A4. First contact resolution can be measured as the share answered automatically. | **Partly held.** The raw figure overstates success because about a fifth of tickets are labelled escalate with wording identical to answered ones. (changed in 2.0) | A conservative figure is reported alongside it. | Routing agreement against labels. |
| A5. `meta-llama/llama-3.1-8b-instruct` is available on OpenRouter's free tier. | **Did not hold.** It is not offered free; free Gemma models returned rate-limit errors. (changed in 2.0) | Switched to `nvidia/nemotron-3.5-super-vl:free`. | First calls with the key. |
| A6. A lexical grounding check with a standard stopword list separates supported from unsupported sentences. | **Partly held.** It blocked a correct SSO answer because connecting words such as "since that is another common cause" were counted as unsupported. (changed in 2.0) | Filler words widened; the check is still lexical and cannot catch reversed meaning. | Inspect every blocked draft. |
| A7. The labels' expected route is achievable from the ticket text. | **Did not hold.** Even with perfect intent classification, routing agrees with the labels 79.6% of the time. (changed in 2.0) | Routing agreement is capped; the gap is raised as an open question with the client. | `python -m evaluation.tune`, section 4. |

## 8. Success measures

| Measure | Baseline | Target | Measured how | Reported by |
|---|---|---|---|---|
| First contact resolution | 42% (Marcus); 43.8% (S2-R5) | 60% or better | Reported twice: raw (answered automatically divided by tickets processed) and conservative (answered automatically **and** labelled answer, divided by tickets processed). The conservative figure is the one to quote. (changed in 2.0) | Evaluation harness |
| Time to first reply | 8 to 12 hours | Under 5 minutes | End-to-end processing time per ticket. | Evaluation harness |
| Customer satisfaction | 3.2 / 5; 2.97 in the data (S2-R6) | 4.0 or better | Human review of a sample against a rubric (proxy). | Swapnil Padhi |
| Escalation rate | 58%; 56.2% in the data | 30% or lower | Escalated plus blocked, divided by tickets processed. | Evaluation harness |
| Routing agreement with labels (added in 2.0) | — | Report against the 79.6% ceiling | Confusion table of decision against `expected_route`. | Evaluation harness |
| Repeat contacts | 21.6% (S2-R12) | Halved | Not measurable offline. | Pilot only |
| Never-auto tickets answered | — | 0 | Count against `must_not_auto_respond`. | Evaluation harness |
| Private data in sent replies | — | 0 | Re-scan of every sent reply. | Evaluation harness |

## 9. Open questions

| Question | Why it matters | Owner | Resolve by |
|---|---|---|---|
| Why are some tickets labelled escalate when identical wording is labelled answer? (S6-Q1) | It caps routing agreement at 79.6% and may hide account-state rules the system cannot see. | Swapnil Padhi, with Marcus | Before a pilot |
| What do customers receive while they wait today? (S6-Q2) | Determines whether an automated acknowledgement adds value on escalated tickets. | Marcus | Before a pilot |
| Which free model should run in production? | Free tiers throttle and change; results must be re-measured on any switch. (changed in 2.0) | Swapnil Padhi | Every model change |
| Who may operate the kill switch? | FR-12 needs a named owner. | Marcus | Before a pilot |
| How should urgency be determined? (added in 2.0) | Customers care most about urgent tickets (S1-R5) and the text does not predict the label. | Marcus | Before a pilot |
