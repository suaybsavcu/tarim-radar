"""Supabase REST istemcisi (sunucu tarafı, service_role anahtarıyla).

service_role anahtarı satır güvenliğini (RLS) atlar: yalnızca GitHub Actions gizli
değişkeninde tutulur, asla tarayıcıya ya da repoya konmaz.
"""
from __future__ import annotations

import requests


class Veritabani:
    def __init__(self, url: str, servis_anahtari: str):
        self.url = url.rstrip("/") + "/rest/v1"
        self.s = requests.Session()
        self.s.headers.update({"apikey": servis_anahtari, "Authorization": f"Bearer {servis_anahtari}"})

    def _getir(self, tablo: str, **filtre) -> list[dict]:
        r = self.s.get(f"{self.url}/{tablo}", params={"select": "*", **filtre}, timeout=30)
        r.raise_for_status()
        return r.json()

    def bildirim_isteyenler(self) -> list[dict]:
        """WhatsApp uyarısına açık rıza veren ve telefonu kayıtlı kullanıcılar."""
        return self._getir("profiller", whatsapp_onay="eq.true", telefon="not.is.null")

    def parseller(self, kullanici_id: str) -> list[dict]:
        return self._getir("parseller", user_id=f"eq.{kullanici_id}")

    def bildirim_kaydet(self, kullanici_id: str, parsel_id: str, tarih: str) -> None:
        """Aynı sulama için ikinci kez mesaj atılmasın diye gönderimi kaydeder."""
        r = self.s.post(f"{self.url}/bildirimler", json={"user_id": kullanici_id, "parsel_id": parsel_id, "sulama_tarihi": tarih},
                        headers={"Prefer": "resolution=ignore-duplicates"}, timeout=30)
        r.raise_for_status()

    def gonderildi_mi(self, kullanici_id: str, parsel_id: str, tarih: str) -> bool:
        return bool(self._getir("bildirimler", user_id=f"eq.{kullanici_id}", parsel_id=f"eq.{parsel_id}", sulama_tarihi=f"eq.{tarih}"))
