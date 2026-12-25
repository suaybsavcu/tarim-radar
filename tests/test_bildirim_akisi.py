"""calistir() akışı: Supabase, hava verisi ve WhatsApp taklit edilir."""
from datetime import date

import pytest
import requests

from tarim_radar import bildirim, fao56

SATIR = {"id": "p1", "ad": "Dere tarlası", "lat": 37.91234, "lon": 40.21234, "alan": 50}


@pytest.fixture
def ortam(monkeypatch):
    """(parseller, gönderilenler, kaydedilenler) listeleri; testler parselleri değiştirir."""
    parseller, gonderilen, kaydedilen = [dict(SATIR)], [], []

    class Db:
        def __init__(self, *_): pass
        def bildirim_isteyenler(self): return [{"user_id": "u1", "telefon": "0532 123 45 67"}]
        def parseller(self, _): return parseller
        def gonderildi_mi(self, _, parsel_id, t): return (parsel_id, t) in kaydedilen
        def bildirim_kaydet(self, _, parsel_id, t): kaydedilen.append((parsel_id, t))

    class Wa:
        def __init__(self, *_, **__): pass
        def gonder(self, telefon, parametreler): gonderilen.append((telefon, parametreler))

    def oneri(p, _):
        p.taw  # bilinmeyen toprak türünde gerçek model gibi KeyError verir
        return fao56.HaftalikOneri(fao56.Donem("Sapa kalkma", 0.8), 90, 160, 88, date(2027, 4, 12), 1, 120, "bad")

    for ad, deger in {"SUPABASE_URL": "https://x", "SUPABASE_SERVICE_ROLE_KEY": "k", "WHATSAPP_TOKEN": "t", "WHATSAPP_PHONE_NUMBER_ID": "1"}.items():
        monkeypatch.setenv(ad, deger)
    monkeypatch.delenv("DENEME", raising=False)
    monkeypatch.setattr(bildirim, "Veritabani", Db)
    monkeypatch.setattr(bildirim, "WhatsApp", Wa)
    monkeypatch.setattr(bildirim, "parsel_onerisi", oneri)
    return parseller, gonderilen, kaydedilen


def test_ayni_sulama_icin_ikinci_mesaj_gitmez(ortam):
    _, gonderilen, _ = ortam
    assert bildirim.calistir() == 0
    assert bildirim.calistir() == 0
    assert len(gonderilen) == 1
    telefon, parametreler = gonderilen[0]
    assert telefon == "905321234567"
    assert parametreler[:4] == ["Dere tarlası", "12 Nisan Pazartesi", "120", "6.000"]


def test_hava_verisi_hatasi_koordinati_loglamaz(ortam, monkeypatch, capsys):
    def hata(p, _):
        raise requests.HTTPError(f"503 for url: https://api?latitude={p.lat}")

    monkeypatch.setattr(bildirim, "parsel_onerisi", hata)
    assert bildirim.calistir() == 1
    cikti = capsys.readouterr().out
    assert "37.91234" not in cikti and "Dere tarlası" not in cikti
    assert "Parsel p1: hava verisi alınamadı (HTTPError)" in cikti


@pytest.mark.parametrize("bozuk", [{"toprak": "bilinmeyen"}, {"id": "p0", "ad": "eksik"}])
def test_bozuk_parsel_kaydi_digerlerini_engellemez(ortam, bozuk):
    parseller, gonderilen, _ = ortam
    parseller.insert(0, {**SATIR, "id": "p0", **bozuk} if "toprak" in bozuk else bozuk)
    assert bildirim.calistir() == 0
    assert len(gonderilen) == 1


def test_mesaj_gonderirken_ag_hatasi_kalan_parselleri_durdurmaz(ortam, monkeypatch):
    parseller, _, kaydedilen = ortam
    parseller.append({**SATIR, "id": "p2"})

    class Wa:
        def __init__(self, *_, **__): self.ilk = True
        def gonder(self, *_):
            if self.ilk:
                self.ilk = False
                raise requests.ConnectionError("koptu")

    monkeypatch.setattr(bildirim, "WhatsApp", Wa)
    assert bildirim.calistir() == 0
    assert [p for p, _ in kaydedilen] == ["p2"]
