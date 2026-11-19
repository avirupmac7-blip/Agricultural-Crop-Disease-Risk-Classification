"""Current weather and recent rain for a farm location, from Open-Meteo (free, no key).
Returns None when the service cannot be reached, so a scan never fails because of weather."""
import json
import urllib.parse
import urllib.request

URL = "https://api.open-meteo.com/v1/forecast"


def fetch(lat: float, lon: float, timeout: float = 4.0) -> dict | None:
    q = urllib.parse.urlencode({
        "latitude": round(lat, 3), "longitude": round(lon, 3), "timezone": "auto",
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        "daily": "precipitation_sum", "past_days": 3, "forecast_days": 4})
    try:
        with urllib.request.urlopen(f"{URL}?{q}", timeout=timeout) as r:
            return parse(json.load(r))
    except Exception:
        return None


def parse(data: dict) -> dict | None:
    """Pick out what the app shows. Daily precipitation_sum has 3 past days, today, then 3 forecast days."""
    try:
        cur = data["current"]
        rain = [x or 0.0 for x in data["daily"]["precipitation_sum"]]
        return {"temp_c": round(cur["temperature_2m"], 1), "humidity": round(cur["relative_humidity_2m"]),
                "wind_kmh": round(cur["wind_speed_10m"], 1),
                "rain_past3_mm": round(sum(rain[:3]), 1), "rain_next3_mm": round(sum(rain[4:7]), 1)}
    except Exception:
        return None
