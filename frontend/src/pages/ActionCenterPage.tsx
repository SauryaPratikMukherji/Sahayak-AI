import React from "react";
import { CheckSquare, RefreshCw } from "lucide-react";
import { sahayakApi } from "../services/api";
import { useSahayak } from "../context/SahayakContext";
import { ActionCardList } from "../components/ActionCardList";
import { Emergency112Banner, PriorityBadge, SimulatedPill } from "../components/StatusBadges";

export const ActionCenterPage: React.FC = () => {
  const { incidents, selectedIncident, setSelectedIncident, refreshData, announce } = useSahayak();
  const active = selectedIncident || incidents[0] || null;

  const regenerateActions = async () => {
    if (!active) return;
    const actions = await sahayakApi.regenerateActions(active.incident_id);
    setSelectedIncident({ ...active, recommended_actions: actions });
    announce("Action recommendations regenerated.");
    await refreshData();
  };

  return (
    <div className="space-y-6">
      <Emergency112Banner />

      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <CheckSquare className="h-6 w-6 text-blue-700" aria-hidden="true" />
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Action Orchestration Center</h1>
            <p className="text-xs text-slate-600">
              Review, approve, reject, and execute verified emergency coordination cards with full audit logging.
            </p>
          </div>
        </div>

        {active && (
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Select incident for actions"
              value={active.incident_id}
              onChange={(e) => {
                const found = incidents.find((i) => i.incident_id === e.target.value);
                if (found) setSelectedIncident(found);
              }}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-mono text-slate-900"
            >
              {incidents.map((i) => (
                <option key={i.incident_id} value={i.incident_id}>
                  {i.incident_id} — {i.incident_type}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={regenerateActions}
              className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-800 hover:bg-blue-100"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh Plan
            </button>
          </div>
        )}
      </div>

      {active ? (
        <>
          <div className="surface-card rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-mono text-sm font-bold text-blue-700">{active.incident_id}</span>
                <PriorityBadge priority={active.priority} />
                {active.is_simulated && <SimulatedPill label="SIMULATED" />}
              </div>
              <p className="text-sm text-slate-800">{active.language_response.english_briefing || active.description}</p>
            </div>
          </div>

          <ActionCardList actions={active.recommended_actions} incidentId={active.incident_id} />
        </>
      ) : (
        <div className="surface-card rounded-2xl p-8 text-center text-sm text-slate-500">
          No incidents found. Create an incident first to orchestrate actions.
        </div>
      )}
    </div>
  );
};
