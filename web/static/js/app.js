/* ══════════════════════════════════════════════════════════════
   Windy-BMKG — logika antarmuka
   ══════════════════════════════════════════════════════════════ */
"use strict";

const ICONS = {
  Tavg: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 14.76V4a2 2 0 1 0-4 0v10.76a4.5 4.5 0 1 0 4 0Z"/><path d="M12 9v6"/></svg>`,
  Tn: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 14.76V4a2 2 0 1 0-4 0v10.76a4.5 4.5 0 1 0 4 0Z"/><path d="M10 12h4"/></svg>`,
  Tx: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 14.76V4a2 2 0 1 0-4 0v10.76a4.5 4.5 0 1 0 4 0Z"/><path d="M12 6v8"/><path d="M17 4h4M17 8h3"/></svg>`,
  RR: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.5 15a4.5 4.5 0 0 0-1-8.9 6 6 0 0 0-11.4 1.6A3.7 3.7 0 0 0 6 15"/><path d="M8 18l-1 3M12 18l-1 3M16 18l-1 3"/></svg>`,
  RH_avg: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 3s6 6.2 6 10.2A6 6 0 0 1 6 13.2C6 9.2 12 3 12 3Z"/></svg>`,
  ss: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M2 12h2M20 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/></svg>`,
  ff_avg: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8h11a3 3 0 1 0-3-3"/><path d="M3 12h15a3 3 0 1 1-3 3"/><path d="M3 16h6"/></svg>`,
  kondisi: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="7" cy="7" r="2.6"/><path d="M17.5 15a3.5 3.5 0 0 0-.8-6.9 4.7 4.7 0 0 0-8.9 1.2A2.9 2.9 0 0 0 8.4 15"/><path d="M10 18l-.7 2.4M14 18l-.7 2.4"/></svg>`,
  arah: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M15.5 8.5 13 13l-4.5 2.5L11 11z"/></svg>`,
};

const COND_STYLE = {
  "Cerah":        { bg: "rgba(251,191,36,0.16)",  fg: "#fcd34d", icon: "☀️" },
  "Panas Terik":  { bg: "rgba(249,115,22,0.18)",  fg: "#fdba74", icon: "🔥" },
  "Hujan Ringan": { bg: "rgba(56,189,248,0.16)",  fg: "#7dd3fc", icon: "🌦️" },
  "Hujan Lebat":  { bg: "rgba(59,130,246,0.22)",  fg: "#93c5fd", icon: "⛈️" },
};

/* Panduan singkat untuk pembaca awam. Dipakai ulang oleh modal "Cara membaca". */
const GUIDE_HTML = `
  <p class="guide-lead">Aplikasi ini menjawab dua pertanyaan yang berbeda:
    <b>cuaca apa yang sudah terjadi</b> dan <b>cuaca apa yang mungkin terjadi</b>.
    Keduanya sengaja ditampilkan terpisah supaya tidak tertukar.</p>
  <div class="guide-grid">
    <div class="guide-item">
      <h3>1. Membaca peta</h3>
      <p>Warna di peta menunjukkan besaran cuaca, misalnya suhu atau hujan.
        <b>Titik</b> adalah stasiun pengamat; klik titik untuk melihat datanya.
        Tombol bulat di kanan atas mengganti lapisan, dan bilah warna di kanan
        bawah memberi angka untuk setiap warna.</p>
    </div>
    <div class="guide-item">
      <h3>2. Data BMKG vs prakiraan</h3>
      <p>Tanggal sampai <b>31 Des 2020</b> adalah data observasi BMKG.
        Tanggal setelahnya adalah <b>hasil model</b> untuk 7 hari ke depan.
        Di grafik stasiun, batas ini ditandai garis putus; di garis waktu,
        warna merah menandai batasnya.</p>
    </div>
    <div class="guide-item">
      <h3>3. Membaca grafik stasiun</h3>
      <p>Garis suhu menunjukkan suhu minimum (Tn), rata-rata (Tavg), dan
        maksimum (Tx). Batang menunjukkan hujan per hari. Kartu di atas grafik
        merangkum cuaca harian supaya tidak perlu membaca grafik dulu.</p>
    </div>
    <div class="guide-item">
      <h3>4. Arti pita di grafik</h3>
      <p>Pita bukan jaminan, melainkan <b>rentang yang masih mungkin</b>.
        Pita ini dihitung dari uji coba model pada data yang tidak dipakai
        saat pelatihan; sekitar 7–8 dari 10 observasi uji masuk ke dalam pita.
        Makin jauh harinya, pita makin lebar.</p>
    </div>
    <div class="guide-item">
      <h3>5. Kenapa hanya 7 hari?</h3>
      <p>Model menebak hari besok berdasarkan hari ini, lalu memakai tebakan
        itu untuk menebak hari berikutnya. Galat kecil menumpuk, sehingga
        setelah sekitar seminggu hasilnya cenderung menjadi rata-rata biasa.
        Membatasi 7 hari adalah cara jujur menjaga prakiraan tetap bermakna.</p>
    </div>
    <div class="guide-item">
      <h3>6. Proyeksi 1–3 tahun</h3>
      <p>Untuk setahun atau lebih, aplikasi tidak menebak cuaca harian.
        Yang ditampilkan adalah <b>pola musim mingguan</b> dari data 2010–2020:
        kapan cenderung basah, kapan cenderung kering, dan seberapa besar
        variasi antar-tahunnya. Polanya berulang, jadi bukan ramalan tanggal
        tertentu.</p>
    </div>
    <div class="guide-item">
      <h3>7. Arti simbol cuaca</h3>
      <p style="line-height:2">
        ${["Cerah", "Hujan Ringan", "Hujan Lebat", "Panas Terik"].map((c) => {
          const cs = COND_STYLE[c];
          return `<span class="cond-pill" style="background:${cs.bg};color:${cs.fg}">${cs.icon} ${c}</span>`;
        }).join(" ")}
        <br>Hujan Ringan mulai 0,5 mm/hari, Hujan Lebat mulai 20 mm/hari,
        Panas Terik bila suhu maksimum minimal 33 °C (ambang BMKG).</p>
    </div>
    <div class="guide-item">
      <h3>8. Singkatan yang dipakai</h3>
      <p class="guide-terms">
        <span><b>Tavg</b> suhu rata-rata</span>
        <span><b>Tn</b> suhu minimum</span>
        <span><b>Tx</b> suhu maksimum</span>
        <span><b>RR</b> curah hujan</span>
        <span><b>RH</b> kelembapan</span>
        <span><b>ss</b> penyinaran</span>
        <span><b>ff</b> kecepatan angin</span>
        <span><b>°</b> derajat Celsius</span>
      </p>
    </div>
  </div>
  <p class="guide-foot">Sumber: data BMKG 2010–2020 (173 stasiun) dan model
    Random Forest yang dilatih pada data tersebut. Ini media pembelajaran,
    bukan prakiraan resmi BMKG untuk cuaca hari ini.</p>
`;

const state = {
  stations: [],
  variables: [],
  bounds: {},
  mlHorizon: 7,
  conditions: [],
  extraLayers: [],
  var: "Tavg",
  dates: [],
  dateIdx: 0,
  selectedId: null,
  layerMeta: null,
  windDirs: {},
  dirRows: null,
  stationData: null,
  playing: false,
  playTimer: null,
  metrics: null,
  loading: false,
  seasonalCache: {},
  seasonalYears: 1,
  seasonalToken: 0,
};

const $ = (id) => document.getElementById(id);
const els = {
  search: $("search"), searchResults: $("search-results"),
  layerRail: $("layer-rail"), legend: $("legend"),
  legendBar: $("legend-bar"), legendTicks: $("legend-ticks"),
  legendLabel: $("legend-label"), legendMode: $("legend-mode"),
  slider: $("slider"), ticks: $("ticks"),
  tlDate: $("tl-date"), tlBadge: $("tl-badge"), tlLead: $("tl-lead"),
  readout: $("readout"), roName: $("ro-name"), roRegion: $("ro-region"),
  roCond: $("ro-cond"), roGrid: $("ro-grid"),
  stage: document.querySelector(".stage"), panelBody: $("panel-body"),
  stName: $("st-name"), stRegion: $("st-region"),
  windLegend: $("wind-legend"), modelChipText: $("model-chip-text"),
  loader: $("loader"), loaderText: $("loader-text"),
  modal: $("modal"), modalTitle: $("modal-title"), modalBody: $("modal-body"),
  playIcon: $("play-icon"), btnPlay: $("btn-play"),
};

/* ══════════ ANIMASI PARTIKEL ANGIN ══════════ */
let dirDataCache = null;      // hasil /api/dirs terakhir, dipakai animasi
let particleAnimOn = true;    // toggle partikel

function stationById(id) {
  return state.stations.find((s) => s.id === id) || null;
}

async function startWindAnimation(iso) {
  windStop();
  dirDataCache = null;
  try {
    const res = await fetch(`/api/dirs?date=${iso}`);
    if (!res.ok) return;
    dirDataCache = await res.json();
  } catch (e) {
    return;
  }
  if (!dirDataCache || !dirDataCache.dirs || !dirDataCache.dirs.length) return;
  // kecepatan angin per stasiun dari lapisan aktif bila tersedia
  const vals = state.layerMeta && state.layerMeta.values ? state.layerMeta.values : {};
  dirDataCache.dirs.forEach((r) => { r.spd = vals[r.id] || 2.0; });
  windSetField(dirDataCache.dirs);
  if (particleAnimOn) windStart();
}

function toggleParticleAnim() {
  particleAnimOn = !particleAnimOn;
  const btn = document.getElementById("btn-particles");
  if (btn) btn.classList.toggle("active", particleAnimOn);
  if (particleAnimOn) {
    if (dirDataCache && dirDataCache.dirs) {
      windSetField(dirDataCache.dirs);
      windStart();
    }
  } else {
    windStop();
  }
}

/* ══════════ UTIL ══════════ */
const pad2 = (n) => String(n).padStart(2, "0");
const DOW = ["Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab"];
const MON = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];

function parseDate(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}
function isoOf(dt) {
  return `${dt.getFullYear()}-${pad2(dt.getMonth() + 1)}-${pad2(dt.getDate())}`;
}
function fmtLong(iso) {
  const d = parseDate(iso);
  return `${DOW[d.getDay()]}, ${d.getDate()} ${MON[d.getMonth()]} ${d.getFullYear()}`;
}
function fmtShort(iso) {
  const d = parseDate(iso);
  return `${d.getDate()} ${MON[d.getMonth()]}`;
}
function eachDay(startIso, endIso) {
  const out = [];
  const s = parseDate(startIso), e = parseDate(endIso);
  for (let d = new Date(s); d <= e; d.setDate(d.getDate() + 1)) out.push(isoOf(new Date(d)));
  return out;
}
function num(v, digits = 1) {
  return (v === null || v === undefined || Number.isNaN(v)) ? "—" : Number(v).toFixed(digits);
}
function varMeta(key) {
  return state.variables.find((v) => v.key === key) || { label: key, unit: "", ramp: [] };
}

/* Ringkasan berbahasa sehari-hari untuk kartu "INTINYA" di panel stasiun. */
function plainSummary(fc, stationName) {
  const n = fc.length;
  const avgT = fc.reduce((a, r) => a + (r.Tavg || 0), 0) / n;
  const maxTx = Math.max(...fc.map((r) => r.Tx));
  const rainy = fc.filter((r) => r.RR >= 0.5);
  const totalRR = fc.reduce((a, r) => a + (r.RR || 0), 0);
  const peak = fc.reduce((a, b) => (b.RR > a.RR ? b : a), fc[0]);

  const counts = {};
  fc.forEach((r) => { counts[r.condition] = (counts[r.condition] || 0) + 1; });
  const dominant = Object.keys(counts).sort((a, b) => counts[b] - counts[a])[0];
  const cs = COND_STYLE[dominant] || COND_STYLE["Cerah"];

  const rainText = rainy.length
    ? `Ada sekitar <b>${rainy.length} dari ${n} hari berhujan</b> (total ${num(totalRR, 0)} mm), `
      + `paling basah ${fmtShort(peak.date)} dengan ${num(peak.RR, 0)} mm.`
    : `Hujan hampir tidak ada (di bawah 0,5 mm per hari).`;

  return `Di <b>${stationName}</b>, ${n} hari ke depan diperkirakan bersuhu rata-rata `
    + `<b>${num(avgT, 1)} °C</b> dan suhu tertinggi sekitar <b>${num(maxTx, 1)} °C</b>. `
    + rainText
    + ` Kondisi yang paling sering: <b>${cs.icon} ${dominant} (${counts[dominant]} hari)</b>.`;
}
function isForecastDate(iso) {
  return iso > state.bounds.obsEnd;
}
function leadOf(iso) {
  if (!isForecastDate(iso)) return null;
  const a = parseDate(state.bounds.fcStart), b = parseDate(iso);
  return Math.round((b - a) / 86400000) + 1;
}

/* ══════════ MAP ══════════ */
const map = L.map("map", {
  zoomControl: false,
  attributionControl: true,
  minZoom: 3,
  maxZoom: 9,
  zoomSnap: 0.25,
  preferCanvas: true,
  worldCopyJump: false,
  maxBounds: [[-18.0, 86.0], [12.0, 150.0]],
  maxBoundsViscosity: 0.7,
}).fitBounds([[6.2, 94.5], [-11.2, 141.2]], { padding: [8, 8] });

L.control.zoom({ position: "bottomleft" }).addTo(map);

/* Pane khusus dengan urutan tumpukan yang tegas:
   wx (350)  : lapisan warna cuaca, di atas basemap
   overlay   : label referensi Esri (400, bawaan Leaflet)
   boundary  : garis pantai/batas negara (450) -> selalu di atas warna
   stations  : titik stasiun (460) -> tetap bisa diklik di atas outline */
map.createPane("wx").style.zIndex = 350;
map.createPane("boundary").style.zIndex = 450;
map.createPane("stations").style.zIndex = 460;

L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
  { attribution: "Basemap © Esri · Data © BMKG", maxZoom: 9 }
).addTo(map);

L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}",
  { pane: "overlayPane", opacity: 0.8, maxZoom: 9 }
).addTo(map);

let layerOverlay = null;
let markerLayer = L.layerGroup().addTo(map);
let windLayer = L.layerGroup().addTo(map);

/* Renderer canvas terpisah agar semua titik stasiun selalu berada di atas
   outline, dan hitbox-nya tidak tertutup lapisan lain. */
const stationRenderer = L.canvas({ pane: "stations", padding: 0.5 });

/* Outline ganda (halo gelap + garis terang) supaya bentuk pulau tetap
   terbaca di atas gradien warna yang terang maupun gelap. */
let boundaryLayer = null;
fetch("/static/vendor/boundaries.json")
  .then((r) => r.json())
  .then((geo) => {
    const halo = L.geoJSON(geo, {
      pane: "boundary",
      renderer: L.canvas({ pane: "boundary", padding: 0.5 }),
      interactive: false,
      style: {
        color: "#08111d",
        weight: 4.2,
        opacity: 0.55,
        fill: false,
      },
    }).addTo(map);

    const line = L.geoJSON(geo, {
      pane: "boundary",
      renderer: L.canvas({ pane: "boundary", padding: 0.5 }),
      interactive: false,
      style: {
        color: "#f8fafc",
        weight: 1.15,
        opacity: 0.95,
        fill: false,
      },
    }).addTo(map);

    boundaryLayer = L.layerGroup([halo, line]);
  })
  .catch(() => { /* tanpa outline pun aplikasi tetap jalan */ });

const overlayBounds = [[-11.2, 94.5], [6.2, 141.2]];

// PNG 1x1 benar-benar transparan (semua kanal 0): dipakai saat lapisan
// tidak punya medan warna (mis. lapisan arah angin) agar overlay lama hilang.
const TRANSPARENT_PNG =
  "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=";


function setOverlay(url) {
  if (layerOverlay) {
    layerOverlay.setUrl(url);
    return;
  }
  layerOverlay = L.imageOverlay(url, overlayBounds, {
    pane: "wx",             // di bawah label, outline, dan titik stasiun
    opacity: 0.7,           // sedikit lebih transparan agar pulau tetap terbaca
    interactive: false,
    className: "wx-layer",
  }).addTo(map);
}

/* ══════════ UNCERTAINTY ══════════ */
async function loadUncertainty() {
  try {
    const res = await fetch("/api/uncertainty");
    if (!res.ok) return;
    const u = await res.json();
    if (u && u.variables) state.uncertainty = u;
  } catch (e) {
    /* pita bersifat tambahan: tanpa tabel, aplikasi tetap berjalan */
  }
}

async function paintModelChip() {
  try {
    const res = await fetch("/api/metrics");
    const m = await res.json();
    state.metrics = m;
    const mae = m.main_model?.targets?.Tavg?.mae;
    const acc = m.condition?.accuracy;
    const n = m.dataset?.stations;
    els.modelChipText.textContent = mae !== undefined
      ? `RFR · ${n} stasiun · MAE ${num(mae, 2)}°C · akurasi ${(acc * 100).toFixed(0)}%`
      : "Model RFR siap";
  } catch (e) {
    els.modelChipText.textContent = "Model RFR siap";
  }
}

/* ══════════ BOOTSTRAP ══════════ */
async function boot() {
  try {
    els.loaderText.textContent = "Memuat katalog stasiun…";
    const res = await fetch("/api/bootstrap");
    if (!res.ok) throw new Error("bootstrap gagal");
    const data = await res.json();

    state.stations = data.stations;
    state.variables = data.variables;
    state.bounds = data.bounds;
    state.mlHorizon = data.mlHorizon;
    state.conditions = data.conditions;
    state.conditionColors = data.conditionColors || {};
    state.extraLayers = data.extraLayers || [];

    state.dates = eachDay(data.bounds.obsStart, data.bounds.fcEnd);
    // default: hari terakhir observasi
    state.dateIdx = state.dates.indexOf(data.bounds.obsEnd);

    buildLayerRail();
    buildTimeline();

    els.loaderText.textContent = "Merender lapisan cuaca…";
    await renderDate(false);

    await paintModelChip();
    await loadUncertainty();
    els.loader.classList.add("done");
    setTimeout(() => els.loader.remove(), 500);
  } catch (err) {
    console.error(err);
    els.loaderText.textContent = "Gagal memuat: " + err.message;
  }
}

/* ══════════ LAYER RAIL ══════════ */
function buildLayerRail() {
  els.layerRail.innerHTML = "";
  const items = [
    ...state.variables,
    { key: "kondisi", label: "Kondisi cuaca", unit: "" },
    ...state.extraLayers.map((l) => ({ key: l.key, label: l.label, unit: l.unit })),
  ];
  items.forEach((v) => {
    const btn = document.createElement("button");
    btn.className = "layer-btn" + (v.key === state.var ? " active" : "");
    btn.dataset.var = v.key;
    btn.title = `${v.label} (${v.unit})`;
    btn.innerHTML = `${ICONS[v.key] || ""}<span>${v.label}</span>`;
    btn.addEventListener("click", () => {
      if (state.var === v.key) return;
      state.var = v.key;
      document.querySelectorAll(".layer-btn").forEach((b) =>
        b.classList.toggle("active", b.dataset.var === state.var));
      renderDate(true);
    });
    els.layerRail.appendChild(btn);
  });
}

/* ══════════ TIMELINE ══════════ */
function buildTimeline() {
  els.slider.min = 0;
  els.slider.max = state.dates.length - 1;
  els.slider.value = state.dateIdx;

  const n = state.dates.length;
  const tickCount = 6;
  els.ticks.innerHTML = "";
  for (let i = 0; i < tickCount; i++) {
    const idx = Math.round((n - 1) * i / (tickCount - 1));
    const iso = state.dates[idx];
    const span = document.createElement("span");
    const d = parseDate(iso);
    // Sertakan tahun agar urutan waktu terbaca jelas pada rentang 11 tahun
    span.textContent = `${MON[d.getMonth()]} '${String(d.getFullYear()).slice(2)}`;
    if (isForecastDate(iso)) {
      span.className = "fc-tick";
      span.textContent = "Prakiraan";
    }
    els.ticks.appendChild(span);
  }

  els.slider.addEventListener("input", () => {
    state.dateIdx = Number(els.slider.value);
    renderDate(true);
  });

  $("btn-prev").addEventListener("click", () => step(-1));
  $("btn-next").addEventListener("click", () => step(1));
  els.btnPlay.addEventListener("click", togglePlay);

  document.querySelectorAll(".jump").forEach((b) => {
    b.addEventListener("click", () => {
      const target = b.dataset.jump === "obs"
        ? state.bounds.obsEnd
        : state.bounds.fcStart;
      state.dateIdx = state.dates.indexOf(target);
      els.slider.value = state.dateIdx;
      renderDate(true);
    });
  });

  const pBtn = document.getElementById("btn-particles");
  if (pBtn) {
    pBtn.classList.add("active");
    pBtn.addEventListener("click", toggleParticleAnim);
  }
}

function step(delta) {
  const next = Math.max(0, Math.min(state.dates.length - 1, state.dateIdx + delta));
  if (next === state.dateIdx) return;
  state.dateIdx = next;
  els.slider.value = next;
  renderDate(true);
}

function togglePlay() {
  state.playing = !state.playing;
  els.btnPlay.classList.toggle("playing", state.playing);
  els.playIcon.innerHTML = state.playing
    ? `<rect x="7" y="5" width="3.5" height="14" rx="1"/><rect x="13.5" y="5" width="3.5" height="14" rx="1"/>`
    : `<path d="M8 5v14l11-7z"/>`;

  if (state.playing) {
    state.playTimer = setInterval(() => {
      if (state.dateIdx >= state.dates.length - 1) {
        state.dateIdx = 0;
      } else {
        state.dateIdx += 1;
      }
      els.slider.value = state.dateIdx;
      renderDate(false);
    }, 620);
  } else {
    clearInterval(state.playTimer);
    renderDate(true);
  }
}

/* ══════════ RENDER ══════════ */
let renderToken = 0;

async function renderDate(full) {
  if (state.loading && !full) return;
  const token = ++renderToken;
  state.loading = full;

  const iso = state.dates[state.dateIdx];
  const fc = isForecastDate(iso);

  // Label timeline
  els.tlDate.textContent = fmtLong(iso);
  els.tlBadge.textContent = fc ? "Prakiraan" : "Observasi BMKG";
  els.tlBadge.className = "badge " + (fc ? "fc" : "hist");
  const lead = leadOf(iso);
  els.tlLead.textContent = lead ? `hari ke-${lead} dari ${state.mlHorizon}` : "";

  // Gambar lapisan
  const url = `/api/layer.png?var=${state.var}&date=${iso}`;
  if (state.var === "arah") {
    // Lapisan arah angin tidak punya medan warna: sembunyikan overlay gambar,
    // gambar kompas di atas peta, lalu jalankan animasi partikel.
    if (layerOverlay) layerOverlay.setUrl(TRANSPARENT_PNG);
    await renderDirectionLayer(iso);
    await startWindAnimation(iso);
    return;
  }
  windStop();
  setOverlay(url);

  try {
    const res = await fetch(`/api/layer?var=${state.var}&date=${iso}`);
    if (!res.ok) throw new Error("layer gagal");
    const data = await res.json();
    if (token !== renderToken) return;

    state.layerMeta = data;
    state.windDirs = data.dirs || {};
    state.values = data.values || {};

    paintLegend(data.legend, data.mode);
    paintMarkers(data);
    paintWind(data);

    // Perbarui kartu stasiun jika ada yang terpilih
    if (state.selectedId != null) {
      await paintReadout(state.selectedId);
    }
  } catch (err) {
    console.error(err);
  } finally {
    if (token === renderToken) state.loading = false;
  }
}

function paintLegend(legend, mode) {
  els.legendMode.textContent =
    mode === "prakiraan" ? "prakiraan"
      : mode === "luar-cakupan" ? "di luar cakupan"
        : "observasi";

  if (legend.items) {
    // legenda kategori (kondisi cuaca)
    els.legendLabel.textContent = "Kondisi cuaca";
    els.legendBar.style.display = "none";
    els.legendTicks.style.display = "block";
    els.legendTicks.innerHTML = legend.items.map((it) => `
      <div class="cat-row">
        <span class="cat-dot" style="background:${it.color}"></span>
        <span class="cat-name">${it.label}</span>
        <span class="cat-rule">${it.rule}</span>
      </div>`).join("");
    return;
  }

  els.legendLabel.textContent = `${legend.label} (${legend.unit})`;
  els.legendBar.style.display = "";
  els.legendTicks.style.display = "";
  els.legendBar.style.background = `linear-gradient(90deg, ${legend.ramp.join(", ")})`;
  els.legendTicks.innerHTML = legend.ticks
    .map((t) => `<span>${t}</span>`)
    .join("");
}

function colorAt(ramp, value, vmin, vmax) {
  if (value === null || value === undefined || !Number.isFinite(value)) return "#475569";
  const t = Math.max(0, Math.min(1, (value - vmin) / Math.max(1e-6, vmax - vmin)));
  const stops = ramp.length;
  const pos = t * (stops - 1);
  const lo = Math.floor(pos), hi = Math.min(stops - 1, lo + 1);
  const f = pos - lo;
  const a = hexRgb(ramp[lo]), b = hexRgb(ramp[hi]);
  const c = a.map((v, i) => Math.round(v + (b[i] - v) * f));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
function hexRgb(h) {
  h = h.replace("#", "");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

/* Radius hitbox (piksel) jauh lebih besar dari titik visualnya supaya
   stasiun mudah diklik/di-hover walau titiknya kecil. */
const STATION_HIT_RADIUS = 14;

function stationSymbol(s, opts = {}) {
  const selected = s.id === state.selectedId;
  const baseRadius = opts.radius ?? 4.2;
  const selectedRadius = opts.selectedRadius ?? 7.5;
  const normalRadius = selected ? selectedRadius : baseRadius;
  const normalColor = selected ? "#ff5a5f" : "rgba(255,255,255,0.9)";
  const normalWeight = selected ? 2.5 : 1.2;

  const dot = L.circleMarker([s.lat, s.lon], {
    renderer: stationRenderer,
    interactive: false,
    radius: normalRadius,
    color: normalColor,
    weight: normalWeight,
    fillColor: opts.color || "#64748b",
    fillOpacity: 0.95,
  }).addTo(markerLayer);

  const hit = L.circleMarker([s.lat, s.lon], {
    renderer: stationRenderer,
    radius: STATION_HIT_RADIUS,
    stroke: false,
    fill: true,
    fillColor: "#ffffff",
    fillOpacity: 0.001,       // nyaris tak terlihat, tetap menerima klik
    bubblingMouseEvents: false, // jangan diteruskan ke map (readout langsung tertutup)
  });

  hit.bindTooltip(opts.tooltip, {
    direction: "top", offset: [0, -4], opacity: 0.96, className: "stn-tooltip",
  });
  hit.on("click", () => selectStation(s.id, false));
  hit.on("mouseover", () => {
    dot.setStyle({ radius: normalRadius + 2.2, weight: normalWeight + 0.8 });
  });
  hit.on("mouseout", () => {
    dot.setStyle({ radius: normalRadius, weight: normalWeight });
  });
  hit.addTo(markerLayer);

  return dot;
}

/* Legenda angin ditempatkan tepat di atas kartu legenda (bukan menimpanya),
   karena keduanya ada di sisi kanan-bawah peta. */
function positionWindLegend() {
  if (els.windLegend.hidden) return;
  const h = els.legend.getBoundingClientRect().height;
  els.windLegend.style.bottom = `${Math.round(h + 56)}px`;
}

function paintMarkers(data) {
  markerLayer.clearLayers();
  const isCat = !!data.categorical;
  const meta = varMeta(state.var);
  const { min, max } = isCat ? { min: 0, max: 1 } : data.legend;

  state.stations.forEach((s) => {
    const value = data.values[s.id];
    if (isCat) {
      if (!value) return;
      const color = (state.conditionColors || {})[value] || "#64748b";
      stationSymbol(s, {
        color,
        tooltip: `<div class="stn-tip"><b>${s.name}</b><br>
          <span style="color:#94a3b8">${s.region}</span><br>
          <span class="tip-val" style="color:${color}">${value}</span></div>`,
      });
      return;
    }
    if (value === null || value === undefined || !Number.isFinite(value)) return;

    const color = colorAt(meta.ramp, value, min, max);
    stationSymbol(s, {
      color,
      tooltip: `<div class="stn-tip"><b>${s.name}</b><br>
        <span style="color:#94a3b8">${s.region}</span><br>
        <span class="tip-val" style="color:${color}">${num(value, 1)}${meta.unit ? " " + meta.unit : ""}</span></div>`,
    });
  });
}

function paintWind(data) {
  windLayer.clearLayers();
  const show = state.var === "ff_avg";
  els.windLegend.hidden = !show;
  if (show) positionWindLegend();
  if (!show) return;

  state.stations.forEach((s) => {
    const deg = data.dirs[s.id];
    if (deg === null || deg === undefined || !Number.isFinite(deg)) return;
    const icon = L.divIcon({
      className: "wind-arrow",
      iconSize: [18, 18],
      iconAnchor: [9, 9],
      html: `<svg viewBox="0 0 24 24" width="18" height="18"
              style="transform: rotate(${deg + 180}deg)">
              <path d="M12 3v16M12 3l-4.5 5M12 3l4.5 5" fill="none"
                    stroke="currentColor" stroke-width="2.2"
                    stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    });
    L.marker([s.lat + 0.32, s.lon], { icon, interactive: false }).addTo(windLayer);
  });
}

/* ══════════ STATION SELECTION ══════════ */
function selectStation(id, openPanel = true) {
  state.selectedId = id;

  const s = state.stations.find((x) => x.id === id);
  if (!s) return;

  els.stName.textContent = s.name;
  els.stRegion.textContent = `${s.region} · ${s.province}`;

  map.flyTo([s.lat, s.lon], Math.max(map.getZoom(), 6), { duration: 0.6 });

  els.readout.hidden = false;
  paintReadout(id);

  if (openPanel) {
    els.stage.classList.add("with-panel");
    loadStationPanel(id);
  } else if (els.stage.classList.contains("with-panel")) {
    loadStationPanel(id);
  }

  if (state.var === "arah") {
    renderDirectionLayer(state.dates[state.dateIdx]);
    return;
  }

  if (state.layerMeta) {
    paintMarkers(state.layerMeta);
    paintWind(state.layerMeta);
  }
}

async function renderDirectionLayer(iso) {
  els.legendMode.textContent = isForecastDate(iso) ? "prakiraan" : "observasi";
  els.legendLabel.textContent = "Arah mata angin";
  els.legendBar.style.display = "none";
  els.legendTicks.style.display = "block";
  markerLayer.clearLayers();
  windLayer.clearLayers();
  els.windLegend.hidden = false;   // tombol toggle partikel ada di sini
  positionWindLegend();

  let data = null;
  try {
    const res = await fetch(`/api/dirs?date=${iso}`);
    if (res.ok) data = await res.json();
  } catch (e) {
    console.error(e);
  }

  if (!data) {
    els.legendTicks.innerHTML = `<div class="cat-row"><span></span><span class="cat-name">Gagal memuat arah angin.</span></div>`;
    return;
  }

  state.dirRows = data.dirs || [];
  els.legendTicks.innerHTML = renderCardinalLegend(data.counts || {});
  positionWindLegend();

  // Kompas statis di tiap stasiun justru meramaikan peta di atas animasi
  // partikel, jadi cukup TITIK halus sebagai jangkar visual per stasiun.
  const byId = new Map(state.dirRows.map((r) => [r.id, r]));
  state.stations.forEach((s) => {
    const row = byId.get(s.id);
    if (!row) return;

    stationSymbol(s, {
      color: "#38bdf8",
      radius: 3.4,
      selectedRadius: 6,
      tooltip: `<div class="stn-tip"><b>${s.name}</b><br>
        <span style="color:#94a3b8">${s.region}</span><br>
        <span class="tip-val">${row.cardinal} · ${Math.round(row.deg)}°</span></div>`,
    });
  });

  if (state.selectedId != null) await paintReadout(state.selectedId);
}

function renderCardinalLegend(counts) {
  const order = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
  const full = {
    N: "Utara", NE: "Timur laut", E: "Timur", SE: "Tenggara",
    S: "Selatan", SW: "Barat daya", W: "Barat", NW: "Barat laut",
  };
  const present = order.filter((c) => counts[c]);
  if (!present.length) {
    return `<div class="cat-row"><span></span><span class="cat-name">Tidak ada data arah.</span></div>`;
  }
  return present.map((c, i) => `
    <div class="cat-row">
      <span class="cat-dot" style="background:${cardinalColor(i, present.length)}"></span>
      <span class="cat-name">${c}</span>
      <span class="cat-rule">${full[c]} · ${counts[c]}</span>
    </div>`).join("");
}

/* Warna arah pada roda kompas: biru -> ungu, supaya tiap kardinal terbedakan. */
function cardinalColor(i, n) {
  const hue = 198 + (n <= 1 ? 0 : (i / (n - 1)) * 75);
  return `hsl(${hue}, 78%, 62%)`;
}

async function paintReadout(id) {
  const s = state.stations.find((x) => x.id === id);
  if (!s) return;

  els.roName.textContent = s.name;
  els.roRegion.textContent = `${s.region} · ${s.province}`;

  const iso = state.dates[state.dateIdx];
  let snap = null;
  try {
    const res = await fetch(`/api/station/${id}/at?date=${iso}`);
    if (res.ok) snap = await res.json();
  } catch (e) {
    console.error(e);
  }

  const vals = (snap && snap.values) || {};
  const cond = (snap && snap.condition) || "Cerah";
  const cs = COND_STYLE[cond] || COND_STYLE["Cerah"];

  els.roCond.textContent = `${cs.icon} ${cond}`;
  els.roCond.style.background = cs.bg;
  els.roCond.style.color = cs.fg;

  const cells = state.variables.map((v) => ({
    key: v.key,
    k: v.label,
    v: num(vals[v.key], v.key === "RH_avg" || v.key === "ff_avg" ? 0 : 1),
    u: v.unit,
  }));
  const dirLabel = (snap && snap.direction) || "—";
  const dirDeg = vals.dir_deg;

  // Kompas kecil: arah angin lebih terbaca sebagai jarum daripada teks
  const compass = (dirDeg !== null && dirDeg !== undefined) ? `
    <svg class="ro-compass" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"
         style="transform: rotate(${dirDeg + 180}deg)">
      <path d="M12 3v16M12 3l-4.5 5M12 3l4.5 5" fill="none" stroke="currentColor"
            stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>` : "";

  // mode prakiraan: tampilkan rentang ketidakpastian dari backtest
  const isFc = !!(snap && snap.mode === "prakiraan");
  const unc = state.uncertainty && isFc ? uncertaintyFor(vals, snap.lead) : null;

  els.roGrid.innerHTML = cells.map((c) => {
    const spread = unc && unc[c.key] ? `<span class="ro-unc">±${num(unc[c.key], unc[c.key] >= 10 ? 0 : 1)}</span>` : "";
    return `
    <div class="ro-cell"><span class="k">${c.k}</span>
      <span class="v">${c.v}<small> ${c.u}</small>${spread}</span></div>`;
  }).join("") + `
    <div class="ro-cell"><span class="k">Arah angin</span>
      <span class="v">${compass} ${dirLabel}<small> ${dirDeg !== null && dirDeg !== undefined ? Math.round(dirDeg) + "°" : ""}</small></span></div>`;
}

/* Setengah-lebar pita untuk satu baris prakiraan, dari models/uncertainty.json */
function uncertaintyFor(vals, lead) {
  const u = state.uncertainty;
  if (!u || !u.variables || !lead) return null;
  const out = {};
  Object.keys(u.variables).forEach((k) => {
    const bands = u.variables[k].band || [];
    if (!bands.length) return;
    out[k] = bands[Math.min(Math.max(lead - 1, 0), bands.length - 1)];
  });
  return out;
}

function deriveCondition(rr, tx) {
  if (rr === null || rr === undefined || rr <= -998) return "Cerah";
  if (rr >= 20) return "Hujan Lebat";
  if (rr >= 0.5) return "Hujan Ringan";
  if (tx !== null && tx !== undefined && tx >= 33) return "Panas Terik";
  return "Cerah";
}

/* ══════════ PANEL / METEOGRAM ══════════ */
async function loadStationPanel(id) {
  const iso = state.dates[state.dateIdx];
  els.panelBody.innerHTML = `<div class="empty-state"><div class="loader-ring" style="width:26px;height:26px"></div><p>Menyiapkan meteogram…</p></div>`;

  try {
    const res = await fetch(`/api/station/${id}?date=${iso}&days=${state.mlHorizon}`);
    if (!res.ok) throw new Error("stasiun gagal dimuat");
    const data = await res.json();
    state.stationData = data;
    els.stName.textContent = data.station.name;
    els.stRegion.textContent = `${data.station.region} · ${data.station.province}`;
    paintPanel(data);
  } catch (err) {
    els.panelBody.innerHTML = `<div class="empty-state"><p>Gagal memuat data stasiun.</p></div>`;
    console.error(err);
  }
}

function paintPanel(data) {
  const fc = data.forecast || [];
  const hist = data.history || { dates: [], series: {} };
  if (!fc.length) {
    els.panelBody.innerHTML = `<div class="empty-state"><p>Tidak ada prakiraan tersedia.</p></div>`;
    return;
  }

  const todayIso = state.dates[state.dateIdx];

  // ── strip kartu harian ──
  const strip = fc.map((row) => {
    const cs = COND_STYLE[row.condition] || COND_STYLE["Cerah"];
    const d = parseDate(row.date);
    // Tandai kartu yang mewakili tanggal terpilih; jika tidak ada, hari pertama
    const hasSelected = fc.some((r) => r.date === todayIso);
    const isMarked = hasSelected ? row.date === todayIso : row.date === fc[0].date;
    // rentang hari itu, dari pita kalibrasi (bukan tebakan UI)
    const lo = row.lo && row.lo.Tavg, hi = row.hi && row.hi.Tavg;
    const range = (lo !== null && lo !== undefined && hi !== null && hi !== undefined)
      ? `<div class="r">${num(lo, 0)}–${num(hi, 0)}°</div>` : "";
    return `<div class="fc-card${isMarked ? " today" : ""}" title="${fmtLong(row.date)} · ${row.condition}">
        <div class="d">${DOW[d.getDay()]}</div>
        <div class="i">${cs.icon}</div>
        <div class="t" style="color:${cs.fg}">${num(row.Tavg, 0)}°</div>
        ${range}
      </div>`;
  }).join("");

  // ── rangkaian gabungan historis + prakiraan ──
  const histTailN = 14;
  const histDates = hist.dates.slice(-histTailN);
  const dates = [...histDates, ...fc.map((r) => r.date)];
  const splitIdx = histDates.length;

  const series = {
    Tavg: [...(hist.series.Tavg || []).slice(-histTailN), ...fc.map((r) => r.Tavg)],
    Tx: [...(hist.series.Tx || []).slice(-histTailN), ...fc.map((r) => r.Tx)],
    Tn: [...(hist.series.Tn || []).slice(-histTailN), ...fc.map((r) => r.Tn)],
    RR: [...(hist.series.RR || []).slice(-histTailN), ...fc.map((r) => r.RR)],
    RH_avg: [...(hist.series.RH_avg || []).slice(-histTailN), ...fc.map((r) => r.RH_avg)],
    ss: [...(hist.series.ss || []).slice(-histTailN), ...fc.map((r) => r.ss)],
    ff_avg: [...(hist.series.ff_avg || []).slice(-histTailN), ...fc.map((r) => r.ff_avg)],
  };

  // Pita ketidakpastian: null untuk bagian historis, angka untuk prakiraan
  const padNull = (arr) => [
    ...Array(histDates.length).fill(null),
    ...fc.map((r) => (arr(r) ?? null)),
  ];
  const bands = {
    Tavg: [padNull((r) => r.lo && r.lo.Tavg), padNull((r) => r.hi && r.hi.Tavg)],
    Tx: [padNull((r) => r.lo && r.lo.Tx), padNull((r) => r.hi && r.hi.Tx)],
    Tn: [padNull((r) => r.lo && r.lo.Tn), padNull((r) => r.hi && r.hi.Tn)],
    RR: [padNull((r) => r.lo && r.lo.RR), padNull((r) => r.hi && r.hi.RR)],
    RH_avg: [padNull((r) => r.lo && r.lo.RH_avg), padNull((r) => r.hi && r.hi.RH_avg)],
    ss: [padNull((r) => r.lo && r.lo.ss), padNull((r) => r.hi && r.hi.ss)],
    ff_avg: [padNull((r) => r.lo && r.lo.ff_avg), padNull((r) => r.hi && r.hi.ff_avg)],
  };
  const hasBands = fc.some((r) => r.hi && Object.keys(r.hi).length);

  const avgT = fc.reduce((a, r) => a + r.Tavg, 0) / fc.length;
  const sumRR = fc.reduce((a, r) => a + r.RR, 0);
  const maxTx = Math.max(...fc.map((r) => r.Tx));
  const rainyDays = fc.filter((r) => r.RR >= 0.5).length;

  const condCount = {};
  fc.forEach((r) => { condCount[r.condition] = (condCount[r.condition] || 0) + 1; });
  const condPills = state.conditions
    .filter((c) => condCount[c])
    .map((c) => {
      const cs = COND_STYLE[c];
      return `<span class="cond-pill" style="background:${cs.bg};color:${cs.fg}">${cs.icon} ${c} · ${condCount[c]}h</span>`;
    }).join("");

  els.panelBody.innerHTML = `
    <div class="plain-card">
      <div class="plain-head">
        <span class="plain-tag">INTINYA</span>
        <button class="plain-help" id="plain-help" title="Buka panduan membaca">Cara baca ⓘ</button>
      </div>
      <p>${plainSummary(fc, data.station.name)}</p>
      <p class="plain-sub">Hasil model dari data BMKG 2010–2020, bukan ramalan resmi untuk hari ini.</p>
    </div>

    <div class="fc-strip">${strip}</div>
    <p class="fc-note">Prakiraan dihentikan pada <b>${state.mlHorizon} hari</b>: makin jauh, hasilnya makin mirip menebak rata-rata. Untuk pola sampai 3 tahun, lihat proyeksi musiman di bawah.</p>

    <div class="stat-row">
      <div class="stat-box"><span class="k">Rata-rata suhu</span><span class="v">${num(avgT, 1)}<small> °C</small></span></div>
      <div class="stat-box"><span class="k">Total hujan</span><span class="v">${num(sumRR, 0)}<small> mm</small></span></div>
      <div class="stat-box"><span class="k">Suhu maks</span><span class="v">${num(maxTx, 1)}<small> °C</small></span></div>
      <div class="stat-box"><span class="k">Hari hujan</span><span class="v">${rainyDays}<small> / ${fc.length}</small></span></div>
    </div>

    <div class="chart-block">
      <h3>Suhu <span class="u">°C · garis putus = batas observasi${hasBands ? " · pita = ketidakpastian" : ""}</span></h3>
      ${lineChart(dates, [
        { values: series.Tx, color: "#f97316", label: "Tx" },
        { values: series.Tavg, color: "#fbbf24", label: "Tavg" },
        { values: series.Tn, color: "#38bdf8", label: "Tn" },
      ], splitIdx, {
        yMin: Math.min(...series.Tn.filter(Number.isFinite), ...bands.Tavg[0].filter(Number.isFinite)),
        yMax: Math.max(...series.Tx.filter(Number.isFinite), ...bands.Tavg[1].filter(Number.isFinite)),
        // Pita mengikuti Tavg (garis utama), bukan selubung Tn..Tx: rentang
        // Tn..Tx adalah sebaran harian, bukan ketidakpastian prakiraan.
        loVals: bands.Tavg[0],
        hiVals: bands.Tavg[1],
        bandColor: "#fbbf24",
      })}
    </div>

    <div class="chart-block">
      <h3>Curah hujan <span class="u">mm/hari${hasBands ? " · pita = ketidakpastian" : ""}</span></h3>
      ${barChart(dates, series.RR, splitIdx, {
        loVals: bands.RR[0],
        hiVals: bands.RR[1],
        bandColor: "#a78bfa",
      })}
    </div>

    <div class="chart-block">
      <h3>Kelembapan <span class="u">%</span></h3>
      ${areaChart(dates, series.RH_avg, splitIdx, { color: "#22d3ee", yMin: 40, yMax: 100, pad: false })}
    </div>

    <div class="chart-block">
      <h3>Kecepatan angin &amp; penyinaran <span class="u">m/s · jam</span></h3>
      ${lineChart(dates, [
        { values: series.ff_avg, color: "#a3e635", label: "Angin" },
        { values: series.ss, color: "#fde68a", label: "Penyinaran" },
      ], splitIdx, {})}
    </div>

    <div class="chart-block">
      <h3>Kondisi dominan</h3>
      <div class="cond-legend">${condPills || '<span class="cond-pill">—</span>'}</div>
    </div>

    <div class="seasonal-block">
      <div class="seasonal-head">
        <h3>Proyeksi musiman <span class="u">mingguan</span></h3>
        <div class="seasonal-seg" id="seasonal-years">
          ${[1, 2, 3].map((y) =>
            `<button data-years="${y}" class="${state.seasonalYears === y ? "active" : ""}">${y} thn</button>`
          ).join("")}
        </div>
      </div>
      <p class="seasonal-note">Rata-rata pola 2010–2020. Bukan prakiraan harian; pita = rentang P10–P90 antar-tahun.</p>
      <div id="seasonal-body" class="seasonal-body">
        <div class="seasonal-loading"><div class="loader-ring"></div><span>Menghitung proyeksi mingguan…</span></div>
      </div>
    </div>
  `;

  const help = $("plain-help");
  if (help) help.addEventListener("click", openGuide);
  wireSeasonal(data.station.id);
}

/* ══════════ PROYEKSI MUSIMAN (1–3 TAHUN, MINGGUAN) ══════════ */
function wireSeasonal(sid) {
  const seg = $("seasonal-years");
  if (!seg) return;
  seg.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.seasonalYears = Number(btn.dataset.years);
      seg.querySelectorAll("button").forEach((b) =>
        b.classList.toggle("active", b === btn));
      loadSeasonal(sid, state.seasonalYears);
    });
  });
  loadSeasonal(sid, state.seasonalYears);
}

async function loadSeasonal(sid, years) {
  const body = $("seasonal-body");
  if (!body) return;

  const key = `${sid}:${years}`;
  if (state.seasonalCache[key]) {
    paintSeasonal(state.seasonalCache[key]);
    return;
  }

  body.innerHTML = `<div class="seasonal-loading"><div class="loader-ring"></div><span>Menghitung proyeksi mingguan…</span></div>`;
  const token = ++state.seasonalToken;
  try {
    const res = await fetch(`/api/station/${sid}/seasonal?years=${years}`);
    if (!res.ok) throw new Error("proyeksi musiman gagal dimuat");
    const data = await res.json();
    state.seasonalCache[key] = data;
    if (token === state.seasonalToken && state.selectedId === sid) paintSeasonal(data);
  } catch (err) {
    if (token === state.seasonalToken) {
      body.innerHTML = `<div class="empty-state"><p>Gagal memuat proyeksi musiman.</p></div>`;
    }
    console.error(err);
  }
}

function paintSeasonal(data) {
  const body = $("seasonal-body");
  if (!body) return;

  const weeks = data.weeks || [];
  if (!weeks.length) {
    body.innerHTML = `<div class="empty-state"><p>Proyeksi tidak tersedia.</p></div>`;
    return;
  }

  const dates = weeks.map((w) => w.start);
  const series = {
    Tavg: weeks.map((w) => w.Tavg),
    Tx: weeks.map((w) => w.Tx),
    Tn: weeks.map((w) => w.Tn),
    RR: weeks.map((w) => w.RR),
  };
  const band = (key) => weeks.map((w) => (w.lo ? w.lo[key] : null));
  const bandHi = (key) => weeks.map((w) => (w.hi ? w.hi[key] : null));
  const loT = band("Tavg"), hiT = bandHi("Tavg");
  const loRR = band("RR"), hiRR = bandHi("RR");

  const years = data.years || 1;
  const avg = (arr) => {
    const vals = arr.filter(Number.isFinite);
    return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : NaN;
  };
  const sum = (arr) => arr.reduce((a, b) => a + (Number.isFinite(b) ? b : 0), 0);

  const avgT = avg(series.Tavg);
  const sumRR = sum(series.RR);
  const rainDays = weeks.reduce((a, w) => a + (w.rain_days || 0), 0);
  const avgRH = avg(weeks.map((w) => w.RH_avg));
  const tVals = [...series.Tavg, ...series.Tx, ...series.Tn, ...loT, ...hiT]
    .filter(Number.isFinite);

  body.innerHTML = `
    <div class="stat-row seasonal-stats">
      <div class="stat-box"><span class="k">Rata-rata suhu</span><span class="v">${num(avgT, 1)}<small> °C</small></span></div>
      <div class="stat-box"><span class="k">Hujan / tahun</span><span class="v">${num(sumRR / years, 0)}<small> mm</small></span></div>
      <div class="stat-box"><span class="k">Hari hujan / tahun</span><span class="v">${num(rainDays / years, 0)}<small> hari</small></span></div>
      <div class="stat-box"><span class="k">Kelembapan</span><span class="v">${num(avgRH, 0)}<small> %</small></span></div>
    </div>

    <div class="chart-block seasonal-chart">
      <h3>Suhu mingguan <span class="u">°C · ${data.start} – ${data.end}</span></h3>
      ${lineChart(dates, [
        { values: series.Tx, color: "#f97316", label: "Tx" },
        { values: series.Tavg, color: "#fbbf24", label: "Tavg" },
        { values: series.Tn, color: "#38bdf8", label: "Tn" },
      ], 0, {
        yMin: Math.min(...tVals),
        yMax: Math.max(...tVals),
        loVals: loT,
        hiVals: hiT,
        bandColor: "#fbbf24",
      })}
    </div>

    <div class="chart-block seasonal-chart">
      <h3>Curah hujan mingguan <span class="u">mm/minggu · pita P10–P90</span></h3>
      ${barChart(dates, series.RR, 0, {
        loVals: loRR,
        hiVals: hiRR,
        bandColor: "#a78bfa",
      })}
    </div>
  `;
}

/* ══════════ MINI CHART (SVG) ══════════ */
const CHART_W = 356, CHART_H = 112;
const PAD_L = 34, PAD_R = 8, PAD_T = 8, PAD_B = 26;

function chartScaffold(n, opts) {
  const innerW = CHART_W - PAD_L - PAD_R;
  const innerH = CHART_H - PAD_T - PAD_B;
  const x = (i) => PAD_L + (n <= 1 ? innerW / 2 : (innerW * i) / (n - 1));

  const all = (opts.flatValues || []).filter((v) => Number.isFinite(v));
  let yMin = opts.yMin !== undefined ? opts.yMin : Math.min(...all);
  let yMax = opts.yMax !== undefined ? opts.yMax : Math.max(...all);
  if (!Number.isFinite(yMin)) yMin = 0;
  if (!Number.isFinite(yMax) || yMax <= yMin) yMax = yMin + 1;

  // Padding vertikal opsional (grafik batang tidak perlu padding)
  if (opts.pad !== false) {
    const padY = (yMax - yMin) * 0.1;
    yMin -= padY; yMax += padY;
    if (opts.clampMin !== undefined) yMin = Math.max(opts.clampMin, yMin);
  }

  const y = (v) => PAD_T + innerH - ((v - yMin) / (yMax - yMin)) * innerH;
  return { x, y, yMin, yMax, innerW, innerH };
}

function fmtAxis(v) {
  const a = Math.abs(v);
  if (a >= 100) return v.toFixed(0);
  if (a >= 10) return v.toFixed(0);
  if (a >= 1) return v.toFixed(1);
  return v.toFixed(1);
}

function gridLines(sc, ticks = 3) {
  let out = "";
  for (let i = 0; i < ticks; i++) {
    const v = sc.yMin + ((sc.yMax - sc.yMin) * i) / (ticks - 1);
    const yy = sc.y(v);
    out += `<line x1="${PAD_L}" y1="${yy.toFixed(1)}" x2="${CHART_W - PAD_R}" y2="${yy.toFixed(1)}"
             stroke="rgba(148,163,184,0.12)" stroke-width="1"/>`;
    out += `<text x="${PAD_L - 5}" y="${(yy + 3).toFixed(1)}" text-anchor="end"
             font-size="8.5" fill="#64748b">${fmtAxis(v)}</text>`;
  }
  return out;
}

function dateLabels(dates, sc, splitIdx) {
  if (!dates.length) return "";
  const n = dates.length;
  const longSpan = n > 60;     // deret mingguan 1-3 tahun
  const marks = [];
  if (longSpan) {
    const steps = 5;
    for (let k = 0; k < steps; k++) marks.push(Math.round(((n - 1) * k) / (steps - 1)));
  } else {
    marks.push(0, Math.floor(n / 2), n - 1);
  }
  return marks.map((i) => {
    const iso = dates[i];
    if (!iso) return "";
    const d = parseDate(iso);
    const px = sc.x(i);
    const anchor = i === 0 ? "start" : (i === n - 1 ? "end" : "middle");
    const fc = isForecastDate(iso);
    const label = longSpan
      ? `${d.getDate()} ${MON[d.getMonth()]} '${String(d.getFullYear()).slice(2)}`
      : `${d.getDate()} ${MON[d.getMonth()]}`;
    return `<text x="${px.toFixed(1)}" y="${CHART_H - 6}" text-anchor="${anchor}"
              font-size="8" fill="${fc ? "#a78bfa" : "#64748b"}">${label}</text>`;
  }).join("");
}

function splitMarker(sc, splitIdx, n) {
  if (splitIdx <= 0 || splitIdx >= n) return "";
  const x = PAD_L + ((CHART_W - PAD_L - PAD_R) * (splitIdx - 0.5)) / (n - 1);
  return `<line x1="${x.toFixed(1)}" y1="${PAD_T}" x2="${x.toFixed(1)}" y2="${CHART_H - PAD_B}"
           stroke="rgba(255,90,95,0.55)" stroke-width="1" stroke-dasharray="3 3"/>`;
}

function lineChart(dates, sets, splitIdx, opts) {
  const n = dates.length;
  const flatValues = sets.flatMap((s) => s.values);
  // Sertakan batas pita dalam skala Y agar pita tidak terpotong tepi grafik
  if (opts.loVals) flatValues.push(...opts.loVals.filter(Number.isFinite));
  if (opts.hiVals) flatValues.push(...opts.hiVals.filter(Number.isFinite));
  const sc = chartScaffold(n, { ...opts, flatValues });

  // Pita ketidakpastian (hanya pada bagian prakiraan)
  const band = opts.loVals && opts.hiVals
    ? bandPath(sc, opts.loVals, opts.hiVals, splitIdx, opts.bandColor || "#a78bfa")
    : "";

  let paths = "";
  sets.forEach((s) => {
    const segs = [[], []];
    s.values.forEach((v, i) => {
      if (!Number.isFinite(v)) return;
      segs[i < splitIdx ? 0 : 1].push([sc.x(i), sc.y(v)]);
    });
    segs.forEach((pts, si) => {
      if (pts.length < 2) return;
      const d = pts.map((p, k) => `${k ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
      paths += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="1.8"
                 stroke-linecap="round" stroke-linejoin="round"
                 ${si === 1 ? 'stroke-dasharray="4 3"' : ""}/>`;
    });
  });

  const legend = sets.map((s, i) =>
    `<g transform="translate(${PAD_L + i * 62},${PAD_T + 3})">
        <line x1="0" y1="-3" x2="9" y2="-3" stroke="${s.color}" stroke-width="2"/>
        <text x="12" y="0" font-size="8" fill="#94a3b8">${s.label}</text>
     </g>`).join("");

  return `<svg viewBox="0 0 ${CHART_W} ${CHART_H}" role="img" aria-label="grafik garis">
    ${gridLines(sc)}${band}${splitMarker(sc, splitIdx, n)}${paths}
    ${dateLabels(dates, sc, splitIdx)}${legend}
  </svg>`;
}

/* Jalur pita: batas atas maju, batas bawah mundur -> satu poligon tertutup.
   Hanya digambar pada segmen prakiraan (i >= splitIdx). */
function bandPath(sc, loVals, hiVals, splitIdx, color) {
  const pts = [];
  for (let i = splitIdx; i < hiVals.length; i++) {
    const hi = hiVals[i], lo = loVals[i];
    if (!Number.isFinite(hi) || !Number.isFinite(lo)) continue;
    pts.push({ i, lo, hi });
  }
  if (pts.length < 2) return "";

  const top = pts.map((p) => `${sc.x(p.i).toFixed(1)},${sc.y(p.hi).toFixed(1)}`);
  const bottom = pts.slice().reverse()
    .map((p) => `${sc.x(p.i).toFixed(1)},${sc.y(p.lo).toFixed(1)}`);
  const d = `M${top[0]} L${top.slice(1).join(" L")} L${bottom.join(" L")} Z`;

  return `<path d="${d}" fill="${color}" fill-opacity="0.16" stroke="none"/>`;
}

function areaChart(dates, values, splitIdx, opts) {
  const n = dates.length;
  const sc = chartScaffold(n, { ...opts, flatValues: values });
  const pts = values.map((v, i) => Number.isFinite(v) ? [sc.x(i), sc.y(v)] : null).filter(Boolean);
  if (pts.length < 2) return `<svg viewBox="0 0 ${CHART_W} ${CHART_H}"></svg>`;

  const line = pts.map((p, k) => `${k ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const area = `${line} L${pts[pts.length - 1][0].toFixed(1)},${CHART_H - PAD_B} L${pts[0][0].toFixed(1)},${CHART_H - PAD_B} Z`;
  const gid = `ag_${Math.random().toString(36).slice(2, 8)}`;

  return `<svg viewBox="0 0 ${CHART_W} ${CHART_H}" role="img" aria-label="grafik area">
    <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${opts.color}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="${opts.color}" stop-opacity="0.03"/>
    </linearGradient></defs>
    ${gridLines(sc)}${splitMarker(sc, splitIdx, n)}
    <path d="${area}" fill="url(#${gid})"/>
    <path d="${line}" fill="none" stroke="${opts.color}" stroke-width="1.8" stroke-linejoin="round"/>
    ${dateLabels(dates, sc, splitIdx)}
  </svg>`;
}

function barChart(dates, values, splitIdx, opts) {
  const n = dates.length;
  opts = opts || {};
  const maxV = Math.max(
    ...values.filter(Number.isFinite),
    ...((opts.hiVals || []).filter(Number.isFinite)),
    1
  );
  const sc = chartScaffold(n, { flatValues: [0, maxV], yMin: 0, yMax: maxV, pad: false });
  const innerW = CHART_W - PAD_L - PAD_R;
  const bw = Math.max(2.5, (innerW / n) * 0.62);

  // Pita ketidakpastian untuk hari prakiraan: garis mendatar hi & lo
  let band = "";
  if (opts.loVals && opts.hiVals) {
    band = bandPath(sc, opts.loVals, opts.hiVals, splitIdx, opts.bandColor || "#a78bfa");
  }

  let bars = "";
  values.forEach((v, i) => {
    if (!Number.isFinite(v)) return;
    const x = sc.x(i) - bw / 2;
    const y = sc.y(v);
    const h = Math.max(0.8, CHART_H - PAD_B - y);
    const color = i < splitIdx ? "rgba(56,189,248,0.75)" : "rgba(168,85,247,0.85)";
    bars += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}"
              rx="1.6" fill="${color}"/>`;
  });

  return `<svg viewBox="0 0 ${CHART_W} ${CHART_H}" role="img" aria-label="grafik batang">
    ${gridLines(sc)}${band}${splitMarker(sc, splitIdx, n)}${bars}
    ${dateLabels(dates, sc, splitIdx)}
  </svg>`;
}

/* ══════════ SEARCH ══════════ */
let searchTimer = null;

els.search.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(runSearch, 130);
});
els.search.addEventListener("focus", () => { if (els.search.value.trim()) runSearch(); });

document.addEventListener("click", (e) => {
  if (!e.target.closest(".search-wrap")) els.searchResults.hidden = true;
});

function runSearch() {
  const q = els.search.value.trim().toLowerCase();
  if (!q) { els.searchResults.hidden = true; return; }

  const hits = state.stations
    .filter((s) =>
      s.name.toLowerCase().includes(q) ||
      s.region.toLowerCase().includes(q) ||
      s.province.toLowerCase().includes(q))
    .slice(0, 12);

  els.searchResults.innerHTML = hits.length
    ? hits.map((s) => `<button data-id="${s.id}">
        <div><div class="sr-name">${s.name}</div>
        <div class="sr-region">${s.region} · ${s.province}</div></div></button>`).join("")
    : `<div class="sr-empty">Tidak ada stasiun cocok.</div>`;

  els.searchResults.hidden = false;

  els.searchResults.querySelectorAll("button").forEach((b) => {
    b.addEventListener("click", () => {
      els.searchResults.hidden = true;
      els.search.value = "";
      selectStation(Number(b.dataset.id), true);
    });
  });
}

/* ══════════ MODAL: PANDUAN & METRIK ══════════ */
function openGuide() {
  els.modalTitle.textContent = "Cara membaca IntipCuaca";
  els.modalBody.innerHTML = GUIDE_HTML;
  els.modal.hidden = false;
}

async function openMetrics() {
  els.modalTitle.textContent = "Performa model";
  els.modal.hidden = false;
  if (state.metrics) { paintMetrics(); return; }

  els.modalBody.innerHTML = `<p class="metric-note">Memuat…</p>`;
  try {
    const res = await fetch("/api/metrics");
    state.metrics = await res.json();
    paintMetrics();
  } catch (e) {
    els.modalBody.innerHTML = `<p class="metric-note">Gagal memuat metrik.</p>`;
  }
}

function paintMetrics() {
  const m = state.metrics;
  if (!m || !m.main_model) {
    els.modalBody.innerHTML = `<p class="metric-note">Metrik belum tersedia. Jalankan <code>python -m weather.train</code>.</p>`;
    return;
  }

  const rows = [];
  const labelOf = {
    Tavg: "Suhu rata-rata (Tavg)", Tx: "Suhu maksimum (Tx)", Tn: "Suhu minimum (Tn)",
    RR: "Curah hujan (RR)", RH_avg: "Kelembapan (RH)", ss: "Penyinaran (ss)",
    ff_avg: "Kecepatan angin (ff)",
  };
  const unitOf = {
    Tavg: "°C", Tx: "°C", Tn: "°C", RR: "mm", RH_avg: "%", ss: "jam", ff_avg: "m/s",
  };

  const push = (tgt, obj, model) => {
    rows.push(`<tr>
      <td>${labelOf[tgt] || tgt}</td>
      <td class="num">${num(obj.mae, 2)}</td>
      <td class="num">${num(obj.r2, 3)}</td>
      <td class="num">${unitOf[tgt] || ""}</td>
      <td style="color:#64748b;font-size:10.5px">${model}</td>
    </tr>`);
  };

  ["Tavg", "Tx", "Tn", "RR"].forEach((t) => {
    if (m.main_model.targets[t]) push(t, m.main_model.targets[t], "utama");
  });
  if (m.aux_model) {
    ["RH_avg", "ss", "ff_avg"].forEach((t) => {
      if (m.aux_model.targets[t]) push(t, m.aux_model.targets[t], "tambahan");
    });
  }

  const cm = m.condition && m.condition.confusion_matrix;
  const labels = (m.condition && m.condition.labels) || [];
  let cmHtml = "";
  if (cm && cm.length) {
    const maxCell = Math.max(...cm.flat(), 1);
    cmHtml = `<div class="cm-wrap"><h3>Matriks konfusi kondisi cuaca</h3>
      <div class="cm-grid">
        <div></div>${labels.map((l) => `<div class="cm-h">${l}</div>`).join("")}
        ${cm.map((row, i) => `
          <div class="cm-row-h">${labels[i]}</div>
          ${row.map((v) => {
            const a = Math.pow(v / maxCell, 0.6);
            return `<div class="cm-cell" style="background:rgba(56,189,248,${(0.08 + a * 0.62).toFixed(2)});
                     color:${a > 0.45 ? "#0b1220" : "#cbd5e1"}">${v}</div>`;
          }).join("")}`).join("")}
      </div></div>`;
  }

  els.modalBody.innerHTML = `
    <table class="metric-table">
      <thead><tr>
        <th>Variabel</th><th class="num">MAE</th><th class="num">R²</th>
        <th class="num">Satuan</th><th>Model</th>
      </tr></thead>
      <tbody>${rows.join("")}</tbody>
    </table>
    ${cmHtml}
    <p class="metric-note">
      Diuji pada 20% data terakhir (split temporal): ${m.main_model.test_start} – ${m.main_model.test_end}.
      Akurasi derivasi kondisi cuaca (ambang BMKG):
      <b style="color:#e8eef7">${(m.condition.accuracy * 100).toFixed(1)}%</b>.
      Dataset: ${m.dataset.rows.toLocaleString("id-ID")} baris, ${m.dataset.stations} stasiun,
      ${m.dataset.start} – ${m.dataset.end}.
    </p>`;
}

/* ══════════ EVENTS ══════════ */
$("btn-guide").addEventListener("click", openGuide);
$("btn-metrics").addEventListener("click", openMetrics);
$("modal-close").addEventListener("click", () => { els.modal.hidden = true; });
els.modal.addEventListener("click", (e) => { if (e.target === els.modal) els.modal.hidden = true; });
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { els.modal.hidden = true; els.searchResults.hidden = true; }
  if (e.target.tagName === "INPUT") return;
  if (e.key === "ArrowLeft") step(-1);
  if (e.key === "ArrowRight") step(1);
  if (e.key === " ") { e.preventDefault(); togglePlay(); }
});

$("readout-close").addEventListener("click", () => {
  els.readout.hidden = true;
  state.selectedId = null;
  els.stage.classList.remove("with-panel");
  if (state.layerMeta) { paintMarkers(state.layerMeta); paintWind(state.layerMeta); }
});

$("ro-detail").addEventListener("click", () => {
  if (state.selectedId == null) return;
  els.stage.classList.add("with-panel");
  loadStationPanel(state.selectedId);
});

$("btn-close-panel").addEventListener("click", () => {
  els.stage.classList.remove("with-panel");
});

map.on("click", () => {
  els.readout.hidden = true;
});

boot();
