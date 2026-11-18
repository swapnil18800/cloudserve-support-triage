# Architecture

## Flow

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

## Three layers

| Layer | Modules | Can be swapped without touching the others |
|---|---|---|
| Interface | `src/api.py` (API and demo page), `evaluation/harness.py` | Yes: both only call `pipeline.process_ticket` |
| Processing | `ingest`, `classify`, `retrieve`, `route`, `generate`, `guardrails`, `pipeline` | Each stage is a plain function with typed input and output |
| Persistence | `logging_store` (SQLite), Chroma index, model cache, Prometheus metrics | Paths and providers come from `src/config.py` |

The model provider is reached only from `generate.call_llm`. The vector store is reached only from
`retrieve._collection`. Changing either is a change to one function.

## Stages

| Stage | Input | Output | On failure |
|---|---|---|---|
| ingest | Raw JSON from any channel | `Ticket` with `problems` list | Never raises; problems cause escalation |
| classify | Ticket text | `Classification`: intent, confidence, three alternatives, urgency | Fallback classification with confidence 0, which escalates |
| retrieve | Ticket text | Ranked `Passage` list, possibly empty | Empty list, which escalates |
| route | Ticket, classification, passages | `RouteDecision`: action, rule, reason, threshold | Rules only; no external dependency |
| generate | Ticket, passages | `Draft`: cited sentences, or "cannot answer" | `LLMUnavailable` after retries, which escalates |
| guardrails | Draft, passages, final text | List of `Check` results | A guardrail that errors counts as a failed check |

`pipeline.process_ticket` wraps the whole graph, so an unexpected error in any stage still ends in a
logged escalation.

## Decision log schema

`decisions` has one row per stage per ticket with: decision id, run id, timestamp, ticket id, stage,
input summary, model name and version, prediction, confidence, alternatives, sources used,
threshold applied, action taken, reason, guardrail results, prompt version, requirement ids.

`outcomes` has exactly one row per ticket: final action, reason, the text sent or the briefing, and latency.

Coverage is checked at the end of every run: outcome rows and routing rows must both equal the
number of tickets in the input.

## Requirement ids used in the log

These are the ids written to `requirement_ids`. They need to match the PRD.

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
