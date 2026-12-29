Chart.defaults.font.family = "Barlow, 'Segoe UI', sans-serif";
Chart.defaults.font.size = 15;
Chart.defaults.color = "#55616e";
Chart.defaults.animation = false;

const MAVI = "#1d4f91", GUNES = "#f0a202", YAZI = "#1d2733", CIZGI = "#e3e8ed";
const AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
const lejant = { position: "top", align: "start", labels: { boxWidth: 14, boxHeight: 14, padding: 18, color: YAZI } };

const cizgi = (label, data, renk) => ({ label, data, borderColor: renk, backgroundColor: renk, borderWidth: 2, pointRadius: 4 });

// yazı tipi yüklendikten sonra çiziliyor
document.fonts.ready.then(() => {
  new Chart(document.getElementById("santral"), {
    type: "bar",
    data: {
      labels: SANTRAL.aylar.map((a) => AYLAR[+a.slice(5) - 1]),
      datasets: [
        { label: "Ölçülen", data: SANTRAL.olculen, backgroundColor: MAVI, borderRadius: 3, maxBarThickness: 26 },
        { label: "GüneşTahmin", data: SANTRAL.tahmin, backgroundColor: GUNES, borderRadius: 3, maxBarThickness: 26 },
      ],
    },
    options: {
      maintainAspectRatio: false,
      interaction: { mode: "index" },
      scales: {
        x: { grid: { display: false }, ticks: { color: YAZI } },
        y: { beginAtZero: true, grid: { color: CIZGI }, border: { display: false },
             ticks: { maxTicksLimit: 7, callback: (v) => v.toLocaleString("tr-TR") } },
      },
      plugins: { legend: lejant, tooltip: { callbacks: {
        label: (c) => `${c.dataset.label}: ${Math.round(c.raw).toLocaleString("tr-TR")} kWh` } } },
    },
  });

  new Chart(document.getElementById("hava"), {
    type: "line",
    data: {
      labels: ["Bugün", "1 gün sonra", "2 gün", "3 gün", "4 gün", "5 gün", "6 gün"],
      datasets: [cizgi("Kasım-Şubat", HAVA.kis, MAVI), cizgi("Mart-Ekim", HAVA.diger, GUNES)],
    },
    options: {
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { grid: { display: false }, ticks: { color: YAZI } },
        y: { beginAtZero: true, grid: { color: CIZGI }, border: { display: false },
             ticks: { maxTicksLimit: 5, callback: (v) => `%${v}` } },
      },
      plugins: { legend: lejant, tooltip: { callbacks: {
        label: (c) => `${c.dataset.label}: %${c.raw.toLocaleString("tr-TR")}` } } },
    },
  });
});
