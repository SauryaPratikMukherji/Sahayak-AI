"""Action Orchestration Engine with human-in-the-loop approval and PDF report export."""

from datetime import datetime, timezone
from typing import Dict, List, Optional
import uuid

import fitz  # PyMuPDF

from app.models.schemas import (
    ActionApprovalStatus,
    ActionItem,
    ContextFusionBundle,
    EvidenceItem,
    GeminiExtractionSchema,
    IncidentRecord,
    PriorityLevel,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# Valid state transitions enforcing explicit human approval before execution
ALLOWED_TRANSITIONS: Dict[ActionApprovalStatus, set[ActionApprovalStatus]] = {
    ActionApprovalStatus.PROPOSED: {
        ActionApprovalStatus.REVIEWED,
        ActionApprovalStatus.APPROVED,
        ActionApprovalStatus.REJECTED,
        ActionApprovalStatus.PENDING,
    },
    ActionApprovalStatus.REVIEWED: {
        ActionApprovalStatus.APPROVED,
        ActionApprovalStatus.REJECTED,
        ActionApprovalStatus.PENDING,
    },
    ActionApprovalStatus.PENDING: {
        ActionApprovalStatus.REVIEWED,
        ActionApprovalStatus.APPROVED,
        ActionApprovalStatus.REJECTED,
    },
    ActionApprovalStatus.APPROVED: {
        ActionApprovalStatus.EXECUTED,
        ActionApprovalStatus.COMPLETED,
        ActionApprovalStatus.FAILED,
        ActionApprovalStatus.REJECTED,
    },
    ActionApprovalStatus.EXECUTED: {
        ActionApprovalStatus.COMPLETED,
        ActionApprovalStatus.FAILED,
    },
    ActionApprovalStatus.COMPLETED: set(),
    ActionApprovalStatus.REJECTED: {ActionApprovalStatus.PROPOSED},
    ActionApprovalStatus.FAILED: {ActionApprovalStatus.APPROVED, ActionApprovalStatus.PENDING},
}


def generate_actions_for_incident(
    incident_id: str,
    extraction: GeminiExtractionSchema,
    evidence: List[EvidenceItem],
    context_fusion: ContextFusionBundle,
) -> List[ActionItem]:
    """Build structured, evidence-linked, approval-gated action cards."""
    now = _utc_now_iso()
    evidence_refs = [f"[{e.verification_status.value}] {e.claim}" for e in evidence[:4]]
    missing_refs = extraction.missing_information[:3]
    actions: List[ActionItem] = []

    # 1. Emergency Guidance / Briefing (Critical/High priority)
    is_urgent = extraction.priority in (PriorityLevel.critical, PriorityLevel.high)
    actions.append(
        ActionItem(
            id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            incident_id=incident_id,
            action_title="Prepare 112 Emergency Briefing Script",
            action_type="emergency_briefing",
            explanation=(
                "Compiles a concise operator-ready 112 briefing separating verified facts from unverified claims. "
                "Does NOT automatically contact emergency services — user must dial 112 directly."
            ),
            priority=PriorityLevel.critical if is_urgent else PriorityLevel.high,
            reason=extraction.urgency_reason,
            relevant_evidence=evidence_refs,
            required_information=["Exact landmark/location" if not extraction.location.address else f"Location: {extraction.location.address}"],
            approval_status=ActionApprovalStatus.PROPOSED,
            execution_status="awaiting_review",
            requires_human_approval=True,
            result_payload={},
            created_at=now,
            updated_at=now,
        )
    )

    # 2. Route Navigation to Operational Facility
    operational = [f for f in context_fusion.nearby_facilities if f.status == "operational"]
    if operational:
        nearest = sorted(operational, key=lambda f: f.distance_km if f.distance_km is not None else 9999)[0]
        actions.append(
            ActionItem(
                id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
                incident_id=incident_id,
                action_title=f"Open Navigation to {nearest.name}",
                action_type="open_navigation",
                explanation=(
                    f"Prepares turn-by-turn navigation link ({nearest.distance_km} km away). "
                    f"{'SIMULATED demo facility coordinate; verify local road conditions.' if nearest.is_simulated else 'Live facility reference.'}"
                ),
                priority=PriorityLevel.high if is_urgent else PriorityLevel.medium,
                reason="Identifies nearest operational emergency facility avoiding known inaccessible sites.",
                relevant_evidence=evidence_refs,
                required_information=missing_refs,
                approval_status=ActionApprovalStatus.PROPOSED,
                execution_status="awaiting_review",
                requires_human_approval=True,
                result_payload={"navigation_url": nearest.navigation_url, "facility_name": nearest.name},
                created_at=now,
                updated_at=now,
            )
        )

    # 3. Draft Emergency Contact Message
    actions.append(
        ActionItem(
            id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            incident_id=incident_id,
            action_title="Prepare Message for Emergency Contacts",
            action_type="contact_message",
            explanation=(
                "Drafts a multilingual + English status alert for family or responder contacts. "
                "Requires explicit human approval before copying or sending externally."
            ),
            priority=PriorityLevel.high if is_urgent else PriorityLevel.medium,
            reason="Enables rapid family/caregiver coordination without exposing full medical PDFs automatically.",
            relevant_evidence=evidence_refs[:2],
            required_information=["Authorized contact recipient"],
            approval_status=ActionApprovalStatus.PROPOSED,
            execution_status="awaiting_review",
            requires_human_approval=True,
            result_payload={},
            created_at=now,
            updated_at=now,
        )
    )

    # 4. Generate Downloadable PDF Report
    actions.append(
        ActionItem(
            id=f"ACT-{uuid.uuid4().hex[:8].upper()}",
            incident_id=incident_id,
            action_title="Generate Downloadable PDF Incident Report",
            action_type="generate_pdf",
            explanation=(
                "Creates a structured PDF report containing user inputs, extracted medical/environmental context, "
                "Reality Verification status, and safety disclaimers."
            ),
            priority=PriorityLevel.medium,
            reason="Provides hospital intake teams or responders with a clean, portable summary.",
            relevant_evidence=evidence_refs,
            required_information=[],
            approval_status=ActionApprovalStatus.PROPOSED,
            execution_status="awaiting_review",
            requires_human_approval=True,
            result_payload={"pdf_endpoint": f"/api/incidents/{incident_id}/report.pdf"},
            created_at=now,
            updated_at=now,
        )
    )

    return actions


def transition_action(
    action: ActionItem,
    target_status: ActionApprovalStatus,
    incident: Optional[IncidentRecord] = None,
    reviewer_note: Optional[str] = None,
    recipient: Optional[str] = None,
) -> ActionItem:
    """Apply validated state transition and execute supported non-fabricated actions when approved."""
    if target_status == action.approval_status:
        return action

    allowed = ALLOWED_TRANSITIONS.get(action.approval_status, set())
    if target_status not in allowed:
        raise ValueError(
            f"Invalid action transition from {action.approval_status.value} to {target_status.value}."
        )

    now = _utc_now_iso()
    updated = action.model_copy(deep=True)
    updated.approval_status = target_status
    updated.updated_at = now
    if reviewer_note:
        updated.result_payload["reviewer_note"] = reviewer_note

    if target_status == ActionApprovalStatus.REVIEWED:
        updated.execution_status = "reviewed_by_human"
    elif target_status == ActionApprovalStatus.APPROVED:
        updated.execution_status = "approved_ready_to_execute"
    elif target_status == ActionApprovalStatus.REJECTED:
        updated.execution_status = "rejected_by_human"
    elif target_status == ActionApprovalStatus.EXECUTED:
        # Execute only safe, honest, verifiable local outputs — never pretend 112 dispatch occurred
        payload = dict(updated.result_payload)
        loc_text = (
            incident.location.address
            if incident and incident.location.address
            else "Location unconfirmed — ask caller"
        )
        if updated.action_type == "emergency_briefing" and incident:
            payload["briefing_text"] = (
                f"SAHAYAK AI 112 BRIEFING ({incident.incident_id}) | PRIORITY: {incident.priority.value.upper()}\n"
                f"Type: {incident.incident_type}\n"
                f"Location: {loc_text}\n"
                f"Summary: {incident.language_response.english_briefing or incident.description}\n"
                f"Verification: {incident.verification_status.value}\n"
                "NOTE: Generated for human operator use. Dial 112 directly if urgent."
            )
        elif updated.action_type == "contact_message" and incident:
            payload["recipient"] = recipient or "Authorized Emergency Contact"
            payload["draft_message"] = (
                f"[SAHAYAK AI Alert - {incident.priority.value.upper()}] "
                f"Incident {incident.incident_id} at {loc_text}. "
                f"Situation: {incident.language_response.english_briefing or incident.description[:180]}. "
                "Please confirm contact and call 112 if immediate medical/rescue support is needed."
            )
        elif updated.action_type == "generate_pdf" and incident:
            payload["pdf_endpoint"] = f"/api/incidents/{incident.incident_id}/report.pdf"
            payload["ready"] = True
        elif updated.action_type == "open_navigation":
            payload["ready"] = True

        payload["executed_at"] = now
        updated.result_payload = payload
        updated.approval_status = ActionApprovalStatus.COMPLETED
        updated.execution_status = "completed_successfully"

    return updated


def build_incident_pdf_bytes(incident: IncidentRecord) -> bytes:
    """Render a clean, structured, downloadable PDF incident briefing using PyMuPDF."""
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4
    y = 44

    def write_line(text: str, size: int = 10, bold: bool = False, color=(0.12, 0.16, 0.24), indent: int = 40):
        nonlocal page, y
        if y > 780:
            page = doc.new_page(width=595, height=842)
            y = 44
        fontname = "helv"
        # Wrap long lines cleanly
        max_chars = max(40, int((520 - indent) / (size * 0.52)))
        words = text.split()
        lines = []
        curr = ""
        for w in words:
            if len(curr) + len(w) + 1 <= max_chars:
                curr = f"{curr} {w}".strip()
            else:
                if curr:
                    lines.append(curr)
                curr = w
        if curr:
            lines.append(curr)
        if not lines:
            lines = [""]
        for ln in lines:
            if y > 790:
                page = doc.new_page(width=595, height=842)
                y = 44
            page.insert_text((indent, y), ln, fontsize=size, fontname=fontname, color=color)
            y += size + 5

    write_line("SAHAYAK AI — EMERGENCY INTELLIGENCE & ACTION BRIEFING", size=14, color=(0.02, 0.35, 0.65))
    write_line(
        f"Incident ID: {incident.incident_id}  |  Priority: {incident.priority.value.upper()}  |  Verification: {incident.verification_status.value.upper()}",
        size=10,
    )
    if incident.is_simulated:
        write_line("SIMULATION NOTICE: This record contains SIMULATED demonstration data.", size=10, color=(0.75, 0.35, 0.05))
    write_line(f"Safety Notice: {incident.safety_notice}", size=9, color=(0.65, 0.1, 0.1))
    y += 6

    write_line("1. STRUCTURED SITUATION SUMMARY", size=11, color=(0.02, 0.35, 0.65))
    write_line(f"Type: {incident.incident_type} | Intent: {incident.user_intent}", size=10)
    write_line(f"Location: {incident.location.address or 'Unconfirmed'} (Lat: {incident.location.latitude}, Lon: {incident.location.longitude})", size=10)
    write_line(f"Urgency Reason: {incident.urgency_reason}", size=10)
    write_line(f"English Briefing: {incident.language_response.english_briefing or incident.description}", size=10)
    y += 6

    write_line("2. MEDICAL & ENVIRONMENTAL CONTEXT", size=11, color=(0.02, 0.35, 0.65))
    for item in incident.medical_context or ["No medical context extracted."]:
        write_line(f"- [Medical] {item}", size=9, indent=50)
    for item in incident.environmental_context or ["No environmental context extracted."]:
        write_line(f"- [Environment] {item}", size=9, indent=50)
    y += 6

    write_line("3. REALITY VERIFICATION EVIDENCE", size=11, color=(0.02, 0.35, 0.65))
    for ev in incident.evidence:
        sim_tag = " [SIMULATED]" if ev.is_simulated else ""
        write_line(f"- [{ev.verification_status.value}]{sim_tag} {ev.claim} (Source: {ev.source})", size=9, indent=50)
        write_line(f"  Reason: {ev.reliability_explanation}", size=8, color=(0.35, 0.4, 0.48), indent=58)
    y += 6

    write_line("4. MISSING INFORMATION & RISKS", size=11, color=(0.02, 0.35, 0.65))
    for m in incident.missing_information or ["None flagged."]:
        write_line(f"- Missing: {m}", size=9, indent=50)
    for r in incident.risks or ["None flagged."]:
        write_line(f"- Risk: {r}", size=9, indent=50)
    y += 6

    write_line("5. RECOMMENDED ACTIONS (HUMAN-APPROVAL GATED)", size=11, color=(0.02, 0.35, 0.65))
    for act in incident.recommended_actions:
        write_line(f"- [{act.approval_status.value}] {act.action_title} ({act.priority.value.upper()})", size=9, indent=50)
        write_line(f"  {act.explanation}", size=8, color=(0.35, 0.4, 0.48), indent=58)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
