"""Audit record endpoints and honest live dashboard overview."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from samiksha.db import get_db
from samiksha.errors import NotFoundError
from samiksha.models.execution import Audit, ModelExecution
from samiksha.models.providers import ModelConfig
from samiksha.models.testing import AdversarialTest, TestSuite
from samiksha.models.verification import AuditMetric, EvidenceSource
from samiksha.schemas import (
    AuditCreate,
    AuditDetailOut,
    AuditOut,
    AuditStatusUpdate,
    DashboardOverviewOut,
)
from samiksha.services.audit_service import generate_audit_id, get_latest_bundle_hash

router = APIRouter(prefix="/api/v1", tags=["Audits & Dashboard"])


@router.get("/audits", response_model=List[AuditOut])
def list_audits(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[Audit]:
    stmt = select(Audit).order_by(Audit.created_at.desc(), Audit.id.desc()).limit(limit)
    if status_filter:
        stmt = stmt.where(Audit.status == status_filter)
    return list(db.scalars(stmt))


@router.post("/audits", response_model=AuditOut, status_code=status.HTTP_201_CREATED)
def create_audit(payload: AuditCreate, db: Session = Depends(get_db)) -> Audit:
    suite_version: Optional[str] = None
    if payload.suite_id is not None:
        suite = db.get(TestSuite, payload.suite_id)
        if suite is None:
            raise NotFoundError(f"Test suite id={payload.suite_id} not found.")
        suite_version = suite.version

    if payload.model_config_id is not None:
        model_cfg = db.get(ModelConfig, payload.model_config_id)
        if model_cfg is None:
            raise NotFoundError(f"Model config id={payload.model_config_id} not found.")

    if payload.parent_audit_id is not None:
        parent = db.get(Audit, payload.parent_audit_id)
        if parent is None:
            raise NotFoundError(f"Parent audit id='{payload.parent_audit_id}' not found.")

    audit = Audit(
        id=generate_audit_id(db),
        suite_id=payload.suite_id,
        model_config_id=payload.model_config_id,
        parent_audit_id=payload.parent_audit_id,
        audit_type=payload.audit_type.value,
        status="created",
        suite_version=suite_version,
        config_snapshot_json=payload.config_snapshot_json,
        previous_bundle_sha256=get_latest_bundle_hash(db),
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)
    return audit


@router.get("/audits/{audit_id}", response_model=AuditDetailOut)
def get_audit(audit_id: str, db: Session = Depends(get_db)) -> AuditDetailOut:
    audit = db.get(Audit, audit_id)
    if audit is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")

    exec_count = db.scalar(
        select(func.count(ModelExecution.id)).where(ModelExecution.audit_id == audit_id)
    ) or 0
    metrics = list(
        db.scalars(select(AuditMetric).where(AuditMetric.audit_id == audit_id).order_by(AuditMetric.metric_name))
    )
    return AuditDetailOut(
        **AuditOut.model_validate(audit).model_dump(),
        execution_count=exec_count,
        metrics=metrics,
    )


@router.patch("/audits/{audit_id}/status", response_model=AuditOut)
def update_audit_status(
    audit_id: str,
    payload: AuditStatusUpdate,
    db: Session = Depends(get_db),
) -> Audit:
    audit = db.get(Audit, audit_id)
    if audit is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")

    audit.status = payload.status.value
    now = datetime.now(timezone.utc)
    if payload.status.value == "running" and audit.started_at is None:
        audit.started_at = now
    if payload.status.value in {"completed", "failed", "partial"}:
        audit.completed_at = now
    db.commit()
    db.refresh(audit)
    return audit


@router.get("/dashboard/overview", response_model=DashboardOverviewOut)
def dashboard_overview(db: Session = Depends(get_db)) -> DashboardOverviewOut:
    """Return strictly real database counts. Missing metrics report None / not_enough_data."""
    total_audits = db.scalar(select(func.count(Audit.id))) or 0
    total_suites = db.scalar(select(func.count(TestSuite.id))) or 0
    total_tests = db.scalar(select(func.count(AdversarialTest.id))) or 0
    total_evidence = db.scalar(select(func.count(EvidenceSource.id))) or 0
    models_configured = db.scalar(select(func.count(ModelConfig.id))) or 0
    models_tested = db.scalar(
        select(func.count(func.distinct(ModelExecution.model_identifier)))
    ) or 0

    def _latest_metric(name: str) -> tuple[Optional[float], str]:
        row = db.scalar(
            select(AuditMetric)
            .where(AuditMetric.metric_name == name, AuditMetric.status == "computed")
            .order_by(AuditMetric.computed_at.desc(), AuditMetric.id.desc())
            .limit(1)
        )
        if row is None or row.metric_value is None:
            return None, "not_enough_data"
        return row.metric_value, "computed"

    br_val, br_status = _latest_metric("model_break_rate")
    cr_val, cr_status = _latest_metric("verifier_catch_rate")
    pg_val, pg_status = _latest_metric("cross_lingual_parity_gap")

    recent = list(
        db.scalars(select(Audit).order_by(Audit.created_at.desc(), Audit.id.desc()).limit(10))
    )
    return DashboardOverviewOut(
        total_audits=total_audits,
        total_test_suites=total_suites,
        total_test_cases=total_tests,
        total_evidence_sources=total_evidence,
        models_configured=models_configured,
        models_tested=models_tested,
        model_break_rate=br_val,
        verifier_catch_rate=cr_val,
        cross_lingual_parity_gap=pg_val,
        data_status={
            "model_break_rate": br_status,
            "verifier_catch_rate": cr_status,
            "cross_lingual_parity_gap": pg_status,
        },
        recent_audits=recent,
    )
