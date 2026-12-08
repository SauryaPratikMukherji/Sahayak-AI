import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Brain,
  Clock,
  Flame,
  GitCompare,
  Loader2,
  Play,
  RotateCcw,
} from "lucide-react";
import { sahayakApi } from "../services/api";
import { useSahayak } from "../context/SahayakContext";
import { ActionCardList } from "../components/ActionCardList";
import { Emergency112Banner, PriorityBadge, SimulatedPill, VerificationBadge } from "../components/StatusBadges";
import type { SimulatorScenarioInfo, SimulatorSessionResponse } from "../types/sahayak";

export const ChaosSimulatorPage: React.FC = () => {
  const { refreshData, setSelectedIncident, announce } = useSahayak();
  const [scenarios, setScenarios] = useState<SimulatorScenarioInfo[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] = useState("kolkata_flood");
  const [session, setSession] = useState<SimulatorSessionResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    sahayakApi
      .getSimulatorScenarios()
      .then((res) => setScenarios(res.scenarios))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load scenarios"));
  }, []);

  const handleStart = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await sahayakApi.startSimulation(selectedScenarioId);
      setSession(res);
      setSelectedIncident(res.incident);
      announce(`Started simulation ${res.scenario_title}, stage 1`);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start simulation");
    } finally {
      setBusy(false);
    }
  };

  const handleNext = async () => {
    if (!session) return;
    setBusy(true);
    setError(null);
    try {
      const res = await sahayakApi.nextSimulationEvent(session.session_id);
      setSession(res);
      setSelectedIncident(res.incident);
      announce(`Advanced simulation to stage ${res.current_stage}`);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to advance simulation");
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await sahayakApi.resetSimulation(session?.session_id, selectedScenarioId);
      setSession(res);
      setSelectedIncident(res.incident);
      announce("Simulation reset to stage 1");
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reset simulation");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <Emergency112Banner compact />

      <div className="surface-card rounded-2xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Flame className="h-6 w-6 text-amber-600" aria-hidden="true" />
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-2xl font-bold text-slate-900">Crisis Chaos Simulator</h1>
                <SimulatedPill label="ALL EVENTS SIMULATED" />
              </div>
              <p className="text-xs text-slate-600">
                Observe how SAHAYAK dynamically re-evaluates risks, blocked routes, missing facts, and action plans as a crisis evolves.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleStart}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-700 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-blue-800 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              Start Simulation
            </button>
            <button
              type="button"
              disabled={busy || !session || session.completed}
              onClick={handleNext}
              className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2 text-xs font-bold text-amber-900 hover:bg-amber-100 disabled:opacity-40"
            >
              <ArrowRight className="h-3.5 w-3.5" />
              Next Event
            </button>
            <button
              type="button"
              disabled={busy || !session}
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset Scenario
            </button>
          </div>
        </div>

        {/* Scenario Selector Cards */}
        <div className="grid gap-3 md:grid-cols-3">
          {scenarios.map((sc) => {
            const selected = sc.scenario_id === selectedScenarioId;
            return (
              <button
                key={sc.scenario_id}
                type="button"
                onClick={() => setSelectedScenarioId(sc.scenario_id)}
                className={`rounded-xl border p-4 text-left transition-all ${
                  selected
                    ? "border-blue-600 bg-blue-50/70 ring-1 ring-blue-600"
                    : "border-slate-200 bg-slate-50/70 hover:border-slate-300 hover:bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] font-bold text-blue-700">{sc.city.toUpperCase()}</span>
                  <span className="text-[11px] text-slate-500">{sc.total_stages} stages</span>
                </div>
                <p className="mt-1 text-sm font-bold text-slate-900">{sc.title}</p>
                <p className="mt-1 text-xs text-slate-600">{sc.subtitle}</p>
              </button>
            );
          })}
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-800">
          {error}
        </div>
      )}

      {session ? (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            <section className="surface-card rounded-2xl p-5 lg:col-span-7 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <SimulatedPill label={`SIMULATED STAGE ${session.current_stage}/${session.total_stages}`} />
                  <PriorityBadge priority={session.incident.priority} />
                  <VerificationBadge status={session.incident.verification_status} />
                </div>
                <span className="font-mono text-xs text-slate-500">{session.incident.incident_id}</span>
              </div>

              <div>
                <h2 className="text-lg font-bold text-slate-900">{session.current_event_title}</h2>
                <p className="mt-1 text-sm text-slate-700">{session.current_event_description}</p>
              </div>

              <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-4 space-y-1.5">
                <div className="flex items-center gap-1.5 text-xs font-bold text-blue-900">
                  <Brain className="h-4 w-4 text-blue-700" aria-hidden="true" />
                  Triage &amp; Reasoning Summary
                </div>
                <p className="text-xs font-medium text-slate-900">{session.ai_reasoning_summary}</p>
                <p className="text-xs text-slate-700">{session.incident.language_response.english_briefing}</p>
              </div>

              {/* Recommendation Diff Panel */}
              <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-bold text-amber-900">
                  <GitCompare className="h-4 w-4 text-amber-700" aria-hidden="true" />
                  What Changed From Previous Stage
                </div>
                <div className="grid gap-2 sm:grid-cols-2 text-xs">
                  <div>
                    <span className="font-semibold text-slate-700">Priority Shift: </span>
                    <span className="font-medium text-amber-900">
                      {session.recommendation_diff.priority_changed || "Unchanged"}
                    </span>
                  </div>
                  <div>
                    <span className="font-semibold text-slate-700">Newly Blocked Facilities: </span>
                    <span className="font-medium text-red-700">
                      {session.recommendation_diff.newly_blocked_facilities.length
                        ? session.recommendation_diff.newly_blocked_facilities.join(", ")
                        : "None"}
                    </span>
                  </div>
                </div>
                {session.recommendation_diff.new_risks.length > 0 && (
                  <p className="text-xs text-slate-800">
                    <strong className="text-red-800">New Risks:</strong>{" "}
                    {session.recommendation_diff.new_risks.join(" • ")}
                  </p>
                )}
                {session.recommendation_diff.added_actions.length > 0 && (
                  <p className="text-xs text-slate-800">
                    <strong className="text-blue-800">New/Updated Actions:</strong>{" "}
                    {session.recommendation_diff.added_actions.join(" • ")}
                  </p>
                )}
              </div>
            </section>

            <section className="surface-card rounded-2xl p-5 lg:col-span-5 space-y-4">
              <div className="flex items-center gap-2">
                <Clock className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h2 className="text-base font-bold text-slate-900">Simulated Crisis Timeline</h2>
              </div>

              <ol className="space-y-3 border-l-2 border-blue-200 pl-4">
                {session.timeline.map((entry) => (
                  <li key={entry.stage} className="space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-blue-800">{entry.title}</span>
                      <PriorityBadge priority={entry.priority} />
                    </div>
                    <p className="text-xs text-slate-700">{entry.description}</p>
                    <p className="text-[11px] text-slate-500">Update: {entry.reasoning}</p>
                  </li>
                ))}
              </ol>
            </section>
          </div>

          <section className="space-y-3">
            <h2 className="text-lg font-bold text-slate-900">Updated Action Plan (Stage {session.current_stage})</h2>
            <ActionCardList
              actions={session.incident.recommended_actions}
              incidentId={session.incident.incident_id}
            />
          </section>
        </div>
      ) : (
        <div className="surface-card rounded-2xl p-10 text-center space-y-2">
          <p className="text-sm font-semibold text-slate-900">
            Select a crisis scenario above and click &ldquo;Start Simulation&rdquo;
          </p>
          <p className="text-xs text-slate-500">
            Each stage triggers real context fusion, verification, risk re-evaluation, and recommendation diffing.
          </p>
        </div>
      )}
    </div>
  );
};
