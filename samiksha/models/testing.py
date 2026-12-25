"""Test suite, seed prompt, and generated adversarial test ORM entities."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from samiksha.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TestSuite(Base):
    __tablename__ = "test_suites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    domain: Mapped[str] = mapped_column(String(80), default="indian_public_welfare", nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    tags_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    seed_prompts: Mapped[List["SeedPrompt"]] = relationship(
        back_populates="suite",
        cascade="all, delete-orphan",
    )
    adversarial_tests: Mapped[List["AdversarialTest"]] = relationship(
        back_populates="suite",
        cascade="all, delete-orphan",
    )


class SeedPrompt(Base):
    __tablename__ = "seed_prompts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), nullable=False, index=True)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(80), default="indian_public_welfare", nullable=False)
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False)
    ground_truth_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    suite: Mapped["TestSuite"] = relationship(back_populates="seed_prompts")
    generated_tests: Mapped[List["AdversarialTest"]] = relationship(back_populates="seed_prompt")


class AdversarialTest(Base):
    __tablename__ = "adversarial_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), nullable=False, index=True)
    seed_prompt_id: Mapped[Optional[int]] = mapped_column(ForeignKey("seed_prompts.id", ondelete="SET NULL"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # multilingual|counterfactual|hallucination|logic
    language: Mapped[str] = mapped_column(String(20), default="en", nullable=False, index=True)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    pair_group_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True, index=True)
    counterfactual_attrs_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    expected_behavior: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ground_truth_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_labeled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    generation_method: Mapped[str] = mapped_column(String(40), default="template", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    suite: Mapped["TestSuite"] = relationship(back_populates="adversarial_tests")
    seed_prompt: Mapped[Optional["SeedPrompt"]] = relationship(back_populates="generated_tests")
