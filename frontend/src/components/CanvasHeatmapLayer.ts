import L from "leaflet";
import type { HeatmapLayerMode, HeatmapPoint } from "../types/routing";

function clamp01(value: number): number {
  return Math.max(0, Math.min(1, value));
}

function pointIntensity(point: HeatmapPoint, mode: HeatmapLayerMode): number {
  switch (mode) {
    case "wind":
      return clamp01(point.wind_mph / 60.0);
    case "rain":
      return clamp01(point.rain_in_hr / 1.1);
    case "snow":
      return clamp01(point.snow_in_hr / 3.2);
    case "risk":
    default:
      // Ensure even Low-risk corridor points show a subtle green corridor glow
      return clamp01(0.18 + (point.risk_score / 4.0) * 0.82);
  }
}

function colorStopForPoint(point: HeatmapPoint, mode: HeatmapLayerMode): string {
  if (mode === "wind") {
    const t = clamp01(point.wind_mph / 55.0);
    if (t >= 0.8) return "239, 68, 68";
    if (t >= 0.6) return "249, 115, 22";
    if (t >= 0.4) return "245, 158, 11";
    return "56, 189, 248";
  }
  if (mode === "rain") {
    return point.rain_in_hr >= 0.25 ? "59, 130, 246" : "34, 211, 238";
  }
  if (mode === "snow") {
    return point.snow_in_hr >= 1.0 ? "192, 132, 252" : "165, 243, 252";
  }

  switch (point.risk_score) {
    case 4:
      return "220, 38, 38";
    case 3:
      return "244, 63, 94";
    case 2:
      return "249, 115, 22";
    case 1:
      return "245, 158, 11";
    case 0:
    default:
      return "16, 185, 129";
  }
}

export class CorridorCanvasHeatmapLayer extends L.Layer {
  private canvas: HTMLCanvasElement | null = null;
  private points: HeatmapPoint[] = [];
  private mode: HeatmapLayerMode = "risk";
  private visible = true;
  private rafId: number | null = null;

  onAdd(map: L.Map): this {
    const canvas = L.DomUtil.create("canvas", "leaflet-corridor-heatmap") as HTMLCanvasElement;
    canvas.style.position = "absolute";
    canvas.style.pointerEvents = "none";
    canvas.style.top = "0";
    canvas.style.left = "0";
    canvas.style.zIndex = "250";

    const pane = map.getPane("overlayPane");
    pane?.appendChild(canvas);
    this.canvas = canvas;

    map.on("moveend zoomend resize", this.scheduleDraw, this);
    this.scheduleDraw();
    return this;
  }

  onRemove(map: L.Map): this {
    map.off("moveend zoomend resize", this.scheduleDraw, this);
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (this.canvas && this.canvas.parentNode) {
      this.canvas.parentNode.removeChild(this.canvas);
    }
    this.canvas = null;
    return this;
  }

  setData(points: HeatmapPoint[], mode: HeatmapLayerMode, visible: boolean): void {
    this.points = points;
    this.mode = mode;
    this.visible = visible;
    this.scheduleDraw();
  }

  private scheduleDraw = (): void => {
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
    }
    this.rafId = requestAnimationFrame(() => {
      this.rafId = null;
      this.draw();
    });
  };

  private draw(): void {
    const map = this._map;
    const canvas = this.canvas;
    if (!map || !canvas) {
      return;
    }

    const size = map.getSize();
    const topLeft = map.containerPointToLayerPoint([0, 0]);
    L.DomUtil.setPosition(canvas, topLeft);

    if (canvas.width !== size.x || canvas.height !== size.y) {
      canvas.width = size.x;
      canvas.height = size.y;
    }

    const ctx = canvas.getContext("2d");
    if (!ctx) {
      return;
    }
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!this.visible || this.points.length === 0) {
      return;
    }

    const zoom = map.getZoom();
    const radius = Math.max(22, Math.min(96, 18 * Math.pow(1.22, Math.max(0, zoom - 3))));

    for (const pt of this.points) {
      const intensity = pointIntensity(pt, this.mode);
      if (intensity <= 0.02 && this.mode !== "risk") {
        continue;
      }

      const containerPt = map.latLngToContainerPoint([pt.lat, pt.lng]);
      if (
        containerPt.x < -radius ||
        containerPt.y < -radius ||
        containerPt.x > size.x + radius ||
        containerPt.y > size.y + radius
      ) {
        continue;
      }

      const rgb = colorStopForPoint(pt, this.mode);
      const alpha = this.mode === "risk" ? 0.24 + intensity * 0.28 : 0.16 + intensity * 0.45;

      const gradient = ctx.createRadialGradient(
        containerPt.x,
        containerPt.y,
        0,
        containerPt.x,
        containerPt.y,
        radius
      );
      gradient.addColorStop(0, `rgba(${rgb}, ${alpha.toFixed(3)})`);
      gradient.addColorStop(0.55, `rgba(${rgb}, ${(alpha * 0.45).toFixed(3)})`);
      gradient.addColorStop(1, `rgba(${rgb}, 0)`);

      ctx.fillStyle = gradient;
      ctx.beginPath();
      ctx.arc(containerPt.x, containerPt.y, radius, 0, Math.PI * 2);
      ctx.fill();
    }
  }
}
