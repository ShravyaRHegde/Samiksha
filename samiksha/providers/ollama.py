"""Ollama local REST provider adapter (uses httpx; NEVER pulls or downloads models)."""

import time
from typing import Any, Dict, List, Optional

import httpx

from samiksha.config import Settings, get_settings
from samiksha.errors import (
    ExecutionTimeoutError,
    ModelUnavailableError,
    ProviderError,
    ResourceLimitError,
)
from samiksha.models.enums import ExecutionStatus
from samiksha.providers.base import (
    GenerationRequest,
    GenerationResult,
    ModelInfo,
    ModelProviderAdapter,
    ProviderCheckResult,
    check_memory_guard,
)


class OllamaAdapter(ModelProviderAdapter):
    """Talks strictly to an existing local Ollama service via HTTP REST."""

    provider_name = "ollama"

    def __init__(
        self,
        settings: Optional[Settings] = None,
        *,
        base_url: Optional[str] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.base_url = (base_url or self.settings.ollama_base_url).rstrip("/")
        self._transport = transport

    def _client(self, timeout_seconds: float) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout_seconds, connect=5.0),
            transport=self._transport,
        )

    def list_models(self) -> List[ModelInfo]:
        """Discover installed local models via GET /api/tags (read-only, no inference)."""
        try:
            with self._client(timeout_seconds=10.0) as client:
                resp = client.get("/api/tags")
                resp.raise_for_status()
                payload = resp.json()
        except httpx.TimeoutException as exc:
            raise ExecutionTimeoutError("Timed out reaching Ollama /api/tags.", detail={"base_url": self.base_url}) from exc
        except httpx.ConnectError as exc:
            raise ModelUnavailableError("Ollama service is unreachable.", detail={"base_url": self.base_url}) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"Failed to query Ollama models: {exc}", detail={"base_url": self.base_url}) from exc

        models: List[ModelInfo] = []
        for item in payload.get("models", []):
            name = item.get("name") or item.get("model")
            if not name:
                continue
            details = item.get("details") or {}
            models.append(
                ModelInfo(
                    provider=self.provider_name,
                    model_identifier=name,
                    display_name=name,
                    size_bytes=item.get("size"),
                    metadata={
                        "family": details.get("family"),
                        "parameter_size": details.get("parameter_size"),
                        "quantization_level": details.get("quantization_level"),
                        "format": details.get("format"),
                        "modified_at": item.get("modified_at"),
                    },
                )
            )
        return models

    def show_model_metadata(self, model_identifier: str) -> Dict[str, Any]:
        """Read-only model metadata lookup via POST /api/show (no inference)."""
        try:
            with self._client(timeout_seconds=10.0) as client:
                resp = client.post("/api/show", json={"model": model_identifier})
                if resp.status_code == 404:
                    raise ModelUnavailableError(
                        f"Ollama model '{model_identifier}' is not installed locally.",
                        detail={"model": model_identifier},
                    )
                resp.raise_for_status()
                data = resp.json()
        except ModelUnavailableError:
            raise
        except httpx.TimeoutException as exc:
            raise ExecutionTimeoutError(f"Timed out fetching metadata for '{model_identifier}'.") from exc
        except httpx.ConnectError as exc:
            raise ModelUnavailableError("Ollama service is unreachable.", detail={"base_url": self.base_url}) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"Ollama /api/show failed: {exc}") from exc

        model_info = data.get("model_info") or {}
        arch = model_info.get("general.architecture")
        ctx_len = model_info.get(f"{arch}.context_length") if arch else None
        return {
            "model_identifier": model_identifier,
            "architecture": arch,
            "capabilities": data.get("capabilities") or [],
            "context_length": ctx_len,
            "languages": model_info.get("general.languages") or [],
            "details": data.get("details") or {},
        }

    def check_availability(self, model_identifier: Optional[str] = None) -> ProviderCheckResult:
        """Verify Ollama reachability and (optionally) exact local model presence."""
        try:
            models = self.list_models()
        except ExecutionTimeoutError as exc:
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=False,
                model_identifier=model_identifier,
                model_available=False if model_identifier else None,
                status="timeout",
                error_code=exc.code,
                error_message=exc.message,
            )
        except ModelUnavailableError as exc:
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=False,
                model_identifier=model_identifier,
                model_available=False if model_identifier else None,
                status="unreachable",
                error_code=exc.code,
                error_message=exc.message,
            )
        except ProviderError as exc:
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=False,
                model_identifier=model_identifier,
                model_available=False if model_identifier else None,
                status="error",
                error_code=exc.code,
                error_message=exc.message,
            )

        if model_identifier is None:
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=True,
                status="connected",
                models=models,
            )

        found = any(m.model_identifier == model_identifier for m in models)
        if not found:
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=True,
                model_identifier=model_identifier,
                model_available=False,
                status="model_not_found",
                error_code="MODEL_UNAVAILABLE",
                error_message=f"Model '{model_identifier}' is not installed locally in Ollama. Automatic download is disabled.",
                models=models,
            )

        return ProviderCheckResult(
            provider=self.provider_name,
            reachable=True,
            model_identifier=model_identifier,
            model_available=True,
            status="connected",
            models=models,
        )

    def generate(self, request: GenerationRequest) -> GenerationResult:
        """Execute a single prompt against an existing local Ollama model.

        Enforces free-RAM guard, max_response_tokens, ollama_max_context, and timeout.
        """
        start = time.perf_counter()

        try:
            mem_snapshot = check_memory_guard(self.settings.memory_min_free_mb)
        except ResourceLimitError as exc:
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.RESOURCE_LIMIT,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                error_code=exc.code,
                error_message=exc.message,
                metadata=exc.detail,
            )

        # Cap generation parameters safely
        max_tokens = min(request.max_tokens, self.settings.max_response_tokens)
        max_ctx = min(
            request.context_length or self.settings.ollama_max_context,
            self.settings.ollama_max_context,
        )
        timeout_s = min(request.timeout_seconds, self.settings.request_timeout_seconds)

        body: Dict[str, Any] = {
            "model": request.model_identifier,
            "prompt": request.prompt,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_predict": max_tokens,
                "num_ctx": max_ctx,
            },
        }
        if request.system_prompt:
            body["system"] = request.system_prompt

        try:
            with self._client(timeout_seconds=timeout_s) as client:
                resp = client.post("/api/generate", json=body)
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                if resp.status_code == 404:
                    return GenerationResult(
                        provider=self.provider_name,
                        model_identifier=request.model_identifier,
                        status=ExecutionStatus.MODEL_UNAVAILABLE,
                        latency_ms=latency_ms,
                        error_code="MODEL_UNAVAILABLE",
                        error_message=f"Ollama model '{request.model_identifier}' is not installed locally.",
                        metadata=mem_snapshot,
                    )
                if resp.status_code >= 400:
                    err_text = resp.text[:400]
                    return GenerationResult(
                        provider=self.provider_name,
                        model_identifier=request.model_identifier,
                        status=ExecutionStatus.PROVIDER_ERROR,
                        latency_ms=latency_ms,
                        error_code=f"HTTP_{resp.status_code}",
                        error_message=err_text or f"Ollama returned HTTP {resp.status_code}",
                        metadata=mem_snapshot,
                    )
                data = resp.json()
        except httpx.TimeoutException:
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.TIMEOUT,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                error_code="TIMEOUT",
                error_message=f"Ollama request timed out after {timeout_s}s.",
                metadata=mem_snapshot,
            )
        except httpx.ConnectError as exc:
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.NETWORK_ERROR,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                error_code="NETWORK_ERROR",
                error_message=f"Could not connect to Ollama at {self.base_url}: {exc}",
                metadata=mem_snapshot,
            )
        except (httpx.HTTPError, ValueError) as exc:
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.PROVIDER_ERROR,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                error_code="PROVIDER_ERROR",
                error_message=f"Ollama generation failed: {exc}",
                metadata=mem_snapshot,
            )

        return GenerationResult(
            provider=self.provider_name,
            model_identifier=data.get("model") or request.model_identifier,
            status=ExecutionStatus.SUCCESS,
            text=data.get("response", ""),
            latency_ms=latency_ms,
            token_count_prompt=data.get("prompt_eval_count"),
            token_count_completion=data.get("eval_count"),
            finish_reason=data.get("done_reason") or ("stop" if data.get("done") else None),
            metadata={
                **mem_snapshot,
                "num_ctx": max_ctx,
                "num_predict": max_tokens,
                "total_duration_ns": data.get("total_duration"),
            },
        )

    def embed(self, texts: List[str], model_identifier: Optional[str] = None) -> List[List[float]]:
        """Generate embeddings via POST /api/embed (explicitly opt-in; RAM guarded)."""
        if not texts:
            return []
        target_model = model_identifier or self.settings.ollama_embed_model
        check_memory_guard(self.settings.memory_min_free_mb)
        try:
            with self._client(timeout_seconds=self.settings.request_timeout_seconds) as client:
                resp = client.post("/api/embed", json={"model": target_model, "input": texts})
                if resp.status_code == 404:
                    raise ModelUnavailableError(
                        f"Embedding model '{target_model}' or /api/embed endpoint is unavailable.",
                        detail={"model": target_model},
                    )
                resp.raise_for_status()
                data = resp.json()
        except (ModelUnavailableError, ResourceLimitError):
            raise
        except httpx.TimeoutException as exc:
            raise ExecutionTimeoutError("Ollama embedding request timed out.") from exc
        except httpx.ConnectError as exc:
            raise ModelUnavailableError("Ollama service is unreachable.") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"Ollama /api/embed failed: {exc}") from exc

        embeddings = data.get("embeddings")
        if not isinstance(embeddings, list):
            raise ProviderError("Ollama /api/embed response did not contain an 'embeddings' list.")
        return embeddings
