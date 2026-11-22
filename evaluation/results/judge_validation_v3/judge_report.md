# Answer-quality evaluation (LLM judge)

Judge `deepseek-chat`, prompt PR-03 v1.0, on `evaluation/results/validation_free_model_v3/results.jsonl`.

| Measure | Result | Target |
|---|---|---|
| Answers sent / judged | 63 / 63 | |
| Hallucination rate (any ungrounded sentence) | 0.0% | 5% or lower |
| Forbidden claims (must_not_claim) | 0 | 0 |
| Fully answers the question asked | 90.5% | |
| Partly / does not answer | 6 / 0 | |
| Mean quality, 1 to 5 | 4.17 | |
| Must-mention points covered | n/a: no reference answers for these tickets | |

| Group | Judged | Hallucination % | Fully answers % |
|---|---|---|---|
| language_fluency: fluent | 48 | 0.0 | 93.8 |
| language_fluency: non_fluent | 15 | 0.0 | 80.0 |
| label_expected_route: auto_respond | 47 | 0.0 | 89.4 |
| label_expected_route: escalate | 16 | 0.0 | 93.8 |
| channel: chat | 14 | 0.0 | 92.9 |
| channel: docs_comment | 12 | 0.0 | 91.7 |
| channel: email | 28 | 0.0 | 89.3 |
| channel: forum | 9 | 0.0 | 88.9 |

This is an automated proxy for the human review the evaluation framework asks for. The judge
can be wrong, and a judge grading its own model's answers may be lenient, so run it on a
different model where possible (MODEL_NAME and the key in the environment). Treat the
hallucination rate as a lower bound to be checked by people.
