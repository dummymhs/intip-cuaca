/* ══════════════════════════════════════════════════════════════
   Animasi partikel angin ala Windy.

   Partikel digambar di canvas yang menempel di atas peta, lalu
   bergerak mengikuti medan angin hasil interpolasi IDW dari
   stasiun-stasiun. Trail khas Windy dicapai dengan memudarkan
   kanvas (fillRect ber-alpha) tiap frame, bukan menghapus total.

   Data arah memakai derajat METEOROLOGI (arah asal angin), jadi
   partikel bergerak ke arah deg + 180.
   ══════════════════════════════════════════════════════════════ */
"use strict";

const WIND_DEG2RAD = Math.PI / 180;
const WIND_RAD2DEG = 180 / Math.PI;

/* ════════════════ MEDAN ANGIN (IDW antar stasiun) ════════════════ */
function makeWindField(stations, rows) {
  const pts = [];
  for (let i = 0; i < rows.length; i++) {
    const s = stationById(rows[i].id);
    if (!s) continue;
    pts.push({ lat: s.lat, lon: s.lon, deg: rows[i].deg, spd: rows[i].spd || 2.0 });
  }
  if (pts.length < 2) return null;

  return {
    pts: pts,
    sample: function (lat, lon) {
      let sw = 0, cs = 0, sn = 0, sv = 0;
      for (let i = 0; i < pts.length; i++) {
        const p = pts[i];
        let dlon = p.lon - lon;
        if (dlon > 180) dlon -= 360;
        if (dlon < -180) dlon += 360;
        const dlat = p.lat - lat;
        const d2 = dlat * dlat + dlon * dlon;
        const w = 1 / (d2 + 0.25);          // 0.25 = pemulus, cegah pembagian nol
        sw += w;
        cs += w * Math.cos(p.deg * WIND_DEG2RAD);
        sn += w * Math.sin(p.deg * WIND_DEG2RAD);
        sv += w * p.spd;
      }
      // rata-rata sudut sirkular dengan konvensi meteorologi:
      // komponen utara = cos(deg), komponen timur = sin(deg)
      const north = cs / sw;
      const east = sn / sw;
      const ang = (Math.atan2(east, north) * WIND_RAD2DEG + 360) % 360;
      return { deg: ang, spd: sv / sw };
    },
  };
}

/* ════════════════ ANIMASI PARTIKEL ════════════════ */
const windAnim = {
  canvas: null,
  ctx: null,
  field: null,
  particles: [],
  running: false,
  rafId: null,
  // trail halus: fade cukup kuat agar jejak pendek dan tidak menutupi peta
  fade: "rgba(10, 16, 24, 0.30)",
  color: "rgba(235, 245, 255, 0.9)",
  maxAge: 60,          // umur partikel dalam frame
  count: 900,          // jumlah partikel aktif
  speedScale: 0.55,    // konversi m/s -> piksel per frame
};

function windCanvasInit() {
  if (windAnim.canvas) return;
  const wrap = document.querySelector(".map-wrap");
  const c = document.createElement("canvas");
  c.className = "wind-canvas";
  c.setAttribute("aria-hidden", "true");
  wrap.appendChild(c);
  windAnim.canvas = c;
  windAnim.ctx = c.getContext("2d");
  resizeWindCanvas();
  map.on("resize zoomend moveend", resizeWindCanvas);
  map.on("zoomstart movestart", windClearCanvas);
}

function resizeWindCanvas() {
  const wrap = document.querySelector(".map-wrap");
  const c = windAnim.canvas;
  if (!c || !wrap) return;
  const r = wrap.getBoundingClientRect();
  c.width = Math.max(1, Math.round(r.width));
  c.height = Math.max(1, Math.round(r.height));
  c.style.width = r.width + "px";
  c.style.height = r.height + "px";
  windClearCanvas();
}

function windClearCanvas() {
  if (windAnim.ctx && windAnim.canvas) {
    windAnim.ctx.clearRect(0, 0, windAnim.canvas.width, windAnim.canvas.height);
  }
}

function windSpawnParticle() {
  // lahir di titik acak pada viewport peta
  const size = map.getSize();
  return {
    x: Math.random() * size.x,
    y: Math.random() * size.y,
    age: Math.floor(Math.random() * windAnim.maxAge),
  };
}

function windSetField(rows) {
  windAnim.field = makeWindField(state.stations, rows);
  windAnim.particles = [];
  if (windAnim.field) {
    for (let i = 0; i < windAnim.count; i++) windAnim.particles.push(windSpawnParticle());
  }
  windClearCanvas();
}

/* Screen -> lat/lon -> sample angin -> geser partikel */
function windStep() {
  const ctx = windAnim.ctx;
  const c = windAnim.canvas;
  if (!ctx || !windAnim.field) return;

  // pudarkan frame sebelumnya -> jejak (trail). destination-out mengurangi
  // alpha sehingga peta di bawahnya tetap terlihat, bukan tertutup kabut.
  ctx.globalCompositeOperation = "destination-out";
  ctx.fillStyle = "rgba(0, 0, 0, 0.28)";
  ctx.fillRect(0, 0, c.width, c.height);

  ctx.globalCompositeOperation = "source-over";
  ctx.strokeStyle = windAnim.color;
  ctx.lineWidth = 1.1;
  ctx.beginPath();

  const size = map.getSize();
  const field = windAnim.field;

  for (let i = 0; i < windAnim.particles.length; i++) {
    const p = windAnim.particles[i];

    const ll = map.containerPointToLatLng([p.x, p.y]);
    const w = field.sample(ll.lat, ll.lng);

    // Derajat meteorologi (asal angin) -> vektor layar.
    // Angin bertiup KE arah (deg + 180). Proyeksi geografis:
    //   timur = +x layar, utara = -y layar (sumbu Y layar menghadap bawah)
    //   vektor timur = sin(moveDeg), vektor utara = cos(moveDeg)
    const moveDeg = w.deg + 180;
    const rad = moveDeg * WIND_DEG2RAD;
    const vx = Math.sin(rad);              // komponen timur
    const vy = Math.cos(rad);              // komponen utara (positif = ke utara)

    const speed = Math.max(0.35, w.spd) * windAnim.speedScale;
    const nx = p.x + vx * speed;
    const ny = p.y - vy * speed;           // utara = naik di layar

    ctx.moveTo(p.x, p.y);
    ctx.lineTo(nx, ny);

    p.age += 1;
    const out =
      nx < -20 || nx > size.x + 20 || ny < -20 || ny > size.y + 20;
    if (out || p.age > windAnim.maxAge) {
      windAnim.particles[i] = windSpawnParticle();
    } else {
      p.x = nx;
      p.y = ny;
    }
  }

  ctx.stroke();
}

function windLoop() {
  if (!windAnim.running) return;
  windStep();
  windAnim.rafId = requestAnimationFrame(windLoop);
}

function windStart() {
  windCanvasInit();
  if (!windAnim.field) return;
  windAnim.running = true;
  windAnim.canvas.style.display = "";
  windLoop();
}

function windStop() {
  windAnim.running = false;
  if (windAnim.rafId) cancelAnimationFrame(windAnim.rafId);
  windAnim.rafId = null;
  windClearCanvas();
  if (windAnim.canvas) windAnim.canvas.style.display = "none";
}
