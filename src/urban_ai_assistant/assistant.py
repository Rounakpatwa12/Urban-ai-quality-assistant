"""Urban environmental datasets, forecasting, and AI assistant engine.

Provides curated urban station profiles, lightweight linear-regression
trend forecasting, cached city-wide zone comparison, and a deterministic AI
assistant for citizens, sensitive groups, commuters, and urban planners.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from .aqi import analyze_pollutants

# Curated urban monitoring profiles for immediate offline exploration
URBAN_STATIONS: Dict[str, Dict[str, object]] = {
    "downtown-metro": {
        "id": "downtown-metro",
        "name": "Downtown Metro Hub",
        "zone": "Commercial / High-Traffic Corridor",
        "readings": {"pm25": 38.2, "pm10": 72.0, "no2": 64.0, "o3": 48.0, "so2": 14.0, "co": 2.1},
        "hourly_pm25_history": [29.0, 31.5, 34.0, 36.2, 37.8, 38.2],
        "traffic_index": 82,
        "green_cover_pct": 14,
    },
    "riverside-park": {
        "id": "riverside-park",
        "name": "Riverside Greenbelt",
        "zone": "Residential / Urban Parkland",
        "readings": {"pm25": 8.4, "pm10": 22.0, "no2": 18.0, "o3": 39.0, "so2": 5.0, "co": 0.6},
        "hourly_pm25_history": [10.2, 9.8, 9.4, 8.9, 8.6, 8.4],
        "traffic_index": 24,
        "green_cover_pct": 46,
    },
    "industrial-east": {
        "id": "industrial-east",
        "name": "Industrial East Freight Zone",
        "zone": "Logistics & Manufacturing",
        "readings": {"pm25": 68.5, "pm10": 145.0, "no2": 112.0, "o3": 58.0, "so2": 42.0, "co": 4.8},
        "hourly_pm25_history": [54.0, 58.2, 61.0, 64.5, 66.8, 68.5],
        "traffic_index": 91,
        "green_cover_pct": 8,
    },
    "university-district": {
        "id": "university-district",
        "name": "University & Innovation District",
        "zone": "Mixed-Use / Transit-Oriented",
        "readings": {"pm25": 16.5, "pm10": 38.0, "no2": 34.0, "o3": 56.0, "so2": 9.0, "co": 1.1},
        "hourly_pm25_history": [18.0, 17.5, 17.2, 16.9, 16.7, 16.5],
        "traffic_index": 45,
        "green_cover_pct": 31,
    },
}

_POLLUTANT_GUIDANCE: Dict[str, str] = {
    "pm25": "Particulate matter is the primary driver: use MERV-13/HEPA filtration indoors and avoid roadside corridors.",
    "pm10": "Particulate matter is the primary driver: use MERV-13/HEPA filtration indoors and avoid roadside corridors.",
    "o3": "Ground-level ozone peaks in afternoon sunlight: schedule outdoor exercise before 10:00 AM or after sunset.",
    "no2": "Traffic combustion gases are elevated: favor electric transit or routes separated from arterial roadways.",
    "co": "Traffic combustion gases are elevated: favor electric transit or routes separated from arterial roadways.",
    "so2": "Sulfur dioxide is elevated: stay upwind of industrial corridors and monitor respiratory comfort.",
}

_AUDIENCE_GUIDANCE: Dict[str, str] = {
    "sensitive": "Sensitive-group protocol: keep rescue inhalers accessible and check hourly AQI before going out.",
    "commuter": "Commuter tip: switch vehicle HVAC to recirculation mode in congestion or choose greenway bike paths.",
    "planner": "Urban planning insight: expand roadside tree canopy, enforce low-emission zones, and incentivize off-peak freight.",
}


def forecast_pm25(history: List[float], steps_ahead: int = 3) -> Dict[str, object]:
    """Forecast short-term PM2.5 trend using ordinary least squares regression."""
    if len(history) < 2:
        raise ValueError("At least 2 historical data points are required for forecasting.")
    if not 1 <= steps_ahead <= 12:
        raise ValueError("steps_ahead must be between 1 and 12.")

    n = len(history)
    mean_x = (n - 1) / 2.0
    mean_y = sum(history) / n

    numerator = sum((x - mean_x) * (y - mean_y) for x, y in enumerate(history))
    denominator = sum((x - mean_x) ** 2 for x in range(n))
    slope = numerator / denominator if denominator > 0 else 0.0
    intercept = mean_y - slope * mean_x

    predictions = [round(max(0.0, intercept + slope * (n - 1 + step)), 2) for step in range(1, steps_ahead + 1)]

    if slope > 0.5:
        direction = "Rising"
    elif slope < -0.5:
        direction = "Improving"
    else:
        direction = "Stable"

    horizon_analysis = analyze_pollutants({"pm25": predictions[-1]})
    return {
        "slope_per_hour": round(slope, 3),
        "direction": direction,
        "predictions_pm25": predictions,
        "horizon_aqi": horizon_analysis["overall_aqi"],
        "horizon_category": horizon_analysis["category"],
    }


def generate_recommendations(
    analysis: Dict[str, object],
    profile: str = "general",
    forecast: Optional[Dict[str, object]] = None,
) -> List[str]:
    """Generate actionable, audience-tailored urban air quality guidance."""
    aqi = int(analysis["overall_aqi"])
    dominant = str(analysis["dominant_pollutant"])
    audience = profile.strip().lower()

    recs: List[str] = [_aqi_activity_tip(aqi)]
    if dominant in _POLLUTANT_GUIDANCE:
        recs.append(_POLLUTANT_GUIDANCE[dominant])
    if audience in _AUDIENCE_GUIDANCE:
        recs.append(_AUDIENCE_GUIDANCE[audience])

    if forecast and forecast.get("direction") == "Rising":
        recs.append(
            f"Trend alert: PM2.5 is rising ({forecast['slope_per_hour']} µg/m³/hr); "
            f"projected AQI in 3 hours is {forecast['horizon_aqi']} ({forecast['horizon_category']})."
        )
    elif forecast and forecast.get("direction") == "Improving":
        recs.append("Trend update: dispersion conditions are improving over the next 3 hours.")

    return recs


def _aqi_activity_tip(aqi: int) -> str:
    """Return baseline outdoor activity guidance for an AQI value."""
    if aqi <= 50:
        return "Air quality is ideal for outdoor walking, cycling, and community events."
    if aqi <= 100:
        return "Outdoor activities are generally safe; sensitive individuals should monitor symptoms."
    if aqi <= 150:
        return "Reduce prolonged or heavy outdoor exertion; prefer shaded, low-traffic routes."
    if aqi <= 200:
        return "Move vigorous workouts indoors and keep windows closed during peak traffic hours."
    return "Avoid outdoor exertion, run HEPA indoor air filtration, and wear a well-fitted N95/KN95 mask outside."


@lru_cache(maxsize=1)
def _cached_station_summaries() -> Tuple[Dict[str, object], ...]:
    """Precompute and cache analyzed station summaries for O(1) repeated lookups."""
    summaries: List[Dict[str, object]] = []
    for station_id, info in URBAN_STATIONS.items():
        readings = dict(info["readings"])  # type: ignore[arg-type]
        analysis = analyze_pollutants(readings)
        history = list(info["hourly_pm25_history"])  # type: ignore[arg-type]
        forecast = forecast_pm25(history, steps_ahead=3)
        summaries.append(
            {
                "id": station_id,
                "name": info["name"],
                "zone": info["zone"],
                "traffic_index": info["traffic_index"],
                "green_cover_pct": info["green_cover_pct"],
                "readings": readings,
                "hourly_pm25_history": history,
                "analysis": analysis,
                "forecast": forecast,
                "recommendations": generate_recommendations(analysis, forecast=forecast),
            }
        )
    return tuple(summaries)


def build_stations_summary() -> List[Dict[str, object]]:
    """Return analyzed, forecasted summaries for all urban monitoring zones."""
    return list(_cached_station_summaries())


@lru_cache(maxsize=1)
def get_ranked_stations() -> List[Dict[str, object]]:
    """Return all urban monitoring zones sorted from cleanest to highest AQI."""
    return sorted(
        _cached_station_summaries(),
        key=lambda item: int(item["analysis"]["overall_aqi"]),  # type: ignore[index]
    )


def _format_intent_reply(
    q_lower: str,
    station: Dict[str, object],
    analysis: Dict[str, object],
    forecast: Dict[str, object],
) -> Tuple[str, str]:
    """Select the most relevant headline and detailed explanation for a query."""
    aqi = int(analysis["overall_aqi"])
    category = str(analysis["category"])
    dominant_label = str(analysis["dominant_label"])

    if any(word in q_lower for word in ("cleanest", "best", "compare", "worst", "ranking")):
        ranked = get_ranked_stations()
        cleanest, most_polluted = ranked[0], ranked[-1]
        return (
            f"City-Wide Comparison: {cleanest['name']} has the cleanest air",
            f"Cleanest zone: {cleanest['name']} (AQI {cleanest['analysis']['overall_aqi']}). "  # type: ignore[index]
            f"Highest exposure zone: {most_polluted['name']} (AQI {most_polluted['analysis']['overall_aqi']}). "  # type: ignore[index]
            f"Selected zone ({station['name']}) is currently at AQI {aqi} ({category}).",
        )

    if any(word in q_lower for word in ("run", "exercise", "jog", "walk", "outdoor", "sport", "bike")):
        safety = "safe for outdoor exercise" if aqi <= 100 else "better suited for indoor or low-intensity activity"
        return (
            f"Outdoor Activity Guidance for {station['name']}: Currently {safety}.",
            f"The current AQI is {aqi} ({category}), driven primarily by {dominant_label}. "
            f"Over the next 3 hours, the trend is {str(forecast['direction']).lower()} "
            f"(projected AQI {forecast['horizon_aqi']}).",
        )

    if any(word in q_lower for word in ("forecast", "trend", "next", "hour", "tomorrow", "predict")):
        preds = ", ".join(str(v) for v in forecast["predictions_pm25"])  # type: ignore[arg-type]
        return (
            f"Short-Term Air Quality Forecast for {station['name']}: {forecast['direction']}",
            f"PM2.5 is changing at {forecast['slope_per_hour']} µg/m³ per hour. "
            f"Predicted PM2.5 for the next 3 hours: {preds} µg/m³, "
            f"reaching AQI {forecast['horizon_aqi']} ({forecast['horizon_category']}).",
        )

    if any(word in q_lower for word in ("policy", "city", "plan", "reduce", "traffic", "tree", "green")):
        return (
            f"Urban Sustainability Insights for {station['name']}",
            f"Zone: {station['zone']}. Traffic index is {station['traffic_index']}/100 and green cover is "
            f"{station['green_cover_pct']}%. Prioritizing clean transit corridors and expanding vegetative buffers "
            f"can significantly reduce {dominant_label} exposure.",
        )

    if any(word in q_lower for word in ("asthma", "child", "elder", "sensitive", "health", "mask", "risk")):
        return (
            f"Health & Sensitive Group Advisory ({category} — AQI {aqi})",
            str(analysis["health_summary"]),
        )

    return (
        f"{station['name']} Status: AQI {aqi} ({category})",
        f"Primary pollutant is {dominant_label}. {analysis['health_summary']} "
        f"Short-term trend is {str(forecast['direction']).lower()}.",
    )


def answer_urban_query(
    question: str,
    station_id: str = "downtown-metro",
    profile: str = "general",
    custom_readings: Optional[Dict[str, float]] = None,
) -> Dict[str, object]:
    """Answer natural-language questions using current station data and AI heuristics."""
    cleaned_q = question.strip()
    if not cleaned_q:
        raise ValueError("Please enter a question for the Urban AI Assistant.")
    if len(cleaned_q) > 500:
        raise ValueError("Question must be 500 characters or fewer.")

    station = URBAN_STATIONS.get(station_id, URBAN_STATIONS["downtown-metro"])
    readings = custom_readings if custom_readings else dict(station["readings"])  # type: ignore[arg-type]
    analysis = analyze_pollutants(readings)
    history = list(station["hourly_pm25_history"])  # type: ignore[arg-type]
    forecast = forecast_pm25(history, steps_ahead=3)
    recs = generate_recommendations(analysis, profile=profile, forecast=forecast)
    headline, details = _format_intent_reply(cleaned_q.lower(), station, analysis, forecast)
    confidence = round(max(0.72, min(0.96, 0.94 - abs(float(forecast["slope_per_hour"])) * 0.02)), 2)

    return {
        "station_id": station["id"],
        "station_name": station["name"],
        "headline": headline,
        "answer": details,
        "recommendations": recs,
        "aqi": int(analysis["overall_aqi"]),
        "category": str(analysis["category"]),
        "forecast": forecast,
        "confidence": confidence,
    }
