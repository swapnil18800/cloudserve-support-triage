# Prompt register

| ID | File | Category | Version | Used by | Purpose | Requirements |
|----|------|----------|---------|---------|---------|--------------|
| PR-01 | build/answer_v1.md | Build | 1.0 | src/generate.py | Draft a reply from retrieved passages only, with a citation on every sentence, as JSON | FR-05, FR-06, FR-07 |
| PR-02 | `REPAIR_MESSAGE` in src/generate.py | Build | 1.0 | src/generate.py | One retry when the model's reply is not in the required JSON shape | FR-05, FR-11 |
| PR-03 | evaluation/judge_v1.md | Evaluation | 1.0 | manual / offline grading | Grade a sent answer against the cited passages and the ground-truth must_mention / must_not_claim lists | FR-06, FR-07, NFR-03 |
| PR-04 | review/spec_review_v1.md | Review | 1.0 | manual, during design | Critique a specification against the requirement it came from | all FR |

The build prompt version is written to every decision log row (`prompt_version`), so any
answer can be traced back to the exact prompt that produced it. To change a prompt,
add a new file (`answer_v2.md`), update `PROMPT_FILE` and `PROMPT_VERSION`, and add a row here.

Classification and routing use no prompt: they are a trained classifier and fixed rules.

## Change history

| Prompt | Date | Change | Why |
|---|---|---|---|
| PR-01 | 17 Nov 2026 | Output example changed from a string placeholder to object-shaped sentences, using the obviously fake id `DOC-EXAMPLE-000#resolution`; added "never a bare string" | `deepseek-chat` returned `sentences` as bare strings on DEV-0002, which failed parsing |
| PR-02 | 17 Nov 2026 | Added | Same failure: one repair turn recovers a mis-shaped reply instead of escalating it |
| PR-01, PR-02 | 22 Nov 2026 | Model changed from `deepseek-chat` to `nvidia/nemotron-3.5-super-vl:free`; reply limit raised from 700 to 1500 tokens | The pack requires a free tier. `llama-3.1-8b-instruct` is not free; the free Gemma models returned 429 on every call; Nemotron's replies were cut off at 700 tokens |
