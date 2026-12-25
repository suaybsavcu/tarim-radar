from datetime import date, timedelta

from tarim_radar import bildirim, fao56


class SahteDB:
    def __init__(self, *_):
        self.kayit = []

    def bildirim_isteyenler(self):
        return [{"user_id": "u1", "telefon": "0532 123 45 67"}, {"user_id": "u2", "telefon": "hatalı"}]

    def parseller(self, uid):
        return [{"id": "p1", "ad": "Tarla 1", "lat": 37.8, "lon": 40.6, "alan": 20, "toprak": "tinli", "yontem": "damla", "ekim": "11-01"}]

    def gonderildi_mi(self, *a):
        return False

    def bildirim_kaydet(self, *a):
        self.kayit.append(a)


def test_sulama_gereken_parsel_icin_mesaj_gider(monkeypatch, capsys):
    db = SahteDB()
    monkeypatch.setattr(bildirim, "Veritabani", lambda *a: db)
    yarin = date.today() + timedelta(days=1)
    monkeypatch.setattr(bildirim, "parsel_onerisi", lambda p, o: fao56.HaftalikOneri(
        fao56.Donem("Başaklanma", 1.15), 70, 140, 77, yarin, 1, 85.0, "bad"))
    for k, v in {"SUPABASE_URL": "x", "SUPABASE_SERVICE_ROLE_KEY": "y", "DENEME": "1"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)  # Actions'ta çıktı maskelenir
    assert bildirim.calistir() == 0
    cikti = capsys.readouterr().out
    assert "905321234567" in cikti and "Tarla 1" in cikti and "1.700" in cikti
    assert "Gönderilen: 1" in cikti
    assert db.kayit == []  # deneme modunda kayıt yapılmaz


def test_ayar_yoksa_sessizce_atlar(monkeypatch, capsys):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    assert bildirim.calistir() == 0
    assert "atlanıyor" in capsys.readouterr().out
