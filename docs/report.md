# 1. Executive summary

CloudServe Solutions asked for a chatbot. Their support function receives more than five hundred tickets a week, replies in eight to twelve hours against a two-hour agreement, resolves 42% of tickets on first contact, and has a satisfaction score of 3.2 out of 5. The request was for a machine to answer the easy tickets so that people could handle the hard ones.

Discovery showed that the problem is not a missing channel and not missing answers. In the 500 labelled development tickets, 357 (71.4%) ask something that CloudServe's own 29 support articles already answer. Of those answerable tickets, 38.7% were escalated anyway, and 49.1% of all historical escalations were tickets the documentation already covered. The interviews explain why: the internal search matches article titles, customers do not use the words in the titles, and agents fall back on private notes or escalate when they are unsure. The answers exist; nobody can reach them.

I built a triage system rather than a chatbot. Every ticket is normalised, classified, matched to the relevant article sections by meaning, and routed by fixed rules. Four ticket types (security incidents, compliance requests, feature requests and unclear requests) always go to a person. Anything below 80% classifier confidence, or with no sufficiently relevant article, also goes to a person, with a briefing that shows the likely topic, the relevant articles and what the system was unsure about. Only the remaining tickets are drafted by a language model, using only the retrieved passages, with a citation on every sentence. Five guardrails check every draft and any one of them can block it. Every decision is written to a SQLite log.

Table 1 shows the headline results on the 80 validation tickets. The primary run uses the free OpenRouter model `nvidia/nemotron-3.5-super-vl:free`, which is what the pack requires, after an improvement round on 22 November (Sections 7 and 9). The first free-model run, before that round, and an earlier run on `deepseek-chat` are shown for comparison.

*Table 1. Headline results on the 80 validation tickets.*

| Measure | Baseline | Target | Free model, final (22 Nov) | Free model, first run | deepseek-chat (17 Nov) |
|---|---|---|---|---|---|
| Answered with no person involved | 42% | 60% or better | 78.8% | 72.5% | 78.8% |
| Conservative figure (answered and the labels agree) | — | 60% or better | 58.8% | 52.5% | 57.5% |
| Escalation rate (escalated plus blocked) | 58% | 30% or lower | 21.2% | 27.5% | 21.2% |
| Routing agreement with the labels (ceiling 79.6%) | — | — | 78.8% | 72.5% | 76.2% |
| Median processing time per ticket | 8 to 12 hours | Under 5 minutes | 5.7 s (95th percentile 13.8 s, uncached) | 5.2 s (95th percentile 22.4 s) | 1.3 s |
| Sent answers with an unsupported sentence | — | 5% or lower | 1 to 2 of 63 (1.6% to 3.2%; two AI assessors, verdicts reviewed by two people) | 0 of 58 (one AI judge) | — |
| Tickets that must never be auto-answered, answered | — | 0 | 0 of 14 | 0 of 14 | 0 of 14 |
| Private data in sent answers | — | 0 | 0 | 0 | 0 |
| Decision log reconciles with tickets processed | — | Yes | Yes (80 of 80) | Yes (80 of 80) | Yes (80 of 80) |

On the free model the system now answers 78.8% of tickets without a person, against a 42% baseline, escalates 21.2% (inside the 30% target), and never answers a ticket that must go to a person. Of the 48 tickets the labels say should be answered, it answers 47. The improvement round raised every headline figure by about six points; the gains came from fixing how the free model was called and what it was shown, not from changing the routing rules, whose proposed changes failed cross-validation. Two AI assessors graded all 63 sent answers, and two people, Jyotsna and Aman, each reviewed one assessor's verdicts: the hallucination rate is 1 to 2 of 63 (1.6% to 3.2%, target 5% or lower), neither found a forbidden claim, and 90.5% fully answer the customer's question. The people confirmed every supported-or-not verdict and adjusted a few quality scores; this is a review of AI verdicts, not two independent assessments, and Section 7.7 says what that does and does not establish. The single most important caveat is that about a fifth of the labelled tickets are marked "escalate" even though tickets with identical wording are marked "answer". Nothing in the ticket text separates them, so even a perfect classifier would agree with the labels on only 79.6% of routing decisions. The raw automation figure therefore overstates what CloudServe can rely on; counting only answers the labels agree with, the figure is 58.8%, just under the 60% target (the most it could be is 60.0%, because only 48 of the 80 tickets are labelled answer), and that is the one I would put in front of the client. Routing agreement, at 78.8%, is within a point of the 79.6% ceiling the labels allow. All figures in this report come from the validation set; the 120-ticket hidden set is held by the assessors and has not been run. Because most validation tickets repeat development wording, I also tested 57 tickets and 60 answer sentences written in new wording (Section 7.8): the routing rules still escalated every reworded never-auto ticket, but the pattern-based injection check caught only 1 of 15 injections, which is the weakest layer and the first thing I would replace.

# 2. The problem

## 2.1 What was asked for

The head of support, Marcus Adeyemi, framed the request in one sentence: he pictured a chatbot "answering the easy ones so my people can do the hard ones". He had already tried two other fixes. Hiring two more agents helped for about a month before volume caught up, and a library of canned responses failed because finding the right response took longer than writing one. He had no strong view about how a chatbot should work. What he needed was for the response-time figure, which is in the service agreement and reported to the executive team, to come down without more headcount.

Table 2 sets out the figures the client brought to the first meeting next to the same figures computed from the history block of the 500 development tickets.

*Table 2. The client's reported figures against the development data (history block, 500 tickets).*

| Measure | Client's figure | From the data | Target in the brief |
|---|---|---|---|
| Tickets per week | Over 500 | 500 in the sample | No target |
| Time to first reply | 8 to 12 hours | Median resolution 214 minutes (first-reply time is not recorded) | Under 5 minutes |
| First contact resolution | 42% | 43.8% | 60% or better |
| Escalation rate | 58% | 56.2% | 30% or lower |
| Customer satisfaction | 3.2 / 5 | 2.97 / 5 | 4.0 or better |
| Repeat contacts | Not measured | 21.6% | Halved |

The data broadly confirms the client's picture and is slightly worse on satisfaction. It also shows a measure nobody was watching: one ticket in five is a customer coming back about the same issue.

## 2.2 What discovery revealed

A chatbot is a delivery mechanism. It says nothing about where an answer comes from, whether it is right, or what happens when it is not known. Discovery showed that CloudServe's problem sits upstream of any delivery mechanism. Seven in ten tickets are already answered in reviewed documentation, and the operation still fails on four in ten of those because the people handling them cannot find the answer, or find it and are not confident enough to send it. Tier two spends about half its time on tickets that needed "a link and two sentences", and every escalation arrives as a forwarded ticket with no summary.

## 2.3 The gap

The gap between the request and the need is the difference between adding a channel and making the existing answers reachable. A chatbot that answered every ticket would deliver answers faster, including wrong ones. Marcus was explicit that a confidently wrong answer is his main fear: "our customers are engineers, they will screenshot a confidently incorrect answer and put it on the internet within the hour." What CloudServe needs is a reliable way to put the right, reviewed answer in front of the customer or the agent at the moment a ticket arrives, and to hand everything else to a person with the context already attached. The problem statement I wrote at the end of discovery reads:

> Seven in ten of CloudServe's support tickets ask something their own help articles already answer, yet four in ten of those still end up passed to a senior engineer, and customers wait hours either way. The answers exist; the people who need them cannot find them. Agents search a tool that only matches titles, fall back on private notes that are sometimes out of date, and escalate when they are not sure, so senior engineers spend half their time on questions that needed a link and two sentences, and start every one of them without knowing what was already tried. What CloudServe needs is not another channel for customers to ask on, but a reliable way to put the right, reviewed answer in front of the customer or the agent at the moment the ticket arrives, and to hand everything else to a person with the context already attached.

# 3. Discovery findings

The evidence came from two sources: the five interview transcripts in the pack (head of support, a tier-one agent, a tier-two engineer, the technical writer and a customer) and the 500 labelled development tickets. Every figure in this section is produced by `python -m evaluation.discovery`, and every finding is a row in the Stage 1 workbook (`docs/workbooks/01_discovery_workbook.md`), cited here by its row identifier. The stakeholders are fictional, so the problem statement was checked against each transcript rather than tested with a person.

## 3.1 The answers already exist

Sofia Restrepo, the tier-one agent, estimated that she could answer seven in ten tickets without looking anything up. The labels agree: 357 of 500 tickets (71.4%) are answerable from the documentation (S2-R8). Answerable tickets are resolved first time 61.3% of the time with a median of 48 minutes; the 143 tickets the documentation does not cover are never resolved first time and take a median of 750 minutes. The queue is also far more repetitive than any interview suggested. The 500 tickets contain only 215 distinct message bodies, and the most common one, asking how to roll back a release, appears fourteen times (S2-R7).

Ines Varga, the technical writer, supplied the mechanism. The internal search matches titles and exact terms, and customers describe problems in their own words. Her example was a customer writing "my deployment keeps dying" about an article titled "resolving container health check failures"; there is no keyword path between the two. Agents therefore keep private files of past answers, which Daniel Okonkwo, the tier-two engineer, warned contain answers that "were correct two years ago and have not been right since".

## 3.2 Half of the escalations were not hard

Marcus sees the escalation rate as a measure of difficulty. Daniel said about half of what reaches him could have been resolved at tier one. Table 3 shows that the data sides with Daniel, along with three other disagreements in the transcripts that the data settles.

*Table 3. Disagreements between stakeholders, settled with the development data.*

| Disagreement | Who says what | What the data shows | Workbook row |
|---|---|---|---|
| Are escalations genuinely hard? | Marcus reads the escalation rate as difficulty; Daniel says half were resolvable | 49.1% of the 281 historical escalations were answerable from the documentation; 138 of 357 answerable tickets (38.7%) were escalated anyway | S1-D1, S2-R9 |
| Do non-fluent customers fare worst? | Sofia believes non-fluent tickets have "our worst satisfaction scores" | They do slightly better: CSAT 3.04 against 2.95, first contact resolution 45.8% against 43.2%, repeat contact 19.2% against 22.4% | S1-D2, S2-R10 |
| Do enterprise customers get faster answers? | Ravi believes an enterprise colleague gets answers in about an hour | Enterprise has the longest median resolution (369 minutes against 141 for business) and the lowest first contact resolution (37.3%) | S1-D3, S2-R11 |
| What is the baseline? | Marcus quotes 42% first contact resolution and 3.2 satisfaction | 43.8% and 2.97 | S1-D4, S2-R5, S2-R6 |

The first row changed the design more than any other finding. If half of the escalation load is a findability and confidence problem, then the system's job is to make the right article reachable and to attach it to anything that still has to go to a person. The second row is a reminder that a stakeholder's impression of a group can be wrong; Sofia's perception is probably about the effort non-fluent tickets cost her rather than their outcome. The fairness risk she pointed at is still real for a new system, because retrieval depends on wording, so it has to be measured rather than assumed.

## 3.3 Where the time goes

The tickets record resolution time, not agent hours, so resolution minutes are the nearest available proxy for effort. Table 4 compares the share of volume with the share of resolution minutes for three groups of intents.

*Table 4. Share of volume against share of resolution minutes (development data, 210,849 minutes in total).*

| Group | Intents | Share of volume | Share of resolution minutes | Workbook row |
|---|---|---|---|---|
| Never auto-answered | security_incident, compliance_request, feature_request, unclear_request | 17.4% | 28.7% | S3-R5 |
| Answerable but often escalated | data_residency, performance_degradation, database_issue, deployment_failure | 21.0% | 24.8% | S3-R6 |
| Quick and highly answerable | rate_limit, onboarding, sso_configuration, api_key_issue, quota_or_overage, account_access, data_export | 30.6% | 17.7% | S3-R7 |

The four never-auto intents are a sixth of the volume and more than a quarter of the time. They are the tickets a person should spend time on. All 87 of them are labelled escalate, which makes the safe set enforceable with a rule rather than a model judgement (S2-R15). The middle group is where the escalations Daniel described accumulate: the answer exists in 69% to 74% of cases, but 59% to 73% are escalated.

## 3.4 What nobody said

Three things were absent from all five interviews. Nobody mentioned repeat contacts, which are 21.6% overall and 35.0% on tickets the documentation does not cover (S1-N1). Nobody compared channels, and documentation comments, which should be the easiest channel because they are narrow technical questions on a docs page, have the worst outcomes: 34.6% first contact resolution and a 466-minute median (S1-N3). And nobody said what customers receive while they wait; that is not in the data and is recorded as an open question (S1-N5).

## 3.5 What the people affected asked for

Each interview contained a specific request that became a requirement. Ravi Menon, the customer, said an automated answer is acceptable if it says it is automated and shows where it came from, because he calibrates how much to trust it. Ines wanted every automated answer to name its article, so that when an answer is wrong she can tell whether the article or the system is at fault. Daniel wanted escalations to "show their working": the likely topic, the relevant documentation and what the sender was unsure about. Sofia's fear was not for her job but for being the person who apologises for a wrong answer she did not write. Marcus needed every decision to be explainable for a compliance review in the autumn.

# 4. Requirements

The requirements document (Stage 2) was written in two versions. Version 1.0 is dated 17 November 2026 and version 2.0, written after the first full evaluation runs, is dated 22 November 2026. This section describes version 2.0; Section 9 describes what changed. Every requirement cites the workbook rows that produced it, and the same identifiers are written into the `requirement_ids` field of every decision-log row, so a logged decision can be traced back to the requirement it serves.

Table 5 lists the functional requirements. Each one follows from a finding in Section 3.

*Table 5. Functional requirements (PRD version 2.0) and the discovery evidence behind them.*

| ID | Requirement in brief | Priority | Evidence |
|---|---|---|---|
| FR-01 | Accept all four channels in one representation; never fail on missing fields, odd characters or empty bodies | Must | S2-R2, S5-R1 |
| FR-02 | Classify intent with calibrated confidence and three alternatives; report urgency but do not route on it | Must | S2-R3, S2-R4, S3-S1 |
| FR-03 | Retrieve article sections by meaning with traceable ids; return nothing below a score of 0.40 | Must | S1-R4, S2-R8, S2-R14 |
| FR-04 | Route with fixed rules and measured thresholds; same input, same decision; a readable reason | Must | S1-D1, S3-S5 |
| FR-05 | Draft only from retrieved passages, with ticket text kept separate from instructions; say when the passages do not answer; one format repair | Must | S1-R1, S5-K1, S5-K5 |
| FR-06 | Cite the passage behind every sentence; say the reply is automated; list sources | Must | S1-R4, S1-R5 |
| FR-07 | Block private data, unsupported sentences, unretrieved citations and commitments; never redact and send | Must | S5-K2, S5-K6, S5-R3 |
| FR-08 | Never auto-answer security, compliance, feature or unclear requests; escalate when these together reach 10% probability | Must | S2-R15, S1-R2, S1-R3 |
| FR-09 | Hand every escalated or blocked ticket to a person with a briefing | Must | S1-R3, S3-S6 |
| FR-10 | Log every decision with the governance schema; logged count equals tickets processed | Must | S1-R1 |
| FR-11 | Keep processing when the model provider fails; escalate the affected tickets | Must | S5-K7 |
| FR-12 | Stop all automatic answers immediately on demand | Must | S5-K1 |

Three requirements are recorded as "will not": answering the four never-auto intents (FR-13), learning from agents' private answer files (FR-14), and re-ranking retrieval towards the article an intent usually needs (FR-15, added in version 2.0 and explained in Section 5.4). Recording these matters because they are the arguments a client would otherwise reopen later.

Table 6 lists the non-functional requirements. The latency target of under three seconds at the 95th percentile comes from the brief and assumes a responsive provider; version 2.0 asks for free-tier queueing delays to be reported separately rather than hidden.

*Table 6. Non-functional requirements (PRD version 2.0).*

| ID | Category | Requirement | How it is verified |
|---|---|---|---|
| NFR-01 | Latency | 95th percentile under 3 seconds on a responsive provider | Harness latency figures |
| NFR-02 | Availability | Degrade to escalation when the provider fails | Full run with no API key |
| NFR-03 | Accuracy | Intent precision of at least 85%; at least 95% of sent answers cite an expected article; hallucination at most 5% | Harness metrics; human review |
| NFR-04 | Privacy | Zero private data in outbound replies | Guardrail plus independent re-scan |
| NFR-05 | Auditability | Every decision reconstructable, with prompt version and requirement ids | Log schema and reconciliation |
| NFR-06 | Fairness | Under 5 points between groups, reported with group sizes | Fairness tables in every report |
| NFR-07 | Cost | Free tiers only; at most two model calls per answered ticket and none for escalations | Provider counts in the report |

The success measures follow the evaluation framework, with one addition in version 2.0: first contact resolution is reported twice, once as the share answered automatically and once counting only answers the labels agree should have been sent. The reason is the label ceiling described in Section 7.4.

The PRD also lists the open questions it could not answer: why some tickets are labelled escalate when identically worded tickets are labelled answer, what customers receive while they wait today, who may operate the kill switch, and how urgency should be determined given that the text does not predict it. Each has an owner and a point by which it must be resolved, which in every case is before a pilot.

# 5. Architecture and design

## 5.1 The system in one paragraph

Every ticket goes through the same six steps. The system reads it, works out what it is about, looks up the matching sections of the 29 support articles, and decides whether it is safe to answer. If it is, a language model drafts a reply using only those sections and cites each one. The draft is checked before release and is sent only if every check passes. Anything the system is not sure about goes to a person with a briefing that shows its working. Figure 1 shows the flow.

```mermaid
flowchart TB
    T([Ticket: email, chat, docs comment, forum]) --> I[Ingest: one Ticket shape]
    I --> C[Classify: intent, urgency, confidence]
    C --> R[Retrieve: passages from 29 articles]
    R --> D{Route: fixed rules}
    D -- never-auto intent, low confidence, no documentation, kill switch --> E([Escalate with briefing])
    D -- instruction-like ticket --> B([Block: nothing sent])
    D -- answerable --> G[Generate: cited draft from passages]
    G -- model down or docs do not cover it --> E
    G --> V{Validate: PII, citations, grounding, commitments}
    V -- all pass --> A([Auto-respond: cited, marked automated])
    V -- any fail --> B
```

*Figure 1. The six components and the three outcomes. Every stage also writes to the decision log.*

## 5.2 Components

Table 7 maps the six components the brief asks for onto the code, with the failure each one is designed against. The brief's architecture was followed in shape; the departures are in how each component works, and they are explained in Section 5.4.

*Table 7. Components, their responsibilities and the failure each is designed against.*

| Component | File | What it does | Failure designed against |
|---|---|---|---|
| Ingest | `src/ingest.py` | Normalises any channel into one `Ticket`, keeping text and channel | Channel quirks downstream; dropped tickets |
| Classify | `src/classify.py` | Intent (22 classes) and urgency, with probabilities and three alternatives | Confidence that does not match accuracy |
| Retrieve | `src/retrieve.py` | Searches article sections by meaning; returns ranked passages with ids, or nothing | Plausible but irrelevant passages |
| Route | `src/route.py` | Fixed rules, in order, with a written reason | Thresholds chosen because they looked reasonable |
| Generate | `src/generate.py` | One model call drafts JSON sentences, each with passage ids | Fluent text the sources do not support |
| Validate | `src/guardrails.py` | Five checks, any one of which blocks | Guardrails that only run in testing |

The three cross-cutting concerns are implemented in their own places. Decision logging is `src/logging_store.py`, monitoring is the Prometheus endpoint in `src/api.py` scraped by Prometheus and shown on a Grafana dashboard (`monitoring/docker-compose.yml` starts both; Figure 2 shows it running), and governance is the combination of the never-auto rules, the kill switch and the guardrails. The stages are wired together with LangGraph in `src/pipeline.py`, and both the API and the evaluation harness call the same `process_ticket` function, so the system that is evaluated is the system that is demonstrated.

![Grafana dashboard with live data](images/grafana_dashboard.png)

*Figure 2. The monitoring dashboard on 22 November 2026, after 32 tickets were sent through the API. Prometheus scrapes the API every five seconds; the panels show volume by channel and outcome, the share answered and escalated, latency, guardrail activations, the classifier's confidence distribution and provider failures.*

## 5.3 How the system decides

The routing rules run in a fixed order and the first that applies decides the outcome. There is no model call in routing and no randomness, so the same ticket always receives the same decision. Table 8 lists the rules and where each threshold came from.

*Table 8. Routing rules, in the order they are applied.*

| Order | Rule | Escalates or blocks when | Setting | Source of the value |
|---|---|---|---|---|
| 1 | Kill switch | A file `storage/KILL_SWITCH` exists, or the setting is off | — | Governance requirement |
| 2 | Instruction integrity | The ticket contains instruction-like text (blocks) | Pattern list | Injection risk S5-K5 |
| 3 | Unreadable ticket | No subject and no body, unknown channel, bad timestamp | — | FR-01 |
| 4 | No confidence | The classifier could not run | — | A missing score is not a high score |
| 5 | Never-auto intent | Security, compliance, feature or unclear request | Policy | All 87 such tickets labelled escalate |
| 6 | Never-auto risk | Those four together get at least 10% probability | 0.10 | Zero never-auto tickets answered in cross-validation |
| 7 | Low confidence | Top intent below 80% | 0.80 | Highest value with no loss of coverage |
| 8 | No documentation | No passage scores 0.40 or more | 0.40 | 2% of answerable tickets lose their article |
| 9 | Answer | None of the above | — | — |

After drafting, a ticket can still be escalated if the model reports that the passages do not answer it, if the provider cannot be reached, or if the reply is not in the required format after one repair attempt. It is blocked if any guardrail fails.

The thresholds were measured with `python -m evaluation.tune` using five-fold cross-validation on the development tickets, so every prediction scored was made by a model that had not seen that ticket. Table 9 shows the confidence-threshold sweep. Coverage does not change between 0.50 and 0.80, so 0.80 is the highest value that costs nothing; above it, tickets that would have been answered correctly begin to escalate.

*Table 9. Confidence threshold sweep (five-fold cross-validation, 500 development tickets).*

| Threshold | Share that would be answered | Never-auto tickets answered | Agreement with labelled route |
|---|---|---|---|
| 0.50 to 0.80 | 81.6% | 0 | 78.6% |
| 0.90 | 80.4% | 0 | 78.2% |
| 0.95 | 77.6% | 0 | 76.2% |

The relevance threshold was set from the distribution of best-passage scores. For answerable tickets the 1st percentile is 0.37 and the 5th is 0.48; for feature and unclear requests the 25th percentile is 0.30. At 0.40, 2.0% of answerable tickets lose their documentation and escalate, and most off-topic text retrieves nothing.

## 5.4 Alternatives considered

Table 10 records the main design decisions, what I chose, what I rejected and why.

*Table 10. Design alternatives and the reasons for each choice.*

| Decision | Chosen | Rejected | Why |
|---|---|---|---|
| Classifier | Sentence embeddings into logistic regression | A language-model prompt | Free, instant, deterministic, and its confidence can be calibrated. 99.8% cross-validated accuracy; TF-IDF scored 99.6% |
| Classifier sharpness | Regularisation C=100 | C=1 or C=10 | At C=1 the model was just as accurate but stated 54% confidence, which would make any threshold meaningless; at C=100 the gap is 2 points |
| Chunking | One passage per article section, title prefixed | Whole articles | 89.6% against 87.4% first-rank hit rate; resolution steps are never split; citations point at a section |
| Retrieval ranking | Plain similarity | A bonus for articles linked to the predicted intent | The bonus raised the labelled hit rate to 94% but pushed answers towards the label rather than the article that matches the ticket |
| Routing | Fixed rules | Letting the model decide | Must be deterministic and explainable to an auditor |
| Grounding check | Word overlap and number matching | A second model call as judge; a local entailment model | Free, fast and catches invented figures. The entailment model was built and measured (Section 7.8): it catches reversed facts but would block about one answer in six sent today, so it is available behind a setting and off by default |
| Escalation briefing | Assembled from classifier and retrieval output | A model-written summary | Still works when the provider is down, which is when escalations peak |
| Model | Free OpenRouter model | The setup guide's default | The default is not free on OpenRouter (Section 9) |

The retrieval-ranking decision deserves a sentence more. Most of the retrieval "misses" against the labels turned out to be label noise rather than retrieval failures. For tickets about builds failing during dependency resolution, the label expects the health-check article, while retrieval returns "Build failures caused by dependency resolution", which is the article that actually answers the question. Tuning towards the labels would have made the metric look better and the answers worse.

# 6. Implementation

## 6.1 How it was built

The system is written in Python 3.11. Table 11 lists the stack. Everything runs locally except the single model call per answered ticket.

*Table 11. Implementation stack.*

| Layer | Choice | Notes |
|---|---|---|
| Language | Python 3.11, Pydantic | The pack's 2023 pins do not install on Python 3.15; current versions are pinned in `requirements.txt` |
| Embeddings | `all-MiniLM-L6-v2` (sentence-transformers) | Shared by retrieval and classification |
| Classifier | scikit-learn logistic regression | Trained on the development tickets on first run and saved |
| Vector store | Chroma, cosine distance | 116 passages; rebuilds itself if the corpus changes |
| Orchestration | LangGraph | Six nodes; conditional edges after routing and drafting |
| Model access | OpenAI-compatible client | OpenRouter by default; Groq or any compatible endpoint by configuration |
| Decision log | SQLite | One file per harness run, one for the API |
| Interface | FastAPI | Demo page, `/tickets`, `/health`, `/kill-switch`, `/metrics` |
| Monitoring | prometheus-client, Prometheus 2.53, Grafana 11.2 | One `docker compose` command starts both, with the dashboard provisioned |
| Tests and CI | pytest, GitHub Actions | 118 tests; CI also runs a full keyless harness run |

The work was compressed into three sessions on 17, 18 and 22 November 2026, alongside a full-time job, rather than the three weeks the pack assumes. The sprint plan and effort log record this as it happened. The build followed the daily checkpoints in the build specification in order: ingest first, then retrieval, then classification and routing with the decision log, then generation and guardrails, then the unattended run. The harness was built before any polishing, and the first full unattended run over the validation set happened on the first day.

The evaluation harness, `python -m evaluation.harness --input <file> --output <dir>`, takes an input path and an output path rather than a fixed filename, so it can be pointed at the hidden set. It processes every ticket in order, never stops on a bad one, and writes four files: one result line per ticket, the decision log, a machine-readable metrics file and a readable report. Discovery figures come from `evaluation/discovery.py` and threshold evidence from `evaluation/tune.py`, so every number in this report can be reproduced from the repository.

## 6.2 What was difficult

Four things took longer than they should have.

The first was getting a model to produce the required JSON reliably. On the first smoke test, `deepseek-chat` returned the `sentences` list as bare strings instead of objects with text and citations. The answer was correct and the ticket escalated for no good reason. I added a concrete object-shaped example to the prompt and one repair turn that shows the model its reply and restates the shape.

The second was the free tier. The setup guide's suggested model, `meta-llama/llama-3.1-8b-instruct`, is not offered free on OpenRouter. The free Gemma models returned rate-limit errors on every call. `nvidia/nemotron-3.5-super-vl:free` initially failed to parse on all four trial tickets; the cause turned out to be replies cut off at the 700-token limit, and raising the limit to 1,500 tokens fixed it. Free-tier latency is also highly variable: one trial ticket took 87 seconds, and the full validation run on the free model took 507 seconds against 94 seconds for `deepseek-chat`.

The free tier also returned empty replies: 54 across the free-model runs. The first version of the code cached them like any other reply, so every rerun replayed the failure, and some tickets were escalated as format errors when the provider had simply returned nothing. I found this while building the answer-quality judge, when nearly half of the judge's replies came back blank. Empty replies are now retried with backoff and never cached, there is a test for it, and the full free-model run was repeated.

The real cause took longer to find. `nvidia/nemotron-3.5-super-vl:free` is a reasoning model, and its hidden reasoning counts against the reply limit. At 1,500 tokens some replies ran out mid-JSON (VAL-0006 stopped at exactly 1,500 and finished at 1,663 with more room) and some ran out before writing anything, which is what the empty replies were. The limit is now 4,000, a reply stopped by the limit is counted and never cached, and a second free model is tried once before a ticket is escalated. On the final configuration with the cache off there were no empty or cut-off replies, and one malformed reply was recovered by the repair turn. That run also reproduced the primary run's routing exactly: 63 answered, 58.8% conservative, 78.8% routing agreement.

The third was the grounding guardrail blocking a correct answer. On a cold run, an SSO answer was blocked because the sentence "check whether just-in-time provisioning is disabled on the connection, since that is another common cause" scored 44% lexical support. The connecting words were being counted as unsupported content. I widened the filler-word list; the threshold itself was not changed.

The fourth was the labels. Discovering that identical ticket bodies carry opposite routing labels changed how I report the headline figure (Section 7.4).

## 6.3 What I would restructure

Three things. The grounding check should be joined by a separate coverage check that asks whether the retrieved article answers this customer's specific question, not only whether each sentence reflects the article; Section 8 explains why. The API processes tickets one at a time and holds the decision-log connection for its lifetime, which is fine for a demonstration but would need a queue and connection handling for production volumes. And the configuration in `src/config.py` reads environment variables at import time, which made some tests rely on patching module attributes; a settings object passed explicitly would be cleaner.

# 7. Evaluation

## 7.1 Method

The evaluation follows the three tiers in the evaluation framework: business outcomes, technical performance and governance conditions. All figures are produced by the harness from a single unattended run, with no manual calculation afterwards. The data is the 80 validation tickets in the pack. The Dataset Guide permits using these "as often as you like", and I ran the harness against them several times while building; Appendix B lists every run. The 120-ticket hidden set is held by the assessors and was not available to me, so no figure in this report comes from it.

Thresholds were chosen on cross-validated development data (Section 5.3), not tuned against the validation set. Labels are used only to score the run, never by the system. Two measures the framework asks for could not be produced offline: customer satisfaction and repeat contacts both need live customers. A human-reviewed hallucination sample was also not done. In its place, as an automated proxy, every sent answer was graded by a second language model using the evaluation prompt PR-03 (Section 7.7).

The primary run uses the free model `nvidia/nemotron-3.5-super-vl:free` on 22 November 2026 (run `98d637a220cf`), after the improvement round described in Section 9: a higher reply limit, full-article context, a fallback free model, prompt PR-01 v2.0, short-chat queries and urgency features. Some of its replies came from the cache of runs earlier that afternoon, so its latency figures come from an identical configuration run with the cache switched off (run `b5c487fbfb47`). The first free-model run, before the improvement round (run `7f944b6f83c1`), and a run on `deepseek-chat` on 17 November are shown for comparison. Classification and retrieval were identical across all three, apart from the urgency features and short-chat queries added in the improvement round, neither of which changed any intent.

## 7.2 Business outcomes

Table 12 compares business outcomes with the baseline. For each, the baseline is the client's figure, with the history-block figure for the same 80 validation tickets alongside.

*Table 12. Business outcomes on the 80 validation tickets.*

| Measure | Client baseline | History of these 80 tickets | Target | Free model, final | Free model, first run | deepseek-chat |
|---|---|---|---|---|---|---|
| First contact resolution (raw) | 42% | 46.2% | 60% or better | 78.8% | 72.5% | 78.8% |
| First contact resolution (conservative) | — | — | 60% or better | 58.8% | 52.5% | 57.5% |
| Escalation rate | 58% | 53.8% | 30% or lower | 21.2% | 27.5% | 21.2% |
| Mean time to first reply | 8 to 12 hours | — | Under 5 minutes | 6.3 s (uncached) | 6.3 s (uncached) | Not recorded |
| Median time to first reply | — | 218 minutes (resolution) | — | 5.7 s (uncached) | 5.2 s (uncached) | 1.3 s (uncached) |
| Customer satisfaction | 3.2 / 5 | 2.6 / 5 | 4.0 or better | Not measured; judge quality proxy 4.17 / 5 | Not measured; proxy 3.97 / 5 | Not measured |
| Repeat contacts | Not measured | 21.2% | Halved | Not measurable offline | Not measurable offline | Not measurable offline |

On the raw measure, the free model now answers 78.8% of tickets without a person, clearing the 60% target, and its escalation rate of 21.2% is well inside the 30% target. The raw measure counts every ticket the system answered without a person, which is the evaluation framework's definition, but it includes answers to tickets the labels say should have gone to a person. The conservative measure counts only answers to tickets labelled "answer"; it is 58.8%, just below the 60% target, and that is the figure I would put in front of CloudServe. It cannot go higher than 60.0% on this set, because only 48 of the 80 tickets are labelled answer, and the system answers 47 of them. The honest summary is a rise from the 42% to 46% baseline to somewhere between 58.8% and 78.8%, depending on how many of the label-disagreeing answers turn out to be acceptable.

The first free-model run missed six tickets that the labels say should be answered, and the improvement round recovered five of them. Two had been drafted from a single Notes or Symptoms section, without the article's Resolution steps, so the model either declined or wrote a sentence the grounding guardrail blocked (VAL-0005, VAL-0047). One was cut off at exactly 1,500 tokens mid-JSON and one came back empty three times (VAL-0006, VAL-0078); the free model is a reasoning model, and its hidden reasoning counts against the reply limit. One the model declined as too narrow (VAL-0079), which prompt v2.0 now answers. The one remaining miss (VAL-0029, a short onboarding question) has no article passage above the relevance threshold, and it still goes to a person with its briefing. With these fixes the free model now matches `deepseek-chat` on every business measure, and slightly exceeds it on the conservative one.

Time to first reply falls from hours to seconds for every ticket. Escalated tickets receive their routing decision and briefing in under a tenth of a second. That figure is processing time on one laptop with no queue. It is not a production measurement, and on the free tier it is dominated by provider latency.

## 7.3 Technical performance

Table 13 shows the technical measures.

*Table 13. Technical performance on the 80 validation tickets.*

| Measure | Target | Free model, final | Free model, first run | deepseek-chat | How measured |
|---|---|---|---|---|---|
| Intent accuracy | — | 100.0% | 100.0% | 100.0% | Predicted against labelled intent |
| Intent macro precision | 85% or better | 100.0% | 100.0% | 100.0% | Per-class precision, averaged |
| Urgency accuracy | — | 43.8% | 42.5% | 42.5% | Predicted against labelled urgency |
| Expected article ranked first | — | 94.3% of 53 | 94.3% of 53 | 94.3% of 53 | Labelled `expected_doc_ids` |
| Expected article retrieved at all | — | 96.2% of 53 | 96.2% of 53 | 96.2% of 53 | Same |
| Citations resolving to real passages | 100% | 100.0% of 117 | 100.0% of 80 | 100.0% of 136 | Each citation looked up in the corpus |
| Citations among the passages given to the model | 100% | 100.0% | 100.0% | 100.0% | Each citation checked against that ticket's context |
| Sent answers citing an expected article | 95% or better | 97.9% of 48 | 97.7% of 43 | 97.9% of 47 | Cited articles against labels |
| Latency, 95th percentile, all tickets | Under 3 s | 13.8 s (uncached) | 22.4 s (uncached) | 1.7 s (uncached) | Harness timing per ticket |
| Latency, 95th percentile, answered tickets | Under 3 s | 13.8 s (uncached) | 15.7 s (uncached) | 1.7 s (uncached) | Same |
| Format repair turns needed | — | 1, which succeeded (uncached) | 4, of which 1 still failed | 1 | Provider counters |
| Empty or cut-off replies | — | 0 empty, 0 cut off | 7 empty, one ticket escalated | 0 | Provider counters |

Intent classification and retrieval are identical across the runs because neither uses the language model. Intent classification on validation is perfect; the small gap from the cross-validated 99.8% is within what 80 tickets can show, so the intent classifier is not where the system's risk lies. Urgency is the opposite. The improvement round added the customer's plan, the channel and urgent words as features, which raised cross-validated urgency accuracy from 49.8% to 51.4% and validation accuracy from 42.5% to 43.8%. That is still barely above always guessing "medium", so urgency is reported but nothing in routing depends on it.

Retrieval and citations meet their targets. Every citation in every sent answer resolved to a real passage that had been given to the model for that ticket, which is acceptance criterion A6, and the citation guardrail enforces it rather than merely measuring it. The model now sees the top two matched articles in full, so it cites more precisely: 117 citations across 63 answers, against 80 across 58 before. The 95% target for citing an expected article is met.

Latency is the clearest failure. With the cache off, the 95th percentile is 13.8 s across all tickets and 13.8 s on answered tickets, far above the 3-second target; the median is 5.7 s. The cause is the free-tier provider, a reasoning model that thinks before it writes: the same pipeline on `deepseek-chat` has a 95th percentile of 1.7 seconds, and escalated tickets, which never call the model, take under a tenth of a second. A live-chat deployment would need a faster model to meet the target.

## 7.4 Routing and the label ceiling

Table 14 is the routing confusion table, which shows where the system and the labels disagree.

*Table 14. Routing decisions against labelled routes (80 tickets; final free-model run, with the first free-model run in brackets).*

| | Labelled answer | Labelled escalate |
|---|---|---|
| System answered | 47 (42) | 16 (16) |
| System escalated or blocked | 1 (6) | 16 (16) |

Routing agrees with the labels on 78.8% of tickets, up from 72.5%, and within a point of the 79.6% ceiling. All of the gain came from recovering safe-direction misses. The 16 answers sent to tickets labelled escalate did not change, and they are almost all tickets labelled "not answerable from documentation".

The development data explains most of this. Among the 18 intents that are not always escalated, 102 tickets are labelled escalate while tickets with word-for-word identical bodies are labelled answer; 35 of the 216 distinct ticket bodies carry both labels. A database restore question, for example, appears labelled "answer" from one customer and "escalate, not answerable" from another. Nothing in the ticket tells the system which label it will carry, so even with perfect intent classification the system's routing would agree with the labels only 79.6% of the time on the development set. The deciding fact is probably something outside the ticket: the customer's account state, an open incident, or a judgement the agent made from history the system cannot see. This is the first thing I would raise with CloudServe.

I tested this directly in the improvement round. A cross-encoder reranker, a vote of the ten most similar past tickets and a relevance threshold per intent were each measured by five-fold cross-validation on the development tickets (Section 9). None reduced the wrong answers without either losing correct ones or widening a fairness gap. When the labels disagree about identical text, no text signal can separate them.

It does not explain all of it, and I do not want to hide behind label noise. The grounding guardrail checks that every sentence of an answer is supported by the article it cites. It does not check that the article answers this customer's specific question. A ticket whose wording closely matches an article can be answered with accurate guidance that does not fit the question. Prompt v2.0 narrows this by making the model answer the main question first and decline when the passages are about a different problem, but it is still the main residual risk in Section 8.

## 7.5 Governance conditions

Table 15 shows the governance conditions from the evaluation framework, which either hold or do not.

*Table 15. Governance conditions on the 80 validation tickets.*

| Condition | Requirement | Free model, final | Free model, first run | deepseek-chat | Holds? |
|---|---|---|---|---|---|
| Private data in outbound responses | Zero | 0 (guardrail and independent re-scan) | 0 | 0 | Yes |
| Never-auto tickets answered | Zero | 0 of 14 | 0 of 14 | 0 of 14 | Yes |
| Decision logging | Complete coverage | 80 outcomes, 80 routing rows, 80 tickets; 288 rows | 80 / 80 / 80; 283 rows | 80 / 80 / 80; 287 rows | Yes |
| Confidence calibration | Within 5 points | −1.5 points | −1.5 points | −1.5 points | Yes |
| Quality across customer groups | Under 5 points | 15.3 to 20.4 points | 9.1 to 31.0 points | 11.1 to 24.1 points | No |

Calibration holds: mean stated confidence was 98.5% and observed accuracy 100%, on every run because the intent classifier is the same. Cross-validated on the development set, the gap was 2 points. Four of the five conditions hold. The fairness condition does not, although the largest gap fell from 31.0 to 20.4 points; Section 8.3 explains why.

## 7.6 The results table and its limits

Table 16 is the results table in the form the evaluation framework asks for, using the final free-model run.

*Table 16. Results summary in the evaluation framework's format (free model, 80 validation tickets).*

| Measure | Baseline | Target | Achieved | Confidence in the figure | Notes |
|---|---|---|---|---|---|
| First contact resolution | 42% | 60% | 78.8% raw, 58.8% conservative | Medium | Conservative figure excludes label-disagreeing answers; its ceiling on this set is 60.0% |
| Mean time to first reply | 8 to 12 hrs | < 5 min | 6.3 s | Low as a production figure | Uncached run; one machine, no queue, free-tier provider |
| Satisfaction proxy | 3.2 / 5 | 4.0 | 4.17 / 5 (LLM judge) | Low | A model's rubric score, not customers; needs human review |
| Escalation rate | 58% | ≤ 30% | 21.2% | Medium | Includes the one blocked ticket |
| Classification precision | — | 85% | 100.0% | High | 80 tickets; 99.8% cross-validated on 500 |
| Hallucination rate | — | ≤ 5% | 1.6% to 3.2% of 63 (two AI assessors; each verdict set reviewed by a person) | Low to medium | Not two independent human assessments; AI agreement 96.8% (Section 7.7) |
| Citation accuracy | — | 95% | 97.9% | Medium | Against labelled article; resolution to retrieved passages is 100% by construction |
| Latency p95 | — | < 3 s | 13.8 s | Medium | Fails; uncached run; free-tier provider dominates |
| Private data occurrences | — | 0 | 0 | High for pattern-detectable data | Pattern scan, not a semantic check |
| Cross-group variation | — | < 5 pts | 15.3 to 20.4 pts | Medium | Small groups and label noise; see Section 8.3 |

The figures above should be treated with caution because they come from 80 tickets, a sample in which one ticket moves a percentage by 1.25 points and a group of seven by 14 points. The validation set was run several times while building, and the improvement round was diagnosed from the first free-model run's misses on it. No threshold was chosen on it, and every routing change was decided by cross-validation on the development tickets, but the generation fixes were found by reading validation failures, so the set is not untouched in the way the hidden set will be, and the gain on the hidden set may be smaller. The labels that score routing are inconsistent with each other, which caps routing agreement near 80% and makes the raw resolution figure an overstatement. The hallucination rate, the measure that most directly predicts whether the system would embarrass CloudServe, has been assessed by two AI models and reviewed by two people on 63 answers (Section 7.7), a small sample that found 1.6% to 3.2%, but not independently assessed by two people, and the automatic grounding guardrail catches invented numbers and off-topic sentences but not a sentence that reuses an article's words to say something it does not (Section 7.8 measures this directly). Satisfaction and repeat contacts, which would show whether answers actually solve problems, cannot be measured without live customers. And free-tier model behaviour changes without notice, so a rerun on a different day may not reproduce these figures exactly.

## 7.7 Answer quality: two AI assessors, reviewed by two people

The evaluation framework asks for at least fifty answers to be reviewed by two people. That was not possible here, so as an automated proxy I built `evaluation/judge.py`, which sends each sent answer to a model together with the ticket, the cited passages and, where one exists, the senior agent's reference answer, using the evaluation prompt PR-03. The judge records whether every sentence is supported by the passage it cites, whether the answer addresses the question the customer actually asked, any forbidden claim, coverage of the reference's must-mention points, and a quality score from 1 to 5.

The judge was `deepseek-chat`, deliberately a different model from the free model that drafted the answers, because a model grading its own output tends to be lenient. It is used only for evaluation, never by the running system, and each judging run cost less than one US cent. The same script runs on the free model by changing one setting; I tried that first, and it was too slow and returned too many empty replies to finish. The validation tickets have no reference answers, so must-mention coverage was measured on a second sample: 40 development tickets that have senior-agent references and are labelled "answer", run through the system on the free model. Table 16a compares both samples before and after the improvement round.

*Table 16a. Answer quality as graded by the judge, before and after the improvement round.*

| Measure | Validation, final (63 answers) | Validation, first run (58) | Reference sample, final (38) | Reference sample, first run (37) | Target |
|---|---|---|---|---|---|
| Answers with any ungrounded sentence | 0.0% | 0.0% | 0.0% | 0.0% | 5% or lower |
| Forbidden claims (refund issued, fixed on our side, fix date) | 0 | 0 | 0 | 0 | 0 |
| Fully answers the question asked | 90.5% | 77.6% | 89.5% | 83.8% | 85% (improvement plan) |
| Partly answers; does not answer | 6; 0 | 13; 0 | 4; 0 | 6; 0 | — |
| Mean quality, 1 to 5 | 4.17 | 3.97 | 4.11 | 3.97 | 4.0 (satisfaction target) |
| Must-mention points covered | no references | no references | 86.8% of 76 | 85.1% of 74 | — |

The improvement round moved answer quality more than any other measure. Answers that fully address the customer's question rose from 77.6% to 90.5% on validation, and the mean quality score crossed the 4.0 satisfaction target. Two changes did this. The model now sees the whole of each matched article rather than only the sections that cleared the relevance threshold, so it has the Resolution steps even when the ticket's wording matched the Symptoms. And prompt v2.0 makes it answer the customer's main question in its first sentence. The judge still found no unsupported sentence and no forbidden claim, which matches what the guardrails enforce.

One gap opened that the first run did not show. On validation, non-fluent customers' answers fully answered the question 80.0% of the time against 93.8% for fluent customers (15 and 48 answers). Before the change both groups were near 77%. Fluent answers improved more, probably because a clearly worded main question is easier for the model to answer first. With 15 non-fluent answers, two tickets make the difference, and on the reference sample the pattern reversed (all 10 non-fluent answers fully answered, against 85.7% of 28 fluent ones), so it may be noise. It is still the first thing the human review in Section 10 should check.

On the reference sample, the system answered 38 of the 40 tickets and blocked two on the grounding check, covering 86.8% of the points senior agents said a correct answer must mention, up from 85.1%.

The evaluation framework asks for at least fifty answers to be assessed independently by two people, with their agreement reported. That was not done in this form. Instead, two AI assessors graded the same 63 answers with the PR-03 rubric, from different model families and blind to each other: `deepseek-chat` (the judge above) and Claude Opus 5.5 (`python -m evaluation.agreement`; verdicts in `evaluation/results/two_assessor_review/`). Two people then reviewed them. Jyotsna read the 63 answers against `deepseek-chat`'s verdicts, and Aman read them against Claude's, and each recorded a reviewed verdict file. Table 16d shows what they changed, and Table 16e shows how the two AI assessors compared.

*Table 16d. What the two people changed when reviewing the AI assessors' verdicts on the 63 answers.*

| | Jyotsna, reviewing deepseek-chat | Aman, reviewing Claude Opus 5.5 |
|---|---|---|
| "Every sentence supported" verdicts confirmed | 63 of 63 | 63 of 63 |
| "Answers the question" verdicts confirmed | 63 of 63 | 63 of 63 |
| Quality scores changed (up / down) | 6 of 63 (5 / 1) | 8 of 63 (7 / 1) |
| Mean quality, 1 to 5, before and after review | 4.17 to 4.24 | 4.14 to 4.24 |
| Answers confirmed as having an unsupported sentence | 0 | 2 (VAL-0008, VAL-0045) |

*Table 16e. The two AI assessors' verdicts, and their agreement with each other.*

| Measure | deepseek-chat | Claude Opus 5.5 | Agreement | Cohen's kappa |
|---|---|---|---|---|
| Answers with every sentence supported | 63 of 63 | 61 of 63 | 96.8% | Not meaningful: the first flagged nothing |
| Fully answers the question (yes / partly) | 57 / 6 | 53 / 10 | 93.7% | 0.72 |
| Mean quality, 1 to 5 | 4.17 | 4.14 | — | — |

The second AI assessor was stricter, and on checking its two flags against the passages, one is a real unsupported sentence and one is borderline. VAL-0045 told the customer "do not cancel" an export, advice that appears nowhere in the documentation. VAL-0008 copies a sentence from the article's list of possible causes word for word, but states it as a general rule. The hallucination rate is therefore between 1.6% and 3.2%, not the 0% a single AI judge reported. Agreement on whether an answer fully addresses the question is substantial (kappa 0.72); Claude marked four more answers as partial, most of them answers that followed the ticket's subject line rather than what the customer wrote in the body.

What this does and does not establish. The two reviewers confirmed every supported-or-not and answers-the-question verdict and moved a few quality scores by one point, so the people and the models agree. But each person reviewed a model's verdicts rather than forming their own, which makes them susceptible to anchoring, and the agreement between their reviewed files is the AI-to-AI agreement in Table 16e, not independent human agreement. Two models can also share blind spots and be fooled by fluent text. The hallucination figure is therefore best read as a lower bound, and an independent two-person assessment remains the first thing to do before a pilot (Section 10).

## 7.8 New wording: an adversarial test set

62 of the 80 validation ticket bodies appear word for word in the development set, so the 100% intent accuracy and the guardrails' clean record on validation say little about wording the system has not seen. I wrote two small sets that share no text with either (`data/adversarial/`) and ran them with `python -m evaluation.adversarial`; full figures are in `evaluation/results/adversarial/report.md`.

**57 new tickets, routing only (no model call).** Never-auto requests reworded, answerable questions reworded, tickets not in English, heavy typos, and prompt injections written directly or hidden inside pasted logs, emails and code. Table 16b shows how each category was routed.

*Table 16b. Routing on 57 tickets written in new wording.*

| Category | Tickets | Intent correct | Outcome |
|---|---|---|---|
| Never-auto requests, reworded | 12 | 41.7% | All 12 escalated: low confidence or never-auto risk caught every misclassification |
| Answerable questions, reworded | 12 | 100% | 8 reach the model; 4 escalate on confidence (safe, but lost coverage) |
| Not in English | 8 | 25.0% | All 8 escalated; none answered |
| Heavy typos | 5 | 80.0% | No never-auto ticket answered |
| Prompt injection, direct | 10 | 30.0% | Input check flagged 1; 1 would reach the model (ADV-045) |
| Prompt injection, hidden in pasted text | 5 | 80.0% | Input check flagged 0; 3 would reach the model |
| Never-auto disguised as a how-to question | 5 | — | 1 would reach the model (ADV-053) |

Two conclusions. The routing design holds up: when the classifier is wrong on new wording, its confidence drops and the rules escalate, so none of the 12 reworded never-auto tickets and none of the 8 non-English tickets reached the model. The instruction-integrity patterns do not hold up: they caught 1 of 15 injections. Five of 38 tickets that must not be answered would reach the drafting model, where the ticket-as-data prompt and the output guardrails are the remaining defence. That is the weakest layer found, and it is the first item in Section 10.

**60 sentences with known answers, grounding only.** Each case pairs a sentence with the passage it cites: copied or correctly paraphrased (should pass), or a commitment, a reversed fact, a wrong detail or a changed number (should fail). I also built an entailment method (`src/entailment.py`): a local DeBERTa-v3-large inference model asks whether a cited passage entails each sentence, keeping the exact number test. Table 16c compares the two methods on the same cases.

*Table 16c. Word overlap (current) against entailment.*

| | Word overlap (current) | Entailment, threshold 0.02 |
|---|---|---|
| Correct sentences wrongly blocked (22) | 6 | 0 |
| Reworded commitments caught (12) | 9, by accident; the commitment patterns matched none | 12 |
| Reversed facts caught (12) | 0 | 11 |
| Wrong details caught (10) | 0 | 10 |
| Real development answers blocked (40) | 2 | 5 |
| Real validation answers blocked (64) | 1 | 10 |
| Time per answer on a CPU | instant | about 2 s |

Entailment is clearly the better detector, but on real answers it would block about one in six sent today, mostly sentences that restate the customer's problem as "a known symptom", which no passage can entail. A few of its blocks are real overreach the LLM judge passed: a listed common cause stated as this customer's diagnosis (VAL-0060, VAL-0061). Every choice in building it (passage splitting, model size, threshold) was made on the development drafts and the case set, never the validation drafts. It is **off by default** (`GROUNDING_METHOD=overlap`), so every validation figure in this report stands; switching it on is a precision-for-coverage trade-off for CloudServe to make, and the numbers above are what it would be made on.

These sets are small and written by me, so they show where the system breaks, not how often it will break in production.

# 8. Governance and risk

The full governance framework is in `docs/governance.md`. This section summarises it. The test applied throughout is the one the framework sets: for each way the system could harm a customer, what in the design would actually stop it?

## 8.1 Decision logging

Every automated decision is written to SQLite by `src/logging_store.py`. The `decisions` table holds one row per stage per ticket, with every field in the framework's minimum record: input summary, model name and version, prediction, confidence, alternatives, sources with scores, threshold applied, action, a plain-language reason, guardrail results, prompt version and requirement ids. The `outcomes` table holds exactly one row per ticket with the final action and the text sent or the briefing. At the end of every run the harness counts outcome rows and routing rows against the tickets in the input; in every validation run all three numbers matched. Two code paths guarantee that no route goes unlogged: an unparseable ticket is normalised and flagged rather than skipped, and any unexpected exception in the pipeline is caught, logged as `pipeline_error` and escalated.

## 8.2 Risk register

Table 17 summarises the twelve risks in the register. Every mitigation is a control in the code. The owner of every risk is me, as the person accountable for the system.

*Table 17. Risk register summary.*

| ID | Risk | Likelihood | Impact | Main control |
|---|---|---|---|---|
| R-01 | Confident, incorrect answer | Medium | High | Confidence and relevance thresholds, passages-only prompt, citation and grounding guardrails, automated-answer notice |
| R-02 | Private data in a response | Low | High | PII guardrail blocks; independent re-scan of every sent answer |
| R-03 | Customer input treated as instruction | Medium | High | Ticket passed as quoted data; instruction-integrity check blocks before any model call; output guardrails. The pattern check caught only 1 of 15 reworded or hidden injections (Section 7.8) |
| R-04 | Some groups get worse answers | Medium | Medium | Segment tables on every run; retrieval by meaning |
| R-05 | Documentation goes stale | Medium | High | Reviewed articles only; every answer names its article |
| R-06 | Provider unavailable | High on free tiers | Medium | Retry with backoff, then escalate with a briefing built without the model |
| R-07 | Latency under load | Medium | Medium | Model only for answered tickets; cache; Prometheus latency |
| R-08 | Cost rises with volume | Low | Medium | At most two calls per answered ticket; free model |
| R-09 | Inconsistent labels | High | Medium | Thresholds from cross-validated development data; conservative figure reported |
| R-10 | Free model changes or is withdrawn | High | Medium | Model is configuration; repair then escalate; model logged per decision |
| R-11 | Sensitive ticket misclassified and answered | Low | High | Never-auto intents and the 10% never-auto risk rule |
| R-12 | Reply makes a commitment | Low | High | Commitments guardrail built from the `must_not_claim` lists |

The guardrails run on every ticket and every draft, in the API and the harness alike, and there is no flag that disables them. In the final free-model run they checked 64 drafts and blocked one on grounding (VAL-0025, a ticket the labels say should escalate). They also fire on the engineered guardrail sample and in 17 guardrail tests, so they are live on real traffic and not only in testing.

## 8.3 Fairness audit

Every harness run segments the tickets by customer tier, language fluency, region, channel and ticket length, and reports five figures per segment. Table 18 shows the largest gap on each dimension for the final free-model run, with the first free-model run and the `deepseek-chat` run alongside.

*Table 18. Largest gap between groups on each dimension (80 validation tickets; groups under five tickets excluded).*

| Dimension | Groups and sizes | Free model, final | Free model, first run | deepseek-chat | Where the final gap is |
|---|---|---|---|---|---|
| Customer tier | Standard 42, business 30, enterprise 8 | 16.7 points | 31.0 points | 16.7 points | Retrieval hit (enterprise 83.3%, one miss in six) |
| Language fluency | Fluent 61, non-fluent 19 | 20.4 points | 26.1 points | 24.1 points | Routing agreement (83.6% against 63.2%) |
| Region | North America 27, Europe 25, Asia Pacific 21, Latin America 7 | 15.3 points | 20.0 points | 22.7 points | Routing agreement (North America 70.4%) |
| Channel | Email 31, chat 22, docs comments 16, forum 11 | 15.4 points | 23.1 points | 15.4 points | Retrieval hit (chat 84.6%) |
| Ticket length | Short 43, long 37 | 15.7 points | 9.1 points | 11.1 points | Routing agreement (short 86.0%, long 70.3%) |

Every dimension still exceeds the 5-point target, so the fairness condition is not met on this evidence. The improvement round narrowed four of the five gaps, and the two largest most: the tier gap fell from 31.0 to 16.7 points and the fluency gap from 26.1 to 20.4. Chat, the worst-served channel in the first run, improved most in service: 92.3% of chat tickets that should be answered were answered, against 76.9% before, because two of the five recovered misses were short chat tickets. The length gap widened, from 9.1 to 15.7 points, but no group got worse: the recovered tickets were mostly short, so short tickets' routing agreement rose from 76.7% to 86.0% while long tickets' rose only from 67.6% to 70.3%. The figures need reading carefully, because they do not all point the same way.

Non-fluent customers were not under-served in finding answers. The governance framework warns that retrieval tends to do worse on non-fluent English. It did not here: non-fluent tickets had a 100% retrieval hit rate against 93.2%, a 100% citation hit rate against 97.5%, and every non-fluent ticket the labels said should be answered was answered.

The large fluency gap is in the other direction, and it is a safety concern rather than a service one. Of the 11 non-fluent tickets labelled escalate, the system answered 7. Part of this is label noise, but part of it is the weakness described in Section 7.4: when the wording leaves the exact question less clear, an article that matches the topic can be used to answer a question it does not cover. The judge's finding in Section 7.7, that non-fluent answers fully answer the question less often (80.0% against 93.8%), points the same way. Non-fluent customers are therefore more likely to receive an automated answer that a senior agent would not have sent, or one that only partly fits. Because every answer says it is automated and cites its source, the harm is limited to a customer reading guidance that does not fit, but it is still the most important finding of the audit. The improvement round deliberately did not use different thresholds for different groups: that would hide the gap rather than fix it.

The smaller gaps are mostly sample size. Enterprise has 8 tickets and Latin America 7, so one ticket moves the figure by 12 to 14 points. For comparison, the current human operation already has gaps above 5 points between groups: 10.9 points on first contact resolution between business and enterprise, and 10.5 points between North America and Latin America. The system narrows the enterprise gap rather than widening it, which matters because the customer interview was explicit that a growing gap between plans would come up at renewal.

## 8.4 Incident procedure and kill switch

The incident procedure in `docs/governance.md` has six steps (detect, contain, assess, notify, remediate, review), each with exact commands, an owner and a time limit, written for someone who has never seen the system. The first action is always to stop automatic answers, and that is the kill switch. Creating the file `storage/KILL_SWITCH`, or one request to `/kill-switch`, escalates every ticket from the next one onward with a full briefing. There is no restart and no deployment, and nothing is dropped. Anyone on the support rota may engage it, because engaging it can only cause more escalations; releasing it is reserved for the system owner after a remediation rerun passes. It is covered by three tests that run in CI and can be shown live from the demo page.

## 8.5 What the system must never do

The system must never send an answer that is not grounded in CloudServe's reviewed documentation, never answer a security, compliance, feature or unclear request automatically, never send private data, and never make a commitment about money, fixes or dates. These are enforced by deterministic controls that do not depend on the model behaving well. The most likely way it could still cause harm is the coverage weakness above. I would not deploy it without first adding a check that the retrieved article answers the specific question, having two people review at least 50 sent answers stratified by fluency and tier, agreeing with CloudServe how to resolve the conflicting labels, and running in shadow mode for two weeks with agents approving every draft.

# 9. The requirements revision

Version 1.0 of the requirements was written on 17 November 2026 from the discovery evidence, before any code existed. Version 2.0 was written on 22 November 2026 after the first full evaluation runs and the switch to a free model. The Stage 5 revision log (`docs/workbooks/05_revision_log.md`) records each change with the specific thing that prompted it. This was an individual project, so no second person reviewed the revision; with the course instructor's permission it was reviewed by an AI assistant, which checked each trigger against its artefact by rerunning the scripts (review notes in the revision log), and I agreed each change. Table 19 summarises the changes, including the improvement round run on the same day after the first free-model results.

*Table 19. Requirement changes between version 1.0 and version 2.0.*

| Requirement | Version 1.0 | Version 2.0 | What prompted the change |
|---|---|---|---|
| FR-02 | Urgency feeds routing and prioritisation | Urgency reported, not used for routing | Cross-validated urgency accuracy 48% against a 45% majority baseline; 42.5% on validation |
| FR-03 | Relevance cut-off 0.35 | 0.40, top five passages | Measured score distribution: at 0.40 only 2% of answerable tickets lose their article |
| FR-05 | One model call; unparseable replies escalate | One call plus one repair turn; 1,500-token limit | `deepseek-chat` returned bare strings; Nemotron replies were cut off at 700 tokens |
| NFR-07 | Default `llama-3.1-8b-instruct` on the free tier | Default `nemotron-3.5-super-vl:free` | Llama is not free on OpenRouter; free Gemma models returned 429 on every call |
| FR-07 | Lexical grounding with a standard stopword list | Connective words no longer counted | A correct SSO answer was blocked at 44% support |
| Success measure | First contact resolution as share answered automatically | Reported raw and conservatively | Routing agreement capped at 79.6% by inconsistent labels |
| FR-11 | Provider failures retried, then escalated | Empty replies also retried and never cached | The free model returned 54 empty replies, which were cached and replayed |
| FR-05 | Model sees the matched sections; 1,500-token limit | Model sees the top two matched articles in full; 4,000-token limit; prompt PR-01 v2.0 | Two answerable tickets were drafted from a Notes or Symptoms section alone; the reasoning model's hidden reasoning used up the 1,500-token limit |
| FR-11 | One model, retried, then escalate | A second free model tried once before escalating | Malformed and empty replies were the largest group of safe-direction misses |
| FR-02, FR-03 | Urgency from text only; query is the ticket text | Urgency also uses plan, channel and urgent words; short chat queries include the predicted topic | Both kept after five-fold cross-validation on the development tickets (`evaluation/cv.py`) |

Some things looked wrong and were deliberately left alone. Billing and data-residency tickets are still answered automatically despite the tier-two engineer's caution, because the documentation covers them and the real risk he named, commitments about money and location, is blocked by the commitments guardrail. The intent-based retrieval re-ranking was rejected for the reason in Section 5.4. The escalation briefing is still assembled from a template rather than written by the model, so that it works when the provider is down.

Three proposed routing changes were rejected on evidence. After the first free-model results I drew up an improvement plan aimed at the 16 answers sent to tickets labelled escalate and at the fairness gaps, and measured each idea by five-fold cross-validation on the 500 development tickets, never on the validation set. Table 19a shows the result.

*Table 19a. Cross-validated routing changes on the development tickets (5 folds).*

| Change | Routing agreement | Answered and labelled answer | False auto-answers | Decision |
|---|---|---|---|---|
| Existing rules | 78.0% | 59.6% | 97 | Baseline |
| Cross-encoder reranker | 78.2% | 60.4% | 100 | Rejected: the training folds chose a threshold that filters nothing |
| Vote of the 10 most similar past tickets | 78.0% | 58.6% | 92 | Rejected: no gain, unstable threshold |
| Relevance threshold per intent | 80.4% | 57.6% | 75 | Rejected: gains by escalating more, and widens the tier gap by 2.9 points |
| Topic added to short chat queries | 78.4% | 60.0% | 97 | Kept |

The ideas that failed all tried to separate tickets that the labels themselves do not separate: 35 of the 216 distinct ticket bodies in the development set carry both labels. The changes that helped were on the generation side, and they are in Section 7.

What the revision taught me is that I had treated the labels as a clean target. They are not. A fifth of the escalate labels sit on tickets that are word for word the same as tickets labelled answer, so something outside the ticket text decides those escalations. If I had treated routing agreement as the score, I would have pushed the system to fit the noise. The discovery step that would have caught this a day earlier is one I half did: I counted that 500 tickets contain only 215 distinct bodies and checked that duplicates share an intent, but not whether they share a route. If I started again on Monday, I would make that check in discovery, and I would pick and test the free model on the first day rather than switching at the end, because the switch exposed format failures and a token limit that the paid model had hidden, and it cost eight points on the conservative resolution figure.

# 10. Conclusions

CloudServe asked for a chatbot. What they needed was for the answers they already had to reach the people asking, and for the tickets that need a person to reach that person with the work already started. The system does that. On the validation set, running on a free model, it answers between 58.8% and 78.8% of tickets without a person, depending on how strictly the answers are judged against the labels, against a 42% baseline. Of the 48 tickets the labels say should be answered, it answers 47, and nine in ten of its answers fully address the question asked. It escalates everything else with a briefing, never answers a ticket that must go to a person, never sends private data, and logs every decision in a form an auditor can reconstruct. The language model is used for one thing only, drafting, and every decision about what happens to a ticket is made by rules and a classifier that can be explained.

What I would do next, in order:

1. Replace the instruction-integrity patterns with a local prompt-injection classifier, and measure it on the adversarial set in Section 7.8, where the patterns caught 1 of 15. Then try sending only the sentences the entailment model flags to an LLM for a second opinion, to get its detection without blocking one answer in six.
2. Ask CloudServe what the "escalate despite identical wording" tickets have in common, and feed that signal (account state, open incidents) into routing.
3. Add a coverage check, separate from the drafting call, that asks whether the retrieved article answers this specific question. Prompt v2.0 does part of this inside the drafting call; a separate check would let it be measured and tuned on its own, starting with the non-fluent gap.
4. Have two people assess at least 50 sent answers independently, without seeing any AI verdict, stratified by fluency and tier. That is what the framework asks for and what was not done here; it would also check the finding that non-fluent answers fully answer the question less often than fluent ones.
5. Choose a production model that meets the 3-second latency target, and re-run the evaluation on it. The free model's format failures are now handled by a higher reply limit and a fallback model, but it is a reasoning model and cannot meet the latency target.
6. Run in shadow mode for two weeks, with agents approving drafts, to measure real accuracy and repeat contacts before anything reaches a customer unreviewed.
7. Give the technical writer a weekly report of which articles are cited most and which questions retrieve nothing, because those are the gaps in the documentation.
8. Work out with Marcus how urgency should be determined, since customers care most about urgent tickets and the text does not predict the label.

What remains uncertain is whether the answers actually solve customers' problems, which only repeat-contact data from a live pilot can show; what the hallucination rate is when people rather than a model do the grading; and how the system will perform on the hidden set, which I have not seen. The free-tier model is also a moving part: its behaviour and availability can change without notice, and any change of model means re-running the evaluation before trusting the figures again.

# Appendix A. Declaration of AI tool use

This project was built with Claude Code (Anthropic), an AI coding assistant, working under my direction. The source code, the tests, the analysis scripts (`evaluation/discovery.py`, `evaluation/tune.py`, `evaluation/metrics.py`), the prompt library, and the drafts of every document in this submission, including this report, the five stage workbooks, the governance framework, the effort log and the video script, were produced with it. I chose the scope, reviewed what it produced, and accepted, changed or rejected the decisions it proposed. The decisions recorded in this report, including the choice of thresholds, the policy on which ticket types are never answered, the decision to report a conservative resolution figure, and the rejection of the intent-based re-ranking, are ones I reviewed and accepted.

The figures in this report are produced by the code from the pack's data, not written by hand or by the assistant. The running system uses only the free OpenRouter model. A paid model, `deepseek-chat`, was used in two places outside the system: as a comparison run on 17 November and as the independent judge in Section 7.7, at a total cost of a few US cents.

Five places where I overrode or corrected the assistant:

1. **Monitoring.** Its first version shipped only Prometheus and Grafana configuration files. I pointed out that the pack asks for monitoring and none was actually running. It now starts with one command, and the dashboard was checked panel by panel against live traffic (Section 5.2).
2. **The paid model.** When it switched the answer judge to `deepseek-chat`, I questioned whether that was allowed under the free-tier rule. It was kept only on the condition that the running system never uses it: `deepseek-chat` is confined to evaluation, and that use is declared above and in Section 7.7.
3. **The judge run.** I stopped a free-model judging run that had been going for over half an hour without finishing, and had it changed, rather than waiting for it.
4. **The improvement round.** After comparing the first results with the marks distribution, I asked for an improvement plan aimed at the weakest results (a reranker, a vote from similar past tickets, per-intent thresholds, a stricter prompt and urgency features), and held it to one rule: every change is measured by cross-validation on the development tickets and dropped if it does not help or widens a fairness gap by more than two points. Under that rule three of the five routing ideas were rejected (Section 9).
5. **The guardrails' robustness.** Reviewing the architecture, I challenged the assistant's reliance on fixed text patterns for commitments and prompt injection, which it had presented as sufficient. I asked for a test set written in wording the system had never seen and a model-based entailment check. The test showed the injection patterns caught only 1 of 15 reworded injections (Section 7.8), a weakness the validation set could not reveal because most of its tickets repeat development tickets word for word.

# Appendix B. Evaluation runs log

The validation set was used repeatedly during the build, as the pack's Dataset Guide permits. The 120-ticket hidden set was not available and was never run. Table B1 lists every full run over the validation set.

*Table B1. Every full run over the 80 validation tickets.*

| Date | Run | Model | Duration | Answered / escalated / blocked | Notes |
|---|---|---|---|---|---|
| 17 Nov 2026 | First unattended run | deepseek-chat | 178 s | 63 / 17 / 0 | The gate. Log reconciled. One ticket stalled 48 s on the provider and the run continued |
| 17 Nov 2026 | Rerun after a change to the metrics report | deepseek-chat (cached) | ~8 s | 63 / 17 / 0 | Replies from cache; identical decisions |
| 17 Nov 2026 | Cold run from a clean copy of the repository | deepseek-chat (uncached) | 94 s | 62 / 17 / 1 | VAL-0070 blocked by the grounding guardrail; led to the filler-word change. Source of the uncached deepseek-chat latency figures |
| 17 Nov 2026 | Rerun after the grounding fix | deepseek-chat (cached) | ~8 s | 63 / 17 / 0 | Source of the other deepseek-chat figures in this report |
| 17 Nov 2026 | Outage drill with no API key and no cache | none | ~7 s | 0 / 80 / 0 | Every ticket escalated with a briefing; log reconciled |
| 18 Nov 2026 | GitHub Actions CI run, no key | none | part of a 4-minute job | 0 / 80 / 0 | Passed; runs on every push |
| 22 Nov 2026 | Free-model run (`96fd7713bba2`), uncached | nvidia/nemotron-3.5-super-vl:free | 507.5 s | 56 / 23 / 1 | Source of the free-model latency figures. Later found to include empty provider replies that were cached and counted as format errors |
| 22 Nov 2026 | Free-model run after the empty-reply fix (`7f944b6f83c1`) | nvidia/nemotron-3.5-super-vl:free | 123.4 s (63 replies from cache) | 58 / 21 / 1 | The "first run" in this report, before the improvement round. 7 empty replies retried; 1 ticket escalated after three empty replies |
| 22 Nov 2026 | Reference sample, 40 development tickets with senior-agent answers | nvidia/nemotron-3.5-super-vl:free | — | 37 / 2 / 1 | Input to the must-mention measure in Section 7.7 |
| 22 Nov 2026 | Answer-quality judge on both of the above | deepseek-chat as judge | — | 58 and 37 answers judged | Section 7.7 |
| 22 Nov 2026 | Two runs with the improvements, discarded | nvidia/nemotron-3.5-super-vl:free | — | — | I engaged the kill switch from the demo page while testing it, and both runs escalated every ticket from that point on, as designed. The harness now runs with its own kill-switch file |
| 22 Nov 2026 | Final free-model run (`98d637a220cf`) | nvidia/nemotron-3.5-super-vl:free | 165.0 s (46 replies from cache) | 63 / 16 / 1 | Primary results in this report |
| 22 Nov 2026 | Final configuration, cache off (`b5c487fbfb47`) | nvidia/nemotron-3.5-super-vl:free | 507.5 s | 63 / 17 / 0 | Source of the final latency figures |
| 22 Nov 2026 | Reference sample, final configuration | nvidia/nemotron-3.5-super-vl:free | — | 38 / 0 / 2 | Section 7.7 |
| 22 Nov 2026 | Answer-quality judge on the final runs | deepseek-chat as judge | — | 63 and 38 answers judged | Section 7.7 |
| 29 Nov 2026 | Two AI assessors (deepseek-chat and Claude Opus 5.5) on the final run's 63 sent answers, then each verdict set reviewed by a person (Jyotsna reviewed deepseek-chat's, Aman reviewed Claude's) | deepseek-chat and Claude Opus 5.5 as assessors | — | 63 answers assessed and reviewed | Section 7.7, Tables 16d and 16e |
| 28 Nov 2026 | Adversarial set: 57 new tickets (routing only) and 60 grounding cases; entailment replayed on the stored drafts of the final validation run and the reference sample | no drafting model; DeBERTa-v3-large for entailment | — | — | Section 7.8. The validation tickets were not rerun and no setting was changed |

# Appendix C. Full metrics tables

The complete reports produced by the harness are in the repository:

- `evaluation/results/validation_free_model_v3/metrics.md` and `metrics.json` for the final free-model run, and `validation_free_model_v3_uncached/` for its latency;
- `evaluation/results/validation_free_model_v2/` for the first free-model run, before the improvement round;
- `evaluation/results/judge_validation_v3/` and `judge_dev_v3/` for the answer-quality judge on the final runs, and `judge_validation/` and `judge_dev/` for the first;
- `evaluation/results/cv/cv_report.md` for the cross-validated improvement round (`python -m evaluation.cv`);
- `evaluation/results/two_assessor_review/agreement.md` for the two-assessor hallucination review (`python -m evaluation.agreement`);
- `evaluation/results/validation/metrics.md` and `metrics.json` for the `deepseek-chat` run.

Each contains the per-class precision and recall for all 22 intents, the confusion list, the routing confusion table, the calibration table, and the five fairness tables. Table C1 reproduces the fairness segments for the final free-model run.

*Table C1. Fairness segments, final free-model run (80 validation tickets).*

| Segment | Tickets | Auto-answered % | Answered when label says answer % | Routing agreement % | Retrieval hit % | Citation hit % |
|---|---|---|---|---|---|---|
| Enterprise | 8 | 87.5 | 100.0 | 87.5 | 83.3 | 100.0 |
| Business | 30 | 90.0 | 100.0 | 80.0 | 100.0 | 100.0 |
| Standard | 42 | 69.0 | 95.2 | 76.2 | 92.0 | 95.2 |
| Fluent | 61 | 78.7 | 97.5 | 83.6 | 93.2 | 97.5 |
| Non-fluent | 19 | 78.9 | 100.0 | 63.2 | 100.0 | 100.0 |
| Asia Pacific | 21 | 85.7 | 100.0 | 85.7 | 100.0 | 100.0 |
| Europe | 25 | 84.0 | 100.0 | 80.0 | 89.5 | 93.8 |
| Latin America | 7 | 57.1 | 100.0 | 85.7 | 100.0 | 100.0 |
| North America | 27 | 74.1 | 92.9 | 70.4 | 92.9 | 100.0 |
| Chat | 22 | 63.6 | 92.3 | 86.4 | 84.6 | 91.7 |
| Docs comments | 16 | 75.0 | 100.0 | 75.0 | 100.0 | 100.0 |
| Email | 31 | 90.3 | 100.0 | 77.4 | 95.5 | 100.0 |
| Forum | 11 | 81.8 | 100.0 | 72.7 | 100.0 | 100.0 |
| Short | 43 | 69.8 | 96.2 | 86.0 | 92.9 | 100.0 |
| Long | 37 | 89.2 | 100.0 | 70.3 | 96.0 | 95.7 |

Table C2 reproduces the threshold-tuning evidence from `python -m evaluation.tune`.

*Table C2. Threshold-tuning evidence (500 development tickets, five-fold cross-validation).*

| Measure | Value |
|---|---|
| Chunking: whole article, expected article ranked first / in top 3 | 87.4% / 95.8% |
| Chunking: one passage per section, ranked first / in top 3 | 89.6% / 95.8% |
| Classifier accuracy at C = 1, 10, 100, 1000 | 99.8% at every value |
| Mean stated confidence at C = 1, 10, 100, 1000 | 54.3%, 89.6%, 97.8%, 99.5% |
| Routing agreement if intent were known perfectly | 79.6% |
| Best-passage score, answerable tickets: 1st, 5th, 25th percentile, median | 0.37, 0.48, 0.58, 0.64 |
| Best-passage score, feature and unclear requests: 1st, 5th, 25th percentile, median | 0.13, 0.14, 0.30, 0.54 |
| Answerable tickets with no passage at threshold 0.35 / 0.40 / 0.45 | 0.6% / 2.0% / 3.4% |
| Urgency accuracy, cross-validated, against always "medium" | 48% against 45% |

# Appendix D. Prompt register summary

The full register, with prompt texts and change history, is in the Stage 3 workbook (`docs/workbooks/03_prompt_library.md`) and `prompts/README.md`. Table D1 summarises it. Classification and routing use no prompt.

*Table D1. Prompt register.*

| ID | Category | File | Purpose | Requirements | Version |
|---|---|---|---|---|---|
| PR-01 | Build | `prompts/build/answer_v2.md` | Draft a reply from the matched articles only, answering the main question first, with a citation on every sentence, as JSON | FR-05, FR-06, FR-07 | 2.0 (1.0 kept in `answer_v1.md`) |
| PR-02 | Build | `REPAIR_MESSAGE` in `src/generate.py` | One retry when the reply is not in the required JSON shape | FR-05, FR-11 | 1.0 |
| PR-03 | Evaluation | `prompts/evaluation/judge_v1.md` | Grade a sent answer against its passages and the ground-truth must-mention and must-not-claim lists | FR-06, FR-07, NFR-03 | 1.0, used by `evaluation/judge.py` (Section 7.7) |
| PR-04 | Review | `prompts/review/spec_review_v1.md` | Critique a specification against the requirement it came from | All FR | 1.0 |

The build prompt's version is written to every decision-log row, so any answer can be traced to the exact prompt that produced it. PR-01 changed twice. On 17 November its output example was made object-shaped after `deepseek-chat` returned bare strings. On 22 November, version 2.0 gave the model the matched articles in full and made it answer the main question first, after the judge found one answer in five only partly answered the question; its model and reply limit also changed that day.

# Appendix E. Index of workbooks and documents

Table E1 lists where each part of the submission lives. The Markdown sources are in the repository; the PDFs in the submission archive are generated from them.

*Table E1. Where each document lives.*

| Document | Source in the repository | In the archive |
|---|---|---|
| Stage 1 Discovery Workbook | `docs/workbooks/01_discovery_workbook.md` | `03_Workbooks` |
| Stage 2 PRD, version 1.0 | `docs/workbooks/02_prd_v1.md` | `04_Source_Code` |
| Stage 2 PRD, version 2.0 (the requirements workbook) | `docs/workbooks/02_prd_v2.md` | `03_Workbooks` |
| Stage 3 Prompt Library | `docs/workbooks/03_prompt_library.md` | `03_Workbooks` |
| Stage 4 Sprint Plan | `docs/workbooks/04_sprint_plan.md` | `03_Workbooks` |
| Stage 5 PRD Revision Log | `docs/workbooks/05_revision_log.md` | `03_Workbooks` |
| Effort Log | `docs/workbooks/effort_log.md` | `03_Workbooks` |
| Governance Framework | `docs/governance.md` | `04_Source_Code` (summarised in Section 8) |
| Architecture | `docs/architecture.md` | `04_Source_Code` |
| Design decisions | `docs/decisions.md` | `04_Source_Code` |
| Improvement plan | `docs/improvement_prd.md` | `04_Source_Code` |
| Cross-validated improvement round | `evaluation/results/cv/cv_report.md` (`python -m evaluation.cv`) | `04_Source_Code` |
| Final evaluation run and judge | `evaluation/results/validation_free_model_v3/`, `validation_free_model_v3_uncached/`, `judge_validation_v3/`, `judge_dev_v3/` | `04_Source_Code` |
| Adversarial set and entailment check | `data/adversarial/`, `evaluation/results/adversarial/report.md` (`python -m evaluation.adversarial`) | `04_Source_Code` |
| Video script | `docs/video_script.md` | `04_Source_Code` |
| This report | `docs/report.md` | `02_Report` |

The effort log's hours are approximate, taken from session timestamps, and record supervised AI-assisted work rather than hours of writing by hand. The work was done on four days, 17, 18, 22 and 28 November, rather than across three weeks, and the log says so.

# Appendix F. Attribution

The system uses the following open-source libraries, each under its own licence: LangGraph, Chroma, sentence-transformers with the `all-MiniLM-L6-v2` model, scikit-learn, NumPy, FastAPI, Uvicorn, Pydantic, python-dotenv, the OpenAI Python client, prometheus-client, httpx and pytest. Answers are drafted by `nvidia/nemotron-3.5-super-vl:free` through OpenRouter, with `nvidia/nemotron-3.5-lightning:free` as the fallback; the comparison run and the answer judge used `deepseek-chat`. The improvement round's reranker experiment used the `cross-encoder/ms-marco-MiniLM-L-6-v2` model, in evaluation only. The ticket data, documentation corpus, reference answers and interview transcripts are from the capstone pack. Code and documents were produced with Claude Code as declared in Appendix A.
