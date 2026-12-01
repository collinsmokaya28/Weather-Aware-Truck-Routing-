import type { AnalyzedRoute } from "../types/routing";
import { RISK_COLORS, formatEtaShort } from "../utils/riskStyles";

interface CheckpointTableProps {
  route: AnalyzedRoute;
  activeCheckpointIndex: number | null;
  onSelectCheckpoint: (index: number) => void;
}

export function CheckpointTable({
  route,
  activeCheckpointIndex,
  onSelectCheckpoint,
}: CheckpointTableProps) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2.5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-200">
          {route.name} Checkpoints ({route.checkpoints.length})
        </h3>
        <span className="text-[11px] text-slate-400">
          Click a row to inspect on map
        </span>
      </div>

      <div className="max-h-64 overflow-y-auto">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-slate-900 text-[11px] text-slate-400">
            <tr>
              <th className="px-3 py-2">Mile</th>
              <th className="px-3 py-2">ETA</th>
              <th className="px-3 py-2">Wind</th>
              <th className="px-3 py-2">Rain / Snow</th>
              <th className="px-3 py-2">Risk</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {route.checkpoints.map((cp) => {
              const badge = RISK_COLORS[cp.risk.level];
              const isActive = cp.index === activeCheckpointIndex;

              return (
                <tr
                  key={cp.index}
                  onClick={() => onSelectCheckpoint(cp.index)}
                  className={`cursor-pointer transition ${
                    isActive ? "bg-sky-500/15" : "hover:bg-slate-800/60"
                  }`}
                >
                  <td className="px-3 py-2 font-medium text-slate-200">
                    {cp.mile_marker.toFixed(0)} mi
                  </td>
                  <td className="px-3 py-2 text-slate-300">
                    {formatEtaShort(cp.eta)}
                  </td>
                  <td className="px-3 py-2 text-slate-300">
                    {cp.weather.wind_mph.toFixed(1)} mph
                    {cp.risk.load_rule_applied && (
                      <span className="ml-1 rounded bg-amber-500/20 px-1 py-0.5 text-[10px] text-amber-300">
                        Load
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-slate-300">
                    {cp.weather.rain_in_hr.toFixed(2)} /{" "}
                    {cp.weather.snow_in_hr.toFixed(2)} in/hr
                  </td>
                  <td className="px-3 py-2">
                    <span
                      className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-semibold ${badge.bg} ${badge.text} ${badge.border}`}
                    >
                      {cp.risk.level}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
