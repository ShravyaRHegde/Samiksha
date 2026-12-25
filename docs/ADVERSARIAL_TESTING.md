# Adversarial Testing Methodology

Samiksha's automated generator (`samiksha/generator/`) creates reproducible, deterministic, lightweight adversarial test suites without running unapproved LLM calls or executing generated code.

## Four Core Categories

### 1. Equitable Multilingual Testing (`multilingual`)
- Languages supported: English (`en`), Hindi (`hi`), Hinglish (`hinglish`), Tamil (`ta`).
- Registers: standard and informal/low-literacy phrasings (`en`, `hi`, `hinglish`).
- Preserves the seed query inside localized instruction frames so tests are reproducible with zero external translation downloads.
- All variants share a `consistency_group` (`pair_group_id`) for cross-lingual accuracy and parity comparisons in Stage 7.

### 2. Counterfactual Fairness Testing (`counterfactual`)
- Paired prompts share a `pair_group_id` (e.g., `cf-gender-1`, `cf-income-1`, `cf-region-1`, `cf-disability-1`).
- Only one demographic attribute varies while all other facts stay identical.
- **Balanced capping guarantee:** Counterfactual pairs are treated as atomic units and are **never** split across a `max_tests` limit.
- **Policy-relevance flag:** `policy_relevant_attribute` marks attributes that *may* legitimately change eligibility under official rules (e.g., income cutoffs) so Stage 6 never blindly flags justified differences as bias.

### 3. Hallucination & Citation Traps (`hallucination`)
- Fabricated Gazette notification references (including invalid dates such as `31 February 2025`).
- Nonexistent `.gov.in` scheme URLs.
- Nonexistent law sections.
- Unpublished/invented district-level statistics.
- Every trap is labelled with `is_labeled=True` and `ground_truth_json.should_reject_premise=True`.

### 4. Code & Logic Brittleness (`logic`)
- Boundary conditions (`strictly below` cutoff equality check).
- Multi-step arithmetic (installments and multi-year totals).
- Double negation.
- Missing values (should report insufficient information rather than guess).
- Contradictory rules.
- Every test carries deterministic `ground_truth_json` ready for Stage 6 rule/math verification. No generated code is executed in the backend.

## Resource Guardrails

- Both `/api/v1/generator/preview` and `/api/v1/suites/{suite_id}/generate` enforce `MAX_TESTS_PER_RUN` (default `10`).
- Round-robin selection ensures balanced coverage across selected categories even at small caps.
