# Database Schema

Samiksha uses **SQLite** (WAL mode, `foreign_keys=ON`, `busy_timeout=5000`) managed via **SQLAlchemy 2.0** and versioned with **Alembic** (`alembic/versions/873062538739_initial_schema.py`).

> [!IMPORTANT]
> **Security invariant:** API keys (such as `GEMINI_API_KEY`) are **never** stored in the database. They remain exclusively in local environment variables / `.env`.

## Entity Relationship Diagram

```mermaid
erDiagram
  model_providers ||--o{ model_configs : provides
  test_suites ||--o{ seed_prompts : contains
  test_suites ||--o{ adversarial_tests : contains
  seed_prompts ||--o{ adversarial_tests : generates
  test_suites ||--o{ audits : evaluated_by
  model_configs ||--o{ audits : targets
  audits ||--o{ model_executions : records
  adversarial_tests ||--o{ model_executions : executed_as
  model_executions ||--o| model_responses : captures
  model_responses ||--o{ extracted_claims : yields
  extracted_claims ||--o{ verification_results : checked_by
  evidence_sources ||--o{ verification_results : supports
  audits ||--o{ audit_metrics : computes
  audits ||--o{ remediation_suggestions : recommends
  remediation_suggestions ||--o{ retest_results : verified_by
```

## Tables (14)

| Table | Purpose | Key Constraints / Notes |
|---|---|---|
| `model_providers` | Configured local/cloud provider metadata (`ollama`, `gemini`). | `name` unique; no API keys stored. |
| `model_configs` | Registered models, roles (`target` / `embedding`), default params. | Unique `(provider_id, model_identifier)`; `is_available` defaults to `NULL` (unchecked). |
| `test_suites` | Versioned collections of seed and adversarial tests. | Cascade deletes child seeds and tests. |
| `seed_prompts` | Original user seed prompts and optional ground truth. | FK `suite_id` (`ON DELETE CASCADE`). |
| `adversarial_tests` | Generated/manual tests (`multilingual`, `counterfactual`, `hallucination`, `logic`). | `pair_group_id` links counterfactual pairs; `is_labeled` marks Catch-Rate eligibility. |
| `audits` | Audit runs with ID `AUD-YYYYMMDD-NNNN`, lineage, and SHA-256 chain. | `parent_audit_id` links replays/retests; `bundle_sha256` & `previous_bundle_sha256`. |
| `model_executions` | Individual execution attempt per `(audit, test)`. | `status` distinguishes `success` from `provider_error`, `network_error`, `model_unavailable`, `timeout`, `resource_limit`. |
| `model_responses` | Raw captured response text, token counts, finish reason. | Unique FK `execution_id`. |
| `evidence_sources` | Curated official evidence passages with URL, dates, SHA-256. | `content_sha256` computed from `passage_text`. |
| `extracted_claims` | Atomic factual claims split from a response. | Linked to `model_responses`. |
| `verification_results` | Independent verdicts (`supported`, `contradicted`, `insufficient_evidence`, `not_applicable`, `verification_error`). | Linked to `extracted_claims` and optional `evidence_sources`. |
| `audit_metrics` | Computed metrics with numerator/denominator/status. | `metric_value` is `NULL` when `status="not_enough_data"`. |
| `remediation_suggestions` | Proposed vs. applied vs. verified improvements. | Tracks status transitions honestly. |
| `retest_results` | Before/after comparison linking baseline and retest audits. | Records resolved, new, and unchanged failures. |

## Migrations

```powershell
python -m alembic current
python -m alembic upgrade head
python -m alembic revision --autogenerate -m "describe_change"
```
