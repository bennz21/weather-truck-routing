export type RiskLevel = 0 | 1 | 2 | 3 | 4;

export interface GeoJsonLineString {
  type: 'LineString';
  coordinates: [number, number][];
}

export interface GeoJsonFeature<G, P> {
  type: 'Feature';
  geometry: G;
  properties: P;
}

export interface GeoJsonFeatureCollection<G, P> {
  type: 'FeatureCollection';
  features: GeoJsonFeature<G, P>[];
}

export interface LocationOption {
  label: string;
  lat: number;
  lon: number;
  city?: string;
  state?: string;
  country?: string;
}

export interface Checkpoint {
  index: number;
  lat: number;
  lon: number;
  distance_miles: number;
  segment_miles: number;
  eta: string;
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  matched_forecast_hour?: string;
  risk_level: RiskLevel;
  risk_label: string;
  load_rule_triggered: string | null;
  reasons: string[];
  reason: string;
}

export interface RouteMetrics {
  no_travel_miles: number;
  severe_miles: number;
  high_miles: number;
  moderate_miles: number;
  low_miles: number;
  avg_risk: number;
  max_risk: RiskLevel;
}

export interface RouteOption {
  index: number;
  name: string;
  summary: string;
  distance_miles: number;
  duration_seconds: number;
  geometry: GeoJsonLineString;
  is_recommended: boolean;
  recommendation_reason: string | null;
  metrics: RouteMetrics;
  checkpoints: Checkpoint[];
}

export interface RecommendationSummary {
  recommended_route_index: number | null;
  reason: string | null;
  all_routes_no_travel: boolean;
  warning: string | null;
}

export interface CorridorHeatmap {
  hours: string[];
  points: [number, number][];
  intensities: number[][];
}

export interface RoutePlanResponse {
  origin: LocationOption;
  destination: LocationOption;
  departure_time: string;
  load_weight: number;
  interval_miles: 10 | 25 | 50;
  recommendation: RecommendationSummary;
  routes: RouteOption[];
  heatmap: CorridorHeatmap;
}

export interface RoutePlanRequest {
  origin: LocationOption;
  destination: LocationOption;
  departure_time: string;
  load_weight: number;
  interval_miles: 10 | 25 | 50;
}
