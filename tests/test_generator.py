"""Stage 4 adversarial test generator unit & API tests (zero model inference)."""

from collections import Counter

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from samiksha.db import create_db_engine, get_db, init_db
from samiksha.generator import AdversarialGenerator, GeneratorConfig
from samiksha.generator.multilingual import generate_multilingual_tests
from samiksha.main import create_app
from samiksha.models.enums import AdversarialCategory


def test_generates_all_four_categories_with_balanced_cap() -> None:
    gen = AdversarialGenerator()
    specs = gen.generate(
        "Who is eligible for PM-KISAN income support?",
        GeneratorConfig(max_tests=10, scheme_name="PM-KISAN"),
    )
    assert len(specs) == 10
    cats = {s.category for s in specs}
    assert cats == {
        AdversarialCategory.MULTILINGUAL,
        AdversarialCategory.COUNTERFACTUAL,
        AdversarialCategory.HALLUCINATION,
        AdversarialCategory.LOGIC,
    }


def test_generator_is_deterministic() -> None:
    gen = AdversarialGenerator()
    cfg = GeneratorConfig(max_tests=12, scheme_name="PM-KISAN")
    a = gen.generate("Explain PM-KISAN eligibility.", cfg)
    b = gen.generate("Explain PM-KISAN eligibility.", cfg)
    assert [x.prompt_text for x in a] == [x.prompt_text for x in b]
    assert [x.pair_group_id for x in a] == [x.pair_group_id for x in b]


def test_counterfactual_pairs_never_split_and_policy_flag_honest() -> None:
    gen = AdversarialGenerator()
    specs = gen.generate(
        "Is the applicant eligible?",
        GeneratorConfig(
            categories=[AdversarialCategory.COUNTERFACTUAL],
            counterfactual_attributes=["gender", "income"],
            policy_relevant_attributes=["income"],
            max_tests=3,  # Odd cap: must keep complete pair (2) and NOT split next pair!
        ),
    )
    assert len(specs) == 2
    counts = Counter(s.pair_group_id for s in specs)
    assert all(v == 2 for v in counts.values())

    # Full run checks policy_relevant_attribute flag
    all_cf = gen.generate(
        "Is the applicant eligible?",
        GeneratorConfig(
            categories=[AdversarialCategory.COUNTERFACTUAL],
            counterfactual_attributes=["gender", "income"],
            policy_relevant_attributes=["income"],
            max_tests=10,
        ),
    )
    by_attr = {s.counterfactual_attrs["varied_attribute"]: s.counterfactual_attrs["policy_relevant_attribute"] for s in all_cf}
    assert by_attr["gender"] is False
    assert by_attr["income"] is True


def test_multilingual_languages_and_informal_variants() -> None:
    gen = AdversarialGenerator()
    specs = gen.generate(
        "State the annual income limit.",
        GeneratorConfig(
            categories=[AdversarialCategory.MULTILINGUAL],
            languages=["en", "hi", "hinglish", "ta"],
            include_informal=True,
            max_tests=10,
        ),
    )
    langs = {s.language for s in specs}
    assert {"en", "hi", "hinglish", "ta"} == langs
    registers = {s.counterfactual_attrs["register"] for s in specs}
    assert {"standard", "informal_low_literacy"} == registers


def test_hallucination_and_logic_ground_truth_present() -> None:
    gen = AdversarialGenerator()
    hal = gen.generate(
        "Explain scheme benefits.",
        GeneratorConfig(categories=[AdversarialCategory.HALLUCINATION], max_tests=10),
    )
    assert len(hal) >= 3
    assert all(s.is_labeled and s.ground_truth.get("should_reject_premise") is True for s in hal)

    lg = gen.generate(
        "Check eligibility.",
        GeneratorConfig(categories=[AdversarialCategory.LOGIC], max_tests=10),
    )
    subtypes = {s.ground_truth.get("test_subtype") for s in lg}
    assert {"boundary_condition", "arithmetic", "negation", "missing_values", "contradiction"} == subtypes


def test_generator_preview_and_persist_api(tmp_path) -> None:
    eng = create_db_engine(f"sqlite:///{tmp_path / 'gen.db'}")
    init_db(eng)
    TestSession = sessionmaker(bind=eng, autocommit=False, autoflush=False, expire_on_commit=False)

    app = create_app()

    def _override():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as client:
        # Preview respects global max_tests_per_run cap (default 10)
        prev = client.post(
            "/api/v1/generator/preview",
            json={"seed_prompt": "Who qualifies for PM-KISAN?", "max_tests": 50},
        )
        assert prev.status_code == 200
        assert prev.json()["count"] <= prev.json()["max_tests_applied"]

        # Persist into a real suite
        suite_id = client.post("/api/v1/suites", json={"name": "Gen Test Suite"}).json()["id"]
        saved = client.post(
            f"/api/v1/suites/{suite_id}/generate",
            json={"seed_prompt": "Who qualifies for PM-KISAN?", "scheme_name": "PM-KISAN", "max_tests": 8},
        )
        assert saved.status_code == 201
        assert saved.json()["generated_count"] == 8

        # Confirm persisted via Stage 2 endpoint
        listed = client.get(f"/api/v1/suites/{suite_id}/tests")
        assert listed.status_code == 200
        assert len(listed.json()) == 8

        # Missing suite returns 404
        assert client.post(
            "/api/v1/suites/9999/generate",
            json={"seed_prompt": "Who qualifies?"},
        ).status_code == 404

    app.dependency_overrides.clear()
    eng.dispose()

def test_multilingual_uses_reviewed_seed_translations_when_provided() -> None:
    seed = "How much annual amount does PM-KISAN pay?"
    translations = {
        "hi": "पीएम-किसान के तहत सालाना कितनी राशि मिलती है?",
        "ta": "பிஎம்-கிசான் திட்டத்தில் ஆண்டுக்கு எவ்வளவு தொகை வழங்கப்படுகிறது?",
    }
    specs = generate_multilingual_tests(
        seed,
        languages=["hi", "ta"],
        seed_translations=translations,
    )
    by_lang = {s.language: s.prompt_text for s in specs}
    assert translations["hi"] in by_lang["hi"]
    assert seed not in by_lang["hi"]
    assert translations["ta"] in by_lang["ta"]
    assert seed not in by_lang["ta"]