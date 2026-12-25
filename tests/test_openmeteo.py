from datetime import date, timedelta

import pytest
import requests

from tarim_radar import openmeteo


class SahteOturum:
    """Sırayla verilen durum kodlarını döndürür, istekleri kaydeder."""

    def __init__(self, *kodlar):
        self.kodlar, self.istekler = list(kodlar), []

    def get(self, url, params=None, timeout=None):
        self.istekler.append((url, params))
        r = requests.Response()
        r.status_code = self.kodlar.pop(0)
        r._content = b'{"daily": {}}'
        return r


@pytest.fixture
def beklemeler(monkeypatch):
    liste = []
    monkeypatch.setattr(openmeteo.time, "sleep", liste.append)
    return liste


def test_limit_asiminda_bekleyip_yeniden_dener(beklemeler):
    oturum = SahteOturum(429, 503, 200)
    assert openmeteo.tahmin(37.9, 40.2, oturum) == {"daily": {}}
    assert beklemeler == [10, 20]


def test_son_denemeden_sonra_beklemez(beklemeler):
    with pytest.raises(requests.HTTPError):
        openmeteo.tahmin(37.9, 40.2, SahteOturum(*[503] * 5))
    assert beklemeler == [10, 20, 40, 80]


def test_istemci_hatasi_yeniden_denenmez(beklemeler):
    oturum = SahteOturum(400)
    with pytest.raises(requests.HTTPError):
        openmeteo.tahmin(37.9, 40.2, oturum)
    assert len(oturum.istekler) == 1 and beklemeler == []


def test_sezon_arsivi_tahmin_penceresinin_bir_gun_oncesinde_biter(beklemeler):
    oturum = SahteOturum(200)
    ekim = date.today() - timedelta(days=60)
    openmeteo.sezon_gunleri(37.9, 40.2, ekim, oturum)
    _, params = oturum.istekler[0]
    assert params["start_date"] == ekim.isoformat()
    assert params["end_date"] == (date.today() - timedelta(days=8)).isoformat()


def test_yeni_ekilen_parselde_arsiv_istenmez(beklemeler):
    oturum = SahteOturum()
    assert openmeteo.sezon_gunleri(37.9, 40.2, date.today() - timedelta(days=7), oturum) is None
    assert oturum.istekler == []
