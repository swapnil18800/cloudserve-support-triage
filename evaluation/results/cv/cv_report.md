# Cross-validated routing changes (500 development tickets, 5 folds)

| Variant | Agreement % | Answered % | Answered and labelled answer % | False auto | Missed | Never-auto answered | Fluency gap | Tier gap | Channel gap | Region gap |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 78.0 | 79.0 | 59.6 | 97 | 13 | 0 | 1.5 | 4.6 | 12.4 | 5.8 |
| rerank | 78.2 | 80.4 | 60.4 | 100 | 9 | 0 | 3.5 | 6.4 | 11.6 | 6.5 |
| precedent | 78.0 | 77.0 | 58.6 | 92 | 18 | 0 | 0.7 | 2.8 | 11.9 | 5.1 |
| per_intent | 80.4 | 72.6 | 57.6 | 75 | 23 | 0 | 1.6 | 7.5 | 10.8 | 7.8 |
| rerank+precedent | 78.2 | 78.4 | 59.4 | 95 | 14 | 0 | 1.3 | 4.6 | 11.1 | 5.8 |
| short_query | 78.4 | 79.4 | 60.0 | 97 | 11 | 0 | 2.1 | 5.2 | 12.4 | 5.8 |

| Urgency | Accuracy % |
|---|---|
| majority_baseline_pct | 45.2 |
| embeddings_only_pct | 49.8 |
| embeddings_plus_tier_channel_keywords_pct | 51.4 |

Thresholds chosen on the training folds: rerank [np.float64(-8.0), np.float64(-8.0), np.float64(-8.0), np.float64(-8.0), np.float64(-8.0)], precedent escalate share over [0.5, 1.1, 0.7, 1.1, 1.1].
