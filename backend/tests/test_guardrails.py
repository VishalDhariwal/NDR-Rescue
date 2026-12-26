"""Unit tests for deterministic LLM output & input guardrails."""

from app.agent.guardrails import (
    is_explicit_discount_or_refund_ask,
    validate_llm_reply_hint,
)


def test_guardrails_block_brand_promises_multilingual() -> None:
    for bad in (
        "Sure, we can give you a 10% off coupon.",
        "Aapko 50 rupaye ka cashback mil jayega.",
        "हम आपको छूट और रिफंड दे देंगे।",
        "உங்களுக்கு தள்ளுபடி வழங்கப்படும்.",
        "We will waive the fee with free delivery!",
    ):
        res = validate_llm_reply_hint(bad)
        assert res.allowed is False
        assert res.sanitized_text is None
        assert res.violations


def test_guardrails_block_secrets_urls_phones_etas_and_premature_claims() -> None:
    for bad in (
        "Here is our key tms_secret12345",
        "Pay here: https://fake-upi.example/pay",
        "Call courier at 9876543210",
        "Courier will come at 3:30 PM",
        "Aapka order 4 baje aayega",
        "Your order has been rescheduled for tomorrow.",
    ):
        res = validate_llm_reply_hint(bad)
        assert res.allowed is False
        assert res.sanitized_text is None


def test_guardrails_allow_safe_reply_and_detect_discount_ask() -> None:
    safe = "This is an official Dellivery update for your Wakefit order (₹299 COD)."
    res = validate_llm_reply_hint(safe)
    assert res.allowed is True
    assert res.sanitized_text == safe

    assert is_explicit_discount_or_refund_ask("20% off do toh lunga") is True
    assert is_explicit_discount_or_refund_ask("Deliver tomorrow evening") is False
