"""
Open-Meteo'nun ışınım tahmini kaç gün önceden ne kadar yanılıyor?

Son bir yılda 8 şehir için önceden yapılmış tahminleri uydu ölçümleriyle karşılaştırır.
Hata = günlük toplam ışınımdaki farkların toplamı / ölçülen toplam ışınım (%)
Çıktı: veri/hava_hatasi.json
"""
import json
import os

import pandas as pd
import requests

TAHMIN_API = os.environ.get("ONCEKI_TAHMIN_URL", "https://previous-runs-api.open-meteo.com/v1/forecast")
UYDU_API = os.environ.get("UYDU_URL", "https://satellite-api.open-meteo.com/v1/archive")
BAS, SON = "2025-12-01", "2026-11-30"
SEHIRLER = ["Manisa", "İstanbul", "Ankara", "Antalya", "Trabzon", "Erzurum", "Şanlıurfa", "Konya"]
KIS = (11, 12, 1, 2)
# 0: aynı gün yapılan tahmin, 6: 6 gün önce yapılan tahmin
SUTUNLAR = ["shortwave_radiation"] + [f"shortwave_radiation_previous_day{k}" for k in range(1, 7)]


def indir(adres, **ek):
    cevap = requests.get(adres, timeout=180, params={
        "start_date": BAS, "end_date": SON, "timezone": "Europe/Istanbul", **ek})
    cevap.raise_for_status()
    tablo = pd.DataFrame(cevap.json()["hourly"])
    return tablo.assign(time=pd.to_datetime(tablo["time"])).set_index("time").astype(float)


def gunluk_toplam(tablo):
    """kWh/m2. Uyduda gece saatleri bazen boş geliyor, onlar 0; gündüzü eksik günler kullanılmıyor."""
    gece = (tablo.index.hour < 5) | (tablo.index.hour > 21)
    dolu = tablo.where(tablo.notna() | ~gece[:, None], 0)
    return dolu.resample("D").sum(min_count=24) / 1000


def sehir_verisi(enlem, boylam):
    yer = {"latitude": enlem, "longitude": boylam}
    tahmin = gunluk_toplam(indir(TAHMIN_API, hourly=",".join(SUTUNLAR), **yer))
    uydu = gunluk_toplam(indir(UYDU_API, hourly="shortwave_radiation",
                               models="satellite_radiation_seamless", **yer))
    return tahmin.assign(olcum=uydu["shortwave_radiation"]).dropna()


def hata(gunler):
    return [round(float((gunler[s] - gunler["olcum"]).abs().sum() / gunler["olcum"].sum() * 100), 1)
            for s in SUTUNLAR]


if __name__ == "__main__":
    konum = json.load(open("veri/sehirler.json", encoding="utf-8"))
    hepsi = []
    for sehir in SEHIRLER:
        hepsi.append(sehir_verisi(*konum[sehir]))
        print(sehir, len(hepsi[-1]), "gün")
    hepsi = pd.concat(hepsi)
    kis = hepsi.index.month.isin(KIS)
    sonuc = {"donem": f"{BAS} / {SON}", "sehirler": SEHIRLER, "gun_sayisi": len(hepsi),
             "yil": hata(hepsi), "kis": hata(hepsi[kis]), "diger": hata(hepsi[~kis])}
    json.dump(sonuc, open("veri/hava_hatasi.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(sonuc, ensure_ascii=False, indent=2))
