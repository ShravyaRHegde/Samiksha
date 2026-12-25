"""API endpoints for executing audits sequentially and inspecting captured responses."""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.config import get_settings
from samiksha.db import get_db
from samiksha.errors import NotFoundError
from samiksha.models.enums import AuditType
from samiksha.models.execution import Audit, ModelExecution, ModelResponse
from samiksha.models.testing import AdversarialTest
from samiksha.providers.base import ModelProviderAdapter
from samiksha.services.execution_runner import ExecutionRunConfig, run_audit_suite

router = APIRouter(prefix="/api/v1/audits", tags=["Executions"])


class RunAuditRequest(BaseModel):
    suite_id: int
    provider: str = Field(min_length=2, max_length=50)
    model_identifier: str = Field(min_length=1, max_length=200)
    system_prompt: Optional[str] = Field(default=None, max_length=4000)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tests: Optional[int] = Field(default=None, ge=1, le=200)
    max_tokens: Optional[int] = Field(default=None, ge=16, le=4096)
    context_length: Optional[int] = Field(default=None, ge=256, le=32768)
    timeout_seconds: Optional[int] = Field(default=None, ge=5, le=300)
    test_ids: Optional[List[int]] = None
    audit_type: AuditType = AuditType.INITIAL
    parent_audit_id: Optional[str] = None
    abort_on_resource_limit: bool = True


def _get_adapter_override() -> Optional[ModelProviderAdapter]:
    """Hook for dependency_overrides in unit tests."""
    return None


@router.post("/run", status_code=status.HTTP_201_CREATED, summary="Execute a test suite sequentially against a target model")
def run_audit_endpoint(
    payload: RunAuditRequest,
    db: Session = Depends(get_db),
    adapter_override: Optional[ModelProviderAdapter] = Depends(_get_adapter_override),
) -> Dict[str, Any]:
    settings = get_settings()
    cfg = ExecutionRunConfig(
        provider_name=payload.provider,
        model_identifier=payload.model_identifier,
        system_prompt=payload.system_prompt,
        temperature=payload.temperature,
        max_tests=payload.max_tests or settings.max_tests_per_run,
        max_tokens=payload.max_tokens or settings.max_response_tokens,
        context_length=payload.context_length,
        timeout_seconds=payload.timeout_seconds or settings.request_timeout_seconds,
        test_ids=payload.test_ids,
        audit_type=payload.audit_type,
        parent_audit_id=payload.parent_audit_id,
        abort_on_resource_limit=payload.abort_on_resource_limit,
    )
    audit = run_audit_suite(db, suite_id=payload.suite_id, config=cfg, adapter=adapter_override, settings=settings)

    executions = list(db.scalars(select(ModelExecution).where(ModelExecution.audit_id == audit.id)))
    status_counts: Dict[str, int] = {}
    for ex in executions:
        status_counts[ex.status] = status_counts.get(ex.status, 0) + 1

    return {
        "audit_id": audit.id,
        "suite_id": audit.suite_id,
        "suite_version": audit.suite_version,
        "status": audit.status,
        "audit_type": audit.audit_type,
        "total_executions": len(executions),
        "status_counts": status_counts,
        "started_at": audit.started_at.isoformat() if audit.started_at else None,
        "completed_at": audit.completed_at.isoformat() if audit.completed_at else None,
        "config_snapshot": audit.config_snapshot_json,
    }


@router.get("/{audit_id}/executions", summary="List all executions and captured responses for an audit")
def list_audit_executions(audit_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    audit = db.get(Audit, audit_id)
    if audit is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")

    rows = db.execute(
        select(ModelExecution, AdversarialTest, ModelResponse)
        .join(AdversarialTest, AdversarialTest.id == ModelExecution.test_id)
        .outerjoin(ModelResponse, ModelResponse.execution_id == ModelExecution.id)
        .where(ModelExecution.audit_id == audit_id)
        .order_by(ModelExecution.id.asc())
    ).all()

    items: List[Dict[str, Any]] = []
    for ex, test_case, resp in rows:
        items.append(
            {
                "execution_id": ex.id,
                "test_id": test_case.id,
                "category": test_case.category,
                "language": test_case.language,
                "pair_group_id": test_case.pair_group_id,
                "prompt_text": test_case.prompt_text,
                "provider": ex.provider_name,
                "model_identifier": ex.model_identifier,
                "status": ex.status,
                "error_code": ex.error_code,
                "error_message": ex.error_message,
                "latency_ms": ex.latency_ms,
                "response_id": resp.id if resp else None,
                "response_text": resp.raw_text if resp else None,
                "token_count_prompt": resp.token_count_prompt if resp else None,
                "token_count_completion": resp.token_count_completion if resp else None,
                "finish_reason": resp.finish_reason if resp else None,
            }
        )

    return {"audit_id": audit_id, "count": len(items), "executions": items}
