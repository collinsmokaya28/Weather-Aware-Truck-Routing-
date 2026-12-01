import { useEffect, useMemo, useRef, useState } from "react";
import { AlertCircle, CloudLightning, Truck } from "lucide-react";
import { analyzeRoutes } from "./api/routingClient";
import { CheckpointTable } from "./components/CheckpointTable";
import { ForecastSlider } from "./components/ForecastSlider";
import { RouteComparisonCards } from "./components/RouteComparisonCards";
import { RouteMap } from "./components/RouteMap";
import { TripPlannerForm } from "./components/TripPlannerForm";
import type {
  HeatmapLayerMode,
  RouteAnalyzeRequest,
  RouteAnalyzeResponse,
} from "./types/routing";

export function App() {
  const [data, setData] = useState<RouteAnalyzeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string>("route-a");
  const [activeCheckpointIndex, setActiveCheckpointIndex] = useState<number | null>(null);
  const [hourOffset, setHourOffset] = useState<number>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [heatmapMode, setHeatmapMode] = useState<HeatmapLayerMode>("risk");
  const [showHeatmap, setShowHeatmap] = useState<boolean>(true);
  const abortRef = useRef<AbortController | null>(null);

  const handleAnalyze = async (request: RouteAnalyzeRequest) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setLoading(true);
    setError(null);
    setIsPlaying(false);
    setActiveCheckpointIndex(null);

    try {
      const response = await analyzeRoutes(request, controller.signal);
      setData(response);
      setSelectedRouteId(response.recommendation.recommended_route_id);
      setHourOffset(0);
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError(err instanceof Error ? err.message : "Unexpected error analyzing routes.");
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!isPlaying || !data) {
      return;
    }
    const maxHour = Math.max(0, data.heatmap.frames.length - 1);
    const id = window.setInterval(() => {
      setHourOffset((prev) => (prev >= maxHour ? 0 : prev + 1));
    }, 350);
    return () => window.clearInterval(id);
  }, [isPlaying, data]);

  const selectedRoute = useMemo(
    () => data?.routes.find((r) => r.route_id === selectedRouteId) ?? data?.routes[0] ?? null,
    [data, selectedRouteId]
  );

  const activeHeatmapFrame = useMemo(
    () => data?.heatmap.frames[hourOffset] ?? data?.heatmap.frames[0] ?? null,
    [data, hourOffset]
  );

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100 lg:h-screen lg:overflow-hidden">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-slate-900/80 px-5 py-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400 ring-1 ring-sky-500/40">
            <Truck className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-bold tracking-tight text-slate-100">
              Weather-Aware Truck Routing
            </h1>
            <p className="text-xs text-slate-400">
              3-corridor safety comparison, ETA checkpoint weather, and load-weight risk scoring
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <CloudLightning className="h-4 w-4 text-amber-400" />
          <span>OSRM + Open-Meteo Live 48h Corridor Forecast</span>
        </div>
      </header>

      <main className="grid flex-1 grid-cols-1 gap-4 p-4 lg:grid-cols-12 lg:overflow-hidden">
        <section className="flex flex-col gap-4 lg:col-span-4 lg:overflow-y-auto lg:pr-1">
          <TripPlannerForm loading={loading} onSubmit={handleAnalyze} />

          {error && (
            <div className="flex items-start gap-2 rounded-xl border border-red-500/50 bg-red-500/15 p-3 text-xs text-red-200">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{error}</span>
            </div>
          )}

          {data && (
            <>
              <RouteComparisonCards
                routes={data.routes}
                recommendation={data.recommendation}
                selectedRouteId={selectedRoute?.route_id ?? selectedRouteId}
                onSelectRoute={(routeId) => {
                  setSelectedRouteId(routeId);
                  setActiveCheckpointIndex(null);
                }}
              />

              {selectedRoute && (
                <CheckpointTable
                  route={selectedRoute}
                  activeCheckpointIndex={activeCheckpointIndex}
                  onSelectCheckpoint={setActiveCheckpointIndex}
                />
              )}
            </>
          )}
        </section>

        <section className="flex min-h-[520px] flex-col gap-3 lg:col-span-8 lg:min-h-0">
          <div className="relative flex-1 min-h-[380px]">
            <RouteMap
              origin={data?.origin ?? null}
              destination={data?.destination ?? null}
              routes={data?.routes ?? []}
              selectedRouteId={selectedRoute?.route_id ?? selectedRouteId}
              activeCheckpointIndex={activeCheckpointIndex}
              heatmapFrame={activeHeatmapFrame}
              heatmapMode={heatmapMode}
              showHeatmap={showHeatmap}
              onSelectRoute={(routeId) => {
                setSelectedRouteId(routeId);
                setActiveCheckpointIndex(null);
              }}
              onSelectCheckpoint={setActiveCheckpointIndex}
            />

            {!data && !loading && (
              <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-6">
                <div className="max-w-md rounded-2xl border border-slate-700/80 bg-slate-900/90 p-5 text-center shadow-2xl backdrop-blur">
                  <h2 className="text-sm font-semibold text-slate-100">
                    Enter Origin, Destination, Departure & Load Weight
                  </h2>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                    Compare 3 drivable truck routes with weather sampled at 10, 25, or 50 mile checkpoints using arrival ETAs, load-weight wind escalations, and a 0-48h corridor heatmap.
                  </p>
                </div>
              </div>
            )}
          </div>

          {data && data.heatmap.frames.length > 0 && (
            <ForecastSlider
              frames={data.heatmap.frames}
              hourOffset={hourOffset}
              isPlaying={isPlaying}
              mode={heatmapMode}
              visible={showHeatmap}
              onChangeHour={(h) => {
                setIsPlaying(false);
                setHourOffset(h);
              }}
              onTogglePlay={() => setIsPlaying((p) => !p)}
              onChangeMode={setHeatmapMode}
              onToggleVisible={() => setShowHeatmap((v) => !v)}
            />
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
