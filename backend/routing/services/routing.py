import hashlib
import logging
import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"
METERS_PER_MILE = 1609.344
ROUTE_CACHE_TTL = 900  # 15 minutes


class RoutingError(Exception):
    pass


def _build_route_summary(route_data: dict, index: int) -> str:
    legs = route_data.get("legs", [])
    summaries = [leg.get("summary", "").strip() for leg in legs if leg.get("summary")]
    joined = " / ".join(s for s in summaries if s)
    return joined if joined else f"Route {index + 1}"


def fetch_routes(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
) -> list[dict]:
    """Fetch up to 3 driving route alternatives from OSRM."""
    raw_key = f"{origin_lat:.5f},{origin_lon:.5f}->{dest_lat:.5f},{dest_lon:.5f}"
    cache_key = f"osrm:v1:{hashlib.md5(raw_key.encode()).hexdigest()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"{OSRM_BASE_URL}/{origin_lon},{origin_lat};{dest_lon},{dest_lat}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "alternatives": "3",
        "steps": "false",
    }

    try:
        resp = requests.get(
            url,
            params=params,
            headers={"User-Agent": "WeatherTruckRouting/1.0"},
            timeout=12,
        )
        resp.raise_for_status()
        payload = resp.json()
    except requests.RequestException as exc:
        logger.error("OSRM routing request failed: %s", exc)
        raise RoutingError("Unable to reach routing service. Please try again.") from exc

    if payload.get("code") != "Ok" or not payload.get("routes"):
        msg = payload.get("message") or "No drivable route found between origin and destination."
        raise RoutingError(msg)

    routes = []
    for idx, r in enumerate(payload["routes"][:3]):
        distance_meters = float(r.get("distance", 0.0))
        duration_seconds = float(r.get("duration", 0.0))
        geometry = r.get("geometry") or {"type": "LineString", "coordinates": []}
        coords = geometry.get("coordinates", [])
        if len(coords) < 2:
            continue

        routes.append({
            "index": idx,
            "name": f"Route {idx + 1}",
            "summary": _build_route_summary(r, idx),
            "distance_miles": round(distance_meters / METERS_PER_MILE, 2),
            "duration_seconds": round(duration_seconds),
            "geometry": geometry,
            "coordinates": coords,
        })

    if not routes:
        raise RoutingError("No valid route geometry returned for the selected locations.")

    cache.set(cache_key, routes, ROUTE_CACHE_TTL)
    return routes
