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
