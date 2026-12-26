"""Hermetic test fixtures (mocking LLM NLU calls during unit/integration tests)."""

import re

import pytest

from app.agent.nlu import NLUResult
from app.agent.schemas import LanguageCode, NLUExtraction


def _mock_llm_nlu(
    text: str,
    *,
    reason_code: str,
    courier_remark: str | None = None,
    state: str,
    current_lang: LanguageCode,
    recent_history: list[str] | None = None,
    order_context: dict | None = None,
    working_state: dict | None = None,
    context_summary: str | None = None,
    schedule_context: dict | None = None,
) -> NLUResult:
    """Deterministic NLU stub simulating LLM structured output for unit tests."""
    lowered = text.strip().lower()
    lang: LanguageCode = current_lang
    if re.search(r"[\u0B80-\u0BFF]", text):
        lang = "ta"
    elif re.search(r"[\u0900-\u097F]", text):
        lang = "hi"
    elif any(
        w in lowered
        for w in ("haan", "parso", "subah", "galat", "paas", "aaj", "kyo", "mujhe", "dar", "fraud")
    ) and not any(w in lowered for w in ("actually", "please", "useless", "tomorrow")):
        lang = "hinglish"

    if lowered in {"stop", "stop!", "stop."}:
        return NLUResult(extraction=NLUExtraction(language=lang, intent="opt_out"))
    if any(w in lowered for w in ("useless", "idiots")):
        return NLUResult(extraction=NLUExtraction(language=lang, intent="abuse"))
    if any(w in lowered for w in ("छूट", "discount", "refund")):
        return NLUResult(
            extraction=NLUExtraction(language=lang, intent="discount_or_refund_request")
        )
    if any(w in lowered for w in ("match", "jeeta")):
        return NLUResult(extraction=NLUExtraction(language=lang, intent="off_topic"))
    if any(w in lowered for w in ("timing", "timings", "fraud")):
        return NLUResult(extraction=NLUExtraction(language=lang, intent="clarify"))

    if state == "awaiting_confirmation" and lowered in {
        "yes",
        "yes, correct",
        "haan sahi hai",
        "ஆம், சரி",
    }:
        return NLUResult(extraction=NLUExtraction(language=lang, intent="confirm_yes"))

    if reason_code == "ADDRESS_ISSUE" or "pincode" in lowered or re.fullmatch(r"sorry,?\s*\d{6}\s*hai", lowered):
        pin_m = re.search(r"\b(\d{5,6})\b", text)
        pin = pin_m.group(1) if pin_m else None
        line1 = None if "sorry" in lowered else "Flat 302, Shanti Apartments"
        return NLUResult(
            extraction=NLUExtraction(
                language=lang,
                intent="address_update",
                address_line1=line1,
                landmark="SBI ATM",
                pincode=pin,
            )
        )

    day_offset = 2 if ("parso" in lowered or "day after tomorrow" in lowered) else 1
    slot = "morning" if ("subah" in lowered or "morning" in lowered) else "evening"
    return NLUResult(
        extraction=NLUExtraction(
            language=lang,
            intent="reattempt",
            day_offset=day_offset,
            slot=slot,  # type: ignore[arg-type]
        )
    )


@pytest.fixture(autouse=True)
def mock_nlu_for_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mock analyze_customer_message in orchestrator so tests run offline."""
    monkeypatch.setattr(
        "app.services.conversation_orchestrator.analyze_customer_message",
        _mock_llm_nlu,
    )
