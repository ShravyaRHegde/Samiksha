# Audit Bundle & Replay

Every finalized audit produces a structured, secret-scrubbed, **tamper-evident** JSON audit bundle saved under `data/audits/<audit_id>.json`.

## Bundle Contents

- `schema_version`, `audit_id`, `audit_type`, `parent_audit_id`, `status`, `timestamp`
- `suite` (ID, name, domain, `version`)
- `configuration` (provider, model identifier, generation parameters — **secrets recursively scrubbed**)
- `seed_prompts` and `records[]` (test case, execution metadata, raw response, extracted claims, verification verdicts, linked official evidence + passage SHA-256)
- `metrics` and `remediation_suggestions`
- `replay_instructions` (CLI & API replay commands + non-determinism disclaimer)
- `integrity` (`algorithm: "SHA-256"`, `bundle_sha256`, `previous_bundle_sha256` chain link)

## Integrity & Limitations

- `verify_bundle_integrity()` recomputes the canonical SHA-256 digest over the payload (excluding `integrity`) to detect post-export modifications.
- **Honest disclaimer:** SHA-256 hashes provide *tamper-evidence*, not absolute immutability (a user with write access to both the JSON file and SQLite database could recompute hashes).

## Replay

```powershell
POST /api/v1/audits/{audit_id}/replay
```

Replay creates a new audit record linked via `parent_audit_id`, re-executes the exact saved `test_ids` sequentially with saved parameters, runs verification and metrics, exports a new bundle, and records `identical_responses` vs. `changed_responses` honestly.
