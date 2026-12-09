from .risk import (
    RISK_HIGH,
    RISK_LOW,
    RISK_MODERATE,
    RISK_NO_TRAVEL,
    RISK_SEVERE,
)


def compute_route_metrics(route: dict) -> dict:
    """Aggregate segment-weighted risk miles and distance-weighted average risk for a route."""
    checkpoints = route.get("checkpoints", [])
    totals = {
        RISK_LOW: 0.0,
        RISK_MODERATE: 0.0,
        RISK_HIGH: 0.0,
        RISK_SEVERE: 0.0,
        RISK_NO_TRAVEL: 0.0,
    }
    weighted_risk_sum = 0.0
    total_seg_miles = 0.0
    max_risk = RISK_LOW

    for cp in checkpoints:
        seg = float(cp.get("segment_miles", 0.0))
        level = int(cp.get("risk_level", RISK_LOW))
        totals[level] = totals.get(level, 0.0) + seg
        weighted_risk_sum += level * seg
        total_seg_miles += seg
        if level > max_risk:
            max_risk = level

    avg_risk = (weighted_risk_sum / total_seg_miles) if total_seg_miles > 0 else 0.0

    return {
        "no_travel_miles": round(totals[RISK_NO_TRAVEL], 2),
        "severe_miles": round(totals[RISK_SEVERE], 2),
        "high_miles": round(totals[RISK_HIGH], 2),
        "moderate_miles": round(totals[RISK_MODERATE], 2),
        "low_miles": round(totals[RISK_LOW], 2),
        "avg_risk": round(avg_risk, 3),
        "max_risk": max_risk,
    }


def _route_sort_key(route: dict) -> tuple:
    m = route["metrics"]
    return (
        1 if m["no_travel_miles"] > 0 else 0,
        round(m["severe_miles"], 4),
        round(m["high_miles"], 4),
        round(m["avg_risk"], 6),
        int(route["duration_seconds"]),
    )


def _format_duration(seconds: int) -> str:
    mins = round(seconds / 60)
    hrs, rem = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs}h {rem}m"
    return f"{rem}m"


def _explain_recommendation(winner: dict, others: list[dict], all_have_no_travel: bool) -> str:
    if not others:
        if all_have_no_travel:
            return (
                f"Only available route ({winner['metrics']['no_travel_miles']:.1f} mi No Travel — "
                "travel not advised)."
            )
        return "Only available route between origin and destination."

    wm = winner["metrics"]
    if not all_have_no_travel and any(o["metrics"]["no_travel_miles"] > 0 for o in others):
        return "Avoids No Travel segments present on alternative routes."

    min_other_severe = min(o["metrics"]["severe_miles"] for o in others)
    if wm["severe_miles"] < min_other_severe:
        return f"Fewest Severe risk miles ({wm['severe_miles']:.1f} mi vs {min_other_severe:.1f} mi)."

    min_other_high = min(o["metrics"]["high_miles"] for o in others)
    if wm["high_miles"] < min_other_high:
        return f"Fewest High risk miles ({wm['high_miles']:.1f} mi vs {min_other_high:.1f} mi)."

    min_other_avg = min(o["metrics"]["avg_risk"] for o in others)
    if wm["avg_risk"] < min_other_avg:
        return f"Lowest average weather risk ({wm['avg_risk']:.2f} vs {min_other_avg:.2f})."

    return f"Shortest travel time ({_format_duration(winner['duration_seconds'])})."


def recommend_best_route(routes: list[dict]) -> tuple[list[dict], dict]:
    """
    Compute risk metrics on each route and select the recommended route using strict priority:
      1. Avoid No Travel miles if a route without No Travel exists
      2. Fewest Severe miles
      3. Fewest High miles
      4. Lowest average risk
      5. Shortest travel time
    """
    for route in routes:
        route["metrics"] = compute_route_metrics(route)
        route["is_recommended"] = False
        route["recommendation_reason"] = None

    if not routes:
        return routes, {
            "recommended_route_index": None,
            "reason": None,
            "all_routes_no_travel": False,
            "warning": None,
        }

    ranked = sorted(routes, key=_route_sort_key)
    winner = ranked[0]
    others = ranked[1:]
    all_have_no_travel = all(r["metrics"]["no_travel_miles"] > 0 for r in routes)

    reason = _explain_recommendation(winner, others, all_have_no_travel)
    winner["is_recommended"] = True
    winner["recommendation_reason"] = reason

    warning = (
        "Warning: All available routes contain No Travel segments. "
        "Consider delaying departure or adjusting your route."
        if all_have_no_travel
        else None
    )

    return routes, {
        "recommended_route_index": winner["index"],
        "reason": reason,
        "all_routes_no_travel": all_have_no_travel,
        "warning": warning,
    }
