import pytest

from tarim_radar import whatsapp
from tarim_radar.whatsapp import WhatsApp, telefon_maskele


def test_actions_logunda_telefon_ve_parsel_adi_gorunmez(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    WhatsApp("", "0", deneme=True).gonder("905321234567", ["Dere tarlası", "12 Nisan"])
    cikti = capsys.readouterr().out
    assert "905321234567" not in cikti and "Dere tarlası" not in cikti
    assert "90******4567" in cikti


def test_telefon_maskele():
    assert telefon_maskele("905321234567") == "90******4567"


@pytest.mark.parametrize("govde, beklenen", [
    (b'{"error": {"code": 131030, "type": "OAuthException", "message": "905321234567 not allowed"}}', "kod 131030, tür OAuthException"),
    (b"<html>", "ayrıntı yok"),
    (b'{"error": "x"}', "ayrıntı yok"),
])
def test_hata_mesaji_kodu_verir_numarayi_vermez(monkeypatch, govde, beklenen):
    def post(*_, **__):
        r = whatsapp.requests.Response()
        r.status_code, r._content = 400, govde
        return r

    monkeypatch.setattr(whatsapp.requests, "post", post)
    with pytest.raises(RuntimeError) as e:
        WhatsApp("t", "1").gonder("905321234567", ["a"])
    assert beklenen in str(e.value) and "905321234567" not in str(e.value)
