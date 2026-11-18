# Prompt register

| ID | File | Version | Used by | Purpose | Requirements |
|----|------|---------|---------|---------|--------------|
| PR-01 | build/answer_v1.md | 1.0 | src/generate.py | Draft a reply from retrieved passages only, with a citation on every sentence, as JSON | FR-05, FR-06 |

The version string is written to every decision log row (`prompt_version`), so any
answer can be traced back to the exact prompt that produced it. To change a prompt,
add a new file (`answer_v2.md`), update `PROMPT_FILE` and `PROMPT_VERSION`, and add a row here.

Classification and routing use no prompt: they are a trained classifier and fixed rules.
