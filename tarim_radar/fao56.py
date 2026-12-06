"""FAO-56 tabanlı buğday sulama modeli.

Web uygulamasındaki (docs/app.html) hesapların Python karşılığıdır; iki taraf aynı
sonucu vermelidir (tests/test_fao56.py).

Model:
    ETc = ET0 x Kc                      bitki su tüketimi
    etkili yağış = 0.8 x yağış
    günlük kök bölgesi su dengesi: açık = açık + ETc - etkili yağış  (0 ile TAW arası)
    açık > RAW (= p x TAW) olduğunda sulama yapılır ve açık kapatılır.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

# 1 m toprağın tuttuğu kullanılabilir su (mm)
TOPRAK = {
    "kumlu": ("Kumlu", 70),
    "tinli": ("Tınlı", 140),
    "killi_tinli": ("Killi-tınlı", 160),
    "killi": ("Killi", 180),
}
# Sulama randımanı: suyun bitkiye ulaşan oranı
YONTEM = {
    "damla": ("Damla", 0.90),
    "yagmurlama": ("Yağmurlama", 0.75),
    "salma": ("Salma (karık)", 0.55),
}
KOK_DERINLIK = 1.0
P_ORAN = 0.55
ETKILI_YAGIS = 0.8
ILK_ACIK = 0.5  # ekimde kök bölgesi yarı dolu kabul edilir
SEZON_GUN = 240


@dataclass(frozen=True)
class Donem:
    ad: str
    kc: float


def gelisim(ekim: date, gun: date) -> Donem:
    """Kışlık buğdayın ekimden sonraki güne göre gelişim dönemi ve bitki katsayısı."""
    g = (gun - ekim).days
    if g < 0 or g > SEZON_GUN:
        return Donem("Ekim öncesi / hasat sonrası", 0.0)
    if g < 30:
        return Donem("Çimlenme · çıkış", 0.4)
    if g < 120:
        return Donem("Kardeşlenme (kış)", 0.4)
    if g < 180:
        return Donem("Sapa kalkma", 0.4 + 0.75 * (g - 120) / 60)
    if g < 220:
        return Donem("Başaklanma · dane dolumu", 1.15)
    return Donem("Olgunlaşma", 1.15 - 0.85 * (g - 220) / 20)


def ekim_tarihi(ekim: str, referans: date | None = None) -> date:
    """"AA-GG" biçimindeki ekim gününü içinde bulunulan sezonun tarihine çevirir.

    Sezon Ağustos'ta başlar: Ocak-Temmuz arasındaki bir referans için ekim bir önceki yıldadır.
    """
    referans = referans or date.today()
    ay, gun = (int(x) for x in ekim.split("-"))
    yil = referans.year if referans.month >= 8 else referans.year - 1
    return date(yil, ay, gun)


@dataclass
class Parsel:
    id: str
    ad: str
    lat: float
    lon: float
    alan: float  # dekar
    toprak: str = "killi_tinli"
    yontem: str = "yagmurlama"
    ekim: str = "11-01"

    @property
    def taw(self) -> float:
        return TOPRAK[self.toprak][1] * KOK_DERINLIK

    @property
    def raw(self) -> float:
        return P_ORAN * self.taw

    @property
    def randiman(self) -> float:
        return YONTEM[self.yontem][1]

    @classmethod
    def satirdan(cls, r: dict) -> "Parsel":
        return cls(id=r["id"], ad=r["ad"], lat=r["lat"], lon=r["lon"], alan=r["alan"],
                   toprak=r.get("toprak") or "killi_tinli", yontem=r.get("yontem") or "yagmurlama",
                   ekim=r.get("ekim") or "11-01")


@dataclass
class Gun:
    tarih: date
    et0: float | None
    yagis: float | None
    sula: bool = True  # False: o gün sulama kararı verilmez (tahmin günleri)


@dataclass
class GunSonucu:
    tarih: date
    etc: float
    yagis: float
    acik: float
    net: float


@dataclass
class Sulama:
    tarih: date
    net: float
    brut: float


@dataclass
class ModelSonucu:
    taw: float
    raw: float
    seri: list[GunSonucu] = field(default_factory=list)
    sulamalar: list[Sulama] = field(default_factory=list)


def kova_modeli(p: Parsel, ekim: date, gunler: list[Gun]) -> ModelSonucu:
    """Günlük kök bölgesi su dengesi (FAO-56 tek katsayılı yaklaşım)."""
    acik = ILK_ACIK * p.taw
    s = ModelSonucu(taw=p.taw, raw=p.raw)
    for g in gunler:
        kc = gelisim(ekim, g.tarih).kc
        etc = (g.et0 or 0.0) * kc
        yagis = (g.yagis or 0.0) * ETKILI_YAGIS
        acik = min(p.taw, max(0.0, acik + etc - yagis))
        net = 0.0
        if kc > 0 and acik > p.raw and g.sula:
            net, acik = acik, 0.0
            s.sulamalar.append(Sulama(g.tarih, net, net / p.randiman))
        s.seri.append(GunSonucu(g.tarih, etc, yagis, acik, net))
    return s


@dataclass
class HaftalikOneri:
    donem: Donem
    acik: float
    taw: float
    raw: float
    sulama_tarihi: date | None
    gun_sonra: int | None
    brut_mm: float
    durum: str  # yok | ok | warn | bad

    @property
    def kalan(self) -> float:
        return self.taw - self.acik


def haftalik_oneri(p: Parsel, gunler: list[Gun], bugun: date | None = None) -> HaftalikOneri:
    """Ekimden bugüne gerçekleşen + önümüzdeki günlerin tahmini ile 7 günlük sulama önerisi.

    `gunler`: ekimden itibaren sıralı günler; bugünden sonrakiler tahmin olmalı (sula=False).
    """
    bugun = bugun or date.today()
    ekim = ekim_tarihi(p.ekim, bugun)
    donem = gelisim(ekim, bugun)
    m = kova_modeli(p, ekim, [g for g in gunler if g.tarih >= ekim])
    idx = next((i for i, x in enumerate(m.seri) if x.tarih == bugun), None)
    acik = m.seri[idx].acik if idx is not None else (m.seri[-1].acik if m.seri else 0.0)
    hedef = next((x for x in m.seri[idx: idx + 7] if x.acik > m.raw), None) if idx is not None else None
    gun_sonra = (hedef.tarih - bugun).days if hedef else None
    if donem.kc == 0:
        durum = "yok"
    elif hedef is None:
        durum = "warn" if acik > 0.7 * m.raw else "ok"
    else:
        durum = "bad" if gun_sonra <= 2 else "warn"
    return HaftalikOneri(donem, acik, m.taw, m.raw, hedef.tarih if hedef else None, gun_sonra,
                         hedef.acik / p.randiman if hedef else 0.0, durum)


def tarih(s: str) -> date:
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


def gunleri_birlestir(arsiv: dict | None, tahmin: dict) -> list[Gun]:
    """Open-Meteo arşiv + tahmin yanıtlarını tek gün listesine çevirir (tahmin önceliklidir)."""
    gunler: dict[date, Gun] = {}
    if arsiv:
        d = arsiv["daily"]
        for t, e, y in zip(d["time"], d["et0_fao_evapotranspiration"], d["precipitation_sum"]):
            gunler[tarih(t)] = Gun(tarih(t), e, y)
    d = tahmin["daily"]
    for t, e, y in zip(d["time"], d["et0_fao_evapotranspiration"], d["precipitation_sum"]):
        gunler[tarih(t)] = Gun(tarih(t), e, y, sula=False)
    return [gunler[k] for k in sorted(gunler)]


def gun_araligi(bas: date, son: date):
    g = bas
    while g <= son:
        yield g
        g += timedelta(days=1)
