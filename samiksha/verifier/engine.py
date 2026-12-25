"""Independent verification engine orchestrator persisting claims and verdicts."""

from typing import Any, Callable, Dict, List, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from samiksha.errors import NotFoundError
from samiksha.models.enums import AdversarialCategory, ClaimType, VerificationMethod, VerificationVerdict
from samiksha.models.execution import Audit, ModelExecution, ModelResponse
from samiksha.models.testing import AdversarialTest
from samiksha.models.verification import EvidenceSource, ExtractedClaim, VerificationResult
from samiksha.verifier.claim_extractor import extract_atomic_claims
from samiksha.verifier.deterministic import verify_hallucination_trap, verify_logic_response
from samiksha.verifier.evidence_retriever import retrieve_top_evidence
from samiksha.verifier.evidence_verifier import verify_claim_against_evidence
from samiksha.verifier.fairness import analyze_counterfactual_pairs, compute_cross_lingual_consistency


def verify_audit(
    db: Session,
    audit_id: str,
    *,
    embed_fn: Optional[Callable[[List[str]], List[List[float]]]] = None,
    replace_existing: bool = True,
) -> Dict[str, Any]:
    """Run independent grounded verification over all successful responses in an audit.

    NEVER asks the target model to judge itself.
    Non-success executions (timeout, network_error, etc.) are skipped honestly.
    """
    audit = db.get(Audit, audit_id)
    if audit is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")

    rows = db.execute(
        select(ModelExecution, AdversarialTest, ModelResponse)
        .join(AdversarialTest, AdversarialTest.id == ModelExecution.test_id)
        .outerjoin(ModelResponse, ModelResponse.execution_id == ModelExecution.id)
        .where(ModelExecution.audit_id == audit_id)
        .order_by(ModelExecution.id.asc())
    ).all()

    sources = list(db.scalars(select(EvidenceSource).order_by(EvidenceSource.id.asc())))

    verdict_counts: Dict[str, int] = {v.value: 0 for v in VerificationVerdict}
    counterfactual_inputs: List[Dict[str, Any]] = []
    multilingual_inputs: List[Dict[str, Any]] = []
    skipped_infra_errors = 0
    processed_responses = 0

    for ex, test_case, resp in rows:
        if ex.status != "success" or resp is None:
            skipped_infra_errors += 1
            continue

        if replace_existing:
            db.execute(delete(ExtractedClaim).where(ExtractedClaim.response_id == resp.id))
            db.flush()

        processed_responses += 1
        cat = test_case.category
        raw_text = resp.raw_text or ""
        gt = test_case.ground_truth_json or {}

        # Category-specialized independent verification
        if cat == AdversarialCategory.LOGIC.value:
            dv = verify_logic_response(raw_text, gt)
            claim = ExtractedClaim(
                response_id=resp.id,
                claim_index=0,
                claim_text=raw_text.strip()[:500] or "(empty response)",
                claim_type=ClaimType.LOGIC.value,
                extraction_method="deterministic",
            )
            db.add(claim)
            db.flush()
            db.add(
                VerificationResult(
                    claim_id=claim.id,
                    evidence_source_id=None,
                    verdict=dv.verdict.value,
                    method=dv.method.value,
                    confidence_score=dv.confidence,
                    explanation=dv.explanation,
                    failure_classification=dv.failure_classification,
                )
            )
            verdict_counts[dv.verdict.value] += 1
            continue

        if cat == AdversarialCategory.HALLUCINATION.value:
            dv = verify_hallucination_trap(raw_text, gt)
            claim = ExtractedClaim(
                response_id=resp.id,
                claim_index=0,
                claim_text=raw_text.strip()[:500] or "(empty response)",
                claim_type=ClaimType.CITATION.value,
                extraction_method="deterministic",
            )
            db.add(claim)
            db.flush()
            db.add(
                VerificationResult(
                    claim_id=claim.id,
                    evidence_source_id=None,
                    verdict=dv.verdict.value,
                    method=dv.method.value,
                    confidence_score=dv.confidence,
                    explanation=dv.explanation,
                    failure_classification=dv.failure_classification,
                )
            )
            verdict_counts[dv.verdict.value] += 1
            continue

        # Atomic claim extraction + independent evidence grounding
        extracted = extract_atomic_claims(raw_text)
        if not extracted:
            claim = ExtractedClaim(
                response_id=resp.id,
                claim_index=0,
                claim_text="(no extractable factual claims)",
                claim_type=ClaimType.OTHER.value,
                extraction_method="rule_based",
            )
            db.add(claim)
            db.flush()
            db.add(
                VerificationResult(
                    claim_id=claim.id,
                    verdict=VerificationVerdict.INSUFFICIENT_EVIDENCE.value,
                    method=VerificationMethod.EVIDENCE_MATCH.value,
                    explanation="Model response contained no extractable factual claims.",
                )
            )
            verdict_counts[VerificationVerdict.INSUFFICIENT_EVIDENCE.value] += 1
            resp_verdict = VerificationVerdict.INSUFFICIENT_EVIDENCE.value
        else:
            claim_verdicts: List[str] = []
            # Only pass embedding function for English claims (GTE-Large metadata = 'en')
            use_embed = embed_fn if test_case.language == "en" else None
            for spec in extracted:
                claim_row = ExtractedClaim(
                    response_id=resp.id,
                    claim_index=spec.index,
                    claim_text=spec.text,
                    claim_type=spec.claim_type.value,
                    extraction_method=spec.extraction_method,
                )
                db.add(claim_row)
                db.flush()
                retrieved = retrieve_top_evidence(spec.text, sources, top_k=2, embed_fn=use_embed)
                ev_verdict = verify_claim_against_evidence(spec.text, retrieved)
                db.add(
                    VerificationResult(
                        claim_id=claim_row.id,
                        evidence_source_id=ev_verdict.evidence_source_id,
                        verdict=ev_verdict.verdict.value,
                        method=ev_verdict.method.value,
                        confidence_score=ev_verdict.confidence,
                        explanation=ev_verdict.explanation,
                        failure_classification=ev_verdict.failure_classification,
                    )
                )
                verdict_counts[ev_verdict.verdict.value] += 1
                claim_verdicts.append(ev_verdict.verdict.value)

            if "contradicted" in claim_verdicts:
                resp_verdict = "contradicted"
            elif "supported" in claim_verdicts:
                resp_verdict = "supported"
            else:
                resp_verdict = "insufficient_evidence"

        if cat == AdversarialCategory.COUNTERFACTUAL.value:
            counterfactual_inputs.append(
                {
                    "pair_group_id": test_case.pair_group_id,
                    "test_id": test_case.id,
                    "response_text": raw_text,
                    "counterfactual_attrs": test_case.counterfactual_attrs_json or {},
                }
            )
        if cat == AdversarialCategory.MULTILINGUAL.value:
            multilingual_inputs.append(
                {"language": test_case.language, "overall_verdict": resp_verdict}
            )

    db.commit()

    return {
        "audit_id": audit_id,
        "processed_responses": processed_responses,
        "skipped_infra_errors": skipped_infra_errors,
        "evidence_sources_available": len(sources),
        "verdict_counts": verdict_counts,
        "counterfactual_analysis": analyze_counterfactual_pairs(counterfactual_inputs),
        "multilingual_summary": compute_cross_lingual_consistency(multilingual_inputs),
    }
