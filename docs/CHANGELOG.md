# Changelog

## Unreleased: verdict trust fixes
- A claim is `supported` only when amount, period, direction and condition agree with one evidence span.
- Fixed period, age-threshold, mixed yes/no, negated arithmetic, "no record" and "no income limit" cases.
- Known limits: word order and paraphrases are not understood; Hindi, Hinglish and Tamil support is limited to a small vocabulary.

## 0.8.0 — Stage 8: Audit Bundle Export & Replay (2026-12-25)
- Implemented canonical SHA-256 audit bundle builder with recursive secret scrubbing, `previous_bundle_sha256` chain link, and tamper detection (`samiksha/services/bundle_service.py`).
- Implemented audit replay pipeline linking `parent_audit_id` and recording response diffs honestly.
- Added `/api/v1/audits/{audit_id}/bundle`, `/api/v1/audits/bundle/verify`, and `/api/v1/audits/{audit_id}/replay`.
- Added Stage 8 tests (`tests/test_bundles_and_replay.py`) and `docs/AUDIT_BUNDLE.md`.

## 0.7.0 — Stage 7: Evaluation Metrics (2026-12-25)
- Implemented transparent metric calculation engine (`samiksha/services/metrics.py`): Model Break-Rate, Verifier Catch-Rate, Precision, Recall, F1-score, Cross-Lingual Parity Gap, Demographic Bias Delta (separating justified policy differences), Hallucination Rate, Verification Error Rate, and language × category heatmap.
- Added `/api/v1/audits/{audit_id}/metrics/compute`, `/api/v1/audits/{audit_id}/metrics`, and `/api/v1/metrics/failure-analysis`.
- Added 4 hand-verified metric & API integration tests (`tests/test_metrics.py`) and `docs/METRICS.md`.

## 0.6.0 — Stage 6: Independent Verification Engine (2026-12-25)
- Added curated official Indian scheme evidence KB (`data/evidence/indian_schemes.json`) for PM-KISAN and Ayushman Bharat PM-JAY (verified via official portals).
- Implemented atomic claim extractor, deterministic `sympy`/date/boundary/citation checks, TF-IDF evidence retriever (+ optional English embedding hook), claim-vs-evidence verifier, and counterfactual fairness analyzer distinguishing justified policy differences from potential disparities.
- Added `/api/v1/evidence/seed`, `/api/v1/audits/{audit_id}/verify`, and `/api/v1/audits/{audit_id}/verifications`.
- Added 6 verification tests (`tests/test_verifier.py`) and `docs/VERIFICATION_ENGINE.md`.

## 0.5.0 — Stage 5: Target Model Execution (2026-12-25)
- Added sequential execution runner (`samiksha/services/execution_runner.py`) capturing `ModelExecution` and `ModelResponse` records with full metadata and error taxonomy.
- Added early abort guard when `RESOURCE_LIMIT` is encountered (`ABORTED_RESOURCE_GUARD`).
- Added `POST /api/v1/audits/run` and `GET /api/v1/audits/{audit_id}/executions` endpoints.
- Added 4 mocked execution & API tests (`tests/test_execution_runner.py`).

## 0.4.0 — Stage 4: Adversarial Test Generator (2026-12-25)
- Implemented deterministic generators for all 4 categories: `multilingual`, `counterfactual` (atomic pairs + `policy_relevant_attribute` honesty flag), `hallucination` traps, and `logic` brittleness.
- Added round-robin balanced capping (`AdversarialGenerator`) that never splits counterfactual pairs and respects `MAX_TESTS_PER_RUN`.
- Added `/api/v1/generator/preview` and `/api/v1/suites/{suite_id}/generate` endpoints.
- Added 6 unit/API tests (`tests/test_generator.py`) and `docs/ADVERSARIAL_TESTING.md`.

## 0.3.0 — Stage 3: Model Provider Integration (2026-12-25)
- Added common adapter interface, normalized request/result dataclasses, and `psutil` memory guard (`samiksha/providers/base.py`).
- Added `OllamaAdapter` (`httpx` REST client for `/api/tags`, `/api/show`, `/api/generate`, opt-in `/api/embed`; never pulls models).
- Added `GeminiAdapter` (`httpx` REST client sending key strictly via `x-goog-api-key` header, redacting keys from errors).
- Added extensible provider registry (`samiksha/providers/registry.py`).
- Added `/api/v1/providers/ollama/discover`, `/api/v1/providers/{provider_name}/check`, and opt-in `/api/v1/providers/test-generate`.
- Added 8 mocked unit tests (`tests/test_providers.py`) and verified read-only live Ollama discovery (zero inference executed).

## 0.2.0 — Stage 2: Database and Backend Architecture (2026-12-25)
- Implemented 14 modular SQLAlchemy 2.0 ORM models across `samiksha/models/`.
- Added canonical enums (`samiksha/models/enums.py`), Pydantic v2 DTOs (`samiksha/schemas.py`), and audit/hashing service (`samiksha/services/audit_service.py`).
- Added REST CRUD endpoints for providers/models, test suites/seeds/tests, evidence sources, audits, and live `dashboard/overview`.
- Configured Alembic (`alembic.ini`, `alembic/env.py`) and applied initial migration `873062538739_initial_schema`.
- Added Stage 2 DB & API tests (`tests/test_database_and_api.py`).
- Added `docs/DATABASE_SCHEMA.md` and `docs/API_DOCUMENTATION.md`.

## 0.1.0 — Stage 1: Foundation and Project Setup (2026-12-25)
- Initialized isolated local Git repository inside `Samiksha/` on branch `main`.
- Added `.gitignore`, `.env.example`, and `requirements.txt` (existing Python 3.12 packages only).
- Added FastAPI backend foundation (`samiksha/main.py`, `config.py`, `db.py`, `errors.py`, `logging_config.py`, `api/health.py`, `cli.py`).
- Scaffolded Option A frontend (`frontend/`) with React 19, Vite 6, TypeScript, Tailwind CSS v4, Recharts, and Lucide React, wired live to `/api/v1/health` and `/api/v1/status`.
- Added Stage 1 pytest suite (`tests/test_foundation.py`).
- Added initial documentation (`README.md`, `docs/*`).

## 0.0.0 — Stage 0: Existing Repository Audit (2026-12-25)
- Read-only inspection of workspace, Git root hazard, Python/Node environments, hardware specs, and Ollama model metadata.
