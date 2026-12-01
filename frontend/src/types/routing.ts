export type RiskLabel = "Low" | "Moderate" | "High" | "Severe" | "No Travel";

export type SamplingInterval = 10 | 25 | 50;

export type HeatmapLayerMode = "risk" | "wind" | "rain" | "snow";

export interface GeoPoint {
  lat: number;
  lng: number;
  display_name: string;
}

export interface CheckpointWeather {
  wind_mph: number;
  wind_gusts_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  temperature_f: number;
  weather_code: number;
}

export interface CheckpointRisk {
  level: RiskLabel;
  score: number;
  wind_base_level: RiskLabel;
  wind_effective_level: RiskLabel;
  rain_level: RiskLabel;
  snow_level: RiskLabel;
  load_rule_applied: string | null;
  triggers: string[];
}

export interface Checkpoint {
  index: number;
  lat: number;
  lng: number;
  mile_marker: number;
  segment_miles: number;
  eta: string;
  weather: CheckpointWeather;
  risk: CheckpointRisk;
}

export interface RouteSummary {
  low_miles: number;
  moderate_miles: number;
  high_miles: number;
  severe_miles: number;
  no_travel_miles: number;
  average_risk_score: number;
  max_risk_level: RiskLabel;
  is_passable: boolean;
}

export interface AnalyzedRoute {
  route_id: string;
  name: string;
  via_summary: string;
  distance_miles: number;
  duration_minutes: number;
  eta: string;
  geometry: [number, number][];
  checkpoints: Checkpoint[];
  summary: RouteSummary;
  rank: number;
  is_recommended: boolean;
}

export interface HeatmapPoint {
  lat: number;
  lng: number;
  risk_score: number;
  risk_level: RiskLabel;
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
}

export interface HeatmapFrame {
  hour_offset: number;
  timestamp: string;
  max_risk_score: number;
  points: HeatmapPoint[];
}

export interface RouteRecommendation {
  recommended_route_id: string;
  recommended_route_name: string;
  reason: string;
  criteria_priority: string[];
}

export interface RouteAnalyzeResponse {
  origin: GeoPoint;
  destination: GeoPoint;
  departure_time: string;
  load_weight_lbs: number;
  checkpoint_interval_miles: SamplingInterval;
  recommendation: RouteRecommendation;
  routes: AnalyzedRoute[];
  heatmap: {
    forecast_hours: number;
    grid_point_count: number;
    frames: HeatmapFrame[];
  };
}

export interface RouteAnalyzeRequest {
  origin: string;
  destination: string;
  departure_time: string;
  load_weight_lbs: number;
  checkpoint_interval_miles: SamplingInterval;
}
