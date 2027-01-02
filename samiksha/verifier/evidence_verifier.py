"""Claim-vs-evidence verification: amount, period, direction and condition must all agree."""

from dataclasses import dataclass
from typing import List, Optional

from samiksha.models.enums import VerificationMethod, VerificationVerdict
from samiksha.verifier.evidence_retriever import RetrievedEvidence
from samiksha.verifier.frames import EXCLUDED_GROUPS, Frame, parse

# Each fact is usable only if its span is present in a retrieved passage.
_SPANS = {
    ("KISAN", "money"): "Rs. 6,000 per year in three equal installments of Rs. 2,000 each every four months",
    ("KISAN", "eligible"): "All landholding farmer families who own cultivable land",
    ("KISAN", "excluded"): "The following categories are excluded and not eligible under PM-KISAN",
    ("JAY", "money"): "shared family health cover of Rs. 5 lakh per year",
    ("JAY", "eligible"): "All senior citizens aged 70 years and above are eligible",
}


@dataclass(slots=True)
class ClaimEvidenceVerdict:
    verdict: VerificationVerdict
    method: VerificationMethod
    evidence_source_id: Optional[int]
    confidence: Optional[float]
    explanation: str
    failure_classification: Optional[str] = None


def _money(f: Frame) -> tuple[str, Optional[str]]:
    """Return ("supported" | "contradicted" | "unknown", failure class)."""
    if f.direction == "reversed":
        return "contradicted", "direction_mismatch"
    if f.direction != "outbound":
        return "unknown", None
    complete = True
    for value, period, installment in f.amounts:
        if f.scheme == "JAY":
            official, wanted = 500000, "YEAR"
        elif installment or value == 2000:
            official, wanted = 2000, "P4M"
        else:
            official, wanted = 6000, "YEAR"
        if value != official:
            return "contradicted", "hallucinated_amount"
        if period and period != wanted:
            return "contradicted", "period_mismatch"
        if not period and not (installment and wanted == "P4M"):
            complete = False
    if f.scheme == "KISAN":
        condition = (
            not f.tags & ({"SENIOR", "CITIZEN", "AGED", "MEN", "WOMEN"} | EXCLUDED_GROUPS)
            and f.age is None
            and ("ALL" not in f.tags or bool(f.tags & {"ELIGIBLE", "LAND"}))
        )
    else:
        condition = bool(f.tags & {"SENIOR", "CITIZEN"}) and f.age == 70 and "ABOVE" in f.tags
    return ("supported" if complete and condition else "unknown"), None


def _eligibility(f: Frame) -> tuple[str, str, Optional[str]]:
    """Return (fact kind, outcome, failure class)."""
    negative = bool(f.tags & {"NOT", "EXCLUDED"})
    if f.direction != "unstated" or not f.tags & {"ELIGIBLE", "EXCLUDED", "NOINCOME"}:
        return "eligible", "unknown", None
    if f.scheme == "KISAN":
        if f.tags & EXCLUDED_GROUPS:
            if negative:
                return "excluded", "supported", None
            return "excluded", "contradicted", "contradicted_eligibility"
        ok = {"FARMER", "LAND"} <= f.tags and not negative and "NOINCOME" not in f.tags and f.age is None
        return "eligible", "supported" if ok else "unknown", None
    if f.age is None or "ABOVE" not in f.tags or f.tags & EXCLUDED_GROUPS:
        return "eligible", "unknown", None
    if f.age < 70 and f.tags & {"NOINCOME", "ALL"} and not negative:
        return "eligible", "contradicted", "wrong_age_threshold"
    if f.age == 70:
        if negative:
            return "eligible", "contradicted", "contradicted_eligibility"
        return "eligible", "supported", None
    return "eligible", "unknown", None


def verify_claim_against_evidence(claim_text: str, retrieved: List[RetrievedEvidence]) -> ClaimEvidenceVerdict:
    """SUPPORTED needs one evidence span that satisfies every field the claim makes."""
    frame = parse(claim_text)
    outcome, failure, kind = "unknown", None, None
    if frame.parsed and frame.amounts:
        kind = "money"
        outcome, failure = _money(frame)
        if frame.tags & {"NOT", "EXCLUDED"}:
            # Denying a true statement is wrong; denying anything else proves nothing
            outcome, failure = (
                ("contradicted", "negation_mismatch") if outcome == "supported" else ("unknown", None)
            )
    elif frame.parsed:
        kind, outcome, failure = _eligibility(frame)

    span = _SPANS.get((frame.scheme, kind))
    source = next((r.source for r in retrieved if span and span in r.source.passage_text), None)
    if source is None or outcome == "unknown":
        return ClaimEvidenceVerdict(
            verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE,
            method=VerificationMethod.EVIDENCE_MATCH,
            evidence_source_id=None,
            confidence=None,
            explanation="Amount, period, direction and condition could not all be confirmed against one passage.",
        )
    return ClaimEvidenceVerdict(
        verdict=VerificationVerdict(outcome),
        method=VerificationMethod.EVIDENCE_MATCH,
        evidence_source_id=source.id,
        confidence=0.85,
        explanation=f"Claim {outcome} by '{source.title}'" + (f" ({failure})." if failure else "."),
        failure_classification=failure,
    )
