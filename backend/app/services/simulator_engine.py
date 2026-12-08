"""Chaos Simulator Engine demonstrating evolving multi-stage crisis re-reasoning."""

from datetime import datetime, timezone
from typing import Any, Dict, List
import uuid

from app.db.database import IncidentRepository
from app.models.schemas import (
    IncidentInputRecord,
    IncidentRecord,
    IncidentStatus,
    IncidentUpdateRecord,
    LanguageResponse,
    LocationInfo,
    RecommendationDiff,
    SimulatorSessionResponse,
    SourceAttribution,
)
from app.services.action_orchestrator import generate_actions_for_incident
from app.services.context_fusion import gather_context_fusion
from app.services.gemini_engine import analyze_with_gemini
from app.services.verification_engine import verify_incident_claims


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


SIMULATOR_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "kolkata_flood": {
        "scenario_id": "kolkata_flood",
        "title": "Scenario 1: Kolkata Urban Flooding",
        "subtitle": "Monsoon cloudburst + citizen photo + Bengali voice report + evolving road & facility closures",
        "city": "Kolkata",
        "location": LocationInfo(
            address="College Street & Central Avenue, Kolkata",
            city="Kolkata",
            latitude=22.5745,
            longitude=88.3627,
        ),
        "stages": [
            {
                "stage": 1,
                "event_title": "Stage 1: Heavy Rainfall & Citizen Multimodal Reports",
                "event_description": (
                    "SIMULATED: Cloudburst hits Central Kolkata (68.5 mm/hr). Citizen 1 uploads a waterlogging photo; "
                    "Citizen 2 submits a Bengali voice clip: 'কলেজ স্ট্রিট মোড়ে হাঁটু সমান জল জমেছে, বয়স্ক মানুষ আটকে আছেন!'"
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 1: Heavy rainfall and waterlogging at College Street, Kolkata. "
                    "Citizen photo shows knee-deep water. Bengali voice message: "
                    "দয়া করে সাহায্য করুন! কলেজ স্ট্রিট মোড়ে হাঁটু সমান জল জমেছে, বয়স্ক মানুষ আটকে আছেন।"
                ),
                "blocked_facilities": [],
                "language": "bn",
            },
            {
                "stage": 2,
                "event_title": "Stage 2: Primary Access Road Flooded + Breathing Distress Reported",
                "event_description": (
                    "SIMULATED: Previously passable Central Avenue underpass becomes submerged (waist-deep). "
                    "One stranded resident reports acute breathing difficulty (asthma)."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 2: Water level rising rapidly at College Street & Central Avenue, Kolkata. "
                    "Previously accessible road is now flooded and impassable for standard ambulances. "
                    "Stranded elderly citizen now experiencing acute breathing difficulty and asthma flare-up."
                ),
                "blocked_facilities": [],
                "language": "bn",
            },
            {
                "stage": 3,
                "event_title": "Stage 3: Nearest Facility Entrance Inaccessible",
                "event_description": (
                    "SIMULATED: Ground floor emergency gate at Calcutta Medical College Hospital reports severe waterlogging "
                    "and temporary vehicle blockade. Rescue must reroute to SSKM Hospital (IPGMER) via elevated flyover."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 3: Critical escalation in Kolkata. College Street is submerged, patient has "
                    "severe breathing difficulty, and Calcutta Medical College Hospital emergency approach is now inaccessible "
                    "due to floodwater. Reroute immediately to SSKM Hospital or Salt Lake relief hub."
                ),
                "blocked_facilities": ["Calcutta Medical College Hospital"],
                "language": "en",
            },
            {
                "stage": 4,
                "event_title": "Stage 4: Boat / High-Clearance Rescue Corridors Confirmed",
                "event_description": (
                    "SIMULATED: Disaster response unit confirms high-clearance rescue corridor open via AJC Bose elevated stretch "
                    "to SSKM Hospital. Missing SpO2 reading still requested from bystander."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 4: High-clearance rescue vehicle routed via AJC Bose Road toward SSKM Hospital, Kolkata. "
                    "Patient remains conscious with breathing difficulty (asthma); Calcutta Medical College approach still blocked."
                ),
                "blocked_facilities": ["Calcutta Medical College Hospital"],
                "language": "en",
            },
        ],
    },
    "medical_emergency": {
        "scenario_id": "medical_emergency",
        "title": "Scenario 2: Medical Emergency Amid Severe Rain",
        "subtitle": "Breathing difficulty + messy medical history PDF + heavy rain + uncertain road accessibility",
        "city": "Kolkata",
        "location": LocationInfo(
            address="Bhowanipore / AJC Bose Road, Kolkata",
            city="Kolkata",
            latitude=22.5393,
            longitude=88.3426,
        ),
        "stages": [
            {
                "stage": 1,
                "event_title": "Stage 1: Breathing Difficulty & Medical History PDF Uploaded",
                "event_description": (
                    "SIMULATED: Caregiver reports sudden breathing difficulty at Bhowanipore and uploads a 4-page "
                    "medical history PDF noting COPD, hypertension, and penicillin allergy."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 1: Patient at Bhowanipore, Kolkata experiencing sudden breathing difficulty. "
                    "Uploaded medical history PDF notes: COPD, hypertension, penicillin allergy, regular inhaler use."
                ),
                "blocked_facilities": [],
                "language": "en",
            },
            {
                "stage": 2,
                "event_title": "Stage 2: Heavy Rain Disrupts Local Feeder Roads",
                "event_description": (
                    "SIMULATED: Intense squall causes waterlogging on feeder lanes; ambulance ETA becomes uncertain and SpO2 drops."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 2: Patient at Bhowanipore has worsening breathing difficulty, SpO2 88% reported, "
                    "COPD & penicillin allergy from medical PDF. Heavy rain causing road accessibility uncertainty."
                ),
                "blocked_facilities": [],
                "language": "en",
            },
            {
                "stage": 3,
                "event_title": "Stage 3: Primary Hospital Triage Congested — Alternate Identified",
                "event_description": (
                    "SIMULATED: SSKM emergency bay reports temporary diversion due to power/waterlogging maintenance; "
                    "system dynamically shifts navigation and hospital briefing toward alternate facility."
                ),
                "combined_facilities_note": "SSKM Hospital temporarily diverted",
                "combined_text": (
                    "SIMULATED EVENT STAGE 3: Critical respiratory emergency (COPD, SpO2 88%, penicillin allergy) at Bhowanipore, Kolkata. "
                    "SSKM Hospital Bay temporarily inaccessible; route to Calcutta Medical College Hospital and alert triage about allergy."
                ),
                "blocked_facilities": ["SSKM Hospital"],
                "language": "en",
            },
        ],
    },
    "road_accident": {
        "scenario_id": "road_accident",
        "title": "Scenario 3: High-Impact Road Accident",
        "subtitle": "Accident photo + GPS pin + worsening traffic congestion + trauma facility selection",
        "city": "Bengaluru",
        "location": LocationInfo(
            address="Silk Board Junction, Outer Ring Road, Bengaluru",
            city="Bengaluru",
            latitude=12.9177,
            longitude=77.6238,
        ),
        "stages": [
            {
                "stage": 1,
                "event_title": "Stage 1: Accident Photograph & Location Pin Received",
                "event_description": (
                    "SIMULATED: Commuter uploads collision photo at Silk Board Junction, Bengaluru. "
                    "Initial report indicates 2 vehicles involved, injury count unknown."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 1: Road accident at Silk Board Junction, Bengaluru. "
                    "Accident photograph uploaded. Traffic starting to back up; injury severity unknown."
                ),
                "blocked_facilities": [],
                "language": "en",
            },
            {
                "stage": 2,
                "event_title": "Stage 2: Active Bleeding Reported & Outer Ring Road Gridlocked",
                "event_description": (
                    "SIMULATED: Second bystander reports active bleeding and one passenger pinned in rear seat; "
                    "Outer Ring Road corridor completely gridlocked."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 2: Road accident at Silk Board Junction, Bengaluru escalated to critical. "
                    "Active bleeding reported, 2 injured, heavy Outer Ring Road traffic congestion blocking Manipal Hospital approach."
                ),
                "blocked_facilities": ["Manipal Hospital"],
                "language": "hi",
            },
            {
                "stage": 3,
                "event_title": "Stage 3: Green-Corridor Inner Road Route Activated",
                "event_description": (
                    "SIMULATED: Traffic police clear Koramangala inner lane toward St. John's Medical College Hospital; "
                    "trauma intake briefing & downloadable PDF prepared."
                ),
                "combined_text": (
                    "SIMULATED EVENT STAGE 3: Trauma emergency from Silk Board accident. Two injured with bleeding; "
                    "Manipal Hospital corridor gridlocked; route ambulance via Koramangala inner access to St. John's Medical College Hospital."
                ),
                "blocked_facilities": ["Manipal Hospital"],
                "language": "en",
            },
        ],
    },
}


def list_scenarios() -> List[Dict[str, Any]]:
    return [
        {
            "scenario_id": s["scenario_id"],
            "title": s["title"],
            "subtitle": s["subtitle"],
            "city": s["city"],
            "total_stages": len(s["stages"]),
        }
        for s in SIMULATOR_SCENARIOS.values()
    ]


async def _evaluate_stage(
    scenario: Dict[str, Any],
    stage_def: Dict[str, Any],
    incident_id: str,
    prior_updates: List[IncidentUpdateRecord],
    prior_incident: IncidentRecord | None = None,
) -> tuple[IncidentRecord, RecommendationDiff, str]:
    now = _utc_now_iso()
    location: LocationInfo = scenario["location"]
    blocked = stage_def.get("blocked_facilities", [])

    context_fusion = await gather_context_fusion(
        location=location,
        text_context=stage_def["combined_text"],
        blocked_facility_names=blocked,
        use_live_apis=False,
    )
    extraction, analysis_mode = await analyze_with_gemini(
        combined_text=stage_def["combined_text"],
        language_hint=stage_def.get("language", "en"),
        location=location,
        media_items=[],
        context_fusion=context_fusion,
    )
    evidence, overall_verif = verify_incident_claims(
        extraction=extraction,
        user_text=stage_def["combined_text"],
        extracted_doc_texts=[],
        has_images=True,
        has_audio=(scenario["scenario_id"] == "kolkata_flood"),
        context_fusion=context_fusion,
    )
    actions = generate_actions_for_incident(
        incident_id=incident_id,
        extraction=extraction,
        evidence=evidence,
        context_fusion=context_fusion,
    )

    updates = list(prior_updates) + [
        IncidentUpdateRecord(
            id=str(uuid.uuid4()),
            update_description=f"[SIMULATED] {stage_def['event_title']}: {stage_def['event_description']}",
            source="Chaos Simulator",
            stage_number=stage_def["stage"],
            is_simulated=True,
            created_at=now,
        )
    ]

    incident = IncidentRecord(
        incident_id=incident_id,
        incident_type=extraction.incident_type,
        user_intent=extraction.user_intent,
        description=f"[SIMULATED STAGE {stage_def['stage']}] {stage_def['event_description']}",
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
            user_supplied=[f"SIMULATED Stage {stage_def['stage']} citizen/sensor inputs"],
            ai_extracted=[
                f"Classified as {extraction.incident_type} ({extraction.priority.value.upper()})",
                *extraction.risks[:2],
            ],
            externally_verified=[
                f"{e.claim} ({e.verification_status.value})" for e in evidence[:2]
            ],
            ai_recommendations=[a.action_title for a in actions],
        ),
        language_response=LanguageResponse(
            detected_language=extraction.detected_language,
            original_description=stage_def["combined_text"],
            user_language_summary=extraction.user_language_summary,
            english_briefing=extraction.english_briefing,
        ),
        context_fusion=context_fusion,
        inputs=[
            IncidentInputRecord(
                id=str(uuid.uuid4()),
                input_type="text",
                extracted_text=stage_def["combined_text"],
                original_language=stage_def.get("language", "en"),
                created_at=now,
            )
        ],
        updates=updates,
        analysis_mode=analysis_mode,
        is_simulated=True,
        created_at=prior_incident.created_at if prior_incident else now,
        updated_at=now,
    )

    # Compute Recommendation Diff from prior stage
    diff = RecommendationDiff()
    if prior_incident is None:
        diff.added_actions = [a.action_title for a in actions]
        diff.new_risks = list(incident.risks)
        diff.resolved_or_new_missing_info = list(incident.missing_information)
        reasoning_summary = (
            f"Initial simulation baseline established ({incident.priority.value.upper()} priority). "
            f"Generated {len(actions)} human-approved action cards and flagged {len(incident.missing_information)} missing details."
        )
    else:
        if prior_incident.priority != incident.priority:
            diff.priority_changed = f"{prior_incident.priority.value.upper()} → {incident.priority.value.upper()}"
        prev_titles = {a.action_title for a in prior_incident.recommended_actions}
        diff.added_actions = [a.action_title for a in actions if a.action_title not in prev_titles]
        prev_blocked = {
            f.name
            for f in (prior_incident.context_fusion.nearby_facilities if prior_incident.context_fusion else [])
            if f.status != "operational"
        }
        curr_blocked = {
            f.name
            for f in (incident.context_fusion.nearby_facilities if incident.context_fusion else [])
            if f.status != "operational"
        }
        diff.newly_blocked_facilities = sorted(curr_blocked - prev_blocked)
        prev_risks = set(prior_incident.risks)
        diff.new_risks = [r for r in incident.risks if r not in prev_risks]
        prev_missing = set(prior_incident.missing_information)
        diff.resolved_or_new_missing_info = [m for m in incident.missing_information if m not in prev_missing]

        changes: List[str] = []
        if diff.priority_changed:
            changes.append(f"Priority shifted {diff.priority_changed}")
        if diff.newly_blocked_facilities:
            changes.append(f"Marked inaccessible: {', '.join(diff.newly_blocked_facilities)}")
        if diff.added_actions:
            changes.append(f"Updated action plan with {len(diff.added_actions)} revised recommendation(s)")
        if diff.new_risks:
            changes.append(f"Detected {len(diff.new_risks)} new risk factor(s)")
        reasoning_summary = (
            " | ".join(changes)
            if changes
            else "Re-evaluated incoming telemetry and updated timeline without changing priority tier."
        )

    return incident, diff, reasoning_summary


async def start_simulation(repo: IncidentRepository, scenario_id: str) -> SimulatorSessionResponse:
    if scenario_id not in SIMULATOR_SCENARIOS:
        raise ValueError(f"Unknown scenario_id '{scenario_id}'.")
    scenario = SIMULATOR_SCENARIOS[scenario_id]
    session_id = f"SIM-{uuid.uuid4().hex[:8].upper()}"
    incident_id = f"INC-{session_id}"
    stage_def = scenario["stages"][0]

    incident, diff, reasoning = await _evaluate_stage(
        scenario=scenario,
        stage_def=stage_def,
        incident_id=incident_id,
        prior_updates=[],
        prior_incident=None,
    )
    repo.save_incident(incident)

    timeline = [
        {
            "stage": stage_def["stage"],
            "title": stage_def["event_title"],
            "description": stage_def["event_description"],
            "priority": incident.priority.value,
            "reasoning": reasoning,
            "is_simulated": True,
            "timestamp": incident.updated_at,
        }
    ]
    state = {
        "session_id": session_id,
        "scenario_id": scenario_id,
        "incident_id": incident_id,
        "current_stage": 1,
        "timeline": timeline,
    }
    repo.save_simulator_session(session_id, scenario_id, state)

    return SimulatorSessionResponse(
        session_id=session_id,
        scenario_id=scenario_id,
        scenario_title=scenario["title"],
        current_stage=1,
        total_stages=len(scenario["stages"]),
        is_simulated=True,
        current_event_title=stage_def["event_title"],
        current_event_description=stage_def["event_description"],
        ai_reasoning_summary=reasoning,
        incident=incident,
        recommendation_diff=diff,
        timeline=timeline,
        completed=len(scenario["stages"]) == 1,
    )


async def advance_simulation(repo: IncidentRepository, session_id: str) -> SimulatorSessionResponse:
    state = repo.get_simulator_session(session_id)
    if not state:
        raise KeyError(f"Simulation session '{session_id}' not found.")

    scenario = SIMULATOR_SCENARIOS[state["scenario_id"]]
    next_idx = state["current_stage"]  # 1-based stage == next 0-based index
    if next_idx >= len(scenario["stages"]):
        incident = repo.get_incident(state["incident_id"])
        last_stage = scenario["stages"][-1]
        return SimulatorSessionResponse(
            session_id=session_id,
            scenario_id=scenario["scenario_id"],
            scenario_title=scenario["title"],
            current_stage=len(scenario["stages"]),
            total_stages=len(scenario["stages"]),
            is_simulated=True,
            current_event_title=last_stage["event_title"],
            current_event_description=last_stage["event_description"],
            ai_reasoning_summary="Simulation has reached its final stage. Reset to replay.",
            incident=incident,
            recommendation_diff=RecommendationDiff(),
            timeline=state["timeline"],
            completed=True,
        )

    prior_incident = repo.get_incident(state["incident_id"])
    stage_def = scenario["stages"][next_idx]
    incident, diff, reasoning = await _evaluate_stage(
        scenario=scenario,
        stage_def=stage_def,
        incident_id=state["incident_id"],
        prior_updates=prior_incident.updates if prior_incident else [],
        prior_incident=prior_incident,
    )
    repo.save_incident(incident)

    state["current_stage"] = stage_def["stage"]
    state["timeline"].append(
        {
            "stage": stage_def["stage"],
            "title": stage_def["event_title"],
            "description": stage_def["event_description"],
            "priority": incident.priority.value,
            "reasoning": reasoning,
            "is_simulated": True,
            "timestamp": incident.updated_at,
        }
    )
    repo.save_simulator_session(session_id, state["scenario_id"], state)

    return SimulatorSessionResponse(
        session_id=session_id,
        scenario_id=scenario["scenario_id"],
        scenario_title=scenario["title"],
        current_stage=stage_def["stage"],
        total_stages=len(scenario["stages"]),
        is_simulated=True,
        current_event_title=stage_def["event_title"],
        current_event_description=stage_def["event_description"],
        ai_reasoning_summary=reasoning,
        incident=incident,
        recommendation_diff=diff,
        timeline=state["timeline"],
        completed=stage_def["stage"] >= len(scenario["stages"]),
    )
