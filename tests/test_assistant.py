"""Unit tests for forecasting and the Urban AI Assistant engine."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from urban_ai_assistant.assistant import answer_urban_query, build_stations_summary, forecast_pm25


class TestUrbanAssistant(unittest.TestCase):
    def test_forecast_rising_trend(self) -> None:
        fc = forecast_pm25([10.0, 12.0, 14.0, 16.0], steps_ahead=3)
        self.assertEqual(fc["direction"], "Rising")
        self.assertEqual(fc["predictions_pm25"], [18.0, 20.0, 22.0])

    def test_forecast_requires_two_points(self) -> None:
        with self.assertRaises(ValueError):
            forecast_pm25([10.0], steps_ahead=3)

    def test_answer_outdoor_exercise_query(self) -> None:
        reply = answer_urban_query(
            question="Is it safe to run outside right now?",
            station_id="riverside-park",
            profile="general",
        )
        self.assertIn("Outdoor Activity Guidance", reply["headline"])
        self.assertLessEqual(reply["aqi"], 50)
        self.assertTrue(len(reply["recommendations"]) >= 2)

    def test_answer_planner_policy_query(self) -> None:
        reply = answer_urban_query(
            question="What urban policy reduces traffic pollution?",
            station_id="industrial-east",
            profile="planner",
        )
        self.assertIn("Urban Sustainability Insights", reply["headline"])
        self.assertTrue(any("Urban planning insight" in r for r in reply["recommendations"]))

    def test_answer_city_comparison_query(self) -> None:
        reply = answer_urban_query(question="Which area has the cleanest air?")
        self.assertIn("City-Wide Comparison", reply["headline"])
        self.assertIn("Riverside Greenbelt", reply["headline"])

    def test_build_stations_summary_returns_all_zones(self) -> None:
        summaries = build_stations_summary()
        self.assertEqual(len(summaries), 4)
        self.assertTrue(all("analysis" in s and "forecast" in s for s in summaries))

    def test_empty_question_rejected(self) -> None:
        with self.assertRaises(ValueError):
            answer_urban_query(question="   ")


if __name__ == "__main__":
    unittest.main()
