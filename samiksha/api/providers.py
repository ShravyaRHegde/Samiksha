"""Model provider and model configuration API endpoints (no secrets stored)."""

from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from samiksha.config import get_settings
from samiksha.db import get_db
from samiksha.errors import NotFoundError, SamikshaError
from samiksha.models.providers import ModelConfig, ModelProvider
from samiksha.providers.base import GenerationRequest
from samiksha.providers.registry import get_provider_adapter
from samiksha.schemas import ModelConfigCreate, ModelConfigOut, ProviderCreate, ProviderOut

router = APIRouter(prefix="/api/v1", tags=["Providers & Models"])


class ProviderCheckRequest(BaseModel):
    model_identifier: Optional[str] = Field(default=None, max_length=200)
    sync_database: bool = True


class TestGenerateRequest(BaseModel):
    provider: str = Field(min_length=2, max_length=50)
    model_identifier: str = Field(min_length=1, max_length=200)
    prompt: str = Field(min_length=1, max_length=4000)
    system_prompt: Optional[str] = Field(default=None, max_length=2000)
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=128, ge=16, le=512)
    timeout_seconds: int = Field(default=60, ge=5, le=120)


@router.get("/providers", response_model=List[ProviderOut])
def list_providers(db: Session = Depends(get_db)) -> List[ModelProvider]:
    return list(db.scalars(select(ModelProvider).order_by(ModelProvider.name)))


@router.post("/providers", response_model=ProviderOut, status_code=status.HTTP_201_CREATED)
def create_provider(payload: ProviderCreate, db: Session = Depends(get_db)) -> ModelProvider:
    provider = ModelProvider(
        name=payload.name,
        display_name=payload.display_name,
        provider_type=payload.provider_type.value,
        base_url=payload.base_url,
        is_enabled=payload.is_enabled,
        notes=payload.notes,
    )
    db.add(provider)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SamikshaError(
            f"Provider '{payload.name}' already exists.",
            code="CONFLICT",
            status_code=409,
        ) from exc
    db.refresh(provider)
    return provider


@router.get("/models", response_model=List[ModelConfigOut])
def list_models(
    provider_id: Optional[int] = Query(default=None),
    role: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[ModelConfig]:
    stmt = select(ModelConfig).order_by(ModelConfig.provider_id, ModelConfig.model_identifier)
    if provider_id is not None:
        stmt = stmt.where(ModelConfig.provider_id == provider_id)
    if role is not None:
        stmt = stmt.where(ModelConfig.role == role)
    return list(db.scalars(stmt))


@router.post("/models", response_model=ModelConfigOut, status_code=status.HTTP_201_CREATED)
def register_model(payload: ModelConfigCreate, db: Session = Depends(get_db)) -> ModelConfig:
    provider = db.get(ModelProvider, payload.provider_id)
    if provider is None:
        raise NotFoundError(f"Provider id={payload.provider_id} not found.")
    model = ModelConfig(
        provider_id=payload.provider_id,
        model_identifier=payload.model_identifier,
        display_name=payload.display_name,
        role=payload.role.value,
        context_length=payload.context_length,
        default_params_json=payload.default_params_json,
        is_available=None,  # Never assume available until real check runs
    )
    db.add(model)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SamikshaError(
            f"Model '{payload.model_identifier}' is already registered under provider '{provider.name}'.",
            code="CONFLICT",
            status_code=409,
        ) from exc
    db.refresh(model)
    return model


@router.get("/providers/ollama/discover", summary="Discover installed local Ollama models (no download, no inference)")
def discover_ollama_models(
    sync_database: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    adapter = get_provider_adapter("ollama", settings=get_settings())
    result = adapter.check_availability()
    now = datetime.now(timezone.utc)

    if sync_database and result.reachable:
        ollama_provider = db.scalar(select(ModelProvider).where(ModelProvider.name == "ollama"))
        if ollama_provider is not None:
            discovered_ids = {m.model_identifier for m in result.models}
            existing_models = list(
                db.scalars(select(ModelConfig).where(ModelConfig.provider_id == ollama_provider.id))
            )
            for cfg in existing_models:
                cfg.is_available = cfg.model_identifier in discovered_ids
                cfg.last_checked_at = now
            db.commit()

    return {
        "provider": result.provider,
        "reachable": result.reachable,
        "status": result.status,
        "error_code": result.error_code,
        "error_message": result.error_message,
        "models": [asdict(m) for m in result.models],
        "checked_at": now.isoformat(),
    }


@router.post("/providers/{provider_name}/check", summary="Run a real non-inference availability check")
def check_provider_connectivity(
    provider_name: str,
    payload: ProviderCheckRequest = ProviderCheckRequest(),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    adapter = get_provider_adapter(provider_name, settings=get_settings())
    result = adapter.check_availability(model_identifier=payload.model_identifier)
    now = datetime.now(timezone.utc)

    if payload.sync_database:
        provider_row = db.scalar(select(ModelProvider).where(ModelProvider.name == provider_name.strip().lower()))
        if provider_row is not None:
            discovered_ids = {m.model_identifier for m in result.models}
            models_q = select(ModelConfig).where(ModelConfig.provider_id == provider_row.id)
            if payload.model_identifier:
                models_q = models_q.where(ModelConfig.model_identifier == payload.model_identifier)
            for cfg in db.scalars(models_q):
                if result.reachable:
                    cfg.is_available = cfg.model_identifier in discovered_ids
                else:
                    cfg.is_available = False
                cfg.last_checked_at = now
            db.commit()

    return {
        "provider": result.provider,
        "reachable": result.reachable,
        "status": result.status,
        "model_identifier": result.model_identifier,
        "model_available": result.model_available,
        "error_code": result.error_code,
        "error_message": result.error_message,
        "discovered_count": len(result.models),
        "checked_at": now.isoformat(),
    }


@router.post("/providers/test-generate", summary="Opt-in single-prompt generation test (respects RAM/token limits)")
def test_generate(payload: TestGenerateRequest) -> Dict[str, Any]:
    settings = get_settings()
    adapter = get_provider_adapter(payload.provider, settings=settings)
    gen_res = adapter.generate(
        GenerationRequest(
            prompt=payload.prompt,
            model_identifier=payload.model_identifier,
            system_prompt=payload.system_prompt,
            temperature=payload.temperature,
            max_tokens=min(payload.max_tokens, settings.max_response_tokens),
            timeout_seconds=min(payload.timeout_seconds, settings.request_timeout_seconds),
        )
    )
    return {
        "provider": gen_res.provider,
        "model_identifier": gen_res.model_identifier,
        "status": gen_res.status.value,
        "text": gen_res.text,
        "latency_ms": gen_res.latency_ms,
        "token_count_prompt": gen_res.token_count_prompt,
        "token_count_completion": gen_res.token_count_completion,
        "finish_reason": gen_res.finish_reason,
        "error_code": gen_res.error_code,
        "error_message": gen_res.error_message,
        "metadata": gen_res.metadata,
    }
