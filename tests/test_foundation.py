"""Stage 1 foundation tests (mocked/local only — zero model inference)."""

import logging

from click.testing import CliRunner
from fastapi.testclient import TestClient

from samiksha.cli import cli
from samiksha.config import Settings
from samiksha.db import check_db_health, create_db_engine, init_db
from samiksha.errors import ProviderError
from samiksha.logging_config import SecretRedactionFilter
from samiksha.main import create_app


def test_root_endpoint() -> None:
    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["app"] == "Samiksha"
    assert body["health"] == "/api/v1/health"


def test_health_endpoint_checks_database() -> None:
    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"]["connected"] is True
    assert body["database"]["dialect"] == "sqlite"


def test_status_endpoint_never_leaks_api_key(monkeypatch) -> None:
    fake_secret = "AIzaSyTESTSECRETKEY1234567890"
    monkeypatch.setenv("GEMINI_API_KEY", fake_secret)
    s = Settings()
    summary = s.safe_public_summary()
    assert summary["gemini_configured"] is True
    assert fake_secret not in str(summary)

    app = create_app()
    with TestClient(app) as client:
        resp = client.get("/api/v1/status")
    assert resp.status_code == 200
    assert fake_secret not in resp.text
    body = resp.json()
    # Provider status must NOT be faked as connected in Stage 1
    assert body["providers"]["ollama"]["connection_checked"] is False
    assert body["providers"]["ollama"]["status"] == "not_checked"
    assert body["resources"]["ram_total_mb"] > 0


def test_in_memory_sqlite_engine_health() -> None:
    eng = create_db_engine("sqlite:///:memory:")
    init_db(eng)
    health = check_db_health(eng)
    assert health == {"connected": True, "dialect": "sqlite", "error": None}


def test_samiksha_error_handler_format() -> None:
    app = create_app()

    @app.get("/_test_provider_error")
    def _boom():
        raise ProviderError("Simulated provider outage", detail={"provider": "ollama"})

    with TestClient(app) as client:
        resp = client.get("/_test_provider_error")
    assert resp.status_code == 502
    assert resp.json() == {
        "error": {
            "code": "PROVIDER_ERROR",
            "message": "Simulated provider outage",
            "detail": {"provider": "ollama"},
        }
    }


def test_secret_redaction_filter() -> None:
    secret = "SUPER_SECRET_TOKEN_XYZ"
    f = SecretRedactionFilter(secrets=[secret])
    rec = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=f"Calling https://example.com?key=abc123 with {secret}",
        args=(),
        exc_info=None,
    )
    assert f.filter(rec) is True
    assert "abc123" not in rec.msg
    assert secret not in rec.msg
    assert "[REDACTED]" in rec.msg


def test_cli_help_and_status() -> None:
    runner = CliRunner()
    res_help = runner.invoke(cli, ["--help"])
    assert res_help.exit_code == 0
    assert "Samiksha" in res_help.output

    res_status = runner.invoke(cli, ["status"])
    assert res_status.exit_code == 0
    assert '"connected": true' in res_status.output.lower()
