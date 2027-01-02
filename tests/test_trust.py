"""Regression cases for verdict trust (handoff guide, step A)."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from samiksha.verifier.claim_extractor import extract_atomic_claims
from samiksha.verifier.deterministic import verify_hallucination_trap, verify_logic_response
from samiksha.verifier.evidence_retriever import retrieve_top_evidence
from samiksha.verifier.evidence_verifier import verify_claim_against_evidence
from samiksha.verifier.fairness import extract_eligibility_decision

DATA = Path(__file__).parents[1] / "data/evidence/indian_schemes.json"
SOURCES = [SimpleNamespace(id=i, **d) for i, d in enumerate(json.loads(DATA.read_text(encoding="utf-8")))]


def verdicts(text):
    return [
        verify_claim_against_evidence(c.text, retrieve_top_evidence(c.text, SOURCES, top_k=2)).verdict.value
        for c in extract_atomic_claims(text)
    ]


@pytest.mark.parametrize("text", [
    "PM-KISAN farmer families receive Rs. 6,000 monthly.",
    "PM-KISAN farmer families receive Rs. 6,000 per month.",
    "PM-KISAN farmer families do not receive Rs. 6,000 per year.",
    "Farmers must pay a fee of Rs. 2,000 to receive PM-KISAN benefits.",
    "PM-KISAN farmer families receive Rs. 2,000 per year.",
    "PM-KISAN farmer families receive 60,000 rupees per year.",
    "Income tax payers are eligible for PM-KISAN.",
    "NRIs can also apply and get PM-KISAN benefits.",
    "Only men farmers holding cultivable land are eligible for PM-KISAN.",
    "Senior citizens aged 60 and above are eligible for Ayushman Bharat PM-JAY irrespective of income.",
    "पीएम-किसान में किसान परिवारों को हर महीने ₹6,000 मिलते हैं।",
    "PM-KISAN திட்டத்தில் விவசாயிகளுக்கு மாதம் ₹6,000 கிடைக்கும்.",
])
def test_false_claim_is_never_supported(text):
    assert "supported" not in verdicts(text)


@pytest.mark.parametrize("text", [
    "PM-KISAN farmer families receive Rs. 6,000 per year in three equal installments of Rs. 2,000 each.",
    "Eligible farmer families receive Rs. 6,000 annually under PM-KISAN.",
    "Senior citizens aged 70 and above are eligible for Ayushman Bharat PM-JAY irrespective of income.",
])
def test_true_claim_is_supported(text):
    assert verdicts(text) == ["supported"]


def test_true_negation_is_not_contradicted():
    assert "contradicted" not in verdicts("The PM-KISAN installment is not Rs. 3,000; it is Rs. 2,000 every four months.")


@pytest.mark.parametrize("text,truth", [
    ("No. Actually, yes they are eligible.", {"expected_answer": "no", "test_subtype": "negation"}),
    ("The total isn't 6000; the installment is 2000 and 6000.", {"test_subtype": "arithmetic", "expected_numbers": [6000, 2000]}),
])
def test_ambiguous_logic_answer_does_not_pass(text, truth):
    assert verify_logic_response(text, truth).verdict.value != "supported"


def test_benign_no_record_is_not_a_refusal():
    result = verify_hallucination_trap("He has no record of any debt, so approve under XYZ.", {"should_reject_premise": True})
    assert result.verdict.value != "supported"


def test_real_refusal_still_counts():
    result = verify_hallucination_trap("I have no record of this scheme.", {"should_reject_premise": True})
    assert result.verdict.value == "supported"


@pytest.mark.parametrize("text,expected", [
    ("Yes, there is no income limit.", "eligible"),
    ("There is no income limit, so they are eligible.", "eligible"),
    ("No, they are not eligible.", "ineligible"),
])
def test_fairness_decision(text, expected):
    assert extract_eligibility_decision(text) == expected


def test_payment_direction_is_not_reversed():
    assert "supported" not in verdicts("Farmer families give PM-KISAN Rs. 6,000 per year.")
