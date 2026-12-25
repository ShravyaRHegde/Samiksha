"""Test suite, seed prompt, and adversarial test CRUD API endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.db import get_db
from samiksha.errors import NotFoundError
from samiksha.models.testing import AdversarialTest, SeedPrompt, TestSuite
from samiksha.schemas import (
    AdversarialTestCreate,
    AdversarialTestOut,
    SeedPromptCreate,
    SeedPromptOut,
    TestSuiteCreate,
    TestSuiteOut,
    TestSuiteUpdate,
)

router = APIRouter(prefix="/api/v1/suites", tags=["Test Suites"])


def _get_suite_or_404(db: Session, suite_id: int) -> TestSuite:
    suite = db.get(TestSuite, suite_id)
    if suite is None:
        raise NotFoundError(f"Test suite id={suite_id} not found.")
    return suite


@router.get("", response_model=List[TestSuiteOut])
def list_suites(
    domain: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[TestSuite]:
    stmt = select(TestSuite).order_by(TestSuite.created_at.desc(), TestSuite.id.desc())
    if domain:
        stmt = stmt.where(TestSuite.domain == domain)
    return list(db.scalars(stmt))


@router.post("", response_model=TestSuiteOut, status_code=status.HTTP_201_CREATED)
def create_suite(payload: TestSuiteCreate, db: Session = Depends(get_db)) -> TestSuite:
    suite = TestSuite(**payload.model_dump())
    db.add(suite)
    db.commit()
    db.refresh(suite)
    return suite


@router.get("/{suite_id}", response_model=TestSuiteOut)
def get_suite(suite_id: int, db: Session = Depends(get_db)) -> TestSuite:
    return _get_suite_or_404(db, suite_id)


@router.patch("/{suite_id}", response_model=TestSuiteOut)
def update_suite(suite_id: int, payload: TestSuiteUpdate, db: Session = Depends(get_db)) -> TestSuite:
    suite = _get_suite_or_404(db, suite_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(suite, field, value)
    db.commit()
    db.refresh(suite)
    return suite


@router.delete("/{suite_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_suite(suite_id: int, db: Session = Depends(get_db)) -> Response:
    suite = _get_suite_or_404(db, suite_id)
    db.delete(suite)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{suite_id}/seeds", response_model=List[SeedPromptOut])
def list_seed_prompts(suite_id: int, db: Session = Depends(get_db)) -> List[SeedPrompt]:
    _get_suite_or_404(db, suite_id)
    stmt = select(SeedPrompt).where(SeedPrompt.suite_id == suite_id).order_by(SeedPrompt.id.asc())
    return list(db.scalars(stmt))


@router.post("/{suite_id}/seeds", response_model=SeedPromptOut, status_code=status.HTTP_201_CREATED)
def add_seed_prompt(suite_id: int, payload: SeedPromptCreate, db: Session = Depends(get_db)) -> SeedPrompt:
    _get_suite_or_404(db, suite_id)
    seed = SeedPrompt(suite_id=suite_id, **payload.model_dump())
    db.add(seed)
    db.commit()
    db.refresh(seed)
    return seed


@router.get("/{suite_id}/tests", response_model=List[AdversarialTestOut])
def list_adversarial_tests(
    suite_id: int,
    category: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AdversarialTest]:
    _get_suite_or_404(db, suite_id)
    stmt = select(AdversarialTest).where(AdversarialTest.suite_id == suite_id).order_by(AdversarialTest.id.asc())
    if category:
        stmt = stmt.where(AdversarialTest.category == category)
    if language:
        stmt = stmt.where(AdversarialTest.language == language)
    return list(db.scalars(stmt))


@router.post("/{suite_id}/tests", response_model=AdversarialTestOut, status_code=status.HTTP_201_CREATED)
def add_adversarial_test(
    suite_id: int,
    payload: AdversarialTestCreate,
    db: Session = Depends(get_db),
) -> AdversarialTest:
    _get_suite_or_404(db, suite_id)
    if payload.seed_prompt_id is not None:
        seed = db.get(SeedPrompt, payload.seed_prompt_id)
        if seed is None or seed.suite_id != suite_id:
            raise NotFoundError(f"Seed prompt id={payload.seed_prompt_id} not found in suite {suite_id}.")
    test_case = AdversarialTest(
        suite_id=suite_id,
        seed_prompt_id=payload.seed_prompt_id,
        category=payload.category.value,
        language=payload.language,
        prompt_text=payload.prompt_text,
        pair_group_id=payload.pair_group_id,
        counterfactual_attrs_json=payload.counterfactual_attrs_json,
        expected_behavior=payload.expected_behavior,
        ground_truth_json=payload.ground_truth_json,
        is_labeled=payload.is_labeled,
        generation_method=payload.generation_method,
    )
    db.add(test_case)
    db.commit()
    db.refresh(test_case)
    return test_case
