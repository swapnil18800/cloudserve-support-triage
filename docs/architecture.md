# Architecture

## In one paragraph

Every ticket goes through the same six steps. The system reads it, works out what it is about,
looks up the matching sections of CloudServe's 29 support articles, and decides whether it is safe
to answer. If it is, a language model drafts a reply using only those sections and cites each one.
The draft is checked before release, and it is sent only if every check passes. Anything the system
is not sure about goes to a person with a briefing that shows its working. Every decision is written
to a log, so any reply can be traced back to the article, threshold and prompt behind it.

## The six components

The brief asks for six components in sequence over three cross-cutting concerns. This is how they
map onto the code.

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
    G --> V{Validate<br/>PII · citations · grounding · commitments}
    V -- all pass --> A([Auto-respond<br/>cited, marked automated])
    V -- any fail --> B
    C -.-> L[(Decision log<br/>SQLite)]
    D -.-> L
    G -.-> L
    V -.-> L
    L -.-> M[Metrics report<br/>and Prometheus]
```

*Figure 1. Every ticket ends in exactly one of three outcomes. Dotted lines are writes to the decision log.*

| Component | File | What it does | The failure it is designed against |
|---|---|---|---|
| Ingest | `src/ingest.py` | Turns a ticket from any channel into one `Ticket` object, keeping the original text and channel | Channel quirks leaking downstream. Chat has no subject, so nothing assumes one. Bad input is flagged, never dropped |
| Classify | `src/classify.py` | Predicts intent (22 classes) and urgency, with a probability for the top answer and the next three | A confidence number that does not match how often it is right. Checked with a calibration table on every run |
| Retrieve | `src/retrieve.py` | Searches the article sections by meaning and returns ranked passages with scores and ids | Returning something plausible but irrelevant. Below the relevance threshold it returns nothing |
| Route | `src/route.py` | Decides answer or escalate with fixed rules and writes a reason a support manager can read | A threshold picked because it looked reasonable. Thresholds come from `evaluation/tune.py` |
| Generate | `src/generate.py` | One model call drafts the reply as JSON, one sentence at a time, each with the passage ids behind it | Fluent text the sources do not support. Customer text is passed as quoted data, not instructions |
| Validate | `src/guardrails.py` | Five checks that run on every ticket and every draft, any one of which blocks. Grounding uses word overlap by default, or a local entailment model (`src/entailment.py`) when `GROUNDING_METHOD=entailment` | Guardrails that only run in testing. There is no flag to turn them off |

The three cross-cutting concerns:

| Concern | Where it lives |
|---|---|
| Decision logging | `src/logging_store.py`. Every stage writes a row; every ticket writes one outcome |
| Monitoring | Prometheus counters and histograms in `src/api.py`; dashboard in `monitoring/grafana_dashboard.json`; full report from `evaluation/metrics.py` |
| Governance | Never-auto rules and the kill switch in `src/route.py` and `src/config.py`; guardrails in `src/guardrails.py`; the policy in `docs/governance.md` |

## How one ticket moves through the system

```mermaid
sequenceDiagram
    participant H as Harness or API
    participant P as Pipeline (LangGraph)
    participant M as Classifier
    participant V as Chroma index
    participant L as Language model
    participant G as Guardrails
    participant D as Decision log
    H->>P: raw ticket JSON
    P->>P: ingest: normalise, flag problems
    P->>M: ticket text
    M-->>P: intent, confidence, alternatives, urgency
    P->>D: classification row
    P->>V: ticket text
    V-->>P: passages above 0.40, ranked
    P->>G: check ticket for instructions
    P->>P: route: apply rules in order
    P->>D: routing row
    alt answerable
        P->>L: system prompt + passages + quoted ticket
        L-->>P: JSON sentences with citations
        P->>D: generation row
        P->>G: PII, citations, grounding, commitments
        G-->>P: pass or fail per check
        P->>D: validation row
    end
    P->>D: one outcome row
    P-->>H: outcome: action, reason, reply or briefing
```

*Figure 2. The order of calls for one ticket. Escalated tickets stop after routing and never reach the model.*

## The routing decision

The rules run in this order and the first one that applies decides the outcome. There is no model
call and no randomness, so the same ticket always gets the same decision (acceptance criterion A5).

| Order | Rule | Escalates when | Setting | Why this value |
|---|---|---|---|---|
| 1 | Kill switch | `storage/KILL_SWITCH` exists or `AUTO_RESPOND_ENABLED=false` | — | Immediate stop with no restart |
| 2 | Instruction integrity | The ticket contains text that reads as an instruction to the system | Pattern list | Blocked, not just escalated |
| 3 | Unreadable ticket | Missing body and subject, unknown channel, bad timestamp | — | Nothing to answer from |
| 4 | No confidence | The classifier could not run | — | A missing score is not a high score |
| 5 | Never-auto intent | Security incident, compliance request, feature request, unclear request | Policy | All 87 such development tickets are labelled escalate |
| 6 | Never-auto risk | The four intents above together get at least 10% probability | `NEVER_AUTO_RISK_THRESHOLD=0.10` | Catches a security ticket the classifier half-recognises |
| 7 | Low confidence | Top intent below 80% | `CONFIDENCE_THRESHOLD=0.80` | Highest value with no loss of coverage in cross-validation |
| 8 | No documentation | No passage scores 0.40 or more | `RELEVANCE_THRESHOLD=0.40` | 2% of answerable tickets lose their article; off-topic text retrieves nothing |
| 9 | Answer | None of the above | — | Goes on to drafting and validation |

After drafting, a ticket can still be escalated if the model says the passages do not answer it,
the model cannot be reached, or its reply is not in the required format after one repair attempt.
It is blocked if any guardrail fails. The evidence for each threshold is in
[decisions.md](decisions.md).

## Three layers

```mermaid
flowchart TB
    subgraph Interface
        API[FastAPI<br/>src/api.py<br/>demo page, /tickets, /metrics, /kill-switch]
        HAR[Harness<br/>evaluation/harness.py<br/>any input file, unattended]
    end
    subgraph Processing
        PIPE[pipeline.process_ticket<br/>LangGraph state graph]
        ING[ingest] --- CLS[classify] --- RET[retrieve] --- RTE[route] --- GEN[generate] --- GRD[guardrails]
    end
    subgraph Persistence
        DB[(SQLite decision log)]
        CH[(Chroma index<br/>116 passages)]
        CACHE[(Model reply cache)]
        PROM[(Prometheus metrics)]
    end
    API --> PIPE
    HAR --> PIPE
    PIPE --> ING
    RET --> CH
    GEN --> CACHE
    PIPE --> DB
    API --> PROM
```

*Figure 3. The interface layer only ever calls `pipeline.process_ticket`.*

| Layer | Modules | Can be swapped without touching the others |
|---|---|---|
| Interface | `src/api.py` (API and demo page), `evaluation/harness.py` | Yes: both only call `pipeline.process_ticket` |
| Processing | `ingest`, `classify`, `retrieve`, `route`, `generate`, `guardrails`, `pipeline` | Each stage is a plain function with typed input and output |
| Persistence | `logging_store` (SQLite), Chroma index, model cache, Prometheus metrics | Paths and providers come from `src/config.py` |

The model provider is reached only from `generate.call_llm`. The vector store is reached only from
`retrieve._collection`. Changing either is a change to one function. Any OpenAI-compatible provider
works by changing `.env`: OpenRouter, Groq, or another endpoint.

## Models and data

| Item | Choice | Notes |
|---|---|---|
| Embeddings | `all-MiniLM-L6-v2` | Used for both retrieval and classification, so a ticket is turned into numbers the same way in both places |
| Classifier | Logistic regression on embeddings, C=100 | Trained on the 500 development tickets on first run and saved to `storage/classifier.pkl` |
| Vector store | Chroma, cosine distance | Built from `data/documentation.json` on first run; rebuilt automatically if the passage count changes |
| Chunking | One passage per article section (Symptoms, Common causes, Resolution, Notes), title prefixed | 116 passages. Numbered resolution steps are never split |
| Language model | `nvidia/nemotron-3.5-super-vl:free` on OpenRouter by default | Temperature 0, 4,000-token limit (the model's hidden reasoning counts against it), replies cached on disk by prompt hash; `nvidia/nemotron-3.5-lightning:free` tried once if the main model fails |
| Decision log | SQLite | `storage/decisions.db` for the API; one file per harness run in its output folder |
| Entailment (optional) | `MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli`, local cross-encoder | Off by default. With `GROUNDING_METHOD=entailment` it scores each answer sentence against the sentences and steps of the passages it cites; about 2 s per answer on a CPU, 1.7 GB download |

## Context engineering

The model sees one carefully built context per ticket and nothing else. What goes in, and what is
kept out, is the main lever on whether it answers from the documentation or from its own guesses.

| In the context | Why | Where |
|---|---|---|
| System prompt PR-01 v2.0: role, seven rules (answer the main question first; decline only when the passages are about a different problem), exact JSON shape with an example | Rules stated positively; output parsed by code, so the shape is part of the contract | `prompts/build/answer_v2.md` |
| The matched passages (up to five, each at least 0.40), then the remaining sections of the top two matched articles, each labelled with its id, title and section | The only facts the model may use. Routing decides on the matched sections; the model gets the whole article so it is not drafting from a Notes section without the Resolution steps. Ids let every sentence cite its source and let code check the citation | `retrieve.expand_to_articles`, `generate.build_messages` |
| The ticket, inside `<ticket>` tags, marked as data, not instructions | Customer text cannot be confused with the system's instructions | `generate.build_messages` |

| Kept out of the context | Why |
|---|---|
| Passages scoring below 0.40 | Plausible but irrelevant text invites the model to answer a nearby question |
| Articles beyond the top two | Articles are about 1,100 characters, so two whole articles keep the context short while every citation still points at one section |
| Customer name, id, tier and region | Not needed to answer; keeping them out means the model cannot repeat them |
| Other tickets and previous replies | Each ticket is answered on its own merits from reviewed documentation |
| Agents' private answer files | The tier-two engineer warned they contain outdated answers |

Two smaller choices complete it: temperature 0 so the same context gives the same draft, and a single
repair turn (PR-02) that shows the model its malformed reply and restates the shape, rather than a
retry loop. Classification and routing use no prompt at all.

## Memory and state

The pipeline is deliberately stateless between tickets. Each ticket is classified, matched and
answered on its own, so the same ticket always gets the same decision (A5) and no customer's details
can leak into another customer's reply. What persists is outside the model:

| Store | What it remembers | Used for |
|---|---|---|
| Decision log (SQLite) | Every decision, reason, source, threshold and prompt version | Audit, incident investigation, the metrics report |
| Chroma index | The 116 documentation passages and their embeddings | Retrieval; rebuilt automatically if the documentation changes |
| Classifier file | The model trained on the development tickets | Classification without retraining on each start |
| Model reply cache | Replies keyed by a hash of model name and full context | Repeatable runs and staying inside free-tier limits |
| Kill switch file | Whether automatic answers are allowed | Checked on every ticket |

Conversation memory, such as remembering a customer's earlier tickets, was not built. The brief and
the twelve acceptance criteria treat each ticket as one request, and adding customer history would
put another customer's data one bug away from a reply. The case for it is real, though: one ticket in
five is a repeat contact, and an escalation briefing that showed "this customer asked about the same
thing three days ago" would help the agent. That is listed as future work in the report.

## Failure handling (acceptance criterion A11)

| Condition | What happens | Logged as |
|---|---|---|
| Malformed input: not an object, missing fields, empty body, unknown channel | Ticket is still normalised, flagged and escalated | rule `unreadable_ticket` |
| Classifier fails | Fallback classification with confidence 0 | rule `no_confidence` |
| No retrieval hit | Empty passage list | rule `no_documentation` |
| Index unavailable | Treated as no hit | rule `no_documentation` |
| Provider timeout, rate limit, connection error | Three retries with backoff of 2, 4 and 8 seconds, then escalate | rule `llm_unavailable` |
| No API key | Escalate without calling out | rule `llm_unavailable` |
| Reply not valid JSON | One repair request, then escalate | rule `model_format_error` |
| A guardrail throws | Counted as a failed check, so the draft is blocked | rule `guardrail:guardrail_error` |
| Anything else | Caught in `process_ticket`; ticket escalated and logged | rule `pipeline_error` |

A full validation run with no API key at all completes with every ticket escalated, which CI checks
on every push.

## Running it

```mermaid
flowchart LR
    DEV[Developer machine] -->|python -m src.api| API[Demo page and API<br/>localhost:8010]
    DEV -->|python -m evaluation.harness| OUT[Output folder<br/>metrics.md, results.jsonl, decisions.db]
    API -->|/metrics| PROM[Prometheus<br/>monitoring/prometheus.yml]
    PROM --> GRAF[Grafana<br/>monitoring/grafana_dashboard.json]
    GH[GitHub push] --> CI[GitHub Actions<br/>tests + keyless harness run]
```

*Figure 4. What runs where. `docker compose -f monitoring/docker-compose.yml up -d` starts Prometheus (port 9090) and Grafana (port 3001) against the API on port 8010.*

![Grafana dashboard with live data](images/grafana_dashboard.png)

*Figure 5. The Grafana dashboard after 32 tickets through the API on 22 November 2026: tickets by channel and outcome, share answered and escalated, latency median and 95th percentile, guardrail activations by type, classifier confidence distribution, and provider failures.*

## Alternatives considered

| Decision | Chosen | Rejected | Why |
|---|---|---|---|
| Classifier | Embeddings + logistic regression | An LLM prompt | Free, instant, deterministic, and its confidence can be calibrated. 99.8% cross-validated accuracy |
| Chunking | One passage per section | Whole articles; fixed 800-character windows | Better first-rank hit rate (89.6% vs 87.4%) and citations point at an exact section |
| Retrieval re-ranking | Plain similarity | Bonus for articles linked to the predicted intent | Raised the labelled hit rate to 94% but pushed answers toward the label instead of the article that matches the text |
| Routing | Fixed rules | Letting the model decide | Must be deterministic and explainable to an auditor |
| Grounding check | Word overlap and number matching (default); local entailment model behind `GROUNDING_METHOD=entailment` | A second model call as judge | Overlap is free and instant and catches invented figures, but misses reversed facts. Entailment catches 21 of 22 reversed facts and wrong details on the adversarial set but would block one answer in six sent today, so it ships off (decisions.md section 9) |
| Instruction integrity | Pattern list before any model call | A trained injection classifier | Patterns were quick to build and explain. On the adversarial set they caught 1 of 15 reworded injections, so a classifier is the first planned change |
| Escalation briefing | Assembled from classifier and retrieval output | Model-written summary | Still works when the model provider is down |

## Acceptance criteria

| # | Criterion | Where it is met |
|---|---|---|
| A1 | Runs from a clean checkout | README setup, tested from a fresh copy |
| A2 | Four channels, one representation | `src/ingest.py`, `tests/test_ingest.py` |
| A3 | Intent, urgency, numeric confidence | `src/classify.py`, every line of `results.jsonl` |
| A4 | Retrieval returns real passages | `src/retrieve.py`, `get_passage`, `tests/test_retrieve.py` |
| A5 | Deterministic routing with a set threshold | `src/route.py`, `tests/test_route.py` |
| A6 | Citations resolve to retrieved passages | `citations` guardrail; Citations line in `metrics.md` |
| A7 | A guardrail blocks | `data/samples/guardrail_trigger.json`; `tests/test_pipeline.py` |
| A8 | Every decision logged | `src/logging_store.py`; reconciliation line in `metrics.md` |
| A9 | Full set, one unattended run | `evaluation/harness.py --input --output` |
| A10 | Metrics report produced | `metrics.md` and `metrics.json` |
| A11 | Survives failure | Table above; keyless run in CI |
| A12 | Tests, one command | `python -m pytest tests/ -v` |

## Decision log schema

`decisions` has one row per stage per ticket with: decision id, run id, timestamp, ticket id, stage,
input summary, model name and version, prediction, confidence, alternatives, sources used,
threshold applied, action taken, reason, guardrail results, prompt version, requirement ids.

`outcomes` has exactly one row per ticket: final action, reason, the text sent or the briefing, and latency.

Coverage is checked at the end of every run: outcome rows and routing rows must both equal the
number of tickets in the input.

## Requirement ids used in the log

These are the ids written to `requirement_ids`. They match the PRD.

| Id | Requirement | Stage |
|---|---|---|
| FR-01 | Accept tickets from all four channels in one representation | ingest |
| FR-02 | Classify intent and urgency with a calibrated confidence and alternatives | classification |
| FR-03 | Retrieve documentation by meaning, with traceable passage ids, or nothing | retrieval |
| FR-04 | Route deterministically on measured thresholds, with a readable reason | routing |
| FR-05 | Draft answers only from retrieved passages | generation |
| FR-06 | Cite the passage behind every sentence | generation |
| FR-07 | Block private data, unsupported claims, bad citations and commitments | validation |
| FR-08 | Never auto-answer security, compliance, feature or unclear requests | routing |
| FR-09 | Hand escalations to agents with a briefing | pipeline |
| FR-10 | Log every decision; logged count equals tickets processed | logging |
| FR-11 | Keep working when the model provider fails | generation, pipeline |
| FR-12 | Stop automatic answers immediately on demand | routing (kill switch) |
