export type PriorityLevel = "critical" | "high" | "medium" | "low";
export type IncidentStatus = "active" | "monitoring" | "resolved" | "archived";
export type OverallVerificationStatus =
  | "verified"
  | "partially_verified"
  | "unverified"
  | "conflicting"
  | "unknown";
export type ClaimVerificationStatus = "VERIFIED" | "UNVERIFIED" | "CONFLICTING" | "UNKNOWN";
export type ActionApprovalStatus =
  | "PROPOSED"
  | "REVIEWED"
  | "APPROVED"
  | "EXECUTED"
  | "COMPLETED"
  | "REJECTED"
  | "FAILED"
  | "PENDING";

export interface LocationInfo {
  address: string | null;
  city: string | null;
  latitude: number | null;
  longitude: number | null;
}

export interface EvidenceItem {
  id?: string;
  claim: string;
  source: string;
  source_type: string;
  verification_status: ClaimVerificationStatus;
  timestamp: string;
  reliability_explanation: string;
  is_simulated: boolean;
}

export interface SourceAttribution {
  user_supplied: string[];
  ai_extracted: string[];
  externally_verified: string[];
  ai_recommendations: string[];
}

export interface LanguageResponse {
  detected_language: string;
  original_description: string;
  user_language_summary: string;
  english_briefing: string;
}

export interface ActionItem {
  id: string;
  incident_id: string;
  action_title: string;
  action_type: string;
  explanation: string;
  priority: PriorityLevel;
  reason: string;
  relevant_evidence: string[];
  required_information: string[];
  approval_status: ActionApprovalStatus;
  execution_status: string;
  requires_human_approval: boolean;
  result_payload: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface IncidentInputRecord {
  id?: string;
  input_type: string;
  file_name?: string | null;
  file_url?: string | null;
  mime_type?: string | null;
  extracted_text: string;
  original_language: string;
  created_at: string;
}

export interface IncidentUpdateRecord {
  id?: string;
  update_description: string;
  source: string;
  stage_number?: number | null;
  is_simulated: boolean;
  created_at: string;
}

export interface WeatherContext {
  city: string;
  condition: string;
  temperature_c: number | null;
  rainfall_mm_hr: number | null;
  humidity_pct: number | null;
  alert: string | null;
  source: string;
  is_simulated: boolean;
  timestamp: string;
}

export interface FacilityInfo {
  name: string;
  facility_type: string;
  address: string;
  latitude: number;
  longitude: number;
  distance_km: number | null;
  status: string;
  navigation_url: string;
  is_simulated: boolean;
}

export interface NewsContextItem {
  headline: string;
  source: string;
  published_at: string;
  corroboration_status: string;
  is_simulated: boolean;
}

export interface ContextFusionBundle {
  weather: WeatherContext | null;
  nearby_facilities: FacilityInfo[];
  news_reports: NewsContextItem[];
  route_advisory: string | null;
  is_simulated: boolean;
}

export interface IncidentRecord {
  incident_id: string;
  incident_type: string;
  user_intent: string;
  description: string;
  location: LocationInfo;
  priority: PriorityLevel;
  urgency_reason: string;
  status: IncidentStatus;
  medical_context: string[];
  environmental_context: string[];
  risks: string[];
  missing_information: string[];
  clarification_questions: string[];
  evidence: EvidenceItem[];
  verification_status: OverallVerificationStatus;
  recommended_actions: ActionItem[];
  requires_human_approval: boolean;
  source_attribution: SourceAttribution;
  language_response: LanguageResponse;
  context_fusion: ContextFusionBundle | null;
  inputs: IncidentInputRecord[];
  updates: IncidentUpdateRecord[];
  safety_notice: string;
  analysis_mode: string;
  processing_stages: Array<{ stage: string; status: string; detail: string }>;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
}

export interface SourceConnectionInfo {
  label: string;
  mode: string;
  configured: boolean;
  model?: string;
}

export interface DashboardStats {
  total_incidents: number;
  active_incidents: number;
  high_priority_incidents: number;
  resolved_incidents: number;
  simulated_incidents: number;
  priority_distribution: Record<string, number>;
  verification_distribution: Record<string, number>;
  recent_incidents: IncidentRecord[];
  source_connections: Record<string, SourceConnectionInfo>;
}

export interface SimulatorScenarioInfo {
  scenario_id: string;
  title: string;
  subtitle: string;
  city: string;
  total_stages: number;
}

export interface RecommendationDiff {
  priority_changed: string | null;
  added_actions: string[];
  newly_blocked_facilities: string[];
  new_risks: string[];
  resolved_or_new_missing_info: string[];
}

export interface SimulatorTimelineEntry {
  stage: number;
  title: string;
  description: string;
  priority: PriorityLevel;
  reasoning: string;
  is_simulated: boolean;
  timestamp: string;
}

export interface SimulatorSessionResponse {
  session_id: string;
  scenario_id: string;
  scenario_title: string;
  current_stage: number;
  total_stages: number;
  is_simulated: boolean;
  current_event_title: string;
  current_event_description: string;
  ai_reasoning_summary: string;
  incident: IncidentRecord;
  recommendation_diff: RecommendationDiff;
  timeline: SimulatorTimelineEntry[];
  completed: boolean;
}

export interface DemoSample {
  id: string;
  title: string;
  language: "bn" | "hi" | "en";
  voice_transcript: string;
  text: string;
  address: string;
  city: string;
  latitude: number;
  longitude: number;
  sample_pdf_url: string | null;
}
