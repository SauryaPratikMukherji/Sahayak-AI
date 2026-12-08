import React, { useMemo, useState } from "react";
import { ExternalLink, Globe2, Hospital, Map as MapIcon, MapPin, Navigation } from "lucide-react";
import type { FacilityInfo, IncidentRecord } from "../types/sahayak";
import { PriorityBadge, SimulatedPill } from "./StatusBadges";

interface Props {
  incidents: IncidentRecord[];
  selectedIncident: IncidentRecord | null;
  onSelectIncident: (inc: IncidentRecord) => void;
  compact?: boolean;
}

const CITY_BOUNDS = {
  minLat: 8.0,
  maxLat: 32.0,
  minLon: 68.0,
  maxLon: 92.0,
};

function projectIndia(lat: number, lon: number): { x: number; y: number } {
  const x = ((lon - CITY_BOUNDS.minLon) / (CITY_BOUNDS.maxLon - CITY_BOUNDS.minLon)) * 100;
  const y = 100 - ((lat - CITY_BOUNDS.minLat) / (CITY_BOUNDS.maxLat - CITY_BOUNDS.minLat)) * 100;
  return {
    x: Math.min(92, Math.max(8, x)),
    y: Math.min(90, Math.max(10, y)),
  };
}

const PRIORITY_COLORS: Record<string, string> = {
  critical: "#dc2626",
  high: "#d97706",
  medium: "#0284c7",
  low: "#059669",
};

export const InteractiveTacticalMap: React.FC<Props> = ({
  incidents,
  selectedIncident,
  onSelectIncident,
  compact = false,
}) => {
  const [mapMode, setMapMode] = useState<"regional" | "street">("regional");

  const mappedIncidents = useMemo(
    () =>
      incidents.filter(
        (i) => typeof i.location.latitude === "number" && typeof i.location.longitude === "number"
      ),
    [incidents]
  );

  const facilities: FacilityInfo[] = useMemo(
    () => selectedIncident?.context_fusion?.nearby_facilities || [],
    [selectedIncident]
  );

  const selectedHasCoords =
    selectedIncident &&
    typeof selectedIncident.location.latitude === "number" &&
    typeof selectedIncident.location.longitude === "number";

  const osmEmbedUrl = useMemo(() => {
    if (!selectedHasCoords || !selectedIncident) return null;
    const lat = selectedIncident.location.latitude!;
    const lon = selectedIncident.location.longitude!;
    const delta = 0.025;
    return `https://www.openstreetmap.org/export/embed.html?bbox=${lon - delta}%2C${lat - delta}%2C${lon + delta}%2C${lat + delta}&layer=mapnik&marker=${lat}%2C${lon}`;
  }, [selectedHasCoords, selectedIncident]);

  const anyLiveFacility = facilities.some((f) => !f.is_simulated);

  return (
    <div className="surface-card rounded-2xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapPin className="h-4 w-4 text-blue-700" aria-hidden="true" />
          <h3 className="text-sm font-bold text-slate-900">
            Regional Incident Map (Indian Cities)
          </h3>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          {selectedHasCoords && (
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5">
              <button
                type="button"
                onClick={() => setMapMode("regional")}
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold ${
                  mapMode === "regional" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
                }`}
              >
                <Globe2 className="h-3 w-3" aria-hidden="true" />
                Regional
              </button>
              <button
                type="button"
                onClick={() => setMapMode("street")}
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold ${
                  mapMode === "street" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
                }`}
              >
                <MapIcon className="h-3 w-3" aria-hidden="true" />
                Live Street Map
              </button>
            </div>
          )}
          {!anyLiveFacility && <SimulatedPill label="DEMO / REFERENCE COORDS" />}
        </div>
      </div>

      {mapMode === "street" && osmEmbedUrl ? (
        <div
          className={`relative w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100 ${
            compact ? "h-64" : "h-[430px]"
          }`}
        >
          <iframe
            title={`Street map for ${selectedIncident?.incident_id}`}
            src={osmEmbedUrl}
            className="h-full w-full border-0"
            loading="lazy"
          />
        </div>
      ) : (
        <div
          className={`relative w-full overflow-hidden rounded-xl border border-slate-200 bg-sky-50/70 ${
            compact ? "h-64" : "h-[430px]"
          }`}
          role="region"
          aria-label="Interactive incident map"
        >
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="h-full w-full">
            <defs>
              <pattern id="map-grid-light" width="10" height="10" patternUnits="userSpaceOnUse">
                <path d="M 10 0 L 0 0 0 10" fill="none" stroke="#cbd5e1" strokeWidth="0.25" />
              </pattern>
            </defs>
            <rect width="100" height="100" fill="url(#map-grid-light)" />
            <path
              d="M 28 18 L 44 12 L 62 24 L 84 26 L 78 44 L 62 56 L 48 86 L 34 62 L 20 42 Z"
              fill="#f8fafc"
              stroke="#94a3b8"
              strokeWidth="0.5"
            />
          </svg>

          {[
            { name: "Delhi", lat: 28.6139, lon: 77.209 },
            { name: "Mumbai", lat: 19.076, lon: 72.8777 },
            { name: "Kolkata", lat: 22.5726, lon: 88.3639 },
            { name: "Bengaluru", lat: 12.9716, lon: 77.5946 },
          ].map((c) => {
            const pos = projectIndia(c.lat, c.lon);
            return (
              <div
                key={c.name}
                style={{ left: `${pos.x}%`, top: `${pos.y}%` }}
                className="pointer-events-none absolute -translate-x-1/2 translate-y-3 font-mono text-[10px] font-medium text-slate-500"
              >
                {c.name}
              </div>
            );
          })}

          {mappedIncidents.map((inc) => {
            const lat = inc.location.latitude!;
            const lon = inc.location.longitude!;
            const pos = projectIndia(lat, lon);
            const color = inc.status === "resolved" ? "#059669" : PRIORITY_COLORS[inc.priority] || "#0284c7";
            const isSelected = selectedIncident?.incident_id === inc.incident_id;

            return (
              <button
                key={inc.incident_id}
                type="button"
                onClick={() => onSelectIncident(inc)}
                style={{ left: `${pos.x}%`, top: `${pos.y}%` }}
                aria-label={`Select incident ${inc.incident_id} in ${inc.location.city || inc.location.address || "India"}, priority ${inc.priority}`}
                className={`group absolute -translate-x-1/2 -translate-y-1/2 rounded-full p-1 transition-transform ${
                  isSelected ? "z-20 scale-125 ring-2 ring-blue-600" : "z-10 hover:scale-110"
                }`}
              >
                <span
                  style={{ backgroundColor: color }}
                  className="block h-4 w-4 rounded-full border-2 border-white shadow-md"
                />
                <span className="pointer-events-none absolute left-1/2 top-5 -translate-x-1/2 whitespace-nowrap rounded-md border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-900 opacity-0 shadow-md group-hover:opacity-100 group-focus:opacity-100">
                  {inc.incident_id} ({inc.priority})
                </span>
              </button>
            );
          })}

          {!compact &&
            facilities.map((fac) => {
              const pos = projectIndia(fac.latitude, fac.longitude);
              const blocked = fac.status !== "operational";
              return (
                <div
                  key={fac.name}
                  style={{ left: `${pos.x}%`, top: `${pos.y}%` }}
                  title={`${fac.name} (${fac.status})`}
                  className={`absolute -translate-x-1/2 -translate-y-1/2 rounded-md border px-1.5 py-0.5 text-[9px] font-semibold shadow-sm ${
                    blocked
                      ? "border-red-300 bg-red-50 text-red-800 line-through"
                      : "border-emerald-300 bg-emerald-50 text-emerald-800"
                  }`}
                >
                  <Hospital className="inline h-2.5 w-2.5 mr-0.5" aria-hidden="true" />
                  {fac.name.split("—")[0].trim()}
                </div>
              );
            })}

          {mappedIncidents.length === 0 && (
            <div className="absolute inset-0 flex items-center justify-center text-xs text-slate-500">
              No geolocated incidents match current filter.
            </div>
          )}
        </div>
      )}

      {selectedIncident && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
          <div className="flex items-center gap-2 min-w-0">
            <span className="font-mono font-semibold text-blue-700">{selectedIncident.incident_id}</span>
            <PriorityBadge priority={selectedIncident.priority} />
            <span className="truncate text-slate-700">
              {selectedIncident.location.address || "Location unconfirmed"}
            </span>
          </div>
          {selectedIncident.location.latitude !== null && selectedIncident.location.longitude !== null && (
            <a
              href={`https://www.google.com/maps/search/?api=1&query=${selectedIncident.location.latitude},${selectedIncident.location.longitude}`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-medium text-blue-700 hover:text-blue-900"
            >
              <Navigation className="h-3.5 w-3.5" aria-hidden="true" />
              Open Coordinates
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          )}
        </div>
      )}
    </div>
  );
};
