"""Extensible provider adapter registry."""

from typing import Dict, List, Optional, Type

from samiksha.config import Settings
from samiksha.errors import NotFoundError
from samiksha.providers.base import ModelProviderAdapter
from samiksha.providers.gemini import GeminiAdapter
from samiksha.providers.ollama import OllamaAdapter

_ADAPTERS: Dict[str, Type[ModelProviderAdapter]] = {
    "ollama": OllamaAdapter,
    "gemini": GeminiAdapter,
}


def list_registered_providers() -> List[str]:
    """Return names of currently implemented provider adapters."""
    return sorted(_ADAPTERS.keys())


def get_provider_adapter(
    provider_name: str,
    settings: Optional[Settings] = None,
) -> ModelProviderAdapter:
    """Instantiate the registered adapter for a given provider identifier."""
    key = provider_name.strip().lower()
    adapter_cls = _ADAPTERS.get(key)
    if adapter_cls is None:
        raise NotFoundError(
            f"Unsupported model provider '{provider_name}'.",
            detail={"supported_providers": list_registered_providers()},
        )
    return adapter_cls(settings=settings)
