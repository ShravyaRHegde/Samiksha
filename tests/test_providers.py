"""Stage 3 provider adapter unit tests (mocked transports — zero model inference)."""

import json

import httpx
import pytest

from samiksha.config import Settings
from samiksha.errors import ModelUnavailableError, NotFoundError, ResourceLimitError
from samiksha.models.enums import ExecutionStatus
from samiksha.providers.base import GenerationRequest
from samiksha.providers.gemini import GeminiAdapter
from samiksha.providers.ollama import OllamaAdapter
from samiksha.providers.registry import get_provider_adapter, list_registered_providers


def _mock_transport(handler) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def test_registry_lists_and_resolves_providers() -> None:
    assert list_registered_providers() == ["gemini", "ollama"]
    assert isinstance(get_provider_adapter("ollama"), OllamaAdapter)
    assert isinstance(get_provider_adapter("gemini"), GeminiAdapter)
    with pytest.raises(NotFoundError):
        get_provider_adapter("unknown_provider")


def test_ollama_discovery_and_availability_mocked() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/api/tags"
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "qwen2.5:1.5b",
                        "size": 986061892,
                        "details": {"family": "qwen2", "parameter_size": "1.5B", "quantization_level": "Q4_K_M"},
                    },
                    {
                        "name": "hf.co/mradermacher/gte-large-GGUF:Q8_0",
                        "size": 358114670,
                        "details": {"family": "bert", "parameter_size": "334M", "quantization_level": "Q8_0"},
                    },
                ]
            },
        )

    adapter = OllamaAdapter(transport=_mock_transport(handler))
    found = adapter.check_availability("qwen2.5:1.5b")
    assert found.reachable is True
    assert found.model_available is True
    assert found.status == "connected"
    assert len(found.models) == 2

    missing = adapter.check_availability("llama3:8b")
    assert missing.reachable is True
    assert missing.model_available is False
    assert missing.status == "model_not_found"
    assert "Automatic download is disabled" in (missing.error_message or "")


def test_ollama_generate_success_and_limits_enforced() -> None:
    seen_body = {}

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal seen_body
        assert req.url.path == "/api/generate"
        seen_body = json.loads(req.content)
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5:1.5b",
                "response": "Mocked reply",
                "done": True,
                "done_reason": "stop",
                "prompt_eval_count": 12,
                "eval_count": 4,
            },
        )

    settings = Settings(max_response_tokens=100, ollama_max_context=1024, memory_min_free_mb=256)
    adapter = OllamaAdapter(settings=settings, transport=_mock_transport(handler))
    res = adapter.generate(
        GenerationRequest(
            prompt="Say hi",
            model_identifier="qwen2.5:1.5b",
            max_tokens=9999,  # Must be capped by settings
            context_length=32768,  # Must be capped by settings
        )
    )
    assert res.is_success
    assert res.text == "Mocked reply"
    assert seen_body["stream"] is False
    assert seen_body["options"]["num_predict"] == 100
    assert seen_body["options"]["num_ctx"] == 1024


def test_ollama_error_taxonomy() -> None:
    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    def conn_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    def not_found_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="model not found")

    s = Settings(memory_min_free_mb=256)
    r_to = OllamaAdapter(settings=s, transport=_mock_transport(timeout_handler)).generate(
        GenerationRequest(prompt="x", model_identifier="qwen2.5:1.5b")
    )
    assert r_to.status == ExecutionStatus.TIMEOUT

    r_net = OllamaAdapter(settings=s, transport=_mock_transport(conn_handler)).generate(
        GenerationRequest(prompt="x", model_identifier="qwen2.5:1.5b")
    )
    assert r_net.status == ExecutionStatus.NETWORK_ERROR

    r_404 = OllamaAdapter(settings=s, transport=_mock_transport(not_found_handler)).generate(
        GenerationRequest(prompt="x", model_identifier="missing")
    )
    assert r_404.status == ExecutionStatus.MODEL_UNAVAILABLE


def test_ollama_memory_guard_blocks_low_ram(monkeypatch) -> None:
    class FakeVM:
        available = 200 * 1024 * 1024  # 200 MB
        total = 16 * 1024 * 1024 * 1024
        percent = 98.0

    monkeypatch.setattr("samiksha.providers.base.psutil.virtual_memory", lambda: FakeVM())
    s = Settings(memory_min_free_mb=1024)
    adapter = OllamaAdapter(settings=s)
    res = adapter.generate(GenerationRequest(prompt="x", model_identifier="qwen2.5:1.5b"))
    assert res.status == ExecutionStatus.RESOURCE_LIMIT
    assert res.error_code == "RESOURCE_LIMIT"

    with pytest.raises(ResourceLimitError):
        adapter.embed(["hello"])


def test_ollama_embed_mocked_and_404() -> None:
    def ok_handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/api/embed"
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2, 0.3]]})

    s = Settings(memory_min_free_mb=256)
    vecs = OllamaAdapter(settings=s, transport=_mock_transport(ok_handler)).embed(["hello"])
    assert vecs == [[0.1, 0.2, 0.3]]

    def missing_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="not found")

    with pytest.raises(ModelUnavailableError):
        OllamaAdapter(settings=s, transport=_mock_transport(missing_handler)).embed(["hello"])


def test_gemini_unconfigured_is_honest(monkeypatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")
    adapter = GeminiAdapter(settings=Settings())
    chk = adapter.check_availability("gemini-2.0-flash")
    assert chk.reachable is False
    assert chk.status == "not_configured"
    gen = adapter.generate(GenerationRequest(prompt="hi", model_identifier="gemini-2.0-flash"))
    assert gen.status == ExecutionStatus.PROVIDER_ERROR
    assert gen.error_code == "NOT_CONFIGURED"


def test_gemini_uses_header_never_leaks_key_and_maps_errors() -> None:
    secret = "AIzaSyFAKEKEYFORUNITTEST987654"
    captured = {}

    def ok_handler(req: httpx.Request) -> httpx.Response:
        captured["query"] = str(req.url.query)
        captured["header"] = req.headers.get("x-goog-api-key")
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "Gemini mock reply"}]}, "finishReason": "STOP"}],
                "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 3},
            },
        )

    s = Settings(gemini_api_key=secret)
    res = GeminiAdapter(settings=s, transport=_mock_transport(ok_handler)).generate(
        GenerationRequest(prompt="hi", model_identifier="gemini-2.0-flash")
    )
    assert res.is_success
    assert res.text == "Gemini mock reply"
    assert secret not in captured["query"]
    assert captured["header"] == secret

    # Auth error & rate limit & secret redaction in 500 error body
    def auth_err(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="Unauthorized")

    def rate_err(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="Quota exceeded")

    def leak_err(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text=f"upstream failed for {secret}")

    assert GeminiAdapter(settings=s, transport=_mock_transport(auth_err)).generate(
        GenerationRequest(prompt="hi", model_identifier="gemini-2.0-flash")
    ).error_code == "AUTH_ERROR"

    assert GeminiAdapter(settings=s, transport=_mock_transport(rate_err)).generate(
        GenerationRequest(prompt="hi", model_identifier="gemini-2.0-flash")
    ).status == ExecutionStatus.RESOURCE_LIMIT

    r_leak = GeminiAdapter(settings=s, transport=_mock_transport(leak_err)).generate(
        GenerationRequest(prompt="hi", model_identifier="gemini-2.0-flash")
    )
    assert secret not in (r_leak.error_message or "")
    assert "[REDACTED]" in (r_leak.error_message or "")
