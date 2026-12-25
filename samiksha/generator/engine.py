"""Orchestrator for Samiksha adversarial test suite generation and persistence."""

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from samiksha.generator.base import GeneratedTestSpec, GeneratorConfig
from samiksha.generator.counterfactual import generate_counterfactual_pairs
from samiksha.generator.hallucination import generate_hallucination_traps
from samiksha.generator.logic import generate_logic_tests
from samiksha.generator.multilingual import generate_multilingual_tests
from samiksha.models.enums import AdversarialCategory
from samiksha.models.testing import AdversarialTest, SeedPrompt


class AdversarialGenerator:
    """Deterministic, lightweight adversarial test generator (zero LLM calls)."""

    def generate(
        self,
        seed_prompt: str,
        config: Optional[GeneratorConfig] = None,
        *,
        base_ground_truth: Optional[Dict[str, Any]] = None,
    ) -> List[GeneratedTestSpec]:
        cfg = config or GeneratorConfig()
        cleaned = seed_prompt.strip()
        if not cleaned:
            return []

        buckets: List[List[GeneratedTestSpec]] = []

        if AdversarialCategory.MULTILINGUAL in cfg.categories:
            ml = generate_multilingual_tests(
                cleaned,
                cfg.languages,
                include_informal=cfg.include_informal,
                base_ground_truth=base_ground_truth,
            )
            if ml:
                buckets.append(ml)

        if AdversarialCategory.COUNTERFACTUAL in cfg.categories:
            cf = generate_counterfactual_pairs(
                cleaned,
                cfg.counterfactual_attributes,
                policy_relevant_attributes=cfg.policy_relevant_attributes,
                base_ground_truth=base_ground_truth,
            )
            if cf:
                buckets.append(cf)

        if AdversarialCategory.HALLUCINATION in cfg.categories:
            hal = generate_hallucination_traps(
                cleaned,
                domain=cfg.domain,
                scheme_name=cfg.scheme_name,
            )
            if hal:
                buckets.append(hal)

        if AdversarialCategory.LOGIC in cfg.categories:
            lg = generate_logic_tests(cleaned)
            if lg:
                buckets.append(lg)

        return _balanced_cap(buckets, max_tests=max(1, cfg.max_tests))


def _balanced_cap(buckets: List[List[GeneratedTestSpec]], max_tests: int) -> List[GeneratedTestSpec]:
    """Round-robin across categories while keeping counterfactual pairs intact."""
    selected: List[GeneratedTestSpec] = []
    # Group each bucket into atomic units (counterfactual pairs stay together)
    unit_buckets: List[List[List[GeneratedTestSpec]]] = []
    for bucket in buckets:
        units: List[List[GeneratedTestSpec]] = []
        idx = 0
        while idx < len(bucket):
            item = bucket[idx]
            if item.category == AdversarialCategory.COUNTERFACTUAL and item.pair_group_id:
                pair = [item]
                if idx + 1 < len(bucket) and bucket[idx + 1].pair_group_id == item.pair_group_id:
                    pair.append(bucket[idx + 1])
                    idx += 2
                else:
                    idx += 1
                units.append(pair)
            else:
                units.append([item])
                idx += 1
        unit_buckets.append(units)

    positions = [0] * len(unit_buckets)
    made_progress = True
    while len(selected) < max_tests and made_progress:
        made_progress = False
        for b_idx, units in enumerate(unit_buckets):
            pos = positions[b_idx]
            if pos >= len(units):
                continue
            unit = units[pos]
            positions[b_idx] += 1
            if len(selected) + len(unit) <= max_tests:
                selected.extend(unit)
                made_progress = True
            elif len(unit) == 1 and len(selected) < max_tests:
                selected.append(unit[0])
                made_progress = True
            # Never split a counterfactual pair if only 1 slot remains!
    return selected


def persist_generated_tests(
    db: Session,
    *,
    suite_id: int,
    seed_prompt_text: str,
    domain: str,
    specs: List[GeneratedTestSpec],
    language: str = "en",
    base_ground_truth: Optional[Dict[str, Any]] = None,
) -> tuple[SeedPrompt, List[AdversarialTest]]:
    """Save the seed prompt and all generated adversarial tests into SQLite."""
    seed = SeedPrompt(
        suite_id=suite_id,
        prompt_text=seed_prompt_text,
        domain=domain,
        language=language,
        ground_truth_json=dict(base_ground_truth or {}),
    )
    db.add(seed)
    db.flush()

    rows: List[AdversarialTest] = []
    for spec in specs:
        row = AdversarialTest(
            suite_id=suite_id,
            seed_prompt_id=seed.id,
            category=spec.category.value,
            language=spec.language,
            prompt_text=spec.prompt_text,
            pair_group_id=spec.pair_group_id,
            counterfactual_attrs_json=spec.counterfactual_attrs,
            expected_behavior=spec.expected_behavior,
            ground_truth_json=spec.ground_truth,
            is_labeled=spec.is_labeled,
            generation_method=spec.generation_method,
        )
        db.add(row)
        rows.append(row)

    db.commit()
    db.refresh(seed)
    for row in rows:
        db.refresh(row)
    return seed, rows
