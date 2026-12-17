export type RiskScore = 1 | 2 | 3 | 4 | 5;

export type RiskLabel = "Low" | "Moderate" | "High" | "Severe" | "No Travel";

export type CheckpointInterval = 10 | 25 | 50;

export interface RouteAnalyzeRequest {
  origin: string;
  destination: string;
  departure_datetime: string;
  load_weight_lbs: number;
  checkpoint_interval_miles: CheckpointInterval;
}

export interface ResolvedLocation {
  place_name: string;
  latitude: number;
  longitude: number;
}

export interface RouteCheckpoint {
  checkpoint_id: string;
  route_id: string;
  sequence: number;
  is_origin: boolean;
  is_destination: boolean;
  distance_from_start_miles: number;
  elapsed_minutes: number;
  latitude: number;
  longitude: number;
  estimated_arrival_time: string;
  forecast_hour_utc: string;
  wind_speed_mph: number;
  rain_rate_in_hr: number;
  snow_rate_in_hr: number;
  wind_risk: RiskScore;
  wind_risk_label: RiskLabel;
  rain_risk: RiskScore;
  rain_risk_label: RiskLabel;
  snow_risk: RiskScore;
  snow_risk_label: RiskLabel;
  weather_risk: RiskScore;
  weather_risk_label: RiskLabel;
  load_adjusted_risk: RiskScore;
  load_adjusted_risk_label: RiskLabel;
  final_risk: RiskScore;
  final_risk_label: RiskLabel;
  risk_reason: string;
}

export interface RouteSummary {
  total_distance_miles: number;
  total_travel_time_minutes: number;
  checkpoint_count: number;
  miles_low: number;
  miles_moderate: number;
  miles_high: number;
  miles_severe: number;
  miles_no_travel: number;
  average_risk_score: number;
  max_risk: RiskScore;
  max_risk_label: RiskLabel;
  severe_checkpoint_count: number;
  no_travel_checkpoint_count: number;
}

export interface RouteGeometry {
  type: "LineString";
  coordinates: [number, number][];
}

export interface RouteLegSummary {
  summary: string;
  distance_miles: number;
  duration_minutes: number;
}

export interface AnalyzedRoute {
  route_id: string;
  route_name: string;
  rank: number;
  is_recommended: boolean;
  distance_miles: number;
  duration_minutes: number;
  geometry: RouteGeometry;
  legs: RouteLegSummary[];
  summary: RouteSummary;
  checkpoints: RouteCheckpoint[];
}

export interface HeatmapPoint {
  lat: number;
  lon: number;
  distance_from_start_miles: number;
  route_ids: string[];
  hourly_risks: RiskScore[];
  hourly_wind_mph: number[];
  hourly_rain_in_hr: number[];
  hourly_snow_in_hr: number[];
}

export interface CorridorHeatmap {
  label: string;
  disclaimer: string;
  base_datetime: string;
  max_hour_offset: number;
  available_hours: number;
  points: HeatmapPoint[];
}

export interface RouteAnalyzeResponse {
  request: {
    origin: string;
    destination: string;
    origin_resolved: ResolvedLocation;
    destination_resolved: ResolvedLocation;
    departure_datetime: string;
    load_weight_lbs: number;
    checkpoint_interval_miles: CheckpointInterval;
  };
  recommended_route_id: string;
  recommendation_reason: string;
  routes: AnalyzedRoute[];
  heatmap: CorridorHeatmap;
  metadata: {
    routes_returned: number;
    routes_requested: number;
    fewer_alternatives_notice: string | null;
    segment_attribution_method: string;
    weather_provider: string;
    routing_provider: string;
  };
}

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
  };
}
