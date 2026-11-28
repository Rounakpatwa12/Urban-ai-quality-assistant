"""Unit tests for forecasting and the Urban AI Assistant engine."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from urban_ai_assistant.assistant import answer_urban_query, build_stations_summary, forecast_pm25


class TestUrbanAssistant(unittest.TestCase):
    def test_forecast_trends(self) -> None:
        rising = forecast_pm25([10.0, 12.0, 14.0, 16.0], steps_ahead=3)
        self.assertEqual(rising["direction"], "Rising")
        self.assertEqual(rising["predictions_pm25"], [18.0, 20.0, 22.0])

        improving = forecast_pm25([20.0, 18.0, 16.0, 14.0], steps_ahead=2)
        self.assertEqual(improving["direction"], "Improving")

        stable = forecast_pm25([15.0, 15.1, 15.0, 15.1], steps_ahead=2)
        self.assertEqual(stable["direction"], "Stable")

    def test_forecast_validation(self) -> None:
        with self.assertRaises(ValueError):
            forecast_pm25([10.0], steps_ahead=3)
        with self.assertRaises(ValueError):
            forecast_pm25([10.0, 12.0], steps_ahead=0)
        with self.assertRaises(ValueError):
            forecast_pm25([10.0, 12.0], steps_ahead=13)

    def test_answer_outdoor_exercise_query(self) -> None:
        reply = answer_urban_query(
            question="Is it safe to run outside right now?",
            station_id="riverside-park",
            profile="general",
        )
        self.assertIn("Outdoor Activity Guidance", reply["headline"])
        self.assertLessEqual(reply["aqi"], 50)
        self.assertTrue(len(reply["recommendations"]) >= 2)

    def test_answer_sensitive_and_forecast_queries(self) -> None:
        health_reply = answer_urban_query(
            question="What should asthma patients do?",
            station_id="downtown-metro",
            profile="sensitive",
        )
        self.assertIn("Sensitive Group Advisory", health_reply["headline"])

        forecast_reply = answer_urban_query(
            question="What is the 3-hour forecast?",
            station_id="downtown-metro",
        )
        self.assertIn("Short-Term Air Quality Forecast", forecast_reply["headline"])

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

    def test_question_validation(self) -> None:
        with self.assertRaises(ValueError):
            answer_urban_query(question="   ")
        with self.assertRaises(ValueError):
            answer_urban_query(question="x" * 501)


if __name__ == "__main__":
    unittest.main()
