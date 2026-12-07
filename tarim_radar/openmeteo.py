"""Open-Meteo istemcisi: 7+7 günlük tahmin ve geçmiş hava arşivi."""
from __future__ import annotations

from datetime import date, timedelta

import requests

TAHMIN_URL = "https://api.open-meteo.com/v1/forecast"
ARSIV_URL = "https://archive-api.open-meteo.com/v1/archive"
GUNLUK = "et0_fao_evapotranspiration,precipitation_sum"


def tahmin(lat: float, lon: float, oturum: requests.Session | None = None) -> dict:
    r = (oturum or requests).get(TAHMIN_URL, params={
        "latitude": lat, "longitude": lon, "daily": GUNLUK,
        "past_days": 7, "forecast_days": 7, "timezone": "Europe/Istanbul",
    }, timeout=30)
    r.raise_for_status()
    return r.json()


def arsiv(lat: float, lon: float, bas: date, son: date, oturum: requests.Session | None = None, ek_gunluk: str = "") -> dict:
    r = (oturum or requests).get(ARSIV_URL, params={
        "latitude": lat, "longitude": lon, "daily": GUNLUK + ("," + ek_gunluk if ek_gunluk else ""),
        "start_date": bas.isoformat(), "end_date": son.isoformat(), "timezone": "Europe/Istanbul",
    }, timeout=60)
    r.raise_for_status()
    return r.json()


def sezon_gunleri(lat: float, lon: float, ekim: date, oturum: requests.Session | None = None) -> dict | None:
    """Ekimden tahmin penceresinin başına kadar arşiv (gerekmiyorsa None)."""
    ilk = date.today() - timedelta(days=7)
    if ekim >= ilk:
        return None
    return arsiv(lat, lon, ekim, ilk - timedelta(days=1), oturum)
