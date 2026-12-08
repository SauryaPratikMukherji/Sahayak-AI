import React from "react";
import { Accessibility, Lock, Server, Settings } from "lucide-react";
import { useSahayak } from "../context/SahayakContext";

export const SettingsPage: React.FC = () => {
  const {
    stats,
    reducedMotion,
    setReducedMotion,
    highContrast,
    setHighContrast,
    preferredLanguage,
    setPreferredLanguage,
  } = useSahayak();

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2.5">
        <Settings className="h-6 w-6 text-blue-700" aria-hidden="true" />
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Platform Settings &amp; Security Status</h1>
          <p className="text-xs text-slate-600">
            Configure accessibility preferences, regional language defaults, and inspect backend service posture.
          </p>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <section aria-labelledby="a11y-heading" className="surface-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Accessibility className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <h2 id="a11y-heading" className="text-base font-bold text-slate-900">
              Accessibility &amp; Regional Preferences
            </h2>
          </div>

          <label className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
            <div>
              <span className="font-semibold text-slate-900">Reduced Motion Mode</span>
              <p className="text-xs text-slate-500">Minimizes UI transitions and animations</p>
            </div>
            <input
              type="checkbox"
              checked={reducedMotion}
              onChange={(e) => setReducedMotion(e.target.checked)}
              className="h-4 w-4 accent-blue-700"
            />
          </label>

          <label className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
            <div>
              <span className="font-semibold text-slate-900">High Contrast Borders</span>
              <p className="text-xs text-slate-500">Strengthens card outlines for field visibility</p>
            </div>
            <input
              type="checkbox"
              checked={highContrast}
              onChange={(e) => setHighContrast(e.target.checked)}
              className="h-4 w-4 accent-blue-700"
            />
          </label>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1.5">
            <label htmlFor="pref-lang-select" className="block text-sm font-semibold text-slate-900">
              Default Operator Language
            </label>
            <select
              id="pref-lang-select"
              value={preferredLanguage}
              onChange={(e) => setPreferredLanguage(e.target.value as "en" | "bn" | "hi")}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
            >
              <option value="en">English</option>
              <option value="bn">Bengali (বাংলা)</option>
              <option value="hi">Hindi (हिन्दी)</option>
            </select>
          </div>
        </section>

        <section aria-labelledby="security-heading" className="surface-card rounded-2xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Lock className="h-4 w-4 text-blue-700" aria-hidden="true" />
            <h2 id="security-heading" className="text-base font-bold text-slate-900">
              API &amp; Security Architecture
            </h2>
          </div>

          <p className="text-xs text-slate-600">
            All API credentials (Gemini, Supabase, OpenWeather, Google Maps, NewsAPI) are stored strictly in backend
            environment variables and are never bundled into frontend code.
          </p>

          <div className="space-y-2">
            {Object.entries(stats?.source_connections || {}).map(([key, info]) => (
              <div
                key={key}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <div className="flex items-center gap-2">
                  <Server className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                  <span className="font-medium text-slate-800">{info.label}</span>
                </div>
                <span className="font-mono text-[11px] text-slate-600">{info.mode}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
};
