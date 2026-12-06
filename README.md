# Tarım Radar: Buğday Verim Tahmini

Uydu ve hava verisiyle parsel bazlı sulama ve verim önerisi sunacak sistemin
**model prototipi**. Bu aşamada buğday verimi, açık FAO verisiyle tahmin edildi
ve SVR, Linear Regression, Random Forest ile basit yöntemler karşılaştırıldı.

**Hazırlayan:** Şuayb Savcu
**Ortam:** Google Colab, Python, scikit-learn

📄 **Tam rapor (PDF):** [Tarim_Radar_Rapor.pdf](Tarim_Radar_Rapor.pdf)
📓 **Notebook:** [notebooks/bugday_verim_tahmini.ipynb](notebooks/bugday_verim_tahmini.ipynb)

## Canlı

- **Tanıtım sitesi:** https://suaybsavcu.github.io/tarim-radar/
- **Uygulama:** https://suaybsavcu.github.io/tarim-radar/app.html

**Uygulamanın yaptıkları:** tarla sınırı çizimi (alan otomatik), SoilGrids'ten toprak dokusu,
Sentinel-2 NDVI haritası ve 13 aylık zaman serisi, ekimden bugüne günlük su dengesiyle sulama tarihi,
son 5 sezonun gerçek havasıyla sezon beklentisi, PDF parsel raporu, isteğe bağlı hesap (Supabase) ve WhatsApp uyarısı.

## Repo Yapısı

```
tarim-radar/
├── tarim_radar/                 # Python paketi
│   ├── fao56.py                 # FAO-56 su dengesi + sulama önerisi (web ile birebir aynı)
│   ├── openmeteo.py             # hava tahmini ve arşiv istemcisi
│   ├── veritabani.py            # Supabase REST istemcisi (sunucu tarafı)
│   ├── whatsapp.py              # WhatsApp Cloud API şablon mesajı
│   ├── bildirim.py              # günlük WhatsApp sulama uyarısı
│   └── verim_modeli.py          # SVR / Random Forest verim deneyi
├── tests/                       # pytest
├── docs/                        # GitHub Pages: index.html, app.html, kvkk.html, config.js
├── supabase/kurulum.sql         # tablolar + satır güvenliği
├── notebooks/                   # keşifçi analiz (EDA)
└── .github/workflows/           # testler + günlük bildirim
```

```bash
pip install -e ".[dev,model]"
pytest                                   # testler
python -m tarim_radar.verim_modeli yield_df.csv
DENEME=1 python -m tarim_radar.bildirim  # mesaj göndermeden dener
```

## Hesap sistemi (Supabase, ücretsiz)

1. supabase.com → New project.
2. **SQL Editor**'da `supabase/kurulum.sql` dosyasını çalıştır.
3. **Authentication → URL Configuration**: Site URL ve Redirect URL olarak uygulama adresini ekle.
4. **Project Settings → API**: Project URL ve `anon public` anahtarını `docs/config.js` dosyasına yaz.

## WhatsApp bildirimi

1. developers.facebook.com → uygulama oluştur → WhatsApp ürününü ekle; telefon numarası kimliği ve kalıcı erişim belirteci al.
2. WhatsApp Manager'da `sulama_uyarisi` şablonunu (Utility, Türkçe, 5 değişken) oluştur ve onaylat; metni `tarim_radar/whatsapp.py` içinde.
3. GitHub → Settings → Secrets: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`.
4. Actions → "Günlük sulama bildirimi" → Run workflow (deneme = 1) ile kontrol et.

## Veri kaynakları

Copernicus Sentinel-2 L2A (Earth Search / AWS), Open-Meteo, ISRIC SoilGrids 2.0, Esri World Imagery, EOX Sentinel-2 cloudless.

---

## 1. Veri Seti

- **Kaynak:** Kaggle "Crop Yield Prediction Dataset" (FAO verisi), 1990-2013
- **Filtre:** Sadece buğday (Wheat)
- **Ham boyut:** 3857 satır, 7 sütun, 82 ülke, eksik veri yok
- **Hedef değişken:** `hg/ha_yield` (kg/ha'ya çevrildi)
- **Özellikler:** Yıl, ortalama yağış (mm), pestisit (ton), ortalama sıcaklık (°C), ülke

## 2. Ön İşleme

- 318 birebir tekrar eden satır silindi (3857 → 3539)
- Aynı ülke-yıl için birden fazla sıcaklık değeri bulundu (birleştirme hatası).
  Örnek: Türkiye 1990 için verim ve yağış aynı, sıcaklık 5 farklı değer.
  Ülke-yıl başına tek satıra indirildi, sıcaklığın ortalaması alındı.
- **Sonuç:** 1810 satır, ülke-yıl tekrarı 0 (Türkiye: 23 yıl)
- Verim birimi hg/ha → kg/ha
- **Eğitim/test ayrımı yıla göre:** eğitim 1990-2008, test 2009-2013.
  Model test yıllarını hiç görmeden tahmin eder (veri sızıntısı yok).
- Sayısal sütunlara `StandardScaler` (SVR için zorunlu), ülkeye One-Hot kodlama

> Bu temizlik yapılmasaydı aynı verim değeri hem eğitim hem test setine düşecek,
> sonuçlar olduğundan yüksek görünecekti.

## 3. Keşifçi Veri Analizi (EDA)

### Verim dağılımı
![Verim dağılımı](images/dagilim.png)

Dağılım sağa çarpık. Medyan ~2400 kg/ha, çoğu değer 1600-4100 arası.
~8000 kg/ha üstü değerler aykırı görünüyor ama hata değil, yüksek verimli
ülkeler. Silinmedi.

### Korelasyon
![Korelasyon matrisi](images/korelasyon.png)

Verimle en güçlü ilişki sıcaklıkta (r = -0.43). Yıl (0.11), yağış (-0.05) ve
pestisit (0.05) doğrusal olarak zayıf. Sıcaklık etkisi büyük ölçüde ülkeler
arası iklim farkını yansıtıyor, nedensellik göstermez.

### Hava ve verim ilişkisi
![Verim ve hava değişkenleri](images/hava_verim.png)

En yüksek verimler ~7-11 °C bandında, 15 °C üstünde belirgin düşüş var
(doğrusal değil, kambur ilişki). Yağış grafiğindeki dikey şeritler, yağışın
ülke içinde yıldan yıla değişmediğini gösteriyor (veri sınırlılığı).
Çok yüksek pestisit değerleri verimi artırmıyor, ülke büyüklüğünü yansıtıyor.

### Zaman trendi
![Yıllara göre verim](images/trend.png)

Dünya ortalaması ~2900'den ~3550 kg/ha'ya yükseldi. Türkiye ~2125'ten
~2850 kg/ha'ya çıktı, ama tüm dönemde dünya ortalamasının ~700-800 kg/ha
altında ve daha dalgalı (1994 ve 1999 düşüşleri).

## 4. Model Eğitimi ve Uygunluk

**Metrikler:**
- **MAE:** Tahmin ortalama kaç kg/ha saptı (küçük = iyi)
- **RMSE:** Büyük hataları daha çok cezalandıran hata (küçük = iyi)
- **R²:** Verimdeki farkların ne kadarı açıklanıyor (1'e yakın = iyi)

### Sonuçlar (test: 2009-2013)

| Model | MAE (kg/ha) | RMSE (kg/ha) | R² |
|-------|-------------|--------------|----|
| Baseline (dünya ortalaması) | 1589 | 2141 | -0.042 |
| Basit: ülkenin eğitim ortalaması | 570 | - | 0.872 |
| Basit: ülkenin son bilinen yılı (2008) | 448 | - | 0.895 |
| Linear Regression | 477 | 644 | 0.906 |
| SVR (varsayılan, C=10) | 465 | 610 | 0.915 |
| **SVR (GridSearch: C=100, ε=0.05, γ=0.05)** | **447** | - | **0.924** |
| **Random Forest** | **429** | **582** | **0.923** |

SVR ayarı `GridSearchCV` ile yapıldı; çapraz doğrulama yıllara göre gruplandı
(`GroupKFold`), aynı yıl hem eğitim hem doğrulamaya düşmedi.

### Gerçek ve tahmin
![Gerçek ve tahmin](images/gercek_tahmin.png)

Kırmızı çizgi mükemmel tahmin. İki modelde de noktalar çizgiye yakın.
SVR 8000+ kg/ha verimleri olduğundan düşük tahmin ediyor. Random Forest
daha dağınık, 6000-8000 arasında bazı tahminleri fazla yüksek.

### Ülke bilgisi olmadan (ablation)

| Model | MAE (kg/ha) | R² |
|-------|-------------|----|
| Linear Regression | 1454 | 0.187 |
| SVR | 1101 | 0.410 |
| Random Forest | 476 | 0.905 |

Ülke sütunu çıkınca Linear ve SVR belirgin düştü. Random Forest düşmedi, çünkü
yağış ve sıcaklık ülkeye özgü sabit değerler; model ülkeyi bu sütunlardan
tanıyor.

## 5. Sonuç ve Yorum

- Tüm modeller dünya ortalaması baseline'ını açık farkla geçti.
- Random Forest ve ayarlı SVR pratikte eşit (fark ~20 kg/ha). Random Forest
  ayarlanmadı, karşılaştırma tam adil değil.
- **Asıl bulgu:** "Ülkenin 2008 verimini tekrar et" kuralı (MAE 448) ayarlı
  SVR ile aynı seviyede. Yüksek R² büyük ölçüde ülke bilgisinden geliyor;
  hava değişkenlerinin verimi açıkladığını göstermiyor.
- Bu veri, parsel düzeyinde karar vermek için yeterli değil.

## 6. Sınırlılıklar ve Sonraki Adımlar

**Sınırlılıklar:** Veri ülke-yıl düzeyinde. Yağış ülke içinde yıllara göre
değişmiyor. Pestisit ülke toplamı. Parsel ve uydu verisi yok.

**Sonraki adımlar:**
1. TÜİK il/ilçe bazlı buğday verimi ile hedef değişkeni yerelleştirmek
2. Open-Meteo geçmiş verisiyle gerçek yıllık/sezonluk yağış, sıcaklık, ET₀
3. Sentinel-2 NDVI ile bitki gelişimi özellikleri
4. Random Forest ve SVR'ı aynı ayar bütçesiyle yeniden karşılaştırmak
5. Sulama önerisi için FAO-56 su dengesi + harita tabanlı web panel
