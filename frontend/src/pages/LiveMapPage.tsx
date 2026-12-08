import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CloudRain, ExternalLink, Hospital, MapPin } from "lucide-react";
import { useSahayak } from "../context/SahayakContext";
import { InteractiveTacticalMap } from "../components/InteractiveTacticalMap";
import { PriorityBadge, SimulatedPill, VerificationBadge } from "../components/StatusBadges";

type MapFilter = "all" | "critical" | "high" | "medium" | "low" | "resolved";

export const LiveMapPage: React.FC = () => {
  const { incidents, selectedIncident, setSelectedIncident } = useSahayak();
  const [filter, setFilter] = useState<MapFilter>("all");
  const navigate = useNavigate();

  const filtered = useMemo(() => {
    if (filter === "all") return incidents;
    if (filter === "resolved") return incidents.filter((i) => i.status === "resolved");
    return incidents.filter((i) => i.priority === filter && i.status !== "resolved");
  }, [incidents, filter]);

  const active = selectedIncident || filtered[0] || null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <MapPin className="h-6 w-6 text-blue-700" aria-hidden="true" />
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Live Incident Map &amp; Facility Routing</h1>
            <p className="text-xs text-slate-600">
              Filter by priority, inspect weather alerts, and review nearby emergency facilities.
            </p>
          </div>
        </div>

        <div role="group" aria-label="Filter incidents by priority" className="flex flex-wrap gap-1.5">
          {(["all", "critical", "high", "medium", "low", "resolved"] as MapFilter[]).map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-semibold uppercase transition-colors ${
                filter === f
                  ? "border-blue-600 bg-blue-50 text-blue-800"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="lg:col-span-8">
          <InteractiveTacticalMap
            incidents={filtered}
            selectedIncident={active}
            onSelectIncident={(inc) => setSelectedIncident(inc)}
          />
        </div>

        <aside className="surface-card rounded-2xl p-5 lg:col-span-4 space-y-4">
          <h2 className="text-base font-bold text-slate-900">Incident Geo-Context</h2>
          {active ? (
            <div className="space-y-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-blue-700">{active.incident_id}</span>
                  <PriorityBadge priority={active.priority} />
                  <VerificationBadge status={active.verification_status} />
                </div>
                <p className="text-sm font-semibold text-slate-900">{active.location.address || "Address unconfirmed"}</p>
                <p className="text-xs text-slate-600">{active.description}</p>
              </div>

              {active.context_fusion?.weather && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1 text-xs font-bold text-blue-800">
                      <CloudRain className="h-3.5 w-3.5" aria-hidden="true" />
                      Weather Context
                    </span>
                    {active.context_fusion.weather.is_simulated && <SimulatedPill label="SIMULATED" />}
                  </div>
                  <p className="text-xs text-slate-800">{active.context_fusion.weather.condition}</p>
                  <p className="text-[11px] text-slate-500">
                    Rainfall: {active.context_fusion.weather.rainfall_mm_hr ?? 0} mm/hr
                  </p>
                </div>
              )}

              {active.context_fusion?.nearby_facilities && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 flex items-center gap-1.5">
                    <Hospital className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    Nearby Facilities
                  </h3>
                  <div className="space-y-2">
                    {active.context_fusion.nearby_facilities.map((fac) => (
                      <div
                        key={fac.name}
                        className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className={`font-semibold ${fac.status !== "operational" ? "line-through text-red-700" : "text-slate-900"}`}>
                            {fac.name}
                          </span>
                          <span className="font-mono text-[11px] text-blue-700">{fac.distance_km} km</span>
                        </div>
                        <div className="flex items-center justify-between text-[11px] text-slate-500">
                          <span>Status: {fac.status}</span>
                          <a
                            href={fac.navigation_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 font-medium text-blue-700 hover:underline"
                          >
                            Route <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="flex gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => navigate("/actions")}
                  className="flex-1 rounded-xl bg-blue-700 py-2 text-xs font-bold text-white hover:bg-blue-800"
                >
                  Open Action Center
                </button>
                <button
                  type="button"
                  onClick={() => navigate("/intelligence")}
                  className="flex-1 rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Inspect Details
                </button>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Click any map marker to inspect incident details.</p>
          )}
        </aside>
      </div>
    </div>
  );
};
