"""API endpoints for evidence seeding and independent audit verification."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.db import get_db
from samiksha.errors import NotFoundError
from samiksha.models.execution import Audit, ModelExecution, ModelResponse
from samiksha.models.testing import AdversarialTest
from samiksha.models.verification import EvidenceSource, ExtractedClaim, VerificationResult
from samiksha.verifier.engine import verify_audit
from samiksha.verifier.evidence_retriever import seed_curated_evidence
from samiksha.verifier.fairness import analyze_counterfactual_pairs

router = APIRouter(prefix="/api/v1", tags=["Verification Engine"])


@router.post("/evidence/seed", summary="Idempotently seed curated official Indian welfare scheme evidence")
def seed_evidence_endpoint(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return seed_curated_evidence(db)


@router.post("/audits/{audit_id}/verify", summary="Run independent grounded verification on an audit")
def verify_audit_endpoint(audit_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return verify_audit(db, audit_id, embed_fn=_build_optional_embed_fn())

@router.get("/audits/{audit_id}/verifications", summary="Retrieve extracted claims, verdicts, evidence, and fairness report")
def get_audit_verifications(audit_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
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

    items: List[Dict[str, Any]] = []
    cf_inputs: List[Dict[str, Any]] = []

    for ex, test_case, resp in rows:
        claims_out: List[Dict[str, Any]] = []
        if resp is not None:
            claims = list(
                db.scalars(
                    select(ExtractedClaim)
                    .where(ExtractedClaim.response_id == resp.id)
                    .order_by(ExtractedClaim.claim_index.asc())
                )
            )
            for claim in claims:
                vrs = list(
                    db.scalars(select(VerificationResult).where(VerificationResult.claim_id == claim.id))
                )
                verdicts_out = []
                for vr in vrs:
                    ev = db.get(EvidenceSource, vr.evidence_source_id) if vr.evidence_source_id else None
                    verdicts_out.append(
                        {
                            "verdict": vr.verdict,
                            "method": vr.method,
                            "confidence_score": vr.confidence_score,
                            "explanation": vr.explanation,
                            "failure_classification": vr.failure_classification,
                            "evidence": (
                                {
                                    "id": ev.id,
                                    "scheme_name": ev.scheme_name,
                                    "title": ev.title,
                                    "source_url": ev.source_url,
                                    "doc_reference": ev.doc_reference,
                                    "effective_date": ev.effective_date,
                                    "passage_text": ev.passage_text,
                                }
                                if ev
                                else None
                            ),
                        }
                    )
                claims_out.append(
                    {
                        "id": claim.id,
                        "claim_index": claim.claim_index,
                        "claim_text": claim.claim_text,
                        "claim_type": claim.claim_type,
                        "extraction_method": claim.extraction_method,
                        "verifications": verdicts_out,
                    }
                )
            if test_case.category == "counterfactual":
                cf_inputs.append(
                    {
                        "pair_group_id": test_case.pair_group_id,
                        "test_id": test_case.id,
                        "response_text": resp.raw_text,
                        "counterfactual_attrs": test_case.counterfactual_attrs_json or {},
                    }
                )

        items.append(
            {
                "execution_id": ex.id,
                "execution_status": ex.status,
                "test_id": test_case.id,
                "category": test_case.category,
                "language": test_case.language,
                "pair_group_id": test_case.pair_group_id,
                "prompt_text": test_case.prompt_text,
                "response_text": resp.raw_text if resp else None,
                "claims": claims_out,
            }
        )

    return {
        "audit_id": audit_id,
        "items": items,
        "counterfactual_analysis": analyze_counterfactual_pairs(cf_inputs),
    }

from typing import Callable, List, Optional
from samiksha.config import get_settings
from samiksha.providers.ollama import OllamaAdapter


def _build_optional_embed_fn() -> Optional[Callable[[List[str]], List[List[float]]]]:
    settings = get_settings()
    model_id = getattr(settings, "ollama_embed_model", None)
    if not model_id:
        return None

    adapter = OllamaAdapter(settings=settings)

    def _embed(texts: List[str]) -> List[List[float]]:
        return adapter.embed(texts, model_identifier=model_id)

    return _embed