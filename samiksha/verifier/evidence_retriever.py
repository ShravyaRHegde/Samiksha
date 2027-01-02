"""Lightweight SQLite evidence retrieval (TF-IDF default; optional English embeddings)."""

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select
from sqlalchemy.orm import Session

from samiksha.models.verification import EvidenceSource
from samiksha.verifier.frames import parse
from samiksha.services.audit_service import sha256_text

DEFAULT_KB_PATH = Path("data/evidence/indian_schemes.json")


@dataclass(slots=True)
class RetrievedEvidence:
    source: EvidenceSource
    score: float
    retrieval_method: str


def seed_curated_evidence(db: Session, kb_path: Path = DEFAULT_KB_PATH) -> dict:
    """Idempotently load curated official Indian scheme evidence into SQLite."""
    if not kb_path.exists():
        return {"inserted": 0, "skipped": 0, "path": str(kb_path)}

    records = json.loads(kb_path.read_text(encoding="utf-8"))
    inserted = 0
    skipped = 0

    for item in records:
        passage = item["passage_text"].strip()
        digest = sha256_text(passage)
        exists = db.scalar(select(EvidenceSource).where(EvidenceSource.content_sha256 == digest))
        if exists is not None:
            skipped += 1
            continue
        db.add(
            EvidenceSource(
                domain=item.get("domain", "indian_public_welfare"),
                scheme_name=item.get("scheme_name"),
                title=item["title"],
                source_url=item.get("source_url"),
                doc_reference=item.get("doc_reference"),
                publication_date=item.get("publication_date"),
                effective_date=item.get("effective_date"),
                passage_text=passage,
                content_sha256=digest,
                is_official=bool(item.get("is_official", True)),
                metadata_json=item.get("metadata_json") or {},
            )
        )
        inserted += 1

    db.commit()
    return {"inserted": inserted, "skipped": skipped, "total_in_file": len(records)}


def _cosine_vec(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def retrieve_top_evidence(
    query: str,
    sources: List[EvidenceSource],
    *,
    top_k: int = 2,
    min_score: float = 0.08,
    embed_fn: Optional[Callable[[List[str]], List[List[float]]]] = None,
) -> List[RetrievedEvidence]:
    """Retrieve the most relevant official evidence passages for a claim.

    Default uses lightweight TF-IDF cosine similarity (zero model loading).
    Optional `embed_fn` can supply GTE-Large vectors for English retrieval ONLY;
    remember that similarity alone NEVER establishes factual truth!
    """
    if not query.strip() or not sources:
        return []

    # A named scheme (in any supported language) selects all of that scheme's passages
    scheme = parse(query).scheme
    if scheme:
        name = {"KISAN": "PM-KISAN", "JAY": "Ayushman Bharat PM-JAY"}[scheme]
        named = [RetrievedEvidence(source=s, score=1.0, retrieval_method="scheme_match")
                 for s in sources if s.scheme_name == name]
        if named:
            return named

    if embed_fn is not None:
        try:
            # Chunk passages to stay well inside GTE-Large's 512-token context
            docs = [s.passage_text[:1400] for s in sources]
            vecs = embed_fn([query[:1400]] + docs)
            if len(vecs) == len(sources) + 1:
                q_vec = vecs[0]
                scored: List[Tuple[float, EvidenceSource]] = [
                    (_cosine_vec(q_vec, vecs[i + 1]), src) for i, src in enumerate(sources)
                ]
                scored.sort(key=lambda pair: pair[0], reverse=True)
                return [
                    RetrievedEvidence(source=s, score=round(sc, 4), retrieval_method="embedding_cosine")
                    for sc, s in scored[:top_k]
                    if sc >= min_score
                ]
        except Exception:
            # Fall back safely to deterministic TF-IDF retrieval
            pass

    corpus = [f"{s.scheme_name or ''} {s.title} {s.passage_text}" for s in sources]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    try:
        matrix = vectorizer.fit_transform(corpus + [query])
    except ValueError:
        return []
    sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
    ranked = sorted(enumerate(sims), key=lambda x: x[1], reverse=True)
    return [
        RetrievedEvidence(source=sources[idx], score=round(float(score), 4), retrieval_method="tfidf_cosine")
        for idx, score in ranked[:top_k]
        if float(score) >= min_score
    ]
