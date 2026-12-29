# GüneşTahmin

Şehir ve panel gücüne göre güneş panelinin önümüzdeki 7 günde ne kadar elektrik üreteceğini tahmin eden web uygulaması.

Sosyal Sorumluluk dersi projesi: Metin Serinkaya, Mustafa İnce, Mustafa Gürhan

## Çalıştırma

Python 3.11 veya üstü gerekir.

```
pip install -r requirements.txt
python app.py
```

Sonra tarayıcıda http://127.0.0.1:5000 adresini açın. Hava durumu için internet bağlantısı gerekir.

"Model açılamadı" yazısı çıkarsa önce `python model_egit.py` çalıştırın. Model yaklaşık 15 saniyede yeniden eğitilir.

## Dosyalar

| Dosya | Görevi |
| --- | --- |
| `veri_hazirla.py` | Kaggle verisini temizler, `veri/saatlik.csv` dosyasını oluşturur |
| `model_egit.py` | Random Forest, XGBoost ve doğrusal regresyonu eğitir, karşılaştırır |
| `lstm_egit.py` | Karşılaştırma için LSTM eğitir (`pip install tensorflow` gerekir) |
| `hava_hatasi.py` | Open-Meteo tahminlerinin geçmişte ne kadar yanıldığını hesaplar |
| `dogrulama.py` | Modeli Manisa'daki gerçek bir çatı santraliyle karşılaştırır |
| `tahmin.py` | Hava tahminini alır, modeli çalıştırır, günlük sonuçları hazırlar |
| `app.py` | Flask sunucusu |
| `templates/`, `static/` | Web sayfaları, stil ve grafikler |

`veri_hazirla.py` dosyasını yeniden çalıştırmak için Kaggle'daki 4 CSV dosyasını `veri/ham/` klasörüne koyun:
https://www.kaggle.com/anikannal/solar-power-generation-data

## Kaynaklar

- Eğitim verisi: Ani Kannal, Solar Power Generation Data, Kaggle
- Hava durumu: [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0)
- Santral ölçümleri: Ates ve Singh (2021), Journal of King Saud University - Science, 33, 101361
- Şehir koordinatları: [GeoNames](https://www.geonames.org/) (CC BY 4.0)
- Yazı tipi: Barlow (SIL Open Font License), grafikler: Chart.js (MIT)
