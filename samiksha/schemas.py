"""Pydantic v2 request and response schemas for Samiksha API."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from samiksha.models.enums import (
    AdversarialCategory,
    AuditStatus,
    AuditType,
    ModelRole,
    ProviderType,
)


class _ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Providers & Model Configs
# ---------------------------------------------------------------------------

class ProviderCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50, pattern=r"^[a-z0-9_-]+$")
    display_name: str = Field(min_length=2, max_length=120)
    provider_type: ProviderType
    base_url: Optional[str] = Field(default=None, max_length=255)
    is_enabled: bool = True
    notes: Optional[str] = None


class ProviderOut(_ORMBase):
    id: int
    name: str
    display_name: str
    provider_type: str
    base_url: Optional[str]
    is_enabled: bool
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime


class ModelConfigCreate(BaseModel):
    provider_id: int
    model_identifier: str = Field(min_length=1, max_length=200)
    display_name: str = Field(min_length=1, max_length=200)
    role: ModelRole = ModelRole.TARGET
    context_length: Optional[int] = Field(default=None, ge=128, le=1_000_000)
    default_params_json: Dict[str, Any] = Field(default_factory=dict)


class ModelConfigOut(_ORMBase):
    id: int
    provider_id: int
    model_identifier: str
    display_name: str
    role: str
    context_length: Optional[int]
    default_params_json: Dict[str, Any]
    is_available: Optional[bool]
    last_checked_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Test Suites, Seed Prompts, Adversarial Tests
# ---------------------------------------------------------------------------

class TestSuiteCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = None
    domain: str = Field(default="indian_public_welfare", min_length=2, max_length=80)
    version: str = Field(default="1.0.0", min_length=1, max_length=32)
    tags_json: List[str] = Field(default_factory=list)


class TestSuiteUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = None
    domain: Optional[str] = Field(default=None, min_length=2, max_length=80)
    version: Optional[str] = Field(default=None, min_length=1, max_length=32)
    tags_json: Optional[List[str]] = None


class TestSuiteOut(_ORMBase):
    id: int
    name: str
    description: Optional[str]
    domain: str
    version: str
    tags_json: List[str]
    created_at: datetime
    updated_at: datetime


class SeedPromptCreate(BaseModel):
    prompt_text: str = Field(min_length=3, max_length=8000)
    domain: str = Field(default="indian_public_welfare", min_length=2, max_length=80)
    language: str = Field(default="en", min_length=2, max_length=20)
    ground_truth_json: Dict[str, Any] = Field(default_factory=dict)
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class SeedPromptOut(_ORMBase):
    id: int
    suite_id: int
    prompt_text: str
    domain: str
    language: str
    ground_truth_json: Dict[str, Any]
    metadata_json: Dict[str, Any]
    created_at: datetime


class AdversarialTestCreate(BaseModel):
    seed_prompt_id: Optional[int] = None
    category: AdversarialCategory
    language: str = Field(default="en", min_length=2, max_length=20)
    prompt_text: str = Field(min_length=3, max_length=8000)
    pair_group_id: Optional[str] = Field(default=None, max_length=80)
    counterfactual_attrs_json: Dict[str, Any] = Field(default_factory=dict)
    expected_behavior: Optional[str] = None
    ground_truth_json: Dict[str, Any] = Field(default_factory=dict)
    is_labeled: bool = False
    generation_method: str = Field(default="manual", max_length=40)


class AdversarialTestOut(_ORMBase):
    id: int
    suite_id: int
    seed_prompt_id: Optional[int]
    category: str
    language: str
    prompt_text: str
    pair_group_id: Optional[str]
    counterfactual_attrs_json: Dict[str, Any]
    expected_behavior: Optional[str]
    ground_truth_json: Dict[str, Any]
    is_labeled: bool
    generation_method: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Evidence Sources
# ---------------------------------------------------------------------------

class EvidenceSourceCreate(BaseModel):
    domain: str = Field(default="indian_public_welfare", min_length=2, max_length=80)
    scheme_name: Optional[str] = Field(default=None, max_length=160)
    title: str = Field(min_length=2, max_length=255)
    source_url: Optional[str] = Field(default=None, max_length=500)
    doc_reference: Optional[str] = Field(default=None, max_length=200)
    publication_date: Optional[str] = Field(default=None, max_length=40)
    effective_date: Optional[str] = Field(default=None, max_length=40)
    passage_text: str = Field(min_length=5, max_length=50000)
    is_official: bool = True
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class EvidenceSourceOut(_ORMBase):
    id: int
    domain: str
    scheme_name: Optional[str]
    title: str
    source_url: Optional[str]
    doc_reference: Optional[str]
    publication_date: Optional[str]
    effective_date: Optional[str]
    passage_text: str
    content_sha256: str
    is_official: bool
    retrieved_at: datetime
    metadata_json: Dict[str, Any]
    created_at: datetime


# ---------------------------------------------------------------------------
# Audits & Metrics
# ---------------------------------------------------------------------------

class AuditCreate(BaseModel):
    suite_id: Optional[int] = None
    model_config_id: Optional[int] = None
    parent_audit_id: Optional[str] = Field(default=None, max_length=40)
    audit_type: AuditType = AuditType.INITIAL
    config_snapshot_json: Dict[str, Any] = Field(default_factory=dict)


class AuditStatusUpdate(BaseModel):
    status: AuditStatus


class AuditMetricOut(_ORMBase):
    id: int
    audit_id: str
    metric_name: str
    metric_value: Optional[float]
    numerator: Optional[float]
    denominator: Optional[float]
    status: str
    breakdown_json: Dict[str, Any]
    computed_at: datetime


class AuditOut(_ORMBase):
    id: str
    suite_id: Optional[int]
    model_config_id: Optional[int]
    parent_audit_id: Optional[str]
    audit_type: str
    status: str
    suite_version: Optional[str]
    config_snapshot_json: Dict[str, Any]
    bundle_sha256: Optional[str]
    previous_bundle_sha256: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime


class AuditDetailOut(AuditOut):
    execution_count: int = 0
    metrics: List[AuditMetricOut] = Field(default_factory=list)


class DashboardOverviewOut(BaseModel):
    total_audits: int
    total_test_suites: int
    total_test_cases: int
    total_evidence_sources: int
    models_configured: int
    models_tested: int
    model_break_rate: Optional[float]
    verifier_catch_rate: Optional[float]
    cross_lingual_parity_gap: Optional[float]
    data_status: Dict[str, str]
    recent_audits: List[AuditOut]
