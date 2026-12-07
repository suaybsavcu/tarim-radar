from datetime import date, timedelta

import pytest

from tarim_radar import fao56, veri_seti


def soilgrids(kil, kum, mil):
    katman = lambda ad, v: {"name": ad, "unit_measure": {"d_factor": 10},
                            "depths": [{"label": d, "values": {"mean": v}} for d in veri_seti.KALINLIK]}
    return {"properties": {"layers": [katman("clay", kil), katman("sand", kum), katman("silt", mil)]}}


def test_doku_hesapla_ve_sinif():
    d = veri_seti.doku_hesapla(soilgrids(450, 200, 350))   # g/kg
    assert d.kil == pytest.approx(45) and d.kum == pytest.approx(20) and d.mil == pytest.approx(35)
    assert d.sinif == "killi"
    assert veri_seti.doku_hesapla(soilgrids(100, 750, 150)).sinif == "kumlu"


def test_bos_toprak_verisi_hata_verir():
    y = soilgrids(None, None, None)
    with pytest.raises(ValueError):
        veri_seti.doku_hesapla(y)


def test_sezonlar_tamamlanmis_sezonlari_verir():
    s = veri_seti.sezonlar(3, bugun=date(2026, 12, 7))
    assert s[0][0] == date(2025, 11, 1) and s[-1][0] == date(2023, 11, 1)
    for ekim, hasat in s:
        assert (hasat - ekim).days == fao56.SEZON_GUN and hasat < date(2026, 12, 7)


def test_sezon_satirlari():
    ekim = date(2024, 11, 1)
    hasat = ekim + timedelta(days=fao56.SEZON_GUN)
    gunler = [ekim + timedelta(days=i) for i in range(-10, fao56.SEZON_GUN + 10)]
    arsiv = {"daily": {"time": [g.isoformat() for g in gunler],
                       "et0_fao_evapotranspiration": [5.0] * len(gunler), "precipitation_sum": [0.0] * len(gunler),
                       "temperature_2m_max": [20.0] * len(gunler), "temperature_2m_min": [5.0] * len(gunler)}}
    p = fao56.Parsel(id="x", ad="x", lat=0, lon=0, alan=1, toprak="tinli")
    satirlar, ozet = veri_seti.sezon_satirlari("Test", p, ekim, hasat, arsiv)
    assert len(satirlar) == fao56.SEZON_GUN + 1
    assert satirlar[0]["tarih"] == ekim.isoformat() and satirlar[0]["ekimden_gun"] == 0
    assert ozet["sezon"] == "2024-2025" and ozet["sulama_sayisi"] > 0
    assert ozet["toplam_brut_sulama_mm"] == pytest.approx(sum(r["brut_sulama_mm"] for r in satirlar), abs=1)
