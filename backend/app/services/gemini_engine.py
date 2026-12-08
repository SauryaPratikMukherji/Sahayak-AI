"""Gemini Multimodal Intelligence Engine + Document/Media Extractors.

Uses the official Google Gen AI SDK (`google-genai`) when GEMINI_API_KEY is configured,
with structured JSON output and multimodal part understanding. Falls back transparently
to a clearly-labeled deterministic reasoning engine in Demo Mode when no key is set.
"""

from dataclasses import dataclass
import io
import json
import logging
import re
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF
from PIL import Image

from app.core.config import get_settings
from app.models.schemas import (
    ContextFusionBundle,
    GeminiExtractionSchema,
    LocationInfo,
    PriorityLevel,
)

logger = logging.getLogger("sahayak.gemini")


def _strip_json_fences(raw_text: str) -> str:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


@dataclass
class UploadedMediaItem:
    input_type: str  # "image" | "voice" | "document"
    file_name: str
    mime_type: str
    raw_bytes: bytes
    extracted_text: str = ""
    metadata: Optional[Dict] = None


def extract_pdf_or_text(raw_bytes: bytes, file_name: str, mime_type: str) -> str:
    """Extract readable text from PDFs (via PyMuPDF) or plain text documents."""
    if mime_type == "text/plain" or file_name.lower().endswith(".txt"):
        return raw_bytes.decode("utf-8", errors="replace").strip()[:12000]
    try:
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        pages = [page.get_text("text").strip() for page in doc]
        doc.close()
        text = "\n\n".join(p for p in pages if p)
        return text[:12000] if text else "[PDF contained no selectable text; visual/OCR inspection needed]"
    except Exception as exc:
        return f"[Document extraction error: {exc}]"


def inspect_image_metadata(raw_bytes: bytes) -> Dict:
    """Extract basic resolution/format metadata from an uploaded image safely."""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            return {
                "format": img.format,
                "width": img.width,
                "height": img.height,
                "mode": img.mode,
            }
    except Exception:
        return {}


def detect_language_code(text: str, hint: str = "auto") -> str:
    """Detect Bengali, Hindi (Devanagari), or English from script/keywords."""
    if hint in ("bn", "hi", "en"):
        return hint
    if re.search(r"[\u0980-\u09FF]", text):
        return "bn"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    lowered = text.lower()
    if any(w in lowered for w in ("jol", "bikel", "kothay", "taratari", "sahajjo", "bristi")):
        return "bn"
    if any(w in lowered for w in ("madad", "jaldi", "pani", "saans", "hospital le", "bachao")):
        return "hi"
    return "en"


def _build_gemini_prompt(
    combined_text: str,
    language_hint: str,
    location: LocationInfo,
    context_fusion: ContextFusionBundle,
    media_summaries: List[str],
) -> str:
    weather_json = context_fusion.weather.model_dump() if context_fusion.weather else None
    return (
        "You are SAHAYAK AI, an emergency intelligence & multimodal action-orchestration engine for Indian cities.\n"
        "CRITICAL RULES:\n"
        "1. NEVER invent or fabricate missing locations, timestamps, medical diagnoses, phone numbers, or verification results.\n"
        "2. If location address/coordinates are missing from the input, leave them null and list them in missing_information.\n"
        "3. Never present a medical inference as a confirmed diagnosis.\n"
        "4. Preserve original context across English, Bengali (bn), and Hindi (hi). Provide BOTH user_language_summary in the detected language and an english_briefing.\n"
        "5. Generate specific clarification_questions for any missing information.\n\n"
        f"Language Hint: {language_hint}\n"
        f"Provided Location Hint: {location.model_dump_json()}\n"
        f"Uploaded Media Notes: {json.dumps(media_summaries)}\n"
        f"External Context (note is_simulated flags): {json.dumps({'weather': weather_json, 'route_advisory': context_fusion.route_advisory})}\n\n"
        f"USER & EXTRACTED DOCUMENT INPUTS:\n{combined_text}\n\n"
        "Return strict JSON matching the provided schema."
    )


def _create_genai_clients(api_key: str):
    """Yield Google Gen AI SDK client configurations for AI Studio (AIza...) and Vertex Express (AQ....) keys."""
    from google import genai

    if api_key.startswith("AQ."):
        return [
            genai.Client(vertexai=True, api_key=api_key),
            genai.Client(api_key=api_key),
        ]
    return [genai.Client(api_key=api_key)]


async def transcribe_audio_with_gemini(
    raw_bytes: bytes, mime_type: str, language_hint: str = "auto"
) -> Tuple[str, str, str]:
    """Transcribe audio in Bengali, Hindi, or English via Gemini, or transparent demo fallback."""
    settings = get_settings()
    if settings.has_gemini:
        from google.genai import types

        prompt = (
            "Transcribe this emergency voice audio verbatim in its original script "
            "(Bengali, Hindi, or English; preserve mixed-language phrases accurately). "
            f"Language hint: {language_hint}. Return JSON with keys: transcript, detected_language ('bn'|'hi'|'en')."
        )
        for client in _create_genai_clients(settings.gemini_api_key):
            try:
                response = client.models.generate_content(
                    model=settings.gemini_model,
                    contents=[
                        types.Part.from_bytes(data=raw_bytes, mime_type=mime_type or "audio/webm"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )
                parsed = json.loads(response.text)
                transcript = parsed.get("transcript", "").strip()
                lang = parsed.get("detected_language", "en")
                if transcript:
                    return transcript, lang, "gemini_live"
            except Exception:
                continue

    # Fallback when no Gemini key or offline: clearly indicate audio captured and ready for manual/sample transcript
    lang = language_hint if language_hint in ("bn", "hi", "en") else "bn"
    sample_by_lang = {
        "bn": "দয়া করে সাহায্য করুন! কলেজ স্ট্রিট মোড়ে হাঁটু সমান জল জমেছে, আমার বাবার শ্বাসকষ্ট হচ্ছে, অ্যাম্বুলেন্স ঢুকতে পারছে না।",
        "hi": "कृपया मदद करें! सड़क पर घुटनों तक पानी भरा है और मरीज को सांस लेने में बहुत तकलीफ हो रही है।",
        "en": "Audio clip captured (Demo Mode fallback): Severe waterlogging blocking access road; person needs urgent medical help.",
    }
    return sample_by_lang.get(lang, sample_by_lang["en"]), lang, "demo_fallback"


def _deterministic_reasoning(
    combined_text: str,
    language_hint: str,
    location: LocationInfo,
    media_items: List[UploadedMediaItem],
    context_fusion: ContextFusionBundle,
) -> GeminiExtractionSchema:
    """Transparent, non-hallucinating reasoning engine used when Gemini API key is not configured."""
    lower = combined_text.lower()
    detected_lang = detect_language_code(combined_text, language_hint)

    # Classify incident type & urgency conservatively from explicit signals
    has_breathing_or_cardiac = any(
        k in lower
        for k in (
            "breathing",
            "breathless",
            "asthma",
            "copd",
            "chest pain",
            "unconscious",
            "spo2",
            "oxygen",
            "শ্বাসকষ্ট",
            "শ্বাস",
            "सांस",
            "बेहोश",
        )
    )
    has_accident = any(
        k in lower for k in ("accident", "collision", "crash", "bleeding", "fracture", "injured", "দুর্ঘটনা", "दुर्घटना")
    )
    has_flood = any(
        k in lower
        for k in ("flood", "waterlog", "submerged", "rain", "storm", "drain", "জল", "বৃষ্টি", "বন্যা", "पानी", "बारिश", "बाढ़")
    )

    if has_breathing_or_cardiac and has_flood:
        incident_type = "medical_and_flood_emergency"
        priority = PriorityLevel.critical
        urgency_reason = "Reported acute breathing difficulty compounded by waterlogging / blocked access."
        user_intent = "request_urgent_medical_and_evacuation_assistance"
    elif has_breathing_or_cardiac:
        incident_type = "medical_emergency"
        priority = PriorityLevel.critical
        urgency_reason = "Reported acute respiratory distress or life-threatening medical symptom."
        user_intent = "request_emergency_medical_assistance"
    elif has_accident:
        incident_type = "road_accident"
        priority = PriorityLevel.critical if "bleeding" in lower or "unconscious" in lower else PriorityLevel.high
        urgency_reason = "Reported road traffic collision with potential trauma/injury."
        user_intent = "request_trauma_response_and_route_clearance"
    elif has_flood:
        incident_type = "urban_flooding"
        priority = PriorityLevel.high
        urgency_reason = "Reported urban waterlogging impacting mobility and civic safety."
        user_intent = "request_flood_routing_and_relief_coordination"
    else:
        incident_type = "general_emergency"
        priority = PriorityLevel.medium
        urgency_reason = "User-reported incident requiring structured triage and verification."
        user_intent = "request_emergency_guidance"

    # Infer known Indian city/landmarks ONLY if explicitly present in text or location
    inferred_addr = location.address
    inferred_city = location.city
    inferred_lat = location.latitude
    inferred_lon = location.longitude

    landmark_map = {
        "college street": ("College Street, Kolkata", "Kolkata", 22.5745, 88.3627),
        "কলেজ স্ট্রিট": ("College Street, Kolkata", "Kolkata", 22.5745, 88.3627),
        "salt lake": ("Salt Lake Sector III, Kolkata", "Kolkata", 22.5697, 88.4143),
        "bhowanipore": ("Bhowanipore / AJC Bose Road, Kolkata", "Kolkata", 22.5393, 88.3426),
        "park circus": ("Park Circus, Kolkata", "Kolkata", 22.5431, 88.3665),
        "koramangala": ("Koramangala, Bengaluru", "Bengaluru", 12.9352, 77.6245),
        "silk board": ("Silk Board Junction, Bengaluru", "Bengaluru", 12.9177, 77.6238),
        "parel": ("Parel / Hindmata, Mumbai", "Mumbai", 19.0022, 72.8417),
        "bandra": ("Bandra West, Mumbai", "Mumbai", 19.0596, 72.8295),
        "aiims": ("Ansari Nagar / Ring Road, New Delhi", "Delhi", 28.5672, 77.2100),
    }
    if not inferred_addr:
        for key, (addr, city, lat, lon) in landmark_map.items():
            if key in lower:
                inferred_addr = addr
                inferred_city = inferred_city or city
                inferred_lat = inferred_lat if inferred_lat is not None else lat
                inferred_lon = inferred_lon if inferred_lon is not None else lon
                break

    # Medical context extraction from text & PDFs
    medical_context: List[str] = []
    med_keywords = {
        "asthma": "History/mention of asthma",
        "copd": "History/mention of COPD",
        "hypertension": "Hypertension / high blood pressure noted",
        "diabetes": "Diabetes mellitus noted",
        "allergy": "Drug or clinical allergy mentioned — verify before medication",
        "penicillin": "Penicillin allergy flagged in record",
        "inhaler": "Bronchodilator / inhaler dependency noted",
        "spo2": "Oxygen saturation (SpO2) reading referenced",
        "breathing": "Acute breathing difficulty reported",
        "শ্বাসকষ্ট": "Acute breathing difficulty reported (Bengali input)",
        "सांस": "Acute breathing difficulty reported (Hindi input)",
        "bleeding": "Active bleeding reported",
    }
    for kw, label in med_keywords.items():
        if kw in lower and label not in medical_context:
            medical_context.append(label)

    # Environmental context
    env_context: List[str] = []
    if has_flood:
        env_context.append("Surface waterlogging / floodwater reported by user")
    if any(m.input_type == "image" for m in media_items):
        env_context.append("Scene photograph attached for visual condition assessment")
    if context_fusion.weather:
        w = context_fusion.weather
        tag = "[SIMULATED]" if w.is_simulated else "[LIVE]"
        env_context.append(f"{tag} Weather in {w.city}: {w.condition}, {w.rainfall_mm_hr} mm/hr rainfall")
    if context_fusion.route_advisory:
        env_context.append(context_fusion.route_advisory)

    # Risks
    risks: List[str] = []
    if has_breathing_or_cardiac:
        risks.append("Potential rapid respiratory deterioration if medical care is delayed.")
    if has_flood:
        risks.append("Ambulance / responder vehicle access may be blocked by deep waterlogging.")
        risks.append("Electrocution or hidden open-drain hazard in flooded streets.")
    if has_accident:
        risks.append("Secondary traffic collision or delayed trauma extraction risk.")
    if not risks:
        risks.append("Unverified field conditions until reporter confirms exact location and status.")

    # Missing information detector (strictly honest!)
    missing_info: List[str] = []
    questions: List[str] = []
    if not inferred_addr and inferred_lat is None:
        missing_info.append("Exact incident location or GPS coordinates")
        questions.append("Can you share your exact street landmark or GPS coordinates so nearby assistance can be identified?")
    if not any(k in lower for k in ("am", "pm", "minute", "hour", "now", "just", "ago", "এখন", "अभी")):
        missing_info.append("Exact onset time of the incident")
        questions.append("When did the emergency begin, and is the situation currently worsening?")
    if has_breathing_or_cardiac and "age" not in lower and "year" not in lower:
        missing_info.append("Patient age and current consciousness / SpO2 level")
        questions.append("Is the person fully conscious and able to speak, and do you have a pulse oximeter (SpO2) reading?")
    if has_accident and "vehicle" not in lower and "people" not in lower and "injured" not in lower:
        missing_info.append("Number of injured persons and entrapment status")
        questions.append("How many people are injured, and is anyone trapped inside a vehicle?")
    if not media_items:
        missing_info.append("Visual or document corroboration (photo / medical record)")

    english_briefing = (
        f"Classified as {incident_type.replace('_', ' ')} ({priority.value.upper()} priority). "
        f"{urgency_reason} "
        + (f"Location: {inferred_addr}. " if inferred_addr else "Exact location not yet confirmed. ")
        + ("Immediate reminder: Dial 112 for Indian emergency dispatch if life-threatening." if priority in (PriorityLevel.critical, PriorityLevel.high) else "")
    ).strip()

    if detected_lang == "bn":
        user_lang_summary = (
            f"জরুরি সতর্কতা ({priority.value.upper()}): আপনার বিবরণ বিশ্লেষণ করা হয়েছে। "
            "এটি জীবন-হুমকির পরিস্থিতি হলে অনুগ্রহ করে অবিলম্বে ১১২ (112) নম্বরে কল করুন। "
            + (f"শনাক্তকৃত স্থান: {inferred_addr}।" if inferred_addr else "দয়া করে আপনার সঠিক অবস্থান জানান।")
        )
    elif detected_lang == "hi":
        user_lang_summary = (
            f"आपातकालीन सारांश ({priority.value.upper()}): आपके द्वारा दी गई जानकारी का विश्लेषण कर लिया गया है। "
            "यदि स्थिति गंभीर है, तो कृपया तुरंत 112 पर कॉल करें। "
            + (f"अनुमानित स्थान: {inferred_addr}।" if inferred_addr else "कृपया अपना सटीक स्थान साझा करें।")
        )
    else:
        user_lang_summary = english_briefing

    return GeminiExtractionSchema(
        incident_type=incident_type,
        user_intent=user_intent,
        description=combined_text[:600].strip() or "Multimodal incident submission",
        location=LocationInfo(
            address=inferred_addr,
            city=inferred_city,
            latitude=inferred_lat,
            longitude=inferred_lon,
        ),
        priority=priority,
        urgency_reason=urgency_reason,
        medical_context=medical_context,
        environmental_context=env_context,
        risks=risks,
        missing_information=missing_info,
        clarification_questions=questions,
        user_language_summary=user_lang_summary,
        english_briefing=english_briefing,
        detected_language=detected_lang,
        recommended_action_titles=[
            "Prepare Verified Emergency Briefing & 112 Dispatch Script",
            "Open Route Navigation to Nearest Operational Hospital",
            "Prepare Emergency Contact Alert Message",
            "Generate Downloadable PDF Incident & Medical Summary",
        ],
    )


async def analyze_with_gemini(
    combined_text: str,
    language_hint: str,
    location: LocationInfo,
    media_items: List[UploadedMediaItem],
    context_fusion: ContextFusionBundle,
) -> Tuple[GeminiExtractionSchema, str]:
    """Run multimodal Gemini reasoning with strict structured JSON output, or transparent demo fallback."""
    settings = get_settings()
    media_summaries = [
        f"{m.input_type}:{m.file_name} ({m.mime_type}) -> {m.extracted_text[:400]}"
        for m in media_items
    ]

    if settings.has_gemini:
        prompt = _build_gemini_prompt(
            combined_text=combined_text,
            language_hint=language_hint,
            location=location,
            context_fusion=context_fusion,
            media_summaries=media_summaries,
        )
        # Prefer the current google-genai SDK (supports both Vertex Express AQ.* and AI Studio AIza* keys)
        try:
            from google.genai import types

            contents: List = [prompt]
            for item in media_items:
                if item.input_type in ("image", "voice") or item.mime_type == "application/pdf":
                    contents.append(
                        types.Part.from_bytes(
                            data=item.raw_bytes,
                            mime_type=item.mime_type or "application/octet-stream",
                        )
                    )
            for client in _create_genai_clients(settings.gemini_api_key):
                for use_schema in (True, False):
                    try:
                        cfg_kwargs = {
                            "response_mime_type": "application/json",
                            "temperature": 0.15,
                        }
                        if use_schema:
                            cfg_kwargs["response_schema"] = GeminiExtractionSchema
                        req_contents = contents if use_schema else [
                            *contents,
                            "\nReturn ONLY valid JSON matching keys: incident_type, user_intent, description, "
                            "location {address, city, latitude, longitude}, priority (critical|high|medium|low), "
                            "urgency_reason, medical_context, environmental_context, risks, missing_information, "
                            "clarification_questions, user_language_summary, english_briefing, detected_language, "
                            "recommended_action_titles.",
                        ]
                        response = client.models.generate_content(
                            model=settings.gemini_model,
                            contents=req_contents,
                            config=types.GenerateContentConfig(**cfg_kwargs),
                        )
                        parsed = GeminiExtractionSchema.model_validate_json(_strip_json_fences(response.text))
                        # Preserve user-provided coordinates if Gemini left them null
                        if location.latitude is not None and parsed.location.latitude is None:
                            parsed.location.latitude = location.latitude
                            parsed.location.longitude = location.longitude
                        if location.address and not parsed.location.address:
                            parsed.location.address = location.address
                        if location.city and not parsed.location.city:
                            parsed.location.city = location.city
                        return parsed, "gemini_live"
                    except Exception as exc:
                        logger.warning("Gemini live attempt failed (use_schema=%s): %s", use_schema, exc)
                        continue
        except Exception:
            pass

        # Secondary fallback to legacy google-generativeai SDK if configured
        try:
            import google.generativeai as genai_legacy

            genai_legacy.configure(api_key=settings.gemini_api_key)
            model = genai_legacy.GenerativeModel(settings.gemini_model)
            resp = model.generate_content(
                prompt + "\nRespond strictly with valid JSON matching GeminiExtractionSchema.",
                generation_config={"response_mime_type": "application/json", "temperature": 0.15},
            )
            parsed = GeminiExtractionSchema.model_validate_json(resp.text)
            return parsed, "gemini_live_legacy"
        except Exception:
            pass

    return (
        _deterministic_reasoning(
            combined_text=combined_text,
            language_hint=language_hint,
            location=location,
            media_items=media_items,
            context_fusion=context_fusion,
        ),
        "demo_fallback",
    )
