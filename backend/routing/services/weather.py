import logging
from datetime import datetime, timedelta, timezone
import requests
from django.core.cache import cache

logger = logging.getLogger(__name__)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_CACHE_TTL = 1200  # 20 minutes
CM_PER_INCH = 2.54
BATCH_SIZE = 50


class WeatherFetchError(Exception):
    pass


def _coord_cache_key(lat: float, lon: float) -> str:
    return f"om:v1:{round(lat, 2):.2f},{round(lon, 2):.2f}"


def round_eta_to_nearest_hour_utc(eta: datetime) -> datetime:
    if eta.tzinfo is None:
        eta_utc = eta.replace(tzinfo=timezone.utc)
    else:
        eta_utc = eta.astimezone(timezone.utc)
    rounded = (eta_utc + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
    return rounded


def fetch_hourly_forecasts_batch(coords: list[tuple[float, float]]) -> dict[tuple[float, float], dict]:
    """
    Batch-fetch 72h hourly weather (wind_speed_10m in mph, rain in in/hr, snowfall in in/hr)
    from Open-Meteo for a list of (lat, lon) pairs, using LocMemCache (20 min).

    Returns a mapping {(round(lat, 2), round(lon, 2)): {iso_hour_str: {wind_mph, rain_in_hr, snow_in_hr}}}.
    """
    unique_rounded: list[tuple[float, float]] = []
    seen = set()
    for lat, lon in coords:
        key_pair = (round(lat, 2), round(lon, 2))
        if key_pair not in seen:
            seen.add(key_pair)
            unique_rounded.append(key_pair)

    results: dict[tuple[float, float], dict] = {}
    missing: list[tuple[float, float]] = []

    for pair in unique_rounded:
        cached = cache.get(_coord_cache_key(pair[0], pair[1]))
        if cached is not None:
            results[pair] = cached
        else:
            missing.append(pair)

    for start in range(0, len(missing), BATCH_SIZE):
        chunk = missing[start:start + BATCH_SIZE]
        lats = ",".join(f"{p[0]:.2f}" for p in chunk)
        lons = ",".join(f"{p[1]:.2f}" for p in chunk)
        try:
            resp = requests.get(
                OPEN_METEO_URL,
                params={
                    "latitude": lats,
                    "longitude": lons,
                    "hourly": "wind_speed_10m,rain,snowfall",
                    "wind_speed_unit": "mph",
                    "precipitation_unit": "inch",
                    "forecast_days": 3,
                    "timezone": "UTC",
                },
                headers={"User-Agent": "WeatherTruckRouting/1.0"},
                timeout=12,
            )
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            logger.error("Open-Meteo request failed: %s", exc)
            raise WeatherFetchError("Unable to fetch weather forecast data.") from exc

        items = payload if isinstance(payload, list) else [payload]
        for pair, item in zip(chunk, items):
            hourly = item.get("hourly", {})
            times = hourly.get("time", [])
            winds = hourly.get("wind_speed_10m", [])
            rains = hourly.get("rain", [])
            snows = hourly.get("snowfall", [])

            by_hour: dict[str, dict] = {}
            for i, ts in enumerate(times):
                wind_val = winds[i] if i < len(winds) and winds[i] is not None else 0.0
                rain_val = rains[i] if i < len(rains) and rains[i] is not None else 0.0
                snow_cm = snows[i] if i < len(snows) and snows[i] is not None else 0.0
                by_hour[ts] = {
                    "wind_mph": round(float(wind_val), 2),
                    "rain_in_hr": round(float(rain_val), 3),
                    "snow_in_hr": round(float(snow_cm) / CM_PER_INCH, 3),
                }

            cache.set(_coord_cache_key(pair[0], pair[1]), by_hour, WEATHER_CACHE_TTL)
            results[pair] = by_hour

    return results


def attach_weather_to_checkpoints(checkpoints: list[dict]) -> list[dict]:
    """Attach wind_mph, rain_in_hr, snow_in_hr to each checkpoint based on rounded UTC ETA."""
    if not checkpoints:
        return checkpoints

    coords = [(cp["lat"], cp["lon"]) for cp in checkpoints]
    forecasts = fetch_hourly_forecasts_batch(coords)

    for cp in checkpoints:
        pair = (round(cp["lat"], 2), round(cp["lon"], 2))
        by_hour = forecasts.get(pair, {})
        rounded_eta = round_eta_to_nearest_hour_utc(cp["eta"])
        hour_key = rounded_eta.strftime("%Y-%m-%dT%H:00")

        weather = by_hour.get(hour_key)
        if weather is None and by_hour:
            # Fallback to closest available timestamp if ETA is near boundary
            sorted_keys = sorted(by_hour.keys())
            weather = by_hour[sorted_keys[-1]] if hour_key > sorted_keys[-1] else by_hour[sorted_keys[0]]

        if weather is None:
            weather = {"wind_mph": 0.0, "rain_in_hr": 0.0, "snow_in_hr": 0.0}

        cp["wind_mph"] = weather["wind_mph"]
        cp["rain_in_hr"] = weather["rain_in_hr"]
        cp["snow_in_hr"] = weather["snow_in_hr"]
        cp["matched_forecast_hour"] = hour_key

    return checkpoints
