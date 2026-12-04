"""Parseller için 7 günlük hava tahminini Open-Meteo'dan çeker ve
basit bir sulama ihtiyacı hesaplar. Çıktı: docs/data/hava.json (web panel okur)."""
import json
from datetime import datetime, timezone
from pathlib import Path

import requests

KOK = Path(__file__).resolve().parent.parent
KC_BUGDAY = 1.15  # buğday orta dönem bitki katsayısı (FAO-56); döneme göre değişir

parseller = json.loads((KOK / "data" / "parseller.json").read_text(encoding="utf-8"))

sonuc = []
for p in parseller:
    params = {
        "latitude": p["enlem"],
        "longitude": p["boylam"],
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,"
                 "et0_fao_evapotranspiration,wind_speed_10m_max",
        "timezone": "Europe/Istanbul",
        "forecast_days": 7,
    }
    gunluk = requests.get("https://api.open-meteo.com/v1/forecast",
                          params=params, timeout=30).json()["daily"]

    # Bitkinin su ihtiyacı (ETc = ET0 x Kc) eksi yağış = sulama ihtiyacı (mm)
    etc = sum(e * KC_BUGDAY for e in gunluk["et0_fao_evapotranspiration"])
    yagis = sum(gunluk["precipitation_sum"])
    ihtiyac = max(0.0, etc - yagis)

    sonuc.append({**p, "hava": gunluk,
                  "haftalik_su_ihtiyaci_mm": round(etc, 1),
                  "haftalik_yagis_mm": round(yagis, 1),
                  "onerilen_sulama_mm": round(ihtiyac, 1)})

cikti = {"guncelleme": datetime.now(timezone.utc).isoformat(timespec="minutes"),
         "parseller": sonuc}
hedef = KOK / "docs" / "data" / "hava.json"
hedef.parent.mkdir(parents=True, exist_ok=True)
hedef.write_text(json.dumps(cikti, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Tamam: {len(sonuc)} parsel güncellendi -> {hedef}")
