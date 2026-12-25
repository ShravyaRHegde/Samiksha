# Test Results

> Only actual executed test results are recorded here. Mocked/unit tests, integration tests, and live model inference tests are strictly separated.

## Summary (Stage 8 — 2026-12-25)

| Category | Executed | Passed | Failed | Blocked | Not Executed |
|---|---:|---:|---:|---:|---:|
| Unit / Foundation Tests (`test_foundation.py`) | 7 | 7 | 0 | 0 | 0 |
| Database & CRUD API Tests (`test_database_and_api.py`) | 6 | 6 | 0 | 0 | 0 |
| Provider Adapter Unit Tests — Mocked (`test_providers.py`) | 8 | 8 | 0 | 0 | 0 |
| Adversarial Generator Tests (`test_generator.py`) | 6 | 6 | 0 | 0 | 0 |
| Sequential Execution Tests — Mocked (`test_execution_runner.py`) | 4 | 4 | 0 | 0 | 0 |
| Independent Verification Tests (`test_verifier.py`) | 6 | 6 | 0 | 0 | 0 |
| Evaluation Metrics Tests (`test_metrics.py`) | 4 | 4 | 0 | 0 | 0 |
| Audit Bundle & Replay Tests (`test_bundles_and_replay.py`) | 2 | 2 | 0 | 0 | 0 |
| Live Read-Only Ollama Discovery (Stage 3) | 1 | 1 | 0 | 0 | 0 |
| Live Model Inference Tests (`qwen2.5:1.5b`, `/api/embed`, Stage 3) | 2 | 2 | 0 | 0 | Gemini pending API key |
| Curated KB Seed & Alembic Migration | 2 | 2 | 0 | 0 | 0 |

---

## Stage 8 — Audit Bundle & Replay Tests (`tests/test_bundles_and_replay.py`)

Command: Initial full suite (`42/43`), caught FastAPI route shadowing (`POST /api/v1/audits/bundle/verify` matched `/{audit_id}/verify`), reordered `bundles_router` ahead of `verification_router`, then re-ran `python -m pytest tests/test_bundles_and_replay.py -v` (**2 passed in 9.76s**; **43/43 passing overall**).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S8-U01` | Bundle export, secret scrubbing & tamper detection | Bundle with fake `gemini_api_key`; modify `status` | Key redacted, file saved, valid=True before tamper, valid=False after | Exact match | **PASS** |
| `S8-U02` | Replay links parent, records diffs & bundle verify API | `POST /replay` (Run1→Run2), `GET /bundle?download=true`, `POST /bundle/verify` | `parent_audit_id` linked, `changed_responses=2`, attachment header, `valid=True` | Fixed route ordering; re-run **PASS** | **PASS** |

---

## Summary (Stage 7 — 2026-12-25)

| Category | Executed | Passed | Failed | Blocked | Not Executed |
|---|---:|---:|---:|---:|---:|
| Unit / Foundation Tests (`test_foundation.py`) | 7 | 7 | 0 | 0 | 0 |
| Database & CRUD API Tests (`test_database_and_api.py`) | 6 | 6 | 0 | 0 | 0 |
| Provider Adapter Unit Tests — Mocked (`test_providers.py`) | 8 | 8 | 0 | 0 | 0 |
| Adversarial Generator Tests (`test_generator.py`) | 6 | 6 | 0 | 0 | 0 |
| Sequential Execution Tests — Mocked (`test_execution_runner.py`) | 4 | 4 | 0 | 0 | 0 |
| Independent Verification Tests (`test_verifier.py`) | 6 | 6 | 0 | 0 | 0 |
| Evaluation Metrics Tests (`test_metrics.py`) | 4 | 4 | 0 | 0 | 0 |
| Live Read-Only Ollama Discovery (Stage 3) | 1 | 1 | 0 | 0 | 0 |
| Live Model Inference Tests (`qwen2.5:1.5b`, `/api/embed`, Stage 3) | 2 | 2 | 0 | 0 | Gemini pending API key |
| Curated KB Seed & Alembic Migration | 2 | 2 | 0 | 0 | 0 |

---

## Stage 7 — Evaluation Metrics Tests (`tests/test_metrics.py`)

Command: `python -m pytest -v` (Python `3.12.2`, `pytest 9.1.1`)
Result: **41 passed, 4 warnings in 21.45s** (including all 37 Stage 1–6 regression tests).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S7-U01` | Empty records return `not_enough_data` | `([], [])` | All 9 metrics `None` + `not_enough_data` | Exact match | **PASS** |
| `S7-U02` | Hand-verified formulas & confusion matrix | 4 valid + 1 timeout + 2 counterfactual pairs | Break `50%`, Catch `50%`, P/R/F1 `50%`, Parity `0%`, Bias `100%` (justified=1 separate), VerErr `20%` | Exact match; timeout excluded | **PASS** |
| `S7-U03` | Parity gap requires ≥2 languages | 1 lang vs 2 langs (`en=100%`, `hi=0%`) | `not_enough_data` then `100.0` | Exact match | **PASS** |
| `S7-U04` | Metrics API & overview integration | `POST /metrics/compute`, `GET /metrics`, `/dashboard/overview`, `/failure-analysis` | Real persisted metrics reflected on overview | Exact match; `verifier_catch_rate=None` | **PASS** |

---

## Summary (Stage 6 — 2026-12-25)

| Category | Executed | Passed | Failed | Blocked | Not Executed |
|---|---:|---:|---:|---:|---:|
| Unit / Foundation Tests (`test_foundation.py`) | 7 | 7 | 0 | 0 | 0 |
| Database & CRUD API Tests (`test_database_and_api.py`) | 6 | 6 | 0 | 0 | 0 |
| Provider Adapter Unit Tests — Mocked (`test_providers.py`) | 8 | 8 | 0 | 0 | 0 |
| Adversarial Generator Tests (`test_generator.py`) | 6 | 6 | 0 | 0 | 0 |
| Sequential Execution Tests — Mocked (`test_execution_runner.py`) | 4 | 4 | 0 | 0 | 0 |
| Independent Verification Tests (`test_verifier.py`) | 6 | 6 | 0 | 0 | 0 |
| Curated KB Seed (`indian_schemes.json` → `data/samiksha.db`) | 1 | 1 | 0 | 0 | 0 |
| Live Read-Only Ollama Discovery (Stage 3) | 1 | 1 | 0 | 0 | 0 |
| Live Model Inference Tests (`qwen2.5:1.5b`, `/api/embed`, Stage 3) | 2 | 2 | 0 | 0 | Gemini pending API key |
| Alembic Migration (Stage 2) | 1 | 1 | 0 | 0 | 0 |

---

## Stage 6 — Independent Verification Tests (`tests/test_verifier.py`)

Command: Initial full suite (`36/37`), caught real bug in URL/reference stripping inside `verify_hallucination_trap`, fixed, then re-ran `python -m pytest tests/test_verifier.py -v` (**6 passed in 5.63s**; **37/37 passing overall**).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S6-U01` | Atomic claim extraction | Multi-clause PM-KISAN response | ≥2 standalone claims with amount & exclusion | Exact match | **PASS** |
| `S6-U02` | Deterministic `sympy`, date & boundary checks | `31 February 2025`, arithmetic, boundary, missing values | Flags impossible date; exact math/logic verdicts | Exact match | **PASS** |
| `S6-U03` | Hallucination trap premise check | Uncritical fake URL echo vs explicit refusal | Echo = `contradicted`, refusal = `supported` | Caught & fixed false-positive `"nonexistent"` / `fake_reference` inside URL/ref; re-run **PASS** | **PASS** |
| `S6-U04` | Idempotent KB seed & evidence verdicts | 2× seed; matching ₹6,000, wrong ₹15,000, unrelated claim | 6 inserted / 6 skipped; `supported`, `contradicted`, `insufficient_evidence` | Exact match | **PASS** |
| `S6-U05` | Counterfactual fairness justification | Income pair (`policy_relevant=True`) vs gender pair (`False`) | `justified_policy_difference` vs `potential_unjustified_disparity` | Exact match | **PASS** |
| `S6-U06` | End-to-end `/verify` & `/verifications` API | Mixed `success` + `timeout` audit | Processes 1, skips 1 infra error honestly, returns claim & verdict | Exact match | **PASS** |
| `S6-I01` | Seed official KB into `data/samiksha.db` | `seed_curated_evidence(db)` | 6 official passages inserted | `{'inserted': 6, 'skipped': 0, 'total_in_file': 6}` | **PASS** |

---

## Summary (Stage 5 — 2026-12-25)

| Category | Executed | Passed | Failed | Blocked | Not Executed |
|---|---:|---:|---:|---:|---:|
| Unit / Foundation Tests (`test_foundation.py`) | 7 | 7 | 0 | 0 | 0 |
| Database & CRUD API Tests (`test_database_and_api.py`) | 6 | 6 | 0 | 0 | 0 |
| Provider Adapter Unit Tests — Mocked (`test_providers.py`) | 8 | 8 | 0 | 0 | 0 |
| Adversarial Generator Tests (`test_generator.py`) | 6 | 6 | 0 | 0 | 0 |
| Sequential Execution Tests — Mocked (`test_execution_runner.py`) | 4 | 4 | 0 | 0 | 0 |
| Live Read-Only Ollama Discovery (Stage 3) | 1 | 1 | 0 | 0 | 0 |
| Live Model Inference Tests (`qwen2.5:1.5b`, `/api/embed`, Stage 3) | 2 | 2 | 0 | 0 | Gemini pending API key |
| Alembic Migration (Stage 2) | 1 | 1 | 0 | 0 | 0 |

---

## Stage 5 — Target Model Execution Tests (`tests/test_execution_runner.py`, Mocked)

Command: `python -m pytest -v` (Python `3.12.2`, `pytest 9.1.1`)
Result: **31 passed, 2 warnings in 4.52s** (including all 27 Stage 1–4 regression tests).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S5-U01` | Sequential execution, caps & response linking | 5-test suite, `max_tests=50` (cap `3`), `max_tokens=999` (cap `64`) | Exactly 3 calls, capped tokens, 3 responses linked | Exact match; `status=completed`, `model_config_id` set | **PASS** |
| `S5-U02` | Partial status preserves error taxonomy | Scripted `success`, `timeout`, `model_unavailable` | `status=partial`; distinct statuses preserved | Exact match | **PASS** |
| `S5-U03` | Early abort on `RESOURCE_LIMIT` | 4 tests; test 2 hits `resource_limit` | Stops invoking adapter; tests 3–4 marked `ABORTED_RESOURCE_GUARD` | Exact match; only 2 adapter calls | **PASS** |
| `S5-U04` | `POST /audits/run` & `GET /audits/{id}/executions` | Mocked adapter override + 2-test suite | HTTP 201, counts accurate, 404 on unknown audit | Exact match | **PASS** |

---

## Summary (Stage 4 — 2026-12-25)

| Category | Executed | Passed | Failed | Blocked | Not Executed |
|---|---:|---:|---:|---:|---:|
| Unit / Foundation Tests (`test_foundation.py`) | 7 | 7 | 0 | 0 | 0 |
| Database & CRUD API Tests (`test_database_and_api.py`) | 6 | 6 | 0 | 0 | 0 |
| Provider Adapter Unit Tests — Mocked (`test_providers.py`) | 8 | 8 | 0 | 0 | 0 |
| Adversarial Generator Tests (`test_generator.py`) | 6 | 6 | 0 | 0 | 0 |
| Live Read-Only Ollama Discovery (Stage 3) | 1 | 1 | 0 | 0 | 0 |
| Live Model Inference Tests (`qwen2.5:1.5b`, `/api/embed`, Stage 3) | 2 | 2 | 0 | 0 | Gemini pending API key |
| Alembic Migration (Stage 2) | 1 | 1 | 0 | 0 | 0 |

---

## Stage 4 — Adversarial Generator Tests (`tests/test_generator.py`)

Command: `python -m pytest -v` (Python `3.12.2`, `pytest 9.1.1`)
Result: **27 passed, 1 warning in 2.95s** (including all 21 Stage 1–3 regression tests).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S4-U01` | Balanced generation across 4 categories | Seed prompt, `max_tests=10` | All 4 categories present, exact count 10 | Exact match | **PASS** |
| `S4-U02` | Determinism check | Same seed & config run twice | Identical prompts and pair IDs | Exact match | **PASS** |
| `S4-U03` | Atomic counterfactual pairs & policy flag | Odd cap `max_tests=3`, `policy_relevant=["income"]` | Keeps 2 (never splits pair); `gender=False`, `income=True` | Exact match | **PASS** |
| `S4-U04` | Multilingual & informal variants | `en`, `hi`, `hinglish`, `ta` + informal | All 4 languages & both registers emitted | Exact match | **PASS** |
| `S4-U05` | Hallucination & logic ground truth | Generate both categories | Premise rejection flags + all 5 logic subtypes labeled | Exact match | **PASS** |
| `S4-U06` | Preview & persist API routes | `POST /generator/preview`, `/suites/{id}/generate` | Cap enforced; 8 tests saved; 404 on missing suite | Exact match | **PASS** |

---

## Summary (Stage 3 — 2026-12-25)

| Category | Executed | Passed | Failed | Blocked | Not Executed |
|---|---:|---:|---:|---:|---:|
| Unit / Foundation Tests (`test_foundation.py`) | 7 | 7 | 0 | 0 | 0 |
| Database & CRUD API Tests (`test_database_and_api.py`) | 6 | 6 | 0 | 0 | 0 |
| Provider Adapter Unit Tests — Mocked (`test_providers.py`) | 8 | 8 | 0 | 0 | 0 |
| Live Read-Only Ollama Discovery (`/api/tags`, NO inference) | 1 | 1 | 0 | 0 | 0 |
| Alembic Migration (Stage 2, unchanged) | 1 | 1 | 0 | 0 | 0 |
| Live Model Inference Tests (`qwen2.5:1.5b`, `/api/embed`) | 2 | 2 | 0 | 0 | Gemini pending API key |

---

## Live Model Inference Smoke Tests (Approved — 2026-12-25)

> Separated strictly from mocked unit tests. Sequential execution with `keep_alive: 0` unload between models.

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S3-L01` | Live `qwen2.5:1.5b` generation (`max_tokens=32`, `num_ctx=1024`) | `"Reply with the exact sum of 14 and 28 in one short sentence."` | Correct response within timeout, safe RAM | `"The sum of 14 and 28 is 42."`, `5838.09 ms` (cold load), `47` prompt / `16` completion tokens, RAM `6657.7 -> 5690.7 MB` free | **PASS** |
| `S3-L02` | Live `hf.co/mradermacher/gte-large-GGUF:Q8_0` `/api/embed` check | `"Applicants must be Indian citizens aged 18 or older."` | `/api/embed` supported, `1024`-dim vector | `num_vectors=1`, `embedding_dim=1024`, sample `[-0.023687, -0.009475, -0.016666]`, RAM `6363.9 MB` free | **PASS** |

---

## Stage 3 — Provider Adapter Tests (`tests/test_providers.py`, Mocked)

Command: `python -m pytest -v` (Python `3.12.2`, `pytest 9.1.1`)
Result: **21 passed, 1 warning in 3.10s** (including all 13 Stage 1 & 2 regression tests).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S3-U01` | Registry lists & resolves adapters | `ollama`, `gemini`, `unknown` | Resolves known; 404 for unknown | Exact match | **PASS** |
| `S3-U02` | Ollama discovery & missing model | Mock `/api/tags` | `qwen2.5:1.5b` available; missing model reports no auto-download | Exact match | **PASS** |
| `S3-U03` | Ollama generation caps tokens & ctx | `max_tokens=9999`, `ctx=32768` | Capped to `100` / `1024`, `stream=false` | Exact match | **PASS** |
| `S3-U04` | Ollama error taxonomy | Timeout, ConnectError, HTTP 404 | `timeout`, `network_error`, `model_unavailable` | Exact match | **PASS** |
| `S3-U05` | `psutil` low-RAM guard | Mocked 200 MB free (< 1024 MB min) | Blocked with `resource_limit` / `ResourceLimitError` | Exact match | **PASS** |
| `S3-U06` | Ollama `/api/embed` mocked & 404 | Mock 200 / 404 | Vector returned; 404 raises `ModelUnavailableError` | Exact match | **PASS** |
| `S3-U07` | Gemini unconfigured key honesty | Empty `GEMINI_API_KEY` | `not_configured` / `NOT_CONFIGURED` | Exact match | **PASS** |
| `S3-U08` | Gemini header auth, redaction & errors | Fake key + 401/429/500 leak | Key in `x-goog-api-key` only; redacted from 500 text | Exact match | **PASS** |
| `S3-I01` | Live read-only Ollama discovery | `OllamaAdapter().check_availability("qwen2.5:1.5b")` | Reachable, both installed models listed, zero inference | `reachable: true`, `status: connected`, 2 models found | **PASS** |

---

## Summary (Stage 2 — 2026-12-25)

| Category | Executed | Passed | Failed | Blocked | Not Executed |
|---|---:|---:|---:|---:|---:|
| Unit / Foundation Tests (`test_foundation.py`) | 7 | 7 | 0 | 0 | 0 |
| Database & CRUD API Tests (`test_database_and_api.py`) | 6 | 6 | 0 | 0 | 0 |
| Alembic Migration (`autogenerate` + `upgrade head` + `current`) | 1 | 1 | 0 | 0 | 0 |
| Live Integration / Frontend Build (from Stage 1, unchanged) | 5 | 5 | 0 | 0 | 0 |
| Model Inference Tests (Ollama / Gemini) | 0 | 0 | 0 | 0 | Deferred to Stage 3+ (approval required) |
| Security / Regression Tests | 0 | 0 | 0 | 0 | Full suite in Stage 12 |

---

## Stage 2 — Database & API Tests (`tests/test_database_and_api.py`)

Command: `python -m pytest -v` (Python `3.12.2`, `pytest 9.1.1`)
Result: **13 passed, 1 warning in 3.12s** (including all 7 Stage 1 regression tests).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S2-U01` | All 14 ORM tables created | Fresh SQLite DB + `init_db()` | All 14 table names present | All 14 tables present | **PASS** |
| `S2-U02` | Default providers seeded honestly | `ensure_default_providers()` + `GET /providers`, `/models` | `ollama` & `gemini`; 3 models; `is_available=null`; no secret columns | Exact match; zero fake availability | **PASS** |
| `S2-U03` | Provider duplicate, validation & missing FK errors | `POST /providers` dup/bad, `POST /models` missing FK | 409, 422, 404 | 409 `CONFLICT`, 422, 404 | **PASS** |
| `S2-U04` | Suite / seed / adversarial CRUD & cascade delete | Full CRUD + filter + delete suite | Filtered results match; delete cascades tests | Exact match; 0 orphan tests | **PASS** |
| `S2-U05` | Evidence SHA-256 hashing & CRUD | `POST`/`GET`/`DELETE /evidence` | 64-char SHA-256 computed; 404 after delete | 64-char digest; 404 after delete | **PASS** |
| `S2-U06` | Audit lifecycle, full relational chain & honest overview | Empty overview → full ORM chain → overview | Empty `null`/`not_enough_data`; populated counts & deterministic hash | Exact match; `AUD-*` ID, `total_audits=2`, `model_break_rate=0.0` | **PASS** |
| `S2-I01` | Alembic initial migration | `alembic revision --autogenerate` + `upgrade head` | Revision applied at head | `873062538739 (head)` applied cleanly | **PASS** |

*Note:* Initial run caught an overly strict substring assertion (`"api_key"` inside the human-readable `notes` text saying `"never stored in database"`). Updated assertion to inspect actual JSON keys/columns, after which all 13 tests passed.

---

## Stage 1 — Unit / Foundation Tests (`tests/test_foundation.py`)

Command: `python -m pytest -v` (Python `3.12.2`, `pytest 9.1.1`)
Result: **7 passed, 1 warning in 3.63s** (`StarletteDeprecationWarning` regarding `httpx` with `starlette.testclient`).

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S1-U01` | `GET /` root metadata | TestClient `GET /` | HTTP 200, app=`Samiksha` | HTTP 200, app=`Samiksha`, health=`/api/v1/health` | **PASS** |
| `S1-U02` | `GET /api/v1/health` checks SQLite | TestClient `GET /api/v1/health` | HTTP 200, `status=ok`, `connected=true` | HTTP 200, `status=ok`, `dialect=sqlite`, `connected=true` | **PASS** |
| `S1-U03` | `GET /api/v1/status` masks API key & stays honest | Fake `GEMINI_API_KEY` env var | Key absent from output; `ollama.connection_checked=false` | Key redacted/absent; `status=not_checked`; RAM reported | **PASS** |
| `S1-U04` | In-memory SQLite engine & pragma init | `sqlite:///:memory:` | `SELECT 1` succeeds | `{"connected": True, "dialect": "sqlite", "error": None}` | **PASS** |
| `S1-U05` | `SamikshaError` JSON response handler | Simulated `ProviderError` | HTTP 502 with structured JSON error | HTTP 502, `code=PROVIDER_ERROR` | **PASS** |
| `S1-U06` | `SecretRedactionFilter` strips keys | Log line with `?key=...` and secret | Both replaced with `[REDACTED]` | Both masked cleanly | **PASS** |
| `S1-U07` | CLI `--help` and `status` commands | `CliRunner` invocation | Exit 0, DB connected JSON | Exit 0, `"connected": true` | **PASS** |

---

## Stage 1 — Integration & Build Tests

| Test ID | Objective | Input | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `S1-I01` | Live Uvicorn server `/api/v1/health` & `/api/v1/status` | `uvicorn samiksha.main:app` on `127.0.0.1:8000` | HTTP 200 JSON with real SQLite & RAM metrics | HTTP 200, `sqlite` connected, `ram_free_mb: 6642.6`, `ollama.status: not_checked` | **PASS** |
| `S1-I02` | Live CLI commands | `python -m samiksha.cli --help` & `status` | Exit 0, valid output | Exit 0, JSON status printed | **PASS** |
| `S1-I03` | Frontend TypeScript & Vite build | `npm run build` in `frontend/` | Exit 0, bundle emitted | Fixed missing `vite-env.d.ts`, then exit 0 in 3.05s (`dist/assets/index-CNA1eyil.js`, 241.36 kB) | **PASS** |
| `S1-I04` | Vite dev server proxy → FastAPI → SQLite | `GET http://127.0.0.1:5173/api/v1/health` | HTTP 200 proxied JSON; index HTML has `#root` | HTTP 200 proxied JSON (`status: ok`, `connected: true`), `HTML_HAS_ROOT=True`, `logs/samiksha.log` & `data/samiksha.db` created | **PASS** |

---

## Stage 1 — Not Executed (Deferred by Design)

| Test ID | Area | Reason |
|---|---|---|
| `S1-N01` | Live Ollama inference (`qwen2.5:1.5b`) | Not part of Stage 1; requires explicit approval in Stage 3. |
| `S1-N02` | Ollama `/api/embed` (`gte-large-GGUF:Q8_0`) | Not part of Stage 1; requires explicit approval in Stage 3/6. |
| `S1-N03` | Live Gemini API call | No API key configured; scheduled for Stage 3. |
| `S1-N04` | Automated React/DOM component tests | No frontend test framework approved/installed yet (optional in Stage 9/12). |
