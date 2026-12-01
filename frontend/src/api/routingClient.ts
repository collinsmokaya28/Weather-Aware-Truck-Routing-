import type {
  GeoPoint,
  RouteAnalyzeRequest,
  RouteAnalyzeResponse,
} from "../types/routing";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

export async function fetchPlaceSuggestions(
  query: string,
  signal?: AbortSignal
): Promise<GeoPoint[]> {
  const trimmed = query.trim();
  if (trimmed.length < 2) {
    return [];
  }
  const resp = await fetch(
    `${API_BASE}/geocode/?q=${encodeURIComponent(trimmed)}`,
    { signal }
  );
  if (!resp.ok) {
    return [];
  }
  const data = (await resp.json()) as { results?: GeoPoint[] };
  return data.results ?? [];
}

export async function analyzeRoutes(
  payload: RouteAnalyzeRequest,
  signal?: AbortSignal
): Promise<RouteAnalyzeResponse> {
  const resp = await fetch(`${API_BASE}/routes/analyze/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });

  const data = await resp.json();
  if (!resp.ok) {
    throw new Error(data.error || "Failed to analyze truck routes.");
  }
  return data as RouteAnalyzeResponse;
}
