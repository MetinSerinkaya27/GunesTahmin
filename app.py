"""GüneşTahmin web uygulaması. Çalıştırmak için: python app.py"""
import json
import os

from flask import Flask, jsonify, render_template, request

from tahmin import KLASOR, SEHIRLER, HavaAlinamadi, yedi_gun

app = Flask(__name__)
app.json.ensure_ascii = False
EN_AZ_GUC, EN_COK_GUC = 0.5, 1000  # kWp


@app.get("/")
def anasayfa():
    return render_template("index.html", sehirler=list(SEHIRLER))


@app.get("/api/tahmin")
def api_tahmin():
    sehir = request.args.get("sehir", "")
    if sehir not in SEHIRLER:
        return jsonify(hata="Listeden bir şehir seçin."), 400
    try:
        guc = float(request.args.get("guc", "").replace(",", "."))
    except ValueError:
        return jsonify(hata="Panel gücünü sayı olarak yazın. Örnek: 5"), 400
    if not EN_AZ_GUC <= guc <= EN_COK_GUC:
        return jsonify(hata="Panel gücü 0,5 ile 1000 kWp arasında olmalı."), 400
    try:
        return jsonify(yedi_gun(sehir, guc))
    except HavaAlinamadi:
        return jsonify(hata="Hava durumu servisine ulaşılamadı. Birkaç dakika sonra tekrar deneyin."), 503


def json_oku(*yol):
    with open(os.path.join(KLASOR, *yol), encoding="utf-8") as f:
        return json.load(f)


@app.get("/dogruluk")
def dogruluk():
    return render_template("dogruluk.html",
                           sonuclar=json_oku("model", "sonuclar.json"),
                           santral=json_oku("veri", "dogrulama.json"),
                           hava=json_oku("veri", "hava_hatasi.json"))


if __name__ == "__main__":
    app.run(debug=False, port=5000)
