import React from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, PhoneCall, ShieldAlert, XCircle } from "lucide-react";
import type {
  ActionApprovalStatus,
  ClaimVerificationStatus,
  OverallVerificationStatus,
  PriorityLevel,
} from "../types/sahayak";

export const PriorityBadge: React.FC<{ priority: PriorityLevel }> = ({ priority }) => {
  const styles: Record<PriorityLevel, string> = {
    critical: "bg-red-50 text-red-800 border-red-200",
    high: "bg-amber-50 text-amber-800 border-amber-200",
    medium: "bg-sky-50 text-sky-800 border-sky-200",
    low: "bg-emerald-50 text-emerald-800 border-emerald-200",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide ${styles[priority]}`}
    >
      {priority}
    </span>
  );
};

export const VerificationBadge: React.FC<{ status: ClaimVerificationStatus | OverallVerificationStatus }> = ({
  status,
}) => {
  const norm = status.toUpperCase();
  if (norm === "VERIFIED") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
        VERIFIED
      </span>
    );
  }
  if (norm === "PARTIALLY_VERIFIED") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-800">
        <CheckCircle2 className="h-3.5 w-3.5 text-blue-600" aria-hidden="true" />
        PARTIALLY VERIFIED
      </span>
    );
  }
  if (norm === "CONFLICTING") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-red-200 bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-800">
        <XCircle className="h-3.5 w-3.5 text-red-600" aria-hidden="true" />
        CONFLICTING
      </span>
    );
  }
  if (norm === "UNKNOWN") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
        <HelpCircle className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
        UNKNOWN
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
      <AlertTriangle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
      UNVERIFIED
    </span>
  );
};

export const ActionStatusBadge: React.FC<{ status: ActionApprovalStatus }> = ({ status }) => {
  const styles: Record<ActionApprovalStatus, string> = {
    PROPOSED: "border-slate-200 bg-slate-100 text-slate-700",
    REVIEWED: "border-sky-200 bg-sky-50 text-sky-800",
    APPROVED: "border-blue-200 bg-blue-50 text-blue-800",
    EXECUTED: "border-indigo-200 bg-indigo-50 text-indigo-800",
    COMPLETED: "border-emerald-200 bg-emerald-50 text-emerald-800",
    REJECTED: "border-red-200 bg-red-50 text-red-800",
    FAILED: "border-red-300 bg-red-100 text-red-900",
    PENDING: "border-amber-200 bg-amber-50 text-amber-800",
  };
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 font-mono text-[11px] font-semibold ${styles[status]}`}>
      {status}
    </span>
  );
};

export const SimulatedPill: React.FC<{ label?: string }> = ({ label = "SIMULATED DATA" }) => (
  <span className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-slate-700">
    {label}
  </span>
);

export const Emergency112Banner: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div
    role="alert"
    className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 ${
      compact ? "py-2.5" : "py-3"
    } text-red-950`}
  >
    <div className="flex items-start gap-2.5 text-xs sm:text-sm">
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-red-600" aria-hidden="true" />
      <p>
        <strong className="font-semibold text-red-900">Safety &amp; Clinical Guardrail:</strong> SAHAYAK provides
        triage coordination only — never a medical diagnosis or automated dispatch.{" "}
        <span className="font-medium">Do not wait for analysis in life-threatening emergencies.</span>
      </p>
    </div>
    <a
      href="tel:112"
      className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-bold text-white shadow-sm hover:bg-red-700"
    >
      <PhoneCall className="h-3.5 w-3.5" aria-hidden="true" />
      India Emergency: 112
    </a>
  </div>
);
