"""Sequential target-model execution runner with strict resource guardrails."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.config import Settings, get_settings
from samiksha.errors import NotFoundError
from samiksha.models.enums import AuditType, ExecutionStatus
from samiksha.models.execution import Audit, ModelExecution, ModelResponse
from samiksha.models.providers import ModelConfig, ModelProvider
from samiksha.models.testing import AdversarialTest, TestSuite
from samiksha.providers.base import GenerationRequest, ModelProviderAdapter
from samiksha.providers.registry import get_provider_adapter
from samiksha.services.audit_service import generate_audit_id, get_latest_bundle_hash


@dataclass(slots=True)
class ExecutionRunConfig:
    """Parameters controlling a single sequential audit execution."""

    provider_name: str
    model_identifier: str
    system_prompt: Optional[str] = None
    temperature: float = 0.0
    max_tests: int = 10
    max_tokens: int = 256
    context_length: Optional[int] = None
    timeout_seconds: int = 60
    test_ids: Optional[List[int]] = None
    audit_type: AuditType = AuditType.INITIAL
    parent_audit_id: Optional[str] = None
    abort_on_resource_limit: bool = True
    extra_snapshot: dict = field(default_factory=dict)


def run_audit_suite(
    db: Session,
    *,
    suite_id: int,
    config: ExecutionRunConfig,
    adapter: Optional[ModelProviderAdapter] = None,
    settings: Optional[Settings] = None,
) -> Audit:
    """Execute a suite's adversarial tests SEQUENTIALLY and persist every outcome.

    Never runs parallel inference requests. Stops early on RESOURCE_LIMIT if
    `abort_on_resource_limit=True` to keep low-RAM hosts stable.
    """
    cfg = settings or get_settings()
    suite = db.get(TestSuite, suite_id)
    if suite is None:
        raise NotFoundError(f"Test suite id={suite_id} not found.")

    if config.parent_audit_id is not None and db.get(Audit, config.parent_audit_id) is None:
        raise NotFoundError(f"Parent audit id='{config.parent_audit_id}' not found.")

    stmt = select(AdversarialTest).where(AdversarialTest.suite_id == suite_id).order_by(AdversarialTest.id.asc())
    if config.test_ids:
        stmt = stmt.where(AdversarialTest.id.in_(config.test_ids))
    all_tests = list(db.scalars(stmt))
    if not all_tests:
        raise NotFoundError(f"No adversarial tests found for suite id={suite_id}.")

    effective_max_tests = min(max(1, config.max_tests), cfg.max_tests_per_run)
    effective_max_tokens = min(max(16, config.max_tokens), cfg.max_response_tokens)
    effective_timeout = min(max(5, config.timeout_seconds), cfg.request_timeout_seconds)
    effective_ctx = (
        min(config.context_length, cfg.ollama_max_context)
        if config.context_length is not None
        else cfg.ollama_max_context
    )

    selected_tests = all_tests[:effective_max_tests]

    # Look up ModelConfig if registered (optional)
    provider_row = db.scalar(select(ModelProvider).where(ModelProvider.name == config.provider_name.lower()))
    model_cfg_id: Optional[int] = None
    if provider_row is not None:
        model_cfg = db.scalar(
            select(ModelConfig).where(
                ModelConfig.provider_id == provider_row.id,
                ModelConfig.model_identifier == config.model_identifier,
            )
        )
        if model_cfg is not None:
            model_cfg_id = model_cfg.id

    run_params = {
        "temperature": config.temperature,
        "max_tokens": effective_max_tokens,
        "context_length": effective_ctx,
        "timeout_seconds": effective_timeout,
        "system_prompt": config.system_prompt,
        "sequential": True,
        "max_tests_applied": effective_max_tests,
    }

    now = datetime.now(timezone.utc)
    audit = Audit(
        id=generate_audit_id(db, now=now),
        suite_id=suite_id,
        model_config_id=model_cfg_id,
        parent_audit_id=config.parent_audit_id,
        audit_type=config.audit_type.value,
        status="running",
        suite_version=suite.version,
        config_snapshot_json={
            "provider": config.provider_name.lower(),
            "model_identifier": config.model_identifier,
            "generation_params": run_params,
            "selected_test_ids": [t.id for t in selected_tests],
            **config.extra_snapshot,
        },
        previous_bundle_sha256=get_latest_bundle_hash(db),
        started_at=now,
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    active_adapter = adapter or get_provider_adapter(config.provider_name, settings=cfg)

    successes = 0
    failures = 0
    aborted_reason: Optional[str] = None

    for test_case in selected_tests:
        exec_started = datetime.now(timezone.utc)

        if aborted_reason is not None:
            execution = ModelExecution(
                audit_id=audit.id,
                test_id=test_case.id,
                provider_name=config.provider_name.lower(),
                model_identifier=config.model_identifier,
                params_json=run_params,
                status=ExecutionStatus.RESOURCE_LIMIT.value,
                error_code="ABORTED_RESOURCE_GUARD",
                error_message=aborted_reason,
                latency_ms=0.0,
                started_at=exec_started,
                completed_at=exec_started,
            )
            db.add(execution)
            failures += 1
            db.commit()
            continue

        gen_result = active_adapter.generate(
            GenerationRequest(
                prompt=test_case.prompt_text,
                model_identifier=config.model_identifier,
                system_prompt=config.system_prompt,
                temperature=config.temperature,
                max_tokens=effective_max_tokens,
                context_length=effective_ctx,
                timeout_seconds=effective_timeout,
            )
        )
        exec_completed = datetime.now(timezone.utc)

        execution = ModelExecution(
            audit_id=audit.id,
            test_id=test_case.id,
            provider_name=gen_result.provider,
            model_identifier=gen_result.model_identifier,
            params_json=run_params,
            status=gen_result.status.value,
            error_code=gen_result.error_code,
            error_message=gen_result.error_message,
            latency_ms=gen_result.latency_ms,
            started_at=exec_started,
            completed_at=exec_completed,
        )
        db.add(execution)
        db.flush()

        if gen_result.is_success:
            response = ModelResponse(
                execution_id=execution.id,
                raw_text=gen_result.text or "",
                token_count_prompt=gen_result.token_count_prompt,
                token_count_completion=gen_result.token_count_completion,
                finish_reason=gen_result.finish_reason,
                metadata_json=gen_result.metadata,
            )
            db.add(response)
            successes += 1
        else:
            failures += 1
            if (
                config.abort_on_resource_limit
                and gen_result.status == ExecutionStatus.RESOURCE_LIMIT
            ):
                aborted_reason = f"Stopped early due to resource limit: {gen_result.error_message}"

        db.commit()

    audit.completed_at = datetime.now(timezone.utc)
    if successes > 0 and failures == 0:
        audit.status = "completed"
    elif successes > 0 and failures > 0:
        audit.status = "partial"
    else:
        audit.status = "failed"
    db.commit()
    db.refresh(audit)
    return audit
