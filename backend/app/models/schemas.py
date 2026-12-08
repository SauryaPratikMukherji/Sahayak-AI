"""Strict Pydantic v2 schemas for SAHAYAK AI intelligence, verification, actions, and simulation."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PriorityLevel(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class IncidentStatus(str, Enum):
    active = "active"
    monitoring = "monitoring"
    resolved = "resolved"
    archived = "archived"


class OverallVerificationStatus(str, Enum):
    verified = "verified"
    partially_verified = "partially_verified"
    unverified = "unverified"
    conflicting = "conflicting"
    unknown = "unknown"


class ClaimVerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    CONFLICTING = "CONFLICTING"
    UNKNOWN = "UNKNOWN"


class ActionApprovalStatus(str, Enum):
    PROPOSED = "PROPOSED"
    REVIEWED = "REVIEWED"
    APPROVED = "APPROVED"
    EXECUTED = "EXECUTED"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    PENDING = "PENDING"


class LocationInfo(BaseModel):
    address: Optional[str] = None
    city: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)


class EvidenceItem(BaseModel):
    id: Optional[str] = None
    claim: str
    source: str
    source_type: str
    verification_status: ClaimVerificationStatus
    timestamp: str
    reliability_explanation: str
    is_simulated: bool = False


class SourceAttribution(BaseModel):
    user_supplied: List[str] = Field(default_factory=list)
    ai_extracted: List[str] = Field(default_factory=list)
    externally_verified: List[str] = Field(default_factory=list)
    ai_recommendations: List[str] = Field(default_factory=list)


class LanguageResponse(BaseModel):
    detected_language: str = "en"
    original_description: str = ""
    user_language_summary: str = ""
    english_briefing: str = ""


class ActionItem(BaseModel):
    id: str
    incident_id: str
    action_title: str
    action_type: str = "general"
    explanation: str
    priority: PriorityLevel
    reason: str
    relevant_evidence: List[str] = Field(default_factory=list)
    required_information: List[str] = Field(default_factory=list)
    approval_status: ActionApprovalStatus = ActionApprovalStatus.PROPOSED
    execution_status: str = "pending"
    requires_human_approval: bool = True
    result_payload: Dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class IncidentInputRecord(BaseModel):
    id: Optional[str] = None
    input_type: str
    file_name: Optional[str] = None
    file_url: Optional[str] = None
    mime_type: Optional[str] = None
    extracted_text: str = ""
    original_language: str = "en"
    created_at: str


class IncidentUpdateRecord(BaseModel):
    id: Optional[str] = None
    update_description: str
    source: str
    stage_number: Optional[int] = None
    is_simulated: bool = False
    created_at: str


class WeatherContext(BaseModel):
    city: str
    condition: str
    temperature_c: Optional[float] = None
    rainfall_mm_hr: Optional[float] = None
    humidity_pct: Optional[int] = None
    alert: Optional[str] = None
    source: str
    is_simulated: bool = True
    timestamp: str


class FacilityInfo(BaseModel):
    name: str
    facility_type: str
    address: str
    latitude: float
    longitude: float
    distance_km: Optional[float] = None
    status: str = "operational"
    navigation_url: str
    is_simulated: bool = True


class NewsContextItem(BaseModel):
    headline: str
    source: str
    published_at: str
    corroboration_status: str
    is_simulated: bool = True


class ContextFusionBundle(BaseModel):
    weather: Optional[WeatherContext] = None
    nearby_facilities: List[FacilityInfo] = Field(default_factory=list)
    news_reports: List[NewsContextItem] = Field(default_factory=list)
    route_advisory: Optional[str] = None
    is_simulated: bool = True


class GeminiExtractionSchema(BaseModel):
    """Strict structured output contract expected from Gemini / reasoning layer."""

    incident_type: str
    user_intent: str
    description: str
    location: LocationInfo = Field(default_factory=LocationInfo)
    priority: PriorityLevel
    urgency_reason: str
    medical_context: List[str] = Field(default_factory=list)
    environmental_context: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)
    user_language_summary: str = ""
    english_briefing: str = ""
    detected_language: str = "en"
    recommended_action_titles: List[str] = Field(default_factory=list)


class IncidentRecord(BaseModel):
    incident_id: str
    incident_type: str
    user_intent: str
    description: str
    location: LocationInfo
    priority: PriorityLevel
    urgency_reason: str
    status: IncidentStatus = IncidentStatus.active
    medical_context: List[str] = Field(default_factory=list)
    environmental_context: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)
    evidence: List[EvidenceItem] = Field(default_factory=list)
    verification_status: OverallVerificationStatus = OverallVerificationStatus.unverified
    recommended_actions: List[ActionItem] = Field(default_factory=list)
    requires_human_approval: bool = True
    source_attribution: SourceAttribution = Field(default_factory=SourceAttribution)
    language_response: LanguageResponse = Field(default_factory=LanguageResponse)
    context_fusion: Optional[ContextFusionBundle] = None
    inputs: List[IncidentInputRecord] = Field(default_factory=list)
    updates: List[IncidentUpdateRecord] = Field(default_factory=list)
    safety_notice: str = (
        "AI-assisted triage only — not a medical diagnosis or automated emergency dispatch. "
        "For life-threatening emergencies in India, call 112 immediately."
    )
    analysis_mode: str = "demo_fallback"
    processing_stages: List[Dict[str, str]] = Field(default_factory=list)
    is_simulated: bool = False
    created_at: str
    updated_at: str


class CreateIncidentRequest(BaseModel):
    incident_type: str = "general_emergency"
    user_intent: str = "request_emergency_assistance"
    description: str = Field(..., min_length=3, max_length=6000)
    location: LocationInfo = Field(default_factory=LocationInfo)
    priority: PriorityLevel = PriorityLevel.medium
    language: str = "en"
    is_simulated: bool = False


class IncidentUpdateRequest(BaseModel):
    clarifications: Dict[str, str] = Field(default_factory=dict)
    additional_notes: Optional[str] = None
    location: Optional[LocationInfo] = None
    status: Optional[IncidentStatus] = None
    reanalyze: bool = True


class ActionDecisionRequest(BaseModel):
    reviewer_note: Optional[str] = None
    recipient: Optional[str] = None


class GenerateActionsRequest(BaseModel):
    focus: Optional[str] = None


class SimulatorStartRequest(BaseModel):
    scenario_id: str


class SimulatorNextRequest(BaseModel):
    session_id: str


class SimulatorResetRequest(BaseModel):
    session_id: Optional[str] = None
    scenario_id: Optional[str] = None


class RecommendationDiff(BaseModel):
    priority_changed: Optional[str] = None
    added_actions: List[str] = Field(default_factory=list)
    newly_blocked_facilities: List[str] = Field(default_factory=list)
    new_risks: List[str] = Field(default_factory=list)
    resolved_or_new_missing_info: List[str] = Field(default_factory=list)


class SimulatorSessionResponse(BaseModel):
    session_id: str
    scenario_id: str
    scenario_title: str
    current_stage: int
    total_stages: int
    is_simulated: bool = True
    current_event_title: str
    current_event_description: str
    ai_reasoning_summary: str
    incident: IncidentRecord
    recommendation_diff: RecommendationDiff
    timeline: List[Dict[str, Any]] = Field(default_factory=list)
    completed: bool = False


class DashboardStats(BaseModel):
    total_incidents: int
    active_incidents: int
    high_priority_incidents: int
    resolved_incidents: int
    simulated_incidents: int
    priority_distribution: Dict[str, int]
    verification_distribution: Dict[str, int]
    recent_incidents: List[IncidentRecord]
    source_connections: Dict[str, Dict[str, Any]]
