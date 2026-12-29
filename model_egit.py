"""
Random Forest ve XGBoost modellerini eğitir, karşılaştırır, seçilen modeli kaydeder.

Eğitim : 1. santral, 15 Mayıs - 10 Haziran 2020 (27 gün)
Test 1 : 1. santral, 11 - 17 Haziran 2020 (son 7 gün)
Test 2 : 2. santral, tamamı (model bu santrali hiç görmüyor)
"""
import json
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GridSearchCV, GroupKFold
from xgboost import XGBRegressor

GIRDILER = ["isinim", "sicaklik"]
GECE_SINIRI = 0.01  # kW/m2, bunun altı gece sayılıyor ve üretim 0 kabul ediliyor
TEST_BASI = "2020-06-11"


def veriyi_bol():
    v = pd.read_csv("veri/saatlik.csv", parse_dates=["zaman"])
    gunduz = v[v["isinim"] > GECE_SINIRI]
    s1, s2 = gunduz[gunduz["santral"] == 1], gunduz[gunduz["santral"] == 2]
    return s1[s1["zaman"] < TEST_BASI], s1[s1["zaman"] >= TEST_BASI], s2


def olc(gercek_tablo, tahmin):
    """Saatlik MAE, RMSE, R2 ve günlük toplamdaki ortalama yüzde hata."""
    gercek = gercek_tablo["uretim"].to_numpy()
    tahmin = np.clip(tahmin, 0, None)
    gun = pd.DataFrame({"gun": gercek_tablo["zaman"].dt.date.to_numpy(),
                        "gercek": gercek, "tahmin": tahmin}).groupby("gun").sum()
    yuzde = (gun["tahmin"] - gun["gercek"]).abs() / gun["gercek"] * 100
    return {"mae": round(float(mean_absolute_error(gercek, tahmin)), 4),
            "rmse": round(float(root_mean_squared_error(gercek, tahmin)), 4),
            "r2": round(float(r2_score(gercek, tahmin)), 3),
            "gunluk_hata": round(float(yuzde.mean()), 1)}


def ayar_sec(model, secenekler, egitim):
    """Ayarları sadece eğitim verisinde, günleri bölerek seçer."""
    arama = GridSearchCV(model, secenekler, scoring="neg_mean_absolute_error",
                         cv=GroupKFold(n_splits=5))
    arama.fit(egitim[GIRDILER], egitim["uretim"], groups=egitim["zaman"].dt.date)
    return arama.best_estimator_, arama.best_params_, round(float(-arama.best_score_), 4)


if __name__ == "__main__":
    egitim, test1, test2 = veriyi_bol()
    print("saat sayısı  eğitim:", len(egitim), " test 1:", len(test1), " test 2:", len(test2))

    modeller = {
        "Doğrusal regresyon": (LinearRegression(), {}),
        "Random Forest": (RandomForestRegressor(n_estimators=300, random_state=42),
                          {"min_samples_leaf": [1, 3, 5, 10], "max_depth": [None, 6]}),
        "XGBoost": (XGBRegressor(subsample=0.8, random_state=42),
                    {"max_depth": [2, 3, 4], "n_estimators": [100, 200, 400],
                     "learning_rate": [0.03, 0.1]}),
    }

    sonuclar, egitilenler = {}, {}
    for ad, (model, secenekler) in modeller.items():
        en_iyi, ayar, cv_mae = ayar_sec(model, secenekler, egitim)
        egitilenler[ad] = en_iyi
        sonuclar[ad] = {"ayar": ayar, "cv_mae": cv_mae,
                        "test1": olc(test1, en_iyi.predict(test1[GIRDILER])),
                        "test2": olc(test2, en_iyi.predict(test2[GIRDILER]))}
        print(ad, json.dumps(sonuclar[ad], ensure_ascii=False))

    # LSTM sonucu lstm_egit.py tarafından ekleniyor, varsa silinmesin
    if os.path.exists("model/sonuclar.json"):
        eski = json.load(open("model/sonuclar.json", encoding="utf-8"))
        if "LSTM" in eski:
            sonuclar["LSTM"] = eski["LSTM"]
    json.dump(sonuclar, open("model/sonuclar.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    joblib.dump({"model": egitilenler["Random Forest"], "girdiler": GIRDILER,
                 "en_dusuk_sicaklik": float(egitim["sicaklik"].min())}, "model/gunestahmin.joblib")
