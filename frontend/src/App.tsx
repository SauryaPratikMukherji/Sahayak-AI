import React, { Suspense, lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { LayoutShell } from "./components/LayoutShell";
import { SahayakProvider } from "./context/SahayakContext";

const CommandCenterPage = lazy(() =>
  import("./pages/CommandCenterPage").then((m) => ({ default: m.CommandCenterPage }))
);
const CreateIncidentPage = lazy(() =>
  import("./pages/CreateIncidentPage").then((m) => ({ default: m.CreateIncidentPage }))
);
const IntelligenceEnginePage = lazy(() =>
  import("./pages/IntelligenceEnginePage").then((m) => ({ default: m.IntelligenceEnginePage }))
);
const LiveMapPage = lazy(() =>
  import("./pages/LiveMapPage").then((m) => ({ default: m.LiveMapPage }))
);
const ActionCenterPage = lazy(() =>
  import("./pages/ActionCenterPage").then((m) => ({ default: m.ActionCenterPage }))
);
const ChaosSimulatorPage = lazy(() =>
  import("./pages/ChaosSimulatorPage").then((m) => ({ default: m.ChaosSimulatorPage }))
);
const IncidentHistoryPage = lazy(() =>
  import("./pages/IncidentHistoryPage").then((m) => ({ default: m.IncidentHistoryPage }))
);
const SettingsPage = lazy(() =>
  import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);

const RouteFallback: React.FC = () => (
  <div className="surface-card rounded-2xl p-8 text-center text-sm text-slate-600">
    Loading SAHAYAK module...
  </div>
);

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <SahayakProvider>
        <LayoutShell>
          <Suspense fallback={<RouteFallback />}>
            <Routes>
              <Route path="/" element={<CommandCenterPage />} />
              <Route path="/create" element={<CreateIncidentPage />} />
              <Route path="/intelligence" element={<IntelligenceEnginePage />} />
              <Route path="/map" element={<LiveMapPage />} />
              <Route path="/actions" element={<ActionCenterPage />} />
              <Route path="/simulator" element={<ChaosSimulatorPage />} />
              <Route path="/history" element={<IncidentHistoryPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </LayoutShell>
      </SahayakProvider>
    </BrowserRouter>
  );
};

export default App;
