import { Eye, EyeOff, Pause, Play } from "lucide-react";
import type { HeatmapFrame, HeatmapLayerMode } from "../types/routing";
import { formatEtaShort } from "../utils/riskStyles";

interface ForecastSliderProps {
  frames: HeatmapFrame[];
  hourOffset: number;
  isPlaying: boolean;
  mode: HeatmapLayerMode;
  visible: boolean;
  onChangeHour: (hour: number) => void;
  onTogglePlay: () => void;
  onChangeMode: (mode: HeatmapLayerMode) => void;
  onToggleVisible: () => void;
}

const MODE_OPTIONS: { id: HeatmapLayerMode; label: string }[] = [
  { id: "risk", label: "Combined Risk" },
  { id: "wind", label: "Wind (mph)" },
  { id: "rain", label: "Rain (in/hr)" },
  { id: "snow", label: "Snow (in/hr)" },
];

export function ForecastSlider({
  frames,
  hourOffset,
  isPlaying,
  mode,
  visible,
  onChangeHour,
  onTogglePlay,
  onChangeMode,
  onToggleVisible,
}: ForecastSliderProps) {
  const activeFrame = frames[hourOffset] ?? frames[0];

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/90 p-3.5 backdrop-blur">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onTogglePlay}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500 text-slate-950 transition hover:bg-sky-400"
            title={isPlaying ? "Pause forecast playback" : "Play 0-48h forecast"}
          >
            {isPlaying ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </button>

          <div>
            <div className="text-xs font-semibold text-slate-100">
              Corridor Weather Forecast: +{hourOffset}h
            </div>
            <div className="text-[11px] text-slate-400">
              {activeFrame ? formatEtaShort(activeFrame.timestamp) : "Select a route to load forecast"}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {MODE_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => onChangeMode(opt.id)}
              className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
                mode === opt.id
                  ? "bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/50"
                  : "bg-slate-800 text-slate-300 hover:bg-slate-700"
              }`}
            >
              {opt.label}
            </button>
          ))}

          <button
            type="button"
            onClick={onToggleVisible}
            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700"
          >
            {visible ? <Eye className="h-3.5 w-3.5 text-emerald-400" /> : <EyeOff className="h-3.5 w-3.5 text-slate-400" />}
            {visible ? "Heatmap On" : "Heatmap Off"}
          </button>
        </div>
      </div>

      <div className="mt-3 flex items-center gap-3">
        <span className="text-[11px] font-medium text-slate-400">0h</span>
        <input
          type="range"
          min={0}
          max={Math.max(0, frames.length - 1)}
          step={1}
          value={hourOffset}
          onChange={(e) => onChangeHour(Number(e.target.value))}
          className="h-2 w-full cursor-pointer accent-sky-500"
          aria-label="0 to 48 hour weather forecast slider"
        />
        <span className="text-[11px] font-medium text-slate-400">48h</span>
      </div>

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" /> Low
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Moderate
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-orange-500" /> High
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-500" /> Severe
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-red-600" /> No Travel
          </span>
        </div>
        <div className="flex gap-1.5">
          {[0, 12, 24, 36, 48].map((h) => (
            <button
              key={h}
              type="button"
              onClick={() => onChangeHour(Math.min(h, Math.max(0, frames.length - 1)))}
              className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300 hover:bg-slate-700"
            >
              +{h}h
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
