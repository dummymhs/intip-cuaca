"""Kalibrasi ketidakpastian prakiraan lewat backtest.

Jalankan:  python -m weather.calibrate

Model dilatih (atau dimuat) untuk memprediksi hari ke-1..H (H = batas
prakiraan aplikasi, saat ini 7 hari), lalu hasilnya dibandingkan dengan
observasi sebenarnya pada periode uji temporal. Dari situ dihitung galat
absolut per horizon, yang dipakai aplikasi untuk menggambar pita
ketidakpastian.

Yang dihasilkan: models/uncertainty.json

Metodenya jujur: pita yang ditampilkan berasal dari galat out-of-sample yang
benar-benar terukur, bukan dari sebaran antar-pohon Random Forest (yang
cenderung terlalu sempit karena pohon-pohon saling berkorelasi).
"""
from __future__ import annotations

import json
import time
import warnings

import joblib
import numpy as np
import pandas as pd

from . import config as cfg
from . import data as D

warnings.filterwarnings("ignore", category=UserWarning)

# Persentil galat yang dipakai sebagai setengah-lebar pita.
# 80% => pita menutup ~80% observasi (dicek ulang di bawah).
BAND_PCT = 80.0

VARS = ["Tavg", "Tn", "Tx", "RR", "RH_avg", "ss", "ff_avg"]


def _clim_table(store: D.Store) -> dict:
    """Klimatologi bulanan per variabel (dipakai untuk fitur model tambahan)."""
    return store.clim


def _feature_rows(ctx: dict, si: int, month: int, store: D.Store) -> dict:
    """Satu baris fitur, identik dengan ForecastEngine._feature_row()."""
    t, rh, rr, ss, tx, tn, ff = (
        ctx[v] for v in ["Tavg", "RH_avg", "RR", "ss", "Tx", "Tn", "ff_avg"]
    )

    def lag(seq, k, default):
        return seq[-k] if len(seq) >= k else default

    def roll(seq, k, default):
        return float(np.mean(seq[-k:])) if len(seq) >= k else default

    return {
        "Tavg_lag1": lag(t, 1, 27.0),
        "Tavg_lag7": lag(t, 7, 27.0),
        "Tavg_roll7": roll(t, 7, 27.0),
        "RH_lag1": lag(rh, 1, 82.0),
        "RH_roll7": roll(rh, 7, 82.0),
        "RR_lag1": lag(rr, 1, 0.0),
        "RR_roll7": roll(rr, 7, 2.0),
        "ss_lag1": lag(ss, 1, 5.0),
        "ss_roll7": roll(ss, 7, 5.0),
        "Tx_lag1": lag(tx, 1, 31.5),
        "Tn_lag1": lag(tn, 1, 23.5),
        "ff_lag1": lag(ff, 1, 2.0),
        "ff_roll7": roll(ff, 7, 2.0),
        "month_sin": float(np.sin(2 * np.pi * month / 12)),
        "month_cos": float(np.cos(2 * np.pi * month / 12)),
        "RH_clim": store.station_climatology(si, "RH_avg", month),
        "ss_clim": store.station_climatology(si, "ss", month),
        "ff_clim": store.station_climatology(si, "ff_avg", month),
    }


def backtest(store: D.Store, main, aux, dates, sample_starts, sample_stations,
             horizon: int | None = None):
    """Jalankan rollout autoregresif untuk BANYAK stasiun sekaligus.

    Prediksi dilakukan per-baris-waktu untuk seluruh stasiun sampel dalam satu
    panggilan (batched), bukan satu-per-satu. Ini membuat backtest 7 hari
    selesai dalam hitungan detik, bukan belasan menit.

    Mengembalikan {var: {horizon(1..H): galat_absolut_array}}.
    """
    horizon = cfg.ML_HORIZON if horizon is None else max(1, int(horizon))
    col = {v: i for i, v in enumerate(store.vars)}
    values = store.values
    n_d = len(dates)
    stations = list(sample_stations)

    errs: dict[str, dict[int, list]] = {v: {h: [] for h in range(1, horizon + 1)}
                                        for v in VARS}
    # galat per jendela, dipakai untuk split fit/verify pita
    per_window: list[dict[str, dict[int, list]]] = []

    for p in sample_starts:
        if p + horizon >= n_d:
            continue

        w_errs: dict[str, dict[int, list]] = {
            v: {h: [] for h in range(1, horizon + 1)} for v in VARS
        }

        # konteks 30 hari ke belakang untuk tiap stasiun sampel
        lo = max(0, p - 29)
        ctx = []
        for si in stations:
            c = {
                v: values[lo:p + 1, si, col[v]].astype(float).tolist()
                for v in store.vars
            }
            ctx.append(c)

        for d in range(1, horizon + 1):
            month = dates[p + d].month
            rows = [_feature_rows(ctx[i], si, month, store)
                    for i, si in enumerate(stations)]

            Xm = pd.DataFrame(rows, columns=cfg.MAIN_FEATURE_COLS, dtype=np.float32)
            Xa = pd.DataFrame(rows, columns=cfg.AUX_FEATURE_COLS, dtype=np.float32)
            mm = main.predict(Xm if hasattr(main, "feature_names_in_") else Xm.to_numpy(np.float32))
            am = aux.predict(Xa if hasattr(aux, "feature_names_in_") else Xa.to_numpy(np.float32))

            obs_pos = p + d
            for i, si in enumerate(stations):
                pred = dict(zip(cfg.MAIN_TARGETS, mm[i]))
                pred.update(dict(zip(cfg.AUX_TARGETS, am[i])))

                for v in VARS:
                    obs = values[obs_pos, si, col[v]]
                    pv = pred[v]
                    if np.isfinite(obs) and np.isfinite(pv):
                        e = abs(float(pv) - float(obs))
                        errs[v][d].append(e)
                        w_errs[v][d].append(e)

                # hasil prediksi menjadi lag hari berikutnya
                for v in store.vars:
                    ctx[i][v].append(float(pred[v]))

        per_window.append(w_errs)

    return errs, per_window


def main() -> None:
    t0 = time.time()
    print("[1/5] Memuat & menyiapkan data ...")
    raw = D.load_raw()
    clean, _ = D.clean_data(raw)
    clean = D.add_calendar(clean)
    clim = D.monthly_climatology(clean)
    store = D.build_store(clean, clim)
    dates = pd.DatetimeIndex(store.dates)
    print(f"      {len(dates)} tanggal, {len(store.station_ids)} stasiun "
          f"({time.time() - t0:.1f}s)")

    print("[2/5] Memuat model ...")
    main_model = joblib.load(cfg.MAIN_MODEL)
    aux_model = joblib.load(cfg.AUX_MODEL)

    # Backtest HANYA pada periode uji temporal (20% terakhir), agar galatnya
    # benar-benar out-of-sample.
    split = pd.Timestamp(cfg.OBS_END) - pd.Timedelta(days=365 * 2)
    test_pos = np.where(dates >= split)[0]
    horizon = cfg.ML_HORIZON
    test_pos = test_pos[test_pos + horizon < len(dates)]

    rng = np.random.default_rng(42)
    # Batching membuat backtest murah: pakai lebih banyak jendela & stasiun
    # supaya persentil galat stabil.
    n_starts = min(150, len(test_pos))
    sample_starts = np.sort(rng.choice(test_pos, size=n_starts, replace=False))
    n_stations = len(store.station_ids)
    sample_stations = rng.choice(n_stations, size=min(60, n_stations), replace=False)

    print(f"[3/5] Backtest: {len(sample_starts)} awal x {len(sample_stations)} stasiun "
          f"x {horizon} hari ...")
    errs, per_window = backtest(store, main_model, aux_model, dates,
                                sample_starts, sample_stations, horizon)
    print(f"      selesai ({time.time() - t0:.1f}s)")

    print("[4/5] Menghitung pita ketidakpastian (fit/verify dipisah) ...")
    table: dict[str, dict[str, list[float]]] = {}
    cover_check = {}

    # Pita di-FIT pada separuh jendela dan DIVERIFIKASI pada separuh lainnya,
    # agar angka cakupan yang dilaporkan bukan tautologi.
    half = len(per_window) // 2
    fit_windows = per_window[:half]
    ver_windows = per_window[half:]

    for v in VARS:
        med, band = [], []
        for d in range(1, horizon + 1):
            arr = np.concatenate(
                [np.asarray(w[v].get(d, []), dtype=float) for w in fit_windows]
            )
            arr = arr[np.isfinite(arr)]
            if arr.size < 20:
                # cadangan: pakai seluruh jendela bila sampel kurang
                arr = np.concatenate(
                    [np.asarray(w[v].get(d, []), dtype=float) for w in per_window]
                )
                arr = arr[np.isfinite(arr)]
            if arr.size == 0:
                med.append(0.0)
                band.append(0.0)
                continue
            med.append(round(float(np.median(arr)), 3))
            band.append(round(float(np.percentile(arr, BAND_PCT)), 3))
        table[v] = {"median": med, "band": band}

        # verifikasi pada jendela yang TIDAK dipakai untuk menghitung pita
        covered, total = 0, 0
        for d in range(1, horizon + 1):
            arr = np.concatenate(
                [np.asarray(w[v].get(d, []), dtype=float) for w in ver_windows]
            )
            arr = arr[np.isfinite(arr)]
            if arr.size == 0:
                continue
            covered += int((arr <= table[v]["band"][d - 1]).sum())
            total += int(arr.size)
        cover_check[v] = round(covered / total, 3) if total else None

    print("[5/5] Menyimpan models/uncertainty.json ...")
    payload = {
        "generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "method": "backtest out-of-sample, galat absolut per horizon",
        "band_percentile": BAND_PCT,
        "horizon": horizon,
        "split_date": str(split.date()),
        "n_windows": int(len(sample_starts)),
        "n_stations": int(len(sample_stations)),
        "coverage_actual": cover_check,
        "variables": table,
    }
    cfg.MODELS_DIR.mkdir(exist_ok=True)
    (cfg.MODELS_DIR / "uncertainty.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    print("\nSetengah-lebar pita (persentil %d galat absolut):" % BAND_PCT)
    marks = sorted({1, min(3, horizon), min(7, horizon), horizon})
    header = "".join(f"{'h' + str(m):>8}" for m in marks)
    print(f"{'Var':<8}{header}{'cakupan':>10}")
    for v in VARS:
        b = table[v]["band"]
        cells = "".join(f"{b[m - 1]:>8.2f}" for m in marks)
        print(f"{v:<8}{cells}{str(cover_check[v]):>10}")
    print(f"\nTotal waktu: {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
