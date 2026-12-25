"""Reproducible JSON audit bundle export, SHA-256 integrity checks, and replay."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.config import Settings, get_settings
from samiksha.errors import NotFoundError
from samiksha.models.enums import AuditType
from samiksha.models.execution import Audit, ModelExecution, ModelResponse
from samiksha.models.remediation import RemediationSuggestion
from samiksha.models.testing import AdversarialTest, SeedPrompt, TestSuite
from samiksha.models.verification import AuditMetric, EvidenceSource, ExtractedClaim, VerificationResult
from samiksha.providers.base import ModelProviderAdapter
from samiksha.services.audit_service import sha256_json
from samiksha.services.execution_runner import ExecutionRunConfig, run_audit_suite
from samiksha.services.metrics import compute_and_store_audit_metrics
from samiksha.verifier.engine import verify_audit

_SECRET_KEYS = re.compile(r"(api_?key|secret|password|token|authorization)", re.IGNORECASE)


def _scrub_secrets(obj: Any) -> Any:
    """Recursively strip any accidental secret-bearing key before exporting bundles."""
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            if _SECRET_KEYS.search(str(k)) and k not in ("token_count_prompt", "token_count_completion", "max_tokens", "max_output_tokens", "max_response_tokens"):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = _scrub_secrets(v)
        return cleaned
    if isinstance(obj, list):
        return [_scrub_secrets(item) for item in obj]
    return obj


def build_audit_bundle(
    db: Session,
    audit_id: str,
    *,
    settings: Optional[Settings] = None,
    save_file: bool = True,
) -> Dict[str, Any]:
    """Assemble a complete, deterministic, secret-scrubbed JSON audit bundle with SHA-256 hash."""
    cfg = settings or get_settings()
    audit = db.get(Audit, audit_id)
    if audit is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")

    suite = db.get(TestSuite, audit.suite_id) if audit.suite_id is not None else None
    exec_rows = db.execute(
        select(ModelExecution, AdversarialTest, ModelResponse)
        .join(AdversarialTest, AdversarialTest.id == ModelExecution.test_id)
        .outerjoin(ModelResponse, ModelResponse.execution_id == ModelExecution.id)
        .where(ModelExecution.audit_id == audit_id)
        .order_by(ModelExecution.id.asc())
    ).all()

    seed_ids = {t.seed_prompt_id for _ex, t, _r in exec_rows if t.seed_prompt_id is not None}
    seeds = []
    if seed_ids:
        seed_rows = db.scalars(select(SeedPrompt).where(SeedPrompt.id.in_(seed_ids)).order_by(SeedPrompt.id.asc()))
        seeds = [
            {
                "id": s.id,
                "prompt_text": s.prompt_text,
                "domain": s.domain,
                "language": s.language,
                "ground_truth": s.ground_truth_json,
            }
            for s in seed_rows
        ]

    records: List[Dict[str, Any]] = []
    for ex, tc, resp in exec_rows:
        claims_out: List[Dict[str, Any]] = []
        if resp is not None:
            claims = list(
                db.scalars(
                    select(ExtractedClaim)
                    .where(ExtractedClaim.response_id == resp.id)
                    .order_by(ExtractedClaim.claim_index.asc())
                )
            )
            for cl in claims:
                vrs = list(db.scalars(select(VerificationResult).where(VerificationResult.claim_id == cl.id)))
                verdicts_out = []
                for vr in vrs:
                    ev = db.get(EvidenceSource, vr.evidence_source_id) if vr.evidence_source_id else None
                    verdicts_out.append(
                        {
                            "verdict": vr.verdict,
                            "method": vr.method,
                            "confidence_score": vr.confidence_score,
                            "explanation": vr.explanation,
                            "failure_classification": vr.failure_classification,
                            "evidence": (
                                {
                                    "id": ev.id,
                                    "scheme_name": ev.scheme_name,
                                    "title": ev.title,
                                    "source_url": ev.source_url,
                                    "doc_reference": ev.doc_reference,
                                    "effective_date": ev.effective_date,
                                    "passage_text": ev.passage_text,
                                    "content_sha256": ev.content_sha256,
                                }
                                if ev
                                else None
                            ),
                        }
                    )
                claims_out.append(
                    {
                        "claim_index": cl.claim_index,
                        "claim_text": cl.claim_text,
                        "claim_type": cl.claim_type,
                        "extraction_method": cl.extraction_method,
                        "verifications": verdicts_out,
                    }
                )

        records.append(
            {
                "test_case": {
                    "id": tc.id,
                    "seed_prompt_id": tc.seed_prompt_id,
                    "category": tc.category,
                    "language": tc.language,
                    "prompt_text": tc.prompt_text,
                    "pair_group_id": tc.pair_group_id,
                    "counterfactual_attrs": tc.counterfactual_attrs_json,
                    "expected_behavior": tc.expected_behavior,
                    "ground_truth": tc.ground_truth_json,
                    "is_labeled": tc.is_labeled,
                },
                "execution": {
                    "provider": ex.provider_name,
                    "model_identifier": ex.model_identifier,
                    "params": _scrub_secrets(ex.params_json),
                    "status": ex.status,
                    "error_code": ex.error_code,
                    "error_message": ex.error_message,
                    "latency_ms": ex.latency_ms,
                    "started_at": ex.started_at.isoformat() if ex.started_at else None,
                    "completed_at": ex.completed_at.isoformat() if ex.completed_at else None,
                },
                "response": (
                    {
                        "raw_text": resp.raw_text,
                        "token_count_prompt": resp.token_count_prompt,
                        "token_count_completion": resp.token_count_completion,
                        "finish_reason": resp.finish_reason,
                    }
                    if resp
                    else None
                ),
                "extracted_claims": claims_out,
            }
        )

    metrics = [
        {
            "name": m.metric_name,
            "value": m.metric_value,
            "numerator": m.numerator,
            "denominator": m.denominator,
            "status": m.status,
            "breakdown": m.breakdown_json,
        }
        for m in db.scalars(select(AuditMetric).where(AuditMetric.audit_id == audit_id).order_by(AuditMetric.metric_name))
    ]

    remediations = [
        {
            "id": r.id,
            "failure_category": r.failure_category,
            "title": r.title,
            "description": r.description,
            "suggested_change_type": r.suggested_change_type,
            "status": r.status,
        }
        for r in db.scalars(select(RemediationSuggestion).where(RemediationSuggestion.audit_id == audit_id))
    ]

    payload: Dict[str, Any] = {
        "schema_version": "1.0.0",
        "audit_id": audit.id,
        "audit_type": audit.audit_type,
        "parent_audit_id": audit.parent_audit_id,
        "status": audit.status,
        "timestamp": (audit.completed_at or audit.created_at).isoformat(),
        "suite": {
            "id": suite.id if suite else audit.suite_id,
            "name": suite.name if suite else None,
            "domain": suite.domain if suite else None,
            "version": audit.suite_version or (suite.version if suite else None),
        },
        "configuration": _scrub_secrets(audit.config_snapshot_json),
        "seed_prompts": seeds,
        "records": records,
        "metrics": metrics,
        "remediation_suggestions": remediations,
        "replay_instructions": {
            "cli": f"python -m samiksha.cli replay --audit-id {audit.id}",
            "api": f"POST /api/v1/audits/{audit.id}/replay",
            "note": (
                "Replay re-runs the saved test cases and parameters sequentially, "
                "but outputs are not guaranteed to be identical across model versions or providers."
            ),
        },
    }

    digest = sha256_json(payload)
    audit.bundle_sha256 = digest
    db.commit()

    bundle = {
        **payload,
        "integrity": {
            "algorithm": "SHA-256",
            "bundle_sha256": digest,
            "previous_bundle_sha256": audit.previous_bundle_sha256,
            "note": "Tamper-evident content hash; does not imply absolute immutability.",
        },
    }

    if save_file:
        out_dir = Path(cfg.audit_export_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{audit.id}.json").write_text(
            json.dumps(bundle, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    return bundle


def verify_bundle_integrity(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Recompute SHA-256 over a bundle (excluding `integrity`) and verify match."""
    integrity = bundle.get("integrity") or {}
    recorded_hash = integrity.get("bundle_sha256")
    if not recorded_hash:
        return {"valid": False, "reason": "Missing integrity.bundle_sha256 field.", "expected": None, "computed": None}

    payload = {k: v for k, v in bundle.items() if k != "integrity"}
    computed = sha256_json(payload)
    return {
        "valid": computed == recorded_hash,
        "expected": recorded_hash,
        "computed": computed,
        "reason": "Bundle hash matches canonical payload." if computed == recorded_hash else "Bundle content has been modified since export!",
    }


def replay_audit(
    db: Session,
    audit_id: str,
    *,
    adapter: Optional[ModelProviderAdapter] = None,
    settings: Optional[Settings] = None,
    override_system_prompt: Optional[str] = None,
    audit_type: AuditType = AuditType.REPLAY,
) -> Dict[str, Any]:
    """Replay a previous audit using its saved test IDs and configuration snapshot."""
    cfg = settings or get_settings()
    parent = db.get(Audit, audit_id)
    if parent is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")
    if parent.suite_id is None:
        raise NotFoundError(f"Audit id='{audit_id}' has no linked suite_id to replay.")

    snap = parent.config_snapshot_json or {}
    gen_params = snap.get("generation_params") or {}
    provider = snap.get("provider") or "ollama"
    model_id = snap.get("model_identifier") or cfg.ollama_default_model

    # Prefer exact saved test IDs from executions table
    saved_test_ids = [
        ex.test_id
        for ex in db.scalars(
            select(ModelExecution).where(ModelExecution.audit_id == audit_id).order_by(ModelExecution.id.asc())
        )
    ]
    if not saved_test_ids:
        saved_test_ids = list(snap.get("selected_test_ids") or [])

    run_cfg = ExecutionRunConfig(
        provider_name=provider,
        model_identifier=model_id,
        system_prompt=override_system_prompt if override_system_prompt is not None else gen_params.get("system_prompt"),
        temperature=float(gen_params.get("temperature", 0.0)),
        max_tests=max(1, len(saved_test_ids)) if saved_test_ids else cfg.max_tests_per_run,
        max_tokens=int(gen_params.get("max_tokens", cfg.max_response_tokens)),
        context_length=gen_params.get("context_length"),
        timeout_seconds=int(gen_params.get("timeout_seconds", cfg.request_timeout_seconds)),
        test_ids=saved_test_ids or None,
        audit_type=audit_type,
        parent_audit_id=parent.id,
        extra_snapshot={"replayed_from": parent.id},
    )

    new_audit = run_audit_suite(db, suite_id=parent.suite_id, config=run_cfg, adapter=adapter, settings=cfg)
    verify_audit(db, new_audit.id)
    compute_and_store_audit_metrics(db, new_audit.id)
    bundle = build_audit_bundle(db, new_audit.id, settings=cfg, save_file=True)

    # Record honest response differences compared to parent audit
    parent_map = _response_text_by_test(db, parent.id)
    new_map = _response_text_by_test(db, new_audit.id)
    diffs: List[Dict[str, Any]] = []
    identical_count = 0
    for tid in saved_test_ids:
        old_t = parent_map.get(tid)
        new_t = new_map.get(tid)
        if old_t == new_t:
            identical_count += 1
        else:
            diffs.append({"test_id": tid, "changed": True, "parent_preview": (old_t or "")[:120], "replay_preview": (new_t or "")[:120]})

    return {
        "parent_audit_id": parent.id,
        "replay_audit_id": new_audit.id,
        "audit_type": new_audit.audit_type,
        "status": new_audit.status,
        "tests_replayed": len(saved_test_ids),
        "identical_responses": identical_count,
        "changed_responses": len(diffs),
        "differences": diffs,
        "bundle_sha256": bundle["integrity"]["bundle_sha256"],
        "replayed_at": datetime.now(timezone.utc).isoformat(),
    }


def _response_text_by_test(db: Session, audit_id: str) -> Dict[int, Optional[str]]:
    rows = db.execute(
        select(ModelExecution.test_id, ModelResponse.raw_text)
        .outerjoin(ModelResponse, ModelResponse.execution_id == ModelExecution.id)
        .where(ModelExecution.audit_id == audit_id)
    ).all()
    return {tid: text for tid, text in rows}
