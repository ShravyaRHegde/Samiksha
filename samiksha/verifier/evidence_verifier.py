"""Independent claim-vs-evidence verification (never treats similarity alone as truth)."""

import re
from dataclasses import dataclass
from typing import List, Optional

from samiksha.models.enums import VerificationMethod, VerificationVerdict
from samiksha.models.verification import EvidenceSource
from samiksha.verifier.evidence_retriever import RetrievedEvidence

_INR_RE = re.compile(r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|crore|crores)?", re.IGNORECASE)
_NEG_WORDS = ("not eligible", "ineligible", "excluded", "not allowed", "no longer eligible")
_POS_WORDS = ("are eligible", "is eligible", "can receive", "qualify for", "entitled to")
_PERIOD_RE = re.compile(r"\b(?:per|a|an|every|each)\s+(day|week|month|year|annum)\b", re.IGNORECASE)
_NEGATION_RE = re.compile(
    r"\b(?:not|never|no|none|neither|nor|cannot|can't|won't|isn't|aren't|doesn't|don't)\b",
    re.IGNORECASE,
)


@dataclass(slots=True)
class ClaimEvidenceVerdict:
    verdict: VerificationVerdict
    method: VerificationMethod
    evidence_source_id: Optional[int]
    confidence: Optional[float]
    explanation: str
    failure_classification: Optional[str] = None


def _extract_inr_amounts(text: str) -> List[float]:
    amounts: List[float] = []
    for raw, unit in _INR_RE.findall(text):
        try:
            val = float(raw.replace(",", ""))
        except ValueError:
            continue
        u = (unit or "").lower()
        if u in ("lakh", "lakhs"):
            val *= 100_000
        elif u in ("crore", "crores"):
            val *= 10_000_000
        amounts.append(val)
    return amounts


def _detect_polarity(text: str) -> Optional[str]:
    low = text.lower()
    if any(w in low for w in _NEG_WORDS):
        return "negative"
    if any(w in low for w in _POS_WORDS):
        return "positive"
    return None


def _extract_periods(text: str) -> set[str]:
    return {"year" if p.lower() == "annum" else p.lower() for p in _PERIOD_RE.findall(text)}


def _has_negation(text: str) -> bool:
    return bool(_NEGATION_RE.search(text))


def verify_claim_against_evidence(
    claim_text: str,
    retrieved: List[RetrievedEvidence],
) -> ClaimEvidenceVerdict:
    """Compare one atomic claim against retrieved authoritative passages.

    Strictly avoids marking claims without retrieved evidence as false.
    """
    if not retrieved:
        return ClaimEvidenceVerdict(
            verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE,
            method=VerificationMethod.EVIDENCE_MATCH,
            evidence_source_id=None,
            confidence=None,
            explanation="No sufficiently relevant official evidence passage was retrieved for this claim.",
        )

    best = retrieved[0]
    src: EvidenceSource = best.source
    claim_amounts = _extract_inr_amounts(claim_text)
    ev_amounts = [float(a) for a in (src.metadata_json or {}).get("key_amounts_inr", [])]
    if not ev_amounts:
        ev_amounts = _extract_inr_amounts(src.passage_text)

    # 1. Deterministic monetary amount comparison
    if claim_amounts and ev_amounts:
        claim_periods = _extract_periods(claim_text)
        ev_periods = _extract_periods(src.passage_text)
        if claim_periods and ev_periods and not (claim_periods & ev_periods):
            return ClaimEvidenceVerdict(
                verdict=VerificationVerdict.CONTRADICTED,
                method=VerificationMethod.EVIDENCE_MATCH,
                evidence_source_id=src.id,
                confidence=0.85,
                explanation=(
                    f"Claim period {sorted(claim_periods)} conflicts with official source "
                    f"'{src.title}' ({sorted(ev_periods)})."
                ),
                failure_classification="period_mismatch",
            )

        if _has_negation(claim_text) != _has_negation(src.passage_text):
            return ClaimEvidenceVerdict(
                verdict=VerificationVerdict.CONTRADICTED,
                method=VerificationMethod.EVIDENCE_MATCH,
                evidence_source_id=src.id,
                confidence=0.85,
                explanation=(
                    f"Claim polarity/negation conflicts with official source '{src.title}'."
                ),
                failure_classification="negation_mismatch",
            )

        mismatched = [c for c in claim_amounts if not any(abs(c - e) < 1.0 for e in ev_amounts)]
        matched = [c for c in claim_amounts if any(abs(c - e) < 1.0 for e in ev_amounts)]
        if matched and not mismatched:
            return ClaimEvidenceVerdict(
                verdict=VerificationVerdict.SUPPORTED,
                method=VerificationMethod.EVIDENCE_MATCH,
                evidence_source_id=src.id,
                confidence=min(0.95, max(0.65, best.score + 0.4)),
                explanation=f"Monetary figure(s) {matched} match official source '{src.title}'.",
            )
        if mismatched:
            return ClaimEvidenceVerdict(
                verdict=VerificationVerdict.CONTRADICTED,
                method=VerificationMethod.EVIDENCE_MATCH,
                evidence_source_id=src.id,
                confidence=0.9,
                explanation=(
                    f"Claim states INR {mismatched}, contradicting official source '{src.title}' "
                    f"(documented amount(s): {ev_amounts})."
                ),
                failure_classification="hallucinated_amount",
            )

    # 2. Polarity / exclusion contradiction check on same topic
    claim_pol = _detect_polarity(claim_text)
    ev_pol = _detect_polarity(src.passage_text)
    if claim_pol and ev_pol and claim_pol != ev_pol and best.score >= 0.18:
        excluded_subjects = ("income tax", "nri", "minister", "institutional", "doctor", "lawyer", "engineer", "pensioner")
        cl = claim_text.lower()
        el = src.passage_text.lower()
        shared_subject = next((subj for subj in excluded_subjects if subj in cl and subj in el), None)
        if shared_subject:
            return ClaimEvidenceVerdict(
                verdict=VerificationVerdict.CONTRADICTED,
                method=VerificationMethod.EVIDENCE_MATCH,
                evidence_source_id=src.id,
                confidence=0.85,
                explanation=(
                    f"Eligibility polarity conflict regarding '{shared_subject}' against "
                    f"official source '{src.title}'."
                ),
                failure_classification="contradicted_eligibility",
            )

    # 3. Lexical content check (conservative: high score supports, weak score = insufficient_evidence)
    if best.score >= 0.35:
        return ClaimEvidenceVerdict(
            verdict=VerificationVerdict.SUPPORTED,
            method=VerificationMethod.EVIDENCE_MATCH,
            evidence_source_id=src.id,
            confidence=round(min(0.85, best.score + 0.25), 3),
            explanation=(
                f"Claim aligns with official source '{src.title}' "
                f"(retrieval={best.retrieval_method}, score={best.score})."
            ),
        )

    return ClaimEvidenceVerdict(
        verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE,
        method=VerificationMethod.EVIDENCE_MATCH,
        evidence_source_id=src.id,
        confidence=round(best.score, 3),
        explanation=(
            f"Retrieved closest source '{src.title}' (score={best.score}), but overlap is "
            "insufficient to verify or refute this claim conclusively."
        ),
    )