"""
Karşılaştırma için küçük bir LSTM eğitir. Model son 6 saatin ışınım ve sıcaklığına bakıp
o saatin üretimini tahmin eder. Sonucu model/sonuclar.json dosyasına ekler.
"""
import json
import os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import keras
import numpy as np
import pandas as pd

from model_egit import GECE_SINIRI, TEST_BASI, olc

PENCERE = 6
TEKRAR = 5  # sinir ağı her eğitimde biraz farklı sonuç verdiği için 5 kez eğitip ortalama alıyoruz


def pencereler(santral):
    """Her gündüz saati için önceki saatlerle birlikte 6 satırlık bir pencere hazırlar."""
    s = santral.set_index("zaman")
    tum_saatler = pd.date_range(s.index.min(), s.index.max(), freq="h")
    girdi = s[["isinim", "sicaklik"]].reindex(tum_saatler).interpolate()  # eksik saatleri doldur
    girdi["sicaklik"] = (girdi["sicaklik"] - 25) / 10
    X, satirlar = [], []
    for zaman, satir in s.iterrows():
        yer = tum_saatler.get_loc(zaman)
        if satir["isinim"] > GECE_SINIRI and yer >= PENCERE - 1:
            X.append(girdi.iloc[yer - PENCERE + 1: yer + 1].to_numpy())
            satirlar.append({"zaman": zaman, "uretim": satir["uretim"]})
    return np.array(X, dtype="float32"), pd.DataFrame(satirlar)


def lstm_kur():
    model = keras.Sequential([
        keras.layers.Input((PENCERE, 2)),
        keras.layers.LSTM(32),
        keras.layers.Dense(16, activation="relu"),
        keras.layers.Dense(1),
    ])
    model.compile(optimizer=keras.optimizers.Adam(0.01), loss="mse")
    return model


if __name__ == "__main__":
    v = pd.read_csv("veri/saatlik.csv", parse_dates=["zaman"])
    X1, y1 = pencereler(v[v["santral"] == 1])
    X2, y2 = pencereler(v[v["santral"] == 2])
    egitim = (y1["zaman"] < TEST_BASI).to_numpy()
    # eğitimin son 4 günü erken durdurma için ayrılıyor
    dogrulama = egitim & (y1["zaman"] >= "2020-06-07").to_numpy()
    ogrenme = egitim & ~dogrulama

    denemeler = []
    for tohum in range(TEKRAR):
        keras.utils.set_random_seed(tohum)
        model = lstm_kur()
        model.fit(X1[ogrenme], y1["uretim"][ogrenme],
                  validation_data=(X1[dogrulama], y1["uretim"][dogrulama]),
                  epochs=500, batch_size=16, verbose=0,
                  callbacks=[keras.callbacks.EarlyStopping(patience=40, restore_best_weights=True)])
        denemeler.append({
            "test1": olc(y1[~egitim], model.predict(X1[~egitim], verbose=0).ravel()),
            "test2": olc(y2, model.predict(X2, verbose=0).ravel())})
        print(tohum, denemeler[-1])

    ortalama = {t: {k: round(float(np.mean([d[t][k] for d in denemeler])), 4 if k in ("mae", "rmse") else 3 if k == "r2" else 1)
                    for k in denemeler[0][t]} for t in ("test1", "test2")}
    print("ortalama", ortalama, " test saatleri:", (~egitim).sum(), len(y2))

    sonuclar = json.load(open("model/sonuclar.json", encoding="utf-8"))
    sonuclar["LSTM"] = {"ayar": {"pencere": PENCERE, "birim": 32, "tekrar": TEKRAR}, **ortalama}
    json.dump(sonuclar, open("model/sonuclar.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
