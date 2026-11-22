# Stage One: Discovery Workbook

**Project:** CloudServe Solutions support capstone
**Author:** Swapnil Padhi
**Evidence used:** the five stakeholder interview transcripts (`Capstone_Pack/05_Datasets/Stakeholder_Interviews.docx`) and the 500 development tickets (`data/development_tickets.json`).

Every figure in this workbook is produced by `python -m evaluation.discovery`, which reads the development tickets and prints each number cited below. Every table row carries an identifier (for example `S2-R8`, meaning Section 2, row 8) so that the requirements document can point back to it.

A note on the baseline. The ticket `history` block records what happened when people handled each ticket. It is the baseline the system is measured against, not a target to imitate.

---

## 1. What the interviews tell you

| ID | Who | What they told you | What they appear not to know | What you want to verify in the data |
|---|---|---|---|---|
| S1-R1 | Marcus Adeyemi, Head of Support | Over 500 tickets a week with six agents. First response averages 8 to 12 hours against a 2-hour agreement. First contact resolution is 42% against a 65% benchmark, and he cares about it more than response time because an escalated ticket costs about four times as much. A wrong answer sent to a customer is his main fear. Enterprise customers have a different agreement and must not get worse service. He has a compliance review in the autumn and needs every decision to be explainable. | What his tickets are about. He says himself that any breakdown would be a guess. He also does not know what is inside the escalations, only how many there are. | The intent breakdown; the first contact resolution and satisfaction baseline; how enterprise tickets are actually treated today. |
| S1-R2 | Sofia Restrepo, Tier One Agent | Opens 40 to 70 tickets each morning and works oldest first. A familiar ticket takes 4 to 5 minutes; an unusual one up to 40 minutes, often ending in escalation. About seven in ten she could answer without looking anything up. The documentation is good but she cannot find things in it, so she copies from a private file of past answers. She escalates when she does not know, when she is not confident, or when it is a security issue. Non-fluent tickets take longer and she believes they have the worst satisfaction. | Whether her impression about non-fluent tickets is right. Whether her personal answer file is still correct. | Share of tickets answerable from documentation; outcomes for non-fluent customers; how often tickets repeat. |
| S1-R3 | Daniel Okonkwo, Tier Two Engineer | About half of what reaches him could have been resolved by tier one with a link and two sentences. Escalations arrive as a forwarded ticket with no summary and no record of what was tried. He wants context: likely topic, relevant documentation, and what the sender was unsure about. Private snippet files contain answers that are now wrong. Security, account compromise, billing disputes and data location are the types he would not automate. | Whether "about half" holds across the whole queue rather than in his own recent week. | Share of historical escalations that were answerable from documentation. |
| S1-R4 | Ines Varga, Technical Writer | There are 29 support articles, reviewed on a rotation and accurate within that cycle. The support team does not use them because internal search matches titles and exact terms, and customers describe problems in other words. She would want every automated answer to name the article it came from. Feature requests, roadmap questions and novel incidents have no article. | How often agents' answers diverge from the articles, and which articles are most needed. | Which documents tickets most often need; which intents have no article at all. |
| S1-R5 | Ravi Menon, Customer (business plan) | Support is slow but good once it arrives. Waiting matters far more for a failing deployment than for a how-to question. While waiting he searches the docs himself and finds the answer about half the time. An automated first answer is fine if it says it is automated and shows its source. A confident wrong answer is not acceptable. He believes enterprise customers get answers in about an hour and would notice if the gap grew. | How enterprise tickets are actually handled. | Resolution times by tier and by urgency. |

### Where the accounts disagree

| ID | The disagreement | Who says what | How the data settles it | What follows from the answer |
|---|---|---|---|---|
| S1-D1 | Are escalations genuinely hard? | Marcus treats the escalation rate as a measure of difficulty. Daniel says about half of what reaches him was resolvable at tier one. | Of the 281 tickets that were escalated historically, 49.1% were answerable from the existing documentation (S2-R9). Of the 357 answerable tickets, 138 (38.7%) were escalated anyway. Daniel is right. | Half of the escalation load is a confidence and findability problem, not a difficulty problem. The design must make the right article reachable and attach it to anything that is escalated. |
| S1-D2 | Do non-fluent customers get the worst outcomes? | Sofia believes non-fluent tickets have "our worst satisfaction scores" and that nobody has noticed. | They do not. Non-fluent customers have mean CSAT 3.04 against 2.95 for fluent, first contact resolution 45.8% against 43.2%, and repeat contact 19.2% against 22.4% (S2-R10). On answerable tickets the gap is similar (63.2% against 60.7% first contact resolution). | Sofia's perception is probably about the effort those tickets cost her, not about their outcome. The fairness risk is still real for any automated system, because retrieval depends on wording; it has to be measured on the new system rather than assumed from the old one. |
| S1-D3 | Do enterprise customers get faster answers? | Ravi says an enterprise colleague gets answers in about an hour. Marcus says enterprise has a different agreement. | Enterprise tickets have the longest median resolution (369 minutes against 141 for business and 266 for standard) and the lowest first contact resolution (37.3%) (S2-R11). Only enterprise high-urgency tickets are relatively quick (median 198 minutes). | Enterprise customers are not receiving the better service their agreement implies. Any change must report outcomes by tier, and enterprise must not get worse. |
| S1-D4 | What is the baseline? | Marcus quotes 42% first contact resolution and 3.2 satisfaction. | The development tickets show 43.8% first contact resolution and mean CSAT 2.97 (S2-R5, S2-R6). | Marcus's figures are close but slightly optimistic on satisfaction. The baseline used in this project is the one computed from the history block, with Marcus's figures reported alongside. |

### What nobody said

| ID | What was never mentioned | Why you would have expected it | How you will check it |
|---|---|---|---|
| S1-N1 | Repeat contacts. | A ticket closed without solving the problem comes back. Marcus measures first contact resolution but not whether answers stuck. | The history block has `repeat_contact`: 21.6% overall, 35.0% on tickets the documentation cannot answer (S2-R12). |
| S1-N2 | How repetitive the queue is. | Sofia says she answers "the same ones over and over" but nobody quantified it. | 500 tickets contain only 215 distinct message bodies; the most common appears 14 times (S2-R7). |
| S1-N3 | Which channel performs worst. | Marcus listed four channels but did not compare them. | Documentation comments have the lowest first contact resolution (34.6%), the highest repeat rate (33.3%) and the longest median resolution (466 minutes) (S2-R2). |
| S1-N4 | Whether the 29 articles cover the ticket types. | Ines named the gaps but nobody had counted them. | 143 of 500 tickets (28.6%) are not answerable from documentation; feature and unclear requests have no article at all (S2-R8). |
| S1-N5 | What a customer is told while they wait. | Ravi spends hours searching docs himself. Nobody mentioned an acknowledgement. | Not in the data. Recorded as an open question for the PRD. |

---

## 2. What the ticket data shows

| ID | What to measure | Your figure | Where the figure came from | What surprised you about it |
|---|---|---|---|---|
| S2-R1 | Total tickets in the sample | 500 | `development_tickets.json` | Nothing; matches the brief's "over 500 a week" as one week's sample. |
| S2-R2 | Split by channel | Email 42.4% (212), chat 31.0% (155), documentation comments 15.6% (78), forum 11.0% (55) | `evaluation.discovery`, by channel | Documentation comments, the channel that should be easiest (narrow, technical questions on a docs page), have the worst outcomes: 34.6% first contact resolution, 33.3% repeat, 466-minute median. |
| S2-R3 | Split by intent category | 22 intents, each between 2.6% and 5.8% of volume. Largest: data_export and data_residency (5.8% each), rollback_request (5.6%). | By intent | No single intent dominates. A fix aimed at one ticket type cannot move the overall numbers. |
| S2-R4 | Split by urgency | Medium 45.2%, high 29.2%, low 25.6% | By urgency | High-urgency tickets have the longest median resolution (342 minutes) and the lowest first contact resolution (39.7%). The most urgent tickets wait longest. |
| S2-R5 | Proportion resolved on first contact | 43.8% (escalated 56.2%) | History block | Close to Marcus's 42%. |
| S2-R6 | Average satisfaction rating | 2.97 out of 5. Distribution: 1: 89, 2: 107, 3: 114, 4: 109, 5: 81 | History block | Lower than the 3.2 Marcus reports. The spread is very flat; satisfaction is not clustered around a typical experience. |
| S2-R7 | Most frequent single question | "How do I revert to an earlier revision; the release we put out this morning is causing errors" appears 14 times. Only 215 distinct bodies across 500 tickets. | Repetition analysis | The queue is far more repetitive than any interview suggested. |
| S2-R8 | Proportion answerable from existing documentation | 357 of 500 = 71.4%. Answerable tickets: 61.3% first contact resolution, 48-minute median. Not answerable: 0% first contact resolution, 750-minute median, 35.0% repeat. | `labels.answerable_from_docs` | Matches Sofia's "seven out of ten". The answer exists for most tickets and the operation still fails on four in ten of them. |
| S2-R9 | Answerable tickets that were escalated anyway | 138 of 357 (38.7%). 49.1% of all 281 historical escalations were answerable. | Labels against history | Confirms Daniel's estimate almost exactly. |
| S2-R10 | Proportion non-fluent, and their outcomes | 120 of 500 (24.0%). First contact resolution 45.8% (fluent 43.2%), CSAT 3.04 (fluent 2.95), repeat 19.2% (fluent 22.4%) | By language fluency | Contradicts Sofia: non-fluent customers do slightly better, not worse. |
| S2-R11 | Outcomes by customer tier | Standard 50.6%: FCR 43.1%, CSAT 2.98, median 266 min. Business 32.8%: FCR 48.2%, CSAT 2.91, median 141 min. Enterprise 16.6%: FCR 37.3%, CSAT 3.05, median 369 min. | By customer tier | Enterprise is the worst served on resolution and speed despite its separate agreement. |
| S2-R12 | Proportion that are repeat contacts | 21.6% overall; 16.2% on answerable tickets; 35.0% on tickets the documentation does not cover | History block | One in five tickets is a customer coming back. |
| S2-R13 | Outcomes by region | North America FCR 48.8%, median 110 min; Europe 43.7%, 198 min; Asia Pacific 39.5%, 292 min; Latin America 38.3%, 235 min, CSAT 2.73 | By region | Regions far from North America wait longer. Likely a working-hours effect; not confirmable from the data. |
| S2-R14 | Articles most often needed | DOC-DATA-001 (27), DOC-API-003 (26), DOC-API-001 (24), DOC-API-002 (23), DOC-AUTH-003 (22) | `labels.expected_doc_ids` | Demand is spread across many articles rather than concentrated in a few. |
| S2-R15 | Tickets that must never be auto-answered | 87 (17.4%): security_incident 26, compliance_request 26, feature_request 20, unclear_request 15. Every one is labelled escalate. | `labels.must_not_auto_respond` | The safe set is defined by intent, which makes it enforceable with a rule. |

---

## 3. Where the time actually goes

The tickets carry no agent-hours. The nearest measure is `resolution_time_minutes`, the time from arrival to resolution. It includes waiting as well as working, so it is used here as a proxy for effort, not as a measurement of it. Total across the sample: 210,849 minutes.

| ID | Ticket category | Share of volume | Estimated share of effort (resolution minutes) | Why the two differ | Evidence for your estimate |
|---|---|---|---|---|---|
| S3-R1 | security_incident | 5.2% | 9.7% | Always escalated; median 734 minutes. | By intent |
| S3-R2 | compliance_request | 5.2% | 8.4% | Always escalated; 42.3% repeat; CSAT 2.35. | By intent |
| S3-R3 | feature_request | 4.0% | 6.9% | No article exists; always escalated; half come back (50.0% repeat). | By intent |
| S3-R4 | unclear_request | 3.0% | 3.7% | Always escalated; median 437 minutes. | By intent |
| S3-R5 | Four never-auto intents together (rows 1 to 4) | 17.4% | 28.7% | Small share of volume, large share of time. These need people, and they are the part of the job people should be doing. | Sum of rows 1 to 4 |
| S3-R6 | data_residency, performance_degradation, database_issue, deployment_failure | 21.0% | 24.8% | Mostly answerable (69% to 74%) but escalated 59% to 73% of the time; medians 319 to 482 minutes. These are the "answer exists but nobody was confident" tickets. | By intent |
| S3-R7 | rate_limit, onboarding, sso_configuration, api_key_issue, quota_or_overage, account_access, data_export | 30.6% | 17.7% | Highly answerable (67% to 93%), medians 35 to 47 minutes. Quick for agents and ideal for automation. | By intent |
| S3-R8 | Everything not answerable from documentation | 28.6% | Not separable by intent; median 750 minutes against 48 for answerable tickets | Every one of these is escalated, and they take 15 times as long. | Answerable analysis |

### The steps an agent takes on a typical ticket

Reconstructed from Sofia's transcript (S1-R2). Times are her own estimates where she gave them; where she did not, the cell says so.

| ID | Step | What the agent does | Roughly how long | Could this be automated? Say why or why not |
|---|---|---|---|---|
| S3-S1 | 1 | Opens the queue and sorts by age to find tickets close to breaching. | Not stated; repeated every morning across 40 to 70 tickets. | Yes. Ordering by urgency and type is mechanical, although urgency proved hard to predict from text (see the PRD revision). |
| S3-S2 | 2 | Reads the ticket and works out what is being asked; longer for non-fluent customers. | Not stated separately. | Partly. Classifying the intent is automatable with a confidence; understanding an ambiguous ticket is not. |
| S3-S3 | 3 | Looks for the answer, usually in a personal file of past replies because documentation search fails. | The bulk of the 4 to 5 minutes on a familiar ticket. | Yes. Searching the reviewed documentation by meaning removes the dependence on unreviewed personal files (S1-R3). |
| S3-S4 | 4 | Writes the reply. | Part of the 4 to 5 minutes. | Yes for answerable tickets, provided every sentence is traceable to an article. |
| S3-S5 | 5 | Decides to send or escalate; escalates if unsure or if the ticket is about security. | Up to 40 minutes on an unusual ticket before escalating. | The rule part (security always escalates) is automatable. The judgement part should become a measured threshold with a written reason. |
| S3-S6 | 6 | Forwards the escalation with no summary. | Not stated; the cost lands on tier two (S1-R3). | Yes. A briefing with likely topic, relevant articles and what was uncertain can be generated without a model. |

---

## 4. What the client counts as success

| ID | Measure | Who watches it | Current value | What they would call success | How confident are you in this? |
|---|---|---|---|---|---|
| S4-R1 | Time to first reply | Marcus reports it to the executive team; it is in the service agreement | 8 to 12 hours (Marcus); median resolution 214 minutes in the data | Under 2 hours (agreement); brief target under 5 minutes | Medium. The data has resolution time, not first-reply time. |
| S4-R2 | First contact resolution | Marcus, and he says it is the one he cares about most | 42% (Marcus); 43.8% (S2-R5) | 65% (benchmark Marcus quotes); brief target 60% | High; directly in the history block. |
| S4-R3 | Customer satisfaction | Executive team; renewals | 3.2 (Marcus); 2.97 (S2-R6) | 4.0 to 4.2 | Medium; no live customers, so any new figure is a proxy. |
| S4-R4 | Escalation rate | Marcus | 58% (brief); 56.2% (S2-R5) | 30% or lower | High. |
| S4-R5 | Repeat contacts | Nobody | 21.6% (S2-R12) | Halved | High for the baseline; cannot be measured offline for the new system. |
| S4-R6 | Agent workload and attrition | Marcus; two agents left last quarter | Not in the data | Stable team | Low; no data. |
| S4-R7 | Wrong answers sent | Marcus, Ravi | Not measured | None that a customer would screenshot | Low; requires human review. |

### The sentence test

| Prompt | Your answer |
|---|---|
| This project will have been worth doing if, within three months of launch, ... | first contact resolution rises from 43.8% towards 60%, mainly by answering the 357 in 500 tickets that the documentation already covers, without a single automated answer to the 87 in 500 tickets that must always reach a person. |
| We will know it did not work if we see ... | repeat contacts rise above the 21.6% baseline, or any security, compliance, feature or unclear request answered automatically, or enterprise outcomes falling below the 37.3% first contact resolution they already get. |
| The measure the client will actually be judged on internally is ... | time to first reply, because it is the figure in the service agreement that Marcus reports to the executive team, even though he says first contact resolution is the one he cares about. |

---

## 5. Data, constraints and risk

| ID | Data source | What it contains | Quality and gaps | Access constraints | Private data present? |
|---|---|---|---|---|---|
| S5-R1 | Support tickets | Channel, subject, body, timestamps, customer id, name, tier, region, fluency, labels, history | Chat tickets have no subject (155 of 500). Subjects do not always match bodies. Urgency labels are not reliably reflected in the wording. | Use freely for development; the hidden set must not be tuned against. | Yes: customer names and ids. Must never appear in an outbound reply. |
| S5-R2 | Documentation | 29 articles, each with Symptoms, Common causes, Resolution, Notes | Reviewed on a rotation; all show `last_reviewed_days_ago` = 0 in this snapshot. No articles for feature requests, roadmap or novel incidents (S1-R4). | Use freely. | No. |
| S5-R3 | Past resolutions | 200 reference answers from senior agents, with must-mention and must-not-claim lists | Written for development tickets only. Every one forbids claiming a refund, a fix on CloudServe's side or a fix date. | Use for comparison, not as a source of answers. | No. |
| S5-R4 | Agents' private answer files | Unknown; described by Sofia and Daniel | Unreviewed and partly out of date (S1-R3). | Not available and should not be used. | Unknown. |
| S5-R5 | Customer records (account state, open incidents) | Not provided | The labels escalate some tickets whose wording is identical to answered ones; the deciding fact is probably account state that the system cannot see. | Not available. | Yes, if it existed. |

### Initial risk register

| ID | What could go wrong | How likely | How bad | Who it affects | First thought on preventing it |
|---|---|---|---|---|---|
| S5-K1 | The system answers confidently and incorrectly | Medium | High | Customers, and tier one who handle the follow-up (S1-R2) | Answer only from retrieved articles, cite every sentence, block unsupported sentences, escalate below a measured confidence. |
| S5-K2 | Private information appears in a reply | Low | High | The customer whose data leaks | Scan every outbound reply and block on any match. Never redact and send. |
| S5-K3 | Some customers get consistently worse answers | Medium | Medium | Non-fluent customers, enterprise customers | Measure outcomes by fluency, tier, region and channel on every evaluation run. |
| S5-K4 | The documentation the system relies on goes out of date | Medium | High | Every customer who receives an automated answer | Answer only from the 29 reviewed articles, name the article in every answer so errors can be traced (S1-R4). |
| S5-K5 | A customer's text is treated as an instruction | Medium | High | All customers | Keep ticket text separate from instructions and block instruction-like tickets before any model call. |
| S5-K6 | The system promises a refund, a fix or a date | Medium | High | CloudServe contractually (S1-R3) | Block any reply that makes a commitment. |
| S5-K7 | The model provider is unavailable | High on a free tier | Medium | Customers waiting | Escalate with a briefing when the provider fails; never stop the queue. |

---

## 6. The problem statement

| ID | Element | Your statement | Which section and row supports it |
|---|---|---|---|
| S6-R1 | What the client asked for | A chatbot that answers the easy tickets so agents can handle the hard ones. | S1-R1 |
| S6-R2 | What the evidence suggests they actually need | A way to get the answer that already exists in their own documentation to the customer, or to the agent, quickly and with its source attached. | S2-R8, S1-R2, S1-R4 |
| S6-R3 | The gap between those two | A chatbot is a channel. The failure is not a missing channel or missing answers; it is that answers cannot be found, so agents either rewrite them from memory or escalate tickets they could have closed. | S2-R9, S1-D1, S1-R4 |
| S6-R4 | Who is affected and how | Customers wait a median of 214 minutes, longest when the issue is urgent. Tier one spends its time searching and rewriting. Tier two spends half its time on tickets that did not need it, and starts each one with no context. Enterprise customers get the slowest service of any tier. | S2-R4, S2-R5, S1-R3, S2-R9, S2-R11 |
| S6-R5 | What will change if this is solved | Most answerable tickets get a correct, cited answer in seconds. Tickets that need a person arrive with the relevant article and a statement of what was uncertain. Agents spend their time on security, compliance and genuinely new problems. | S3-R5, S3-R7, S1-R3 |
| S6-R6 | What is explicitly not in scope | Answering security, compliance, feature or unclear requests automatically; making commitments about refunds, fixes or dates; learning from agents' private answer files; replacing the agents. | S2-R15, S1-R3, S5-R4 |

### The one paragraph version

> Seven in ten of CloudServe's support tickets ask something their own help articles already answer, yet four in ten of those still end up passed to a senior engineer, and customers wait hours either way. The answers exist; the people who need them cannot find them. Agents search a tool that only matches titles, fall back on private notes that are sometimes out of date, and escalate when they are not sure, so senior engineers spend half their time on questions that needed a link and two sentences, and start every one of them without knowing what was already tried. What CloudServe needs is not another channel for customers to ask on, but a reliable way to put the right, reviewed answer in front of the customer or the agent at the moment the ticket arrives, and to hand everything else to a person with the context already attached.

### Checking the statement against each transcript

The statement was read back against each of the five transcripts. It was not tested with a real person, because the stakeholders are fictional.

- **Marcus** would recognise the waiting and the escalations. He might object to "not another channel", since he asked for one; the evidence in S2-R9 is the answer to that objection.
- **Sofia** would recognise the search problem and the private files in her own words.
- **Daniel** would recognise "half their time on questions that needed a link and two sentences" and the missing context.
- **Ines** would recognise the title-matching search and the preference for reviewed articles.
- **Ravi** would recognise the wait and the fact that the answer was in the documentation all along.

The statement goes further than any one of them: none of the five connected the search failure (Ines) to the escalation load (Daniel) and to the waiting time (Ravi, Marcus).

### Open questions carried into the PRD

| ID | Question | Why it cannot be answered here |
|---|---|---|
| S6-Q1 | Why are some tickets labelled escalate when tickets with identical wording are labelled answer? | The deciding fact (account state, an open incident) is not in the data (S5-R5). |
| S6-Q2 | What do customers receive while they wait today? | Not in the transcripts or the data (S1-N5). |
| S6-Q3 | How many agent hours, as opposed to elapsed minutes, does each ticket type take? | The data records resolution time only (Section 3). |
