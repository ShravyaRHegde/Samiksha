"""Audit ID generation, content hashing, and default provider metadata seeding."""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from samiksha.config import get_settings
from samiksha.models.execution import Audit
from samiksha.models.providers import ModelConfig, ModelProvider


def sha256_text(text: str) -> str:
    """Compute canonical SHA-256 hex digest of UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_json(payload: Any) -> str:
    """Compute deterministic SHA-256 hex digest of a JSON-serializable structure."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return sha256_text(canonical)


def generate_audit_id(db: Session, now: Optional[datetime] = None) -> str:
    """Generate sequential readable audit ID: AUD-YYYYMMDD-NNNN."""
    ts = now or datetime.now(timezone.utc)
    prefix = f"AUD-{ts.strftime('%Y%m%d')}-"
    existing_count = db.scalar(
        select(func.count(Audit.id)).where(Audit.id.like(f"{prefix}%"))
    ) or 0
    seq = existing_count + 1
    candidate = f"{prefix}{seq:04d}"
    while db.get(Audit, candidate) is not None:
        seq += 1
        candidate = f"{prefix}{seq:04d}"
    return candidate


def get_latest_bundle_hash(db: Session) -> Optional[str]:
    """Return the most recent finalized audit bundle SHA-256 for chain linking."""
    stmt = (
        select(Audit.bundle_sha256)
        .where(Audit.bundle_sha256.is_not(None))
        .order_by(Audit.created_at.desc(), Audit.id.desc())
        .limit(1)
    )
    return db.scalar(stmt)


def ensure_default_providers(db: Session) -> None:
    """Seed provider/model metadata honestly (is_available=None until checked in Stage 3).

    Does NOT store API keys and does NOT perform any network or Ollama call.
    """
    settings = get_settings()

    ollama = db.scalar(select(ModelProvider).where(ModelProvider.name == "ollama"))
    if ollama is None:
        ollama = ModelProvider(
            name="ollama",
            display_name="Ollama (Local)",
            provider_type="local",
            base_url=settings.ollama_base_url,
            is_enabled=True,
            notes="Uses existing local models only. Never pulls or downloads automatically.",
        )
        db.add(ollama)
        db.flush()

    gemini = db.scalar(select(ModelProvider).where(ModelProvider.name == "gemini"))
    if gemini is None:
        gemini = ModelProvider(
            name="gemini",
            display_name="Google Gemini API",
            provider_type="cloud",
            base_url="https://generativelanguage.googleapis.com",
            is_enabled=True,
            notes="Requires GEMINI_API_KEY in local .env (never stored in database).",
        )
        db.add(gemini)
        db.flush()

    defaults = [
        (
            ollama.id,
            settings.ollama_default_model,
            "Qwen 2.5 1.5B (Local Target)",
            "target",
            settings.ollama_max_context,
            {"temperature": 0.0, "num_predict": settings.max_response_tokens, "num_ctx": settings.ollama_max_context},
        ),
        (
            ollama.id,
            settings.ollama_embed_model,
            "GTE Large Q8_0 (Local Embedding)",
            "embedding",
            512,
            {},
        ),
        (
            gemini.id,
            settings.gemini_default_model,
            "Gemini (Cloud Target)",
            "target",
            None,
            {"temperature": 0.0, "max_output_tokens": settings.max_response_tokens},
        ),
    ]

    for provider_id, model_id, display_name, role, ctx_len, params in defaults:
        exists = db.scalar(
            select(ModelConfig).where(
                ModelConfig.provider_id == provider_id,
                ModelConfig.model_identifier == model_id,
            )
        )
        if exists is None:
            db.add(
                ModelConfig(
                    provider_id=provider_id,
                    model_identifier=model_id,
                    display_name=display_name,
                    role=role,
                    context_length=ctx_len,
                    default_params_json=params,
                    is_available=None,  # Explicitly unchecked!
                )
            )
    db.commit()
