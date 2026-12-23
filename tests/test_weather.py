# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Tests with made-up forecasts: no network needed."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "voice"))
import weather  # noqa: E402

PORTLAND = {"name": "Portland", "latitude": 43.7, "longitude": -70.3, "country_code": "US",
            "admin1": "Maine", "country": "United States"}
PARIS = {"name": "Paris", "latitude": 48.9, "longitude": 2.3, "country_code": "FR",
         "admin1": "Ile-de-France", "country": "France"}
FORECAST = {
    "current": {"temperature_2m": 20.4, "apparent_temperature": -3.6, "weather_code": 0, "wind_speed_10m": 18.2},
    "daily": {"time": [f"2026-12-{day}" for day in range(23, 30)],  # Wednesday to Tuesday
              "weather_code": [3, 71, 0, 61, 63, 2, 1],
              "temperature_2m_max": [30.2, 25, 28, 40, 41, 35, 33],
              "temperature_2m_min": [20, -4.8, 10, 30, 31, 25, 20],
              "precipitation_probability_max": [None, 80, 0, 35, 90, 0, 0]}}


class WeatherTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "voice" / "home"
        self.weather = weather.Weather(self.file)
        self.places = [PORTLAND]
        self.asked = []
        patcher = mock.patch.object(weather, "fetch", self.fetch)
        patcher.start()
        self.addCleanup(patcher.stop)

    def fetch(self, host, _path, **query):
        self.asked.append(query)
        return {"results": self.places} if host.startswith("geocoding") else FORECAST

    def test_home_must_be_set_first(self):
        self.assertEqual(self.weather.report(), weather.NO_HOME)
        self.assertEqual(self.asked, [])

    def test_home_is_remembered(self):
        self.assertEqual(self.weather.set_home("portland maine"), "Your home is set to Portland, Maine.")
        again = weather.Weather(self.file)
        self.assertEqual(again.report(when="today"),
                         "Today, expect cloudy skies, with a high of 30 and a low of 20 degrees. Rain is unlikely.")
        self.assertEqual(self.asked[-1]["latitude"], 43.7)

    def test_damaged_home_file(self):
        self.file.parent.mkdir()
        for content in ("", "[]", "7", '{"name": "x"}'):
            self.file.write_text(content)
            self.assertEqual(self.weather.report(), weather.NO_HOME)

    def test_another_place(self):
        self.places = [PARIS]
        self.assertEqual(self.weather.report("Paris", "tomorrow"),
                         "Tomorrow in Paris, France, expect light snow, with a high of 25 and a low of minus 5 degrees. "
                         "The chance of snow is 80 percent.")
        self.weather.report("paris", "now")
        self.assertEqual(sum("name" in query for query in self.asked), 1)  # looked up once

    def test_dc_is_spelled_out(self):
        for name in ("Washington DC", "washington, d.c.", "Washington, D.C"):
            self.weather.find(name)
        self.assertEqual({q["name"][-4:] for q in self.asked}, {"D.C."})
        self.weather.find("Madcap")
        self.assertEqual(self.asked[-1]["name"], "Madcap")

    def test_weekday(self):
        self.assertTrue(self.weather.report("Portland", "sunday").startswith("On Sunday in Portland, Maine, expect rain,"))
        self.assertTrue(self.weather.report("Portland", "wednesday").startswith("On Wednesday in Portland, Maine, expect cloudy"))

    def test_now(self):
        self.assertEqual(self.weather.report("Portland", "now"),
                         "It is 20 degrees in Portland, Maine, with clear skies, and feels like minus 4. "
                         "The wind is 18 miles an hour.")

    def test_week_is_data(self):
        week = self.weather.report("Portland", "week")
        self.assertEqual((len(week["days"]), week["days"][0]["day"], week["degrees"]), (7, "Wednesday", "Fahrenheit"))

    def test_incomplete_forecast(self):
        self.places = [PARIS]
        gap = {"current": {**FORECAST["current"], "apparent_temperature": None},
               "daily": {**FORECAST["daily"], "temperature_2m_max": [None] * 7}}
        for data in (gap, {}):
            for when in ("now", "today", "week"):
                with mock.patch.dict(FORECAST, data, clear=True), mock.patch("weather.sys.stderr"):
                    self.assertEqual(self.weather.report("Paris", when), weather.UNREACHABLE)

    def test_problems(self):
        with self.assertRaises(ValueError):
            self.weather.report("Portland", "next year")
        self.places = []
        with self.assertRaises(ValueError):
            self.weather.report("Nowhereville")
        with mock.patch.object(weather, "fetch", side_effect=OSError("down")), redirect_stderr(io.StringIO()):
            self.assertEqual(self.weather.report("Paris"), weather.UNREACHABLE)
            self.assertEqual(self.weather.set_home("Paris"), weather.UNREACHABLE)


if __name__ == "__main__":
    unittest.main()
