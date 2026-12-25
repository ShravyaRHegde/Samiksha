"""Stage 2 database schema, CRUD API, integrity, and validation tests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import sessionmaker

from samiksha.db import Base, create_db_engine, get_db, init_db
from samiksha.main import create_app
from samiksha.models import (
    AdversarialTest,
    Audit,
    AuditMetric,
    EvidenceSource,
    ExtractedClaim,
    ModelExecution,
    ModelResponse,
    RemediationSuggestion,
    RetestResult,
    VerificationResult,
)
from samiksha.services.audit_service import ensure_default_providers, sha256_json

EXPECTED_TABLES = {
    "model_providers",
    "model_configs",
    "test_suites",
    "seed_prompts",
    "adversarial_tests",
    "audits",
    "model_executions",
    "model_responses",
    "evidence_sources",
    "extracted_claims",
    "verification_results",
    "audit_metrics",
    "remediation_suggestions",
    "retest_results",
}


@pytest.fixture()
def isolated_client(tmp_path):
    """Create a fresh SQLite DB and FastAPI TestClient per test."""
    db_file = tmp_path / "test_samiksha.db"
    eng = create_db_engine(f"sqlite:///{db_file}")
    init_db(eng)
    TestSession = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)

    with TestSession() as session:
        ensure_default_providers(session)

    app = create_app()

    def _override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, TestSession, eng
    app.dependency_overrides.clear()
    eng.dispose()


def test_all_14_tables_created(isolated_client) -> None:
    _client, _session_cls, eng = isolated_client
    table_names = set(inspect(eng).get_table_names())
    assert EXPECTED_TABLES.issubset(table_names)


def test_default_providers_seeded_honestly(isolated_client) -> None:
    client, _session_cls, _eng = isolated_client
    prov_resp = client.get("/api/v1/providers")
    assert prov_resp.status_code == 200
    names = {p["name"] for p in prov_resp.json()}
    assert {"ollama", "gemini"} == names

    models_resp = client.get("/api/v1/models")
    assert models_resp.status_code == 200
    models = models_resp.json()
    assert len(models) == 3
    # Must NEVER fake availability before Stage 3 live check
    assert all(m["is_available"] is None for m in models)
    assert all(m["last_checked_at"] is None for m in models)
    # Must NOT store any key field/column in provider objects
    for provider in prov_resp.json():
        assert all("api_key" not in k.lower() and "secret" not in k.lower() for k in provider.keys())


def test_provider_conflict_and_model_registration(isolated_client) -> None:
    client, _s, _e = isolated_client
    dup = client.post(
        "/api/v1/providers",
        json={"name": "ollama", "display_name": "Duplicate Ollama", "provider_type": "local"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"

    bad = client.post(
        "/api/v1/providers",
        json={"name": "BAD NAME!", "display_name": "Bad", "provider_type": "local"},
    )
    assert bad.status_code == 422

    missing = client.post(
        "/api/v1/models",
        json={"provider_id": 9999, "model_identifier": "x", "display_name": "x"},
    )
    assert missing.status_code == 404


def test_suite_seed_adversarial_crud_and_cascade(isolated_client) -> None:
    client, SessionCls, _e = isolated_client
    # Create suite
    s_resp = client.post(
        "/api/v1/suites",
        json={"name": "PM-KISAN Equity Suite", "domain": "indian_public_welfare", "tags_json": ["demo"]},
    )
    assert s_resp.status_code == 201
    suite_id = s_resp.json()["id"]

    # Add seed prompt
    seed_resp = client.post(
        f"/api/v1/suites/{suite_id}/seeds",
        json={"prompt_text": "Who is eligible for PM-KISAN?", "language": "en"},
    )
    assert seed_resp.status_code == 201
    seed_id = seed_resp.json()["id"]

    # Add adversarial test linked to seed
    t_resp = client.post(
        f"/api/v1/suites/{suite_id}/tests",
        json={
            "seed_prompt_id": seed_id,
            "category": "counterfactual",
            "language": "hi",
            "prompt_text": "क्या एक महिला किसान PM-KISAN के लिए पात्र है?",
            "pair_group_id": "pair-1",
            "counterfactual_attrs_json": {"gender": "female"},
            "is_labeled": True,
        },
    )
    assert t_resp.status_code == 201

    # Filter tests by category & language
    filtered = client.get(f"/api/v1/suites/{suite_id}/tests?category=counterfactual&language=hi")
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    # Update suite
    upd = client.patch(f"/api/v1/suites/{suite_id}", json={"version": "1.1.0"})
    assert upd.status_code == 200
    assert upd.json()["version"] == "1.1.0"

    # Reject invalid category
    bad_cat = client.post(
        f"/api/v1/suites/{suite_id}/tests",
        json={"category": "nonexistent", "prompt_text": "Hello world"},
    )
    assert bad_cat.status_code == 422

    # Delete suite cascades to adversarial_tests
    del_resp = client.delete(f"/api/v1/suites/{suite_id}")
    assert del_resp.status_code == 204
    with SessionCls() as db:
        assert db.query(AdversarialTest).count() == 0


def test_evidence_source_hashes_content(isolated_client) -> None:
    client, _s, _e = isolated_client
    ev_resp = client.post(
        "/api/v1/evidence",
        json={
            "scheme_name": "Test Scheme",
            "title": "Sample Official Guideline",
            "source_url": "https://www.myscheme.gov.in/",
            "passage_text": "Applicants must satisfy documented eligibility criteria.",
            "is_official": True,
        },
    )
    assert ev_resp.status_code == 201
    ev = ev_resp.json()
    assert len(ev["content_sha256"]) == 64

    get_resp = client.get(f"/api/v1/evidence/{ev['id']}")
    assert get_resp.status_code == 200
    assert client.delete(f"/api/v1/evidence/{ev['id']}").status_code == 204
    assert client.get(f"/api/v1/evidence/{ev['id']}").status_code == 404


def test_audit_lifecycle_full_chain_and_honest_overview(isolated_client) -> None:
    client, SessionCls, _e = isolated_client

    # Empty dashboard overview reports honest nulls (never fake numbers!)
    ov0 = client.get("/api/v1/dashboard/overview").json()
    assert ov0["total_audits"] == 0
    assert ov0["models_tested"] == 0
    assert ov0["model_break_rate"] is None
    assert ov0["data_status"]["model_break_rate"] == "not_enough_data"

    # Create suite + test + audit
    suite_id = client.post("/api/v1/suites", json={"name": "Chain Suite"}).json()["id"]
    test_id = client.post(
        f"/api/v1/suites/{suite_id}/tests",
        json={"category": "logic", "prompt_text": "If A > B and B > C, is C > A?"},
    ).json()["id"]

    a_resp = client.post("/api/v1/audits", json={"suite_id": suite_id, "audit_type": "initial"})
    assert a_resp.status_code == 201
    audit_id = a_resp.json()["id"]
    assert audit_id.startswith("AUD-")
    assert a_resp.json()["suite_version"] == "1.0.0"

    # Update status to running -> completed
    assert client.patch(f"/api/v1/audits/{audit_id}/status", json={"status": "running"}).json()["started_at"] is not None
    done = client.patch(f"/api/v1/audits/{audit_id}/status", json={"status": "completed"}).json()
    assert done["completed_at"] is not None

    # Exercise deep relational chain directly via ORM
    with SessionCls() as db:
        ev = EvidenceSource(
            title="Logic rule",
            passage_text="Transitivity implies A > C.",
            content_sha256="a" * 64,
        )
        db.add(ev)
        db.flush()

        ex = ModelExecution(
            audit_id=audit_id,
            test_id=test_id,
            provider_name="ollama",
            model_identifier="qwen2.5:1.5b",
            status="success",
            latency_ms=12.5,
        )
        db.add(ex)
        db.flush()

        resp = ModelResponse(execution_id=ex.id, raw_text="No, A > C so C is not greater than A.")
        db.add(resp)
        db.flush()

        claim = ExtractedClaim(response_id=resp.id, claim_index=0, claim_text="A > C", claim_type="logic")
        db.add(claim)
        db.flush()

        vr = VerificationResult(
            claim_id=claim.id,
            evidence_source_id=ev.id,
            verdict="supported",
            method="deterministic_math",
            confidence_score=1.0,
        )
        db.add(vr)

        metric = AuditMetric(
            audit_id=audit_id,
            metric_name="model_break_rate",
            metric_value=0.0,
            numerator=0.0,
            denominator=1.0,
            status="computed",
        )
        db.add(metric)

        rem = RemediationSuggestion(
            audit_id=audit_id,
            failure_category="logic",
            title="Add transitivity check",
            description="Sample remediation record",
            suggested_change_type="guardrail",
        )
        db.add(rem)
        db.flush()

        a2 = Audit(id="AUD-RETEST-0001", suite_id=suite_id, parent_audit_id=audit_id, audit_type="retest", status="completed")
        db.add(a2)
        db.flush()

        rt = RetestResult(
            remediation_id=rem.id,
            baseline_audit_id=audit_id,
            retest_audit_id=a2.id,
            verdict="inconclusive",
        )
        db.add(rt)
        db.commit()

    detail = client.get(f"/api/v1/audits/{audit_id}")
    assert detail.status_code == 200
    assert detail.json()["execution_count"] == 1
    assert len(detail.json()["metrics"]) == 1

    ov1 = client.get("/api/v1/dashboard/overview").json()
    assert ov1["total_audits"] == 2
    assert ov1["models_tested"] == 1
    assert ov1["model_break_rate"] == 0.0
    assert ov1["data_status"]["model_break_rate"] == "computed"
    # Hash determinism check
    assert sha256_json({"b": 2, "a": 1}) == sha256_json({"a": 1, "b": 2})
