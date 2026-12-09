"""Prakiraan cuaca langsung dari Open-Meteo (sumber yang sama dengan yang dipakai Bolang).

Open-Meteo hanya memberi prakiraan sampai 16 hari ke depan. Tanggal di luar itu tidak dipanggil.
"""
from datetime import date, timedelta
from typing import Any, Dict, Optional

RAIN_RISK_PCT = 70
FORECAST_DAYS = 16
DAILY = "precipitation_probability_max,precipitation_sum,temperature_2m_min,temperature_2m_max,weather_code"


def in_range(day: date, today: date) -> bool:
    return today <= day < today + timedelta(days=FORECAST_DAYS)


def params(lat: float, lon: float, day: date) -> Dict[str, Any]:
    return {"latitude": round(lat, 3), "longitude": round(lon, 3), "daily": DAILY,
            "timezone": "Asia/Jakarta", "start_date": day.isoformat(), "end_date": day.isoformat()}


def _first(daily: Dict[str, Any], key: str) -> Optional[float]:
    vals = daily.get(key) or []
    return vals[0] if vals else None


def to_weather(payload: Dict[str, Any], day: date) -> Dict[str, Any]:
    daily = payload.get("daily") or {}
    prob = _first(daily, "precipitation_probability_max")
    return {
        "date": day.isoformat(),
        "rain_probability": prob,
        "rain_mm": _first(daily, "precipitation_sum"),
        "temp_min": _first(daily, "temperature_2m_min"),
        "temp_max": _first(daily, "temperature_2m_max"),
        "rain_risk": prob is not None and prob >= RAIN_RISK_PCT,
    }
