# Tarım Radar veri seti

Bu klasör projede kullanılan ham veri dosyalarını içerir.

| Dosya | Kaynak | Satır | Ne için |
|---|---|---|---|
| `archive_a/yield_df.csv` | Kaggle (FAO + iklim) | 28.242 | **Verim modelinin ana veri seti** (SVR, Random Forest) |
| `archive_a/yield.csv` | FAOSTAT | 56.717 | Ham ürün verimi |
| `archive_a/pesticides.csv` | FAOSTAT | 4.349 | Ham pestisit kullanımı |
| `archive_a/rainfall.csv` | Kaggle | 6.727 | Ham yıllık ortalama yağış |
| `archive_a/temp.csv` | Kaggle | 71.311 | Ham yıllık ortalama sıcaklık |
| `open-meteo-52.55N13.41E38m.csv` | Open-Meteo | 360 | Saatlik sıcaklık örneği ⚠️ (aşağıya bak) |
| `sentinel-2-c1-l2a.json` | Earth Search (AWS) | – | Sentinel-2 uydu koleksiyonunun tanım dosyası |

---

## 1. Verim verisi: `archive_a/`

**Kaynak:** Kaggle, *Crop Yield Prediction Dataset* (patelris):
https://www.kaggle.com/datasets/patelris/crop-yield-prediction-dataset
Verim ve pestisit verileri FAOSTAT'tan gelir: https://www.fao.org/faostat/en/#data/QCL

Kaggle'daki diğer 4 dosya, `yield_df.csv` oluşturulurken birleştirilen ham tablolardır.
Modelde sadece `yield_df.csv` dosyasının **buğday (Wheat)** satırları kullanılır (3.857 satır).

### `yield_df.csv`: birleştirilmiş veri (modelin girdisi)
1990–2013 · 101 ülke · 10 ürün · eksik değer yok

| Sütun | Birim | Açıklama |
|---|---|---|
| (ilk sütun, adsız) | – | Satır numarası; modelde atılır |
| Area | – | Ülke |
| Item | – | Ürün: Wheat, Maize, Potatoes, Rice paddy, Soybeans, Sorghum, Cassava, Sweet potatoes, Yams, Plantains and others |
| Year | yıl | 1990–2013 |
| hg/ha_yield | hg/ha | **Hedef değişken:** hektar başına verim (÷10 = kg/ha) |
| average_rain_fall_mm_per_year | mm | Ülkenin uzun yıllar yağış ortalaması (ülke içinde yıldan yıla değişmez) |
| pesticides_tonnes | ton | Ülkenin toplam pestisit kullanımı (etken madde) |
| avg_temp | °C | Yıllık ortalama sıcaklık |

**Bilinen sorun:** Aynı ülke-yıl, farklı sıcaklık değerleriyle birden çok satırda tekrar ediyor
(ör. Türkiye 1990 için 5 satır). Model öncesi ülke-yıl başına tek satıra indirilir
(`tarim_radar/verim_modeli.py` → `temizle()`): buğdayda 3.857 → 1.810 satır.

### `yield.csv`: FAOSTAT ürün verimi
1961–2016 · 212 ülke · 10 ürün

| Sütun | Açıklama |
|---|---|
| Domain Code, Domain | FAOSTAT veri alanı (QC, Crops) |
| Area Code, Area | Ülke kodu ve adı |
| Element Code, Element | Ölçülen büyüklük (her satırda *Yield*) |
| Item Code, Item | Ürün kodu ve adı |
| Year Code, Year | Yıl |
| Unit | Birim (hg/ha) |
| Value | Verim değeri |

### `pesticides.csv`: FAOSTAT pestisit kullanımı
1990–2016 · 168 ülke

| Sütun | Açıklama |
|---|---|
| Domain, Element, Item | *Pesticides Use*, *Use*, *Pesticides (total)* (sabit) |
| Area, Year | Ülke, yıl |
| Unit | tonnes of active ingredients (etken madde, ton) |
| Value | Toplam kullanım |

### `rainfall.csv`: yıllık ortalama yağış
1985–2017 · 217 ülke

| Sütun | Birim | Açıklama |
|---|---|---|
| Area | – | Ülke (başlıkta baştaki boşluğa dikkat: `" Area"`) |
| Year | yıl | |
| average_rain_fall_mm_per_year | mm | 774 boş değer var; sütun metin olarak okunur, `pd.to_numeric(..., errors="coerce")` ile sayıya çevrilmeli |

### `temp.csv`: yıllık ortalama sıcaklık
1743–2013 · 137 ülke · 2.547 boş değer

| Sütun | Birim | Açıklama |
|---|---|---|
| year | yıl | |
| country | – | Ülke |
| avg_temp | °C | Yıllık ortalama sıcaklık (bir ülke için birden çok istasyon satırı olabilir) |

---

## 2. Hava verisi: `open-meteo-52.55N13.41E38m.csv`

**Kaynak:** Open-Meteo, https://open-meteo.com
21 Kasım – 5 Aralık 2026 · saatlik · 360 satır

| Satır / sütun | Açıklama |
|---|---|
| 1–2. satır | Konum bilgisi: latitude, longitude, elevation, utc_offset_seconds, timezone |
| time | Saat (GMT) |
| temperature_2m (°C) | 2 m yükseklikte hava sıcaklığı |

> ⚠️ **Bu dosyanın koordinatları (52.55° K, 13.41° D) Berlin'e ait**, Diyarbakır'a değil.
> Open-Meteo sayfasının varsayılan konumuyla indirilmiş. Diyarbakır (Bismil) için günlük veri bu
> bağlantıdan CSV olarak indirilip bu dosyanın yerine konmalı:
>
> https://archive-api.open-meteo.com/v1/archive?latitude=37.85&longitude=40.66&start_date=2021-11-01&end_date=2026-06-29&daily=et0_fao_evapotranspiration,precipitation_sum,temperature_2m_max,temperature_2m_min&timezone=Europe/Istanbul&format=csv

Uygulamada ve `tarim_radar/openmeteo.py` içinde hava verisi Open-Meteo'dan **günlük** olarak çekilir:
referans buharlaşma (ET₀), yağış, en yüksek/en düşük sıcaklık, rüzgâr.

---

## 3. Uydu verisi: `sentinel-2-c1-l2a.json`

**Kaynak:** Earth Search (Element 84 / AWS),
https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a

Bu dosya görüntünün kendisi değil, **Sentinel-2 Collection 1 Level-2A** koleksiyonunun STAC tanımıdır:
hangi bantların bulunduğu, çözünürlükleri, kapsadığı tarih aralığı (27 Haziran 2015'ten bugüne) ve
sağlayıcılar. Uygulama bu koleksiyondan tarlanın üzerinden geçen görüntüleri arar ve
kırmızı (B04), yakın kızılötesi (B08) ve sahne sınıflandırması (SCL) bantlarından **NDVI** hesaplar:

```
NDVI = (NIR − Kırmızı) / (NIR + Kırmızı)
```

---

## Betikle üretilen Diyarbakır veri seti (isteğe bağlı)

`tarim_radar/veri_seti.py`, Diyarbakır'ın 17 ilçesi için Open-Meteo ve SoilGrids'ten veri çekip
şu dosyaları da üretebilir. GitHub → **Actions → CSV veri setini güncelle → Run workflow**:

| Dosya | Satır birimi | İçerik |
|---|---|---|
| `ilceler.csv` | ilçe | Koordinat, toprak dokusu (kum/mil/kil %), toprak sınıfı |
| `gunluk_su_dengesi.csv` | ilçe × sezon × gün | Hava, bitki katsayısı, su tüketimi, su açığı, sulama (FAO-56) |
| `sezon_ozeti.csv` | ilçe × sezon | Sezonluk yağış, tüketim, sulama sayısı ve miktarı |

Varsayımlar: kışlık buğday, ekim 1 Kasım, sezon 240 gün, kök derinliği 1 m, yağmurlama sulama (%75 randıman),
yağışın %80'i etkili.

## Lisanslar

- Kaggle *Crop Yield Prediction Dataset*: lisansı sayfada açıkça belirtilmemiş; verim ve pestisit verileri FAOSTAT kaynaklıdır. Ticari kullanımdan önce kontrol edilmeli.
- Open-Meteo: CC BY 4.0
- Copernicus Sentinel-2: Copernicus açık veri lisansı (koleksiyon dosyasında *proprietary* olarak işaretli)
- ISRIC SoilGrids 2.0: CC BY 4.0
