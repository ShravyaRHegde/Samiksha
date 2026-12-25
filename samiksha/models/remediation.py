"""Remediation suggestions and same-suite retest comparison records."""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from samiksha.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RemediationSuggestion(Base):
    __tablename__ = "remediation_suggestions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    audit_id: Mapped[str] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), nullable=False, index=True)
    failure_category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_change_type: Mapped[str] = mapped_column(String(40), nullable=False)
    proposed_content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="proposed", nullable=False, index=True)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class RetestResult(Base):
    __tablename__ = "retest_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    remediation_id: Mapped[int] = mapped_column(ForeignKey("remediation_suggestions.id", ondelete="CASCADE"), nullable=False, index=True)
    baseline_audit_id: Mapped[str] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), nullable=False, index=True)
    retest_audit_id: Mapped[str] = mapped_column(ForeignKey("audits.id", ondelete="CASCADE"), nullable=False, index=True)
    resolved_failures_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_failures_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unchanged_failures_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    before_metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    after_metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    delta_summary_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    verdict: Mapped[str] = mapped_column(String(30), default="inconclusive", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
