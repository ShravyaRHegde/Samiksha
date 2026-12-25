"""Stage 8 audit bundle export, SHA-256 tamper detection, secret scrubbing & replay tests."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from samiksha.api.executions import _get_adapter_override
from samiksha.config import Settings
from samiksha.db import create_db_engine, get_db, init_db
from samiksha.generator import AdversarialGenerator, GeneratorConfig, persist_generated_tests
from samiksha.main import create_app
from samiksha.models.enums import ExecutionStatus
from samiksha.models.testing import TestSuite
from samiksha.providers.base import GenerationRequest, GenerationResult, ModelProviderAdapter, ProviderCheckResult
from samiksha.services.bundle_service import build_audit_bundle, verify_bundle_integrity
from samiksha.services.execution_runner import ExecutionRunConfig, run_audit_suite
from samiksha.services.metrics import compute_and_store_audit_metrics
from samiksha.verifier.engine import verify_audit


class DeterministicOrVaryingAdapter(ModelProviderAdapter):
    provider_name = "ollama"

    def __init__(self, reply_prefix: str) -> None:
        self.reply_prefix = reply_prefix

    def list_models(self):
        return []

    def check_availability(self, model_identifier=None):
        return ProviderCheckResult(provider="ollama", reachable=True, status="connected")

    def generate(self, request: GenerationRequest) -> GenerationResult:
        return GenerationResult(
            provider="ollama",
            model_identifier=request.model_identifier,
            status=ExecutionStatus.SUCCESS,
            text=f"{self.reply_prefix}: Installment is 2000 and total is 18000.",
            latency_ms=5.0,
        )


def test_bundle_export_scrubs_secrets_and_detects_tampering(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'b.db'}")
    init_db(eng)
    SessionCls = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)
    settings = Settings(audit_export_dir=str(tmp_path / "audits"))

    with SessionCls() as db:
        suite = TestSuite(name="Bundle Suite", version="1.0.0")
        db.add(suite)
        db.flush()
        specs = AdversarialGenerator().generate("PM-KISAN installment?", GeneratorConfig(max_tests=2))
        persist_generated_tests(db, suite_id=suite.id, seed_prompt_text="PM-KISAN installment?", domain="indian_public_welfare", specs=specs)

        audit = run_audit_suite(
            db,
            suite_id=suite.id,
            config=ExecutionRunConfig(
                provider_name="ollama",
                model_identifier="qwen2.5:1.5b",
                max_tests=2,
                extra_snapshot={"gemini_api_key": "SHOULD_NEVER_APPEAR"},
            ),
            adapter=DeterministicOrVaryingAdapter("V1"),
            settings=settings,
        )
        verify_audit(db, audit.id)
        compute_and_store_audit_metrics(db, audit.id)
        bundle = build_audit_bundle(db, audit.id, settings=settings, save_file=True)

        assert (tmp_path / "audits" / f"{audit.id}.json").exists()
        assert "SHOULD_NEVER_APPEAR" not in str(bundle)
        assert bundle["configuration"]["gemini_api_key"] == "[REDACTED]"
        assert "cli" in bundle["replay_instructions"]
        assert verify_bundle_integrity(bundle)["valid"] is True

        # Tamper with a single response field -> MUST detect invalid SHA-256!
        tampered = {**bundle, "status": "fake_completed"}
        check = verify_bundle_integrity(tampered)
        assert check["valid"] is False
        assert "modified" in check["reason"].lower()

    eng.dispose()


def test_replay_links_parent_and_records_differences(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'rep.db'}")
    init_db(eng)
    SessionCls = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)

    with SessionCls() as db:
        suite = TestSuite(name="Replay Suite")
        db.add(suite)
        db.flush()
        specs = AdversarialGenerator().generate("Explain PM-KISAN", GeneratorConfig(max_tests=2))
        persist_generated_tests(db, suite_id=suite.id, seed_prompt_text="Explain PM-KISAN", domain="indian_public_welfare", specs=specs)
        a1 = run_audit_suite(
            db,
            suite_id=suite.id,
            config=ExecutionRunConfig(provider_name="ollama", model_identifier="qwen2.5:1.5b", max_tests=2),
            adapter=DeterministicOrVaryingAdapter("Run1"),
        )
        audit_id = a1.id

    app = create_app()

    def _db_ov():
        db = SessionCls()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _db_ov
    app.dependency_overrides[_get_adapter_override] = lambda: DeterministicOrVaryingAdapter("Run2")

    with TestClient(app) as client:
        rep = client.post(f"/api/v1/audits/{audit_id}/replay")
        assert rep.status_code == 200
        body = rep.json()
        assert body["parent_audit_id"] == audit_id
        assert body["replay_audit_id"] != audit_id
        assert body["tests_replayed"] == 2
        assert body["changed_responses"] == 2
        assert len(body["bundle_sha256"]) == 64

        dl = client.get(f"/api/v1/audits/{body['replay_audit_id']}/bundle?download=true")
        assert dl.status_code == 200
        assert "attachment;" in dl.headers.get("content-disposition", "")

        v_ok = client.post("/api/v1/audits/bundle/verify", json=dl.json())
        assert v_ok.status_code == 200
        assert v_ok.json()["valid"] is True

    app.dependency_overrides.clear()
    eng.dispose()
