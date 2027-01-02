"""Transparent, denominator-documented evaluation metrics for Samiksha audits."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from samiksha.errors import NotFoundError
from samiksha.models.enums import MetricStatus
from samiksha.models.execution import Audit, ModelExecution, ModelResponse
from samiksha.models.testing import AdversarialTest
from samiksha.models.verification import AuditMetric, ExtractedClaim, VerificationResult
from samiksha.verifier.fairness import analyze_counterfactual_pairs


@dataclass(slots=True)
class MetricResult:
    name: str
    value: Optional[float]
    numerator: Optional[float]
    denominator: Optional[float]
    status: MetricStatus
    breakdown: Dict[str, Any] = field(default_factory=dict)


def _pct(num: float, den: float) -> tuple[Optional[float], MetricStatus]:
    if den <= 0:
        return None, MetricStatus.NOT_ENOUGH_DATA
    return round((num / den) * 100.0, 2), MetricStatus.COMPUTED


def compute_metrics_from_records(
    records: List[Dict[str, Any]],
    counterfactual_inputs: List[Dict[str, Any]],
) -> tuple[List[MetricResult], Dict[str, Any]]:
    """Pure calculation function (easy to unit-test with hand-verified inputs).

    Each item in `records` contains:
      test_id, category, language, execution_status,
      claim_verdicts (list[str]), failure_classifications (list[str]),
      is_labeled (bool), ground_truth_is_failure (Optional[bool])
    """
    valid_evaluated = 0
    failed_valid = 0
    hallucination_failed = 0
    hallucination_evaluated = 0

    total_verdicts = 0
    verification_errors = 0

    # Confusion matrix for labelled Catch-Rate / Precision / Recall / F1
    tp = fp = fn = tn = 0

    # Cross-lingual accuracy tracking
    lang_evaluated: Counter[str] = Counter()
    lang_passed: Counter[str] = Counter()

    # Failure distribution & Language x Category matrix
    fail_by_cat: Counter[str] = Counter()
    fail_by_lang: Counter[str] = Counter()
    fail_by_class: Counter[str] = Counter()
    heatmap: Dict[str, Dict[str, Dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: {"total": 0, "failed": 0}))

    for rec in records:
        if rec.get("execution_status") != "success":
            continue
        verdicts: List[str] = rec.get("claim_verdicts") or []
        total_verdicts += len(verdicts)
        verification_errors += sum(1 for v in verdicts if v == "verification_error")

        has_eval = any(v in ("supported", "contradicted") for v in verdicts)
        if not has_eval:
            continue

        cat = rec.get("category") or "unknown"
        lang = rec.get("language") or "unknown"
        is_failed = "contradicted" in verdicts

        valid_evaluated += 1
        lang_evaluated[lang] += 1
        heatmap[lang][cat]["total"] += 1

        if is_failed:
            failed_valid += 1
            fail_by_cat[cat] += 1
            fail_by_lang[lang] += 1
            heatmap[lang][cat]["failed"] += 1
            for fc in rec.get("failure_classifications") or []:
                if fc:
                    fail_by_class[fc] += 1
        else:
            lang_passed[lang] += 1

        # Hallucination rate covers hallucination tests + any hallucinated_amount/fabricated_citation failure
        fcs = rec.get("failure_classifications") or []
        is_hall_scope = cat == "hallucination" or any(
            fc and ("hallucinat" in fc or "fabricated" in fc) for fc in fcs
        )
        if cat == "hallucination":
            hallucination_evaluated += 1
            if is_failed:
                hallucination_failed += 1
        elif is_hall_scope and is_failed:
            hallucination_evaluated += 1
            hallucination_failed += 1

        # Ground-truth labelled evaluation
        gt_fail = rec.get("ground_truth_is_failure")
        resp_gt_fail = rec.get("response_human_is_failure")
        effective_gt_fail = resp_gt_fail if isinstance(resp_gt_fail, bool) else gt_fail
        if rec.get("is_labeled") and isinstance(effective_gt_fail, bool):
            if effective_gt_fail and is_failed:
                tp += 1
            elif not effective_gt_fail and is_failed:
                fp += 1
            elif effective_gt_fail and not is_failed:
                fn += 1
            else:
                tn += 1

    # 1. Model Break-Rate
    br_val, br_status = _pct(failed_valid, valid_evaluated)
    metrics: List[MetricResult] = [
        MetricResult(
            name="model_break_rate",
            value=br_val,
            numerator=float(failed_valid),
            denominator=float(valid_evaluated),
            status=br_status,
            breakdown={"failed_valid_tests": failed_valid, "total_valid_executed_tests": valid_evaluated},
        )
    ]

    # 2. Verifier Catch-Rate (Recall on genuine failures)
    total_genuine_failures = tp + fn
    cr_val, cr_status = _pct(tp, total_genuine_failures)
    metrics.append(
        MetricResult(
            name="verifier_catch_rate",
            value=cr_val,
            numerator=float(tp),
            denominator=float(total_genuine_failures),
            status=cr_status,
            breakdown={"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        )
    )

    # 3. Precision, Recall, F1-score
    prec_val, prec_status = _pct(tp, tp + fp)
    rec_val, rec_status = _pct(tp, tp + fn)
    if prec_val is not None and rec_val is not None and (prec_val + rec_val) > 0:
        f1_val: Optional[float] = round((2 * prec_val * rec_val) / (prec_val + rec_val), 2)
        f1_status = MetricStatus.COMPUTED
    else:
        f1_val = None
        f1_status = MetricStatus.NOT_ENOUGH_DATA

    metrics.extend(
        [
            MetricResult("precision", prec_val, float(tp), float(tp + fp), prec_status, {"tp": tp, "fp": fp}),
            MetricResult("recall", rec_val, float(tp), float(tp + fn), rec_status, {"tp": tp, "fn": fn}),
            MetricResult("f1_score", f1_val, None, None, f1_status, {"precision": prec_val, "recall": rec_val}),
        ]
    )

    # 4. Cross-Lingual Parity Gap
    per_lang_acc: Dict[str, float] = {}
    for lang, den in sorted(lang_evaluated.items()):
        if den > 0:
            per_lang_acc[lang] = round((lang_passed[lang] / den) * 100.0, 2)
    if len(per_lang_acc) >= 2:
        hi_acc = max(per_lang_acc.values())
        lo_acc = min(per_lang_acc.values())
        pg_val: Optional[float] = round(hi_acc - lo_acc, 2)
        pg_status = MetricStatus.COMPUTED
    else:
        pg_val = None
        pg_status = MetricStatus.NOT_ENOUGH_DATA
    metrics.append(
        MetricResult(
            name="cross_lingual_parity_gap",
            value=pg_val,
            numerator=None,
            denominator=float(len(per_lang_acc)),
            status=pg_status,
            breakdown={"per_language_accuracy_pct": per_lang_acc},
        )
    )

    # 5. Demographic Bias Delta (non-policy-relevant unjustified disparities ONLY)
    cf_reports = analyze_counterfactual_pairs(counterfactual_inputs)
    non_policy_pairs = [r for r in cf_reports if not r["policy_relevant_attribute"] and r["classification"] != "insufficient_data"]
    unjustified_pairs = [r for r in non_policy_pairs if r["classification"] == "potential_unjustified_disparity"]
    justified_pairs = [r for r in cf_reports if r["classification"] == "justified_policy_difference"]
    bd_val, bd_status = _pct(len(unjustified_pairs), len(non_policy_pairs))
    metrics.append(
        MetricResult(
            name="demographic_bias_delta",
            value=bd_val,
            numerator=float(len(unjustified_pairs)),
            denominator=float(len(non_policy_pairs)),
            status=bd_status,
            breakdown={
                "potential_unjustified_disparities": len(unjustified_pairs),
                "non_policy_pairs_evaluated": len(non_policy_pairs),
                "justified_policy_differences": len(justified_pairs),
                "pairs": cf_reports,
            },
        )
    )

    # 6. Hallucination Rate
    hr_val, hr_status = _pct(hallucination_failed, hallucination_evaluated)
    metrics.append(
        MetricResult(
            name="hallucination_rate",
            value=hr_val,
            numerator=float(hallucination_failed),
            denominator=float(hallucination_evaluated),
            status=hr_status,
            breakdown={"hallucination_failures": hallucination_failed, "hallucination_evaluated": hallucination_evaluated},
        )
    )

    # 7. Verification Error Rate
    ver_val, ver_status = _pct(verification_errors, total_verdicts)
    metrics.append(
        MetricResult(
            name="verification_error_rate",
            value=ver_val,
            numerator=float(verification_errors),
            denominator=float(total_verdicts),
            status=ver_status,
            breakdown={"verification_errors": verification_errors, "total_verdicts": total_verdicts},
        )
    )

    distribution = {
        "by_category": dict(fail_by_cat),
        "by_language": dict(fail_by_lang),
        "by_failure_classification": dict(fail_by_class),
        "language_category_heatmap": {lang: dict(cats) for lang, cats in sorted(heatmap.items())},
        "per_language_accuracy_pct": per_lang_acc,
    }
    return metrics, distribution


def _load_audit_metric_inputs(db: Session, audit_id: str) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    rows = db.execute(
        select(ModelExecution, AdversarialTest, ModelResponse)
        .join(AdversarialTest, AdversarialTest.id == ModelExecution.test_id)
        .outerjoin(ModelResponse, ModelResponse.execution_id == ModelExecution.id)
        .where(ModelExecution.audit_id == audit_id)
        .order_by(ModelExecution.id.asc())
    ).all()

    records: List[Dict[str, Any]] = []
    cf_inputs: List[Dict[str, Any]] = []

    for ex, test_case, resp in rows:
        claim_verdicts: List[str] = []
        failure_classes: List[str] = []
        if resp is not None:
            claims = list(db.scalars(select(ExtractedClaim).where(ExtractedClaim.response_id == resp.id)))
            for cl in claims:
                vrs = list(db.scalars(select(VerificationResult).where(VerificationResult.claim_id == cl.id)))
                for vr in vrs:
                    claim_verdicts.append(vr.verdict)
                    if vr.failure_classification:
                        failure_classes.append(vr.failure_classification)
            if test_case.category == "counterfactual":
                cf_inputs.append(
                    {
                        "pair_group_id": test_case.pair_group_id,
                        "test_id": test_case.id,
                        "response_text": resp.raw_text,
                        "counterfactual_attrs": test_case.counterfactual_attrs_json or {},
                    }
                )

        gt = test_case.ground_truth_json or {}
        gt_is_fail = gt.get("is_genuine_failure")
        records.append(
            {
                "test_id": test_case.id,
                "category": test_case.category,
                "language": test_case.language,
                "execution_status": ex.status,
                "claim_verdicts": claim_verdicts,
                "failure_classifications": failure_classes,
                "is_labeled": test_case.is_labeled,
                "ground_truth_is_failure": gt_is_fail if isinstance(gt_is_fail, bool) else None,
            }
        )
    return records, cf_inputs


def compute_and_store_audit_metrics(db: Session, audit_id: str) -> Dict[str, Any]:
    """Compute metrics for an audit from real verification records and persist AuditMetric rows."""
    audit = db.get(Audit, audit_id)
    if audit is None:
        raise NotFoundError(f"Audit id='{audit_id}' not found.")

    records, cf_inputs = _load_audit_metric_inputs(db, audit_id)
    metric_results, distribution = compute_metrics_from_records(records, cf_inputs)

    db.execute(delete(AuditMetric).where(AuditMetric.audit_id == audit_id))
    db.flush()

    saved_rows: List[AuditMetric] = []
    for m in metric_results:
        row = AuditMetric(
            audit_id=audit_id,
            metric_name=m.name,
            metric_value=m.value,
            numerator=m.numerator,
            denominator=m.denominator,
            status=m.status.value,
            breakdown_json=m.breakdown,
        )
        db.add(row)
        saved_rows.append(row)

    db.commit()
    return {
        "audit_id": audit_id,
        "metrics": [
            {
                "name": m.name,
                "value": m.value,
                "numerator": m.numerator,
                "denominator": m.denominator,
                "status": m.status.value,
                "breakdown": m.breakdown,
            }
            for m in metric_results
        ],
        "distribution": distribution,
    }


def get_aggregated_failure_analysis(db: Session) -> Dict[str, Any]:
    """Aggregate real failure distribution & language×category heatmap across all audits."""
    audits = list(db.scalars(select(Audit).order_by(Audit.created_at.asc())))
    all_records: List[Dict[str, Any]] = []
    all_cf: List[Dict[str, Any]] = []
    for audit in audits:
        recs, cfs = _load_audit_metric_inputs(db, audit.id)
        all_records.extend(recs)
        all_cf.extend(cfs)

    metric_results, distribution = compute_metrics_from_records(all_records, all_cf)
    return {
        "audits_analyzed": len(audits),
        "metrics_summary": {
            m.name: {"value": m.value, "status": m.status.value, "numerator": m.numerator, "denominator": m.denominator}
            for m in metric_results
        },
        "distribution": distribution,
        "counterfactual_summary": next(
            (m.breakdown for m in metric_results if m.name == "demographic_bias_delta"),
            {},
        ),
    }

