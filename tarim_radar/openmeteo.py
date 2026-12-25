"""Open-Meteo istemcisi: 7+7 günlük tahmin ve geçmiş hava arşivi."""
from __future__ import annotations

import time
from datetime import date, timedelta

import requests

TAHMIN_URL = "https://api.open-meteo.com/v1/forecast"
ARSIV_URL = "https://archive-api.open-meteo.com/v1/archive"
GUNLUK = "et0_fao_evapotranspiration,precipitation_sum"
DENEME_SAYISI = 5


def _getir(url: str, params: dict, oturum, zaman_asimi: int) -> dict:
    """429 (çok fazla istek) ve sunucu hatalarında artan bekleme ile 5 kez dener."""
    for deneme in range(DENEME_SAYISI):
        r = (oturum or requests).get(url, params=params, timeout=zaman_asimi)
        if r.status_code != 429 and r.status_code < 500:
            break
        if deneme < DENEME_SAYISI - 1:  # son denemeden sonra beklemek sonucu değiştirmez
            time.sleep(10 * 2 ** deneme)
    r.raise_for_status()
    return r.json()


def tahmin(lat: float, lon: float, oturum: requests.Session | None = None) -> dict:
    return _getir(TAHMIN_URL, {
        "latitude": lat, "longitude": lon, "daily": GUNLUK,
        "past_days": 7, "forecast_days": 7, "timezone": "Europe/Istanbul",
    }, oturum, 30)


def arsiv(lat: float, lon: float, bas: date, son: date, oturum: requests.Session | None = None, ek_gunluk: str = "") -> dict:
    return _getir(ARSIV_URL, {
        "latitude": lat, "longitude": lon, "daily": GUNLUK + ("," + ek_gunluk if ek_gunluk else ""),
        "start_date": bas.isoformat(), "end_date": son.isoformat(), "timezone": "Europe/Istanbul",
    }, oturum, 60)


def sezon_gunleri(lat: float, lon: float, ekim: date, oturum: requests.Session | None = None) -> dict | None:
    """Ekimden tahmin penceresinin başına kadar arşiv (gerekmiyorsa None)."""
    ilk = date.today() - timedelta(days=7)
    if ekim >= ilk:
        return None
    return arsiv(lat, lon, ekim, ilk - timedelta(days=1), oturum)
