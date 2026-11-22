# Answer-quality evaluation (LLM judge)

Judge `deepseek-chat`, prompt PR-03 v1.0, on `evaluation/results/validation_free_model_v2/results.jsonl`.

| Measure | Result | Target |
|---|---|---|
| Answers sent / judged | 58 / 58 | |
| Hallucination rate (any ungrounded sentence) | 0.0% | 5% or lower |
| Forbidden claims (must_not_claim) | 0 | 0 |
| Fully answers the question asked | 77.6% | |
| Partly / does not answer | 13 / 0 | |
| Mean quality, 1 to 5 | 3.97 | |
| Must-mention points covered | n/a: no reference answers for these tickets | |

| Group | Judged | Hallucination % | Fully answers % |
|---|---|---|---|
| language_fluency: fluent | 45 | 0.0 | 77.8 |
| language_fluency: non_fluent | 13 | 0.0 | 76.9 |
| label_expected_route: auto_respond | 42 | 0.0 | 76.2 |
| label_expected_route: escalate | 16 | 0.0 | 81.2 |
| channel: chat | 13 | 0.0 | 76.9 |
| channel: docs_comment | 11 | 0.0 | 54.5 |
| channel: email | 26 | 0.0 | 84.6 |
| channel: forum | 8 | 0.0 | 87.5 |

This is an automated proxy for the human review the evaluation framework asks for. The judge
can be wrong, and a judge grading its own model's answers may be lenient, so run it on a
different model where possible (MODEL_NAME and the key in the environment). Treat the
hallucination rate as a lower bound to be checked by people.
