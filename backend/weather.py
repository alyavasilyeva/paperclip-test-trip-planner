"""
Weather and geocoding integration using free APIs:
- Nominatim (OpenStreetMap) for geocoding
- Open-Meteo for weather data (no API key required)
"""

import httpx
from datetime import date, datetime
from typing import Optional


async def geocode(location: str) -> Optional[dict]:
    """Convert a location name to lat/lon using Nominatim."""
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": location, "format": "json", "limit": 1}
    headers = {"User-Agent": "TripPlannerMVP/1.0"}
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.get(url, params=params, headers=headers)
            data = resp.json()
            if data:
                return {
                    "name": data[0].get("display_name", location),
                    "lat": float(data[0]["lat"]),
                    "lon": float(data[0]["lon"]),
                }
        except Exception:
            pass
    return None


async def get_weather_forecast(lat: float, lon: float, start_date: str, end_date: str) -> dict:
    """
    Fetch weather forecast or historical normals for a location and date range.
    Uses Open-Meteo (free, no key required).
    Returns a summary dict.
    """
    today = date.today()
    try:
        sd = datetime.strptime(start_date, "%Y-%m-%d").date()
        ed = datetime.strptime(end_date, "%Y-%m-%d").date()
    except ValueError:
        return {"summary": "Weather data unavailable (invalid dates)."}

    days_ahead = (sd - today).days

    if days_ahead <= 16:
        # Use forecast API
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,weathercode",
            "timezone": "auto",
            "start_date": start_date,
            "end_date": end_date,
        }
    else:
        # Use climate normals (historical averages via archive)
        # Fall back to a representative recent year for patterns
        url = "https://climate-api.open-meteo.com/v1/climate"
        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": start_date,
            "end_date": end_date,
            "models": "EC_Earth3P_HR",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        }

    async with httpx.AsyncClient(timeout=15) as client:
        try:
            resp = await client.get(url, params=params)
            data = resp.json()
            daily = data.get("daily", {})
            if not daily:
                return {"summary": "Weather data not available for these dates."}

            temps_max = daily.get("temperature_2m_max", [])
            temps_min = daily.get("temperature_2m_min", [])
            precip = daily.get("precipitation_sum", [])

            if not temps_max:
                return {"summary": "Weather data not available."}

            avg_high = round(sum(t for t in temps_max if t is not None) / max(len(temps_max), 1), 1)
            avg_low = round(sum(t for t in temps_min if t is not None) / max(len(temps_min), 1), 1)
            total_rain_days = sum(1 for p in precip if p and p > 1.0)
            total_days = len(temps_max)

            rain_pct = round(total_rain_days / max(total_days, 1) * 100)

            summary = (
                f"Expected temperatures: {avg_low}°C – {avg_high}°C. "
                f"Rain likely on ~{rain_pct}% of days ({total_rain_days}/{total_days} days with >1mm precipitation)."
            )
            return {
                "summary": summary,
                "avg_high_c": avg_high,
                "avg_low_c": avg_low,
                "rain_days": total_rain_days,
                "total_days": total_days,
                "raw_daily": {
                    "dates": daily.get("time", []),
                    "max_temps": temps_max,
                    "min_temps": temps_min,
                    "precip": precip,
                },
            }
        except Exception as e:
            return {"summary": f"Could not retrieve weather data: {str(e)}"}
