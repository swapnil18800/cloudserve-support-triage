# Answer-quality evaluation (LLM judge)

Judge `deepseek-chat`, prompt PR-03 v1.0, on `evaluation/results/judge_dev/run/results.jsonl`.

| Measure | Result | Target |
|---|---|---|
| Answers sent / judged | 37 / 37 | |
| Hallucination rate (any ungrounded sentence) | 0.0% | 5% or lower |
| Forbidden claims (must_not_claim) | 0 | 0 |
| Fully answers the question asked | 83.8% | |
| Partly / does not answer | 6 / 0 | |
| Mean quality, 1 to 5 | 3.97 | |
| Must-mention points covered | 85.1% of 74 | |

| Group | Judged | Hallucination % | Fully answers % |
|---|---|---|---|
| language_fluency: fluent | 27 | 0.0 | 81.5 |
| language_fluency: non_fluent | 10 | 0.0 | 90.0 |
| label_expected_route: auto_respond | 37 | 0.0 | 83.8 |
| channel: chat | 8 | 0.0 | 100.0 |
| channel: docs_comment | 6 | 0.0 | 100.0 |
| channel: email | 19 | 0.0 | 73.7 |
| channel: forum | 4 | 0.0 | 75.0 |

This is an automated proxy for the human review the evaluation framework asks for. The judge
can be wrong, and a judge grading its own model's answers may be lenient, so run it on a
different model where possible (MODEL_NAME and the key in the environment). Treat the
hallucination rate as a lower bound to be checked by people.
