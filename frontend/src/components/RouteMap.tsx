import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { CorridorCanvasHeatmapLayer } from "./CanvasHeatmapLayer";
import type {
  AnalyzedRoute,
  GeoPoint,
  HeatmapFrame,
  HeatmapLayerMode,
} from "../types/routing";
import {
  RISK_COLORS,
  ROUTE_STROKE_COLORS,
  formatDuration,
  formatEtaShort,
} from "../utils/riskStyles";

interface RouteMapProps {
  origin: GeoPoint | null;
  destination: GeoPoint | null;
  routes: AnalyzedRoute[];
  selectedRouteId: string;
  activeCheckpointIndex: number | null;
  heatmapFrame: HeatmapFrame | null;
  heatmapMode: HeatmapLayerMode;
  showHeatmap: boolean;
  onSelectRoute: (routeId: string) => void;
  onSelectCheckpoint: (index: number) => void;
}

type BasemapId = "streets" | "dark" | "satellite";

const DEFAULT_CENTER: [number, number] = [39.8283, -98.5795];
const DEFAULT_ZOOM = 4;

const BASEMAP_OPTIONS: { id: BasemapId; label: string }[] = [
  { id: "streets", label: "Streets" },
  { id: "dark", label: "Dark" },
  { id: "satellite", label: "Satellite" },
];

function createBasemapGroup(basemap: BasemapId): L.LayerGroup {
  if (basemap === "dark") {
    return L.layerGroup([
      L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        {
          attribution: "Tiles &copy; Esri &mdash; Esri, HERE, Garmin, FAO, NOAA, USGS",
          maxZoom: 16,
        }
      ),
      L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
        {
          maxZoom: 16,
        }
      ),
    ]);
  }

  if (basemap === "satellite") {
    return L.layerGroup([
      L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        {
          attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics",
          maxZoom: 19,
        }
      ),
      L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}",
        {
          maxZoom: 19,
        }
      ),
      L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
        {
          maxZoom: 19,
        }
      ),
    ]);
  }

  return L.layerGroup([
    L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
      {
        attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ, USGS, Intermap, iPC, NRCAN, METI, TomTom",
        maxZoom: 19,
      }
    ),
  ]);
}

export function RouteMap({
  origin,
  destination,
  routes,
  selectedRouteId,
  activeCheckpointIndex,
  heatmapFrame,
  heatmapMode,
  showHeatmap,
  onSelectRoute,
  onSelectCheckpoint,
}: RouteMapProps) {
  const [basemap, setBasemap] = useState<BasemapId>("streets");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const basemapLayerRef = useRef<L.LayerGroup | null>(null);
  const heatmapLayerRef = useRef<CorridorCanvasHeatmapLayer | null>(null);
  const routeLayerRef = useRef<L.LayerGroup | null>(null);
  const checkpointLayerRef = useRef<L.LayerGroup | null>(null);
  const markerByIndexRef = useRef<Map<number, L.CircleMarker>>(new Map());
  const fittedQueryKeyRef = useRef<string>("");

  useEffect(() => {
    if (!containerRef.current || mapRef.current) {
      return;
    }

    const map = L.map(containerRef.current, {
      center: DEFAULT_CENTER,
      zoom: DEFAULT_ZOOM,
      zoomControl: true,
      preferCanvas: true,
    });

    basemapLayerRef.current = createBasemapGroup("streets").addTo(map);
    heatmapLayerRef.current = new CorridorCanvasHeatmapLayer().addTo(map);
    routeLayerRef.current = L.layerGroup().addTo(map);
    checkpointLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      basemapLayerRef.current = null;
      heatmapLayerRef.current = null;
      routeLayerRef.current = null;
      checkpointLayerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) {
      return;
    }
    if (basemapLayerRef.current) {
      map.removeLayer(basemapLayerRef.current);
    }
    basemapLayerRef.current = createBasemapGroup(basemap).addTo(map);
    basemapLayerRef.current.eachLayer((layer) => {
      if ("bringToBack" in layer && typeof layer.bringToBack === "function") {
        layer.bringToBack();
      }
    });
  }, [basemap]);

  useEffect(() => {
    const layer = heatmapLayerRef.current;
    if (!layer) {
      return;
    }
    layer.setData(heatmapFrame?.points ?? [], heatmapMode, showHeatmap);
  }, [heatmapFrame, heatmapMode, showHeatmap]);

  useEffect(() => {
    const map = mapRef.current;
    const routeGroup = routeLayerRef.current;
    if (!map || !routeGroup) {
      return;
    }

    routeGroup.clearLayers();
    if (routes.length === 0) {
      return;
    }

    const bounds = L.latLngBounds([]);
    const orderedForPaint = [...routes].sort((a, b) =>
      a.route_id === selectedRouteId ? 1 : b.route_id === selectedRouteId ? -1 : 0
    );

    for (const route of orderedForPaint) {
      const isSelected = route.route_id === selectedRouteId;
      const stroke = ROUTE_STROKE_COLORS[route.route_id] ?? "#0284c7";

      for (const pt of route.geometry) {
        bounds.extend(pt);
      }

      if (isSelected && route.is_recommended) {
        L.polyline(route.geometry, {
          color: "#10b981",
          weight: 12,
          opacity: 0.35,
        }).addTo(routeGroup);
      }

      // Dark casing ensures high contrast on both light street maps and satellite imagery
      L.polyline(route.geometry, {
        color: "#0f172a",
        weight: isSelected ? 9 : 6,
        opacity: isSelected ? 0.85 : 0.45,
        dashArray: isSelected ? undefined : "7 6",
      }).addTo(routeGroup);

      const line = L.polyline(route.geometry, {
        color: stroke,
        weight: isSelected ? 5.5 : 3.5,
        opacity: isSelected ? 0.98 : 0.72,
        dashArray: isSelected ? undefined : "7 6",
      }).addTo(routeGroup);

      line.bindTooltip(
        `<div style="font-size:12px">
          <strong>${route.name}</strong> (${route.via_summary})<br/>
          ${route.distance_miles.toFixed(0)} mi &middot; ${formatDuration(route.duration_minutes)}<br/>
          Peak Risk: <strong>${route.summary.max_risk_level}</strong> &middot; Severe: ${route.summary.severe_miles.toFixed(1)} mi
        </div>`,
        { sticky: true }
      );
      line.on("click", () => onSelectRoute(route.route_id));
    }

    if (origin) {
      L.circleMarker([origin.lat, origin.lng], {
        radius: 8,
        color: "#ffffff",
        weight: 2.5,
        fillColor: "#0ea5e9",
        fillOpacity: 1,
      })
        .bindPopup(`<strong>Origin</strong><br/>${origin.display_name}`)
        .addTo(routeGroup);
      bounds.extend([origin.lat, origin.lng]);
    }

    if (destination) {
      L.circleMarker([destination.lat, destination.lng], {
        radius: 8,
        color: "#ffffff",
        weight: 2.5,
        fillColor: "#a855f7",
        fillOpacity: 1,
      })
        .bindPopup(`<strong>Destination</strong><br/>${destination.display_name}`)
        .addTo(routeGroup);
      bounds.extend([destination.lat, destination.lng]);
    }

    const queryKey = `${origin?.lat},${origin?.lng}->${destination?.lat},${destination?.lng}:${routes[0]?.route_id}`;
    if (bounds.isValid() && fittedQueryKeyRef.current !== queryKey) {
      fittedQueryKeyRef.current = queryKey;
      map.fitBounds(bounds.pad(0.12), { animate: true, duration: 0.5 });
    }
  }, [origin, destination, routes, selectedRouteId, onSelectRoute]);

  useEffect(() => {
    const cpGroup = checkpointLayerRef.current;
    if (!cpGroup) {
      return;
    }

    cpGroup.clearLayers();
    markerByIndexRef.current.clear();

    const selected = routes.find((r) => r.route_id === selectedRouteId);
    if (!selected) {
      return;
    }

    for (const cp of selected.checkpoints) {
      const colorHex = RISK_COLORS[cp.risk.level].hex;
      const isFocused = cp.index === activeCheckpointIndex;

      const marker = L.circleMarker([cp.lat, cp.lng], {
        radius: isFocused ? 9 : 6,
        color: isFocused ? "#ffffff" : "#0f172a",
        weight: isFocused ? 3 : 2,
        fillColor: colorHex,
        fillOpacity: 0.96,
      }).addTo(cpGroup);

      const triggerRows = cp.risk.triggers
        .map((t) => `<li>&bull; ${t}</li>`)
        .join("");

      marker.bindPopup(
        `<div style="min-width:210px;font-size:12px;line-height:1.45">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
            <strong>Mile ${cp.mile_marker.toFixed(0)}</strong>
            <span style="padding:1px 8px;border-radius:999px;background:${colorHex};color:#090d16;font-weight:700;font-size:11px">
              ${cp.risk.level}
            </span>
          </div>
          <div style="color:#cbd5e1;margin-bottom:6px">ETA: ${formatEtaShort(cp.eta)}</div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-bottom:6px;color:#e2e8f0">
            <div>Wind: <strong>${cp.weather.wind_mph.toFixed(1)} mph</strong></div>
            <div>Gusts: <strong>${cp.weather.wind_gusts_mph.toFixed(1)} mph</strong></div>
            <div>Rain: <strong>${cp.weather.rain_in_hr.toFixed(2)} in/hr</strong></div>
            <div>Snow: <strong>${cp.weather.snow_in_hr.toFixed(2)} in/hr</strong></div>
          </div>
          <ul style="margin:0;padding-left:0;list-style:none;color:#94a3b8;font-size:11px">
            ${triggerRows}
          </ul>
        </div>`
      );

      marker.on("click", () => onSelectCheckpoint(cp.index));
      markerByIndexRef.current.set(cp.index, marker);
    }
  }, [routes, selectedRouteId, activeCheckpointIndex, onSelectCheckpoint]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || activeCheckpointIndex === null) {
      return;
    }
    const marker = markerByIndexRef.current.get(activeCheckpointIndex);
    if (marker) {
      map.panTo(marker.getLatLng(), { animate: true, duration: 0.35 });
      marker.openPopup();
    }
  }, [activeCheckpointIndex]);

  return (
    <div className="relative h-full w-full">
      <div ref={containerRef} className="h-full w-full rounded-xl border border-slate-800" />
      <div className="absolute top-3 right-3 z-[500] flex items-center gap-1 rounded-lg border border-slate-700/90 bg-slate-900/90 p-1 shadow-lg backdrop-blur">
        {BASEMAP_OPTIONS.map((opt) => (
          <button
            key={opt.id}
            type="button"
            onClick={() => setBasemap(opt.id)}
            className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition ${
              basemap === opt.id
                ? "bg-sky-500 text-slate-950"
                : "text-slate-300 hover:bg-slate-800"
            }`}
          >
            {opt.label}
          </button>
        ))}
      </div>
    </div>
  );
}
