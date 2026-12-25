"""API endpoints for computing and inspecting audit metrics and failure analysis."""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.db import get_db
from samiksha.errors import NotFoundError
from samiksha.models.execution import Audit
from samiksha.models.verification import AuditMetric
from samiksha.services.metrics import compute_and_store_audit_metrics, get_aggregated_failure_analysis

router = APIRouter(prefix="/api/v1", tags=["Metrics & Analysis"])


@router.post("/audits/{audit_id}/metrics/compute", summary="Compute and persist transparent audit metrics")
def compute_audit_metrics_endpoint(audit_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return compute_and_store_audit_metrics(db, audit_id)


@router.get("/audits/{audit_id}/metrics", summary="Retrieve persisted metrics for an audit")
def get_audit_metrics_endpoint(audit_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    if db.get(Audit, audit_id) is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")
    rows = list(
        db.scalars(select(AuditMetric).where(AuditMetric.audit_id == audit_id).order_by(AuditMetric.metric_name))
    )
    return {
        "audit_id": audit_id,
        "count": len(rows),
        "metrics": [
            {
                "name": r.metric_name,
                "value": r.metric_value,
                "numerator": r.numerator,
                "denominator": r.denominator,
                "status": r.status,
                "breakdown": r.breakdown_json,
                "computed_at": r.computed_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.get("/metrics/failure-analysis", summary="Cross-audit failure distribution and language × category heatmap")
def failure_analysis_endpoint(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return get_aggregated_failure_analysis(db)
