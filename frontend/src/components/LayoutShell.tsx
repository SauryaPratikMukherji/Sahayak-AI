import React, { useMemo, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  BrainCircuit,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  Flame,
  History,
  LayoutDashboard,
  MapPin,
  Menu,
  PlusCircle,
  Search,
  Settings,
  Shield,
  UserCircle2,
  X,
} from "lucide-react";
import { useSahayak } from "../context/SahayakContext";
import { PriorityBadge } from "./StatusBadges";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Command Center", icon: LayoutDashboard },
  { to: "/create", label: "Create Incident", icon: PlusCircle },
  { to: "/intelligence", label: "Intelligence Engine", icon: BrainCircuit },
  { to: "/map", label: "Live Map", icon: MapPin },
  { to: "/actions", label: "Action Center", icon: CheckSquare },
  { to: "/simulator", label: "Chaos Simulator", icon: Flame },
  { to: "/history", label: "Incident History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export const LayoutShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { incidents, setSelectedIncident, backendOnline } = useSahayak();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const navigate = useNavigate();

  const searchResults = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return incidents
      .filter(
        (i) =>
          i.incident_id.toLowerCase().includes(q) ||
          i.incident_type.toLowerCase().includes(q) ||
          i.description.toLowerCase().includes(q) ||
          (i.location.address || "").toLowerCase().includes(q)
      )
      .slice(0, 5);
  }, [incidents, searchQuery]);

  const urgentNotifications = useMemo(
    () => incidents.filter((i) => i.priority === "critical" || i.priority === "high").slice(0, 4),
    [incidents]
  );

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-blue-600 focus:px-4 focus:py-2 focus:text-sm focus:font-bold focus:text-white"
      >
        Skip to main content
      </a>

      {/* Top Navigation */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
        <div className="flex h-16 items-center justify-between gap-3 px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label="Toggle navigation menu"
              aria-expanded={mobileMenuOpen}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            <NavLink to="/" className="flex items-center gap-2.5 focus:outline-none">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-700 text-white shadow-sm">
                <Shield className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <span className="text-base font-bold tracking-tight text-slate-900">SAHAYAK</span>
                <p className="hidden text-[11px] text-slate-500 md:block">
                  From Human Chaos to Coordinated Action
                </p>
              </div>
            </NavLink>
          </div>

          {/* Global Search */}
          <div className="relative hidden max-w-md flex-1 sm:block">
            <label htmlFor="global-incident-search" className="sr-only">
              Search incidents by ID, category, or location
            </label>
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
              aria-hidden="true"
            />
            <input
              id="global-incident-search"
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search incidents, locations, IDs..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-sm text-slate-900 placeholder-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none"
            />
            {searchResults.length > 0 && (
              <div
                role="listbox"
                aria-label="Matching incidents"
                className="absolute left-0 right-0 top-12 z-40 rounded-xl border border-slate-200 bg-white p-2 shadow-lg"
              >
                {searchResults.map((inc) => (
                  <button
                    key={inc.incident_id}
                    type="button"
                    onClick={() => {
                      setSelectedIncident(inc);
                      setSearchQuery("");
                      navigate("/intelligence");
                    }}
                    className="flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-xs hover:bg-slate-50"
                  >
                    <div className="min-w-0">
                      <p className="font-mono font-semibold text-blue-700">{inc.incident_id}</p>
                      <p className="truncate text-slate-600">{inc.description}</p>
                    </div>
                    <PriorityBadge priority={inc.priority} />
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Right Status & Profile Controls */}
          <div className="flex items-center gap-2.5">
            <div
              className={`hidden items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium md:flex ${
                backendOnline
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "border-red-200 bg-red-50 text-red-800"
              }`}
              title="Backend API connection status"
            >
              <Activity className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{backendOnline ? "System Online" : "Backend Offline"}</span>
            </div>

            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((v) => !v)}
                aria-label={`Notifications (${urgentNotifications.length} urgent alerts)`}
                aria-expanded={notifOpen}
                className="relative rounded-xl border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50 hover:text-slate-900"
              >
                <Bell className="h-4 w-4" aria-hidden="true" />
                {urgentNotifications.length > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-red-600 text-[10px] font-bold text-white">
                    {urgentNotifications.length}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 top-12 z-40 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                      Priority Alerts
                    </span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-xs text-slate-500 hover:text-slate-900"
                    >
                      Close
                    </button>
                  </div>
                  <div className="space-y-2">
                    {urgentNotifications.map((inc) => (
                      <button
                        key={inc.incident_id}
                        type="button"
                        onClick={() => {
                          setSelectedIncident(inc);
                          setNotifOpen(false);
                          navigate("/actions");
                        }}
                        className="w-full rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-left hover:border-blue-300 hover:bg-blue-50/40"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-xs font-semibold text-blue-700">{inc.incident_id}</span>
                          <PriorityBadge priority={inc.priority} />
                        </div>
                        <p className="mt-1 line-clamp-2 text-xs text-slate-600">{inc.urgency_reason}</p>
                      </button>
                    ))}
                    {urgentNotifications.length === 0 && (
                      <p className="py-2 text-xs text-slate-500">No urgent alerts currently active.</p>
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="hidden items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 sm:flex">
              <UserCircle2 className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <span className="text-xs font-medium text-slate-700">Responder Console</span>
            </div>
          </div>
        </div>
      </header>

      <div className="flex flex-1">
        {/* Desktop Collapsible Sidebar */}
        <aside
          aria-label="Primary navigation"
          className={`hidden shrink-0 flex-col border-r border-slate-200 bg-white transition-all duration-200 lg:sticky lg:top-16 lg:flex lg:h-[calc(100vh-4rem)] lg:overflow-y-auto ${
            collapsed ? "w-20" : "w-64"
          }`}
        >
          <div className="flex items-center justify-end p-2">
            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              aria-expanded={!collapsed}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
            </button>
          </div>
          <nav className="flex-1 space-y-1 px-2.5 pb-6">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-blue-50 text-blue-800 border border-blue-200"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!collapsed && <span className="truncate">{label}</span>}
              </NavLink>
            ))}
          </nav>
          {!collapsed && (
            <div className="m-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
              <p className="font-semibold text-slate-800">Emergency Helpline (India)</p>
              <p className="mt-0.5">
                Dial <span className="font-mono font-bold text-red-600">112</span> for immediate rescue.
              </p>
            </div>
          )}
        </aside>

        {/* Mobile Drawer Navigation */}
        {mobileMenuOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div
              className="fixed inset-0 bg-slate-900/40"
              onClick={() => setMobileMenuOpen(false)}
              aria-hidden="true"
            />
            <nav
              aria-label="Mobile navigation"
              className="relative z-50 flex w-64 flex-col border-r border-slate-200 bg-white p-4 shadow-xl"
            >
              <div className="mb-4 flex items-center justify-between">
                <span className="text-sm font-bold text-slate-900">SAHAYAK</span>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  aria-label="Close menu"
                  className="rounded-lg p-1 text-slate-500 hover:text-slate-900"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
              <div className="space-y-1">
                {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === "/"}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${
                        isActive
                          ? "bg-blue-50 text-blue-800 border border-blue-200"
                          : "text-slate-600 hover:bg-slate-100"
                      }`
                    }
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    <span>{label}</span>
                  </NavLink>
                ))}
              </div>
            </nav>
          </div>
        )}

        {/* Main Content */}
        <main id="main-content" tabIndex={-1} className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl space-y-6">{children}</div>
        </main>
      </div>
    </div>
  );
};
