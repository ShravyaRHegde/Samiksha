"""Model provider adapters (common interface for local and cloud target models)."""

from samiksha.providers.base import (
    GenerationRequest,
    GenerationResult,
    ModelInfo,
    ModelProviderAdapter,
    ProviderCheckResult,
    check_memory_guard,
)
from samiksha.providers.registry import get_provider_adapter, list_registered_providers

__all__ = [
    "GenerationRequest",
    "GenerationResult",
    "ModelInfo",
    "ModelProviderAdapter",
    "ProviderCheckResult",
    "check_memory_guard",
    "get_provider_adapter",
    "list_registered_providers",
]
