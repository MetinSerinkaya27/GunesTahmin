"""
Modeli Manisa'daki gerçek bir çatı santralinin ölçümleriyle karşılaştırır.

Santral : Manisa Celal Bayar Üniversitesi Köprübaşı Meslek Yüksekokulu, 30 kWp,
          eğim 12 derece, azimut -20 derece
Ölçümler: Ates ve Singh (2021), Journal of King Saud University - Science, 33, 101361
Makalede ölçüm dönemi açıkça yazmıyor. Santral Mayıs 2018'de kurulduğu ve aylık ışınım
değerleri bu dönemle örtüştüğü için Haziran 2018 - Mayıs 2019 alındı.
"""
import json
import os

import pandas as pd
import requests

from tahmin import KAYIP, saatlik_uretim

ARSIV = os.environ.get("ARSIV_URL", "https://archive-api.open-meteo.com/v1/archive")

if __name__ == "__main__":
    cevap = requests.get(ARSIV, timeout=120, params={
        "latitude": 38.751, "longitude": 28.395, "tilt": 12, "azimuth": -20,
        "start_date": "2018-06-01", "end_date": "2019-05-31", "timezone": "Europe/Istanbul",
        "hourly": "global_tilted_irradiance,temperature_2m"})
    cevap.raise_for_status()

    t = saatlik_uretim(cevap.json()["hourly"], guc=30, kayip=0)
    aylik = t.groupby(t["zaman"].dt.strftime("%Y-%m")).agg(isinim=("isinim", "sum"), model=("kwh", "sum"))
    olcum = pd.read_csv("veri/koprubasi_olcum.csv", index_col="ay")
    aylik = aylik.join(olcum)

    # 1) Hava verisi de Open-Meteo'dan  2) Ayın ışınımı santralde ölçülen değere eşitlenince
    aylik["model_olculen_isinim"] = aylik["model"] * aylik["isinim_kwh_m2"] / aylik["isinim"]
    toplam = aylik.sum()
    fark = lambda sutun: float(toplam[sutun] / toplam["uretim_kwh"] - 1) * 100
    print(f"kayıpsız, Open-Meteo ışınımı : %{fark('model'):.1f}")
    print(f"kayıpsız, ölçülen ışınım     : %{fark('model_olculen_isinim'):.1f}")

    aylik["tahmin"] = aylik["model"] * (1 - KAYIP)
    aylik["fark"] = (aylik["tahmin"] / aylik["uretim_kwh"] - 1) * 100
    print(aylik.round(1).to_string())
    print(f"kayıp payı eklenince yıllık: tahmin {toplam['model'] * (1 - KAYIP):.0f} kWh, "
          f"ölçülen {toplam['uretim_kwh']:.0f} kWh")
    json.dump({"aylar": list(aylik.index), "olculen": aylik["uretim_kwh"].round(1).tolist(),
               "tahmin": aylik["tahmin"].round(1).tolist(), "fark": aylik["fark"].round(1).tolist(),
               "yillik_olculen": round(toplam["uretim_kwh"]),
               "yillik_tahmin": round(toplam["model"] * (1 - KAYIP))},
              open("veri/dogrulama.json", "w", encoding="utf-8"), indent=2)
