import math
from datetime import datetime, timedelta

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in miles."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_MILES * c


def _interpolate_point(
    lon1: float,
    lat1: float,
    lon2: float,
    lat2: float,
    fraction: float,
) -> tuple[float, float]:
    return (
        lat1 + (lat2 - lat1) * fraction,
        lon1 + (lon2 - lon1) * fraction,
    )


def sample_checkpoints(
    coordinates: list[list[float]],
    total_distance_miles: float,
    total_duration_seconds: float,
    departure_time: datetime,
    interval_miles: int,
) -> list[dict]:
    """
    Sample checkpoints along a GeoJSON coordinate list ([lon, lat]) every `interval_miles`,
    always including start (0 mi) and end (total_distance_miles).

    Computes each checkpoint's ETA via cumulative_distance / total_distance * total_duration
    and assigns Voronoi midpoint-bounded `segment_miles` so segment miles sum to total_distance_miles.
    """
    if not coordinates:
        return []

    if len(coordinates) == 1 or total_distance_miles <= 0:
        lon, lat = coordinates[0][0], coordinates[0][1]
        return [{
            "index": 0,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "distance_miles": 0.0,
            "segment_miles": round(max(total_distance_miles, 0.0), 3),
            "eta": departure_time,
        }]

    # Compute raw cumulative haversine distances along polyline
    raw_cum = [0.0]
    for i in range(1, len(coordinates)):
        lon1, lat1 = coordinates[i - 1][0], coordinates[i - 1][1]
        lon2, lat2 = coordinates[i][0], coordinates[i][1]
        seg = haversine_miles(lat1, lon1, lat2, lon2)
        raw_cum.append(raw_cum[-1] + seg)

    raw_total = raw_cum[-1]
    scale = (total_distance_miles / raw_total) if raw_total > 0 else 1.0
    scaled_cum = [d * scale for d in raw_cum]

    # Target distances: 0, interval, 2*interval, ..., total_distance_miles
    targets = [0.0]
    next_d = float(interval_miles)
    while next_d < total_distance_miles - 1e-6:
        targets.append(next_d)
        next_d += float(interval_miles)
    if targets[-1] < total_distance_miles - 1e-6:
        targets.append(float(total_distance_miles))

    sampled = []
    coord_idx = 0
    num_coords = len(coordinates)

    for idx, target_d in enumerate(targets):
        if target_d <= 0.0:
            lon, lat = coordinates[0][0], coordinates[0][1]
        elif target_d >= total_distance_miles - 1e-6:
            lon, lat = coordinates[-1][0], coordinates[-1][1]
        else:
            while coord_idx < num_coords - 2 and scaled_cum[coord_idx + 1] < target_d:
                coord_idx += 1
            d_start = scaled_cum[coord_idx]
            d_end = scaled_cum[coord_idx + 1]
            span = d_end - d_start
            frac = ((target_d - d_start) / span) if span > 1e-9 else 0.0
            frac = max(0.0, min(1.0, frac))
            lon1, lat1 = coordinates[coord_idx][0], coordinates[coord_idx][1]
            lon2, lat2 = coordinates[coord_idx + 1][0], coordinates[coord_idx + 1][1]
            lat, lon = _interpolate_point(lon1, lat1, lon2, lat2, frac)

        ratio = target_d / total_distance_miles if total_distance_miles > 0 else 0.0
        eta = departure_time + timedelta(seconds=total_duration_seconds * ratio)
        sampled.append({
            "index": idx,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
            "distance_miles": round(target_d, 2),
            "eta": eta,
        })

    # Assign Voronoi midpoint-bounded segment_miles so sum(segment_miles) == total_distance_miles
    n = len(sampled)
    for i in range(n):
        left = (
            0.0
            if i == 0
            else (sampled[i - 1]["distance_miles"] + sampled[i]["distance_miles"]) / 2.0
        )
        right = (
            total_distance_miles
            if i == n - 1
            else (sampled[i]["distance_miles"] + sampled[i + 1]["distance_miles"]) / 2.0
        )
        sampled[i]["segment_miles"] = round(max(0.0, right - left), 4)

    return sampled
