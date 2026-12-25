"""Common adapter interface, dataclasses, and resource guardrails."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import psutil

from samiksha.errors import ResourceLimitError
from samiksha.models.enums import ExecutionStatus


@dataclass(slots=True)
class ModelInfo:
    """Discovered model metadata (no inference required)."""

    provider: str
    model_identifier: str
    display_name: str
    size_bytes: Optional[int] = None
    capabilities: List[str] = field(default_factory=list)
    context_length: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ProviderCheckResult:
    """Result of a real (non-faked) provider/model connectivity check."""

    provider: str
    reachable: bool
    model_identifier: Optional[str] = None
    model_available: Optional[bool] = None
    status: str = "unchecked"
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    models: List[ModelInfo] = field(default_factory=list)


@dataclass(slots=True)
class GenerationRequest:
    """Normalized single-prompt request sent to any provider adapter."""

    prompt: str
    model_identifier: str
    system_prompt: Optional[str] = None
    temperature: float = 0.0
    max_tokens: int = 512
    context_length: Optional[int] = None
    timeout_seconds: int = 60
    extra_params: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GenerationResult:
    """Normalized response or classified failure from a target model call."""

    provider: str
    model_identifier: str
    status: ExecutionStatus
    text: Optional[str] = None
    latency_ms: float = 0.0
    token_count_prompt: Optional[int] = None
    token_count_completion: Optional[int] = None
    finish_reason: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_success(self) -> bool:
        return self.status == ExecutionStatus.SUCCESS and self.text is not None


def check_memory_guard(min_free_mb: int) -> Dict[str, float]:
    """Verify sufficient free RAM before local model inference or embedding.

    Raises ResourceLimitError if available memory drops below min_free_mb.
    """
    vm = psutil.virtual_memory()
    free_mb = round(vm.available / (1024 * 1024), 1)
    total_mb = round(vm.total / (1024 * 1024), 1)
    if free_mb < min_free_mb:
        raise ResourceLimitError(
            f"Insufficient free RAM for model inference: {free_mb} MB free < {min_free_mb} MB minimum.",
            detail={"ram_free_mb": free_mb, "ram_total_mb": total_mb, "min_free_mb": min_free_mb},
        )
    return {"ram_free_mb": free_mb, "ram_total_mb": total_mb, "ram_percent_used": vm.percent}


class ModelProviderAdapter(ABC):
    """Abstract adapter interface shared by Ollama, Gemini, and future providers."""

    provider_name: str

    @abstractmethod
    def list_models(self) -> List[ModelInfo]:
        """Discover available models without downloading or pulling anything."""

    @abstractmethod
    def check_availability(self, model_identifier: Optional[str] = None) -> ProviderCheckResult:
        """Perform a real connectivity check (never fakes connected status)."""

    @abstractmethod
    def generate(self, request: GenerationRequest) -> GenerationResult:
        """Execute a single prompt sequentially and return normalized output or error."""

    def embed(self, texts: List[str], model_identifier: str) -> List[List[float]]:
        """Optional embedding support; providers without embeddings raise NotImplementedError."""
        raise NotImplementedError(f"Provider '{self.provider_name}' does not implement embeddings.")
