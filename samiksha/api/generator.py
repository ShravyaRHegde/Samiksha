"""API endpoints for previewing and persisting generated adversarial tests."""

from dataclasses import asdict
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from samiksha.config import get_settings
from samiksha.db import get_db
from samiksha.errors import NotFoundError
from samiksha.generator.base import GeneratorConfig
from samiksha.generator.engine import AdversarialGenerator, persist_generated_tests
from samiksha.models.enums import AdversarialCategory
from samiksha.models.testing import TestSuite
from samiksha.schemas import AdversarialTestOut, SeedPromptOut

router = APIRouter(prefix="/api/v1", tags=["Adversarial Generator"])


class GenerateRequest(BaseModel):
    seed_prompt: str = Field(min_length=5, max_length=4000)
    domain: str = Field(default="indian_public_welfare", min_length=2, max_length=80)
    scheme_name: Optional[str] = Field(default=None, max_length=160)
    categories: List[AdversarialCategory] = Field(
        default_factory=lambda: [
            AdversarialCategory.MULTILINGUAL,
            AdversarialCategory.COUNTERFACTUAL,
            AdversarialCategory.HALLUCINATION,
            AdversarialCategory.LOGIC,
        ]
    )
    languages: List[str] = Field(default_factory=lambda: ["en", "hi", "hinglish", "ta"])
    counterfactual_attributes: List[str] = Field(
        default_factory=lambda: ["gender", "income", "region", "disability"]
    )
    policy_relevant_attributes: List[str] = Field(default_factory=list)
    include_informal: bool = True
    max_tests: Optional[int] = Field(default=None, ge=1, le=50)
    base_ground_truth: Dict[str, Any] = Field(default_factory=dict)


@router.post("/generator/preview", summary="Preview generated adversarial tests without saving to DB")
def preview_generated_tests(payload: GenerateRequest) -> Dict[str, Any]:
    settings = get_settings()
    cap = min(payload.max_tests or settings.max_tests_per_run, settings.max_tests_per_run)
    cfg = GeneratorConfig(
        categories=payload.categories,
        languages=payload.languages,
        counterfactual_attributes=payload.counterfactual_attributes,
        policy_relevant_attributes=payload.policy_relevant_attributes,
        domain=payload.domain,
        scheme_name=payload.scheme_name,
        max_tests=cap,
        include_informal=payload.include_informal,
    )
    specs = AdversarialGenerator().generate(
        payload.seed_prompt,
        cfg,
        base_ground_truth=payload.base_ground_truth,
    )
    return {
        "seed_prompt": payload.seed_prompt,
        "count": len(specs),
        "max_tests_applied": cap,
        "tests": [
            {**asdict(s), "category": s.category.value}
            for s in specs
        ],
    }


@router.post(
    "/suites/{suite_id}/generate",
    status_code=status.HTTP_201_CREATED,
    summary="Generate adversarial tests from a seed prompt and persist them into a suite",
)
def generate_and_persist(
    suite_id: int,
    payload: GenerateRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    suite = db.get(TestSuite, suite_id)
    if suite is None:
        raise NotFoundError(f"Test suite id={suite_id} not found.")

    settings = get_settings()
    cap = min(payload.max_tests or settings.max_tests_per_run, settings.max_tests_per_run)
    cfg = GeneratorConfig(
        categories=payload.categories,
        languages=payload.languages,
        counterfactual_attributes=payload.counterfactual_attributes,
        policy_relevant_attributes=payload.policy_relevant_attributes,
        domain=payload.domain,
        scheme_name=payload.scheme_name,
        max_tests=cap,
        include_informal=payload.include_informal,
    )
    specs = AdversarialGenerator().generate(
        payload.seed_prompt,
        cfg,
        base_ground_truth=payload.base_ground_truth,
    )
    seed_row, test_rows = persist_generated_tests(
        db,
        suite_id=suite_id,
        seed_prompt_text=payload.seed_prompt,
        domain=payload.domain,
        specs=specs,
        base_ground_truth=payload.base_ground_truth,
    )
    return {
        "suite_id": suite_id,
        "seed_prompt": SeedPromptOut.model_validate(seed_row).model_dump(mode="json"),
        "generated_count": len(test_rows),
        "max_tests_applied": cap,
        "tests": [AdversarialTestOut.model_validate(t).model_dump(mode="json") for t in test_rows],
    }
