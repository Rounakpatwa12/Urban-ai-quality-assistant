"""EPA-compliant Air Quality Index (AQI) calculator and pollutant analyzer.

Implements official US EPA linear interpolation breakpoints for major urban
pollutants (PM2.5, PM10, O3, NO2, SO2, CO) with strict input validation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class AQICategory:
    """Represents an EPA AQI category with health guidance and accessible metadata."""

    name: str
    min_aqi: int
    max_aqi: int
    color_hex: str
    text_color_hex: str
    badge_label: str
    health_summary: str


AQI_CATEGORIES: Tuple[AQICategory, ...] = (
    AQICategory(
        name="Good",
        min_aqi=0,
        max_aqi=50,
        color_hex="#1B7A3D",
        text_color_hex="#FFFFFF",
        badge_label="GOOD",
        health_summary="Air quality is satisfactory; air pollution poses little or no risk.",
    ),
    AQICategory(
        name="Moderate",
        min_aqi=51,
        max_aqi=100,
        color_hex="#8A6D00",
        text_color_hex="#FFFFFF",
        badge_label="MODERATE",
        health_summary="Acceptable air quality; sensitive individuals should consider limiting prolonged outdoor exertion.",
    ),
    AQICategory(
        name="Unhealthy for Sensitive Groups",
        min_aqi=101,
        max_aqi=150,
        color_hex="#B84A00",
        text_color_hex="#FFFFFF",
        badge_label="USG",
        health_summary="Members of sensitive groups (asthma, children, older adults) may experience health effects.",
    ),
    AQICategory(
        name="Unhealthy",
        min_aqi=151,
        max_aqi=200,
        color_hex="#B91C1C",
        text_color_hex="#FFFFFF",
        badge_label="UNHEALTHY",
        health_summary="Everyone may begin to experience health effects; sensitive groups should avoid outdoor exertion.",
    ),
    AQICategory(
        name="Very Unhealthy",
        min_aqi=201,
        max_aqi=300,
        color_hex="#6D28D9",
        text_color_hex="#FFFFFF",
        badge_label="VERY UNHEALTHY",
        health_summary="Health alert: everyone may experience more serious health effects.",
    ),
    AQICategory(
        name="Hazardous",
        min_aqi=301,
        max_aqi=500,
        color_hex="#7F1D1D",
        text_color_hex="#FFFFFF",
        badge_label="HAZARDOUS",
        health_summary="Health warning of emergency conditions: everyone is likely to be affected.",
    ),
)

# Breakpoints: (C_low, C_high, I_low, I_high)
POLLUTANT_BREAKPOINTS: Dict[str, Tuple[Tuple[float, float, int, int], ...]] = {
    "pm25": (
        (0.0, 9.0, 0, 50),
        (9.1, 35.4, 51, 100),
        (35.5, 55.4, 101, 150),
        (55.5, 125.4, 151, 200),
        (125.5, 225.4, 201, 300),
        (225.5, 500.4, 301, 500),
    ),
    "pm10": (
        (0.0, 54.0, 0, 50),
        (55.0, 154.0, 51, 100),
        (155.0, 254.0, 101, 150),
        (255.0, 354.0, 151, 200),
        (355.0, 424.0, 201, 300),
        (425.0, 604.0, 301, 500),
    ),
    "o3": (
        (0.0, 54.0, 0, 50),
        (55.0, 70.0, 51, 100),
        (71.0, 85.0, 101, 150),
        (86.0, 105.0, 151, 200),
        (106.0, 200.0, 201, 300),
        (201.0, 500.0, 301, 500),
    ),
    "no2": (
        (0.0, 53.0, 0, 50),
        (54.0, 100.0, 51, 100),
        (101.0, 360.0, 101, 150),
        (361.0, 649.0, 151, 200),
        (650.0, 1249.0, 201, 300),
        (1250.0, 2049.0, 301, 500),
    ),
    "so2": (
        (0.0, 35.0, 0, 50),
        (36.0, 75.0, 51, 100),
        (76.0, 185.0, 101, 150),
        (186.0, 304.0, 151, 200),
        (305.0, 604.0, 201, 300),
        (605.0, 1004.0, 301, 500),
    ),
    "co": (
        (0.0, 4.4, 0, 50),
        (4.5, 9.4, 51, 100),
        (9.5, 12.4, 101, 150),
        (12.5, 15.4, 151, 200),
        (15.5, 30.4, 201, 300),
        (30.5, 50.4, 301, 500),
    ),
}

POLLUTANT_UNITS: Dict[str, str] = {
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "o3": "ppb",
    "no2": "ppb",
    "so2": "ppb",
    "co": "ppm",
}

POLLUTANT_LABELS: Dict[str, str] = {
    "pm25": "PM2.5 (Fine Particulate)",
    "pm10": "PM10 (Coarse Particulate)",
    "o3": "O3 (Ground-Level Ozone)",
    "no2": "NO2 (Nitrogen Dioxide)",
    "so2": "SO2 (Sulfur Dioxide)",
    "co": "CO (Carbon Monoxide)",
}


def calculate_sub_index(pollutant: str, concentration: float) -> int:
    """Calculate the AQI sub-index for a single pollutant concentration.

    Args:
        pollutant: Pollutant key (e.g., 'pm25', 'pm10', 'o3', 'no2', 'so2', 'co').
        concentration: Non-negative measured concentration.

    Returns:
        Integer AQI sub-index clamped to [0, 500].

    Raises:
        ValueError: If pollutant is unknown or concentration is negative/NaN.
    """
    key = pollutant.strip().lower()
    if key not in POLLUTANT_BREAKPOINTS:
        raise ValueError(f"Unsupported pollutant: {pollutant!r}")
    if not isinstance(concentration, (int, float)) or isinstance(concentration, bool):
        raise ValueError("Concentration must be a numeric value.")
    if concentration < 0 or concentration != concentration:  # NaN check
        raise ValueError("Concentration must be a non-negative finite number.")

    breakpoints = POLLUTANT_BREAKPOINTS[key]
    value = float(concentration)

    for idx, (c_low, c_high, i_low, i_high) in enumerate(breakpoints):
        if value <= c_high or idx == len(breakpoints) - 1:
            clamped = min(value, c_high)
            if clamped < c_low and idx > 0:
                # Handle small gaps between discrete EPA breakpoints by bridging from previous c_high
                c_low = breakpoints[idx - 1][1]
            span = c_high - c_low
            if span <= 0:
                return i_high
            aqi = ((i_high - i_low) / span) * (clamped - c_low) + i_low
            return max(0, min(500, round(aqi)))

    return 500


def get_aqi_category(aqi: int) -> AQICategory:
    """Return the EPA AQI category matching an integer AQI value."""
    clamped = max(0, min(500, int(aqi)))
    for category in AQI_CATEGORIES:
        if category.min_aqi <= clamped <= category.max_aqi:
            return category
    return AQI_CATEGORIES[-1]


def analyze_pollutants(readings: Dict[str, float]) -> Dict[str, object]:
    """Compute overall AQI, dominant pollutant, category, and sub-indices.

    Args:
        readings: Mapping of pollutant keys to non-negative concentrations.

    Returns:
        Structured dictionary with overall AQI, dominant pollutant, category
        details, and per-pollutant sub-indices.

    Raises:
        ValueError: If readings is empty or contains invalid values.
    """
    if not readings:
        raise ValueError("At least one pollutant reading is required.")

    sub_indices: Dict[str, int] = {}
    for key, val in readings.items():
        norm_key = key.strip().lower()
        if norm_key in POLLUTANT_BREAKPOINTS:
            sub_indices[norm_key] = calculate_sub_index(norm_key, val)

    if not sub_indices:
        raise ValueError("No supported pollutants found in readings.")

    dominant = max(sub_indices, key=lambda k: sub_indices[k])
    overall_aqi = sub_indices[dominant]
    category = get_aqi_category(overall_aqi)

    breakdown: List[Dict[str, object]] = []
    for key, sub_aqi in sub_indices.items():
        breakdown.append(
            {
                "pollutant": key,
                "label": POLLUTANT_LABELS[key],
                "concentration": round(float(readings[key]), 2),
                "unit": POLLUTANT_UNITS[key],
                "sub_aqi": sub_aqi,
                "category": get_aqi_category(sub_aqi).name,
            }
        )

    return {
        "overall_aqi": overall_aqi,
        "dominant_pollutant": dominant,
        "dominant_label": POLLUTANT_LABELS[dominant],
        "category": category.name,
        "badge_label": category.badge_label,
        "color_hex": category.color_hex,
        "text_color_hex": category.text_color_hex,
        "health_summary": category.health_summary,
        "sub_indices": sub_indices,
        "breakdown": breakdown,
    }
