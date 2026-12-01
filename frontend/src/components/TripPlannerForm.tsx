import { useEffect, useState } from "react";
import { CalendarClock, Loader2, MapPin, Navigation, Scale, ShieldAlert } from "lucide-react";
import { fetchPlaceSuggestions } from "../api/routingClient";
import type { GeoPoint, RouteAnalyzeRequest, SamplingInterval } from "../types/routing";

interface TripPlannerFormProps {
  loading: boolean;
  onSubmit: (request: RouteAnalyzeRequest) => void;
}

const CORRIDOR_PRESETS = [
  { label: "Chicago -> Denver", origin: "Chicago, IL", destination: "Denver, CO" },
  { label: "Buffalo -> Boston", origin: "Buffalo, NY", destination: "Boston, MA" },
  { label: "Seattle -> Salt Lake", origin: "Seattle, WA", destination: "Salt Lake City, UT" },
  { label: "Dallas -> Kansas City", origin: "Dallas, TX", destination: "Kansas City, MO" },
];

const LOAD_PRESETS = [18000, 35000, 45000, 78000];
const INTERVAL_OPTIONS: SamplingInterval[] = [10, 25, 50];

function defaultDepartureLocal(): string {
  const dt = new Date(Date.now() + 30 * 60 * 1000);
  dt.setMinutes(0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

interface LocationFieldProps {
  label: string;
  value: string;
  placeholder: string;
  onChange: (value: string) => void;
}

function LocationField({ label, value, placeholder, onChange }: LocationFieldProps) {
  const [suggestions, setSuggestions] = useState<GeoPoint[]>([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const trimmed = value.trim();
    if (trimmed.length < 3 || !open) {
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const res = await fetchPlaceSuggestions(trimmed, controller.signal);
        setSuggestions(res);
      } catch {
        // Ignore aborted lookups while typing
      }
    }, 280);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [value, open]);

  return (
    <div className="relative">
      <label className="mb-1 flex items-center gap-1.5 text-xs font-medium text-slate-300">
        <MapPin className="h-3.5 w-3.5 text-sky-400" />
        {label}
      </label>
      <input
        type="text"
        value={value}
        placeholder={placeholder}
        onFocus={() => setOpen(true)}
        onBlur={() => window.setTimeout(() => setOpen(false), 180)}
        onChange={(e) => {
          onChange(e.target.value);
          setOpen(true);
        }}
        className="w-full rounded-lg border border-slate-700 bg-slate-900/90 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 outline-none transition focus:border-sky-500"
        required
      />
      {open && suggestions.length > 0 && (
        <ul className="absolute z-30 mt-1 max-h-48 w-full overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 shadow-xl">
          {suggestions.map((item) => (
            <li key={`${item.lat}-${item.lng}-${item.display_name}`}>
              <button
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  onChange(item.display_name);
                  setSuggestions([]);
                  setOpen(false);
                }}
                className="block w-full px-3 py-2 text-left text-xs text-slate-200 hover:bg-slate-800"
              >
                {item.display_name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function TripPlannerForm({ loading, onSubmit }: TripPlannerFormProps) {
  const [origin, setOrigin] = useState("Chicago, IL");
  const [destination, setDestination] = useState("Denver, CO");
  const [departureLocal, setDepartureLocal] = useState(defaultDepartureLocal);
  const [loadWeight, setLoadWeight] = useState(42000);
  const [intervalMiles, setIntervalMiles] = useState<SamplingInterval>(25);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const parsed = new Date(departureLocal);
    const isoDeparture = Number.isNaN(parsed.getTime())
      ? new Date().toISOString()
      : parsed.toISOString();

    onSubmit({
      origin,
      destination,
      departure_time: isoDeparture,
      load_weight_lbs: Number.isFinite(loadWeight) ? loadWeight : 0,
      checkpoint_interval_miles: intervalMiles,
    });
  };

  const activeRuleHint =
    loadWeight > 40000
      ? "Heavy Load (>40k lb): 35-44 mph winds escalate to Severe; 45-54 mph escalates to No Travel."
      : loadWeight > 30000
        ? "Mid-Heavy Load (>30k lb): 45-54 mph winds escalate to No Travel."
        : "Standard Load (<=30k lb): Base wind thresholds apply; >=55 mph is No Travel.";

  return (
    <form onSubmit={handleSubmit} className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold tracking-wide text-slate-100 uppercase">
          Trip Parameters
        </h2>
        <div className="flex flex-wrap gap-1.5">
          {CORRIDOR_PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => {
                setOrigin(preset.origin);
                setDestination(preset.destination);
              }}
              className="rounded-md border border-slate-700 bg-slate-800/80 px-2 py-0.5 text-[11px] text-slate-300 transition hover:border-sky-500/60 hover:text-sky-300"
            >
              {preset.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3">
        <LocationField
          label="Origin"
          value={origin}
          placeholder="City, state, address, or lat,lng"
          onChange={setOrigin}
        />
        <LocationField
          label="Destination"
          value={destination}
          placeholder="City, state, address, or lat,lng"
          onChange={setDestination}
        />
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <label className="mb-1 flex items-center gap-1.5 text-xs font-medium text-slate-300">
            <CalendarClock className="h-3.5 w-3.5 text-sky-400" />
            Departure Date & Time
          </label>
          <input
            type="datetime-local"
            value={departureLocal}
            onChange={(e) => setDepartureLocal(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-900/90 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
            required
          />
        </div>

        <div>
          <label className="mb-1 flex items-center gap-1.5 text-xs font-medium text-slate-300">
            <Scale className="h-3.5 w-3.5 text-sky-400" />
            Load Weight (lbs)
          </label>
          <input
            type="number"
            min={0}
            max={200000}
            step={500}
            value={loadWeight}
            onChange={(e) => setLoadWeight(Math.max(0, Number(e.target.value)))}
            className="w-full rounded-lg border border-slate-700 bg-slate-900/90 px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
            required
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-slate-400">Load presets:</span>
          {LOAD_PRESETS.map((wt) => (
            <button
              key={wt}
              type="button"
              onClick={() => setLoadWeight(wt)}
              className={`rounded px-2 py-0.5 text-[11px] font-medium transition ${
                loadWeight === wt
                  ? "bg-sky-500 text-slate-950"
                  : "bg-slate-800 text-slate-300 hover:bg-slate-700"
              }`}
            >
              {(wt / 1000).toFixed(0)}k lb
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1.5">
          <span className="text-[11px] text-slate-400">Sample every:</span>
          {INTERVAL_OPTIONS.map((mi) => (
            <button
              key={mi}
              type="button"
              onClick={() => setIntervalMiles(mi)}
              className={`rounded px-2.5 py-0.5 text-xs font-semibold transition ${
                intervalMiles === mi
                  ? "bg-emerald-500 text-slate-950"
                  : "bg-slate-800 text-slate-300 hover:bg-slate-700"
              }`}
            >
              {mi} mi
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-start gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-[11px] text-slate-300">
        <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
        <span>{activeRuleHint}</span>
      </div>

      <button
        type="submit"
        disabled={loading}
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {loading ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Evaluating 3 Corridors & Weather...
          </>
        ) : (
          <>
            <Navigation className="h-4 w-4" />
            Analyze 3 Routes & Weather Risk
          </>
        )}
      </button>
    </form>
  );
}
