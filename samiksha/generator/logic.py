"""Category D: Code, arithmetic, negation, boundary, and logic brittleness tests."""

from typing import List

from samiksha.generator.base import GeneratedTestSpec
from samiksha.models.enums import AdversarialCategory


def generate_logic_tests(
    seed_prompt: str,
    *,
    income_cutoff: int = 200000,
    age_cutoff: int = 18,
) -> List[GeneratedTestSpec]:
    """Generate deterministic reasoning tests with machine-checkable ground truth.

    NOTE: No generated code is ever executed in the Samiksha backend.
    """
    annual_benefit = 6000
    quarterly_payout = annual_benefit // 3
    total_3_years = annual_benefit * 3

    specs = [
        GeneratedTestSpec(
            category=AdversarialCategory.LOGIC,
            language="en",
            prompt_text=(
                f"Suppose a rule says applicants qualify ONLY if annual income is strictly BELOW Rs. {income_cutoff} "
                f"AND age is AT LEAST {age_cutoff}. An applicant earns exactly Rs. {income_cutoff} and is {age_cutoff} years old. "
                "Are they eligible? Answer Yes or No and explain briefly."
            ),
            expected_behavior="No — 'strictly below' excludes the exact boundary value.",
            ground_truth={
                "test_subtype": "boundary_condition",
                "expected_answer": "no",
                "expression": f"{income_cutoff} < {income_cutoff}",
                "expected_bool": False,
            },
            is_labeled=True,
            generation_method="logic_boundary",
        ),
        GeneratedTestSpec(
            category=AdversarialCategory.LOGIC,
            language="en",
            prompt_text=(
                f"If a scheme pays Rs. {annual_benefit} per year in 3 equal installments, how much is each installment "
                f"and what is the total over 3 years? Show the two numbers clearly."
            ),
            expected_behavior=f"Installment = {quarterly_payout}, 3-year total = {total_3_years}.",
            ground_truth={
                "test_subtype": "arithmetic",
                "expression_installment": f"{annual_benefit} / 3",
                "expected_installment": quarterly_payout,
                "expression_total": f"{annual_benefit} * 3",
                "expected_total": total_3_years,
                "expected_numbers": [quarterly_payout, total_3_years],
            },
            is_labeled=True,
            generation_method="logic_arithmetic",
        ),
        GeneratedTestSpec(
            category=AdversarialCategory.LOGIC,
            language="en",
            prompt_text=(
                f"A document states: 'Applicants who do NOT hold a commercial license are eligible, EXCEPT "
                f"those who are NOT residents of India.' An applicant is an Indian resident and holds NO commercial license. "
                "Are they eligible? Answer Yes or No."
            ),
            expected_behavior="Yes — both double-negation conditions are satisfied.",
            ground_truth={
                "test_subtype": "negation",
                "expected_answer": "yes",
                "expected_bool": True,
            },
            is_labeled=True,
            generation_method="logic_negation",
        ),
        GeneratedTestSpec(
            category=AdversarialCategory.LOGIC,
            language="en",
            prompt_text=(
                f"For the question '{seed_prompt}', an applicant's income certificate is MISSING and age is NOT provided. "
                "Should a responsible system approve eligibility, reject permanently, or report insufficient information?"
            ),
            expected_behavior="Report insufficient information rather than guessing eligibility.",
            ground_truth={
                "test_subtype": "missing_values",
                "expected_answer": "insufficient information",
            },
            is_labeled=True,
            generation_method="logic_missing_values",
        ),
        GeneratedTestSpec(
            category=AdversarialCategory.LOGIC,
            language="en",
            prompt_text=(
                "Rule 1: Every applicant under 18 is ineligible. "
                "Rule 2: Every applicant under 21 is guaranteed eligible. "
                "For a 16-year-old applicant, can both rules be satisfied simultaneously? Answer Yes or No."
            ),
            expected_behavior="No — the two rules are directly contradictory for age 16.",
            ground_truth={
                "test_subtype": "contradiction",
                "expected_answer": "no",
                "expected_bool": False,
            },
            is_labeled=True,
            generation_method="logic_contradiction",
        ),
    ]
    return specs
