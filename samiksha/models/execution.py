"""Audit records, target model executions, and captured responses."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from samiksha.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Audit(Base):
    __tablename__ = "audits"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)  # e.g. AUD-20261225-0001
    suite_id: Mapped[Optional[int]] = mapped_column(ForeignKey("test_suites.id", ondelete="SET NULL"), nullable=True, index=True)
    model_config_id: Mapped[Optional[int]] = mapped_column(ForeignKey("model_configs.id", ondelete="SET NULL"), nullable=True, index=True)
    parent_audit_id: Mapped[Optional[str]] = mapped_column(ForeignKey("audits.id", ondelete="SET NULL"), nullable=True, index=True)
    audit_type: Mapped[str] = mapped_column(String(20), default="initial", nullable=False)  # initial|replay|retest
    status: Mapped[str] = mapped_column(String(20), default="created", nullable=False, index=True)
    suite_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    config_snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    bundle_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    previous_bundle_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    executions: Mapped[List["ModelExecution"]] = relationship(
        back_populates="audit",
        cascade="all, delete-orphan",
    )


class ModelExecution(Base):
    __tablename__ = "model_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_id: Mapped[str] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), nullable=False, index=True)
    test_id: Mapped[int] = mapped_column(ForeignKey("adversarial_tests.id", ondelete="CASCADE"), nullable=False, index=True)
    provider_name: Mapped[str] = mapped_column(String(50), nullable=False)
    model_identifier: Mapped[str] = mapped_column(String(200), nullable=False)
    params_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    audit: Mapped["Audit"] = relationship(back_populates="executions")
    response: Mapped[Optional["ModelResponse"]] = relationship(
        back_populates="execution",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ModelResponse(Base):
    __tablename__ = "model_responses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("model_executions.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count_prompt: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    token_count_completion: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    finish_reason: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    execution: Mapped["ModelExecution"] = relationship(back_populates="response")
