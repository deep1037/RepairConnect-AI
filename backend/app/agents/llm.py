"""LangChain model factory + transparent Offline Bilingual Extraction & Intent Adapter.

When OPENAI_API_KEY (or GROQ_API_KEY) is configured, invokes real LangChain chat models
with `with_structured_output()`. In offline demo mode (default), executes a deterministic,
high-accuracy Hindi / English / Hinglish NLP parser matching the exact same Pydantic schema.
"""

import re
from typing import Optional

from app.agents.state import ExtractedDetails, IntentResult
from app.core.config import get_settings

# ---------------------------------------------------------------------------
# Multilingual pattern banks (English + Hindi Devanagari + Hinglish)
# ---------------------------------------------------------------------------

APPLIANCE_MAP = {
    "ac": ["ac", "a/c", "air conditioner", "air conditioning", "split ac", "window ac", "एसी", "ऐसी", "कूलर"],
    "washing_machine": ["washing machine", "washer", "front load", "top load", "drum", "वॉशिंग मशीन", "वाशिंग मशीन", "कपड़े धोने"],
    "refrigerator": ["fridge", "refrigerator", "freezer", "फ्रिज", "रेफ्रिजरेटर", "डीप फ्रीजर"],
    "microwave": ["microwave", "oven", "माइक्रोवेव", "ओवन"],
    "geyser": ["geyser", "water heater", "heater", "गीजर", "गीज़र", "हीटर"],
    "water_purifier": ["ro", "water purifier", "purifier", "filter", "आरओ", "वाटर प्यूरीफायर", "प्यूरीफायर"],
    "chimney": ["chimney", "exhaust", "चिमनी"],
}

SAFETY_KEYWORDS = [
    "burning smell", "burning", "burnt", "smoke", "spark", "sparks", "sparking",
    "fire", "flame", "electric shock", "shock", "short circuit", "gas leak",
    "जलने", "बदबू", "धुआं", "धुआँ", "चिंगारी", "आग", "करंट", "शॉर्ट सर्किट", "झटका",
    "jalne", "badboo", "badbu", "dhuan", "dhuwa", "chingari", "aag", "current lag",
]

DND_KEYWORDS = [
    "do not call", "don't call", "stop calling", "never call", "remove my number",
    "unsubscribe", "dnd", "no more calls", "no future contact", "leave me alone",
    "कॉल मत", "दोबारा कॉल", "फोन मत", "फ़ोन मत", "मैसेज मत",
    "call mat", "dobara call", "phone mat", "mat karo call",
]

CANCEL_KEYWORDS = [
    "cancel", "not be home", "won't be home", "will not be home", "not available",
    "out of town", "not home", "drop the visit", "skip tomorrow",
    "कैंसल", "रद्द", "घर पर नहीं", "नहीं रहूँगा", "नहीं रहूंगा", "बाहर जा रहा",
    "nahi rahunga", "nahi rahungi", "ghar par nahi", "ghar pe nahi", "cancel kar", "nahi chahiye",
]

CONFIRM_KEYWORDS = [
    "confirm", "yes", "ok", "okay", "sure", "be there", "available", "fine", "works",
    "haan", "han", "ha ", "theek hai", "thik hai", "aa jaaiye", "aa jaiye", "done",
    "हां", "हाँ", "ठीक है", "जी", "कन्फर्म", "आ जाइए",
]

RESCHEDULE_KEYWORDS = [
    "reschedule", "postpone", "shift", "move", "change slot", "change time", "another time",
    "different time", "later slot", "rebook", "next slot", "instead", "book me at",
    "रीशेड्यूल", "समय बदल", "टाइम बदल", "शिफ्ट", "बाद में",
    "time change", "slot change", "shift kar", "badal do", "dusra slot", "baje",
]

QUESTION_KEYWORDS = [
    "?", "how much", "price", "cost", "charge", "fee", "warranty", "payment", "upi",
    "kitna", "kitne", "paisa", "kharcha", "rate", "guarantee",
    "कितना", "कीमत", "लागत", "चार्ज", "वारंटी", "खर्च", "पैसा",
]

AMBIGUOUS_PHRASES = [
    "sometime", "maybe", "whenever", "anytime", "after lunch", "before evening",
    "around afternoon", "in the afternoon", "evening maybe", "morning maybe",
    "not sure", "probably", "whatever", "whenever free",
    "कभी भी", "शायद", "दोपहर बाद", "शाम को कभी", "सुबह कभी",
    "kabhi bhi", "shayad", "dopahar baad", "shaam ko kabhi",
]

BRANDS = ["samsung", "lg", "bosch", "whirlpool", "daikin", "voltas", "ifb", "kent", "racold", "faber", "havells", "godrej", "hitachi", "panasonic"]


def detect_language(text: str) -> str:
    if not text:
        return "en"
    devanagari = sum(1 for c in text if "\u0900" <= c <= "\u097f")
    if devanagari >= 2:
        return "hi"
    hinglish_markers = (
        "hai", "nahi", "kar", "karo", "kal", "baje", "kitna", "paisa", "ke paas",
        "ke samne", "ke peeche", "dopahar", "shaam", "subah", "mera", "meri", "thanda",
        "badboo", "jalne", "mat ", "ghar", "chaiye", "chahiye", "chalega", "bhej",
    )
    low = text.lower()
    hits = sum(1 for m in hinglish_markers if m in low)
    return "hinglish" if hits >= 1 else "en"


def parse_time_slot(text: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Extracts canonical 2-hour IST window (08:00-20:00) if unambiguous."""
    low = text.lower()

    # Pattern like "10 AM", "2:00 pm", "14:00", "16:00", "4 pm", "10 बजे", "2 baje"
    match_range = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|-)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", low)
    if match_range:
        h = int(match_range.group(1))
        ampm = match_range.group(3) or match_range.group(6)
        if ampm == "pm" and h < 12:
            h += 12
        if ampm == "am" and h == 12:
            h = 0
        if 8 <= h <= 18:
            # Snap to 2-hour boundary
            slot_h = h if h % 2 == 0 else h - 1
            slot_h = max(8, min(18, slot_h))
            return f"{slot_h:02d}:00", f"{slot_h+2:02d}:00", f"{slot_h:02d}:00-{slot_h+2:02d}:00"

    match_single = re.search(
        r"(?:\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b|\b([01]?\d|2[0-3]):(00|30)\b|(\d{1,2})\s*(?:baje|बजे))",
        low,
    )
    if match_single:
        if match_single.group(1):
            h = int(match_single.group(1))
            if match_single.group(3) == "pm" and h < 12:
                h += 12
            if match_single.group(3) == "am" and h == 12:
                h = 0
        elif match_single.group(4):
            h = int(match_single.group(4))
        else:
            h = int(match_single.group(6))
            if h < 8 or ("dopahar" in low or "afternoon" in low or "shaam" in low or "evening" in low or "दोपहर" in low or "शाम" in low):
                if h < 12:
                    h += 12
        if 8 <= h <= 19:
            slot_h = h if h % 2 == 0 else max(8, h - 1)
            slot_h = min(18, slot_h)
            return f"{slot_h:02d}:00", f"{slot_h+2:02d}:00", f"{slot_h:02d}:00-{slot_h+2:02d}:00"

    return None, None, None


def extract_landmark(text: str) -> Optional[str]:
    patterns = [
        r"(?:near|opposite|behind|next to|above|at|landmark[:\s]*)\s*([^.,;\n]{3,65})",
        r"([A-Za-z0-9\s]{3,40}\s+ke\s+(?:paas|samne|peeche|pass|opposite))",
        r"([^\n।,]{3,45}\s+के\s+(?:पास|सामने|पीछे))",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            candidate = m.group(0 if "ke " in pat or "के " in pat else 1).strip()
            candidate = re.sub(r"\s+(around|at|slot|morning|afternoon|evening|chalega).*$", "", candidate, flags=re.IGNORECASE)
            if len(candidate) >= 4:
                return candidate
    return None


def classify_intent_offline(
    user_message: str, dtmf_key: Optional[str] = None, previous_dtmf: Optional[str] = None
) -> IntentResult:
    msg = (user_message or "").strip()
    low = msg.lower()
    lang = detect_language(msg)

    # Highest priority: DND & safety hazards always win regardless of DTMF key
    if any(k in low for k in DND_KEYWORDS):
        return IntentResult(intent="dnd", language=lang, confidence=0.99, rationale="Customer explicitly requested no future contact (DND opt-out).")

    if any(k in low for k in SAFETY_KEYWORDS):
        return IntentResult(intent="urgent_safety", language=lang, confidence=0.99, rationale="Detected electrical/appliance safety hazard keyword requiring immediate escalation.")

    if dtmf_key == "no_answer" or low in ("no_answer", "no answer", "no_response", "unanswered"):
        return IntentResult(intent="no_answer", language=lang, confidence=0.99, rationale="Customer did not answer the call.")

    # Confirmation followed by cancellation check (Shramii Case 3!)
    if any(k in low for k in CANCEL_KEYWORDS):
        rationale = (
            "Customer initially pressed 1 to confirm, then reversed to cancel — cancellation takes precedence."
            if previous_dtmf == "1"
            else "Customer requested cancellation or reported unavailability."
        )
        return IntentResult(intent="cancel", language=lang, confidence=0.96, rationale=rationale)

    # Explicit invalid DTMF key (e.g., Presses 7)
    if dtmf_key and dtmf_key not in ("1", "2", "3", "no_answer"):
        return IntentResult(
            intent="wrong_key",
            language=lang,
            confidence=0.99,
            rationale=f"Invalid DTMF key '{dtmf_key}' received; only 1, 2, or 3 are valid.",
        )

    # Ambiguous time details check (Shramii Case 4!)
    slot_start, _, _ = parse_time_slot(msg)
    has_ambiguous = any(p in low for p in AMBIGUOUS_PHRASES)
    if has_ambiguous and not slot_start:
        return IntentResult(
            intent="unclear_details",
            language=lang,
            confidence=0.52,
            rationale="Customer provided vague/unclear time window without a concrete slot.",
        )

    # Customer question (RAG check — Shramii Case 7!)
    if any(k in low for k in QUESTION_KEYWORDS):
        return IntentResult(
            intent="question",
            language=lang,
            confidence=0.92,
            rationale="Customer asked a pricing, warranty, or policy question routed to RAG.",
        )

    # DTMF key decisions
    if dtmf_key == "2":
        return IntentResult(intent="cancel", language=lang, confidence=0.98, rationale="Customer pressed DTMF 2 to cancel tomorrow's visit.")
    if dtmf_key == "3":
        return IntentResult(intent="reschedule", language=lang, confidence=0.98, rationale="Customer pressed DTMF 3 to reschedule tomorrow's visit.")
    if dtmf_key == "1" and not msg:
        return IntentResult(intent="confirm", language=lang, confidence=0.98, rationale="Customer pressed DTMF 1 to confirm tomorrow's visit.")

    # Reschedule with explicit slot or keyword
    if any(k in low for k in RESCHEDULE_KEYWORDS) or (slot_start and previous_dtmf == "3"):
        return IntentResult(intent="reschedule", language=lang, confidence=0.94, rationale="Customer requested moving the visit to a specific slot.")

    # Details provided during confirmation follow-up
    has_appliance = any(any(kw in low for kw in kws) for kws in APPLIANCE_MAP.values())
    has_landmark = bool(extract_landmark(msg))
    if has_appliance or has_landmark or slot_start:
        return IntentResult(intent="provide_details", language=lang, confidence=0.91, rationale="Customer supplied structured appliance, landmark, or slot details.")

    if dtmf_key == "1" or any(k in low for k in CONFIRM_KEYWORDS):
        return IntentResult(intent="confirm", language=lang, confidence=0.93, rationale="Customer confirmed tomorrow's visit.")

    return IntentResult(intent="unclear_details", language=lang, confidence=0.45, rationale="Response could not be matched to a clear booking action.")


def extract_details_offline(
    user_message: str,
    dtmf_key: Optional[str] = None,
    previous_dtmf: Optional[str] = None,
) -> ExtractedDetails:
    msg = (user_message or "").strip()
    low = msg.lower()
    lang = detect_language(msg)
    intent_res = classify_intent_offline(msg, dtmf_key, previous_dtmf)

    appliance_type = None
    for app_key, keywords in APPLIANCE_MAP.items():
        if any(kw in low for kw in keywords):
            appliance_type = app_key
            break

    appliance_brand = next((b.title() for b in BRANDS if re.search(rf"\b{b}\b", low)), None)
    slot_start, slot_end, slot_label = parse_time_slot(msg)
    landmark = extract_landmark(msg)

    has_ambiguous = any(p in low for p in AMBIGUOUS_PHRASES)
    ambiguity_reasons: list[str] = []
    if has_ambiguous and not slot_start:
        ambiguity_reasons.append("Time slot is vague (e.g., 'after lunch' / 'maybe' / 'कभी भी') with no exact 2-hour window.")
        slot_label = slot_label or "unspecified window"

    safety_hazard = intent_res.intent == "urgent_safety" or any(k in low for k in SAFETY_KEYWORDS)
    dnd_requested = intent_res.intent == "dnd" or any(k in low for k in DND_KEYWORDS)
    urgency_level = "emergency" if safety_hazard else ("high" if any(w in low for w in ("urgent", "asap", "immediately", "तुरंत", "leak", "पानी निकल")) else "normal")

    problem = None
    if msg and intent_res.intent not in ("confirm", "dnd", "no_answer", "wrong_key"):
        problem = msg[:220]

    return ExtractedDetails(
        language=lang,
        appliance_type=appliance_type,
        appliance_brand=appliance_brand,
        appliance_problem=problem,
        address_landmark=landmark,
        preferred_time_slot=slot_label,
        time_slot_start=slot_start,
        time_slot_end=slot_end,
        is_ambiguous=bool(ambiguity_reasons or intent_res.intent == "unclear_details"),
        ambiguity_reasons=ambiguity_reasons,
        urgency_level=urgency_level,
        safety_hazard=safety_hazard,
        dnd_requested=dnd_requested,
        intent=intent_res.intent,
        confidence=intent_res.confidence,
    )


def get_langchain_chat_model():
    """Returns a configured LangChain chat model when API keys are set, else None."""
    settings = get_settings()
    if settings.LLM_PROVIDER == "openai" and settings.OPENAI_API_KEY:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.LLM_MODEL,
            api_key=settings.OPENAI_API_KEY,
            temperature=0,
            timeout=15,
        )
    if settings.LLM_PROVIDER == "groq" and settings.GROQ_API_KEY:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=settings.LLM_MODEL or "llama-3.3-70b-versatile",
            api_key=settings.GROQ_API_KEY,
            base_url="https://api.groq.com/openai/v1",
            temperature=0,
            timeout=15,
        )
    return None


def extract_details_with_langchain(
    user_message: str, dtmf_key: Optional[str] = None, previous_dtmf: Optional[str] = None
) -> ExtractedDetails:
    """Uses LangChain structured output when live LLM is configured; gracefully falls back offline."""
    model = get_langchain_chat_model()
    if model is not None:
        try:
            from langchain_core.prompts import ChatPromptTemplate

            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        "You are RepairConnect AI's bilingual extraction agent. Extract structured appliance "
                        "repair details from English, Hindi, or Hinglish customer messages. Flag safety hazards "
                        "(burning smell, smoke, sparks, shock), DND opt-outs, and ambiguous time windows honestly.",
                    ),
                    (
                        "human",
                        "Previous DTMF: {prev_dtmf}\nCurrent DTMF: {dtmf}\nCustomer Message: {message}",
                    ),
                ]
            )
            chain = prompt | model.with_structured_output(ExtractedDetails)
            return chain.invoke(
                {
                    "prev_dtmf": previous_dtmf or "none",
                    "dtmf": dtmf_key or "none",
                    "message": user_message or "",
                }
            )
        except Exception:
            pass
    return extract_details_offline(user_message, dtmf_key, previous_dtmf)
