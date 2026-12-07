"""Tarım Radar veri seti: Diyarbakır ilçeleri için günlük hava + toprak + FAO-56 su dengesi.

Çıktılar (data/ klasörü):
    ilceler.csv          ilçe merkezleri ve SoilGrids toprak dokusu
    gunluk_su_dengesi.csv  her ilçe, her sezon, her gün: hava, Kc, bitki tüketimi, su açığı, sulama
    sezon_ozeti.csv      ilçe × sezon özeti: toplam tüketim, yağış, sulama sayısı ve miktarı
    ham/yield_df_bugday.csv   Kaggle "Crop Yield Prediction Dataset" (FAO) buğday satırları, ham
    bugday_verim_temiz.csv    aynı verinin tekrarları giderilmiş, ülke-yıl başına tek satır hali

    python -m tarim_radar.veri_seti                    # hepsi, son 5 sezon
    python -m tarim_radar.veri_seti --sadece iklim --sezon 2
    python -m tarim_radar.veri_seti --sadece verim
"""
from __future__ import annotations

import argparse
import csv
import time
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import requests

from . import fao56, openmeteo

VERI = Path(__file__).resolve().parent.parent / "data"

# İlçe merkezlerinin yaklaşık koordinatları (enlem, boylam)
ILCELER = [
    ("Bağlar", 37.900, 40.190), ("Kayapınar", 37.935, 40.170), ("Sur", 37.910, 40.235), ("Yenişehir", 37.925, 40.215),
    ("Bismil", 37.850, 40.660), ("Çermik", 38.135, 39.450), ("Çınar", 37.725, 40.415), ("Çüngüş", 38.210, 39.290),
    ("Dicle", 38.370, 40.070), ("Eğil", 38.255, 40.085), ("Ergani", 38.265, 39.760), ("Hani", 38.405, 40.395),
    ("Hazro", 38.250, 40.780), ("Kocaköy", 38.290, 40.500), ("Kulp", 38.500, 41.010), ("Lice", 38.460, 40.650),
    ("Silvan", 38.140, 41.000),
]
YONTEM = "yagmurlama"
EKIM = "11-01"
SOILGRIDS = "https://rest.isric.org/soilgrids/v2.0/properties/query"
KALINLIK = {"0-5cm": 5, "5-15cm": 10, "15-30cm": 15, "30-60cm": 30}


@dataclass
class Doku:
    kum: float
    mil: float
    kil: float
    kaynak: str

    @property
    def sinif(self) -> str:
        if self.kum >= 70:
            return "kumlu"
        if self.kil >= 40:
            return "killi"
        if self.kil >= 27:
            return "killi_tinli"
        return "tinli"


def doku_hesapla(yanit: dict) -> Doku:
    """SoilGrids yanıtından 0-60 cm kalınlık ağırlıklı kum/mil/kil yüzdesi."""
    deger = {}
    for katman in yanit["properties"]["layers"]:
        top = ag = 0.0
        for d in katman["depths"]:
            m = d["values"]["mean"]
            if m is None:
                continue
            top += m / katman["unit_measure"]["d_factor"] * KALINLIK[d["label"]]
            ag += KALINLIK[d["label"]]
        if not ag:
            raise ValueError("toprak verisi yok")
        deger[katman["name"]] = top / ag
    t = deger["sand"] + deger["silt"] + deger["clay"]
    return Doku(100 * deger["sand"] / t, 100 * deger["silt"] / t, 100 * deger["clay"] / t, "SoilGrids 2.0")


def toprak_getir(lat: float, lon: float, oturum: requests.Session) -> Doku:
    params = [("lon", lon), ("lat", lat), ("value", "mean")] + [("property", p) for p in ("clay", "sand", "silt")] \
        + [("depth", d) for d in KALINLIK]
    for deneme in range(3):
        try:
            r = oturum.get(SOILGRIDS, params=params, timeout=60)
            r.raise_for_status()
            return doku_hesapla(r.json())
        except (requests.RequestException, ValueError, KeyError):
            time.sleep(15 * (deneme + 1))
    return Doku(float("nan"), float("nan"), float("nan"), "Varsayılan (SoilGrids yanıt vermedi)")


def sezonlar(sayi: int, bugun: date | None = None) -> list[tuple[date, date]]:
    """Tamamlanmış son `sayi` sezonun (ekim, hasat) tarihleri, yeniden eskiye."""
    bugun = bugun or date.today()
    son_ekim = fao56.ekim_tarihi(EKIM, bugun)
    if son_ekim + timedelta(days=fao56.SEZON_GUN) >= bugun - timedelta(days=8):
        son_ekim = son_ekim.replace(year=son_ekim.year - 1)
    return [(e := son_ekim.replace(year=son_ekim.year - k), e + timedelta(days=fao56.SEZON_GUN)) for k in range(sayi)]


def sezon_satirlari(ilce: str, p: fao56.Parsel, ekim: date, hasat: date, arsiv: dict) -> tuple[list[dict], dict]:
    d = arsiv["daily"]
    gunler, ek = [], {}
    for i, t in enumerate(d["time"]):
        g = fao56.tarih(t)
        if ekim <= g <= hasat:
            gunler.append(fao56.Gun(g, d["et0_fao_evapotranspiration"][i], d["precipitation_sum"][i]))
            ek[g] = (d["temperature_2m_max"][i], d["temperature_2m_min"][i])
    m = fao56.kova_modeli(p, ekim, gunler)
    sezon = f"{ekim.year}-{ekim.year + 1}"
    satirlar = []
    for g, s in zip(gunler, m.seri):
        dn = fao56.gelisim(ekim, g.tarih)
        tmax, tmin = ek[g.tarih]
        satirlar.append({
            "ilce": ilce, "sezon": sezon, "tarih": g.tarih.isoformat(), "ekimden_gun": (g.tarih - ekim).days,
            "donem": dn.ad, "kc": round(dn.kc, 3), "tmax_c": tmax, "tmin_c": tmin,
            "et0_mm": g.et0, "yagis_mm": g.yagis, "etc_mm": round(s.etc, 2), "etkili_yagis_mm": round(s.yagis, 2),
            "su_acigi_mm": round(s.acik, 2), "net_sulama_mm": round(s.net, 2),
            "brut_sulama_mm": round(s.net / p.randiman, 2),
        })
    ozet = {
        "ilce": ilce, "sezon": sezon, "toprak": p.toprak, "taw_mm": p.taw,
        "toplam_et0_mm": round(sum(g.et0 or 0 for g in gunler), 1),
        "toplam_yagis_mm": round(sum(g.yagis or 0 for g in gunler), 1),
        "toplam_etc_mm": round(sum(s.etc for s in m.seri), 1),
        "sulama_sayisi": len(m.sulamalar),
        "toplam_brut_sulama_mm": round(sum(s.brut for s in m.sulamalar), 1),
        "ilk_sulama": m.sulamalar[0].tarih.isoformat() if m.sulamalar else "",
        "son_sulama": m.sulamalar[-1].tarih.isoformat() if m.sulamalar else "",
    }
    return satirlar, ozet


def yaz(yol: Path, satirlar: list[dict]) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    with yol.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)


def olustur(sezon_sayisi: int = 5, cikti: Path = VERI) -> None:
    oturum = requests.Session()
    araliklar = sezonlar(sezon_sayisi)
    bas, son = araliklar[-1][0], araliklar[0][1]
    ilce_satir, gunluk, ozet = [], [], []
    for i, (ad, lat, lon) in enumerate(ILCELER):
        if i:
            time.sleep(13)  # SoilGrids: dakikada en fazla 5 istek
        doku = toprak_getir(lat, lon, oturum)
        p = fao56.Parsel(id=ad, ad=ad, lat=lat, lon=lon, alan=1, toprak="killi_tinli" if doku.kum != doku.kum else doku.sinif,
                         yontem=YONTEM, ekim=EKIM)
        ilce_satir.append({"ilce": ad, "enlem": lat, "boylam": lon, "kum_yuzde": round(doku.kum, 1), "mil_yuzde": round(doku.mil, 1),
                           "kil_yuzde": round(doku.kil, 1), "toprak_sinifi": p.toprak, "taw_mm": p.taw, "toprak_kaynagi": doku.kaynak})
        arsiv = openmeteo.arsiv(lat, lon, bas, son, oturum, ek_gunluk="temperature_2m_max,temperature_2m_min")
        for ekim, hasat in araliklar:
            s, o = sezon_satirlari(ad, p, ekim, hasat, arsiv)
            gunluk += s
            ozet.append(o)
        print(f"{ad}: {p.toprak}, {len(araliklar)} sezon")
    yaz(cikti / "ilceler.csv", ilce_satir)
    yaz(cikti / "gunluk_su_dengesi.csv", sorted(gunluk, key=lambda r: (r["ilce"], r["tarih"])))
    yaz(cikti / "sezon_ozeti.csv", sorted(ozet, key=lambda r: (r["ilce"], r["sezon"])))
    print(f"Yazıldı: {len(ilce_satir)} ilçe, {len(gunluk)} günlük satır, {len(ozet)} sezon özeti → {cikti}")


def verim_olustur(cikti: Path = VERI) -> None:
    """Kaggle verim verisini indirir; buğday satırlarını ham ve temizlenmiş olarak yazar."""
    import kagglehub
    import pandas as pd

    from .verim_modeli import temizle

    klasor = Path(kagglehub.dataset_download("patelris/crop-yield-prediction-dataset"))
    ham = pd.read_csv(next(klasor.glob("**/yield_df.csv"))).drop(columns=["Unnamed: 0"], errors="ignore")
    bugday = ham[ham["Item"] == "Wheat"].reset_index(drop=True)
    (cikti / "ham").mkdir(parents=True, exist_ok=True)
    bugday.to_csv(cikti / "ham" / "yield_df_bugday.csv", index=False)
    temiz = temizle(bugday)
    temiz.to_csv(cikti / "bugday_verim_temiz.csv", index=False)
    print(f"Verim: ham {len(bugday)} satır, temiz {len(temiz)} satır, {temiz['Area'].nunique()} ülke")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description="Tarım Radar CSV veri setlerini üretir.")
    a.add_argument("--sezon", type=int, default=5, help="kaç tamamlanmış sezon (iklim)")
    a.add_argument("--sadece", choices=["iklim", "verim", "hepsi"], default="hepsi")
    arg = a.parse_args()
    if arg.sadece in ("verim", "hepsi"):
        verim_olustur()
    if arg.sadece in ("iklim", "hepsi"):
        olustur(arg.sezon)
