# Tarım Radar veri seti

Bu klasördeki CSV dosyaları `tarim_radar/veri_seti.py` tarafından açık kaynaklardan üretilir ve
GitHub Actions (**CSV veri setini güncelle**) ile her yıl hasattan sonra yenilenir.

```bash
python -m tarim_radar.veri_seti                          # hepsini yeniden üret
python -m tarim_radar.veri_seti --sadece iklim --sezon 5
python -m tarim_radar.veri_seti --sadece verim
```

| Dosya | Satır birimi | Ne için |
|---|---|---|
| `ilceler.csv` | ilçe | Diyarbakır'ın 17 ilçesinin koordinatı ve toprak dokusu |
| `ilce_toprak.csv` | ilçe | SoilGrids'ten alınmış ham toprak dokusu (önbellek; toprak yıllar içinde değişmez) |
| `gunluk_su_dengesi.csv` | ilçe × sezon × gün | Günlük hava, bitki tüketimi ve FAO-56 su dengesi simülasyonu |
| `sezon_ozeti.csv` | ilçe × sezon | Sezonluk toplam yağış, tüketim, sulama sayısı ve miktarı |
| `ham/yield_df_bugday.csv` | ülke × yıl (tekrarlı) | Verim modeli için ham FAO buğday verisi |
| `bugday_verim_temiz.csv` | ülke × yıl | Tekrarları giderilmiş, modele giren veri |

## Varsayımlar

- **Ürün:** kışlık buğday, ekim 1 Kasım, sezon 240 gün (hasat ~29 Haziran).
- **Konum:** ilçe merkezinin yaklaşık koordinatı. Hava verisi ~10 km çözünürlüklüdür; tarla ölçeğinde değil, ilçe ölçeğinde yorumlanmalıdır.
- **Toprak:** 0–60 cm, kalınlık ağırlıklı SoilGrids 2.0 dokusu; kök derinliği 1 m.
- **Sulama:** yağmurlama (randıman %75). Ekimde kök bölgesi yarı dolu kabul edilir.
- **Model:** FAO-56 tek katsayılı yöntem; yağışın %80'i etkili; su açığı TAW × 0.55'i geçince açık kapatılacak kadar sulanır.

## Sütunlar

### `ilceler.csv`
| Sütun | Birim | Açıklama |
|---|---|---|
| ilce | – | İlçe adı |
| enlem, boylam | derece (WGS84) | İlçe merkezi (yaklaşık) |
| kum_yuzde, mil_yuzde, kil_yuzde | % | 0–60 cm toprak dokusu |
| toprak_sinifi | – | kumlu · tinli · killi_tinli · killi |
| taw_mm | mm | Kök bölgesinde bitkinin kullanabileceği toplam su |
| toprak_kaynagi | – | SoilGrids 2.0 ya da yanıt alınamadıysa varsayılan |
| toprak_enlem, toprak_boylam | derece | Toprak örneğinin alındığı nokta. İlçe merkezi kentsel alandaysa (SoilGrids kentleri maskeler) en yakın tarım alanı, merkezden ~4 km |

### `gunluk_su_dengesi.csv`
| Sütun | Birim | Açıklama |
|---|---|---|
| ilce, sezon, tarih | – | Örn. `Bismil`, `2024-2025`, `2025-03-14` |
| ekimden_gun | gün | Ekimden bu yana geçen gün |
| donem, kc | –, katsayı | Gelişim dönemi ve bitki katsayısı (0.4 → 1.15 → 0.3) |
| tmax_c, tmin_c | °C | Günlük en yüksek / en düşük sıcaklık |
| et0_mm | mm | Referans buharlaşma (FAO Penman-Monteith) |
| yagis_mm | mm | Günlük yağış |
| etc_mm | mm | Bitki su tüketimi = ET₀ × Kc |
| etkili_yagis_mm | mm | Yağışın %80'i |
| su_acigi_mm | mm | Gün sonunda kök bölgesindeki su açığı |
| net_sulama_mm | mm | O gün bitkiye verilmesi gereken su (0 = sulama yok) |
| brut_sulama_mm | mm | Randıman kaybı dahil verilecek su; 1 mm = dekar başına 1 m³ |

### `sezon_ozeti.csv`
| Sütun | Birim | Açıklama |
|---|---|---|
| ilce, sezon, toprak, taw_mm | – | |
| toplam_et0_mm, toplam_yagis_mm, toplam_etc_mm | mm | Sezon toplamları |
| sulama_sayisi | adet | Sezonda gereken sulama sayısı |
| toplam_brut_sulama_mm | mm | Sezonluk toplam sulama suyu |
| ilk_sulama, son_sulama | tarih | Boşsa sulama gerekmemiş |

### `bugday_verim_temiz.csv`
| Sütun | Birim | Açıklama |
|---|---|---|
| Area, Year | – | Ülke, yıl (1990–2013) |
| hg/ha_yield | hg/ha | FAO verim değeri |
| average_rain_fall_mm_per_year | mm | Ülkenin uzun yıllar yağış ortalaması (yıldan yıla değişmez) |
| pesticides_tonnes | ton | Ülke toplam pestisit kullanımı |
| avg_temp | °C | Yıllık ortalama sıcaklık (ülkedeki istasyonların ortalaması) |
| verim_kg_ha | kg/ha | `hg/ha_yield` ÷ 10 |

## Kaynaklar ve lisanslar

- **Hava:** Open-Meteo Historical Weather API (ERA5 / ERA5-Land tabanlı), CC BY 4.0.
- **Toprak:** ISRIC SoilGrids 2.0, CC BY 4.0.
- **Verim:** Kaggle "Crop Yield Prediction Dataset" (patelris). Verim ve pestisit verileri FAOSTAT kaynaklıdır. Ticari kullanımdan önce lisans koşulları kontrol edilmelidir.
