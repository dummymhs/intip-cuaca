"""Render lapisan peta bergaya Windy: interpolasi stasiun -> gambar PNG.

Warna memakai rentang dinamis (persentil field) agar gradien tetap terlihat
walau nilai antarstasiun berdekatan; legenda di UI memakai rentang yang sama
sehingga warna dan angka selalu konsisten.
"""
from __future__ import annotations

import io
import math

import numpy as np
from PIL import Image, ImageFilter

# Cakupan kepulauan Indonesia
BOUNDS = ((-11.2, 94.5), (6.2, 141.2))  # ((lat_min, lon_min), (lat_max, lon_min))
# Resolusi grid lapisan. Rasio mengikuti cakupan sebenarnya sehingga
# gradien tidak terlihat teregang saat ditumpuk di peta.
GRID_W, GRID_H = 1080, 404

# Palet warna per variabel (low -> high)
RAMPS = {
    "Tavg": ["#27306e", "#2f6fb5", "#43b6c9", "#8ed07a", "#f3d24d", "#ef8a35", "#d02a26"],
    "Tn":   ["#1d2260", "#2b5fa8", "#3f9dc4", "#74c9b6", "#cfe07a", "#f0b957", "#d9622b"],
    "Tx":   ["#3a2f78", "#2f6fbf", "#43b0cf", "#86d284", "#f6d84f", "#f08a34", "#cc231d"],
    "RR":   ["#0a3a8c", "#1565c0", "#2f9be0", "#6fcfe8", "#8ee06a", "#f3d34a", "#ef7d2f", "#bf2026"],
    "RH_avg": ["#8a5a24", "#c39a4e", "#e6d79a", "#e8f4ee", "#8fd3c4", "#3f9e9a", "#13636b"],
    "ss":   ["#191a38", "#3a3870", "#7b5ea7", "#c98a4b", "#f2b93f", "#f8e37a", "#fffbe0"],
    "ff_avg": ["#28356f", "#2f6fb0", "#3fa7b8", "#6fcb7c", "#d9e35c", "#f5b93c", "#e0562c", "#a81f24"],
}

# Rentang fisis penuh (dipakai untuk penjepitan, bukan warna)
PHYSICAL = {
    "Tavg": (14.0, 36.0),
    "Tn":   (10.0, 30.0),
    "Tx":   (20.0, 42.0),
    "RR":   (0.0, 60.0),
    "RH_avg": (40.0, 100.0),
    "ss":   (0.0, 12.0),
    "ff_avg": (0.0, 12.0),
}

# Warna kategori kondisi cuaca (ambang BMKG)
COND_COLORS = {
    "Cerah":        "#f6c445",
    "Panas Terik":  "#e2683a",
    "Hujan Ringan": "#3fa7dd",
    "Hujan Lebat":  "#1d4ed8",
}
COND_LABELS = {
    "Cerah":        ("Cerah", "—"),
    "Panas Terik":  ("Panas terik", "Tx ≥ 33 °C"),
    "Hujan Ringan": ("Hujan ringan", "0,5–20 mm"),
    "Hujan Lebat":  ("Hujan lebat", "≥ 20 mm"),
}

LABELS = {
    "Tavg": ("Suhu rata-rata", "°C"),
    "Tn": ("Suhu minimum", "°C"),
    "Tx": ("Suhu maksimum", "°C"),
    "RR": ("Curah hujan", "mm"),
    "RH_avg": ("Kelembapan relatif", "%"),
    "ss": ("Penyinaran matahari", "jam"),
    "ff_avg": ("Kecepatan angin", "m/s"),
}

# Lebar pengaruh tiap stasiun (km) — lokal, bukan rata-rata nasional
SIGMA_KM = 185.0
# Bobot prior kecil agar area tanpa stasiun tidak ekstrem
PRIOR_WEIGHT = 0.16
# Jarak (km) tempat lapisan mulai memudar; di luar ini warna transparan
FADE_START_KM = 200.0
FADE_END_KM = 360.0
# Lebar pengaruh untuk peta kategori kondisi (lebih rapat dari variabel kontinu).
# Nilai besar membuat kategori melebar menjadi bercak abstrak, sehingga
# batas wilayah tidak lagi terbaca.
COND_SIGMA_KM = 95.0
# Pudar lebih rapat agar kategori tidak meluber ke negara tetangga
COND_FADE_START_KM = 170.0
COND_FADE_END_KM = 300.0
# Lebar (piksel grid) area tepi yang dipudarkan
EDGE_FADE_PX = 54.0


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _build_lut(var: str, n: int = 256) -> np.ndarray:
    stops = np.array([_hex_to_rgb(c) for c in RAMPS[var]], dtype=np.float32)
    xs = np.linspace(0, 1, len(stops))
    grid = np.linspace(0, 1, n)
    lut = np.stack([np.interp(grid, xs, stops[:, i]) for i in range(3)], axis=1)
    return lut.astype(np.uint8)


LUTS = {v: _build_lut(v) for v in RAMPS}


def grid_latlon():
    (lat0, lon0), (lat1, lon1) = BOUNDS
    lats = np.linspace(lat0, lat1, GRID_H)
    lons = np.linspace(lon0, lon1, GRID_W)
    return lats, lons


def compute_field(var: str, lats_s, lons_s, vals) -> np.ndarray:
    """Field kontinu [H, W] + peta jarak ke stasiun terdekat.

    Kernel Gaussian dipisah menjadi komponen lintang dan bujur, sehingga
    penjumlahan seluruh stasiun cukup satu perkalian matriks (jauh lebih
    cepat daripada menghitung tiap stasiun pada seluruh grid).
    """
    lats_s = np.asarray(lats_s, dtype=float)
    lons_s = np.asarray(lons_s, dtype=float)
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals) & np.isfinite(lats_s) & np.isfinite(lons_s)
    lats_s, lons_s, vals = lats_s[ok], lons_s[ok], vals[ok]
    if len(vals) == 0:
        return np.zeros((GRID_H, GRID_W), dtype=np.float32)

    g_lats, g_lons = grid_latlon()          # 1-D
    km_lon = 111.0 * np.cos(np.deg2rad(g_lats))  # per lintang
    two_s2 = 2.0 * SIGMA_KM ** 2

    # exp(-(dlat^2 + dlon^2)/2s^2) = exp(-dlat^2/2s^2) * exp(-dlon^2/2s^2)
    dlat = (g_lats[:, None] - lats_s[None, :]) * 111.0          # [H, K]
    dlon = (g_lons[None, :] - lons_s[:, None])                  # [K, W]
    U = np.exp(-(dlat * dlat) / two_s2)                         # [H, K]

    # Bobot bujur memakai skala km pada lintang rata-rata (galat < 2% di tropis),
    # supaya kernel tetap terpisah dan bisa dihitung sebagai perkalian matriks.
    km_lon_mean = float(np.mean(km_lon))
    V1 = np.exp(-(dlon * dlon) * (km_lon_mean ** 2) / two_s2)    # [K, W]

    acc_w = U @ V1                                              # [H, W]
    acc_v = U @ (V1 * vals[:, None])

    prior = float(np.mean(vals))
    field = (acc_v + PRIOR_WEIGHT * prior) / (acc_w + PRIOR_WEIGHT)
    return field.astype(np.float32)


_STATION_CACHE: dict[tuple, np.ndarray] = {}


def _far_mask(lats_s, lons_s, fade_start: float, fade_end: float, chunk: int = 16):
    """Topeng 0..1 yang memadamkan wilayah jauh dari stasiun.

    Dihitung pada resolusi penuh per kelompok stasiun (bukan grid kasar),
    supaya tidak muncul artefak bergerigi saat diperbesar.
    """
    g_lats, g_lons = grid_latlon()
    glon, glat = np.meshgrid(g_lons, g_lats)
    km_lon = float(np.mean(111.0 * np.cos(np.deg2rad(g_lats))))

    best = np.full(glat.shape, 1e18, dtype=np.float32)
    for i in range(0, len(lats_s), chunk):
        la = lats_s[i:i + chunk, None, None]
        lo = lons_s[i:i + chunk, None, None]
        dlat = (glat[None, :, :] - la) * 111.0
        dlon = (glon[None, :, :] - lo) * km_lon
        np.minimum(best, (dlat * dlat + dlon * dlon).min(axis=0), out=best)

    dmin = np.sqrt(best)
    return np.clip((fade_end - dmin) / max(1e-6, fade_end - fade_start),
                   0.0, 1.0).astype(np.float32)


def _station_grid(lats_s: np.ndarray, lons_s: np.ndarray,
                  fade_start: float = None, fade_end: float = None):
    """Cakupan kernel + topeng transparansi untuk susunan stasiun tertentu.

    Transparansi dihitung dari jumlah bobot Gaussian seluruh stasiun, bukan
    jarak ke stasiun terdekat. Hasilnya mulus dan tanpa jahitan di antara
    stasiun, tetapi tetap memudar di wilayah tanpa data.
    """
    fade_start = FADE_START_KM if fade_start is None else fade_start
    fade_end = FADE_END_KM if fade_end is None else fade_end
    key = (len(lats_s), round(float(lats_s.sum()), 3), round(float(lons_s.sum()), 3),
           round(float(fade_start), 1), round(float(fade_end), 1))
    hit = _STATION_CACHE.get(key)
    if hit is not None:
        return hit

    lats_s = np.asarray(lats_s, dtype=float)
    lons_s = np.asarray(lons_s, dtype=float)

    g_lats, g_lons = grid_latlon()
    km_lon = float(np.mean(111.0 * np.cos(np.deg2rad(g_lats))))
    two_s2 = 2.0 * SIGMA_KM ** 2

    dlat = (g_lats[:, None] - lats_s[None, :]) * 111.0
    dlon = (g_lons[None, :] - lons_s[:, None]) * km_lon
    cover = (np.exp(-(dlat * dlat) / two_s2) @ np.exp(-(dlon * dlon) / two_s2))

    # Petakan cakupan ke 0..1: nilai acuan dari cakupan pada pusat stasiun
    if len(lats_s):
        idx_lat = np.abs(g_lats[:, None] - lats_s[None, :]).argmin(axis=0)
        idx_lon = np.abs(g_lons[:, None] - lons_s[None, :]).argmin(axis=0)
        peak = float(np.mean(cover[idx_lat, idx_lon]))
        peak = max(peak, 1e-6)
    else:
        peak = 1.0

    alpha = np.clip(cover / (peak * 0.35), 0.0, 1.0) ** 0.7

    # Padamkan wilayah yang sangat jauh dari semua stasiun
    if len(lats_s):
        far = _far_mask(lats_s, lons_s, fade_start, fade_end)
        alpha = alpha * far

    # Tepi gambar dipudarkan agar tidak tampak sebagai kotak keras di peta
    ey = np.clip(np.minimum(np.arange(GRID_H), GRID_H - 1 - np.arange(GRID_H)) / EDGE_FADE_PX, 0, 1)
    ex = np.clip(np.minimum(np.arange(GRID_W), GRID_W - 1 - np.arange(GRID_W)) / EDGE_FADE_PX, 0, 1)
    alpha = (alpha * np.minimum(ey[:, None], ex[None, :])).astype(np.float32)

    _STATION_CACHE[key] = alpha
    if len(_STATION_CACHE) > 8:
        _STATION_CACHE.clear()
    return alpha


def render_conditions(lats_s, lons_s, conds) -> tuple[bytes, list[dict]]:
    """Peta kategori kondisi cuaca: satu warna per kelas, tanpa gradien.

    Tiap piksel mengambil kelas dengan bobot Gaussian terbesar, sehingga
    tampilannya berupa wilayah kategori, bukan campuran warna.
    """
    lats_s = np.asarray(lats_s, dtype=float)
    lons_s = np.asarray(lons_s, dtype=float)
    conds = np.asarray(conds, dtype=object)
    ok = np.isfinite(lats_s) & np.isfinite(lons_s)
    lats_s, lons_s, conds = lats_s[ok], lons_s[ok], conds[ok]

    names = list(COND_COLORS)
    palette = np.array([_hex_to_rgb(COND_COLORS[n]) for n in names], dtype=np.uint8)
    code = np.array([names.index(c) if c in names else 0 for c in conds], dtype=int)

    rgb_img = np.zeros((GRID_H, GRID_W, 3), dtype=np.uint8)
    if len(code):
        g_lats, g_lons = grid_latlon()
        km_lon = float(np.mean(111.0 * np.cos(np.deg2rad(g_lats))))
        two_s2 = 2.0 * COND_SIGMA_KM ** 2

        # Kernel terpisah: bobot lintang [H, K] dan bobot bujur [K, W]
        dlat = (g_lats[:, None] - lats_s[None, :]) * 111.0
        dlon = (g_lons[None, :] - lons_s[:, None]) * km_lon
        U = np.exp(-(dlat * dlat) / two_s2).astype(np.float32)
        V = np.exp(-(dlon * dlon) / two_s2).astype(np.float32)

        # Bobot tiap kelas: [H, K] @ [K, W] untuk setiap kelas
        best_w = np.full((GRID_H, GRID_W), -1.0, dtype=np.float32)
        best_c = np.zeros((GRID_H, GRID_W), dtype=np.int16)
        for ci in range(len(names)):
            mask = (code == ci).astype(np.float32)
            if not mask.any():
                continue
            w = U @ (V * mask[:, None])
            better = w > best_w
            best_w = np.where(better, w, best_w)
            best_c = np.where(better, ci, best_c)

        rgb_img = palette[best_c]

    alpha = _station_grid(lats_s, lons_s,
                          fade_start=COND_FADE_START_KM, fade_end=COND_FADE_END_KM)
    img = Image.fromarray(rgb_img, mode="RGB").filter(ImageFilter.GaussianBlur(radius=1.8))
    alpha_img = Image.fromarray((alpha * 226).astype(np.uint8), mode="L").filter(
        ImageFilter.GaussianBlur(radius=1.0))
    img = img.convert("RGBA")
    img.putalpha(alpha_img)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False, compress_level=6)

    legend = [
        {"key": n, "label": COND_LABELS[n][0], "rule": COND_LABELS[n][1],
         "color": COND_COLORS[n]}
        for n in names
    ]
    return buf.getvalue(), legend


def dynamic_range(var: str, field: np.ndarray, vals) -> tuple[float, float]:
    """Rentang warna mengikuti sebaran field yang benar-benar digambar.

    Legenda di UI memakai angka yang sama, sehingga warna dan angka konsisten.
    """
    vmin_p, vmax_p = PHYSICAL[var]

    finite = np.asarray(field, dtype=float)
    finite = finite[np.isfinite(finite)]
    if finite.size == 0:
        arr = np.asarray([v for v in np.asarray(vals, dtype=float) if np.isfinite(v)])
        finite = arr if arr.size else np.array([vmin_p, vmax_p])

    lo = float(np.percentile(finite, 2))
    hi = float(np.percentile(finite, 98))

    if hi - lo < 1e-6:
        lo, hi = lo - 0.5, hi + 0.5
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad

    lo = max(vmin_p, lo)
    hi = min(vmax_p, hi)

    if hi - lo < 0.8:
        mid = (hi + lo) / 2
        lo, hi = mid - 0.4, mid + 0.4

    step = 0.1 if (hi - lo) < 8 else (0.5 if (hi - lo) < 40 else 1.0)
    lo_r = math.floor(lo / step) * step
    hi_r = math.ceil(hi / step) * step
    return round(lo_r, 2), round(hi_r, 2)


def render_field(var: str, lats_s, lons_s, vals) -> tuple[bytes, tuple[float, float]]:
    """Kembalikan (PNG RGBA, (vmin, vmax) yang dipakai untuk warna)."""
    field = compute_field(var, lats_s, lons_s, vals)
    vmin, vmax = dynamic_range(var, field, vals)

    lut = LUTS[var]
    norm = np.clip((field - vmin) / max(1e-6, (vmax - vmin)), 0.0, 1.0)
    idx = (norm * 255).astype(np.uint8)

    # Blur hanya kanal warna: memblur RGBA akan mencampur piksel transparan
    # (hitam) ke area berwarna sehingga muncul garis tepi gelap.
    rgb_img = Image.fromarray(lut[idx], mode="RGB").filter(
        ImageFilter.GaussianBlur(radius=1.2)
    )

    alpha = _station_grid(
        np.asarray(lats_s, dtype=float), np.asarray(lons_s, dtype=float)
    )
    alpha_img = Image.fromarray((alpha * 236).astype(np.uint8), mode="L").filter(
        ImageFilter.GaussianBlur(radius=0.8)
    )

    out = rgb_img.convert("RGBA")
    out.putalpha(alpha_img)

    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=False, compress_level=6)
    return buf.getvalue(), (vmin, vmax)


def legend_ticks(vmin: float, vmax: float, n: int = 5):
    return [round(vmin + (vmax - vmin) * i / (n - 1), 1) for i in range(n)]


def ramp_css(var: str) -> str:
    return "linear-gradient(90deg, " + ", ".join(RAMPS[var]) + ")"
