"""Konfigurasi global aplikasi Windy-BMKG."""
from __future__ import annotations

import os
from pathlib import Path


def _norm(p: Path | str) -> Path:
    """Normalisasi path: buang prefiks extended-length Windows (\\\\?\\).

    Tanpa ini, path absolut berprefiks '\\\\?\\' dibaca sebagai path relatif
    oleh loader template/static Flask sehingga berkas tidak ditemukan.
    """
    s = os.fspath(p)
    if s.startswith("\\\\?\\"):
        s = s[4:]
        if s[:4].upper() == "UNC\\":
            s = "\\\\" + s[4:]
    return Path(s)


ROOT = _norm(Path(__file__).resolve().parent.parent)

DATA_CSV = ROOT / "climate_data.csv"
STATION_CSV = ROOT / "station_detail.csv"
PROVINCE_CSV = ROOT / "province_detail.csv"

MODELS_DIR = ROOT / "models"
CACHE_DIR = ROOT / "cache"
WEB_DIR = ROOT / "web"

MAIN_MODEL = MODELS_DIR / "model_rf_regressor.pkl"
AUX_MODEL = MODELS_DIR / "model_aux_multi.pkl"
CLIM_FILE = MODELS_DIR / "climatology.npz"
METRICS_FILE = MODELS_DIR / "app_metrics.json"
UNCERTAINTY_FILE = MODELS_DIR / "uncertainty.json"

OBS_START = "2010-01-01"
OBS_END = "2020-12-31"

# Variabel yang ditampilkan aplikasi
VAR_META = {
    "Tavg":   {"label": "Suhu rata-rata", "unit": "°C",   "step": 0.1},
    "Tn":     {"label": "Suhu minimum",   "unit": "°C",   "step": 0.1},
    "Tx":     {"label": "Suhu maksimum",  "unit": "°C",   "step": 0.1},
    "RR":     {"label": "Curah hujan",    "unit": "mm",   "step": 0.1},
    "RH_avg": {"label": "Kelembapan",     "unit": "%",    "step": 1.0},
    "ss":     {"label": "Penyinaran",     "unit": "jam",  "step": 0.1},
    "ff_avg": {"label": "Kecepatan angin", "unit": "m/s", "step": 0.1},
}

# Fitur model utama (harus sama dengan model_rf_regressor.pkl)
MAIN_FEATURE_COLS = [
    "Tavg_lag1", "Tavg_lag7", "Tavg_roll7",
    "RH_lag1", "RH_roll7",
    "RR_lag1", "RR_roll7",
    "ss_lag1",
    "Tx_lag1", "Tn_lag1",
    "month_sin", "month_cos",
]
MAIN_TARGETS = ["Tavg", "Tx", "Tn", "RR"]

# Fitur model tambahan (RH, ss, ff_avg)
AUX_TARGETS = ["RH_avg", "ss", "ff_avg"]
AUX_FEATURE_COLS = MAIN_FEATURE_COLS + [
    "ss_roll7", "ff_lag1", "ff_roll7",
    "RH_clim", "ss_clim", "ff_clim",
]

# Ambang batas BMKG untuk derivasi kondisi cuaca (mengikuti notebook UAS)
RR_HEAVY = 20.0   # mm/hari
RR_LIGHT = 0.5    # mm/hari
TX_HOT = 33.0     # °C

CONDITIONS = ["Cerah", "Hujan Ringan", "Hujan Lebat", "Panas Terik"]

# Batas maksimal prakiraan harian. Model memakai hasil hari sebelumnya sebagai
# input hari berikutnya, sehingga galat menumpuk; setelah seminggu keluaran
# cenderung kembali ke rata-rata. Untuk rentang lebih jauh lihat `seasonal.py`.
ML_HORIZON = 7   # hari ke depan yang dilayani model ML autoregresif

# Proyeksi musiman jangka panjang (agregat mingguan dari klimatologi historis)
SEASONAL_WEEKS = 52          # minggu per tahun proyeksi
SEASONAL_YEARS_MAX = 3       # batas proyeksi 1-3 tahun
