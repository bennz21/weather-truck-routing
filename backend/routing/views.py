from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import RoutePlanRequestSerializer
from .services.checkpoints import sample_checkpoints
from .services.geocoding import GeocodingError, geocode_autocomplete, reverse_geocode
from .services.heatmap import build_corridor_heatmap
from .services.recommendation import recommend_best_route
from .services.risk import classify_checkpoint_risk
from .services.routing import RoutingError, fetch_routes
from .services.weather import WeatherFetchError, attach_weather_to_checkpoints


@api_view(["GET"])
def health_check(request):
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode_view(request):
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"results": []})

    try:
        limit = min(10, max(1, int(request.query_params.get("limit", 6))))
    except ValueError:
        limit = 6

    try:
        results = geocode_autocomplete(query, limit=limit)
    except GeocodingError as exc:
        return Response(
            {"error": str(exc)},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return Response({"results": results})


@api_view(["GET"])
def reverse_geocode_view(request):
    try:
        lat = float(request.query_params.get("lat", ""))
        lon = float(request.query_params.get("lon", ""))
    except ValueError:
        return Response(
            {"error": "Valid numeric 'lat' and 'lon' query parameters are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return Response(
            {"error": "Coordinates out of range."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return Response({"result": reverse_geocode(lat, lon)})


@api_view(["POST"])
def plan_routes_view(request):
    serializer = RoutePlanRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"error": "Invalid trip parameters.", "details": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    origin = data["origin"]
    dest = data["destination"]
    departure_time = data["departure_time"]
    load_weight = data["load_weight"]
    interval_miles = data["interval_miles"]

    try:
        raw_routes = fetch_routes(
            origin["lat"], origin["lon"], dest["lat"], dest["lon"]
        )
    except RoutingError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    # Sample checkpoints across all routes, then batch-fetch weather in minimal calls
    all_checkpoints = []
    for route in raw_routes:
        cps = sample_checkpoints(
            coordinates=route["coordinates"],
            total_distance_miles=route["distance_miles"],
            total_duration_seconds=route["duration_seconds"],
            departure_time=departure_time,
            interval_miles=interval_miles,
        )
        route["checkpoints"] = cps
        all_checkpoints.extend(cps)

    try:
        attach_weather_to_checkpoints(all_checkpoints)
        heatmap = build_corridor_heatmap(raw_routes, departure_time)
    except WeatherFetchError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    # Classify risk for each checkpoint and serialize ETAs cleanly
    for route in raw_routes:
        for cp in route["checkpoints"]:
            risk_info = classify_checkpoint_risk(
                wind_mph=cp["wind_mph"],
                rain_in_hr=cp["rain_in_hr"],
                snow_in_hr=cp["snow_in_hr"],
                load_weight_lbs=load_weight,
            )
            cp.update(risk_info)
            cp["eta"] = cp["eta"].isoformat()
        # Drop raw coordinate array from response since geometry already has it
        route.pop("coordinates", None)

    scored_routes, recommendation = recommend_best_route(raw_routes)

    return Response({
        "origin": origin,
        "destination": dest,
        "departure_time": departure_time.isoformat(),
        "load_weight": load_weight,
        "interval_miles": interval_miles,
        "recommendation": recommendation,
        "routes": scored_routes,
        "heatmap": heatmap,
    })
