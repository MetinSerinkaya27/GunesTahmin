"""
Kaggle'daki Solar Power Generation verisini okur, temizler ve saatlik tabloya çevirir.
Çıktı: veri/saatlik.csv  (santral, zaman, isinim, sicaklik, uretim)

isinim   : kW/m2
sicaklik : hava sıcaklığı, °C
uretim   : 1 kWp panel başına üretilen güç, kW
"""
import json

import pandas as pd

HAM = "veri/ham/"
SICAKLIK_KATSAYISI = 0.004  # panel 25 dereceden her 1 derece ısındığında verim kabaca %0,4 düşer


def santral_oku(no):
    uretim = pd.read_csv(f"{HAM}Plant_{no}_Generation_Data.csv")
    # 1. santralin tarih biçimi diğer dosyalardan farklı (gün-ay-yıl)
    bicim = "%d-%m-%Y %H:%M" if no == 1 else "%Y-%m-%d %H:%M:%S"
    uretim["DATE_TIME"] = pd.to_datetime(uretim["DATE_TIME"], format=bicim)
    # 1. santralde DC güç 10 kat büyük yazılmış (AC/DC oranı 0,098 çıkıyor, normali 0,98)
    if no == 1:
        uretim["DC_POWER"] = uretim["DC_POWER"] / 10

    hava = pd.read_csv(f"{HAM}Plant_{no}_Weather_Sensor_Data.csv", parse_dates=["DATE_TIME"])
    hava = hava[["DATE_TIME", "AMBIENT_TEMPERATURE", "MODULE_TEMPERATURE", "IRRADIATION"]]

    tablo = uretim.merge(hava, on="DATE_TIME", how="left")
    tablo = tablo.rename(columns={
        "DATE_TIME": "zaman", "SOURCE_KEY": "invertor", "DC_POWER": "dc", "AC_POWER": "ac",
        "AMBIENT_TEMPERATURE": "sicaklik", "MODULE_TEMPERATURE": "panel_sicakligi",
        "IRRADIATION": "isinim"})
    return tablo[["zaman", "invertor", "dc", "ac", "sicaklik", "panel_sicakligi", "isinim"]]


def kurulu_guc_hesapla(tablo):
    """Veri setinde kurulu güç yazmıyor. Işınımın yüksek olduğu anlardan geriye doğru hesaplıyoruz."""
    t = tablo[(tablo["isinim"] > 0.6) & (tablo["dc"] > 0)]
    duzeltme = 1 - SICAKLIK_KATSAYISI * (t["panel_sicakligi"] - 25)
    return (t["dc"] / (t["isinim"] * duzeltme)).median()


def temizle(tablo, guc):
    """Havası eksik satırları ve arızalı invertör kayıtlarını çıkarır."""
    sayilar = {"ham_satir": len(tablo)}
    tablo = tablo.dropna(subset=["isinim", "sicaklik"])
    sayilar["havasi_eksik"] = sayilar["ham_satir"] - len(tablo)

    tablo = tablo.assign(uretim=tablo["ac"] / guc)
    # güneş varken beklenenin yarısından az üreten kayıt arıza sayılıyor
    ariza = (tablo["isinim"] > 0.1) & (tablo["uretim"] < 0.5 * tablo["isinim"])
    sayilar["arizali"] = int(ariza.sum())
    return tablo[~ariza], sayilar


def saatlige_cevir(tablo):
    """Her 15 dakikada invertörlerin ortancasını, sonra saatin ortalamasını alır."""
    ceyrek = tablo.groupby("zaman").agg(
        isinim=("isinim", "first"), sicaklik=("sicaklik", "first"), uretim=("uretim", "median"))
    saat = ceyrek.resample("h").mean()
    kayit_sayisi = ceyrek["isinim"].resample("h").count()
    return saat[kayit_sayisi >= 3].dropna()


if __name__ == "__main__":
    parcalar, ozet = [], {}
    santraller = {no: santral_oku(no) for no in (1, 2)}
    for no, tablo in santraller.items():
        guc = kurulu_guc_hesapla(tablo)
        temiz, sayilar = temizle(tablo, guc=1500)
        saat = saatlige_cevir(temiz)
        saat.insert(0, "santral", no)
        parcalar.append(saat)
        sayilar.update(hesaplanan_guc=round(float(guc), 1), kalan_satir=len(temiz),
                       saat=len(saat), gunduz_saati=int((saat["isinim"] > 0.01).sum()))
        ozet[f"santral_{no}"] = sayilar

    hepsi = pd.concat(parcalar).reset_index()
    hepsi.to_csv("veri/saatlik.csv", index=False, float_format="%.5f")
    json.dump(ozet, open("veri/ozet.json", "w"), indent=2)
    print(json.dumps(ozet, indent=2))
