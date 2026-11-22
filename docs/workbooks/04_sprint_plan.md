# Stage Four: Sprint Plan

| Field | Value |
|---|---|
| Author | Swapnil Padhi |
| Working arrangement | Individual, alongside a full-time job, with an AI coding assistant (Claude Code) doing most of the typing under my direction |

This plan records what actually happened. The pack assumes three weeks of dedicated time; I did not have that. The work was compressed into three working sessions on 17, 18 and 22 November 2026, so the "week two" and "week three" plans below are mapped onto those dates rather than onto calendar weeks.

## 1. Capacity

| Week | Hours realistically available | Other commitments that week | Days you cannot work |
|---|---|---|---|
| Week of 16 Nov | About 4 hours (one evening session on 17 Nov, a short one on 18 Nov) | Full-time job, company delivery deadline | Weekdays during working hours |
| Week of 23 Nov (started 22 Nov) | About 2–3 hours on 22 Nov, plus video recording time | Same company deadline | Most of the week |
| Remaining | Recording the video and final review only | Full-time job | — |

**On working alone.** Blockers were written into the session as they came up (dependency pins that would not install on Python 3.15, free-model rate limits, a stalled validation run) and either worked around the same day or recorded in the revision log.

## 2. The backlog

| ID | Item | Est. hours | Priority | Depends on | Definition of done |
|---|---|---|---|---|---|
| B-01 | Environment and dependency setup | 1.0 | Must | — | Python 3.11 venv; pinned `requirements.txt` installs from a clean copy; one real model call returns text |
| B-02 | Data loading and normalisation | 1.0 | Must | B-01 | `python -m src.ingest data/development_tickets.json` prints one normalised ticket per channel; 500 dev and 80 validation tickets read with zero problems; ingest tests pass |
| B-03 | Document chunking and embedding | 1.0 | Must | B-02 | Two chunking strategies compared on labelled article hit rate; per-section chunking chosen and recorded |
| B-04 | Vector store and retrieval | 1.0 | Must | B-03 | Chroma index builds itself on first use; known question returns the right article; irrelevant text returns nothing; ids resolve to the corpus |
| B-05 | Evaluation harness | 2.0 | Must | B-02 | `python -m evaluation.harness --input X --output Y` processes any file, never stops on a bad ticket, writes results, decision log and metrics report |
| B-06 | Intent and urgency classifier | 1.5 | Must | B-02 | Cross-validated accuracy and calibration recorded; confidence within 5 points of observed accuracy; fallback instead of exceptions |
| B-07 | Routing logic and thresholds | 1.5 | Must | B-06 | Thresholds chosen from `evaluation/tune.py`; same input gives same route; zero never-auto tickets answered in cross-validation |
| B-08 | Answer generation with citations | 2.0 | Must | B-04 | Prompt in `prompts/`; JSON reply parsed; every sentence cited; provider failure escalates |
| B-09 | Guardrails and validation | 2.0 | Must | B-08 | Five guardrails run on every ticket/draft; an engineered ticket is blocked; guardrail tests pass |
| B-10 | Decision logging | 1.0 | Must | B-07 | Every stage writes a row; outcome and routing counts reconcile with tickets processed |
| B-11 | First full unattended run over the evaluation set (THE GATE) | 1.0 | Must | B-05, B-09 | 80 validation tickets processed in one run with no intervention; metrics report produced; log reconciles |
| B-12 | Monitoring and dashboards | 1.0 | Should | B-10 | `/metrics` exposes Prometheus counters; Prometheus config and Grafana dashboard JSON committed |
| B-13 | Continuous integration pipeline | 0.5 | Must | B-11 | GitHub Actions runs the tests and a keyless harness run on every push, and passes |
| B-14 | Fairness audit | 1.0 | Must | B-11 | Metrics report segments by tier, fluency, region, channel and length; gaps reported against the 5-point limit |
| B-15 | Report, video and submission package | 6.0 | Must | all | Report PDF, five workbooks, effort log, video and source code in the four-folder archive |

## 3. Build plan in detail (the "week two" plan, mapped to the real sessions)

| Day | What will be finished by the end of the day | Hours | Risk to this |
|---|---|---|---|
| 17 Nov 2026 | Plan; B-01 to B-11: ingest, retrieval, classifier, routing, generation, guardrails, decision log, harness, tests, README; first full unattended run over the 80 validation tickets | ~3.5 | Dependency pins from the pack do not install on this machine's Python 3.15; model provider rate limits during the full run |
| 18 Nov 2026 | Demo web page on the API; B-12 and B-13; repository pushed to GitHub; CI green | ~1.0 | CI environment differs from the local one (embedding model download, no key) |

## 4. Finishing plan in detail (the "week three" plan, mapped to the real sessions)

| Day | What will be finished by the end of the day | Hours | Risk to this |
|---|---|---|---|
| 22 Nov 2026 | Switch to a free model tier and rerun validation; discovery analysis script; B-14 write-up; workbooks, report draft and video script | ~3.0 | Free models on OpenRouter rate-limit or return malformed output |
| After 22 Nov | Record the video (two takes), read through and sign the effort log, package the archive | ~3.0 | Company deadline leaves little time; the video cannot be done by anyone else |

## 5. What you will drop if you run out of time

| Item | Cut order | Consequence of cutting it | What you will say about it in the report |
|---|---|---|---|
| Live Prometheus and Grafana deployment | 1st to go (cut on 17 Nov, reinstated on 22 Nov) | Would have left only the config and `/metrics` endpoint | Not cut in the end: a Docker Compose stack was added and run on 22 Nov, with all seven panels showing live data (`docs/images/grafana_dashboard.png`) |
| Human-reviewed hallucination sample (50 answers, two assessors) | 2nd to go | Hallucination rate is not measured; only the automatic grounding guardrail and citation checks are reported | Hallucination rate is stated as not measured, with the judge prompt (PR-03) ready for the review |
| Improving the urgency model | 3rd to go | Urgency stays near the majority-class baseline and is not used for routing | Urgency is reported with its real accuracy and excluded from routing decisions |
| Model-written escalation summary | 4th to go | Briefings use the ticket text as the summary | The briefing is template-built so it still works when the model is down; a written summary is future work |

## 6. Daily check-in record

| Date | Finished since yesterday | Doing today | Blocked by |
|---|---|---|---|
| 17 Nov 2026 | Read the pack: brief, build specification, evaluation and governance frameworks, setup guide, dataset guide, interviews | Plan; build the whole pipeline; first unattended run | Pack's pinned dependencies do not install on Python 3.15 (worked around with a Python 3.11 venv and current pins); one ticket took 48 s during the first run because of a provider stall (run still completed) |
| 18 Nov 2026 | Full pipeline, 88 tests, first unattended validation run (80 tickets, log reconciles) | Demo page, GitHub repository, CI | Nothing |
| 22 Nov 2026 | Demo page, 90 tests, CI passed on GitHub | Move to a free model tier; discovery figures script; workbooks and report | `llama-3.1-8b-instruct` is not free on OpenRouter; free Gemma models returned 429 on every call; Nemotron replies truncated at 700 tokens (raised to 1500) |
