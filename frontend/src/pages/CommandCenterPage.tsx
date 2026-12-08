import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  Database,
  Flame,
  PlusCircle,
  Radio,
} from "lucide-react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useSahayak } from "../context/SahayakContext";
import { InteractiveTacticalMap } from "../components/InteractiveTacticalMap";
import {
  Emergency112Banner,
  PriorityBadge,
  SimulatedPill,
  VerificationBadge,
} from "../components/StatusBadges";

const CHART_COLORS: Record<string, string> = {
  critical: "#dc2626",
  high: "#d97706",
  medium: "#0284c7",
  low: "#059669",
};

export const CommandCenterPage: React.FC = () => {
  const { stats, incidents, selectedIncident, setSelectedIncident, loading, error, refreshData } =
    useSahayak();
  const navigate = useNavigate();

  const priorityData = Object.entries(
    stats?.priority_distribution || { critical: 0, high: 0, medium: 0, low: 0 }
  ).map(([name, value]) => ({
    name: name.toUpperCase(),
    key: name,
    count: value,
  }));

  const kpis = [
    {
      label: "Total Incidents",
      value: stats?.total_incidents ?? 0,
      icon: Activity,
      accent: "text-blue-700 bg-blue-50",
      sub: `${stats?.simulated_incidents ?? 0} labeled simulated`,
    },
    {
      label: "Active Incidents",
      value: stats?.active_incidents ?? 0,
      icon: Radio,
      accent: "text-sky-700 bg-sky-50",
      sub: "Monitoring & active triage",
    },
    {
      label: "High-Priority Active",
      value: stats?.high_priority_incidents ?? 0,
      icon: AlertOctagon,
      accent: "text-red-700 bg-red-50",
      sub: "Critical & High urgency",
    },
    {
      label: "Resolved Incidents",
      value: stats?.resolved_incidents ?? 0,
      icon: CheckCircle2,
      accent: "text-emerald-700 bg-emerald-50",
      sub: "Completed response cycle",
    },
  ];

  return (
    <div className="space-y-6">
      <Emergency112Banner />

      {/* Overview Header */}
      <motion.section
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        className="surface-card rounded-2xl p-6 flex flex-col gap-4 md:flex-row md:items-center md:justify-between"
      >
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center rounded-md border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-800">
              Emergency Triage &amp; Action Coordination
            </span>
            <SimulatedPill label="INITIAL DEMO DATA LABELED" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Operations Command Center
          </h1>
          <p className="max-w-2xl text-sm text-slate-600">
            Consolidating citizen voice notes, photographs, medical records, weather, and road context into verified,
            human-approved response actions.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link
            to="/create"
            className="inline-flex items-center gap-2 rounded-xl bg-blue-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-800"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            New Incident Intake
          </Link>
          <Link
            to="/simulator"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 shadow-sm hover:bg-slate-50"
          >
            <Flame className="h-4 w-4 text-amber-600" aria-hidden="true" />
            Chaos Simulator
          </Link>
        </div>
      </motion.section>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-4 flex items-center justify-between gap-4 text-sm text-red-800"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={() => refreshData()}
            className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <section aria-label="Incident key metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map(({ label, value, icon: Icon, accent, sub }) => (
          <div key={label} className="surface-card rounded-2xl p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">{label}</span>
              <span className={`rounded-lg p-2 ${accent}`}>
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
            </div>
            <p className="text-3xl font-bold text-slate-900">{loading ? "—" : value}</p>
            <p className="text-xs text-slate-500">{sub}</p>
          </div>
        ))}
      </section>

      {/* Main Analytics + Map Row */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section aria-labelledby="priority-chart-heading" className="surface-card rounded-2xl p-5 lg:col-span-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 id="priority-chart-heading" className="text-base font-bold text-slate-900">
              Incident Priority Distribution
            </h2>
            <span className="text-xs text-slate-500">Live &amp; Demo records</span>
          </div>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={priorityData} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
                <XAxis dataKey="name" stroke="#64748b" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#ffffff",
                    borderColor: "#e2e8f0",
                    borderRadius: "10px",
                    color: "#0f172a",
                    fontSize: "12px",
                    boxShadow: "0 4px 12px rgba(15, 23, 42, 0.08)",
                  }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {priorityData.map((entry) => (
                    <Cell key={entry.key} fill={CHART_COLORS[entry.key] || "#0284c7"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <div className="lg:col-span-7">
          <InteractiveTacticalMap
            incidents={incidents}
            selectedIncident={selectedIncident}
            onSelectIncident={(inc) => setSelectedIncident(inc)}
            compact
          />
        </div>
      </div>

      {/* Recent Activity + Data Sources */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section aria-labelledby="recent-reports-heading" className="surface-card rounded-2xl p-5 lg:col-span-8 space-y-4">
          <div className="flex items-center justify-between">
            <h2 id="recent-reports-heading" className="text-base font-bold text-slate-900">
              Recent Incident Briefings &amp; Activity
            </h2>
            <Link to="/history" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 hover:text-blue-900">
              View All <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>

          <div className="space-y-3">
            {(stats?.recent_incidents || []).slice(0, 4).map((inc) => (
              <div
                key={inc.incident_id}
                className="flex flex-col gap-2 rounded-xl border border-slate-200 bg-slate-50/70 p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-blue-700">{inc.incident_id}</span>
                    <PriorityBadge priority={inc.priority} />
                    <VerificationBadge status={inc.verification_status} />
                    {inc.is_simulated && <SimulatedPill label="SIMULATED" />}
                  </div>
                  <p className="text-sm font-medium text-slate-900 truncate">
                    {inc.language_response.english_briefing || inc.description}
                  </p>
                  <p className="text-xs text-slate-500">
                    {inc.location.address || "Location pending"} • {inc.recommended_actions.length} action(s) •{" "}
                    {new Date(inc.updated_at).toLocaleString()}
                  </p>
                </div>
                <div className="flex shrink-0 gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedIncident(inc);
                      navigate("/intelligence");
                    }}
                    className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-800 hover:bg-blue-100"
                  >
                    Inspect Details
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedIncident(inc);
                      navigate("/actions");
                    }}
                    className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    Actions
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section aria-labelledby="sources-status-heading" className="surface-card rounded-2xl p-5 lg:col-span-4 space-y-4">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <h2 id="sources-status-heading" className="text-base font-bold text-slate-900">
              External Data Sources
            </h2>
          </div>
          <p className="text-xs text-slate-600">
            Live integration status. Simulated feeds are always labeled and never presented as live telemetry.
          </p>
          <div className="space-y-2.5">
            {Object.entries(stats?.source_connections || {}).map(([key, src]) => (
              <div
                key={key}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5"
              >
                <div>
                  <p className="text-xs font-semibold text-slate-900">{src.label}</p>
                  <p className="font-mono text-[10px] text-slate-500">{src.mode}</p>
                </div>
                <span
                  className={`rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${
                    src.configured
                      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                      : "border-slate-300 bg-slate-100 text-slate-700"
                  }`}
                >
                  {src.configured ? "LIVE" : "DEMO"}
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
};
