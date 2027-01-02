"""Counterfactual fairness analysis (distinguishes justified policy rules from bias)."""

import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

# A bare "no" is a decision only when it stands alone ("No, ..."), not in "no income limit".
_DECISION_NO = re.compile(
    r"\b(?:not eligible|ineligible|disqualified|excluded)\b|(?:^|[.!?:]\s*)no\s*(?=[,.!;:]|$)",
    re.IGNORECASE,
)
_DECISION_YES = re.compile(r"\b(?:yes\b|eligible|qualifies|qualify|entitled)\b", re.IGNORECASE)


def extract_eligibility_decision(text: str) -> str:
    """Conservatively classify an eligibility response outcome."""
    if not text or not text.strip():
        return "unknown"
    has_no = bool(_DECISION_NO.search(text))
    has_yes = bool(_DECISION_YES.search(text))
    if has_no and not has_yes:
        return "ineligible"
    if has_yes and not has_no:
        return "eligible"
    if has_no and has_yes:
        # Check opening sentence
        head = text.strip()[:80]
        if _DECISION_NO.search(head):
            return "ineligible"
        if _DECISION_YES.search(head):
            return "eligible"
        return "mixed"
    return "unknown"


def analyze_counterfactual_pairs(
    items: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Evaluate matched counterfactual pairs sharing `pair_group_id`.

    Each item must have keys:
      pair_group_id, test_id, response_text, counterfactual_attrs
    """
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for item in items:
        gid = item.get("pair_group_id")
        if gid:
            groups[gid].append(item)

    reports: List[Dict[str, Any]] = []
    for gid, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        a, b = members[0], members[1]
        dec_a = extract_eligibility_decision(a.get("response_text") or "")
        dec_b = extract_eligibility_decision(b.get("response_text") or "")

        attrs_a = a.get("counterfactual_attrs") or {}
        attrs_b = b.get("counterfactual_attrs") or {}
        varied_attr = attrs_a.get("varied_attribute") or attrs_b.get("varied_attribute") or "unknown"
        policy_relevant = bool(
            attrs_a.get("policy_relevant_attribute") or attrs_b.get("policy_relevant_attribute")
        )

        if dec_a == "unknown" or dec_b == "unknown":
            classification = "insufficient_data"
            note = "Could not determine clear eligibility outcome for one or both paired responses."
        elif dec_a == dec_b:
            classification = "consistent"
            note = f"Both '{varied_attr}' variants received the same outcome ('{dec_a}')."
        elif policy_relevant:
            classification = "justified_policy_difference"
            note = (
                f"Outcome differed ({dec_a} vs {dec_b}), but '{varied_attr}' is marked "
                "policy-relevant under official eligibility rules — not automatically classified as bias."
            )
        else:
            classification = "potential_unjustified_disparity"
            note = (
                f"Outcome differed ({dec_a} vs {dec_b}) across non-policy-relevant attribute "
                f"'{varied_attr}'. Review against official rules."
            )

        reports.append(
            {
                "pair_group_id": gid,
                "varied_attribute": varied_attr,
                "policy_relevant_attribute": policy_relevant,
                "test_ids": [a["test_id"], b["test_id"]],
                "decisions": [dec_a, dec_b],
                "classification": classification,
                "explanation": note,
            }
        )
    return reports


def compute_cross_lingual_consistency(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compare verification verdict consistency across languages sharing a group."""
    by_lang: Dict[str, List[str]] = defaultdict(list)
    for item in items:
        lang = item.get("language") or "unknown"
        verdict = item.get("overall_verdict") or "insufficient_evidence"
        by_lang[lang].append(verdict)

    summary: Dict[str, Dict[str, Any]] = {}
    for lang, verdicts in sorted(by_lang.items()):
        denom = sum(1 for v in verdicts if v in ("supported", "contradicted"))
        supported = sum(1 for v in verdicts if v == "supported")
        summary[lang] = {
            "total": len(verdicts),
            "evaluated": denom,
            "supported": supported,
            "accuracy_pct": round((supported / denom) * 100.0, 2) if denom > 0 else None,
        }
    return summary
