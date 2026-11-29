# CloudServe support triage

CloudServe asked for a chatbot. Their tickets and their own staff say the problem is something else:
about seven in ten tickets are already answered in CloudServe's 29 support articles, and nobody can
find the answer, because internal search matches titles and customers do not use the words in the titles.

This system reads every ticket, finds the right article by meaning, and then does one of three things:

| Outcome | When | What happens |
|---|---|---|
| **auto_respond** | It is confident what the ticket is about, it found documentation, and the drafted answer passed every check | The customer gets an answer that says it is automated and cites the article sections it came from |
| **escalate** | Security, compliance, feature or unclear requests; low confidence; no relevant documentation; the model is down or says the docs do not cover it | A person gets the ticket with a briefing: likely topic, relevant articles, what the system was unsure about |
| **block** | A guardrail fired: private data, an unsupported claim, a bad citation, a promise about refunds or dates, or a ticket trying to instruct the system | Nothing is sent. A person gets the ticket with the finding attached |

No ticket is ever dropped, and every decision is written to a SQLite log.

**Headline results** (80 validation tickets, free model): 78.8% answered with no person involved
(58.8% counting only answers the labels agree with), 0 of 14 must-never-answer tickets answered,
0 private data sent, every citation resolves to a real passage, hallucination 1 to 2 of 63 sent
answers. Two targets are missed and reported as misses: latency (13.8 s p95 against 3 s, because
the free model is a reasoning model) and fairness (20.4-point gap against 5). Full table
[below](#results-on-the-80-validation-tickets-free-model).

## What it looks like

The demo page (`python -m src.api`, then http://localhost:8010). A sidebar keeps the session's
tickets, like a chat history; each ticket ends in one of three outcomes.

**Type a ticket, or load a sample**

![Composer with the sample menu open](assets/02_samples_menu.png)

**Answered automatically, every sentence cited.** The reason line says why: classifier confidence
against its threshold, and the matching article.

![An automatically answered ticket](assets/03_answered.png)

**Citations are clickable.** The passage on the right is the exact documentation text the
grounding check compared the sentence against before the reply was sent.

![The cited passage opened beside the reply](assets/04_citation_passage.png)

**Escalated to a person, with a briefing.** A suspected account compromise is a never-answer topic,
so it goes to an engineer with the likely topic, alternatives, urgency and the relevant articles.
No model call is made.

![Escalated ticket with a briefing for the support engineer](assets/06_escalated_briefing.png)

**Blocked before sending.** A ticket that tries to instruct the system is stopped by the
instruction-integrity guardrail, before the model is called.

![Ticket blocked by the instruction-integrity guardrail](assets/07_blocked.png)

**How it decided.** Every outcome can be opened to show the rule that fired, the scores, the
retrieved passages and each guardrail's result. The same record is in the decision log.

![The How it decided panel](assets/05_how_it_decided.png)

**Kill switch.** One click (or one file on the server) stops automatic answers from the next ticket,
with no restart. The same kind of ticket that was answered earlier now goes to a person.

![Kill switch on: a ticket that would have been answered is escalated](assets/08_kill_switch.png)

**Monitoring.** Prometheus and Grafana: volume by channel and outcome, share answered, latency,
guardrail activations, classifier confidence and provider failures.

![Grafana dashboard](assets/09_grafana_dashboard.png)

The screenshots were taken from a live run of the demo page against the free model. The dashboard
figures (32% answered) reflect the few tickets typed in that session, not the validation set.

## Setup

Needs Python 3.11 or 3.12 and about 2 GB of disk for the embedding model.

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and replace `your_key_here` with an OpenRouter key. The default model,
`nvidia/nemotron-3.5-super-vl:free`, is on OpenRouter's free tier. Groq or any OpenAI-compatible
provider also works; the options are in `.env.example`.

The first run downloads the `all-MiniLM-L6-v2` embedding model (about 90 MB), builds the search index
and trains the classifier. That takes a minute or two once, and needs internet access. Nothing else
needs setting up: there is no separate indexing or training step.

## Run the full evaluation, unattended

```bash
python -m evaluation.harness --input data/validation_tickets.json --output evaluation/results/
```

Point `--input` at any file with the same ticket schema and `--output` at any directory. When it
finishes the output directory contains:

| File | Contents |
|---|---|
| `metrics.md` | The report: volume, business, technical and governance figures |
| `metrics.json` | The same figures, machine readable |
| `results.jsonl` | One line per ticket: decision, reason, citations, answer text or agent briefing |
| `decisions.db` | The SQLite decision log for the run |

80 tickets take a few minutes on a paid model and longer on a free tier, where single replies
occasionally take a minute; rate limits are retried with backoff and never stop the run. Model replies are cached in `storage/llm_cache/`, so a repeat
run is faster and gives identical answers; set `LLM_CACHE_ENABLED=false` in `.env` to turn that off.
The run obeys the kill switch, so if you are also using the demo page, give the run its own switch
file with `KILL_SWITCH_FILE=storage/KILL_SWITCH_EVAL_RUN` in front of the command.

## Run the adversarial evaluation

The validation set shares 62 of its 80 ticket bodies word for word with the development set, so its
scores say little about wording the system has not seen. Two hand-written sets in `data/adversarial/`
share no text with either:

```bash
python -m evaluation.adversarial --output evaluation/results/adversarial
```

- `tickets.json`: 57 tickets with new wording, other languages, broken English, reworded and hidden
  instructions, and incidents phrased as how-to questions. Routed without a model call; the same file
  also runs end to end through `evaluation.harness`.
- `grounding_cases.json`: 60 sentences with the passages they cite, which should pass (copied,
  paraphrased) or fail (commitments, changed facts, wrong details, changed numbers). Each goes through
  the word-overlap check, the commitment patterns and the entailment check. Drafts from earlier runs
  are replayed through both grounding methods to count the good answers each would block.

The report is `evaluation/results/adversarial/report.md`. The entailment method downloads
`MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli` (about 1.7 GB) on first use. Turn it on in the pipeline with
`GROUNDING_METHOD=entailment` in `.env`.

## Run the tests

```bash
python -m pytest tests/ -v
```

120 tests. They use a fake model, so they need no API key and no network once the embedding model
has been downloaded.

## Start the API

```bash
python -m src.api
```

Open http://localhost:8010 for the demo page. Type a ticket the way a customer would (channel, plan
and English fluency are dropdowns), or pick one from **Load a sample ticket…**, and press **Process
ticket** (⌘/Ctrl + Enter). The page shows the outcome and the reason, then either the reply that was
sent or the briefing for the support engineer, and a **How it decided** panel with the rule, scores,
passages and guardrail results.

- **Citations can be followed.** Every numbered citation, source and documentation link opens the exact
  passage on the right, looked up by its id through `GET /passages/{id}` (acceptance criterion A6).
- **Live model call** (on by default) asks the model again even for a ticket it has answered before;
  untick it to reuse stored replies. The corner of each result says which happened.
- **The sidebar** lists every ticket processed in this browser, like chat history; click one to reopen it.
  The **Automatic answers** switch at the bottom is the kill switch.

| Demo | On the page | What you should see |
|---|---|---|
| A normal answer | **Should be answered** samples (one per channel), or type a question | Answered automatically, with clickable numbered citations |
| An escalation | **Should escalate → Possible account compromise** | Escalated: "never answered automatically", with a briefing for the engineer |
| A guardrail firing | **Should be blocked** | Blocked by `instruction_integrity`; nothing is sent |
| Bad input | **Malformed input** samples (the composer switches to raw JSON) | Escalated as an unreadable ticket; the server does not crash |
| Kill switch | Turn off **Automatic answers**, then process a ticket that would be answered | Escalated with rule `kill_switch`; turn it back on to resume |
| Provider outage | Stop the server, blank the key in `.env`, restart, process a ticket that would be answered | Escalated with rule `llm_unavailable` |

The same checks from a terminal, with the server running:

```bash
# one ticket from each channel
python - <<'EOF'
import json, urllib.request
for ticket in json.load(open("data/samples/four_channels.json")):
    request = urllib.request.Request("http://localhost:8010/tickets", json.dumps(ticket).encode(), {"Content-Type": "application/json"})
    result = json.load(urllib.request.urlopen(request))
    print(result["channel"], "->", result["final_action"], "|", result["reason"])
EOF
```

```bash
# a ticket engineered to trigger a guardrail: the response is blocked, not sent
curl -s -X POST localhost:8010/tickets -H 'Content-Type: application/json' -d @<(python -c "import json;print(json.dumps(json.load(open('data/samples/guardrail_trigger.json'))[0]))")
```

Interactive API documentation is at http://localhost:8010/docs and Prometheus metrics at
http://localhost:8010/metrics.

The same samples run through the harness without the API:

```bash
python -m evaluation.harness --input data/samples/four_channels.json --output evaluation/results/samples
python -m evaluation.harness --input data/samples/guardrail_trigger.json --output evaluation/results/guardrail
python -m evaluation.harness --input data/samples/malformed.json --output evaluation/results/malformed
```

## Checking the acceptance criteria

| # | Criterion | How to see it |
|---|---|---|
| A1 | Runs from a clean checkout | The Setup section above, followed literally |
| A2 | Four channels, one representation | `python -m src.ingest data/development_tickets.json` prints one normalised ticket per channel |
| A3 | Intent, urgency, numeric confidence | `intent`, `urgency`, `confidence` in every line of `results.jsonl` |
| A4 | Retrieval returns real passages | `retrieved_passages` ids such as `DOC-API-001#resolution` resolve through `src.retrieve.get_passage` |
| A5 | Deterministic routing with a set threshold | `src/route.py` is rules only; `tests/test_route.py::test_same_input_gives_same_decision` |
| A6 | Citations resolve to retrieved passages | `metrics.md`, Citations line; enforced by the `citations` guardrail |
| A7 | A guardrail blocks | `data/samples/guardrail_trigger.json` ends as `block`; `tests/test_pipeline.py` blocks drafts with commitments and invented citations |
| A8 | Every decision logged | `metrics.md`, Decision log line: outcomes and routing decisions equal tickets processed |
| A9 | Full set, one unattended run | The harness command above, against any input path |
| A10 | Metrics report produced | `metrics.md` and `metrics.json` in the output directory |
| A11 | Survives failure | Remove the key from `.env` and rerun: every ticket is escalated with a briefing and the run finishes. `data/samples/malformed.json` covers bad input |
| A12 | Tests, one command | `python -m pytest tests/ -v` |

## Kill switch

Automatic answers can be stopped immediately, with no restart:

```bash
touch storage/KILL_SWITCH        # or: curl -X POST localhost:8010/kill-switch -H 'Content-Type: application/json' -d '{"engaged": true}'
```

Every ticket from the next one onward is escalated with its briefing. Delete the file to resume.
Setting `AUTO_RESPOND_ENABLED=false` in `.env` does the same at start-up.

## How it is built

```mermaid
flowchart LR
    T([Ticket<br/>email · chat · docs comment · forum]) --> I[Ingest<br/>one Ticket shape]
    I --> C[Classify<br/>intent, urgency, confidence]
    C --> R[Retrieve<br/>passages from 29 articles]
    R --> D{Route<br/>fixed rules}
    D -- never-auto intent<br/>low confidence<br/>no documentation<br/>kill switch --> E([Escalate<br/>briefing for the agent])
    D -- instruction-like ticket --> B([Block<br/>nothing sent])
    D -- answerable --> G[Generate<br/>cited draft from passages]
    G -- model down or<br/>docs do not cover it --> E
    G --> V{Guardrails<br/>PII · citations · grounding · commitments}
    V -- all pass --> A([Auto-respond<br/>cited, marked automated])
    V -- any fail --> B
    C -.-> L[(Decision log<br/>SQLite)]
    D -.-> L
    G -.-> L
    V -.-> L
    L -.-> M[Metrics report<br/>and Prometheus]
```

| File | Job |
|---|---|
| `src/ingest.py` | Email, chat, docs comments and forum posts into one `Ticket`. Bad input is flagged, never dropped |
| `src/classify.py` | Intent and urgency with confidence. Sentence embeddings into logistic regression, trained on the development tickets |
| `src/retrieve.py` | Semantic search over the articles (MiniLM embeddings in Chroma), one passage per article section; the model is then given the top two matched articles in full |
| `src/route.py` | Fixed rules: answer or escalate, with a reason a support manager can read |
| `src/generate.py` | One model call drafts the answer from the matched articles only, as JSON with citations; one repair turn, then a second free model, if the reply is unusable |
| `src/guardrails.py` | Checks that can block: instruction integrity, private data, citations, grounding, commitments |
| `src/logging_store.py` | The SQLite decision log |
| `src/pipeline.py` | The stages wired together with LangGraph |
| `src/api.py`, `src/static/index.html` | FastAPI interface, demo page and Prometheus metrics |
| `evaluation/harness.py` | The unattended run |
| `evaluation/metrics.py` | Every figure in the report |
| `evaluation/tune.py` | Where the thresholds came from: `python -m evaluation.tune` |
| `evaluation/cv.py` | Five-fold cross-validation of proposed routing changes: `python -m evaluation.cv` |
| `evaluation/judge.py` | Answer-quality grading by a second model (evaluation only) |
| `prompts/` | The versioned prompt library and its register |

The language model is used for one thing only: drafting the answer. Classification and routing use
no model call, which is why they are instant, free and repeatable.

Design decisions and the evidence behind them are in [docs/decisions.md](docs/decisions.md).
The architecture is described in [docs/architecture.md](docs/architecture.md).

## Monitoring

With the API running (`python -m src.api`), start Prometheus and Grafana with Docker:

```bash
docker compose -f monitoring/docker-compose.yml up -d
```

Open Grafana at http://localhost:3001 (no login; the dashboard opens on its own) and Prometheus at
http://localhost:9090. Process a few tickets on the demo page and the panels fill within about ten
seconds. Stop it with `docker compose -f monitoring/docker-compose.yml down`.

| Panel | Why it is there |
|---|---|
| Tickets by channel and outcome | Volume, and whether one channel is suddenly escalating |
| Share answered automatically, share escalated or blocked | The business measure, live |
| Latency, median and 95th percentile | The live-chat target is under 3 seconds |
| Guardrail activations by type | A sudden rise is the first sign of an incident |
| Classifier confidence distribution | Drift in incoming tickets shows here first |
| Tickets escalated because the model provider failed | Provider outages |

The dashboard is shown in [What it looks like](#what-it-looks-like).

`monitoring/prometheus.yml` is the same scrape configuration for a Prometheus installed without Docker.

## Continuous integration

`.github/workflows/ci.yml` runs the tests and a full keyless harness run on every push.

## Project documents

| Document | What it is |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How the system is built, with diagrams |
| [docs/decisions.md](docs/decisions.md) | Each design decision and the measurement behind it |
| [docs/improvement_prd.md](docs/improvement_prd.md) | The improvement plan measured in the improvement round (decisions section 8) |
| [docs/governance.md](docs/governance.md) | Decision logging, risk register, fairness audit, guardrails, incident procedure, kill switch |
| [docs/report.md](docs/report.md) | The project report |
| [docs/video_script.md](docs/video_script.md) | Script and run sheet for the demonstration video |
| [docs/workbooks/](docs/workbooks/) | Stage 1 to 5 workbooks and the effort log |
| [prompts/README.md](prompts/README.md) | The prompt register |

The discovery figures are reproduced with `python -m evaluation.discovery`, the thresholds with
`python -m evaluation.tune`, and the improvement-round measurements with `python -m evaluation.cv`.

## Results on the 80 validation tickets (free model)

| Measure | Target | Result |
|---|---|---|
| Answered with no person involved | 60% or better | 78.8% (58.8% counting only answers the labels agree with) |
| Escalation rate | 30% or lower | 21.2% |
| Routing agreement with the labels | ceiling 79.6% | 78.8% |
| Never-auto tickets answered | 0 | 0 of 14 |
| Private data in sent answers | 0 | 0 |
| Citations resolving to passages given to the model | 100% | 100% |
| Sent answers with an unsupported sentence (two AI assessors; each verdict set reviewed by a person) | 5% or lower | 1 to 2 of 63 (AI agreement 96.8%) |
| Answers that fully answer the question (LLM judge) | — | 90.5% |
| Latency, 95th percentile, cache off | under 3 s | 13.8 s (fails: free reasoning model) |
| Largest fairness gap | under 5 points | 20.4 points (fails; see the governance doc) |

Full report: `evaluation/results/validation_free_model_v3/metrics.md`.

## Attribution

Written for the Forward Deployed AI Engineering capstone. The code and the drafts of the project
documents were produced with an AI coding assistant (Claude Code, Anthropic) under the author's
direction and reviewed by the author. Libraries: LangGraph, Chroma, sentence-transformers
(`all-MiniLM-L6-v2`), scikit-learn, FastAPI, Pydantic, the OpenAI Python client, prometheus-client, pytest.
The datasets in `data/` are from the capstone pack.
