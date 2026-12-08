"""FastAPI REST endpoints for SAHAYAK AI."""

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
import uuid

import fitz  # PyMuPDF
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response

from app.core.config import get_settings
from app.core.security import sanitize_text, validate_and_read_upload
from app.db.database import IncidentRepository
from app.models.schemas import (
    ActionApprovalStatus,
    ActionDecisionRequest,
    ActionItem,
    ContextFusionBundle,
    CreateIncidentRequest,
    DashboardStats,
    EvidenceItem,
    GenerateActionsRequest,
    IncidentInputRecord,
    IncidentRecord,
    IncidentStatus,
    IncidentUpdateRecord,
    IncidentUpdateRequest,
    LanguageResponse,
    LocationInfo,
    SimulatorNextRequest,
    SimulatorResetRequest,
    SimulatorSessionResponse,
    SimulatorStartRequest,
    SourceAttribution,
)
from app.services.action_orchestrator import (
    build_incident_pdf_bytes,
    generate_actions_for_incident,
    transition_action,
)
from app.services.context_fusion import gather_context_fusion, geocode_location_if_needed
from app.services.gemini_engine import (
    UploadedMediaItem,
    analyze_with_gemini,
    extract_pdf_or_text,
    inspect_image_metadata,
    transcribe_audio_with_gemini,
)
from app.services.simulator_engine import (
    advance_simulation,
    list_scenarios,
    start_simulation,
)
from app.services.verification_engine import verify_incident_claims

router = APIRouter(prefix="/api", tags=["SAHAYAK AI"])

_repo_singleton: Optional[IncidentRepository] = None


def get_repo() -> IncidentRepository:
    global _repo_singleton
    if _repo_singleton is None:
        _repo_singleton = IncidentRepository()
    return _repo_singleton


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _source_connections_status() -> dict:
    settings = get_settings()
    return {
        "gemini_ai": {
            "label": "Google Gemini Multimodal",
            "mode": "live" if settings.has_gemini else "demo_fallback",
            "model": settings.gemini_model,
            "configured": settings.has_gemini,
        },
        "database": {
            "label": "Supabase PostgreSQL" if settings.has_supabase else "Local SQLite Persistence",
            "mode": "live_supabase" if settings.has_supabase else "local_sqlite",
            "configured": settings.has_supabase,
        },
        "weather": {
            "label": "OpenWeather API",
            "mode": "live" if bool(settings.openweather_api_key) else "simulated_feed",
            "configured": bool(settings.openweather_api_key),
        },
        "maps": {
            "label": "Maps & Facility Routing",
            "mode": "live_google_maps" if bool(settings.google_maps_api_key) else "reference_coordinates",
            "configured": bool(settings.google_maps_api_key),
        },
        "news": {
            "label": "Civic News API",
            "mode": "live" if bool(settings.news_api_key) else "simulated_feed",
            "configured": bool(settings.news_api_key),
        },
    }


@router.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "SAHAYAK AI Backend",
        "timestamp": _utc_now_iso(),
        "sources": _source_connections_status(),
    }


@router.get("/sources/status")
async def get_sources_status():
    return _source_connections_status()


@router.get("/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats(repo: IncidentRepository = Depends(get_repo)):
    incidents = repo.list_incidents()
    priority_dist = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    verif_dist = {
        "verified": 0,
        "partially_verified": 0,
        "unverified": 0,
        "conflicting": 0,
        "unknown": 0,
    }
    active_count = 0
    resolved_count = 0
    high_priority_count = 0
    simulated_count = 0

    for inc in incidents:
        priority_dist[inc.priority.value] = priority_dist.get(inc.priority.value, 0) + 1
        verif_dist[inc.verification_status.value] = verif_dist.get(inc.verification_status.value, 0) + 1
        if inc.status in (IncidentStatus.active, IncidentStatus.monitoring):
            active_count += 1
        if inc.status == IncidentStatus.resolved:
            resolved_count += 1
        if inc.priority.value in ("critical", "high") and inc.status != IncidentStatus.resolved:
            high_priority_count += 1
        if inc.is_simulated:
            simulated_count += 1

    return DashboardStats(
        total_incidents=len(incidents),
        active_incidents=active_count,
        high_priority_incidents=high_priority_count,
        resolved_incidents=resolved_count,
        simulated_incidents=simulated_count,
        priority_distribution=priority_dist,
        verification_distribution=verif_dist,
        recent_incidents=incidents[:6],
        source_connections=_source_connections_status(),
    )


@router.get("/demo/samples")
async def get_demo_samples():
    """Provide clearly-labeled demonstration samples for 1-click judge testing."""
    return {
        "is_simulated": True,
        "samples": [
            {
                "id": "bengali_flood_medical",
                "title": "Kolkata Flood + Elderly Asthma (Bengali Voice + Medical PDF)",
                "language": "bn",
                "voice_transcript": "দয়া করে সাহায্য করুন! কলেজ স্ট্রিট মোড়ে হাঁটু সমান জল জমেছে, আমার বাবার শ্বাসকষ্ট হচ্ছে, অ্যাম্বুলেন্স ঢুকতে পারছে না।",
                "text": "Water level rising near College Street crossing, Kolkata. Father is 67 years old with asthma and struggling to breathe. Attached medical history.",
                "address": "College Street Crossing, Kolkata",
                "city": "Kolkata",
                "latitude": 22.5745,
                "longitude": 88.3627,
                "sample_pdf_url": "/api/demo/sample-medical-pdf",
            },
            {
                "id": "hindi_road_accident",
                "title": "Bengaluru Silk Board Collision (Hindi Mixed Input)",
                "language": "hi",
                "voice_transcript": "सिल्क बोर्ड जंक्शन के पास दो गाड़ियों का एक्सीडेंट हो गया है, बहुत ट्रैफिक जाम है और एक व्यक्ति को चोट लगी है।",
                "text": "Urgent accident at Silk Board Junction, Outer Ring Road, Bengaluru. Heavy rain and traffic jam blocking access.",
                "address": "Silk Board Junction, Outer Ring Road, Bengaluru",
                "city": "Bengaluru",
                "latitude": 12.9177,
                "longitude": 77.6238,
                "sample_pdf_url": None,
            },
        ],
    }


@router.get("/demo/sample-medical-pdf")
async def download_sample_medical_pdf():
    """Generate a realistic sample medical history PDF for multimodal upload testing."""
    doc = fitz.open()
    page = doc.new_page()
    lines = [
        "SIMULATED SAMPLE MEDICAL RECORD (FOR SAHAYAK AI DEMO TESTING ONLY)",
        "",
        "Patient Name: Subhash Chatterjee (Simulated Demo Patient)",
        "Age / Sex: 67 Years / Male",
        "Blood Group: O Positive",
        "Primary Diagnoses:",
        " - Moderate Persistent Bronchial Asthma (diagnosed 2016)",
        " - Essential Hypertension",
        " - Mild Type 2 Diabetes Mellitus",
        "",
        "Known Drug Allergies:",
        " - Penicillin (severe urticaria reaction)",
        "",
        "Current Medications:",
        " - Budesonide + Formoterol 200mcg DPI (2 puffs BID)",
        " - Salbutamol Nebulizer Solution (SOS for acute wheezing / dyspnea)",
        " - Amlodipine 5mg OD",
        "",
        "Emergency Note: History of acute bronchospasm triggered by high humidity and monsoon dampness.",
    ]
    y = 50
    for ln in lines:
        page.insert_text((45, y), ln, fontsize=11, fontname="helv")
        y += 20
    pdf_bytes = doc.tobytes()
    doc.close()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="sample_medical_history_demo.pdf"'},
    )


@router.post("/incidents/transcribe")
async def transcribe_voice_input(
    audio: UploadFile = File(...),
    language: str = Form("auto"),
):
    raw, safe_name, mime_type, _ = await validate_and_read_upload(audio, expected_kind="voice")
    transcript, detected_lang, mode = await transcribe_audio_with_gemini(raw, mime_type, language)
    return {
        "file_name": safe_name,
        "transcript": transcript,
        "detected_language": detected_lang,
        "mode": mode,
    }


@router.post("/incidents", response_model=IncidentRecord, status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: CreateIncidentRequest,
    repo: IncidentRepository = Depends(get_repo),
):
    now = _utc_now_iso()
    incident_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
    clean_desc = sanitize_text(payload.description)
    resolved_loc = await geocode_location_if_needed(payload.location)
    context_fusion = await gather_context_fusion(resolved_loc, clean_desc)
    extraction, analysis_mode = await analyze_with_gemini(
        combined_text=clean_desc,
        language_hint=payload.language,
        location=resolved_loc,
        media_items=[],
        context_fusion=context_fusion,
    )
    evidence, overall_verif = verify_incident_claims(
        extraction=extraction,
        user_text=clean_desc,
        extracted_doc_texts=[],
        has_images=False,
        has_audio=False,
        context_fusion=context_fusion,
    )
    actions = generate_actions_for_incident(incident_id, extraction, evidence, context_fusion)
    record = IncidentRecord(
        incident_id=incident_id,
        incident_type=extraction.incident_type,
        user_intent=extraction.user_intent,
        description=clean_desc,
        location=extraction.location,
        priority=extraction.priority,
        urgency_reason=extraction.urgency_reason,
        status=IncidentStatus.active,
        medical_context=extraction.medical_context,
        environmental_context=extraction.environmental_context,
        risks=extraction.risks,
        missing_information=extraction.missing_information,
        clarification_questions=extraction.clarification_questions,
        evidence=evidence,
        verification_status=overall_verif,
        recommended_actions=actions,
        source_attribution=SourceAttribution(
            user_supplied=[clean_desc],
            ai_extracted=[f"Classified as {extraction.incident_type}", *extraction.risks[:2]],
            externally_verified=[e.claim for e in evidence if e.verification_status.value == "VERIFIED"],
            ai_recommendations=[a.action_title for a in actions],
        ),
        language_response=LanguageResponse(
            detected_language=extraction.detected_language,
            original_description=clean_desc,
            user_language_summary=extraction.user_language_summary,
            english_briefing=extraction.english_briefing,
        ),
        context_fusion=context_fusion,
        inputs=[
            IncidentInputRecord(
                id=str(uuid.uuid4()),
                input_type="text",
                extracted_text=clean_desc,
                original_language=payload.language,
                created_at=now,
            )
        ],
        updates=[
            IncidentUpdateRecord(
                id=str(uuid.uuid4()),
                update_description="Incident created and analyzed.",
                source="SAHAYAK API",
                is_simulated=payload.is_simulated,
                created_at=now,
            )
        ],
        analysis_mode=analysis_mode,
        is_simulated=payload.is_simulated,
        created_at=now,
        updated_at=now,
    )
    return repo.save_incident(record)


@router.post("/incidents/analyze", response_model=IncidentRecord)
async def analyze_multimodal_incident(
    text: str = Form(""),
    voice_transcript: str = Form(""),
    language: str = Form("auto"),
    address: Optional[str] = Form(None),
    city: Optional[str] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    is_simulated: bool = Form(False),
    images: List[UploadFile] = File(default=[]),
    documents: List[UploadFile] = File(default=[]),
    audio_files: List[UploadFile] = File(default=[]),
    repo: IncidentRepository = Depends(get_repo),
):
    """Full multimodal intake pipeline: extract -> fuse context -> verify -> structure -> action plan."""
    clean_text = sanitize_text(text)
    clean_transcript = sanitize_text(voice_transcript)

    if not clean_text and not clean_transcript and not images and not documents and not audio_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide at least one input (text, voice transcript/audio, image, or document).",
        )

    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    now = _utc_now_iso()
    incident_id = f"INC-{uuid.uuid4().hex[:6].upper()}"

    media_items: List[UploadedMediaItem] = []
    input_records: List[IncidentInputRecord] = []
    extracted_doc_texts: List[str] = []
    audio_transcripts: List[str] = []
    stages: List[dict] = []

    # Stage 1: Media ingestion & extraction
    for img in images:
        raw, safe_name, mime, _ = await validate_and_read_upload(img, expected_kind="image")
        (upload_dir / safe_name).write_bytes(raw)
        storage_url = repo.upload_media_file(safe_name, raw, mime)
        meta = inspect_image_metadata(raw)
        note = f"Image '{img.filename}' ({meta.get('width', '?')}x{meta.get('height', '?')} {meta.get('format', '')})"
        media_items.append(
            UploadedMediaItem(
                input_type="image",
                file_name=img.filename or safe_name,
                mime_type=mime,
                raw_bytes=raw,
                extracted_text=note,
                metadata=meta,
            )
        )
        input_records.append(
            IncidentInputRecord(
                id=str(uuid.uuid4()),
                input_type="image",
                file_name=img.filename or safe_name,
                file_url=storage_url,
                mime_type=mime,
                extracted_text=note,
                original_language=language,
                created_at=now,
            )
        )

    for doc in documents:
        raw, safe_name, mime, _ = await validate_and_read_upload(doc, expected_kind="document")
        (upload_dir / safe_name).write_bytes(raw)
        storage_url = repo.upload_media_file(safe_name, raw, mime)
        doc_text = extract_pdf_or_text(raw, doc.filename or safe_name, mime)
        extracted_doc_texts.append(doc_text)
        media_items.append(
            UploadedMediaItem(
                input_type="document",
                file_name=doc.filename or safe_name,
                mime_type=mime,
                raw_bytes=raw,
                extracted_text=doc_text,
            )
        )
        input_records.append(
            IncidentInputRecord(
                id=str(uuid.uuid4()),
                input_type="document",
                file_name=doc.filename or safe_name,
                file_url=storage_url,
                mime_type=mime,
                extracted_text=doc_text,
                original_language=language,
                created_at=now,
            )
        )

    for aud in audio_files:
        raw, safe_name, mime, _ = await validate_and_read_upload(aud, expected_kind="voice")
        (upload_dir / safe_name).write_bytes(raw)
        storage_url = repo.upload_media_file(safe_name, raw, mime)
        transcript, det_lang, _ = await transcribe_audio_with_gemini(raw, mime, language)
        audio_transcripts.append(transcript)
        media_items.append(
            UploadedMediaItem(
                input_type="voice",
                file_name=aud.filename or safe_name,
                mime_type=mime,
                raw_bytes=raw,
                extracted_text=transcript,
            )
        )
        input_records.append(
            IncidentInputRecord(
                id=str(uuid.uuid4()),
                input_type="voice",
                file_name=aud.filename or safe_name,
                file_url=storage_url,
                mime_type=mime,
                extracted_text=transcript,
                original_language=det_lang,
                created_at=now,
            )
        )

    if clean_transcript:
        input_records.append(
            IncidentInputRecord(
                id=str(uuid.uuid4()),
                input_type="voice",
                file_name="edited_voice_transcript.txt",
                extracted_text=clean_transcript,
                original_language=language,
                created_at=now,
            )
        )
    if clean_text:
        input_records.append(
            IncidentInputRecord(
                id=str(uuid.uuid4()),
                input_type="text",
                extracted_text=clean_text,
                original_language=language,
                created_at=now,
            )
        )

    stages.append({"stage": "Extracting information", "status": "completed", "detail": f"Processed {len(input_records)} input stream(s)"})

    combined_parts = [p for p in [clean_text, clean_transcript, *audio_transcripts, *extracted_doc_texts] if p]
    combined_text = "\n\n".join(combined_parts)

    location = await geocode_location_if_needed(
        LocationInfo(
            address=sanitize_text(address, 400) or None,
            city=sanitize_text(city, 120) or None,
            latitude=latitude,
            longitude=longitude,
        )
    )

    # Stage 2 & 3: Context Fusion + Gemini Reasoning
    context_fusion: ContextFusionBundle = await gather_context_fusion(location, combined_text)
    stages.append({"stage": "Analysing context", "status": "completed", "detail": "Fused weather, facilities & civic context"})

    extraction, analysis_mode = await analyze_with_gemini(
        combined_text=combined_text,
        language_hint=language,
        location=location,
        media_items=media_items,
        context_fusion=context_fusion,
    )
    if (
        extraction.location.latitude is None
        and (extraction.location.address or extraction.location.city)
    ):
        extraction.location = await geocode_location_if_needed(extraction.location)
        if extraction.location.latitude is not None:
            context_fusion = await gather_context_fusion(extraction.location, combined_text)
    stages.append({"stage": "Understanding user intent & structuring data", "status": "completed", "detail": f"Mode: {analysis_mode}"})

    # Stage 4: Reality Verification Engine
    evidence, overall_verif = verify_incident_claims(
        extraction=extraction,
        user_text=f"{clean_text} {clean_transcript} {' '.join(audio_transcripts)}",
        extracted_doc_texts=extracted_doc_texts,
        has_images=bool(images),
        has_audio=bool(audio_files or clean_transcript),
        context_fusion=context_fusion,
    )
    stages.append({"stage": "Checking available evidence", "status": "completed", "detail": f"Verification: {overall_verif.value}"})

    # Stage 5 & 6: Action Plan Generation
    actions = generate_actions_for_incident(incident_id, extraction, evidence, context_fusion)
    stages.append({"stage": "Generating an action plan", "status": "completed", "detail": f"{len(actions)} human-gated actions prepared"})

    user_supplied_items = []
    if clean_text:
        user_supplied_items.append(f"Text report: {clean_text[:180]}")
    if clean_transcript:
        user_supplied_items.append(f"Voice transcript: {clean_transcript[:180]}")
    for m in media_items:
        user_supplied_items.append(f"Uploaded {m.input_type}: {m.file_name}")

    record = IncidentRecord(
        incident_id=incident_id,
        incident_type=extraction.incident_type,
        user_intent=extraction.user_intent,
        description=extraction.description,
        location=extraction.location,
        priority=extraction.priority,
        urgency_reason=extraction.urgency_reason,
        status=IncidentStatus.active,
        medical_context=extraction.medical_context,
        environmental_context=extraction.environmental_context,
        risks=extraction.risks,
        missing_information=extraction.missing_information,
        clarification_questions=extraction.clarification_questions,
        evidence=evidence,
        verification_status=overall_verif,
        recommended_actions=actions,
        requires_human_approval=True,
        source_attribution=SourceAttribution(
            user_supplied=user_supplied_items,
            ai_extracted=[
                f"Incident Type: {extraction.incident_type}",
                f"Priority: {extraction.priority.value.upper()} ({extraction.urgency_reason})",
                *extraction.medical_context[:3],
                *extraction.risks[:2],
            ],
            externally_verified=[
                f"[{e.verification_status.value}] {e.claim} ({e.source})"
                for e in evidence
                if e.verification_status.value in ("VERIFIED", "CONFLICTING")
            ],
            ai_recommendations=[a.action_title for a in actions],
        ),
        language_response=LanguageResponse(
            detected_language=extraction.detected_language,
            original_description=clean_transcript or clean_text or combined_text[:400],
            user_language_summary=extraction.user_language_summary,
            english_briefing=extraction.english_briefing,
        ),
        context_fusion=context_fusion,
        inputs=input_records,
        updates=[
            IncidentUpdateRecord(
                id=str(uuid.uuid4()),
                update_description=f"Multimodal analysis completed ({analysis_mode}).",
                source="SAHAYAK Intelligence Engine",
                is_simulated=is_simulated,
                created_at=now,
            )
        ],
        analysis_mode=analysis_mode,
        processing_stages=stages,
        is_simulated=is_simulated,
        created_at=now,
        updated_at=now,
    )
    return repo.save_incident(record)


@router.get("/incidents", response_model=List[IncidentRecord])
async def list_all_incidents(
    search: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    repo: IncidentRepository = Depends(get_repo),
):
    return repo.list_incidents(search=search, priority=priority, status=status_filter)


@router.get("/incidents/{incident_id}", response_model=IncidentRecord)
async def get_incident_detail(incident_id: str, repo: IncidentRepository = Depends(get_repo)):
    inc = repo.get_incident(incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return inc


@router.post("/incidents/{incident_id}/update", response_model=IncidentRecord)
async def update_incident_with_clarifications(
    incident_id: str,
    payload: IncidentUpdateRequest,
    repo: IncidentRepository = Depends(get_repo),
):
    inc = repo.get_incident(incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    now = _utc_now_iso()
    updated = inc.model_copy(deep=True)
    if payload.status:
        updated.status = payload.status
    if payload.location:
        if payload.location.address:
            updated.location.address = sanitize_text(payload.location.address, 400)
        if payload.location.city:
            updated.location.city = sanitize_text(payload.location.city, 120)
        if payload.location.latitude is not None:
            updated.location.latitude = payload.location.latitude
        if payload.location.longitude is not None:
            updated.location.longitude = payload.location.longitude

    clarif_lines = [
        f"{sanitize_text(k, 200)}: {sanitize_text(v, 500)}"
        for k, v in payload.clarifications.items()
        if sanitize_text(v)
    ]
    if payload.additional_notes:
        clarif_lines.append(sanitize_text(payload.additional_notes, 1000))

    if clarif_lines:
        summary_note = "; ".join(clarif_lines)
        updated.updates.append(
            IncidentUpdateRecord(
                id=str(uuid.uuid4()),
                update_description=f"User clarification added: {summary_note}",
                source="User Clarification",
                is_simulated=updated.is_simulated,
                created_at=now,
            )
        )
        updated.source_attribution.user_supplied.append(f"Clarification: {summary_note}")

        if payload.reanalyze:
            combined = f"{updated.description}\n\nClarifications:\n" + "\n".join(clarif_lines)
            updated.location = await geocode_location_if_needed(updated.location)
            context_fusion = await gather_context_fusion(updated.location, combined)
            extraction, mode = await analyze_with_gemini(
                combined_text=combined,
                language_hint=updated.language_response.detected_language,
                location=updated.location,
                media_items=[],
                context_fusion=context_fusion,
            )
            evidence, overall_verif = verify_incident_claims(
                extraction=extraction,
                user_text=combined,
                extracted_doc_texts=[],
                has_images=any(i.input_type == "image" for i in updated.inputs),
                has_audio=any(i.input_type == "voice" for i in updated.inputs),
                context_fusion=context_fusion,
            )
            updated.priority = extraction.priority
            updated.urgency_reason = extraction.urgency_reason
            updated.location = extraction.location
            updated.medical_context = extraction.medical_context
            updated.environmental_context = extraction.environmental_context
            updated.risks = extraction.risks
            updated.missing_information = extraction.missing_information
            updated.clarification_questions = extraction.clarification_questions
            updated.evidence = evidence
            updated.verification_status = overall_verif
            updated.context_fusion = context_fusion
            updated.language_response.english_briefing = extraction.english_briefing
            updated.language_response.user_language_summary = extraction.user_language_summary
            updated.analysis_mode = mode

    updated.updated_at = now
    return repo.save_incident(updated)


@router.get("/incidents/{incident_id}/evidence", response_model=List[EvidenceItem])
async def get_incident_evidence(incident_id: str, repo: IncidentRepository = Depends(get_repo)):
    inc = repo.get_incident(incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return inc.evidence


@router.post("/incidents/{incident_id}/actions", response_model=List[ActionItem])
async def regenerate_incident_actions(
    incident_id: str,
    payload: GenerateActionsRequest = GenerateActionsRequest(),
    repo: IncidentRepository = Depends(get_repo),
):
    inc = repo.get_incident(incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    context_fusion = inc.context_fusion or await gather_context_fusion(inc.location, inc.description)
    extraction, _ = await analyze_with_gemini(
        combined_text=f"{inc.description}\n{payload.focus or ''}",
        language_hint=inc.language_response.detected_language,
        location=inc.location,
        media_items=[],
        context_fusion=context_fusion,
    )
    new_actions = generate_actions_for_incident(inc.incident_id, extraction, inc.evidence, context_fusion)
    inc.recommended_actions = new_actions
    inc.updated_at = _utc_now_iso()
    repo.save_incident(inc)
    return new_actions


@router.get("/incidents/{incident_id}/report.pdf")
async def export_incident_pdf(incident_id: str, repo: IncidentRepository = Depends(get_repo)):
    inc = repo.get_incident(incident_id)
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    pdf_bytes = build_incident_pdf_bytes(inc)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{incident_id}_sahayak_report.pdf"'},
    )


def _apply_action_transition(
    repo: IncidentRepository,
    action_id: str,
    target_status: ActionApprovalStatus,
    decision: ActionDecisionRequest,
) -> ActionItem:
    found = repo.find_action(action_id)
    if not found:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action not found.")
    incident, action = found
    try:
        updated_action = transition_action(
            action=action,
            target_status=target_status,
            incident=incident,
            reviewer_note=sanitize_text(decision.reviewer_note, 500) if decision.reviewer_note else None,
            recipient=sanitize_text(decision.recipient, 200) if decision.recipient else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    now = _utc_now_iso()
    incident.recommended_actions = [
        updated_action if a.id == action_id else a for a in incident.recommended_actions
    ]
    incident.updates.append(
        IncidentUpdateRecord(
            id=str(uuid.uuid4()),
            update_description=f"Action '{updated_action.action_title}' transitioned to {updated_action.approval_status.value}.",
            source="Human Action Control",
            is_simulated=incident.is_simulated,
            created_at=now,
        )
    )
    incident.updated_at = now
    repo.save_incident(incident)
    return updated_action


@router.post("/actions/{action_id}/review", response_model=ActionItem)
async def review_action(
    action_id: str,
    decision: ActionDecisionRequest = ActionDecisionRequest(),
    repo: IncidentRepository = Depends(get_repo),
):
    return _apply_action_transition(repo, action_id, ActionApprovalStatus.REVIEWED, decision)


@router.post("/actions/{action_id}/approve", response_model=ActionItem)
async def approve_action(
    action_id: str,
    decision: ActionDecisionRequest = ActionDecisionRequest(),
    repo: IncidentRepository = Depends(get_repo),
):
    return _apply_action_transition(repo, action_id, ActionApprovalStatus.APPROVED, decision)


@router.post("/actions/{action_id}/reject", response_model=ActionItem)
async def reject_action(
    action_id: str,
    decision: ActionDecisionRequest = ActionDecisionRequest(),
    repo: IncidentRepository = Depends(get_repo),
):
    return _apply_action_transition(repo, action_id, ActionApprovalStatus.REJECTED, decision)


@router.post("/actions/{action_id}/execute", response_model=ActionItem)
async def execute_action(
    action_id: str,
    decision: ActionDecisionRequest = ActionDecisionRequest(),
    repo: IncidentRepository = Depends(get_repo),
):
    return _apply_action_transition(repo, action_id, ActionApprovalStatus.EXECUTED, decision)


@router.get("/simulator/scenarios")
async def get_simulator_scenarios():
    return {"scenarios": list_scenarios()}


@router.post("/simulator/start", response_model=SimulatorSessionResponse)
async def api_start_simulator(
    payload: SimulatorStartRequest,
    repo: IncidentRepository = Depends(get_repo),
):
    try:
        return await start_simulation(repo, payload.scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/simulator/next-event", response_model=SimulatorSessionResponse)
async def api_next_simulator_event(
    payload: SimulatorNextRequest,
    repo: IncidentRepository = Depends(get_repo),
):
    try:
        return await advance_simulation(repo, payload.session_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/simulator/reset", response_model=SimulatorSessionResponse)
async def api_reset_simulator(
    payload: SimulatorResetRequest,
    repo: IncidentRepository = Depends(get_repo),
):
    scenario_id = payload.scenario_id
    if payload.session_id:
        old = repo.get_simulator_session(payload.session_id)
        if old and not scenario_id:
            scenario_id = old.get("scenario_id")
        repo.delete_simulator_session(payload.session_id)
    target_scenario = scenario_id or "kolkata_flood"
    try:
        return await start_simulation(repo, target_scenario)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
