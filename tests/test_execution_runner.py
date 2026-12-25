"""Stage 5 sequential execution runner & API tests (mocked adapters — zero inference)."""

from typing import List

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from samiksha.api.executions import _get_adapter_override
from samiksha.config import Settings
from samiksha.db import create_db_engine, get_db, init_db
from samiksha.generator import AdversarialGenerator, GeneratorConfig, persist_generated_tests
from samiksha.main import create_app
from samiksha.models.enums import ExecutionStatus
from samiksha.models.execution import ModelExecution, ModelResponse
from samiksha.models.testing import TestSuite
from samiksha.providers.base import GenerationRequest, GenerationResult, ModelProviderAdapter, ProviderCheckResult
from samiksha.services.audit_service import ensure_default_providers
from samiksha.services.execution_runner import ExecutionRunConfig, run_audit_suite


class FakeSequentialAdapter(ModelProviderAdapter):
    provider_name = "ollama"

    def __init__(self, scripted_results: List[GenerationResult]) -> None:
        self._scripted = list(scripted_results)
        self.calls: List[GenerationRequest] = []

    def list_models(self):
        return []

    def check_availability(self, model_identifier=None):
        return ProviderCheckResult(provider="ollama", reachable=True, status="connected")

    def generate(self, request: GenerationRequest) -> GenerationResult:
        self.calls.append(request)
        if self._scripted:
            return self._scripted.pop(0)
        return GenerationResult(
            provider="ollama",
            model_identifier=request.model_identifier,
            status=ExecutionStatus.SUCCESS,
            text=f"Reply to: {request.prompt[:30]}",
            latency_ms=10.0,
            token_count_prompt=8,
            token_count_completion=5,
            finish_reason="stop",
        )


def _seed_suite(SessionCls, count: int = 4) -> int:
    with SessionCls() as db:
        ensure_default_providers(db)
        suite = TestSuite(name="Exec Suite", version="1.0.0")
        db.add(suite)
        db.flush()
        specs = AdversarialGenerator().generate("Check PM-KISAN eligibility.", GeneratorConfig(max_tests=count))
        persist_generated_tests(db, suite_id=suite.id, seed_prompt_text="Check PM-KISAN eligibility.", domain="indian_public_welfare", specs=specs)
        return suite.id


def test_sequential_execution_caps_and_links_responses(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'exec.db'}")
    init_db(eng)
    SessionCls = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)
    suite_id = _seed_suite(SessionCls, count=5)

    adapter = FakeSequentialAdapter([])
    settings = Settings(max_tests_per_run=3, max_response_tokens=64, request_timeout_seconds=30)
    with SessionCls() as db:
        audit = run_audit_suite(
            db,
            suite_id=suite_id,
            config=ExecutionRunConfig(
                provider_name="ollama",
                model_identifier="qwen2.5:1.5b",
                max_tests=50,   # capped to 3
                max_tokens=999, # capped to 64
            ),
            adapter=adapter,
            settings=settings,
        )
        assert audit.status == "completed"
        assert len(adapter.calls) == 3
        assert all(c.max_tokens == 64 for c in adapter.calls)
        assert db.query(ModelExecution).count() == 3
        assert db.query(ModelResponse).count() == 3
        assert audit.model_config_id is not None
    eng.dispose()


def test_partial_status_preserves_error_taxonomy(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'partial.db'}")
    init_db(eng)
    SessionCls = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)
    suite_id = _seed_suite(SessionCls, count=3)

    adapter = FakeSequentialAdapter([
        GenerationResult(provider="ollama", model_identifier="qwen2.5:1.5b", status=ExecutionStatus.SUCCESS, text="OK", latency_ms=5.0),
        GenerationResult(provider="ollama", model_identifier="qwen2.5:1.5b", status=ExecutionStatus.TIMEOUT, error_code="TIMEOUT", error_message="Timed out"),
        GenerationResult(provider="ollama", model_identifier="qwen2.5:1.5b", status=ExecutionStatus.MODEL_UNAVAILABLE, error_code="MODEL_UNAVAILABLE", error_message="Missing"),
    ])
    with SessionCls() as db:
        audit = run_audit_suite(
            db,
            suite_id=suite_id,
            config=ExecutionRunConfig(provider_name="ollama", model_identifier="qwen2.5:1.5b", max_tests=3),
            adapter=adapter,
        )
        assert audit.status == "partial"
        statuses = [e.status for e in db.query(ModelExecution).order_by(ModelExecution.id).all()]
        assert statuses == ["success", "timeout", "model_unavailable"]
    eng.dispose()


def test_resource_limit_aborts_remaining_safely(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'ram.db'}")
    init_db(eng)
    SessionCls = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)
    suite_id = _seed_suite(SessionCls, count=4)

    adapter = FakeSequentialAdapter([
        GenerationResult(provider="ollama", model_identifier="qwen2.5:1.5b", status=ExecutionStatus.SUCCESS, text="First ok"),
        GenerationResult(provider="ollama", model_identifier="qwen2.5:1.5b", status=ExecutionStatus.RESOURCE_LIMIT, error_code="RESOURCE_LIMIT", error_message="Low RAM"),
    ])
    with SessionCls() as db:
        audit = run_audit_suite(
            db,
            suite_id=suite_id,
            config=ExecutionRunConfig(provider_name="ollama", model_identifier="qwen2.5:1.5b", max_tests=4),
            adapter=adapter,
        )
        assert audit.status == "partial"
        # Adapter must NOT have been called for tests 3 & 4 after RAM limit hit!
        assert len(adapter.calls) == 2
        execs = db.query(ModelExecution).order_by(ModelExecution.id).all()
        assert len(execs) == 4
        assert execs[2].error_code == "ABORTED_RESOURCE_GUARD"
        assert execs[3].error_code == "ABORTED_RESOURCE_GUARD"
    eng.dispose()


def test_run_and_list_executions_api(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'api_exec.db'}")
    init_db(eng)
    SessionCls = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)
    suite_id = _seed_suite(SessionCls, count=2)
    adapter = FakeSequentialAdapter([])

    app = create_app()

    def _db_override():
        db = SessionCls()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _db_override
    app.dependency_overrides[_get_adapter_override] = lambda: adapter

    with TestClient(app) as client:
        run_resp = client.post(
            "/api/v1/audits/run",
            json={"suite_id": suite_id, "provider": "ollama", "model_identifier": "qwen2.5:1.5b", "max_tests": 2},
        )
        assert run_resp.status_code == 201
        body = run_resp.json()
        assert body["status"] == "completed"
        assert body["status_counts"] == {"success": 2}
        audit_id = body["audit_id"]

        listed = client.get(f"/api/v1/audits/{audit_id}/executions")
        assert listed.status_code == 200
        assert listed.json()["count"] == 2
        assert all(item["response_text"] for item in listed.json()["executions"])

        assert client.get("/api/v1/audits/AUD-MISSING/executions").status_code == 404

    app.dependency_overrides.clear()
    eng.dispose()
