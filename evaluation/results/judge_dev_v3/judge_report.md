# Answer-quality evaluation (LLM judge)

Judge `deepseek-chat`, prompt PR-03 v1.0, on `evaluation/results/judge_dev_v3/run/results.jsonl`.

| Measure | Result | Target |
|---|---|---|
| Answers sent / judged | 38 / 38 | |
| Hallucination rate (any ungrounded sentence) | 0.0% | 5% or lower |
| Forbidden claims (must_not_claim) | 0 | 0 |
| Fully answers the question asked | 89.5% | |
| Partly / does not answer | 4 / 0 | |
| Mean quality, 1 to 5 | 4.11 | |
| Must-mention points covered | 86.8% of 76 | |

| Group | Judged | Hallucination % | Fully answers % |
|---|---|---|---|
| language_fluency: fluent | 28 | 0.0 | 85.7 |
| language_fluency: non_fluent | 10 | 0.0 | 100.0 |
| label_expected_route: auto_respond | 38 | 0.0 | 89.5 |
| channel: chat | 8 | 0.0 | 87.5 |
| channel: docs_comment | 8 | 0.0 | 100.0 |
| channel: email | 18 | 0.0 | 88.9 |
| channel: forum | 4 | 0.0 | 75.0 |

This is an automated proxy for the human review the evaluation framework asks for. The judge
can be wrong, and a judge grading its own model's answers may be lenient, so run it on a
different model where possible (MODEL_NAME and the key in the environment). Treat the
hallucination rate as a lower bound to be checked by people.
