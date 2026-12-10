import logging
import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)

PHOTON_URL = "https://photon.komoot.io/api/"
PHOTON_REVERSE_URL = "https://photon.komoot.io/reverse"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = "WeatherTruckRouting/1.0"
GEOCODE_CACHE_TTL = 1800  # 30 minutes


class GeocodingError(Exception):
    pass


def _format_photon_label(props: dict) -> str:
    parts = []
    for key in ("name", "street", "housenumber"):
        if props.get(key):
            if key == "housenumber" and parts:
                parts[-1] = f"{props['housenumber']} {parts[-1]}"
            else:
                parts.append(str(props[key]))
    for key in ("city", "town", "village", "county", "state", "country"):
        val = props.get(key)
        if val and val not in parts:
            parts.append(str(val))
    return ", ".join(parts) if parts else "Unknown location"


def _search_photon(query: str, limit: int) -> list[dict]:
    resp = requests.get(
        PHOTON_URL,
        params={"q": query, "limit": limit, "lang": "en"},
        headers={"User-Agent": USER_AGENT},
        timeout=6,
    )
    resp.raise_for_status()
    data = resp.json()
    results = []
    seen = set()
    for feature in data.get("features", []):
        coords = feature.get("geometry", {}).get("coordinates", [])
        if len(coords) < 2:
            continue
        lon, lat = float(coords[0]), float(coords[1])
        props = feature.get("properties", {})
        label = _format_photon_label(props)
        dedup_key = (round(lat, 4), round(lon, 4), label)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        results.append({
            "label": label,
            "lat": lat,
            "lon": lon,
            "city": props.get("city") or props.get("town") or props.get("village") or "",
            "state": props.get("state") or "",
            "country": props.get("country") or "",
        })
    return results


def _search_nominatim(query: str, limit: int) -> list[dict]:
    resp = requests.get(
        NOMINATIM_URL,
        params={"q": query, "format": "json", "limit": limit, "addressdetails": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=6,
    )
    resp.raise_for_status()
    data = resp.json()
    results = []
    for item in data:
        lat = float(item["lat"])
        lon = float(item["lon"])
        addr = item.get("address", {})
        results.append({
            "label": item.get("display_name", "Unknown location"),
            "lat": lat,
            "lon": lon,
            "city": addr.get("city") or addr.get("town") or addr.get("village") or "",
            "state": addr.get("state") or "",
            "country": addr.get("country") or "",
        })
    return results


def geocode_autocomplete(query: str, limit: int = 6) -> list[dict]:
    cleaned = query.strip()
    if len(cleaned) < 2:
        return []

    cache_key = f"geocode:v1:{cleaned.lower()}:{limit}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    results: list[dict] = []
    photon_failed = False
    try:
        results = _search_photon(cleaned, limit)
    except requests.RequestException as exc:
        logger.warning("Photon geocoding failed: %s", exc)
        photon_failed = True

    if not results:
        try:
            results = _search_nominatim(cleaned, limit)
        except requests.RequestException as exc:
            logger.warning("Nominatim geocoding failed: %s", exc)
            if photon_failed:
                raise GeocodingError(
                    "Geocoding service is temporarily unavailable. Please try again."
                ) from exc

    cache.set(cache_key, results, GEOCODE_CACHE_TTL)
    return results


def reverse_geocode(lat: float, lon: float) -> dict:
    """Resolve exact (lat, lon) coordinates to a human-readable location label."""
    cache_key = f"revgeo:v1:{lat:.4f},{lon:.4f}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    result: dict | None = None
    try:
        resp = requests.get(
            PHOTON_REVERSE_URL,
            params={"lat": lat, "lon": lon, "lang": "en"},
            headers={"User-Agent": USER_AGENT},
            timeout=6,
        )
        resp.raise_for_status()
        features = resp.json().get("features", [])
        if features:
            props = features[0].get("properties", {})
            result = {
                "label": _format_photon_label(props),
                "lat": lat,
                "lon": lon,
                "city": props.get("city") or props.get("town") or props.get("village") or "",
                "state": props.get("state") or "",
                "country": props.get("country") or "",
            }
    except requests.RequestException as exc:
        logger.warning("Photon reverse geocoding failed: %s", exc)

    if result is None:
        try:
            resp = requests.get(
                NOMINATIM_REVERSE_URL,
                params={"lat": lat, "lon": lon, "format": "json", "addressdetails": 1},
                headers={"User-Agent": USER_AGENT},
                timeout=6,
            )
            resp.raise_for_status()
            data = resp.json()
            if data and not data.get("error"):
                addr = data.get("address", {})
                result = {
                    "label": data.get("display_name") or f"Current Location ({lat:.5f}, {lon:.5f})",
                    "lat": lat,
                    "lon": lon,
                    "city": addr.get("city") or addr.get("town") or addr.get("village") or "",
                    "state": addr.get("state") or "",
                    "country": addr.get("country") or "",
                }
        except requests.RequestException as exc:
            logger.warning("Nominatim reverse geocoding failed: %s", exc)

    if result is None:
        result = {
            "label": f"Current Location ({lat:.5f}, {lon:.5f})",
            "lat": lat,
            "lon": lon,
            "city": "",
            "state": "",
            "country": "",
        }

    cache.set(cache_key, result, GEOCODE_CACHE_TTL)
    return result
