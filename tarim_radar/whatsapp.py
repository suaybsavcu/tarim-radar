"""WhatsApp Cloud API (Meta) ile şablon mesaj gönderimi.

İşletme tarafından başlatılan mesajlar yalnızca Meta'nın onayladığı şablonlarla gönderilebilir.
Beklenen şablon (Meta WhatsApp Manager → Message templates, kategori: Utility, dil: Turkish):

    Ad: sulama_uyarisi
    Gövde:
      Merhaba, {{1}} tarlanız için sulama zamanı yaklaşıyor.
      Tarih: {{2}}
      Önerilen miktar: {{3}} mm (yaklaşık {{4}} m³)
      Ayrıntılar: {{5}}
"""
from __future__ import annotations

import os
import re

import requests

API_SURUM = os.environ.get("WHATSAPP_API_SURUM", "v23.0")


def telefon_duzelt(telefon: str) -> str | None:
    """Türkiye numaralarını uluslararası biçime çevirir: 0532 123 45 67 → 905321234567."""
    rakam = re.sub(r"\D", "", telefon or "")
    if rakam.startswith("00"):
        rakam = rakam[2:]
    if rakam.startswith("0") and len(rakam) == 11:
        rakam = "90" + rakam[1:]
    if len(rakam) == 10 and rakam.startswith("5"):
        rakam = "90" + rakam
    return rakam if 11 <= len(rakam) <= 15 else None


def telefon_maskele(telefon: str) -> str:
    """Loglar için: 905321234567 → 90******4567. Repo herkese açık, Actions logları da öyle."""
    return telefon[:2] + "*" * max(0, len(telefon) - 6) + telefon[-4:]


def hata_ozeti(r: requests.Response) -> str:
    """Meta'nın hata kodu ve türü. Mesaj metni alıcının numarasını içerebildiği için alınmaz."""
    try:
        h = r.json()["error"]
        return f"kod {h.get('code')}, tür {h.get('type')}"
    except (ValueError, KeyError, TypeError, AttributeError):
        return "ayrıntı yok"


class WhatsApp:
    def __init__(self, token: str, telefon_no_id: str, sablon: str = "sulama_uyarisi", dil: str = "tr", deneme: bool = False):
        self.url = f"https://graph.facebook.com/{API_SURUM}/{telefon_no_id}/messages"
        self.token, self.sablon, self.dil, self.deneme = token, sablon, dil, deneme

    def gonder(self, telefon: str, parametreler: list[str]) -> dict:
        govde = {
            "messaging_product": "whatsapp",
            "to": telefon,
            "type": "template",
            "template": {
                "name": self.sablon,
                "language": {"code": self.dil},
                "components": [{"type": "body", "parameters": [{"type": "text", "text": p} for p in parametreler]}],
            },
        }
        if self.deneme:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                print(f"[deneme] {telefon_maskele(telefon)} ← {len(parametreler)} parametre")
            else:
                print(f"[deneme] {telefon} ← {parametreler}")
            return {"deneme": True}
        r = requests.post(self.url, json=govde, headers={"Authorization": f"Bearer {self.token}"}, timeout=30)
        if r.status_code >= 400:
            raise RuntimeError(f"WhatsApp hata {r.status_code}: {hata_ozeti(r)}")
        return r.json()
