from datetime import datetime, timedelta, timezone
import math
from .weather import fetch_hourly_forecasts_batch

MAX_HEATMAP_POINTS = 45
FORECAST_HOURS = 48


def _subsample_route_vertices(routes: list[dict], max_per_route: int = 80) -> list[tuple[float, float]]:
    vertices: list[tuple[float, float]] = []
    for route in routes:
        coords = route.get("coordinates", [])
        if not coords:
            continue
        step = max(1, len(coords) // max_per_route)
        for idx in range(0, len(coords), step):
            lon, lat = coords[idx][0], coords[idx][1]
            vertices.append((lat, lon))
        # Always include final vertex
        lon, lat = coords[-1][0], coords[-1][1]
        vertices.append((lat, lon))
    return vertices


def _generate_corridor_grid(routes: list[dict]) -> list[tuple[float, float]]:
    vertices = _subsample_route_vertices(routes)
    if not vertices:
        return []

    lats = [v[0] for v in vertices]
    lons = [v[1] for v in vertices]
    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)

    lat_span = max(0.1, max_lat - min_lat)
    lon_span = max(0.1, max_lon - min_lon)
    buffer_deg = max(0.15, min(0.45, max(lat_span, lon_span) * 0.12))

    min_lat -= buffer_deg
    max_lat += buffer_deg
    min_lon -= buffer_deg
    max_lon += buffer_deg

    # Build a 10x10 candidate grid and keep points near the route corridor
    rows, cols = 10, 10
    lat_step = (max_lat - min_lat) / max(1, rows - 1)
    lon_step = (max_lon - min_lon) / max(1, cols - 1)
    corridor_thresh_sq = (buffer_deg * 1.15) ** 2

    candidates: list[tuple[float, float]] = []
    for r in range(rows):
        lat = min_lat + r * lat_step
        for c in range(cols):
            lon = min_lon + c * lon_step
            # Check squared degree distance to nearest route vertex
            near = False
            for vlat, vlon in vertices:
                if (lat - vlat) ** 2 + (lon - vlon) ** 2 <= corridor_thresh_sq:
                    near = True
                    break
            if near:
                candidates.append((round(lat, 3), round(lon, 3)))

    if not candidates:
        # Fallback: sample directly along route vertices
        step = max(1, len(vertices) // 20)
        candidates = [(round(v[0], 3), round(v[1], 3)) for v in vertices[::step]]

    if len(candidates) > MAX_HEATMAP_POINTS:
        stride = math.ceil(len(candidates) / MAX_HEATMAP_POINTS)
        candidates = candidates[::stride][:MAX_HEATMAP_POINTS]

    return candidates


def _compute_intensity(wind_mph: float, rain_in_hr: float, snow_in_hr: float) -> float:
    """Normalize weather hazard to [0.0, 1.0] for WebGL heatmap rendering."""
    wind_score = max(0.0, min(1.0, wind_mph / 55.0))
    rain_score = max(0.0, min(1.0, rain_in_hr / 1.0))
    snow_score = max(0.0, min(1.0, snow_in_hr / 3.0))
    return round(max(wind_score, rain_score, snow_score), 3)


def build_corridor_heatmap(routes: list[dict], departure_time: datetime) -> dict:
    """
    Generate a 48-hour corridor weather heatmap payload:
      - hours: list of 48 ISO-8601 UTC timestamps
      - points: list of [lat, lon]
      - intensities: 48 lists (one per hour) of intensity floats [0.0, 1.0] aligned with `points`
    """
    grid_points = _generate_corridor_grid(routes)
    if departure_time.tzinfo is None:
        base_utc = departure_time.replace(tzinfo=timezone.utc)
    else:
        base_utc = departure_time.astimezone(timezone.utc)
    start_hour = base_utc.replace(minute=0, second=0, microsecond=0)

    hours_dt = [start_hour + timedelta(hours=h) for h in range(FORECAST_HOURS)]
    hours_iso = [dt.strftime("%Y-%m-%dT%H:00:00Z") for dt in hours_dt]
    hour_keys = [dt.strftime("%Y-%m-%dT%H:00") for dt in hours_dt]

    if not grid_points:
        return {"hours": hours_iso, "points": [], "intensities": [[] for _ in hours_iso]}

    forecasts = fetch_hourly_forecasts_batch(grid_points)

    intensities: list[list[float]] = []
    for h_key in hour_keys:
        row: list[float] = []
        for lat, lon in grid_points:
            pair = (round(lat, 2), round(lon, 2))
            by_hour = forecasts.get(pair, {})
            w = by_hour.get(h_key)
            if w is None:
                row.append(0.0)
            else:
                row.append(
                    _compute_intensity(w["wind_mph"], w["rain_in_hr"], w["snow_in_hr"])
                )
        intensities.append(row)

    return {
        "hours": hours_iso,
        "points": [[lat, lon] for lat, lon in grid_points],
        "intensities": intensities,
    }
