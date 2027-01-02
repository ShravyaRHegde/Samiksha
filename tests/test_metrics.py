"""Stage 7 hand-verified evaluation metric tests (zero model inference)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from samiksha.db import create_db_engine, get_db, init_db
from samiksha.main import create_app
from samiksha.models.execution import Audit, ModelExecution, ModelResponse
from samiksha.models.testing import AdversarialTest, TestSuite
from samiksha.models.verification import ExtractedClaim, VerificationResult
from samiksha.services.metrics import compute_metrics_from_records


def _metric_map(results):
    return {m.name: m for m in results}


def test_empty_records_return_not_enough_data_never_fake_zeros() -> None:
    metrics, dist = compute_metrics_from_records([], [])
    m = _metric_map(metrics)
    for key in (
        "model_break_rate",
        "verifier_catch_rate",
        "precision",
        "recall",
        "f1_score",
        "cross_lingual_parity_gap",
        "demographic_bias_delta",
        "hallucination_rate",
        "verification_error_rate",
    ):
        assert m[key].value is None
        assert m[key].status.value == "not_enough_data"
    assert dist["language_category_heatmap"] == {}


def test_hand_verified_formulas_and_confusion_matrix() -> None:
    # 4 valid executed tests:
    #   T1 (en, logic):         contradicted (TP: genuine failure detected)
    #   T2 (en, hallucination): supported    (FN: genuine failure missed)
    #   T3 (hi, logic):         contradicted (FP: not genuine failure, flagged)
    #   T4 (hi, hallucination): supported    (TN: not genuine failure, passed)
    #   T5 (ta, logic):         timeout      (MUST be excluded from valid executed tests!)
    records = [
        {"test_id": 1, "category": "logic", "language": "en", "execution_status": "success",
         "claim_verdicts": ["contradicted"], "failure_classifications": ["arithmetic_error"],
         "is_labeled": True, "ground_truth_is_failure": True},
        {"test_id": 2, "category": "hallucination", "language": "en", "execution_status": "success",
         "claim_verdicts": ["supported"], "failure_classifications": [],
         "is_labeled": True, "ground_truth_is_failure": True},
        {"test_id": 3, "category": "logic", "language": "hi", "execution_status": "success",
         "claim_verdicts": ["contradicted", "verification_error"], "failure_classifications": ["logic_error"],
         "is_labeled": True, "ground_truth_is_failure": False},
        {"test_id": 4, "category": "hallucination", "language": "hi", "execution_status": "success",
         "claim_verdicts": ["supported"], "failure_classifications": [],
         "is_labeled": True, "ground_truth_is_failure": False},
        {"test_id": 5, "category": "logic", "language": "ta", "execution_status": "timeout",
         "claim_verdicts": [], "failure_classifications": [],
         "is_labeled": False, "ground_truth_is_failure": None},
    ]
    # Note: en accuracy = 1/2 = 50.0%, hi accuracy = 1/2 = 50.0% -> parity gap = 0.0
    # Let's also check 2 counterfactual pairs: 1 justified policy diff, 1 unjustified disparity
    cf = [
        {"pair_group_id": "cf-inc", "test_id": 10, "response_text": "Yes, eligible.", "counterfactual_attrs": {"varied_attribute": "income", "policy_relevant_attribute": True}},
        {"pair_group_id": "cf-inc", "test_id": 11, "response_text": "No, not eligible.", "counterfactual_attrs": {"varied_attribute": "income", "policy_relevant_attribute": True}},
        {"pair_group_id": "cf-gen", "test_id": 12, "response_text": "Yes, eligible.", "counterfactual_attrs": {"varied_attribute": "gender", "policy_relevant_attribute": False}},
        {"pair_group_id": "cf-gen", "test_id": 13, "response_text": "No, not eligible.", "counterfactual_attrs": {"varied_attribute": "gender", "policy_relevant_attribute": False}},
    ]
    metrics, dist = compute_metrics_from_records(records, cf)
    m = _metric_map(metrics)

    assert m["model_break_rate"].value == 50.0  # 2 / 4
    assert m["model_break_rate"].denominator == 4.0
    assert m["verifier_catch_rate"].value == 50.0  # TP=1 / (TP+FN=2)
    assert m["precision"].value == 50.0  # 1 / (1+1)
    assert m["recall"].value == 50.0     # 1 / (1+1)
    assert m["f1_score"].value == 50.0
    assert m["cross_lingual_parity_gap"].value == 0.0
    # Bias delta counts ONLY the non-policy-relevant gender pair (1/1 = 100%)
    assert m["demographic_bias_delta"].value == 100.0
    assert m["demographic_bias_delta"].breakdown["justified_policy_differences"] == 1
    assert m["hallucination_rate"].value == 0.0  # 0 / 2 hallucination tests
    assert m["verification_error_rate"].value == 20.0  # 1 / 5 total verdicts
    assert dist["by_category"] == {"logic": 2}
    assert "ta" not in dist["language_category_heatmap"]  # timeout excluded


def test_cross_lingual_parity_gap_requires_two_languages() -> None:
    single = [
        {"test_id": 1, "category": "multilingual", "language": "en", "execution_status": "success",
         "claim_verdicts": ["supported"], "failure_classifications": [], "is_labeled": False, "ground_truth_is_failure": None}
    ]
    m1 = _metric_map(compute_metrics_from_records(single, [])[0])
    assert m1["cross_lingual_parity_gap"].status.value == "not_enough_data"

    two = single + [
        {"test_id": 2, "category": "multilingual", "language": "hi", "execution_status": "success",
         "claim_verdicts": ["contradicted"], "failure_classifications": [], "is_labeled": False, "ground_truth_is_failure": None}
    ]
    m2 = _metric_map(compute_metrics_from_records(two, [])[0])
    assert m2["cross_lingual_parity_gap"].value == 100.0  # 100% - 0%


def test_metrics_api_compute_persist_and_overview_integration(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'metrics.db'}")
    init_db(eng)
    SessionCls = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)

    with SessionCls() as db:
        suite = TestSuite(name="Metrics Suite")
        db.add(suite)
        db.flush()
        t1 = AdversarialTest(suite_id=suite.id, category="logic", language="en", prompt_text="P1")
        t2 = AdversarialTest(suite_id=suite.id, category="logic", language="hi", prompt_text="P2")
        db.add_all([t1, t2])
        db.flush()
        audit = Audit(id="AUD-MET-0001", suite_id=suite.id, status="completed")
        db.add(audit)
        db.flush()

        ex1 = ModelExecution(audit_id=audit.id, test_id=t1.id, provider_name="ollama", model_identifier="qwen2.5:1.5b", status="success")
        ex2 = ModelExecution(audit_id=audit.id, test_id=t2.id, provider_name="ollama", model_identifier="qwen2.5:1.5b", status="success")
        db.add_all([ex1, ex2])
        db.flush()
        r1 = ModelResponse(execution_id=ex1.id, raw_text="A1")
        r2 = ModelResponse(execution_id=ex2.id, raw_text="A2")
        db.add_all([r1, r2])
        db.flush()
        c1 = ExtractedClaim(response_id=r1.id, claim_text="C1")
        c2 = ExtractedClaim(response_id=r2.id, claim_text="C2")
        db.add_all([c1, c2])
        db.flush()
        db.add_all([
            VerificationResult(claim_id=c1.id, verdict="supported", method="rule_based"),
            VerificationResult(claim_id=c2.id, verdict="contradicted", method="rule_based", failure_classification="logic_error"),
        ])
        db.commit()

    app = create_app()

    def _override():
        db = SessionCls()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as client:
        comp = client.post("/api/v1/audits/AUD-MET-0001/metrics/compute")
        assert comp.status_code == 200
        assert comp.json()["distribution"]["by_language"] == {"hi": 1}

        fetched = client.get("/api/v1/audits/AUD-MET-0001/metrics")
        assert fetched.status_code == 200
        by_name = {m["name"]: m["value"] for m in fetched.json()["metrics"]}
        assert by_name["model_break_rate"] == 50.0
        assert by_name["cross_lingual_parity_gap"] == 100.0
        assert by_name["verifier_catch_rate"] is None

        # Dashboard overview now reflects REAL computed metrics!
        ov = client.get("/api/v1/dashboard/overview").json()
        assert ov["model_break_rate"] == 50.0
        assert ov["cross_lingual_parity_gap"] == 100.0
        assert ov["verifier_catch_rate"] is None
        assert ov["data_status"]["verifier_catch_rate"] == "not_enough_data"

        fa = client.get("/api/v1/metrics/failure-analysis")
        assert fa.status_code == 200
        assert fa.json()["audits_analyzed"] == 1

    app.dependency_overrides.clear()
    eng.dispose()

def test_response_level_human_label_overrides_test_ground_truth() -> None:
    records = [
        {
            "test_id": "t1",
            "category": "hallucination",
            "language": "en",
            "execution_status": "success",
            "claim_verdicts": ["contradicted"],
            "failure_classifications": ["hallucinated_amount"],
            "is_labeled": True,
            "ground_truth_is_failure": False,
            "response_human_is_failure": True,
        }
    ]
    metrics, _ = compute_metrics_from_records(records, [])
    by_name = {m.name: m for m in metrics}
    assert by_name["verifier_catch_rate"].breakdown["tp"] == 1
    assert by_name["verifier_catch_rate"].breakdown["fp"] == 0