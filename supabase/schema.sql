-- ==============================================================================
-- SAHAYAK AI — Supabase PostgreSQL Schema, Storage & Row Level Security (RLS)
-- Safe to re-run in the Supabase SQL Editor.
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. USERS
CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'responder',
    preferred_language TEXT NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en', 'bn', 'hi')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. INCIDENTS
CREATE TABLE IF NOT EXISTS public.incidents (
    id TEXT PRIMARY KEY,
    user_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    incident_type TEXT NOT NULL,
    user_intent TEXT NOT NULL,
    description TEXT NOT NULL,
    original_description TEXT,
    original_language TEXT DEFAULT 'en',
    location JSONB NOT NULL DEFAULT '{"address": null, "city": null, "latitude": null, "longitude": null}'::jsonb,
    priority TEXT NOT NULL CHECK (priority IN ('critical', 'high', 'medium', 'low')),
    urgency_reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'monitoring', 'resolved', 'archived')),
    verification_status TEXT NOT NULL DEFAULT 'unverified' CHECK (
        verification_status IN ('verified', 'partially_verified', 'unverified', 'conflicting', 'unknown')
    ),
    medical_context JSONB NOT NULL DEFAULT '[]'::jsonb,
    environmental_context JSONB NOT NULL DEFAULT '[]'::jsonb,
    risks JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_information JSONB NOT NULL DEFAULT '[]'::jsonb,
    clarification_questions JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_attribution JSONB NOT NULL DEFAULT '{}'::jsonb,
    language_response JSONB NOT NULL DEFAULT '{}'::jsonb,
    context_fusion JSONB DEFAULT NULL,
    processing_stages JSONB NOT NULL DEFAULT '[]'::jsonb,
    safety_notice TEXT NOT NULL DEFAULT 'AI-assisted triage only — not a medical diagnosis or automated emergency dispatch. For life-threatening emergencies in India, call 112 immediately.',
    requires_human_approval BOOLEAN NOT NULL DEFAULT TRUE,
    analysis_mode TEXT NOT NULL DEFAULT 'demo_fallback',
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. INCIDENT INPUTS
CREATE TABLE IF NOT EXISTS public.incident_inputs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id TEXT NOT NULL REFERENCES public.incidents(id) ON DELETE CASCADE,
    input_type TEXT NOT NULL CHECK (input_type IN ('voice', 'image', 'document', 'text')),
    file_url TEXT,
    file_name TEXT,
    mime_type TEXT,
    extracted_text TEXT,
    original_language TEXT DEFAULT 'en',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. EVIDENCE (Reality Verification Engine records)
CREATE TABLE IF NOT EXISTS public.evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id TEXT NOT NULL REFERENCES public.incidents(id) ON DELETE CASCADE,
    claim TEXT NOT NULL,
    source TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (
        source_type IN ('user_supplied', 'weather_api', 'maps_api', 'news_api', 'document_extract', 'ai_inference', 'simulated_feed')
    ),
    verification_status TEXT NOT NULL CHECK (
        verification_status IN ('VERIFIED', 'UNVERIFIED', 'CONFLICTING', 'UNKNOWN')
    ),
    explanation TEXT NOT NULL,
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. ACTIONS (Human-in-the-loop Action Orchestration)
CREATE TABLE IF NOT EXISTS public.actions (
    id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL REFERENCES public.incidents(id) ON DELETE CASCADE,
    action_title TEXT NOT NULL,
    action_type TEXT NOT NULL DEFAULT 'general',
    description TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('critical', 'high', 'medium', 'low')),
    reason TEXT NOT NULL,
    relevant_evidence JSONB NOT NULL DEFAULT '[]'::jsonb,
    required_information JSONB NOT NULL DEFAULT '[]'::jsonb,
    approval_status TEXT NOT NULL DEFAULT 'PROPOSED' CHECK (
        approval_status IN ('PROPOSED', 'REVIEWED', 'APPROVED', 'EXECUTED', 'COMPLETED', 'REJECTED', 'FAILED', 'PENDING')
    ),
    execution_status TEXT NOT NULL DEFAULT 'pending',
    requires_human_approval BOOLEAN NOT NULL DEFAULT TRUE,
    result_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    approved_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. INCIDENT UPDATES (Timeline & Audit Log)
CREATE TABLE IF NOT EXISTS public.incident_updates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id TEXT NOT NULL REFERENCES public.incidents(id) ON DELETE CASCADE,
    update_description TEXT NOT NULL,
    source TEXT NOT NULL,
    stage_number INTEGER,
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. CHAOS SIMULATOR SESSIONS
CREATE TABLE IF NOT EXISTS public.simulator_sessions (
    session_id TEXT PRIMARY KEY,
    scenario_id TEXT NOT NULL,
    state_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for query efficiency
CREATE INDEX IF NOT EXISTS idx_incidents_priority_status ON public.incidents(priority, status);
CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON public.incidents(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_evidence_incident_id ON public.evidence(incident_id);
CREATE INDEX IF NOT EXISTS idx_actions_incident_id ON public.actions(incident_id);
CREATE INDEX IF NOT EXISTS idx_updates_incident_id ON public.incident_updates(incident_id);

-- Automatic updated_at trigger
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_incidents_updated_at ON public.incidents;
CREATE TRIGGER trg_incidents_updated_at
    BEFORE UPDATE ON public.incidents
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_actions_updated_at ON public.actions;
CREATE TRIGGER trg_actions_updated_at
    BEFORE UPDATE ON public.actions
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- ==============================================================================
-- ROW LEVEL SECURITY (RLS)
-- ==============================================================================
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incident_inputs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.actions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.incident_updates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.simulator_sessions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS users_self_select ON public.users;
CREATE POLICY users_self_select ON public.users
    FOR SELECT USING (auth.uid() = id);

DROP POLICY IF EXISTS users_self_update ON public.users;
CREATE POLICY users_self_update ON public.users
    FOR UPDATE USING (auth.uid() = id);

DROP POLICY IF EXISTS incidents_owner_all ON public.incidents;
CREATE POLICY incidents_owner_all ON public.incidents
    FOR ALL USING (auth.uid() = user_id OR is_simulated = TRUE);

DROP POLICY IF EXISTS incident_inputs_owner_all ON public.incident_inputs;
CREATE POLICY incident_inputs_owner_all ON public.incident_inputs
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.incidents i
            WHERE i.id = incident_id AND (i.user_id = auth.uid() OR i.is_simulated = TRUE)
        )
    );

DROP POLICY IF EXISTS evidence_owner_all ON public.evidence;
CREATE POLICY evidence_owner_all ON public.evidence
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.incidents i
            WHERE i.id = incident_id AND (i.user_id = auth.uid() OR i.is_simulated = TRUE)
        )
    );

DROP POLICY IF EXISTS actions_owner_all ON public.actions;
CREATE POLICY actions_owner_all ON public.actions
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.incidents i
            WHERE i.id = incident_id AND (i.user_id = auth.uid() OR i.is_simulated = TRUE)
        )
    );

DROP POLICY IF EXISTS updates_owner_all ON public.incident_updates;
CREATE POLICY updates_owner_all ON public.incident_updates
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM public.incidents i
            WHERE i.id = incident_id AND (i.user_id = auth.uid() OR i.is_simulated = TRUE)
        )
    );

DROP POLICY IF EXISTS simulator_sessions_service_only ON public.simulator_sessions;
CREATE POLICY simulator_sessions_service_only ON public.simulator_sessions
    FOR ALL USING (auth.role() = 'service_role' OR auth.role() = 'authenticated');

-- ==============================================================================
-- SUPABASE STORAGE BUCKET FOR UPLOADED MEDIA
-- ==============================================================================
INSERT INTO storage.buckets (id, name, public)
VALUES ('incident-media', 'incident-media', FALSE)
ON CONFLICT (id) DO NOTHING;
