# Effort Log

What I worked on, and how long it took.

> **How to read this log.** This project was built with an AI coding assistant (Claude Code) doing most of the code and document drafting under my direction and review. The hours below are therefore hours of supervised, AI-assisted work, not hours of typing every line by hand, and they are much lower than the pack's three-week profile. Where the exact time is not known, the figure is an approximation from session timestamps and is marked "≈". Nothing below is reconstructed from memory beyond those timestamps.

## 1. Your details

| Field | Value |
|---|---|
| Full name | Swapnil Padhi |
| Project start date | 17 Nov 2026 |
| Target submission date | 13 September (date in the pack); actual submission date to be confirmed |
| Hours available per week | About 3–4, alongside a full-time job |

## 2. Summary of hours by stage

| Stage | Planned hours | Actual hours | Difference | Why the difference |
|---|---|---|---|---|
| 1. Discovery | 3.0 | ≈ 1.0 | −2.0 | Read the pack and interviews once and counted the data with scripts; discovery figures script written on 22 Nov |
| 2. Requirements | 2.0 | ≈ 0.5 | −1.5 | Requirements came straight from the evidence and were written as the plan; formal PRD written up on 22 Nov |
| 3. Prompt library | 1.0 | ≈ 0.3 | −0.7 | Only one build prompt runs in the system |
| 4. Sprint plan | 0.5 | ≈ 0.2 | −0.3 | Small backlog, one person |
| 5. Build and revision | 15.0 | ≈ 3.0 | −12.0 | AI-assisted build; most time went on measuring thresholds, the unattended run and debugging the free-model switch |
| 6. Report, video, packaging | 6.0 | ≈ 1.5 so far | open | Documents drafted on 22 Nov; video recording and final packaging still to do |
| Total | 27.5 | ≈ 6.5 so far | | |

## 3. Week one: daily entries (week of 16 Nov)

| Date | Task | Stage | Hours | What it produced | Blocked by anything? |
|---|---|---|---|---|---|
| 17 Nov 2026 | Read the brief, build specification, evaluation and governance frameworks, setup and dataset guides, five interviews | 1 | ≈ 0.5 | Notes on the gate, the twelve criteria and the interview disagreements | No |
| 17 Nov 2026 | Count the ticket data: answerable share, routing labels by intent, fairness segments | 1 | ≈ 0.3 | 71% answerable; four never-auto intents; 155 chat tickets with no subject | No |
| 17 Nov 2026 | Write the build plan (problem framing, components, thresholds to measure) | 2 | ≈ 0.3 | Plan v2, which served as requirements v1 | No |
| 17 Nov 2026 | Repo, Python 3.11 environment, ingest module and 12 tests | 5 | ≈ 0.3 | `src/ingest.py`; all 580 tickets normalise cleanly | Pack pins do not install on Python 3.15; used 3.11 and current pins |
| 17 Nov 2026 | Chunking experiments; retrieval with Chroma | 5 | ≈ 0.4 | Per-section chunking chosen (89.6% vs 87.4% first-rank hit) | No |
| 17 Nov 2026 | Classifier, threshold tuning script, routing rules | 5 | ≈ 0.4 | `evaluation/tune.py`; thresholds 0.80 / 0.10 / 0.40 | No |
| 17 Nov 2026 | Generation prompt, guardrails, decision log, LangGraph pipeline | 5 | ≈ 0.5 | Full pipeline; smoke test on five tickets | `deepseek-chat` bare-string reply; added repair turn |
| 17 Nov 2026 | Harness, metrics report, first full unattended validation run | 5 | ≈ 0.5 (+ run time) | 80 tickets, log reconciles, metrics report | One ticket stalled 48 s on the provider; run completed |
| 17 Nov 2026 | Tests (88), API, CI and monitoring config, README, decisions and architecture docs; clean-copy install test | 5 | ≈ 0.5 | Clean copy installs and passes; keyless run finishes | No |
| 18 Nov 2026 | Demo web page on the API, two more tests, Mermaid architecture diagram | 5 | ≈ 0.5 | `src/static/index.html`; 90 tests | No |
| 18 Nov 2026 | Secret scan, first commit, private GitHub repository, CI | 6 | ≈ 0.2 | `swapnil18800/cloudserve-support-triage`; CI passed | No |

## 4. Week two: daily entries (week of 23 Nov, starting 22 Nov)

| Date | Task | Stage | Hours | What it produced | Blocked by anything? |
|---|---|---|---|---|---|
| 22 Nov 2026 | Read the submission guide, start-here and all workbook templates | 6 | ≈ 0.3 | Submission checklist and folder layout | No |
| 22 Nov 2026 | Switch to a free OpenRouter model; trial three free models; full validation rerun | 5 | ≈ 0.5 | `nvidia/nemotron-3.5-super-vl:free`, reply limit 1500 | Gemma free models 429 on every call; Nemotron truncated at 700 tokens |
| 22 Nov 2026 | Discovery figures script | 1 | ≈ 0.2 | `evaluation/discovery.py` | No |
| 22 Nov 2026 | Workbooks, revision log, prompt register, report draft, video script | 2, 3, 4, 6 | ≈ 1.0 | Documents in `docs/` | No |
| _To fill_ | Record video (two takes) | 6 | | | |
| _To fill_ | Read through report and workbooks, sign this log, package archive | 6 | | | |

## 5. Week three: daily entries

| Date | Task | Stage | Hours | What it produced | Blocked by anything? |
|---|---|---|---|---|---|
| _To fill_ | | | | | |

## 6. Estimates against reality

| Item | Estimated hours | Actual hours | Why the difference |
|---|---|---|---|
| B-05 Evaluation harness and metrics | 2.0 | ≈ 0.5 | AI-assisted; the metrics definitions were already given in the evaluation framework |
| B-07 Routing and thresholds | 1.5 | ≈ 0.4 | The tuning script answered the threshold question directly; the label ceiling was the surprise |
| B-08 Answer generation | 2.0 | ≈ 0.6 across two days | Format failures and the free-model switch added work after the first version worked |
| B-09 Guardrails | 2.0 | ≈ 0.4 | Patterns came from the `must_not_claim` lists; one false block needed a fix later |
| B-15 Report, video, packaging | 6.0 | open | Video not yet recorded |

## 7. Where the time went unexpectedly

| Question | Your answer |
|---|---|
| Which task took far longer than you expected, and why? | Getting a free model to work. The setup guide's default model is not free on OpenRouter, the free Gemma models were rate-limited on every call, and the model that worked truncated its replies until the token limit was raised. None of that showed up while building on a paid model. |
| Which task was easier than you expected, and why? | Intent classification. A small embedding-plus-logistic-regression model reached 99.8% cross-validated accuracy, because the tickets are highly repetitive (215 distinct bodies in 500 tickets). |
| What would you allocate differently if you started again on Monday? | I would test the free model on day one and start the human review of answers as soon as the first unattended run finished. |
| What did you spend time on that turned out not to matter? | An intent-based re-ranking bonus for retrieval. It raised the labelled hit rate to 94% but would have made answers worse, so it was dropped. |

## 8. Declaration

Sign to confirm that this record is an accurate account of your own work on this project.

| Full name | Signature | Date | Total hours recorded |
|---|---|---|---|
| | | | |
