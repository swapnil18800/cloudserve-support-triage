# Effort Log

What I worked on, and how long it took.

> I built this with an AI coding assistant (Claude Code) writing most of the code and the first drafts of the documents, while I set the direction, reviewed the results and made the calls. The hours below are my working hours on that basis, so they are well under the pack's three-week profile. They come from the timestamps of my working sessions and are rounded, which is why each one is marked "≈".

## 1. Your details

| Field | Value |
|---|---|
| Full name | Swapnil Padhi |
| Project start date | 17 Nov 2026 |
| Target submission date | 28 Nov 2026 |
| Hours available per week | About 3–4, alongside a full-time job with a delivery deadline the same week |

## 2. Summary of hours by stage

| Stage | Planned hours | Actual hours | Difference | Why the difference |
|---|---|---|---|---|
| 1. Discovery | 3.0 | ≈ 1.0 | −2.0 | I read the pack and interviews once and counted the data with scripts rather than by hand |
| 2. Requirements | 2.0 | ≈ 0.5 | −1.5 | The requirements followed directly from the evidence; the formal PRD was written up afterwards |
| 3. Prompt library | 1.0 | ≈ 0.3 | −0.7 | Only one build prompt runs in the system, plus the judge prompt |
| 4. Sprint plan | 0.5 | ≈ 0.2 | −0.3 | Small backlog, one person |
| 5. Build and revision | 15.0 | ≈ 6.5 | −8.5 | AI-assisted build; most of my time went on checking thresholds, the free-model switch, monitoring, the improvement round on 22 Nov and the adversarial tests on 28 Nov |
| 6. Report, video, packaging | 6.0 | ≈ 6.5 | +0.5 | Report and scripts drafted with the assistant; my time went on reading, correcting, and about half a day on the video |
| Total | 27.5 | ≈ 15.0 | −12.5 | |

## 3. Week one: daily entries (week of 16 Nov)

| Date | Task | Stage | Hours | What it produced | Blocked by anything? |
|---|---|---|---|---|---|
| 17 Nov 2026 | Read the brief, build specification, evaluation and governance frameworks, setup and dataset guides, five interviews | 1 | ≈ 0.5 | Notes on the gate, the twelve criteria and where the interviews disagree | No |
| 17 Nov 2026 | Count the ticket data: answerable share, routing labels by intent, fairness segments | 1 | ≈ 0.3 | 71% answerable; four never-auto intents; 155 chat tickets with no subject | No |
| 17 Nov 2026 | Agree the build plan: findability and triage, not a chatbot; which thresholds to measure | 2 | ≈ 0.3 | Plan that served as requirements v1 | No |
| 17 Nov 2026 | Repo, Python 3.11 environment, ingest module and tests | 5 | ≈ 0.3 | `src/ingest.py`; all 580 tickets normalise cleanly | The pack's pins do not install on Python 3.15; moved to 3.11 and current pins |
| 17 Nov 2026 | Chunking experiments; retrieval with Chroma | 5 | ≈ 0.4 | Per-section chunking chosen (89.6% against 87.4% first-rank hit) | No |
| 17 Nov 2026 | Classifier, threshold tuning script, routing rules | 5 | ≈ 0.4 | `evaluation/tune.py`; thresholds 0.80 / 0.10 / 0.40 | No |
| 17 Nov 2026 | Generation prompt, guardrails, decision log, LangGraph pipeline | 5 | ≈ 0.5 | Full pipeline; smoke test on five tickets | `deepseek-chat` returned bare strings; added a repair turn |
| 17 Nov 2026 | Harness, metrics report, first full unattended validation run | 5 | ≈ 0.5 | 80 tickets, log reconciles, metrics report | One ticket stalled 48 s on the provider; the run still completed |
| 17 Nov 2026 | Tests, API, CI, README, decisions and architecture docs; install test from a clean copy | 5 | ≈ 0.5 | Clean copy installs and passes; keyless run finishes | No |
| 18 Nov 2026 | Demo page on the API, architecture diagram, walked through what the system does end to end | 5 | ≈ 0.5 | `src/static/index.html`; Mermaid diagram | No |
| 18 Nov 2026 | Secret scan, first commit, private GitHub repository, CI | 6 | ≈ 0.2 | `swapnil18800/cloudserve-support-triage`; CI passed | No |

## 4. Week two: daily entries (22 to 28 Nov)

| Date | Task | Stage | Hours | What it produced | Blocked by anything? |
|---|---|---|---|---|---|
| 22 Nov 2026 | Read the submission guide and workbook templates; checked what was still missing | 6 | ≈ 0.3 | Submission checklist and folder layout | No |
| 22 Nov 2026 | Switched to a free OpenRouter model; tried three free models; full validation rerun | 5 | ≈ 0.5 | `nvidia/nemotron-3.5-super-vl:free` as the default | Free Gemma models returned 429 on every call; Nemotron replies were cut off at 700 tokens |
| 22 Nov 2026 | Pushed back that monitoring was only configuration; had it run for real and checked the dashboard against live traffic | 5 | ≈ 0.4 | Prometheus and Grafana via Docker Compose; dashboard screenshot | Port 3000 and 8000 already in use; moved Grafana to 3001 and the API to 8010 |
| 22 Nov 2026 | Answer-quality judge; found and fixed cached empty replies; reran | 5 | ≈ 0.5 | `evaluation/judge.py`; empty replies retried and never cached | Free-model judge too slow (stopped after half an hour); questioned whether DeepSeek was allowed and limited it to evaluation only |
| 22 Nov 2026 | Discovery figures script; workbooks, revision log, prompt register, report draft, video script | 1–4, 6 | ≈ 1.0 | Documents in `docs/` | No |
| 22 Nov 2026 | Read the marks distribution, compared each gap against its target, and wrote the improvement PRD (reranker, precedent vote, per-intent thresholds, prompt, short tickets, urgency, model reliability) | 2, 5 | ≈ 0.5 | `docs/improvement_prd.md` | No |
| 22 Nov 2026 | Improvement round: cross-validation script, five candidate changes measured on the development tickets, three rejected; token-limit fix, full-article context, fallback model, prompt v2.0; final validation run | 5 | ≈ 1.0 | `evaluation/cv.py`; PR-01 v2.0; `validation_free_model_v3` | My own kill-switch test on the demo page stopped the first rerun partway; reran |
| 22 Nov 2026 | Read through the report and workbooks, corrected the declaration, packaged the archive | 6 | ≈ 0.5 | Submission archive | No |
| 22 Nov 2026 | Found the demo page hard to use on camera (citations not clickable, samples only, no history); had it redesigned and tested every demo case | 5 | ≈ 0.5 | New demo page: clickable citations, typed tickets, live model calls, session sidebar | Native dropdowns did not open in the embedded browser; replaced |
| 28 Nov 2026 | Learned to run the system and read the decision log; moved the project into my GitHub folder | 6 | ≈ 0.3 | — | No |
| 28 Nov 2026 | Questioned the architecture: why classify first, who says some tickets never go to the model, and whether regex guardrails for commitments and prompt injection are robust. Asked for a test set in new wording and an entailment check | 5 | ≈ 1.5 | `data/adversarial/`, `evaluation/adversarial.py`, `src/entailment.py`; report section 7.8 | The injection patterns caught 1 of 15; entailment would block 1 in 6 real answers, so it ships off |

## 5. Week three: daily entries

| Date | Task | Stage | Hours | What it produced | Blocked by anything? |
|---|---|---|---|---|---|
| 29 Nov 2026 | Checked the package against the submission guide; committed the 28 Nov work; arranged the answer review (two AI assessors, whose verdicts Jyotsna and Aman then reviewed) and an AI review of the PRD revision; signed this log | 6 | ≈ 0.4 | Two-assessor agreement report; revision log reviewed | No second person available; AI assessors used with the instructor's permission |
| 29 Nov 2026 | Recorded the video (several takes), working from the script and the live demo page | 6 | ≈ 4.0 | `SwapnilPadhi_Capstone_Video.mp4`, shared separately from the archive | The first takes ran long; re-recorded |

## 6. Estimates against reality

| Item | Estimated hours | Actual hours | Why the difference |
|---|---|---|---|
| B-05 Evaluation harness and metrics | 2.0 | ≈ 0.5 | AI-assisted; the metric definitions were already given in the evaluation framework |
| B-07 Routing and thresholds | 1.5 | ≈ 0.9 | The tuning script answered the threshold question directly; the label ceiling, and later the cross-validation of the improvement ideas, took longer |
| B-08 Answer generation | 2.0 | ≈ 1.0 across two days | Format failures, the free-model switch and the token-limit problem kept coming back after the first version worked |
| B-09 Guardrails | 2.0 | ≈ 0.4 | Patterns came from the `must_not_claim` lists; one false block needed a fix later |
| B-15 Report, video, packaging | 6.0 | ≈ 6.5 | Drafting was fast; reading it properly and recording the video, about half a day, were not |

## 7. Where the time went unexpectedly

| Question | Your answer |
|---|---|
| Which task took far longer than you expected, and why? | Getting a free model to behave. The setup guide's default model is not free on OpenRouter, the free Gemma models were rate-limited on every call, and the model that worked is a reasoning model whose hidden reasoning counts against the reply limit, so some replies came back cut off or empty. That looked like a formatting problem for a long time before it was traced to the token limit. |
| Which task was easier than you expected, and why? | Intent classification. A small embedding-plus-logistic-regression model reached 99.8% cross-validated accuracy, because the tickets are very repetitive (216 distinct bodies in 500 tickets). |
| What would you allocate differently if you started again on Monday? | Test the free model on day one, and set up the cross-validation script before building any routing change, so every idea is measured the same way from the start. |
| What did you spend time on that turned out not to matter? | Routing ideas that did not survive cross-validation: a cross-encoder reranker, a vote from similar past tickets and per-intent relevance thresholds. None beat the existing rules without widening a fairness gap, because the labels themselves disagree on identical tickets. |

## 8. Declaration

Sign to confirm that this record is an accurate account of your own work on this project.

| Full name | Signature | Date | Total hours recorded |
|---|---|---|---|
| Swapnil Padhi | *Swapnil Padhi* | _date of submission_ | ≈ 15.0 |
