"""Persistence layer supporting Supabase PostgreSQL (primary when configured) with SQLite fallback."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional
import uuid

import httpx

from app.core.config import get_settings
from app.models.schemas import (
    ActionApprovalStatus,
    ActionItem,
    ClaimVerificationStatus,
    ContextFusionBundle,
    EvidenceItem,
    FacilityInfo,
    IncidentInputRecord,
    IncidentRecord,
    IncidentStatus,
    IncidentUpdateRecord,
    LanguageResponse,
    LocationInfo,
    NewsContextItem,
    OverallVerificationStatus,
    PriorityLevel,
    SourceAttribution,
    WeatherContext,
)


class IncidentRepository:
    """Repository using Supabase PostgreSQL REST API when configured, or local SQLite fallback."""

    def __init__(self, db_path: Optional[str] = None):
        settings = get_settings()
        self.db_path = Path(db_path or settings.database_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # Allow unit tests passing an explicit tmp db_path to stay isolated on SQLite
        self._force_sqlite = db_path is not None
        self._init_sqlite_schema()
        self.seed_demo_data_if_empty()

    @property
    def use_supabase(self) -> bool:
        if self._force_sqlite:
            return False
        settings = get_settings()
        return settings.has_supabase

    def _sb_headers(self, prefer: Optional[str] = None) -> Dict[str, str]:
        settings = get_settings()
        key = settings.supabase_service_key
        headers = {
            "apikey": key,
            "Content-Type": "application/json",
        }
        # Legacy JWT service_role keys require Bearer auth; new sb_secret_ keys authenticate via apikey header alone
        if not key.startswith("sb_"):
            headers["Authorization"] = f"Bearer {key}"
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _sb_url(self, table_or_path: str) -> str:
        settings = get_settings()
        return f"{settings.supabase_url.rstrip('/')}/rest/v1/{table_or_path}"

    def _connect_sqlite(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_sqlite_schema(self) -> None:
        with self._connect_sqlite() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    id TEXT PRIMARY KEY,
                    incident_type TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    verification_status TEXT NOT NULL,
                    is_simulated INTEGER NOT NULL DEFAULT 0,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS actions_index (
                    id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
                    approval_status TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS simulator_sessions (
                    session_id TEXT PRIMARY KEY,
                    scenario_id TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def upload_media_file(self, safe_filename: str, raw_bytes: bytes, mime_type: str) -> Optional[str]:
        """Upload media to Supabase Storage bucket when configured; returns storage path or None."""
        if not self.use_supabase:
            return None
        settings = get_settings()
        key = settings.supabase_service_key
        url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{settings.supabase_storage_bucket}/{safe_filename}"
        headers = {
            "apikey": key,
            "Content-Type": mime_type or "application/octet-stream",
            "x-upsert": "true",
        }
        if not key.startswith("sb_"):
            headers["Authorization"] = f"Bearer {key}"
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(url, headers=headers, content=raw_bytes)
                if resp.status_code in (200, 201):
                    return f"supabase://{settings.supabase_storage_bucket}/{safe_filename}"
        except Exception:
            pass
        return None

    def _save_to_supabase(self, incident: IncidentRecord) -> bool:
        """Persist normalized incident + child tables to Supabase PostgreSQL via PostgREST."""
        if not self.use_supabase:
            return False

        incident_row = {
            "id": incident.incident_id,
            "incident_type": incident.incident_type,
            "user_intent": incident.user_intent,
            "description": incident.description,
            "original_description": incident.language_response.original_description,
            "original_language": incident.language_response.detected_language,
            "location": incident.location.model_dump(),
            "priority": incident.priority.value,
            "urgency_reason": incident.urgency_reason,
            "status": incident.status.value,
            "verification_status": incident.verification_status.value,
            "medical_context": incident.medical_context,
            "environmental_context": incident.environmental_context,
            "risks": incident.risks,
            "missing_information": incident.missing_information,
            "clarification_questions": incident.clarification_questions,
            "source_attribution": incident.source_attribution.model_dump(),
            "language_response": incident.language_response.model_dump(),
            "context_fusion": incident.context_fusion.model_dump() if incident.context_fusion else None,
            "processing_stages": incident.processing_stages,
            "safety_notice": incident.safety_notice,
            "requires_human_approval": incident.requires_human_approval,
            "analysis_mode": incident.analysis_mode,
            "is_simulated": incident.is_simulated,
            "created_at": incident.created_at,
            "updated_at": incident.updated_at,
        }

        try:
            with httpx.Client(timeout=6.0) as client:
                r = client.post(
                    self._sb_url("incidents"),
                    headers=self._sb_headers("resolution=merge-duplicates"),
                    json=incident_row,
                )
                if r.status_code not in (200, 201, 204):
                    return False

                # Replace child rows atomically per incident
                for child_table in ("incident_inputs", "evidence", "actions", "incident_updates"):
                    client.delete(
                        self._sb_url(child_table),
                        headers=self._sb_headers(),
                        params={"incident_id": f"eq.{incident.incident_id}"},
                    )

                if incident.inputs:
                    input_rows = [
                        {
                            "id": inp.id if self._is_uuid(inp.id) else str(uuid.uuid4()),
                            "incident_id": incident.incident_id,
                            "input_type": inp.input_type if inp.input_type in ("voice", "image", "document", "text") else "text",
                            "file_url": inp.file_url,
                            "file_name": inp.file_name,
                            "mime_type": inp.mime_type,
                            "extracted_text": inp.extracted_text,
                            "original_language": inp.original_language,
                            "created_at": inp.created_at,
                        }
                        for inp in incident.inputs
                    ]
                    client.post(self._sb_url("incident_inputs"), headers=self._sb_headers(), json=input_rows)

                if incident.evidence:
                    ev_rows = [
                        {
                            "id": ev.id if self._is_uuid(ev.id) else str(uuid.uuid4()),
                            "incident_id": incident.incident_id,
                            "claim": ev.claim,
                            "source": ev.source,
                            "source_type": ev.source_type,
                            "verification_status": ev.verification_status.value,
                            "explanation": ev.reliability_explanation,
                            "is_simulated": ev.is_simulated,
                            "timestamp": ev.timestamp,
                        }
                        for ev in incident.evidence
                    ]
                    client.post(self._sb_url("evidence"), headers=self._sb_headers(), json=ev_rows)

                if incident.recommended_actions:
                    act_rows = [
                        {
                            "id": act.id,
                            "incident_id": incident.incident_id,
                            "action_title": act.action_title,
                            "action_type": act.action_type,
                            "description": act.explanation,
                            "priority": act.priority.value,
                            "reason": act.reason,
                            "relevant_evidence": act.relevant_evidence,
                            "required_information": act.required_information,
                            "approval_status": act.approval_status.value,
                            "execution_status": act.execution_status,
                            "requires_human_approval": act.requires_human_approval,
                            "result_payload": act.result_payload,
                            "created_at": act.created_at,
                            "updated_at": act.updated_at,
                        }
                        for act in incident.recommended_actions
                    ]
                    client.post(
                        self._sb_url("actions"),
                        headers=self._sb_headers("resolution=merge-duplicates"),
                        json=act_rows,
                    )

                if incident.updates:
                    upd_rows = [
                        {
                            "id": upd.id if self._is_uuid(upd.id) else str(uuid.uuid4()),
                            "incident_id": incident.incident_id,
                            "update_description": upd.update_description,
                            "source": upd.source,
                            "stage_number": upd.stage_number,
                            "is_simulated": upd.is_simulated,
                            "created_at": upd.created_at,
                        }
                        for upd in incident.updates
                    ]
                    client.post(self._sb_url("incident_updates"), headers=self._sb_headers(), json=upd_rows)

                return True
        except Exception:
            return False

    @staticmethod
    def _is_uuid(val: Optional[str]) -> bool:
        if not val:
            return False
        try:
            uuid.UUID(val)
            return True
        except Exception:
            return False

    def _hydrate_supabase_row(self, row: Dict[str, Any]) -> IncidentRecord:
        """Assemble a full IncidentRecord from Supabase parent + embedded child rows."""
        inputs = [
            IncidentInputRecord(
                id=str(i.get("id")),
                input_type=i.get("input_type", "text"),
                file_name=i.get("file_name"),
                file_url=i.get("file_url"),
                mime_type=i.get("mime_type"),
                extracted_text=i.get("extracted_text") or "",
                original_language=i.get("original_language") or "en",
                created_at=i.get("created_at") or row["created_at"],
            )
            for i in (row.get("incident_inputs") or [])
        ]
        evidence = [
            EvidenceItem(
                id=str(e.get("id")),
                claim=e["claim"],
                source=e["source"],
                source_type=e["source_type"],
                verification_status=ClaimVerificationStatus(e["verification_status"]),
                timestamp=e["timestamp"],
                reliability_explanation=e["explanation"],
                is_simulated=bool(e.get("is_simulated", False)),
            )
            for e in (row.get("evidence") or [])
        ]
        actions = [
            ActionItem(
                id=a["id"],
                incident_id=a["incident_id"],
                action_title=a["action_title"],
                action_type=a.get("action_type", "general"),
                explanation=a["description"],
                priority=PriorityLevel(a["priority"]),
                reason=a["reason"],
                relevant_evidence=a.get("relevant_evidence") or [],
                required_information=a.get("required_information") or [],
                approval_status=ActionApprovalStatus(a["approval_status"]),
                execution_status=a.get("execution_status", "pending"),
                requires_human_approval=bool(a.get("requires_human_approval", True)),
                result_payload=a.get("result_payload") or {},
                created_at=a["created_at"],
                updated_at=a["updated_at"],
            )
            for a in (row.get("actions") or [])
        ]
        updates = [
            IncidentUpdateRecord(
                id=str(u.get("id")),
                update_description=u["update_description"],
                source=u["source"],
                stage_number=u.get("stage_number"),
                is_simulated=bool(u.get("is_simulated", False)),
                created_at=u["created_at"],
            )
            for u in (row.get("incident_updates") or [])
        ]

        ctx_raw = row.get("context_fusion")
        context_fusion = ContextFusionBundle.model_validate(ctx_raw) if ctx_raw else None

        return IncidentRecord(
            incident_id=row["id"],
            incident_type=row["incident_type"],
            user_intent=row["user_intent"],
            description=row["description"],
            location=LocationInfo.model_validate(row.get("location") or {}),
            priority=PriorityLevel(row["priority"]),
            urgency_reason=row["urgency_reason"],
            status=IncidentStatus(row.get("status", "active")),
            medical_context=row.get("medical_context") or [],
            environmental_context=row.get("environmental_context") or [],
            risks=row.get("risks") or [],
            missing_information=row.get("missing_information") or [],
            clarification_questions=row.get("clarification_questions") or [],
            evidence=evidence,
            verification_status=OverallVerificationStatus(row.get("verification_status", "unverified")),
            recommended_actions=actions,
            requires_human_approval=bool(row.get("requires_human_approval", True)),
            source_attribution=SourceAttribution.model_validate(row.get("source_attribution") or {}),
            language_response=LanguageResponse.model_validate(row.get("language_response") or {}),
            context_fusion=context_fusion,
            inputs=inputs,
            updates=updates,
            safety_notice=row.get("safety_notice")
            or "AI-assisted triage only — not a medical diagnosis or automated emergency dispatch. For life-threatening emergencies in India, call 112 immediately.",
            analysis_mode=row.get("analysis_mode", "demo_fallback"),
            processing_stages=row.get("processing_stages") or [],
            is_simulated=bool(row.get("is_simulated", False)),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def save_incident(self, incident: IncidentRecord) -> IncidentRecord:
        # Always persist locally to SQLite as fast cache/fallback, and write to Supabase when configured
        with self._connect_sqlite() as conn:
            conn.execute(
                """
                INSERT INTO incidents (id, incident_type, priority, status, verification_status, is_simulated, payload_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    incident_type = excluded.incident_type,
                    priority = excluded.priority,
                    status = excluded.status,
                    verification_status = excluded.verification_status,
                    is_simulated = excluded.is_simulated,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (
                    incident.incident_id,
                    incident.incident_type,
                    incident.priority.value,
                    incident.status.value,
                    incident.verification_status.value,
                    1 if incident.is_simulated else 0,
                    incident.model_dump_json(),
                    incident.created_at,
                    incident.updated_at,
                ),
            )
            conn.execute("DELETE FROM actions_index WHERE incident_id = ?", (incident.incident_id,))
            for act in incident.recommended_actions:
                conn.execute(
                    "INSERT INTO actions_index (id, incident_id, approval_status, updated_at) VALUES (?, ?, ?, ?)",
                    (act.id, incident.incident_id, act.approval_status.value, act.updated_at),
                )
        self._save_to_supabase(incident)
        return incident

    def get_incident(self, incident_id: str) -> Optional[IncidentRecord]:
        if self.use_supabase:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.get(
                        self._sb_url("incidents"),
                        headers=self._sb_headers(),
                        params={
                            "id": f"eq.{incident_id}",
                            "select": "*,incident_inputs(*),evidence(*),actions(*),incident_updates(*)",
                        },
                    )
                    if resp.status_code == 200 and resp.json():
                        return self._hydrate_supabase_row(resp.json()[0])
            except Exception:
                pass

        with self._connect_sqlite() as conn:
            row = conn.execute("SELECT payload_json FROM incidents WHERE id = ?", (incident_id,)).fetchone()
            if not row:
                return None
            return IncidentRecord.model_validate_json(row["payload_json"])

    def list_incidents(
        self,
        search: Optional[str] = None,
        priority: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[IncidentRecord]:
        results: Optional[List[IncidentRecord]] = None

        if self.use_supabase:
            try:
                params: Dict[str, str] = {
                    "select": "*,incident_inputs(*),evidence(*),actions(*),incident_updates(*)",
                    "order": "updated_at.desc",
                }
                if priority and priority != "all":
                    params["priority"] = f"eq.{priority}"
                if status and status != "all":
                    params["status"] = f"eq.{status}"
                with httpx.Client(timeout=6.0) as client:
                    resp = client.get(self._sb_url("incidents"), headers=self._sb_headers(), params=params)
                    if resp.status_code == 200:
                        results = [self._hydrate_supabase_row(r) for r in resp.json()]
            except Exception:
                results = None

        if results is None:
            query = "SELECT payload_json FROM incidents WHERE 1=1"
            sql_params: List[Any] = []
            if priority and priority != "all":
                query += " AND priority = ?"
                sql_params.append(priority)
            if status and status != "all":
                query += " AND status = ?"
                sql_params.append(status)
            query += " ORDER BY updated_at DESC"
            with self._connect_sqlite() as conn:
                rows = conn.execute(query, sql_params).fetchall()
            results = [IncidentRecord.model_validate_json(r["payload_json"]) for r in rows]

        if search:
            q = search.lower().strip()
            results = [
                inc
                for inc in results
                if q in inc.incident_id.lower()
                or q in inc.incident_type.lower()
                or q in inc.description.lower()
                or q in (inc.location.address or "").lower()
                or q in (inc.location.city or "").lower()
            ]
        return results

    def find_action(self, action_id: str) -> Optional[tuple[IncidentRecord, ActionItem]]:
        if self.use_supabase:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.get(
                        self._sb_url("actions"),
                        headers=self._sb_headers(),
                        params={"id": f"eq.{action_id}", "select": "incident_id"},
                    )
                    if resp.status_code == 200 and resp.json():
                        inc = self.get_incident(resp.json()[0]["incident_id"])
                        if inc:
                            for act in inc.recommended_actions:
                                if act.id == action_id:
                                    return inc, act
            except Exception:
                pass

        with self._connect_sqlite() as conn:
            row = conn.execute("SELECT incident_id FROM actions_index WHERE id = ?", (action_id,)).fetchone()
            if not row:
                return None
            incident = self.get_incident(row["incident_id"])
            if not incident:
                return None
            for act in incident.recommended_actions:
                if act.id == action_id:
                    return incident, act
        return None

    def save_simulator_session(self, session_id: str, scenario_id: str, state: Dict[str, Any]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect_sqlite() as conn:
            conn.execute(
                """
                INSERT INTO simulator_sessions (session_id, scenario_id, state_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    scenario_id = excluded.scenario_id,
                    state_json = excluded.state_json,
                    updated_at = excluded.updated_at
                """,
                (session_id, scenario_id, json.dumps(state), now),
            )
        if self.use_supabase:
            try:
                with httpx.Client(timeout=5.0) as client:
                    client.post(
                        self._sb_url("simulator_sessions"),
                        headers=self._sb_headers("resolution=merge-duplicates"),
                        json={
                            "session_id": session_id,
                            "scenario_id": scenario_id,
                            "state_json": state,
                            "updated_at": now,
                        },
                    )
            except Exception:
                pass

    def get_simulator_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        if self.use_supabase:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.get(
                        self._sb_url("simulator_sessions"),
                        headers=self._sb_headers(),
                        params={"session_id": f"eq.{session_id}", "select": "state_json"},
                    )
                    if resp.status_code == 200 and resp.json():
                        return resp.json()[0]["state_json"]
            except Exception:
                pass

        with self._connect_sqlite() as conn:
            row = conn.execute(
                "SELECT state_json FROM simulator_sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            return json.loads(row["state_json"]) if row else None

    def delete_simulator_session(self, session_id: str) -> None:
        with self._connect_sqlite() as conn:
            conn.execute("DELETE FROM simulator_sessions WHERE session_id = ?", (session_id,))
        if self.use_supabase:
            try:
                with httpx.Client(timeout=5.0) as client:
                    client.delete(
                        self._sb_url("simulator_sessions"),
                        headers=self._sb_headers(),
                        params={"session_id": f"eq.{session_id}"},
                    )
            except Exception:
                pass

    def seed_demo_data_if_empty(self) -> None:
        if self.use_supabase:
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.get(
                        self._sb_url("incidents"),
                        headers=self._sb_headers(),
                        params={"select": "id", "limit": "1"},
                    )
                    if resp.status_code == 200 and len(resp.json()) > 0:
                        return
            except Exception:
                pass

        with self._connect_sqlite() as conn:
            count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
            if count > 0 and not self.use_supabase:
                return

        now = datetime.now(timezone.utc)
        t1 = (now - timedelta(minutes=38)).isoformat()
        t2 = (now - timedelta(hours=2)).isoformat()
        t3 = (now - timedelta(hours=5)).isoformat()
        t4 = (now - timedelta(days=1)).isoformat()

        demo_incidents = [
            IncidentRecord(
                incident_id="INC-DEMO-101",
                incident_type="medical_and_flood_emergency",
                user_intent="request_urgent_medical_and_evacuation_assistance",
                description="SIMULATED DEMO: Elderly asthma patient experiencing breathing difficulty near College Street, Kolkata amid waist-deep waterlogging blocking normal road access.",
                location=LocationInfo(
                    address="College Street Crossing, Kolkata",
                    city="Kolkata",
                    latitude=22.5745,
                    longitude=88.3627,
                ),
                priority=PriorityLevel.critical,
                urgency_reason="Acute respiratory distress reported alongside flood-blocked ambulance corridor.",
                status=IncidentStatus.active,
                medical_context=[
                    "History of moderate persistent asthma (extracted from simulated medical PDF)",
                    "Prescribed Budesonide/Formoterol inhaler & Salbutamol rescue nebulizer",
                    "Acute breathing difficulty reported in Bengali voice clip",
                ],
                environmental_context=[
                    "[SIMULATED] Kolkata rainfall: 68.5 mm/hr, Orange waterlogging alert",
                    "[SIMULATED] College Street & Central Avenue under knee-to-waist waterlogging",
                ],
                risks=[
                    "Hypoxia escalation risk if rescue inhaler or oxygen support is delayed.",
                    "Ambulance access delayed on flooded College Street stretch.",
                ],
                missing_information=["Current SpO2 reading", "Exact floor/building access details"],
                clarification_questions=[
                    "Is the patient able to speak in full sentences, and is a rescue inhaler currently available?",
                    "Which floor is the patient on, and can they reach the main road junction safely?",
                ],
                evidence=[
                    EvidenceItem(
                        id=str(uuid.uuid4()),
                        claim="Acute breathing difficulty reported in Bengali voice input",
                        source="Bengali Voice Transcript (SIMULATED)",
                        source_type="user_supplied",
                        verification_status=ClaimVerificationStatus.UNVERIFIED,
                        timestamp=t1,
                        reliability_explanation="Direct citizen voice report; requires responder/medical confirmation.",
                        is_simulated=True,
                    ),
                    EvidenceItem(
                        id=str(uuid.uuid4()),
                        claim="Asthma diagnosis & Salbutamol prescription in uploaded medical PDF",
                        source="Medical History PDF Extract (SIMULATED)",
                        source_type="document_extract",
                        verification_status=ClaimVerificationStatus.VERIFIED,
                        timestamp=t1,
                        reliability_explanation="Extracted directly from uploaded clinical summary document (simulated sample).",
                        is_simulated=True,
                    ),
                    EvidenceItem(
                        id=str(uuid.uuid4()),
                        claim="Severe rainfall (68.5 mm/hr) & Central Kolkata waterlogging",
                        source="SAHAYAK Demo Weather & Civic Feed (SIMULATED)",
                        source_type="simulated_feed",
                        verification_status=ClaimVerificationStatus.UNVERIFIED,
                        timestamp=t1,
                        reliability_explanation="Corroborated by SIMULATED civic weather feed; live API not connected.",
                        is_simulated=True,
                    ),
                ],
                verification_status=OverallVerificationStatus.partially_verified,
                recommended_actions=[
                    ActionItem(
                        id="ACT-101-1",
                        incident_id="INC-DEMO-101",
                        action_title="Prepare 112 Emergency Briefing Script",
                        action_type="emergency_briefing",
                        explanation="Generates structured Bengali-to-English medical + flood access summary for 112 operator.",
                        priority=PriorityLevel.critical,
                        reason="Critical respiratory distress in flood zone.",
                        relevant_evidence=["Asthma PDF extract", "Bengali voice report"],
                        required_information=["Current SpO2 reading"],
                        approval_status=ActionApprovalStatus.REVIEWED,
                        execution_status="reviewed_by_human",
                        requires_human_approval=True,
                        result_payload={},
                        created_at=t1,
                        updated_at=t1,
                    ),
                    ActionItem(
                        id="ACT-101-2",
                        incident_id="INC-DEMO-101",
                        action_title="Open Navigation to Calcutta Medical College Hospital — Demo Reference",
                        action_type="open_navigation",
                        explanation="Nearest emergency facility (0.18 km) via elevated side access; verify street water level.",
                        priority=PriorityLevel.high,
                        reason="Closest operational emergency hospital in demo reference set.",
                        relevant_evidence=["Kolkata Demo Facility Coordinates"],
                        required_information=[],
                        approval_status=ActionApprovalStatus.PROPOSED,
                        execution_status="awaiting_review",
                        requires_human_approval=True,
                        result_payload={
                            "navigation_url": "https://www.google.com/maps/dir/?api=1&destination=22.5745,88.3627"
                        },
                        created_at=t1,
                        updated_at=t1,
                    ),
                ],
                source_attribution=SourceAttribution(
                    user_supplied=["Bengali voice message: breathing difficulty at College Street", "Waterlogging photograph"],
                    ai_extracted=["Incident classified as medical_and_flood_emergency (Critical)", "Asthma & inhaler dependency extracted"],
                    externally_verified=["Medical PDF record extracted (simulated clinical sample)"],
                    ai_recommendations=["Dial 112 immediately", "Prepare hospital intake PDF & elevated route guidance"],
                ),
                language_response=LanguageResponse(
                    detected_language="bn",
                    original_description="দয়া করে সাহায্য করুন! কলেজ স্ট্রিট মোড়ে হাঁটু সমান জল জমেছে, আমার বাবার শ্বাসকষ্ট হচ্ছে।",
                    user_language_summary="জরুরি সতর্কতা (CRITICAL): শ্বাসকষ্ট ও জলজমার তথ্য শনাক্ত হয়েছে। অবিলম্বে ১১২ (112) নম্বরে কল করুন।",
                    english_briefing="Critical medical + urban flood incident near College Street, Kolkata. Elderly patient with asthma history experiencing acute breathing distress.",
                ),
                context_fusion=ContextFusionBundle(
                    weather=WeatherContext(
                        city="Kolkata",
                        condition="Heavy Monsoon Thunderstorm (SIMULATED)",
                        temperature_c=27.4,
                        rainfall_mm_hr=68.5,
                        humidity_pct=94,
                        alert="ORANGE ALERT (SIMULATED): Severe urban waterlogging risk.",
                        source="SAHAYAK Demo Weather Feed (SIMULATED)",
                        is_simulated=True,
                        timestamp=t1,
                    ),
                    nearby_facilities=[
                        FacilityInfo(
                            name="Calcutta Medical College Hospital — Demo Reference",
                            facility_type="Emergency Hospital",
                            address="88 College Street, Kolkata",
                            latitude=22.5745,
                            longitude=88.3627,
                            distance_km=0.18,
                            status="operational",
                            navigation_url="https://www.google.com/maps/dir/?api=1&destination=22.5745,88.3627",
                            is_simulated=True,
                        ),
                        FacilityInfo(
                            name="SSKM Hospital (IPGMER) — Demo Reference",
                            facility_type="Emergency Hospital",
                            address="244 AJC Bose Road, Kolkata",
                            latitude=22.5393,
                            longitude=88.3426,
                            distance_km=4.42,
                            status="operational",
                            navigation_url="https://www.google.com/maps/dir/?api=1&destination=22.5393,88.3426",
                            is_simulated=True,
                        ),
                    ],
                    news_reports=[
                        NewsContextItem(
                            headline="Simulated Civic Advisory: Heavy waterlogging reported along Central Avenue & College Street",
                            source="SAHAYAK Demo Civic Feed (SIMULATED)",
                            published_at=t1,
                            corroboration_status="Corroborates flood reports",
                            is_simulated=True,
                        )
                    ],
                    route_advisory="SIMULATED ADVISORY: Avoid Central Avenue underpasses.",
                    is_simulated=True,
                ),
                inputs=[
                    IncidentInputRecord(
                        id=str(uuid.uuid4()),
                        input_type="voice",
                        file_name="bengali_caller_sample.webm",
                        extracted_text="দয়া করে সাহায্য করুন! কলেজ স্ট্রিট মোড়ে হাঁটু সমান জল জমেছে, আমার বাবার শ্বাসকষ্ট হচ্ছে।",
                        original_language="bn",
                        created_at=t1,
                    ),
                    IncidentInputRecord(
                        id=str(uuid.uuid4()),
                        input_type="document",
                        file_name="patient_medical_history_sample.pdf",
                        extracted_text="Patient Age: 67 | History: Moderate Persistent Asthma, Hypertension | Rescue: Salbutamol Nebulizer.",
                        original_language="en",
                        created_at=t1,
                    ),
                ],
                updates=[
                    IncidentUpdateRecord(
                        id=str(uuid.uuid4()),
                        update_description="Initial multimodal analysis completed from Bengali voice + Medical PDF (SIMULATED DEMO).",
                        source="SAHAYAK Intelligence Engine",
                        is_simulated=True,
                        created_at=t1,
                    )
                ],
                analysis_mode="demo_fallback",
                is_simulated=True,
                created_at=t1,
                updated_at=t1,
            ),
            IncidentRecord(
                incident_id="INC-DEMO-102",
                incident_type="road_accident",
                user_intent="request_trauma_response_and_route_clearance",
                description="SIMULATED DEMO: Two-vehicle collision near Silk Board Junction, Bengaluru with severe traffic gridlock delaying emergency vehicle movement.",
                location=LocationInfo(
                    address="Silk Board Junction, Outer Ring Road, Bengaluru",
                    city="Bengaluru",
                    latitude=12.9177,
                    longitude=77.6238,
                ),
                priority=PriorityLevel.high,
                urgency_reason="Reported multi-vehicle collision at major arterial bottleneck with potential injuries.",
                status=IncidentStatus.active,
                medical_context=["Possible blunt trauma / orthopedic injury (unconfirmed count)"],
                environmental_context=["[SIMULATED] Heavy evening rain (34 mm/hr) & Silk Board gridlock"],
                risks=["Secondary rear-end collision risk due to wet tarmac and low visibility."],
                missing_information=["Number of injured persons", "Whether ambulance is already en route"],
                clarification_questions=["How many individuals appear injured, and is anyone trapped inside a vehicle?"],
                evidence=[
                    EvidenceItem(
                        id=str(uuid.uuid4()),
                        claim="Collision photo and Hindi caller report at Silk Board",
                        source="User Upload (SIMULATED)",
                        source_type="user_supplied",
                        verification_status=ClaimVerificationStatus.UNVERIFIED,
                        timestamp=t2,
                        reliability_explanation="Reported by bystander; traffic police confirmation pending.",
                        is_simulated=True,
                    ),
                    EvidenceItem(
                        id=str(uuid.uuid4()),
                        claim="Severe congestion along Outer Ring Road Bellandur/Silk Board corridor",
                        source="SAHAYAK Demo Traffic Feed (SIMULATED)",
                        source_type="simulated_feed",
                        verification_status=ClaimVerificationStatus.UNVERIFIED,
                        timestamp=t2,
                        reliability_explanation="Matches SIMULATED traffic bulletin; live Google Maps Traffic API not connected.",
                        is_simulated=True,
                    ),
                ],
                verification_status=OverallVerificationStatus.unverified,
                recommended_actions=[
                    ActionItem(
                        id="ACT-102-1",
                        incident_id="INC-DEMO-102",
                        action_title="Open Navigation to St. John's Medical College Hospital — Demo Reference",
                        action_type="open_navigation",
                        explanation="Routes via Koramangala inner arterial road (1.4 km) bypassing Outer Ring Road.",
                        priority=PriorityLevel.high,
                        reason="Nearest trauma-capable facility in Bengaluru demo reference set.",
                        relevant_evidence=["Silk Board GPS coordinates"],
                        required_information=[],
                        approval_status=ActionApprovalStatus.APPROVED,
                        execution_status="approved_ready_to_execute",
                        requires_human_approval=True,
                        result_payload={
                            "navigation_url": "https://www.google.com/maps/dir/?api=1&destination=12.9296,77.6213"
                        },
                        created_at=t2,
                        updated_at=t2,
                    )
                ],
                language_response=LanguageResponse(
                    detected_language="hi",
                    original_description="सिल्क बोर्ड के पास एक्सीडेंट हुआ है, बहुत ट्रैफिक जाम है और मदद की जरूरत है।",
                    user_language_summary="उच्च प्राथमिकता (HIGH): सिल्क बोर्ड के पास सड़क दुर्घटना की सूचना। कृपया 112 पर कॉल करें।",
                    english_briefing="High-priority road collision near Silk Board Junction, Bengaluru with heavy Outer Ring Road congestion.",
                ),
                analysis_mode="demo_fallback",
                is_simulated=True,
                created_at=t2,
                updated_at=t2,
            ),
            IncidentRecord(
                incident_id="INC-DEMO-103",
                incident_type="urban_flooding",
                user_intent="request_flood_routing_and_relief_coordination",
                description="SIMULATED DEMO: Rising water near Hindmata Subway, Parel, Mumbai; commuters requesting safe diversion route.",
                location=LocationInfo(
                    address="Hindmata Flyover / Parel, Mumbai",
                    city="Mumbai",
                    latitude=19.0022,
                    longitude=72.8417,
                ),
                priority=PriorityLevel.medium,
                urgency_reason="Localized subway inundation during high tide window.",
                status=IncidentStatus.monitoring,
                environmental_context=["[SIMULATED] Mumbai rainfall 54 mm/hr with high tide alert"],
                risks=["Vehicle stalling inside submerged underpass."],
                missing_information=["Exact water depth marker at subway entrance"],
                evidence=[
                    EvidenceItem(
                        id=str(uuid.uuid4()),
                        claim="Subway flooding reported by commuter",
                        source="Commuter Text (SIMULATED)",
                        source_type="user_supplied",
                        verification_status=ClaimVerificationStatus.UNVERIFIED,
                        timestamp=t3,
                        reliability_explanation="Single commuter report; civic sensor confirmation unavailable.",
                        is_simulated=True,
                    )
                ],
                verification_status=OverallVerificationStatus.unverified,
                recommended_actions=[],
                language_response=LanguageResponse(
                    detected_language="en",
                    original_description="Water rising fast near Hindmata subway Parel, cars getting stuck.",
                    user_language_summary="Medium-high flood advisory near Hindmata, Parel. Avoid low-lying subways.",
                    english_briefing="Localized flooding near Hindmata Subway, Mumbai. Advise commuters to take elevated flyover diversion.",
                ),
                analysis_mode="demo_fallback",
                is_simulated=True,
                created_at=t3,
                updated_at=t3,
            ),
            IncidentRecord(
                incident_id="INC-DEMO-104",
                incident_type="medical_emergency",
                user_intent="request_emergency_medical_assistance",
                description="SIMULATED DEMO (RESOLVED): Heat exhaustion & dehydration incident reported near AIIMS Ansari Nagar, New Delhi; patient safely admitted.",
                location=LocationInfo(
                    address="Ansari Nagar East, New Delhi",
                    city="Delhi",
                    latitude=28.5672,
                    longitude=77.2100,
                ),
                priority=PriorityLevel.low,
                urgency_reason="Resolved outpatient dehydration case.",
                status=IncidentStatus.resolved,
                medical_context=["Mild dehydration; alert and oriented"],
                evidence=[
                    EvidenceItem(
                        id=str(uuid.uuid4()),
                        claim="Responder confirmed safe arrival at facility",
                        source="Operator Update (SIMULATED)",
                        source_type="user_supplied",
                        verification_status=ClaimVerificationStatus.VERIFIED,
                        timestamp=t4,
                        reliability_explanation="Marked resolved by demonstration operator log.",
                        is_simulated=True,
                    )
                ],
                verification_status=OverallVerificationStatus.verified,
                recommended_actions=[],
                language_response=LanguageResponse(
                    detected_language="en",
                    original_description="Elderly commuter dizzy near AIIMS bus stop.",
                    user_language_summary="Resolved: Patient assisted and stabilized.",
                    english_briefing="Resolved dehydration case near AIIMS New Delhi.",
                ),
                analysis_mode="demo_fallback",
                is_simulated=True,
                created_at=t4,
                updated_at=t4,
            ),
        ]

        for inc in demo_incidents:
            self.save_incident(inc)
