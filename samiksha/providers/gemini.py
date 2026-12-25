"""Google Gemini REST provider adapter (uses httpx; API key kept strictly in header)."""

import time
from typing import Any, Dict, List, Optional

import httpx

from samiksha.config import Settings, get_settings
from samiksha.errors import ExecutionTimeoutError, ProviderError
from samiksha.models.enums import ExecutionStatus
from samiksha.providers.base import (
    GenerationRequest,
    GenerationResult,
    ModelInfo,
    ModelProviderAdapter,
    ProviderCheckResult,
)


class GeminiAdapter(ModelProviderAdapter):
    """Calls Gemini REST API via x-goog-api-key header (never query strings or logs)."""

    provider_name = "gemini"
    DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(
        self,
        settings: Optional[Settings] = None,
        *,
        base_url: Optional[str] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.base_url = (base_url or self.DEFAULT_BASE_URL).rstrip("/")
        self._transport = transport

    def _api_key(self) -> str:
        return self.settings.gemini_api_key.get_secret_value().strip()

    def _redact(self, message: str) -> str:
        key = self._api_key()
        if key and len(key) >= 6:
            return message.replace(key, "[REDACTED]")
        return message

    def _client(self, timeout_seconds: float) -> httpx.Client:
        key = self._api_key()
        return httpx.Client(
            base_url=self.base_url,
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            timeout=httpx.Timeout(timeout_seconds, connect=5.0),
            transport=self._transport,
        )

    def list_models(self) -> List[ModelInfo]:
        key = self._api_key()
        if not key:
            raise ProviderError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in local .env.",
                code="NOT_CONFIGURED",
                status_code=400,
            )
        try:
            with self._client(timeout_seconds=10.0) as client:
                resp = client.get("/models")
                if resp.status_code in (401, 403):
                    raise ProviderError(
                        "Gemini API authentication failed. Verify GEMINI_API_KEY.",
                        code="AUTH_ERROR",
                        status_code=resp.status_code,
                    )
                resp.raise_for_status()
                payload = resp.json()
        except ProviderError:
            raise
        except httpx.TimeoutException as exc:
            raise ExecutionTimeoutError("Timed out reaching Gemini /models endpoint.") from exc
        except httpx.ConnectError as exc:
            raise ProviderError(f"Network error contacting Gemini API: {self._redact(str(exc))}") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderError(f"Failed to list Gemini models: {self._redact(str(exc))}") from exc

        models: List[ModelInfo] = []
        for item in payload.get("models", []):
            raw_name = item.get("name", "")
            model_id = raw_name.removeprefix("models/")
            if not model_id:
                continue
            methods = item.get("supportedGenerationMethods") or []
            models.append(
                ModelInfo(
                    provider=self.provider_name,
                    model_identifier=model_id,
                    display_name=item.get("displayName") or model_id,
                    context_length=item.get("inputTokenLimit"),
                    capabilities=methods,
                )
            )
        return models

    def check_availability(self, model_identifier: Optional[str] = None) -> ProviderCheckResult:
        if not self._api_key():
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=False,
                model_identifier=model_identifier,
                model_available=False if model_identifier else None,
                status="not_configured",
                error_code="NOT_CONFIGURED",
                error_message="GEMINI_API_KEY is not set in local .env.",
            )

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
        except ProviderError as exc:
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=False,
                model_identifier=model_identifier,
                model_available=False if model_identifier else None,
                status="auth_error" if exc.code == "AUTH_ERROR" else "error",
                error_code=exc.code,
                error_message=self._redact(exc.message),
            )

        if model_identifier is None:
            return ProviderCheckResult(
                provider=self.provider_name,
                reachable=True,
                status="connected",
                models=models,
            )

        found = any(m.model_identifier == model_identifier for m in models)
        return ProviderCheckResult(
            provider=self.provider_name,
            reachable=True,
            model_identifier=model_identifier,
            model_available=found,
            status="connected" if found else "model_not_found",
            error_code=None if found else "MODEL_UNAVAILABLE",
            error_message=None if found else f"Model '{model_identifier}' not returned by Gemini /models.",
            models=models,
        )

    def generate(self, request: GenerationRequest) -> GenerationResult:
        start = time.perf_counter()
        if not self._api_key():
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.PROVIDER_ERROR,
                latency_ms=0.0,
                error_code="NOT_CONFIGURED",
                error_message="GEMINI_API_KEY is not configured in local .env.",
            )

        max_tokens = min(request.max_tokens, self.settings.max_response_tokens)
        timeout_s = min(request.timeout_seconds, self.settings.request_timeout_seconds)

        body: Dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": request.prompt}]}],
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if request.system_prompt:
            body["systemInstruction"] = {"parts": [{"text": request.system_prompt}]}

        try:
            with self._client(timeout_seconds=timeout_s) as client:
                resp = client.post(f"/models/{request.model_identifier}:generateContent", json=body)
                latency_ms = round((time.perf_counter() - start) * 1000, 2)

                if resp.status_code in (401, 403):
                    return GenerationResult(
                        provider=self.provider_name,
                        model_identifier=request.model_identifier,
                        status=ExecutionStatus.PROVIDER_ERROR,
                        latency_ms=latency_ms,
                        error_code="AUTH_ERROR",
                        error_message="Gemini API authentication failed. Check GEMINI_API_KEY.",
                    )
                if resp.status_code == 404:
                    return GenerationResult(
                        provider=self.provider_name,
                        model_identifier=request.model_identifier,
                        status=ExecutionStatus.MODEL_UNAVAILABLE,
                        latency_ms=latency_ms,
                        error_code="MODEL_UNAVAILABLE",
                        error_message=f"Gemini model '{request.model_identifier}' was not found.",
                    )
                if resp.status_code == 429:
                    return GenerationResult(
                        provider=self.provider_name,
                        model_identifier=request.model_identifier,
                        status=ExecutionStatus.RESOURCE_LIMIT,
                        latency_ms=latency_ms,
                        error_code="RATE_LIMITED",
                        error_message="Gemini API rate limit exceeded (HTTP 429).",
                    )
                if resp.status_code >= 400:
                    return GenerationResult(
                        provider=self.provider_name,
                        model_identifier=request.model_identifier,
                        status=ExecutionStatus.PROVIDER_ERROR,
                        latency_ms=latency_ms,
                        error_code=f"HTTP_{resp.status_code}",
                        error_message=self._redact(resp.text[:400]),
                    )
                data = resp.json()
        except httpx.TimeoutException:
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.TIMEOUT,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                error_code="TIMEOUT",
                error_message=f"Gemini request timed out after {timeout_s}s.",
            )
        except httpx.ConnectError as exc:
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.NETWORK_ERROR,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                error_code="NETWORK_ERROR",
                error_message=self._redact(f"Network error contacting Gemini API: {exc}"),
            )
        except (httpx.HTTPError, ValueError) as exc:
            return GenerationResult(
                provider=self.provider_name,
                model_identifier=request.model_identifier,
                status=ExecutionStatus.PROVIDER_ERROR,
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
                error_code="PROVIDER_ERROR",
                error_message=self._redact(f"Gemini generation failed: {exc}"),
            )

        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        finish_reason = candidates[0].get("finishReason") if candidates else None
        usage = data.get("usageMetadata") or {}

        return GenerationResult(
            provider=self.provider_name,
            model_identifier=request.model_identifier,
            status=ExecutionStatus.SUCCESS,
            text=text,
            latency_ms=latency_ms,
            token_count_prompt=usage.get("promptTokenCount"),
            token_count_completion=usage.get("candidatesTokenCount"),
            finish_reason=finish_reason,
            metadata={"max_output_tokens": max_tokens},
        )
