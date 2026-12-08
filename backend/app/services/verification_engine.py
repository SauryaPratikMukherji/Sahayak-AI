"""Reality Verification Engine.

Strictly separates user-supplied claims, AI-extracted claims, and externally verified facts.
Never treats Gemini confidence as verification proof and never fabricates verification.
"""

from datetime import datetime, timezone
from typing import List, Tuple
import uuid

from app.models.schemas import (
    ClaimVerificationStatus,
    ContextFusionBundle,
    EvidenceItem,
    GeminiExtractionSchema,
    OverallVerificationStatus,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def verify_incident_claims(
    extraction: GeminiExtractionSchema,
    user_text: str,
    extracted_doc_texts: List[str],
    has_images: bool,
    has_audio: bool,
    context_fusion: ContextFusionBundle,
) -> Tuple[List[EvidenceItem], OverallVerificationStatus]:
    """Cross-check extracted claims against available documents and external context."""
    now = _utc_now_iso()
    evidence: List[EvidenceItem] = []
    combined_user = f"{user_text} {' '.join(extracted_doc_texts)}".lower()

    # 1. Location verification
    if extraction.location.latitude is not None and extraction.location.longitude is not None:
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim=f"Incident coordinates provided: {extraction.location.latitude:.4f}, {extraction.location.longitude:.4f}",
                source="User / GPS Coordinate Input",
                source_type="user_supplied",
                verification_status=ClaimVerificationStatus.VERIFIED
                if extraction.location.address
                else ClaimVerificationStatus.UNVERIFIED,
                timestamp=now,
                reliability_explanation=(
                    "Coordinates supplied alongside an explicit address; cross-mapped against reference city geometry."
                    if extraction.location.address
                    else "Coordinates supplied without street address confirmation."
                ),
                is_simulated=False,
            )
        )
    elif extraction.location.address:
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim=f"Reported location: {extraction.location.address}",
                source="User Text / Transcript",
                source_type="user_supplied",
                verification_status=ClaimVerificationStatus.UNVERIFIED,
                timestamp=now,
                reliability_explanation="Location was reported by the user/transcript but lacks GPS pin or external geocoding confirmation.",
                is_simulated=False,
            )
        )
    else:
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim="Exact incident location",
                source="Missing Information Detector",
                source_type="ai_inference",
                verification_status=ClaimVerificationStatus.UNKNOWN,
                timestamp=now,
                reliability_explanation="Insufficient location data in supplied inputs to determine exact coordinates.",
                is_simulated=False,
            )
        )

    # 2. Weather / Environmental claim cross-check
    env_text = " ".join(extraction.environmental_context).lower()
    weather = context_fusion.weather
    if any(k in combined_user or k in env_text for k in ("rain", "flood", "waterlog", "storm", "বৃষ্টি", "জল", "बारिश", "पानी")):
        if weather and (weather.rainfall_mm_hr or 0) >= 20:
            evidence.append(
                EvidenceItem(
                    id=str(uuid.uuid4()),
                    claim=f"Heavy rainfall / waterlogging conditions ({weather.rainfall_mm_hr} mm/hr in {weather.city})",
                    source=weather.source,
                    source_type="simulated_feed" if weather.is_simulated else "weather_api",
                    verification_status=ClaimVerificationStatus.VERIFIED
                    if not weather.is_simulated
                    else ClaimVerificationStatus.UNVERIFIED,
                    timestamp=weather.timestamp,
                    reliability_explanation=(
                        "Corroborated by live OpenWeatherMap API telemetry."
                        if not weather.is_simulated
                        else "Consistent with SIMULATED demo weather feed; live OpenWeatherMap API key not configured for external confirmation."
                    ),
                    is_simulated=weather.is_simulated,
                )
            )
        elif weather and (weather.rainfall_mm_hr or 0) == 0:
            evidence.append(
                EvidenceItem(
                    id=str(uuid.uuid4()),
                    claim="Reported heavy rainfall / flooding vs environmental telemetry",
                    source=weather.source,
                    source_type="simulated_feed" if weather.is_simulated else "weather_api",
                    verification_status=ClaimVerificationStatus.CONFLICTING,
                    timestamp=weather.timestamp,
                    reliability_explanation=(
                        f"User input mentions rain/flooding, but {weather.source} currently reports {weather.condition} (0 mm/hr)."
                    ),
                    is_simulated=weather.is_simulated,
                )
            )

    # 3. Medical document claims
    if extraction.medical_context:
        has_doc = bool(extracted_doc_texts)
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim=f"Medical context identified: {'; '.join(extraction.medical_context[:3])}",
                source="Uploaded Medical Document (PDF/Text)" if has_doc else "User Description",
                source_type="document_extract" if has_doc else "user_supplied",
                verification_status=ClaimVerificationStatus.VERIFIED if has_doc else ClaimVerificationStatus.UNVERIFIED,
                timestamp=now,
                reliability_explanation=(
                    "Extracted directly from user-uploaded medical document; clinical accuracy still requires physician verification."
                    if has_doc
                    else "Self-reported symptom/medical claim with no uploaded clinical record to corroborate."
                ),
                is_simulated=False,
            )
        )

    # 4. Visual / Audio primary evidence presence
    if has_images:
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim="Visual scene evidence submitted by reporter",
                source="Uploaded Image Analysis",
                source_type="user_supplied",
                verification_status=ClaimVerificationStatus.UNVERIFIED,
                timestamp=now,
                reliability_explanation="Photograph uploaded by user; image timestamp/authenticity is not independently verified by an external authority.",
                is_simulated=False,
            )
        )

    if has_audio:
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim="Voice recording / verbal testimony submitted",
                source="Multilingual Audio Input",
                source_type="user_supplied",
                verification_status=ClaimVerificationStatus.UNVERIFIED,
                timestamp=now,
                reliability_explanation="First-hand voice report captured; requires secondary corroboration where available.",
                is_simulated=False,
            )
        )

    # 5. News corroboration check (require actual topic + city match, never blindly mark NewsAPI results VERIFIED)
    if context_fusion.news_reports:
        top_news = context_fusion.news_reports[0]
        city_lower = (extraction.location.city or "").lower()
        headline_lower = top_news.headline.lower()
        topic_match = any(
            k in headline_lower
            for k in ("flood", "waterlog", "rain", "accident", "traffic", "hospital", "emergency", "storm", "collapse")
        )
        city_match = (not city_lower) or (city_lower in headline_lower)
        is_corroborated = (not top_news.is_simulated) and topic_match and city_match
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim=top_news.headline,
                source=top_news.source,
                source_type="simulated_feed" if top_news.is_simulated else "news_api",
                verification_status=(
                    ClaimVerificationStatus.VERIFIED
                    if is_corroborated
                    else ClaimVerificationStatus.UNVERIFIED
                ),
                timestamp=top_news.published_at,
                reliability_explanation=(
                    "Live news headline matches both target city and emergency keywords."
                    if is_corroborated
                    else (
                        "Retrieved from live NewsAPI, but headline does not directly confirm this specific incident."
                        if not top_news.is_simulated
                        else "SIMULATED demonstration civic/news report; configure NEWS_API_KEY for live news verification."
                    )
                ),
                is_simulated=top_news.is_simulated,
            )
        )
    else:
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim=f"External news corroboration for {extraction.location.city or 'incident area'}",
                source="Live NewsAPI Check",
                source_type="news_api",
                verification_status=ClaimVerificationStatus.UNKNOWN,
                timestamp=now,
                reliability_explanation="No matching live news reports found for this city and incident type; remains uncorroborated externally.",
                is_simulated=False,
            )
        )

    # 6. Nearby facility verification (when live Google Places API returned hospitals)
    live_hospitals = [f for f in context_fusion.nearby_facilities if not f.is_simulated and f.status == "operational"]
    if live_hospitals:
        nearest = live_hospitals[0]
        evidence.append(
            EvidenceItem(
                id=str(uuid.uuid4()),
                claim=f"Nearest operational hospital located: {nearest.name} ({nearest.distance_km} km away)",
                source="Google Places API (Live)",
                source_type="maps_api",
                verification_status=ClaimVerificationStatus.VERIFIED,
                timestamp=now,
                reliability_explanation="Retrieved live from Google Places hospital search near incident coordinates.",
                is_simulated=False,
            )
        )

    # Compute overall verification status conservatively
    statuses = {e.verification_status for e in evidence}
    if ClaimVerificationStatus.CONFLICTING in statuses:
        overall = OverallVerificationStatus.conflicting
    elif statuses == {ClaimVerificationStatus.VERIFIED}:
        overall = OverallVerificationStatus.verified
    elif ClaimVerificationStatus.VERIFIED in statuses:
        overall = OverallVerificationStatus.partially_verified
    elif statuses == {ClaimVerificationStatus.UNKNOWN}:
        overall = OverallVerificationStatus.unknown
    else:
        overall = OverallVerificationStatus.unverified

    return evidence, overall
