"""
Open-Meteo'dan 7 günlük hava tahminini alır, eğitilen modelle elektrik üretimine çevirir.
"""
import json
import os
import time
from datetime import date

import joblib
import numpy as np
import pandas as pd
import requests

KLASOR = os.path.dirname(os.path.abspath(__file__))
API = os.environ.get("OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")
ONBELLEK = os.path.join(KLASOR, "veri", "onbellek")
ONBELLEK_SURESI = 60 * 60  # aynı şehir için saatte bir kez istek atılıyor

EGIM, YON = 30, 0  # panel 30 derece eğimli ve güneye bakıyor kabul ediliyor
GECE_SINIRI = 0.01  # kW/m2
SOGUK_KATSAYISI = 0.004
KAYIP = 0.06  # kir, kablo gibi kayıplar; Manisa'daki gerçek santralle karşılaştırıp bulduk (dogrulama.py)
MODEL_HATASI = 3  # test verisinde günlük toplamdaki ortalama hata (%)

GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
         "Eylül", "Ekim", "Kasım", "Aralık"]

SEHIRLER = json.load(open(os.path.join(KLASOR, "veri", "sehirler.json"), encoding="utf-8"))
# Hava tahmininin 1. günden 7. güne ortalama hatası (%), hava_hatasi.py hesaplıyor
HAVA_HATASI = json.load(open(os.path.join(KLASOR, "veri", "hava_hatasi.json"), encoding="utf-8"))

MODEL_DOSYASI = os.path.join(KLASOR, "model", "gunestahmin.joblib")
try:
    _kayit = joblib.load(MODEL_DOSYASI)
except Exception:  # dosya yoksa ya da farklı bir scikit-learn sürümüyle kaydedilmişse
    raise SystemExit("Model açılamadı. Önce şunu çalıştırın: python model_egit.py")
MODEL, GIRDILER = _kayit["model"], _kayit["girdiler"]
EN_DUSUK_SICAKLIK = _kayit["en_dusuk_sicaklik"]


class HavaAlinamadi(Exception):
    pass


def bugunku_kayit(dosya):
    """Şehrin bugün indirilmiş hava verisi varsa döndürür."""
    if os.path.exists(dosya):
        kayit = json.load(open(dosya, encoding="utf-8"))
        if kayit["hourly"]["time"][0][:10] == date.today().isoformat():
            return kayit
    return None


def hava_getir(sehir):
    """Şehrin 7 günlük saatlik ışınım, sıcaklık ve bulutluluk tahminini döndürür."""
    dosya = os.path.join(ONBELLEK, f"{sehir}.json")
    kayit = bugunku_kayit(dosya)
    if kayit and time.time() - kayit["alindi"] < ONBELLEK_SURESI:
        return kayit

    enlem, boylam = SEHIRLER[sehir]
    try:
        cevap = requests.get(API, timeout=10, params={
            "latitude": enlem, "longitude": boylam,
            "hourly": "global_tilted_irradiance,temperature_2m,cloud_cover",
            "tilt": EGIM, "azimuth": YON,
            "timezone": "Europe/Istanbul", "forecast_days": 7})
        cevap.raise_for_status()
        yeni = {"alindi": time.time(), "hourly": cevap.json()["hourly"]}
    except (requests.RequestException, KeyError, ValueError):
        if kayit:  # servise ulaşılamazsa bugünkü eski kayıt gösteriliyor
            return kayit
        raise HavaAlinamadi

    os.makedirs(ONBELLEK, exist_ok=True)
    json.dump(yeni, open(dosya, "w", encoding="utf-8"))
    return yeni


def saatlik_uretim(saatlik, guc, kayip=KAYIP):
    """Saatlik hava verisini, verilen panel gücü (kWp) için kWh üretime çevirir."""
    t = pd.DataFrame({"zaman": pd.to_datetime(saatlik["time"]),
                      "isinim": pd.Series(saatlik["global_tilted_irradiance"], dtype=float) / 1000,
                      "sicaklik": pd.Series(saatlik["temperature_2m"], dtype=float)})
    t[["isinim", "sicaklik"]] = t[["isinim", "sicaklik"]].interpolate()

    uretim = np.clip(MODEL.predict(t[GIRDILER]), 0, None)
    # Model soğuk havayı hiç görmedi. Panel soğukta daha verimli çalıştığı için
    # eğitim verisinden soğuk olan her 1 derece için üretime %0,4 ekleniyor.
    soguk = (EN_DUSUK_SICAKLIK - t["sicaklik"]).clip(lower=0)
    uretim = uretim * (1 + SOGUK_KATSAYISI * soguk) * (1 - kayip)
    uretim[t["isinim"] <= GECE_SINIRI] = 0
    t["kwh"] = uretim * guc
    return t


def yanilma_payi(kacinci_gun, ay):
    """Hava tahmini ve model hatasını toplar. Kışın hava daha zor tahmin edildiği için ayrı bakılıyor."""
    mevsim = "kis" if ay in (11, 12, 1, 2) else "diger"
    return (HAVA_HATASI[mevsim][kacinci_gun] + MODEL_HATASI) / 100


def en_uygun_aralik(saatler, uzunluk=4):
    """Günün üst üste en çok üretim yapılan 4 saatini bulur."""
    toplam = [sum(saatler[i:i + uzunluk]) for i in range(len(saatler) - uzunluk + 1)]
    bas = int(np.argmax(toplam))
    return f"{bas:02d}:00-{bas + uzunluk:02d}:00"


def yedi_gun(sehir, guc):
    hava = hava_getir(sehir)
    t = saatlik_uretim(hava["hourly"], guc)
    t["bulut"] = hava["hourly"]["cloud_cover"]
    gunler = []
    for i, (gun, g) in enumerate(t.groupby(t["zaman"].dt.date)):
        # Open-Meteo'da 12:00 değeri 11:00-12:00 arasının ortalaması, o yüzden bir saat kaydırılıyor
        saatler = g["kwh"].tolist()[1:] + [0.0]
        toplam, pay = sum(saatler), yanilma_payi(i, gun.month)
        gunduz = g[g["isinim"] > GECE_SINIRI]
        gunler.append({
            "ad": GUNLER[gun.weekday()], "tarih": f"{gun.day} {AYLAR[gun.month - 1]}",
            "kwh": round(toplam, 2),
            "alt": round(toplam * (1 - pay), 2), "ust": round(toplam * (1 + pay), 2),
            "bulut": round(gunduz["bulut"].mean()) if len(gunduz) else 100,
            "sicaklik": round(g["sicaklik"].max()),
            "uygun_saat": en_uygun_aralik(saatler),
            "saatler": [round(x, 3) for x in saatler]})
    return {"sehir": sehir, "guc": guc, "gunler": gunler,
            "toplam": round(sum(g["kwh"] for g in gunler), 1),
            "alindi": time.strftime("%d.%m.%Y %H:%M", time.localtime(hava["alindi"]))}
