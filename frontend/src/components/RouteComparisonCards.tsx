import { AlertTriangle, Award, Clock, Route as RouteIcon } from "lucide-react";
import type { AnalyzedRoute, RouteRecommendation } from "../types/routing";
import {
  RISK_COLORS,
  ROUTE_STROKE_COLORS,
  formatDuration,
  formatEtaShort,
} from "../utils/riskStyles";

interface RouteComparisonCardsProps {
  routes: AnalyzedRoute[];
  recommendation: RouteRecommendation;
  selectedRouteId: string;
  onSelectRoute: (routeId: string) => void;
}

export function RouteComparisonCards({
  routes,
  recommendation,
  selectedRouteId,
  onSelectRoute,
}: RouteComparisonCardsProps) {
  return (
    <div className="space-y-3">
      <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3.5">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-emerald-300">
          <Award className="h-4 w-4" />
          Recommended: {recommendation.recommended_route_name}
        </div>
        <p className="mt-1 text-xs leading-relaxed text-slate-200">
          {recommendation.reason}
        </p>
      </div>

      <div className="space-y-2.5">
        {routes.map((route) => {
          const isSelected = route.route_id === selectedRouteId;
          const badge = RISK_COLORS[route.summary.max_risk_level];
          const stroke = ROUTE_STROKE_COLORS[route.route_id] ?? "#38bdf8";

          return (
            <button
              key={route.route_id}
              type="button"
              onClick={() => onSelectRoute(route.route_id)}
              className={`w-full rounded-xl border p-3.5 text-left transition ${
                isSelected
                  ? "border-sky-400 bg-slate-800/90 shadow-lg shadow-sky-950/40"
                  : "border-slate-800 bg-slate-900/70 hover:border-slate-700"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    className="h-3 w-3 rounded-full"
                    style={{ backgroundColor: stroke }}
                  />
                  <span className="text-sm font-semibold text-slate-100">
                    {route.name}
                  </span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-300">
                    Rank #{route.rank}
                  </span>
                  {route.is_recommended && (
                    <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                      Best
                    </span>
                  )}
                </div>

                <span
                  className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${badge.bg} ${badge.text} ${badge.border}`}
                >
                  Peak: {route.summary.max_risk_level}
                </span>
              </div>

              <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
                <RouteIcon className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate">{route.via_summary}</span>
              </div>

              <div className="mt-2.5 grid grid-cols-3 gap-2 text-xs">
                <div className="rounded-lg bg-slate-950/60 px-2 py-1.5">
                  <div className="text-[10px] text-slate-400">Distance</div>
                  <div className="font-semibold text-slate-100">
                    {route.distance_miles.toFixed(0)} mi
                  </div>
                </div>
                <div className="rounded-lg bg-slate-950/60 px-2 py-1.5">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <Clock className="h-3 w-3" /> Travel
                  </div>
                  <div className="font-semibold text-slate-100">
                    {formatDuration(route.duration_minutes)}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-950/60 px-2 py-1.5">
                  <div className="text-[10px] text-slate-400">Avg Risk</div>
                  <div className="font-semibold text-slate-100">
                    {route.summary.average_risk_score.toFixed(2)} / 4
                  </div>
                </div>
              </div>

              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-300">
                <span>
                  Severe:{" "}
                  <strong className="text-rose-300">
                    {route.summary.severe_miles.toFixed(1)} mi
                  </strong>
                </span>
                <span>
                  High:{" "}
                  <strong className="text-orange-300">
                    {route.summary.high_miles.toFixed(1)} mi
                  </strong>
                </span>
                <span>
                  Mod:{" "}
                  <strong className="text-amber-300">
                    {route.summary.moderate_miles.toFixed(1)} mi
                  </strong>
                </span>
                {route.summary.no_travel_miles > 0 && (
                  <span className="inline-flex items-center gap-1 font-semibold text-red-300">
                    <AlertTriangle className="h-3 w-3" />
                    No Travel: {route.summary.no_travel_miles.toFixed(1)} mi
                  </span>
                )}
              </div>

              <div className="mt-1.5 text-[11px] text-slate-400">
                ETA: {formatEtaShort(route.eta)} ({route.checkpoints.length} checkpoints)
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
