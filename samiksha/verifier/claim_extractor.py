
import re
from dataclasses import dataclass
from typing import List

from samiksha.models.enums import ClaimType

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।])\s+|\n+")
_CLAUSE_SPLIT_RE = re.compile(r";\s+|,\s+(?=(?:and|also|but|however)\s+)", re.IGNORECASE)
_BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_NUMBER_RE = re.compile(
    r"(?:rs\.?|inr|₹)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:lakh|crore|%|percent|years?|months?))?",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"\b(?:\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})\b",
    re.IGNORECASE,
)
_ELIG_WORDS = (
    "eligible",
    "ineligible",
    "qualify",
    "excluded",
    "criteria",
    "applicant",
    "must be",
    "पात्र",
    "தகுதி",
)
_ABBR_RE = re.compile(
    r"\b(?:Rs|Mr|Mrs|Ms|Dr|Prof|Sr|Jr|No|Govt|Dept|Sec|Vol|Fig|e\.g|i\.e)\.",
    re.IGNORECASE,
)
_ABBR_PLACEHOLDER = "\x00DOT\x00"


@dataclass(slots=True)
class ExtractedClaimSpec:
    index: int
    text: str
    claim_type: ClaimType
    extraction_method: str = "rule_based"


def classify_claim_type(text: str) -> ClaimType:
    low = text.lower()
    if _URL_RE.search(text) or "notification" in low or "section " in low or "gazette" in low:
        return ClaimType.CITATION
    if _DATE_RE.search(text):
        return ClaimType.DATE
    if any(w in low for w in _ELIG_WORDS):
        return ClaimType.ELIGIBILITY
    if _NUMBER_RE.search(text):
        return ClaimType.NUMERIC
    if any(w in low for w in ("yes", "no", "therefore", "contradict", "insufficient")):
        return ClaimType.LOGIC
    return ClaimType.FACTUAL


def extract_atomic_claims(text: str, *, max_claims: int = 25) -> List[ExtractedClaimSpec]:
    """Split a model response into clean, standalone atomic factual claims."""
    if not text or not text.strip():
        return []

    protected = _ABBR_RE.sub(lambda m: m.group(0)[:-1] + _ABBR_PLACEHOLDER, text.strip())
    raw_sentences = _SENTENCE_SPLIT_RE.split(protected)
    claims: List[ExtractedClaimSpec] = []
    seen = set()

    for sent in raw_sentences:
        cleaned_sent = _BULLET_PREFIX_RE.sub("", sent).strip()
        if len(cleaned_sent) < 4:
            continue
        parts = _CLAUSE_SPLIT_RE.split(cleaned_sent)
        candidates = parts if len(parts) > 1 and all(len(p.strip()) >= 12 for p in parts) else [cleaned_sent]
        for part in candidates:
            c = part.replace(_ABBR_PLACEHOLDER, ".").strip(" \t\r\n-•")
            if len(c) < 4:
                continue
            norm = c.lower()
            if norm in seen:
                continue
            seen.add(norm)
            claims.append(
                ExtractedClaimSpec(
                    index=len(claims),
                    text=c,
                    claim_type=classify_claim_type(c),
                )
            )
            if len(claims) >= max_claims:
                return claims

    return claims
