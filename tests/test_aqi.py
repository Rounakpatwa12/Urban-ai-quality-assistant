"""Unit tests for EPA AQI calculations and validation."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from urban_ai_assistant.aqi import analyze_pollutants, calculate_sub_index, get_aqi_category


class TestAQICalculations(unittest.TestCase):
    def test_pm25_good_boundary(self) -> None:
        self.assertEqual(calculate_sub_index("pm25", 0.0), 0)
        self.assertEqual(calculate_sub_index("pm25", 9.0), 50)

    def test_pm25_moderate_and_usg(self) -> None:
        moderate = calculate_sub_index("pm25", 20.0)
        self.assertTrue(51 <= moderate <= 100)
        usg = calculate_sub_index("pm25", 45.0)
        self.assertTrue(101 <= usg <= 150)

    def test_all_supported_pollutants(self) -> None:
        for pollutant, value in (
            ("pm25", 12.0),
            ("pm10", 50.0),
            ("o3", 60.0),
            ("no2", 50.0),
            ("so2", 30.0),
            ("co", 4.0),
        ):
            sub_aqi = calculate_sub_index(pollutant, value)
            self.assertTrue(0 <= sub_aqi <= 500)

    def test_analyze_pollutants_dominant_driver(self) -> None:
        result = analyze_pollutants({"pm25": 8.0, "o3": 90.0})
        self.assertEqual(result["dominant_pollutant"], "o3")
        self.assertGreaterEqual(result["overall_aqi"], 151)
        self.assertEqual(result["category"], "Unhealthy")

    def test_category_lookup(self) -> None:
        self.assertEqual(get_aqi_category(25).name, "Good")
        self.assertEqual(get_aqi_category(75).name, "Moderate")
        self.assertEqual(get_aqi_category(175).name, "Unhealthy")
        self.assertEqual(get_aqi_category(250).name, "Very Unhealthy")
        self.assertEqual(get_aqi_category(350).name, "Hazardous")

    def test_invalid_inputs_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            calculate_sub_index("unknown", 10.0)
        with self.assertRaises(ValueError):
            calculate_sub_index("pm25", -1.0)
        with self.assertRaises(ValueError):
            calculate_sub_index("pm25", float("nan"))
        with self.assertRaises(ValueError):
            calculate_sub_index("pm25", float("inf"))
        with self.assertRaises(ValueError):
            analyze_pollutants({})


if __name__ == "__main__":
    unittest.main()
