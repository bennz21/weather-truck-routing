RISK_LOW = 0
RISK_MODERATE = 1
RISK_HIGH = 2
RISK_SEVERE = 3
RISK_NO_TRAVEL = 4

RISK_LABELS = {
    RISK_LOW: "Low",
    RISK_MODERATE: "Moderate",
    RISK_HIGH: "High",
    RISK_SEVERE: "Severe",
    RISK_NO_TRAVEL: "No Travel",
}


def classify_wind(wind_mph: float) -> tuple[int, str | None]:
    if wind_mph >= 55.0:
        return RISK_NO_TRAVEL, f"Extreme wind ({wind_mph:.1f} mph >= 55 mph)"
    if wind_mph >= 45.0:
        return RISK_SEVERE, f"Severe wind ({wind_mph:.1f} mph, 45-54 mph)"
    if wind_mph >= 35.0:
        return RISK_HIGH, f"High wind ({wind_mph:.1f} mph, 35-44 mph)"
    if wind_mph >= 25.0:
        return RISK_MODERATE, f"Moderate wind ({wind_mph:.1f} mph, 25-34 mph)"
    return RISK_LOW, None


def classify_rain(rain_in_hr: float) -> tuple[int, str | None]:
    if rain_in_hr > 1.00:
        return RISK_NO_TRAVEL, f"Extreme rain ({rain_in_hr:.2f} in/hr > 1.00 in/hr)"
    if rain_in_hr >= 0.50:
        return RISK_SEVERE, f"Severe rain ({rain_in_hr:.2f} in/hr, 0.50-1.00 in/hr)"
    if rain_in_hr >= 0.25:
        return RISK_HIGH, f"Heavy rain ({rain_in_hr:.2f} in/hr, 0.25-0.50 in/hr)"
    if rain_in_hr >= 0.10:
        return RISK_MODERATE, f"Moderate rain ({rain_in_hr:.2f} in/hr, 0.10-0.25 in/hr)"
    return RISK_LOW, None


def classify_snow(snow_in_hr: float) -> tuple[int, str | None]:
    if snow_in_hr > 3.0:
        return RISK_NO_TRAVEL, f"Extreme snow ({snow_in_hr:.2f} in/hr > 3.0 in/hr)"
    if snow_in_hr >= 2.0:
        return RISK_SEVERE, f"Severe snow ({snow_in_hr:.2f} in/hr, 2.0-3.0 in/hr)"
    if snow_in_hr >= 1.0:
        return RISK_HIGH, f"Heavy snow ({snow_in_hr:.2f} in/hr, 1.0-2.0 in/hr)"
    if snow_in_hr >= 0.5:
        return RISK_MODERATE, f"Moderate snow ({snow_in_hr:.2f} in/hr, 0.5-1.0 in/hr)"
    return RISK_LOW, None


def classify_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lbs: float,
) -> dict:
    """
    Classify a checkpoint into Low (0) .. No Travel (4) using exact weather thresholds
    and truck load rules.
    """
    wind_risk, wind_reason = classify_wind(wind_mph)
    rain_risk, rain_reason = classify_rain(rain_in_hr)
    snow_risk, snow_reason = classify_snow(snow_in_hr)

    risk_level = max(wind_risk, rain_risk, snow_risk)
    reasons = [r for r in (wind_reason, rain_reason, snow_reason) if r is not None]
    load_rule_triggered = None

    # Apply Load Rules on top of Wind + Load Weight
    if wind_mph >= 55.0:
        risk_level = RISK_NO_TRAVEL
        load_rule_triggered = (
            f"Wind {wind_mph:.1f} mph >= 55 mph: No Travel for any load"
        )
        reasons.append(load_rule_triggered)
    elif 45.0 <= wind_mph < 55.0 and load_weight_lbs > 30000:
        risk_level = RISK_NO_TRAVEL
        load_rule_triggered = (
            f"Load rule: Wind {wind_mph:.1f} mph (45-54 mph) with load "
            f"{load_weight_lbs:,.0f} lb (> 30,000 lb) -> No Travel"
        )
        reasons.append(load_rule_triggered)
    elif 35.0 <= wind_mph < 45.0 and load_weight_lbs > 40000:
        if risk_level < RISK_SEVERE:
            risk_level = RISK_SEVERE
        load_rule_triggered = (
            f"Load rule: Wind {wind_mph:.1f} mph (35-44 mph) with load "
            f"{load_weight_lbs:,.0f} lb (> 40,000 lb) -> Upgraded to Severe"
        )
        reasons.append(load_rule_triggered)

    return {
        "risk_level": risk_level,
        "risk_label": RISK_LABELS[risk_level],
        "load_rule_triggered": load_rule_triggered,
        "reasons": reasons,
        "reason": "; ".join(reasons) if reasons else "Clear conditions",
    }
