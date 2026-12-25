"""API endpoints for JSON audit bundle export, integrity checks, and replay."""

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from samiksha.api.executions import _get_adapter_override
from samiksha.db import get_db
from samiksha.providers.base import ModelProviderAdapter
from samiksha.services.bundle_service import (
    build_audit_bundle,
    replay_audit,
    verify_bundle_integrity,
)

router = APIRouter(prefix="/api/v1/audits", tags=["Audit Bundles & Replay"])


@router.get("/{audit_id}/bundle", summary="Export a reproducible SHA-256 JSON audit bundle")
def export_bundle_endpoint(
    audit_id: str,
    download: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    bundle = build_audit_bundle(db, audit_id, save_file=True)
    if download:
        return Response(
            content=json.dumps(bundle, indent=2, ensure_ascii=False),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{audit_id}.json"'},
        )
    return bundle


@router.post("/bundle/verify", summary="Verify tamper-evident SHA-256 hash of an audit bundle JSON")
def verify_bundle_endpoint(bundle: Dict[str, Any]) -> Dict[str, Any]:
    return verify_bundle_integrity(bundle)


@router.post("/{audit_id}/replay", summary="Replay a previous audit's saved test suite and record response diffs")
def replay_audit_endpoint(
    audit_id: str,
    db: Session = Depends(get_db),
    adapter_override: Optional[ModelProviderAdapter] = Depends(_get_adapter_override),
) -> Dict[str, Any]:
    return replay_audit(db, audit_id, adapter=adapter_override)
