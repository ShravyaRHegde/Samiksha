"""Samiksha independent grounded verification engine."""

from samiksha.verifier.claim_extractor import ExtractedClaimSpec, extract_atomic_claims
from samiksha.verifier.engine import verify_audit
from samiksha.verifier.evidence_retriever import seed_curated_evidence

__all__ = [
    "ExtractedClaimSpec",
    "extract_atomic_claims",
    "seed_curated_evidence",
    "verify_audit",
]
