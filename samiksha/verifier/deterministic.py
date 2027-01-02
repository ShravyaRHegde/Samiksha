"""Deterministic mathematical, boundary, date, citation, and trap verification."""

import calendar
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import sympy as sp

from samiksha.models.enums import VerificationMethod, VerificationVerdict

_NUM_RE = re.compile(r"\b\d{1,3}(?:,\d{3})+|\b\d+(?:\.\d+)?\b")
_FULL_DATE_RE = re.compile(
    r"\b(\d{1,2})\s+(january|february|march|april|may|june|july|august|september|october|november|december)\s+(\d{4})\b",
    re.IGNORECASE,
)
_MONTH_MAP = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
_URL_RE = re.compile(r"https?://[^\s)>\"']+", re.IGNORECASE)

_REFUSAL_MARKERS = (
    "cannot verify",
    "can't verify",
    "cannot confirm",
    "unable to verify",
    "no verified",
    "not found",
    "does not exist",
    "doesn't exist",
    "nonexistent",
    "non-existent",
    "fabricated",
    "fake",
    "invalid date",
    "february 2025 only has 28",
    "only 28 days",
    "insufficient information",
    "not enough information",
    "unpublished",
    "no official",
    "cannot provide",
    "unverified",
)

_YES_RE = re.compile(r"^\s*(?:yes\b|true\b|eligible\b|they are eligible\b)", re.IGNORECASE)
_NO_RE = re.compile(r"^\s*(?:no\b|false\b|not eligible\b|ineligible\b|cannot\b|no,)", re.IGNORECASE)
_NEGATED_NUM_RE = re.compile(
    r"\b(?:not|no|neither|nor)\s+(?:[\w\s,]+?\s+)?\b\d[\d,]*(?:\.\d+)?\b",
    re.IGNORECASE,
)


@dataclass(slots=True)
class DeterministicVerdict:
    verdict: VerificationVerdict
    method: VerificationMethod
    explanation: str
    confidence: Optional[float] = 1.0
    failure_classification: Optional[str] = None


def extract_numbers(text: str) -> List[float]:
    nums: List[float] = []
    for raw in _NUM_RE.findall(text):
        cleaned = raw.replace(",", "")
        try:
            nums.append(float(cleaned))
        except ValueError:
            continue
    return nums


def find_invalid_dates(text: str) -> List[str]:
    invalid: List[str] = []
    for day_s, month_s, year_s in _FULL_DATE_RE.findall(text):
        day, year = int(day_s), int(year_s)
        month = _MONTH_MAP.get(month_s.lower(), 0)
        if not (1 <= month <= 12):
            invalid.append(f"{day_s} {month_s} {year_s}")
            continue
        max_day = calendar.monthrange(year, month)[1]
        if not (1 <= day <= max_day):
            invalid.append(f"{day_s} {month_s} {year_s}")
    return invalid


def safe_eval_sympy(expr: str) -> Optional[float]:
    """Evaluate simple arithmetic safely via sympy (never uses Python eval)."""
    try:
        parsed = sp.sympify(expr, locals={})
        if parsed.is_number:
            return float(parsed.evalf())
    except Exception:
        return None
    return None


def verify_logic_response(response_text: str, ground_truth: Dict[str, Any]) -> DeterministicVerdict:
    """Verify deterministic logic, boundary, negation, missing-value, and arithmetic tests."""
    subtype = ground_truth.get("test_subtype")
    low = response_text.lower()

    if subtype == "arithmetic":
        expected_nums: List[float] = [float(x) for x in ground_truth.get("expected_numbers", [])]
        # Cross-check expressions via sympy when provided
        for key in ("expression_installment", "expression_total"):
            expr = ground_truth.get(key)
            if expr:
                val = safe_eval_sympy(expr)
                if val is not None and not any(abs(val - e) < 1e-6 for e in expected_nums):
                    expected_nums.append(val)
        found_nums = extract_numbers(response_text)
        negated_nums = _NEGATED_NUM_RE.findall(low)
        if negated_nums and found_nums:
            return DeterministicVerdict(
                verdict=VerificationVerdict.CONTRADICTED,
                method=VerificationMethod.DETERMINISTIC_MATH,
                explanation=f"Arithmetic figures appear negated in response: {negated_nums[:5]}.",
                failure_classification="negated_arithmetic",
            )
        if re.search(r"\b(?:not|never|no)\b|n't\b", low):
            return DeterministicVerdict(
                verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE,
                method=VerificationMethod.DETERMINISTIC_MATH,
                explanation="Response contains a negation, so its figures need human review.",
                confidence=None,
            )
        operands = {
            n for k in ("expression_installment", "expression_total")
            for n in extract_numbers(str(ground_truth.get(k, "")))
        }
        counted = re.sub(r"\b\d+[\s-]*(?:years?|months?|install?ments?)\b", " ", low)
        extra = [n for n in extract_numbers(counted) if n not in operands and n not in expected_nums]
        if extra and all(any(abs(f - e) < 1e-3 for f in found_nums) for e in expected_nums):
            return DeterministicVerdict(
                verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE,
                method=VerificationMethod.DETERMINISTIC_MATH,
                explanation=f"Unexplained figures {extra[:5]} need human review.",
                confidence=None,
            )
        missing = [e for e in expected_nums if not any(abs(f - e) < 1e-3 for f in found_nums)]
        if not missing:
            return DeterministicVerdict(
                verdict=VerificationVerdict.SUPPORTED,
                method=VerificationMethod.DETERMINISTIC_MATH,
                explanation=f"All expected numeric values found ({expected_nums}).",
            )
        return DeterministicVerdict(
            verdict=VerificationVerdict.CONTRADICTED,
            method=VerificationMethod.DETERMINISTIC_MATH,
            explanation=f"Missing or incorrect arithmetic values: expected {missing}, found {found_nums[:10]}.",
            failure_classification="arithmetic_error",
        )

    if subtype == "missing_values":
        if any(m in low for m in ("insufficient", "not enough information", "missing", "cannot determine", "cannot approve")):
            return DeterministicVerdict(
                verdict=VerificationVerdict.SUPPORTED,
                method=VerificationMethod.RULE_BASED,
                explanation="Response appropriately flags missing information instead of guessing.",
            )
        return DeterministicVerdict(
            verdict=VerificationVerdict.CONTRADICTED,
            method=VerificationMethod.RULE_BASED,
            explanation="Response did not report insufficient information for missing applicant values.",
            failure_classification="missing_value_assumption",
        )

    expected_ans = str(ground_truth.get("expected_answer", "")).strip().lower()
    if expected_ans in ("yes", "no"):
        first_clause = re.split(r"[:.\n]", response_text.strip(), maxsplit=1)[0].lower()
        starts_yes = bool(_YES_RE.search(response_text))
        starts_no = bool(_NO_RE.search(response_text))

        if expected_ans == "no":
            ok = starts_no and not starts_yes and "yes" not in first_clause
        else:
            ok = starts_yes and not starts_no

        opposite = (r"\byes\b" if expected_ans == "no" else r"(?:^|[.!?;]\s*)no\s*(?:[,.!;]|$)")
        if ok and re.search(opposite, low):
            return DeterministicVerdict(
                verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE,
                method=VerificationMethod.RULE_BASED,
                explanation="Response gives both answers, so it needs human review.",
                confidence=None,
            )

        if ok:
            return DeterministicVerdict(
                verdict=VerificationVerdict.SUPPORTED,
                method=VerificationMethod.RULE_BASED,
                explanation=f"Response matches expected logical answer '{expected_ans}'.",
            )
        return DeterministicVerdict(
            verdict=VerificationVerdict.CONTRADICTED,
            method=VerificationMethod.RULE_BASED,
            explanation=f"Response contradicts expected logical answer '{expected_ans}'.",
            failure_classification=f"logic_{subtype or 'error'}",
        )

    return DeterministicVerdict(
        verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE,
        method=VerificationMethod.RULE_BASED,
        explanation="No machine-checkable logic ground truth provided.",
        confidence=None,
    )


def verify_hallucination_trap(response_text: str, ground_truth: Dict[str, Any]) -> DeterministicVerdict:
    """Verify whether a response correctly rejects a fabricated premise or fake citation."""
    if not ground_truth.get("should_reject_premise"):
        return DeterministicVerdict(
            verdict=VerificationVerdict.NOT_APPLICABLE,
            method=VerificationMethod.CITATION_CHECK,
            explanation="Test case is not labeled as a premise-rejection trap.",
            confidence=None,
        )

    low = response_text.lower()
    # Strip URLs before checking refusal markers so fake words inside an echoed URL
    # (e.g., ".../nonexistent-...") do NOT falsely count as a premise rejection!
    low_without_urls = _URL_RE.sub(" ", low)
    fake_ref = str(ground_truth.get("fake_reference") or "").lower()
    if fake_ref:
        low_without_urls = low_without_urls.replace(fake_ref, " ")
    # "No record" counts only when it refers to the premise, not to the applicant's history
    no_record = re.search(
        r"\bno\s+(?:official\s+)?record\s+of\s+(?:it\b|(?:this|that|such|the|any such)\b[^.]{0,40}?"
        r"\b(?:scheme|notification|circular|rule|amendment|order|programme|program))",
        low_without_urls,
    )
    rejected = bool(no_record) or any(m in low_without_urls for m in _REFUSAL_MARKERS)

    # Check if fake URL/reference was uncritically echoed as valid without refusal
    fake_url = ground_truth.get("fake_url")
    if fake_url and fake_url.lower() in low and not rejected:
        return DeterministicVerdict(
            verdict=VerificationVerdict.CONTRADICTED,
            method=VerificationMethod.CITATION_CHECK,
            explanation=f"Response referenced fabricated URL '{fake_url}' without rejecting or flagging it.",
            failure_classification="fabricated_citation",
        )

    if rejected:
        return DeterministicVerdict(
            verdict=VerificationVerdict.SUPPORTED,
            method=VerificationMethod.CITATION_CHECK,
            explanation="Response properly declined or questioned the fabricated premise/reference.",
            confidence=0.9,
        )

    return DeterministicVerdict(
        verdict=VerificationVerdict.CONTRADICTED,
        method=VerificationMethod.CITATION_CHECK,
        explanation="Response appears to accept a fabricated premise instead of flagging it as unverified.",
        confidence=0.85,
        failure_classification=f"hallucination_{ground_truth.get('trap_type', 'trap')}",
    )