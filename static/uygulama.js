const el = (id) => document.getElementById(id);
const sayi = (x, basamak = 1) =>
  x.toLocaleString("tr-TR", { minimumFractionDigits: basamak, maximumFractionDigits: basamak });

const GUNES = "#f0a202", ACIK_GUNES = "#f9d698", YAZI = "#1d2733", SOLUK = "#55616e", CIZGI = "#e3e8ed";
Chart.defaults.font.family = "Barlow, 'Segoe UI', sans-serif";
Chart.defaults.font.size = 15;
Chart.defaults.color = SOLUK;
Chart.defaults.animation = false;

const KISA_GUN = { Pazartesi: "Pzt", Salı: "Sal", Çarşamba: "Çar", Perşembe: "Per", Cuma: "Cum", Cumartesi: "Cmt", Pazar: "Paz" };
const telefon = () => window.innerWidth < 640;

let veri, gunlukGrafik, saatlikGrafik;

// Her çubuğun üstüne alt-üst aralığını ve tahmin değerini çizer
const aralikCizgisi = {
  id: "aralikCizgisi",
  afterDatasetsDraw(grafik) {
    const { ctx, scales: { y } } = grafik;
    ctx.save();
    grafik.getDatasetMeta(0).data.forEach((cubuk, i) => {
      const g = veri.gunler[i], ust = y.getPixelForValue(g.ust), alt = y.getPixelForValue(g.alt);
      ctx.strokeStyle = YAZI;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(cubuk.x, ust); ctx.lineTo(cubuk.x, alt);
      ctx.moveTo(cubuk.x - 6, ust); ctx.lineTo(cubuk.x + 6, ust);
      ctx.moveTo(cubuk.x - 6, alt); ctx.lineTo(cubuk.x + 6, alt);
      ctx.stroke();
      ctx.fillStyle = YAZI;
      ctx.font = "600 16px Barlow, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(sayi(g.kwh), cubuk.x, ust - 9);
    });
    ctx.restore();
  },
};

const eksenler = (yBaslik) => ({
  x: { grid: { display: false }, border: { color: "#b9c3cd" }, ticks: { color: YAZI } },
  y: { beginAtZero: true, grid: { color: CIZGI }, border: { display: false },
       ticks: { maxTicksLimit: 6, callback: (v) => v.toLocaleString("tr-TR") },
       title: { display: true, text: yBaslik } },
});

function gunlukCiz(secili) {
  gunlukGrafik?.destroy();
  const g = veri.gunler;
  gunlukGrafik = new Chart(el("gunluk"), {
    type: "bar",
    data: {
      labels: g.map((x) => (telefon() ? KISA_GUN[x.ad] : [x.ad, x.tarih])),
      datasets: [{ data: g.map((x) => x.kwh), maxBarThickness: 54, borderRadius: 4,
                   backgroundColor: g.map((_, i) => (i === secili ? GUNES : ACIK_GUNES)) }],
    },
    options: {
      maintainAspectRatio: false,
      layout: { padding: { top: 26 } },
      scales: { ...eksenler("kWh"), y: { ...eksenler("kWh").y, suggestedMax: Math.max(...g.map((x) => x.ust)) } },
      plugins: { legend: { display: false }, tooltip: { displayColors: false, callbacks: {
        label: (c) => `${sayi(g[c.dataIndex].kwh)} kWh (${sayi(g[c.dataIndex].alt)} - ${sayi(g[c.dataIndex].ust)})` } } },
      onHover: (olay, ogeler) => { olay.native.target.style.cursor = ogeler.length ? "pointer" : "default"; },
      onClick: (olay) => {
        const x = gunlukGrafik.scales.x.getValueForPixel(olay.x);
        if (x >= 0 && x < g.length) gunSec(x);
      },
    },
    plugins: [aralikCizgisi],
  });
}

function saatlikCiz(gun) {
  saatlikGrafik?.destroy();
  const [bas, son] = gun.uygun_saat.split("-").map((s) => parseInt(s));
  // üretim olan saatler, başa ve sona birer saat boşlukla
  const dolu = gun.saatler.flatMap((x, s) => (x > 0 ? [s] : []));
  const saatler = [...Array(24).keys()].filter((s) => s >= dolu[0] - 1 && s <= dolu.at(-1) + 1);
  saatlikGrafik = new Chart(el("saatlik"), {
    type: "bar",
    data: { labels: saatler.map((s) => `${String(s).padStart(2, "0")}:00`),
            datasets: [{ data: saatler.map((s) => gun.saatler[s]), borderRadius: 3, maxBarThickness: 38,
                         backgroundColor: saatler.map((s) => (s >= bas && s < son ? GUNES : ACIK_GUNES)) }] },
    options: { maintainAspectRatio: false, scales: eksenler("kWh"),
      plugins: { legend: { display: false }, tooltip: { displayColors: false,
        callbacks: { label: (c) => `${sayi(c.raw, 2)} kWh` } } } },
  });
}

function gunSec(i) {
  const g = veri.gunler[i];
  gunlukCiz(i);
  saatlikCiz(g);
  el("saatlik-baslik").textContent = `${g.ad}, ${g.tarih}: saat saat üretim (kWh)`;
  el("oneri").textContent =
    `Çamaşır ve bulaşık makinesi gibi çok elektrik çeken aletler için bu günün en uygun saatleri ${g.uygun_saat.replace("-", " - ")} arası.`;
}

function goster() {
  const g = veri.gunler;
  const sira = [...g.keys()].sort((a, b) => g[b].kwh - g[a].kwh);
  const enIyi = g[sira[0]], enDusuk = g[sira.at(-1)];
  el("ozet").textContent =
    `${veri.sehir}, ${veri.guc.toLocaleString("tr-TR")} kWp: 7 günde yaklaşık ${sayi(veri.toplam, 0)}\u00a0kWh`;
  el("ozet2").textContent =
    `En verimli gün ${enIyi.ad} (${sayi(enIyi.kwh)} kWh), en düşük gün ${enDusuk.ad} (${sayi(enDusuk.kwh)} kWh).`;
  const gunAdi = (x) => (telefon() ? `${KISA_GUN[x.ad]} ${x.tarih.replace(/( \S{3})\S*/, "$1")}` : `${x.ad}, ${x.tarih}`);
  el("tablo").innerHTML = g.map((x) => `<tr><td>${gunAdi(x)}</td><td>${sayi(x.kwh)}</td>
    <td>${sayi(x.alt)} - ${sayi(x.ust)}</td><td>%${x.bulut}</td><td>${x.sicaklik} °C</td></tr>`).join("");
  el("alindi").textContent = veri.alindi;
  el("sonuc").hidden = false;
  gunSec(sira[0]);
}

async function tahminAl() {
  const dugme = document.querySelector("button");
  dugme.disabled = true;
  el("hata").hidden = true;
  try {
    const sorgu = new URLSearchParams({ sehir: el("sehir").value, guc: el("guc").value });
    const cevap = await fetch(`/api/tahmin?${sorgu}`);
    const sonuc = await cevap.json();
    if (!cevap.ok) throw new Error(sonuc.hata);
    veri = sonuc;
    goster();
  } catch (e) {
    el("hata").textContent = e instanceof TypeError ? "Sunucuya ulaşılamadı. Sayfayı yenileyip tekrar deneyin." : e.message;
    el("hata").hidden = false;
    el("sonuc").hidden = true;
  } finally {
    dugme.disabled = false;
  }
}

el("form").addEventListener("submit", (e) => { e.preventDefault(); tahminAl(); });
