"""Günlük sulama bildirimi: GitHub Actions her sabah çalıştırır.

Akış: WhatsApp'a rıza veren kullanıcılar → parselleri → su dengesi → 2 gün içinde sulama
gerekiyorsa (daha önce bu sulama için mesaj atılmadıysa) şablon mesaj gönder.

Ortam değişkenleri (GitHub → Settings → Secrets and variables → Actions):
    SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
    WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_SABLON (isteğe bağlı)
    SITE_URL (isteğe bağlı), DENEME=1 → mesaj göndermeden sadece yazdırır
"""
from __future__ import annotations

import os
import sys
from datetime import date

import requests

from . import fao56, openmeteo
from .veritabani import Veritabani
from .whatsapp import WhatsApp, telefon_duzelt

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def tarih_metni(t: date) -> str:
    return f"{t.day} {AYLAR[t.month - 1]} {GUNLER[t.weekday()]}"


def parsel_onerisi(p: fao56.Parsel, oturum: requests.Session) -> fao56.HaftalikOneri:
    ekim = fao56.ekim_tarihi(p.ekim)
    tahmin = openmeteo.tahmin(p.lat, p.lon, oturum)
    arsiv = openmeteo.sezon_gunleri(p.lat, p.lon, ekim, oturum)
    return fao56.haftalik_oneri(p, fao56.gunleri_birlestir(arsiv, tahmin))


def calistir() -> int:
    url, anahtar = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    token, no_id = os.environ.get("WHATSAPP_TOKEN"), os.environ.get("WHATSAPP_PHONE_NUMBER_ID")
    deneme = os.environ.get("DENEME") == "1"
    if not (url and anahtar):
        print("Supabase ayarları yok, bildirim atlanıyor.")
        return 0
    if not (token and no_id) and not deneme:
        print("WhatsApp ayarları yok, bildirim atlanıyor.")
        return 0

    db = Veritabani(url, anahtar)
    wa = WhatsApp(token or "", no_id or "0", os.environ.get("WHATSAPP_SABLON") or "sulama_uyarisi", deneme=deneme)
    site = os.environ.get("SITE_URL") or "https://suaybsavcu.github.io/tarim-radar/app.html"
    oturum = requests.Session()
    gonderilen = hata = 0

    for profil in db.bildirim_isteyenler():
        telefon = telefon_duzelt(profil["telefon"])
        if not telefon:
            continue
        for satir in db.parseller(profil["user_id"]):
            try:
                p = fao56.Parsel.satirdan(satir)
                o = parsel_onerisi(p, oturum)
            except (KeyError, TypeError, ValueError) as e:  # bozuk kayıt diğer çiftçilerin uyarısını engellemesin
                print(f"Parsel {satir.get('id')}: kayıt okunamadı ({type(e).__name__})")
                hata += 1
                continue
            except requests.RequestException as e:
                # İstisna metni istek adresini, yani tarlanın koordinatını içerir; loglar herkese açık.
                print(f"Parsel {p.id}: hava verisi alınamadı ({type(e).__name__})")
                hata += 1
                continue
            if o.durum != "bad" or not o.sulama_tarihi:
                continue
            t = o.sulama_tarihi.isoformat()
            if db.gonderildi_mi(profil["user_id"], p.id, t):
                continue
            try:
                wa.gonder(telefon, [p.ad, tarih_metni(o.sulama_tarihi), f"{o.brut_mm:.0f}", f"{o.brut_mm * p.alan:,.0f}".replace(",", "."), site])
                if not deneme:
                    db.bildirim_kaydet(profil["user_id"], p.id, t)
                gonderilen += 1
            except RuntimeError as e:
                print(f"Parsel {p.id}: {e}")
                hata += 1
            except requests.RequestException as e:
                print(f"Parsel {p.id}: mesaj gönderilemedi ya da kaydedilemedi ({type(e).__name__})")
                hata += 1

    print(f"Gönderilen: {gonderilen} · hata: {hata}")
    return 1 if hata and not gonderilen else 0


if __name__ == "__main__":
    sys.exit(calistir())
