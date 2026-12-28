# SPDX-FileCopyrightText: 2026 Joe Freeman
# SPDX-License-Identifier: MIT
"""Weather from Open-Meteo, which is free for non-commercial use and needs no key.

Only the place is sent to it. Data: https://open-meteo.com, licensed CC BY 4.0.
"""
import http.client
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from net import Connection

HOME_FILE = Path.home() / ".config" / "voice" / "home"
FAHRENHEIT = True  # False for Celsius and kilometres an hour
TIMEOUT_S = 8

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WHEN = ["now", "today", "tomorrow", *WEEKDAYS, "week"]

# The weather codes that Open-Meteo uses, in words that follow "expect".
SKIES = {0: "clear skies", 1: "mostly clear skies", 2: "some clouds", 3: "cloudy skies", 45: "fog", 48: "freezing fog",
         51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
         61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain",
         71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
         80: "light showers", 81: "showers", 82: "heavy showers", 85: "snow showers", 86: "heavy snow showers",
         95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with hail"}
SNOW = {71, 73, 75, 77, 85, 86}

NO_HOME = "I don't know where you live yet. Say, set my home to, and then your town and state or country."
UNREACHABLE = "I can't reach the weather service right now."


def fetch(host: str, path: str, **query) -> dict:
    connection = Connection(host, timeout=TIMEOUT_S)
    try:
        connection.request("GET", f"{path}?{urlencode(query)}")
        response = connection.getresponse()
        reply = response.read()
        if response.status != 200:
            raise OSError(f"{host} answered {response.status}: {reply[:200]!r}")
        return json.loads(reply)
    finally:
        connection.close()


def degrees(value: float) -> str:
    value = round(value)
    return f"minus {-value}" if value < 0 else str(value)


class Weather:
    def __init__(self, home_file: Path = HOME_FILE):
        self.home_file = home_file
        self.found = {}  # places looked up since the start

    @staticmethod
    def reach() -> None:
        """Raises OSError or ValueError if the forecast can't be fetched now. It doesn't ask about the user's home."""
        fetch("api.open-meteo.com", "/v1/forecast", latitude=0, longitude=0, current="temperature_2m")

    def find(self, name: str) -> dict:
        """Look up a place. Raises ValueError if there is none."""
        name = " ".join(str(name).split())[:80]
        name = re.sub(r"\bd\.? ?c\.?$", "D.C.", name, flags=re.IGNORECASE)  # the only spelling it knows
        if name.lower() not in self.found:
            results = fetch("geocoding-api.open-meteo.com", "/v1/search", name=name, count=1, language="en").get("results")
            if not results:
                raise ValueError(f"There is no place called {name}")
            place = results[0]
            area = place.get("admin1" if place.get("country_code") == "US" else "country")
            self.found[name.lower()] = {
                "name": f"{place['name']}, {area}" if area and area != place["name"] else place["name"],
                "latitude": place["latitude"], "longitude": place["longitude"]}
        return self.found[name.lower()]

    def home(self) -> dict | None:
        try:
            place = json.loads(self.home_file.read_text(encoding="utf-8"))
            return place if {"name", "latitude", "longitude"} <= set(place) else None
        except (OSError, ValueError, TypeError):
            return None

    def set_home(self, name: str) -> str:
        try:
            place = self.find(name)
        except (OSError, http.client.HTTPException) as error:
            return self.unreachable(error)
        self.home_file.parent.mkdir(parents=True, exist_ok=True)
        self.home_file.write_text(json.dumps(place), encoding="utf-8")
        self.home_file.chmod(0o600)
        return f"Your home is set to {place['name']}."

    def report(self, name: str = "", when: str = "today") -> str | dict:
        """A sentence, or data for "week"."""
        if when not in WHEN:
            raise ValueError(f"when must be one of {', '.join(WHEN)}")
        try:
            place = self.find(name) if name else self.home()
            if not place:
                return NO_HOME
            units = {"temperature_unit": "fahrenheit", "wind_speed_unit": "mph"} if FAHRENHEIT else {}
            data = fetch("api.open-meteo.com", "/v1/forecast", latitude=place["latitude"], longitude=place["longitude"],
                         current="temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
                         daily="weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                         timezone="auto", forecast_days=7, **units)
        except (OSError, http.client.HTTPException) as error:
            return self.unreachable(error)
        try:
            return self.describe(data, place["name"], f" in {place['name']}" if name else "", when)
        except (LookupError, TypeError, StopIteration) as error:  # something was missing
            return self.unreachable(error)

    def describe(self, data: dict, name: str, where: str, when: str) -> str | dict:
        if when == "now":
            return self.now(data["current"], where)
        days = self.days(data["daily"])
        if when == "week":
            return {"place": name, "degrees": "Fahrenheit" if FAHRENHEIT else "Celsius", "days": days}
        if when in WEEKDAYS:
            day = next(d for d in days if d["day"].lower() == when)
            when = f"on {day['day']}"
        else:
            day = days[1 if when == "tomorrow" else 0]
        text = (f"{when[0].upper()}{when[1:]}{where}, expect {day['sky']}, "
                f"with a high of {degrees(day['high'])} and a low of {degrees(day['low'])} degrees.")
        if day["chance"] >= 10:
            return text + f" The chance of {'snow' if day['snow'] else 'rain'} is {day['chance']} percent."
        return text + (" Rain is unlikely." if day["dry"] else "")

    @staticmethod
    def now(current: dict, where: str) -> str:
        text = (f"It is {degrees(current['temperature_2m'])} degrees{where}, "
                f"with {SKIES.get(current['weather_code'], 'unknown skies')}")
        if abs(current["apparent_temperature"] - current["temperature_2m"]) >= 3:
            text += f", and feels like {degrees(current['apparent_temperature'])}"
        if current["wind_speed_10m"] >= 10:
            speed = "miles" if FAHRENHEIT else "kilometers"
            text += f". The wind is {round(current['wind_speed_10m'])} {speed} an hour"
        return text + "."

    @staticmethod
    def days(daily: dict) -> list[dict]:
        rows = zip(daily["time"], daily["weather_code"], daily["temperature_2m_max"],
                   daily["temperature_2m_min"], daily["precipitation_probability_max"])
        return [{"day": date.fromisoformat(day).strftime("%A"), "sky": SKIES.get(code, "unknown skies"),
                 "high": round(high), "low": round(low), "chance": round(chance or 0), "snow": code in SNOW, "dry": code < 51}
                for day, code, high, low, chance in rows]

    @staticmethod
    def unreachable(error: Exception) -> str:
        print(f"Weather failed: {error!r}", file=sys.stderr, flush=True)
        return UNREACHABLE
