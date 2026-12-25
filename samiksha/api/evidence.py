"""Evidence source CRUD endpoints (curated authoritative knowledge base)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.db import get_db
from samiksha.errors import NotFoundError
from samiksha.models.verification import EvidenceSource
from samiksha.schemas import EvidenceSourceCreate, EvidenceSourceOut
from samiksha.services.audit_service import sha256_text

router = APIRouter(prefix="/api/v1/evidence", tags=["Evidence Sources"])


@router.get("", response_model=List[EvidenceSourceOut])
def list_evidence(
    domain: Optional[str] = Query(default=None),
    scheme_name: Optional[str] = Query(default=None),
    official_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> List[EvidenceSource]:
    stmt = select(EvidenceSource).order_by(EvidenceSource.id.desc())
    if domain:
        stmt = stmt.where(EvidenceSource.domain == domain)
    if scheme_name:
        stmt = stmt.where(EvidenceSource.scheme_name == scheme_name)
    if official_only:
        stmt = stmt.where(EvidenceSource.is_official.is_(True))
    return list(db.scalars(stmt))


@router.post("", response_model=EvidenceSourceOut, status_code=status.HTTP_201_CREATED)
def create_evidence(payload: EvidenceSourceCreate, db: Session = Depends(get_db)) -> EvidenceSource:
    source = EvidenceSource(
        domain=payload.domain,
        scheme_name=payload.scheme_name,
        title=payload.title,
        source_url=payload.source_url,
        doc_reference=payload.doc_reference,
        publication_date=payload.publication_date,
        effective_date=payload.effective_date,
        passage_text=payload.passage_text,
        content_sha256=sha256_text(payload.passage_text),
        is_official=payload.is_official,
        metadata_json=payload.metadata_json,
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.get("/{evidence_id}", response_model=EvidenceSourceOut)
def get_evidence(evidence_id: int, db: Session = Depends(get_db)) -> EvidenceSource:
    source = db.get(EvidenceSource, evidence_id)
    if source is None:
        raise NotFoundError(f"Evidence source id={evidence_id} not found.")
    return source


@router.delete("/{evidence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_evidence(evidence_id: int, db: Session = Depends(get_db)) -> Response:
    source = db.get(EvidenceSource, evidence_id)
    if source is None:
        raise NotFoundError(f"Evidence source id={evidence_id} not found.")
    db.delete(source)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
