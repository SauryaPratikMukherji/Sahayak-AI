import React from "react";
import { ShieldCheck } from "lucide-react";
import type { EvidenceItem, OverallVerificationStatus } from "../types/sahayak";
import { SimulatedPill, VerificationBadge } from "./StatusBadges";

interface Props {
  evidence: EvidenceItem[];
  overallStatus: OverallVerificationStatus;
}

export const VerificationPanel: React.FC<Props> = ({ evidence, overallStatus }) => {
  return (
    <section aria-labelledby="verification-panel-heading" className="surface-card rounded-2xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-blue-700" aria-hidden="true" />
          <h3 id="verification-panel-heading" className="text-base font-bold text-slate-900">
            Reality Verification Log
          </h3>
        </div>
        <VerificationBadge status={overallStatus} />
      </div>

      <p className="text-xs text-slate-600">
        Claims are never marked verified based on model confidence alone. Unconfirmed user reports and simulated feeds
        are explicitly distinguished from live external telemetry.
      </p>

      <div className="space-y-3">
        {evidence.map((item, idx) => (
          <div
            key={item.id || idx}
            className="rounded-xl border border-slate-200 bg-slate-50/80 p-3.5 space-y-2"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="text-sm font-medium text-slate-900">{item.claim}</p>
              <div className="flex items-center gap-2">
                {item.is_simulated && <SimulatedPill label="SIMULATED" />}
                <VerificationBadge status={item.verification_status} />
              </div>
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
              <span>
                <strong className="text-slate-800">Source:</strong> {item.source}
              </span>
              <span>
                <strong className="text-slate-800">Type:</strong>{" "}
                <code className="font-mono text-blue-700">{item.source_type}</code>
              </span>
              <span>
                <strong className="text-slate-800">Timestamp:</strong>{" "}
                {new Date(item.timestamp).toLocaleString()}
              </span>
            </div>
            <p className="text-xs text-slate-700">{item.reliability_explanation}</p>
          </div>
        ))}
        {evidence.length === 0 && (
          <p className="rounded-xl border border-slate-200 p-4 text-xs text-slate-500">
            No verification records extracted yet.
          </p>
        )}
      </div>
    </section>
  );
};
