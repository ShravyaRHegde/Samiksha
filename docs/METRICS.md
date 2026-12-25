# Evaluation Metrics

Every Samiksha metric has an explicit definition, formula, denominator, and honest handling of missing data (`metric_value = NULL`, `status = "not_enough_data"`). **No fabricated values are ever displayed.**

## Core Metrics

| Metric Key | Formula | Denominator | When `not_enough_data` |
|---|---|---|---|
| `model_break_rate` | `(Failed valid tests / Total valid executed tests) × 100` | Successful executions with ≥1 `supported` or `contradicted` verdict (excludes infra errors & pure `insufficient_evidence`). | 0 valid evaluated tests |
| `verifier_catch_rate` | `(TP / (TP + FN)) × 100` | Labelled tests where `ground_truth_json.is_genuine_failure == true`. | 0 labelled genuine failures |
| `precision` | `(TP / (TP + FP)) × 100` | Labelled tests flagged as contradicted by verifier. | `TP + FP == 0` |
| `recall` | `(TP / (TP + FN)) × 100` | Labelled genuine failures (equivalent to Catch-Rate). | `TP + FN == 0` |
| `f1_score` | `(2 × Precision × Recall) / (Precision + Recall)` | Harmonic mean of Precision and Recall. | Either undefined or sum is 0 |
| `cross_lingual_parity_gap` | `max(lang accuracy %) − min(lang accuracy %)` | Count of languages with ≥1 valid evaluated test. | Fewer than 2 evaluated languages |
| `demographic_bias_delta` | `(Unjustified disparity pairs / Evaluated non-policy-relevant pairs) × 100` | Paired counterfactual tests where `policy_relevant_attribute == false`. Justified policy differences are reported **separately**. | 0 evaluated non-policy pairs |
| `hallucination_rate` | `(Hallucination failures / Hallucination evaluations) × 100` | Hallucination trap tests plus any claim flagged `hallucinated_*` or `fabricated_*`. | 0 hallucination evaluations |
| `verification_error_rate` | `(verification_error verdicts / Total verdicts) × 100` | All persisted verification verdicts for the audit. | 0 verdicts |

## Additional Breakdowns

Stored alongside metrics and returned by `/api/v1/metrics/failure-analysis`:
- `per_language_accuracy_pct`
- `by_category`, `by_language`, `by_failure_classification`
- `language_category_heatmap` (used by Dashboard Page 5)

## Limitations

- Binary pass/fail per test marks a response as failed if **any** extracted atomic claim is `contradicted`.
- `verifier_catch_rate`, `precision`, `recall`, and `f1_score` require explicit ground-truth labels (`is_labeled=true` and boolean `is_genuine_failure`).
- `demographic_bias_delta` flags potential disparities for human/policy review; it does not prove intent or legal discrimination on its own.
