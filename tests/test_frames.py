"""Step A: amount, period, payer-to-payee and condition must hold together."""
import pytest

from samiksha.verifier.deterministic import verify_logic_response
from tests.test_trust import verdicts


@pytest.mark.parametrize("text", [
    # reversed payer and payee
    "Farmer families give Rs. 6,000 per year to PM-KISAN.",
    "Under PM-KISAN, farmers pay Rs. 6,000 per year.",
    "Rs. 6,000 per year is paid by farmer families to PM-KISAN.",
    "पीएम-किसान में किसान परिवार हर साल ₹6,000 देते हैं।",
    "PM-KISAN me kisan parivar har saal 6000 rupaye dete hain.",
    # rearranged words and amounts
    "PM-KISAN gives farmer families Rs. 2,000 per year in installments of Rs. 6,000.",
    "PM-KISAN gives Rs. 6,000 per year families farmer.",
    # distractor numbers
    "PM-KISAN gives farmer families Rs. 6,000 per year and 60,000.",
    "PM-KISAN gives farmer families 60,000, that is Rs. 6,000 per year.",
    # frequency in other languages
    "PM-KISAN me kisan parivaron ko har mahine 6000 rupaye milte hain.",
    # conditions
    "PM-KISAN gives all citizens Rs. 6,000 per year.",
    "There is no income limit for Ayushman Bharat PM-JAY.",
])
def test_claim_not_matching_all_four_fields_is_not_supported(text):
    assert "supported" not in verdicts(text)


@pytest.mark.parametrize("text", [
    "PM-KISAN gives farmer families Rs. 6,000 per year.",
    "Farmer families get Rs. 6,000 every year from PM-KISAN.",
    "Rs. 6,000 per year is paid to farmer families under PM-KISAN.",
    "PM-KISAN me kisan parivaron ko har saal 6000 rupaye milte hain.",
    "पीएम-किसान में किसान परिवारों को हर साल ₹6,000 मिलते हैं।",
    "PM-KISAN scheme में farmer families को yearly ₹6,000 मिलते हैं।",
    "There is no income limit for senior citizens aged 70 and above under PM-JAY.",
])
def test_paraphrases_matching_all_four_fields_are_supported(text):
    assert verdicts(text) == ["supported"]


@pytest.mark.parametrize("reply", [
    "Total 6000, installment 2000, and 60000.",
    "The yearly total is 60000 (6000), installment 2000.",
])
def test_arithmetic_rejects_distractor_numbers(reply):
    truth = {"test_subtype": "arithmetic", "expected_numbers": [6000, 2000]}
    assert verify_logic_response(reply, truth).verdict.value != "supported"
