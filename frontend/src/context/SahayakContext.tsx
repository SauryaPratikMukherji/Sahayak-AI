import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { sahayakApi } from "../services/api";
import type { DashboardStats, IncidentRecord } from "../types/sahayak";

interface SahayakContextValue {
  stats: DashboardStats | null;
  incidents: IncidentRecord[];
  selectedIncident: IncidentRecord | null;
  setSelectedIncident: (inc: IncidentRecord | null) => void;
  backendOnline: boolean;
  loading: boolean;
  error: string | null;
  announcement: string;
  announce: (msg: string) => void;
  refreshData: () => Promise<void>;
  reducedMotion: boolean;
  setReducedMotion: (v: boolean) => void;
  highContrast: boolean;
  setHighContrast: (v: boolean) => void;
  preferredLanguage: "en" | "bn" | "hi";
  setPreferredLanguage: (lang: "en" | "bn" | "hi") => void;
}

const SahayakContext = createContext<SahayakContextValue | undefined>(undefined);

export const SahayakProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [incidents, setIncidents] = useState<IncidentRecord[]>([]);
  const [selectedIncident, setSelectedIncident] = useState<IncidentRecord | null>(null);
  const [backendOnline, setBackendOnline] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState<string>("");
  const [reducedMotion, setReducedMotion] = useState<boolean>(false);
  const [highContrast, setHighContrast] = useState<boolean>(false);
  const [preferredLanguage, setPreferredLanguage] = useState<"en" | "bn" | "hi">("en");

  const announce = useCallback((msg: string) => {
    setAnnouncement(msg);
  }, []);

  const refreshData = useCallback(async () => {
    try {
      setError(null);
      const [dash, list] = await Promise.all([
        sahayakApi.getDashboardStats(),
        sahayakApi.listIncidents(),
      ]);
      setStats(dash);
      setIncidents(list);
      setBackendOnline(true);
      setSelectedIncident((prev) => {
        if (!prev) return list[0] ?? null;
        return list.find((i) => i.incident_id === prev.incident_id) ?? list[0] ?? null;
      });
    } catch (err) {
      setBackendOnline(false);
      setError(err instanceof Error ? err.message : "Unable to connect to SAHAYAK AI backend.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshData();
  }, [refreshData]);

  return (
    <SahayakContext.Provider
      value={{
        stats,
        incidents,
        selectedIncident,
        setSelectedIncident,
        backendOnline,
        loading,
        error,
        announcement,
        announce,
        refreshData,
        reducedMotion,
        setReducedMotion,
        highContrast,
        setHighContrast,
        preferredLanguage,
        setPreferredLanguage,
      }}
    >
      <div className={`${reducedMotion ? "reduced-motion" : ""} ${highContrast ? "high-contrast" : ""}`}>
        <div className="sr-only" aria-live="polite" aria-atomic="true">
          {announcement}
        </div>
        {children}
      </div>
    </SahayakContext.Provider>
  );
};

export function useSahayak(): SahayakContextValue {
  const ctx = useContext(SahayakContext);
  if (!ctx) {
    throw new Error("useSahayak must be used inside SahayakProvider");
  }
  return ctx;
}
