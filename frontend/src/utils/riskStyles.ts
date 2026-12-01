import type { RiskLabel } from "../types/routing";

export const RISK_COLORS: Record<
  RiskLabel,
  { hex: string; bg: string; text: string; border: string }
> = {
  Low: {
    hex: "#10b981",
    bg: "bg-emerald-500/15",
    text: "text-emerald-300",
    border: "border-emerald-500/40",
  },
  Moderate: {
    hex: "#f59e0b",
    bg: "bg-amber-500/15",
    text: "text-amber-300",
    border: "border-amber-500/40",
  },
  High: {
    hex: "#f97316",
    bg: "bg-orange-500/15",
    text: "text-orange-300",
    border: "border-orange-500/40",
  },
  Severe: {
    hex: "#f43f5e",
    bg: "bg-rose-500/20",
    text: "text-rose-300",
    border: "border-rose-500/50",
  },
  "No Travel": {
    hex: "#dc2626",
    bg: "bg-red-600/25",
    text: "text-red-200",
    border: "border-red-500/70",
  },
};

export const ROUTE_STROKE_COLORS: Record<string, string> = {
  "route-a": "#38bdf8",
  "route-b": "#a78bfa",
  "route-c": "#2dd4bf",
};

export function formatDuration(minutes: number): string {
  const total = Math.round(minutes);
  const hours = Math.floor(total / 60);
  const mins = total % 60;
  return hours > 0 ? `${hours}h ${String(mins).padStart(2, "0")}m` : `${mins}m`;
}

export function formatEtaShort(isoString: string): string {
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) {
    return isoString;
  }
  return dt.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
