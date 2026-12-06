from datetime import date, timedelta

import pytest

from tarim_radar import fao56
from tarim_radar.whatsapp import telefon_duzelt


def parsel(**kw):
    return fao56.Parsel(id="t", ad="Test", lat=37.86, lon=40.62, alan=10, **kw)


@pytest.mark.parametrize("gun,kc", [(0, 0.4), (100, 0.4), (150, 0.775), (200, 1.15), (230, 0.725), (241, 0.0), (-1, 0.0)])
def test_gelisim_kc(gun, kc):
    ekim = date(2025, 11, 1)
    assert fao56.gelisim(ekim, ekim + timedelta(days=gun)).kc == pytest.approx(kc)


@pytest.mark.parametrize("ref,beklenen", [(date(2026, 12, 6), date(2026, 11, 1)), (date(2027, 4, 1), date(2026, 11, 1)),
                                          (date(2026, 7, 31), date(2025, 11, 1))])
def test_ekim_tarihi(ref, beklenen):
    assert fao56.ekim_tarihi("11-01", ref) == beklenen


def test_kova_modeli_kurak_sezonda_sulama_yapar():
    p = parsel(toprak="killi_tinli", yontem="damla")
    ekim = date(2025, 11, 1)
    gunler = [fao56.Gun(ekim + timedelta(days=i), et0=6.0, yagis=0.0) for i in range(240)]
    m = fao56.kova_modeli(p, ekim, gunler)
    assert m.sulamalar, "yağışsız sezonda sulama gerekmeli"
    for s in m.sulamalar:
        assert s.net > p.raw
        assert s.brut == pytest.approx(s.net / 0.9)
    assert all(0 <= g.acik <= p.taw for g in m.seri)


def test_kova_modeli_yagisli_sezonda_sulama_yok():
    p = parsel()
    ekim = date(2025, 11, 1)
    gunler = [fao56.Gun(ekim + timedelta(days=i), et0=3.0, yagis=10.0) for i in range(240)]
    assert not fao56.kova_modeli(p, ekim, gunler).sulamalar


def test_kumlu_toprak_daha_sik_sulanir():
    ekim = date(2025, 11, 1)
    gunler = [fao56.Gun(ekim + timedelta(days=i), et0=5.0, yagis=0.0) for i in range(240)]
    kumlu = fao56.kova_modeli(parsel(toprak="kumlu"), ekim, gunler)
    killi = fao56.kova_modeli(parsel(toprak="killi"), ekim, gunler)
    assert len(kumlu.sulamalar) > len(killi.sulamalar)


def test_tahmin_gunlerinde_sulama_karari_verilmez_ama_tarih_bulunur():
    p = parsel()
    bugun = date(2027, 5, 10)
    ekim = fao56.ekim_tarihi(p.ekim, bugun)
    gunler = [fao56.Gun(ekim + timedelta(days=i), et0=6.0, yagis=0.0, sula=(ekim + timedelta(days=i)) < bugun - timedelta(days=7))
              for i in range((bugun - ekim).days + 7)]
    o = fao56.haftalik_oneri(p, gunler, bugun)
    assert o.donem.kc > 0
    assert o.sulama_tarihi is not None and 0 <= o.gun_sonra < 7
    assert o.brut_mm > 0


@pytest.mark.parametrize("girdi,cikti", [("0532 123 45 67", "905321234567"), ("+90 532 123 4567", "905321234567"),
                                         ("5321234567", "905321234567"), ("123", None)])
def test_telefon_duzelt(girdi, cikti):
    assert telefon_duzelt(girdi) == cikti
