import React, { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, Eye, History, Search, X } from "lucide-react";
import { apiUrl, sahayakApi } from "../services/api";
import { useSahayak } from "../context/SahayakContext";
import { PriorityBadge, SimulatedPill, VerificationBadge } from "../components/StatusBadges";
import type { IncidentRecord } from "../types/sahayak";

export const IncidentHistoryPage: React.FC = () => {
  const { incidents, setSelectedIncident, refreshData, announce } = useSahayak();
  const [search, setSearch] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [detailIncident, setDetailIncident] = useState<IncidentRecord | null>(null);
  const navigate = useNavigate();

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return incidents.filter((i) => {
      if (priorityFilter !== "all" && i.priority !== priorityFilter) return false;
      if (statusFilter !== "all" && i.status !== statusFilter) return false;
      if (!q) return true;
      return (
        i.incident_id.toLowerCase().includes(q) ||
        i.incident_type.toLowerCase().includes(q) ||
        i.description.toLowerCase().includes(q) ||
        (i.location.address || "").toLowerCase().includes(q)
      );
    });
  }, [incidents, search, priorityFilter, statusFilter]);

  const markResolved = async (inc: IncidentRecord) => {
    const updated = await sahayakApi.updateIncident(inc.incident_id, {
      status: "resolved",
      additional_notes: "Marked resolved by operator from Incident History.",
      reanalyze: false,
    });
    setDetailIncident(updated);
    announce(`Incident ${inc.incident_id} marked resolved.`);
    await refreshData();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <History className="h-6 w-6 text-blue-700" aria-hidden="true" />
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Incident History &amp; Audit Archive</h1>
            <p className="text-xs text-slate-600">
              Search persisted incidents, inspect evidence &amp; timelines, and export PDF briefings.
            </p>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="surface-card rounded-2xl p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            aria-label="Filter incident history"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by ID, category, description, or location..."
            className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs text-slate-900"
          />
        </div>

        <select
          aria-label="Filter by priority"
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
        >
          <option value="all">All Priorities</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>

        <select
          aria-label="Filter by resolution status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
        >
          <option value="all">All Statuses</option>
          <option value="active">Active</option>
          <option value="monitoring">Monitoring</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      {/* Table */}
      <div className="surface-card overflow-hidden rounded-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-600">
              <tr>
                <th className="px-4 py-3">Incident ID</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Verification</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {filtered.map((inc) => (
                <tr key={inc.incident_id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-semibold text-blue-700">
                    <div className="flex items-center gap-1.5">
                      {inc.incident_id}
                      {inc.is_simulated && <SimulatedPill label="SIM" />}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-800">{inc.incident_type.replace(/_/g, " ")}</td>
                  <td className="px-4 py-3 text-slate-600">{inc.location.address || "Unconfirmed"}</td>
                  <td className="px-4 py-3">
                    <PriorityBadge priority={inc.priority} />
                  </td>
                  <td className="px-4 py-3">
                    <VerificationBadge status={inc.verification_status} />
                  </td>
                  <td className="px-4 py-3 uppercase font-semibold text-slate-700">{inc.status}</td>
                  <td className="px-4 py-3 text-slate-500">{new Date(inc.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => setDetailIncident(inc)}
                        className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-800 hover:bg-blue-100"
                      >
                        <Eye className="h-3 w-3" />
                        Details
                      </button>
                      <a
                        href={apiUrl(`/api/incidents/${encodeURIComponent(inc.incident_id)}/report.pdf`)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3 w-3" />
                        PDF
                      </a>
                    </div>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-slate-500">
                    No matching incidents found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Incident Details Modal */}
      {detailIncident && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="history-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="surface-card max-h-[88vh] w-full max-w-3xl overflow-y-auto rounded-2xl p-6 space-y-4 shadow-xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-bold text-blue-700">{detailIncident.incident_id}</span>
                  <PriorityBadge priority={detailIncident.priority} />
                  <VerificationBadge status={detailIncident.verification_status} />
                </div>
                <h2 id="history-modal-title" className="mt-1 text-lg font-bold text-slate-900">
                  {detailIncident.incident_type.replace(/_/g, " ").toUpperCase()}
                </h2>
              </div>
              <button
                type="button"
                aria-label="Close incident details"
                onClick={() => setDetailIncident(null)}
                className="rounded-lg p-1 text-slate-400 hover:text-slate-900"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <p className="text-sm text-slate-700">{detailIncident.description}</p>

            <div className="grid gap-3 md:grid-cols-2 text-xs">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1">
                <strong className="text-blue-800">Evidence ({detailIncident.evidence.length})</strong>
                {detailIncident.evidence.map((e, i) => (
                  <p key={i} className="text-slate-700">
                    [{e.verification_status}] {e.claim}
                  </p>
                ))}
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1">
                <strong className="text-blue-800">Timeline Updates ({detailIncident.updates.length})</strong>
                {detailIncident.updates.map((u, i) => (
                  <p key={i} className="text-slate-700">
                    • {u.update_description}
                  </p>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap justify-end gap-2 pt-2">
              {detailIncident.status !== "resolved" && (
                <button
                  type="button"
                  onClick={() => markResolved(detailIncident)}
                  className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100"
                >
                  Mark Resolved
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setSelectedIncident(detailIncident);
                  setDetailIncident(null);
                  navigate("/intelligence");
                }}
                className="rounded-xl bg-blue-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-blue-800"
              >
                Open in Intelligence Inspector
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
