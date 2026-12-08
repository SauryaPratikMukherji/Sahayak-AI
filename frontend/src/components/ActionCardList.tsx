import React, { useState } from "react";
import {
  Check,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  Eye,
  Play,
  ShieldAlert,
  X,
} from "lucide-react";
import { apiUrl, sahayakApi } from "../services/api";
import { useSahayak } from "../context/SahayakContext";
import type { ActionItem } from "../types/sahayak";
import { ActionStatusBadge, PriorityBadge } from "./StatusBadges";

interface Props {
  actions: ActionItem[];
  incidentId: string;
  onActionUpdated?: (updated: ActionItem) => void;
}

export const ActionCardList: React.FC<Props> = ({ actions, incidentId, onActionUpdated }) => {
  const { refreshData, announce } = useSahayak();
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmAction, setConfirmAction] = useState<ActionItem | null>(null);
  const [recipient, setRecipient] = useState("Authorized Family / Responder Contact");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const handleTransition = async (
    action: ActionItem,
    step: "review" | "approve" | "reject" | "execute"
  ) => {
    setBusyId(action.id);
    setActionError(null);
    try {
      let updated: ActionItem;
      if (step === "review") updated = await sahayakApi.reviewAction(action.id);
      else if (step === "approve") updated = await sahayakApi.approveAction(action.id);
      else if (step === "reject") updated = await sahayakApi.rejectAction(action.id);
      else updated = await sahayakApi.executeAction(action.id, recipient);

      announce(`Action ${updated.action_title} is now ${updated.approval_status}`);
      onActionUpdated?.(updated);
      await refreshData();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Action update failed");
    } finally {
      setBusyId(null);
      setConfirmAction(null);
    }
  };

  const copyPayload = (id: string, text: string) => {
    navigator.clipboard?.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <div className="space-y-4">
      {actionError && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          {actionError}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600 shadow-sm">
        <span>
          Approval Workflow:{" "}
          <strong className="text-slate-900">PROPOSED → REVIEWED → APPROVED → EXECUTED → COMPLETED</strong>
        </span>
        <a
          href={apiUrl(`/api/incidents/${encodeURIComponent(incidentId)}/report.pdf`)}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 font-semibold text-blue-800 hover:bg-blue-100"
        >
          <Download className="h-3.5 w-3.5" aria-hidden="true" />
          Download Full PDF Report
        </a>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {actions.map((act) => {
          const isBusy = busyId === act.id;
          const navUrl = typeof act.result_payload?.navigation_url === "string" ? act.result_payload.navigation_url : null;
          const briefingText =
            typeof act.result_payload?.briefing_text === "string" ? act.result_payload.briefing_text : null;
          const draftMsg =
            typeof act.result_payload?.draft_message === "string" ? act.result_payload.draft_message : null;

          return (
            <article
              key={act.id}
              className="surface-card flex flex-col justify-between rounded-2xl p-4 space-y-3"
            >
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <span className="font-mono text-[11px] text-slate-500">{act.id}</span>
                    <h4 className="text-sm font-bold text-slate-900">{act.action_title}</h4>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <PriorityBadge priority={act.priority} />
                    <ActionStatusBadge status={act.approval_status} />
                  </div>
                </div>

                <p className="text-xs text-slate-700">{act.explanation}</p>
                <p className="text-xs text-slate-600">
                  <strong className="text-slate-800">Reason:</strong> {act.reason}
                </p>

                {act.relevant_evidence.length > 0 && (
                  <div className="text-[11px] text-slate-600">
                    <strong className="text-slate-800">Evidence:</strong>{" "}
                    {act.relevant_evidence.join(" • ")}
                  </div>
                )}

                {act.required_information.length > 0 && (
                  <div className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-900">
                    <strong>Required Info:</strong> {act.required_information.join(", ")}
                  </div>
                )}

                {(briefingText || draftMsg) && (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold uppercase tracking-wider text-emerald-800">
                        Generated Output
                      </span>
                      <button
                        type="button"
                        onClick={() => copyPayload(act.id, briefingText || draftMsg || "")}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-700 hover:text-blue-900"
                      >
                        <Copy className="h-3 w-3" aria-hidden="true" />
                        {copiedId === act.id ? "Copied" : "Copy"}
                      </button>
                    </div>
                    <pre className="whitespace-pre-wrap font-mono text-[11px] text-slate-800">
                      {briefingText || draftMsg}
                    </pre>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
                {act.approval_status === "PROPOSED" && (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleTransition(act, "review")}
                    className="inline-flex items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-xs font-semibold text-sky-800 hover:bg-sky-100 disabled:opacity-50"
                  >
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    Mark Reviewed
                  </button>
                )}

                {(act.approval_status === "PROPOSED" ||
                  act.approval_status === "REVIEWED" ||
                  act.approval_status === "PENDING") && (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleTransition(act, "approve")}
                    className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1.5 text-xs font-semibold text-blue-800 hover:bg-blue-100 disabled:opacity-50"
                  >
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    Approve
                  </button>
                )}

                {act.approval_status === "APPROVED" && (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => setConfirmAction(act)}
                    className="inline-flex items-center gap-1 rounded-lg bg-blue-700 px-3 py-1.5 text-xs font-bold text-white shadow-sm hover:bg-blue-800 disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" aria-hidden="true" />
                    Execute Action
                  </button>
                )}

                {act.approval_status !== "COMPLETED" && act.approval_status !== "REJECTED" && (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleTransition(act, "reject")}
                    className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-semibold text-red-800 hover:bg-red-100 disabled:opacity-50"
                  >
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                    Reject
                  </button>
                )}

                {navUrl && (
                  <a
                    href={navUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="ml-auto inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:border-blue-300 hover:text-blue-800"
                  >
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    Open Maps
                  </a>
                )}

                {act.approval_status === "COMPLETED" && (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Completed &amp; Logged
                  </span>
                )}
              </div>
            </article>
          );
        })}
      </div>

      {/* Explicit Human Approval Execution Confirmation Dialog */}
      {confirmAction && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-exec-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="surface-card w-full max-w-md rounded-2xl p-6 space-y-4 shadow-xl">
            <div className="flex items-start gap-3">
              <ShieldAlert className="h-6 w-6 shrink-0 text-amber-600" aria-hidden="true" />
              <div>
                <h4 id="confirm-exec-title" className="text-base font-bold text-slate-900">
                  Confirm Human-Approved Execution
                </h4>
                <p className="mt-1 text-xs text-slate-600">
                  You are executing <strong>{confirmAction.action_title}</strong>. SAHAYAK prepares verified outputs for
                  human operators and never auto-dispatches emergency services without confirmation.
                </p>
              </div>
            </div>

            {confirmAction.action_type === "contact_message" && (
              <div>
                <label htmlFor="recipient-input" className="block text-xs font-medium text-slate-700">
                  Authorized Recipient Label
                </label>
                <input
                  id="recipient-input"
                  type="text"
                  value={recipient}
                  onChange={(e) => setRecipient(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
                />
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setConfirmAction(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleTransition(confirmAction, "execute")}
                className="rounded-xl bg-blue-700 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-blue-800"
              >
                Confirm &amp; Execute
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
