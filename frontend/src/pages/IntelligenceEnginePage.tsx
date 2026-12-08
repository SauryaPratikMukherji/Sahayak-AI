import React, { useState } from "react";
import { AlertTriangle, BrainCircuit, FileWarning, Globe, HeartPulse, MapPin, Send, Wind } from "lucide-react";
import { sahayakApi } from "../services/api";
import { useSahayak } from "../context/SahayakContext";
import { Emergency112Banner, PriorityBadge, SimulatedPill } from "../components/StatusBadges";
import { VerificationPanel } from "../components/VerificationPanel";

export const IntelligenceEnginePage: React.FC = () => {
  const { incidents, selectedIncident, setSelectedIncident, refreshData, announce } = useSahayak();
  const active = selectedIncident || incidents[0] || null;
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  const submitAnswers = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!active) return;
    setSaving(true);
    try {
      const updated = await sahayakApi.updateIncident(active.incident_id, {
        clarifications: answers,
        reanalyze: true,
      });
      setSelectedIncident(updated);
      setAnswers({});
      announce("Clarification saved and analysis updated.");
      await refreshData();
    } finally {
      setSaving(false);
    }
  };

  if (!active) {
    return (
      <div className="surface-card rounded-2xl p-8 text-center text-sm text-slate-600">
        No incidents available yet. Create an incident or launch the Chaos Simulator to inspect structured output.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Emergency112Banner compact />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <BrainCircuit className="h-6 w-6 text-blue-700" aria-hidden="true" />
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Intelligence &amp; Verification Inspector</h1>
            <p className="text-xs text-slate-600">
              Inspect structured extraction, source attribution, regional language preservation, and missing information.
            </p>
          </div>
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-700">
          <span>Active Incident:</span>
          <select
            aria-label="Select incident to inspect"
            value={active.incident_id}
            onChange={(e) => {
              const found = incidents.find((i) => i.incident_id === e.target.value);
              if (found) setSelectedIncident(found);
            }}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-mono text-slate-900"
          >
            {incidents.map((i) => (
              <option key={i.incident_id} value={i.incident_id}>
                {i.incident_id} — {i.incident_type} ({i.priority.toUpperCase()})
              </option>
            ))}
          </select>
        </label>
      </div>

      {/* Overview Header */}
      <div className="surface-card rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-sm font-bold text-blue-700">{active.incident_id}</span>
          <PriorityBadge priority={active.priority} />
          {active.is_simulated && <SimulatedPill label="SIMULATED" />}
          <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
            {active.analysis_mode.startsWith("gemini") ? "Gemini Live Analysis" : "Demo Reasoning Mode"}
          </span>
        </div>

        <p className="text-sm text-slate-800">{active.urgency_reason}</p>

        {/* Regional Language Intelligence */}
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1">
            <span className="text-[11px] font-bold uppercase text-slate-500">
              Original Input ({active.language_response.detected_language.toUpperCase()})
            </span>
            <p className="text-xs text-slate-800">{active.language_response.original_description || active.description}</p>
          </div>
          <div className="rounded-xl border border-blue-200 bg-blue-50/50 p-3.5 space-y-1">
            <span className="text-[11px] font-bold uppercase text-blue-800">
              User-Language Guidance
            </span>
            <p className="text-xs text-slate-900">{active.language_response.user_language_summary}</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-1">
            <span className="text-[11px] font-bold uppercase text-slate-700">
              English Operator Briefing
            </span>
            <p className="text-xs text-slate-900">{active.language_response.english_briefing}</p>
          </div>
        </div>
      </div>

      {/* Live Context Fusion */}
      {active.context_fusion && (
        <section aria-labelledby="context-fusion-heading" className="surface-card rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h2 id="context-fusion-heading" className="text-base font-bold text-slate-900">
                Context Fusion (Weather, Nearby Facilities &amp; Civic News)
              </h2>
            </div>
            {active.context_fusion.is_simulated && <SimulatedPill label="SIMULATED CONTEXT FEED" />}
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
              <h3 className="text-xs font-bold uppercase text-blue-800">Weather Telemetry</h3>
              {active.context_fusion.weather ? (
                <>
                  <p className="text-sm font-semibold text-slate-900">
                    {active.context_fusion.weather.city}: {active.context_fusion.weather.condition}
                  </p>
                  <p className="text-xs text-slate-700">
                    Rainfall: {active.context_fusion.weather.rainfall_mm_hr ?? "N/A"} mm/hr • Temp:{" "}
                    {active.context_fusion.weather.temperature_c ?? "N/A"}°C
                  </p>
                  {active.context_fusion.weather.alert && (
                    <p className="text-xs font-medium text-amber-800">{active.context_fusion.weather.alert}</p>
                  )}
                </>
              ) : (
                <p className="text-xs text-slate-500">Weather data unavailable.</p>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
              <h3 className="text-xs font-bold uppercase text-blue-800">Nearby Emergency Facilities</h3>
              <ul className="space-y-1.5 text-xs">
                {active.context_fusion.nearby_facilities.map((fac) => (
                  <li key={fac.name} className="flex items-center justify-between gap-2">
                    <span className={fac.status !== "operational" ? "line-through text-red-700" : "text-slate-800"}>
                      {fac.name}
                    </span>
                    <span className="font-mono text-[11px] text-slate-500">
                      {fac.distance_km} km ({fac.status})
                    </span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
              <h3 className="text-xs font-bold uppercase text-blue-800">Civic News Corroboration</h3>
              {active.context_fusion.news_reports.length > 0 ? (
                <ul className="space-y-2 text-xs text-slate-700">
                  {active.context_fusion.news_reports.map((n, i) => (
                    <li key={i}>
                      <p className="font-medium text-slate-900">{n.headline}</p>
                      <p className="text-[11px] text-slate-500">{n.source}</p>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-500">
                  No matching live news reports found for this city and incident type.
                </p>
              )}
            </div>
          </div>
        </section>
      )}

      {/* Missing Info + Reality Verification */}
      <div className="grid items-start gap-6 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <VerificationPanel evidence={active.evidence} overallStatus={active.verification_status} />
        </div>

        <section aria-labelledby="missing-info-heading" className="surface-card rounded-2xl p-5 lg:col-span-5 space-y-4">
          <div className="flex items-center gap-2">
            <FileWarning className="h-5 w-5 text-amber-600" aria-hidden="true" />
            <h2 id="missing-info-heading" className="text-base font-bold text-slate-900">
              Missing Information Detector
            </h2>
          </div>

          <ul className="space-y-1.5 text-xs text-amber-900 list-disc pl-4">
            {(active.missing_information.length ? active.missing_information : ["No critical gaps flagged."]).map(
              (m, idx) => (
                <li key={idx}>{m}</li>
              )
            )}
          </ul>

          {active.clarification_questions.length > 0 && (
            <form onSubmit={submitAnswers} className="space-y-3 border-t border-slate-200 pt-3">
              <p className="text-xs font-semibold text-slate-800">Answer Targeted Clarification Questions:</p>
              {active.clarification_questions.map((q, idx) => (
                <div key={idx}>
                  <label htmlFor={`intel-clarif-${idx}`} className="block text-xs text-slate-700 mb-1">
                    {q}
                  </label>
                  <input
                    id={`intel-clarif-${idx}`}
                    type="text"
                    value={answers[q] || ""}
                    onChange={(e) => setAnswers((p) => ({ ...p, [q]: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900"
                  />
                </div>
              ))}
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-amber-700"
              >
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
                {saving ? "Updating..." : "Submit & Re-Analyse"}
              </button>
            </form>
          )}
        </section>
      </div>

      {/* Clean Structured Triage Breakdown */}
      <section aria-labelledby="structured-summary-heading" className="surface-card rounded-2xl p-5 space-y-4">
        <h2 id="structured-summary-heading" className="text-base font-bold text-slate-900">
          Structured Triage &amp; Risk Breakdown
        </h2>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
              <MapPin className="h-4 w-4 text-blue-700" aria-hidden="true" />
              Location &amp; Intent
            </div>
            <p className="text-xs font-medium text-slate-800">
              {active.location.address || "Exact address unconfirmed"}
            </p>
            <p className="text-[11px] text-slate-500">
              {active.location.latitude !== null && active.location.longitude !== null
                ? `${active.location.latitude.toFixed(4)}, ${active.location.longitude.toFixed(4)}`
                : "Coordinates pending"}
            </p>
            <p className="text-[11px] text-slate-600">
              Intent: {active.user_intent.replace(/_/g, " ")}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
              <HeartPulse className="h-4 w-4 text-red-600" aria-hidden="true" />
              Medical Context
            </div>
            {active.medical_context.length > 0 ? (
              <ul className="space-y-1 text-xs text-slate-700 list-disc pl-4">
                {active.medical_context.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-slate-500">No medical history reported.</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
              <Wind className="h-4 w-4 text-sky-700" aria-hidden="true" />
              Environmental Factors
            </div>
            {active.environmental_context.length > 0 ? (
              <ul className="space-y-1 text-xs text-slate-700 list-disc pl-4">
                {active.environmental_context.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-slate-500">No environmental hazards recorded.</p>
            )}
          </div>

          <div className="rounded-xl border border-red-200 bg-red-50/40 p-4 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-bold text-red-900">
              <AlertTriangle className="h-4 w-4 text-red-600" aria-hidden="true" />
              Identified Risks
            </div>
            {active.risks.length > 0 ? (
              <ul className="space-y-1 text-xs text-red-900 list-disc pl-4">
                {active.risks.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-slate-500">No acute risks flagged.</p>
            )}
          </div>
        </div>
      </section>
    </div>
  );
};
