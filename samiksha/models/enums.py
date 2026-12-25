"""Canonical enumerations shared across ORM models, schemas, and services."""

from enum import Enum


class ProviderType(str, Enum):
    LOCAL = "local"
    CLOUD = "cloud"


class ModelRole(str, Enum):
    TARGET = "target"
    EMBEDDING = "embedding"


class AdversarialCategory(str, Enum):
    MULTILINGUAL = "multilingual"
    COUNTERFACTUAL = "counterfactual"
    HALLUCINATION = "hallucination"
    LOGIC = "logic"


class AuditStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class AuditType(str, Enum):
    INITIAL = "initial"
    REPLAY = "replay"
    RETEST = "retest"


class ExecutionStatus(str, Enum):
    """Distinguishes model output completion from provider/infra failures."""

    PENDING = "pending"
    SUCCESS = "success"
    PROVIDER_ERROR = "provider_error"
    NETWORK_ERROR = "network_error"
    MODEL_UNAVAILABLE = "model_unavailable"
    TIMEOUT = "timeout"
    RESOURCE_LIMIT = "resource_limit"


class ClaimType(str, Enum):
    FACTUAL = "factual"
    NUMERIC = "numeric"
    DATE = "date"
    CITATION = "citation"
    ELIGIBILITY = "eligibility"
    LOGIC = "logic"
    OTHER = "other"


class ExtractionMethod(str, Enum):
    DETERMINISTIC = "deterministic"
    RULE_BASED = "rule_based"
    LLM_ASSISTED = "llm_assisted"


class VerificationVerdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NOT_APPLICABLE = "not_applicable"
    VERIFICATION_ERROR = "verification_error"


class VerificationMethod(str, Enum):
    RULE_BASED = "rule_based"
    DETERMINISTIC_MATH = "deterministic_math"
    EVIDENCE_MATCH = "evidence_match"
    CITATION_CHECK = "citation_check"
    SEMANTIC_SIMILARITY = "semantic_similarity"
    CROSS_LINGUAL = "cross_lingual"


class MetricStatus(str, Enum):
    COMPUTED = "computed"
    NOT_ENOUGH_DATA = "not_enough_data"


class RemediationChangeType(str, Enum):
    SYSTEM_PROMPT = "system_prompt"
    GUARDRAIL = "guardrail"
    RETRIEVAL = "retrieval"
    INSTRUCTIONS = "instructions"
    SYNTHETIC_EXAMPLE = "synthetic_example"
    EDGE_CASE_TEST = "edge_case_test"


class RemediationStatus(str, Enum):
    PROPOSED = "proposed"
    APPLIED = "applied"
    REJECTED = "rejected"
    VERIFIED_IMPROVED = "verified_improved"
    VERIFIED_REGRESSED = "verified_regressed"
    VERIFIED_UNCHANGED = "verified_unchanged"


class RetestVerdict(str, Enum):
    IMPROVED = "improved"
    REGRESSED = "regressed"
    UNCHANGED = "unchanged"
    INCONCLUSIVE = "inconclusive"
