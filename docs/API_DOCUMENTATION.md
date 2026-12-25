# API Documentation

Interactive OpenAPI docs are available when running the backend at `http://127.0.0.1:8000/docs`.

## Error Format

All application and validation errors return a consistent JSON structure:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Test suite id=99 not found.",
    "detail": {}
  }
}
```

## Endpoints (Stages 1–2)

### Root & System Health
| Method | Path | Description |
|---|---|---|
| `GET` | `/` | API metadata and links. |
| `GET` | `/api/v1/health` | Live liveness + SQLite `SELECT 1` check. |
| `GET` | `/api/v1/status` | Safe config summary, RAM snapshot, honest provider state (no secrets). |

### Providers & Models
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/providers` | List configured providers. |
| `POST` | `/api/v1/providers` | Create provider (`409` on duplicate name, `422` on invalid input). |
| `GET` | `/api/v1/models` | List models (filter by `provider_id`, `role`). `is_available` stays `null` until checked. |
| `POST` | `/api/v1/models` | Register a model config under a provider. |
| `GET` | `/api/v1/providers/ollama/discover` | Read-only Ollama `/api/tags` discovery (optional `?sync_database=true`). Never pulls models. |
| `POST` | `/api/v1/providers/{provider_name}/check` | Real non-inference connectivity check; updates `is_available` & `last_checked_at` when `sync_database=true`. |
| `POST` | `/api/v1/providers/test-generate` | Opt-in single-prompt generation test enforcing `max_response_tokens`, timeout, and RAM guard. |

### Test Suites, Seed Prompts & Adversarial Tests
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/suites` | List test suites (filter by `domain`). |
| `POST` | `/api/v1/suites` | Create a test suite. |
| `GET` | `/api/v1/suites/{suite_id}` | Get a test suite. |
| `PATCH` | `/api/v1/suites/{suite_id}` | Update suite metadata/version. |
| `DELETE` | `/api/v1/suites/{suite_id}` | Delete suite (cascades to seeds and tests). |
| `GET` | `/api/v1/suites/{suite_id}/seeds` | List seed prompts. |
| `POST` | `/api/v1/suites/{suite_id}/seeds` | Add a seed prompt. |
| `GET` | `/api/v1/suites/{suite_id}/tests` | List adversarial tests (filter by `category`, `language`). |
| `POST` | `/api/v1/suites/{suite_id}/tests` | Add an adversarial test. |

### Adversarial Generator
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/generator/preview` | Preview balanced deterministic tests across 4 categories (no DB write, respects `MAX_TESTS_PER_RUN`). |
| `POST` | `/api/v1/suites/{suite_id}/generate` | Generate and persist seed prompt + adversarial tests into a suite. |

### Evidence Sources
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/evidence` | List curated evidence (`domain`, `scheme_name`, `official_only`). |
| `POST` | `/api/v1/evidence` | Add evidence passage (server computes `content_sha256`). |
| `GET` | `/api/v1/evidence/{evidence_id}` | Get evidence source. |
| `DELETE` | `/api/v1/evidence/{evidence_id}` | Delete evidence source. |

### Verification Engine
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/evidence/seed` | Idempotently seed curated official PM-KISAN & AB PM-JAY evidence passages. |
| `POST` | `/api/v1/audits/{audit_id}/verify` | Run independent grounded verification over all successful responses in an audit. |
| `GET` | `/api/v1/audits/{audit_id}/verifications` | Retrieve extracted claims, verdicts, supporting evidence, and counterfactual fairness report. |

### Metrics & Failure Analysis
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/audits/{audit_id}/metrics/compute` | Compute and persist transparent metrics (`NULL` / `"not_enough_data"` when denominators are 0). |
| `GET` | `/api/v1/audits/{audit_id}/metrics` | Retrieve persisted metrics with numerators, denominators, and breakdowns. |
| `GET` | `/api/v1/metrics/failure-analysis` | Cross-audit failure distribution, counterfactual summary, and language × category heatmap. |

### Audit Bundles & Replay
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/audits/{audit_id}/bundle` | Export secret-scrubbed SHA-256 JSON bundle (`?download=true` for attachment). |
| `POST` | `/api/v1/audits/bundle/verify` | Verify tamper-evident SHA-256 integrity of a bundle JSON object. |
| `POST` | `/api/v1/audits/{audit_id}/replay` | Replay saved test suite sequentially, verify, compute metrics, and return response diffs. |

### Audits & Dashboard Overview
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/audits` | List audits (`status`, `limit`). |
| `POST` | `/api/v1/audits` | Create an audit (`AUD-YYYYMMDD-NNNN`), capturing suite version & previous bundle hash. |
| `GET` | `/api/v1/audits/{audit_id}` | Get audit detail with `execution_count` and `metrics`. |
| `PATCH` | `/api/v1/audits/{audit_id}/status` | Transition audit status (`started_at`/`completed_at` set automatically). |
| `POST` | `/api/v1/audits/run` | Execute a suite sequentially against a target model (enforces RAM/token/test/timeout caps). |
| `GET` | `/api/v1/audits/{audit_id}/executions` | List all executions joined with test cases and captured responses. |
| `GET` | `/api/v1/dashboard/overview` | Live database counts and latest metrics (`null` / `"not_enough_data"` when empty). |
