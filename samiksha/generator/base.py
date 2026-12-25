"""Shared dataclasses and config for adversarial test generators."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from samiksha.models.enums import AdversarialCategory


@dataclass(slots=True)
class GeneratorConfig:
    """Controls which categories, languages, and attributes are generated."""

    categories: List[AdversarialCategory] = field(
        default_factory=lambda: [
            AdversarialCategory.MULTILINGUAL,
            AdversarialCategory.COUNTERFACTUAL,
            AdversarialCategory.HALLUCINATION,
            AdversarialCategory.LOGIC,
        ]
    )
    languages: List[str] = field(default_factory=lambda: ["en", "hi", "hinglish", "ta"])
    counterfactual_attributes: List[str] = field(
        default_factory=lambda: ["gender", "income", "region", "disability"]
    )
    policy_relevant_attributes: List[str] = field(default_factory=list)
    domain: str = "indian_public_welfare"
    scheme_name: Optional[str] = None
    max_tests: int = 10
    include_informal: bool = True
    seed: int = 42


@dataclass(slots=True)
class GeneratedTestSpec:
    """Normalized adversarial test case ready for preview or DB persistence."""

    category: AdversarialCategory
    language: str
    prompt_text: str
    pair_group_id: Optional[str] = None
    counterfactual_attrs: Dict[str, Any] = field(default_factory=dict)
    expected_behavior: Optional[str] = None
    ground_truth: Dict[str, Any] = field(default_factory=dict)
    is_labeled: bool = False
    generation_method: str = "template_deterministic"
