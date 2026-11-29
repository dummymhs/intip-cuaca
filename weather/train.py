"""Pelatihan/evaluasi model & pembangunan artefak aplikasi.

Jalankan:  python -m weather.train
Menghasilkan: models/model_aux_multi.pkl, models/climatology.npz, models/app_metrics.json
"""
from __future__ import annotations

import json
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    mean_absolute_error,
    r2_score,
)

from . import config as cfg
from . import data as D


def bmkg_condition(rr, tx) -> np.ndarray:
    """Derivasi kondisi cuaca dari ambang batas BMKG (sama seperti notebook UAS)."""
    rr = np.asarray(rr, dtype=float)
    tx = np.asarray(tx, dtype=float)
    out = np.full(rr.shape, "Cerah", dtype=object)
    out[tx >= cfg.TX_HOT] = "Panas Terik"
    out[rr >= cfg.RR_LIGHT] = "Hujan Ringan"
    out[rr >= cfg.RR_HEAVY] = "Hujan Lebat"
    return out


def temporal_split(frame: pd.DataFrame, features, targets, frac=0.8):
    d = frame.dropna(subset=list(features) + list(targets))
    d = d.sort_values("date")
    cut = int(len(d) * frac)
    return d.iloc[:cut], d.iloc[cut:]


def main() -> None:
    t0 = time.time()
    print("[1/6] Memuat & membersihkan data ...")
    raw = D.load_raw()
    clean, quality = D.clean_data(raw)
    clean = D.add_calendar(clean)
    clim = D.monthly_climatology(clean)
    frame = D.build_training_frame(clean, clim)
    print(f"      {len(frame):,} baris, {clean['station_id'].nunique()} stasiun "
          f"({time.time() - t0:.1f}s)")

    # ── 2. Evaluasi model utama bawaan (Tavg, Tx, Tn, RR) ──
    print("[2/6] Evaluasi model utama (models/model_rf_regressor.pkl) ...")
    main_model = joblib.load(cfg.MAIN_MODEL)
    tr, te = temporal_split(frame, cfg.MAIN_FEATURE_COLS, cfg.MAIN_TARGETS)
    pred = main_model.predict(te[cfg.MAIN_FEATURE_COLS])

    main_metrics = {}
    for i, tgt in enumerate(cfg.MAIN_TARGETS):
        main_metrics[tgt] = {
            "mae": round(float(mean_absolute_error(te[tgt], pred[:, i])), 3),
            "r2": round(float(r2_score(te[tgt], pred[:, i])), 4),
            "n_test": int(len(te)),
        }

    # ── 3. Latih model tambahan (RH, ss, ff_avg) ──
    print("[3/6] Melatih model tambahan RH / penyinaran / angin ...")
    aux_tr, aux_te = temporal_split(frame, cfg.AUX_FEATURE_COLS, cfg.AUX_TARGETS)
    # subsampel agar pelatihan tetap cepat, tetap tersebar merata sepanjang waktu
    aux_tr = aux_tr.iloc[::2]
    print(f"      train {len(aux_tr):,} baris / test {len(aux_te):,} baris")

    aux_model = RandomForestRegressor(
        n_estimators=60,
        max_depth=16,
        min_samples_split=10,
        min_samples_leaf=6,
        random_state=42,
        n_jobs=-1,
    )
    aux_model.fit(aux_tr[cfg.AUX_FEATURE_COLS],
                  aux_tr[cfg.AUX_TARGETS].to_numpy(np.float32))
    aux_pred = aux_model.predict(aux_te[cfg.AUX_FEATURE_COLS])
    print(f"      selesai dalam {time.time() - t0:.1f}s")

    aux_metrics = {}
    for i, tgt in enumerate(cfg.AUX_TARGETS):
        aux_metrics[tgt] = {
            "mae": round(float(mean_absolute_error(aux_te[tgt], aux_pred[:, i])), 3),
            "r2": round(float(r2_score(aux_te[tgt], aux_pred[:, i])), 4),
            "n_test": int(len(aux_te)),
        }

    # ── 4. Akurasi derivasi kondisi cuaca dari prediksi ──
    print("[4/6] Evaluasi derivasi kondisi cuaca (ambang BMKG) ...")
    pred_df = pd.DataFrame(pred, columns=cfg.MAIN_TARGETS, index=te.index)
    pred_cond = bmkg_condition(pred_df["RR"], pred_df["Tx"])
    true_cond = bmkg_condition(te["RR"], te["Tx"])
    labels = cfg.CONDITIONS
    cond_acc = float(accuracy_score(true_cond, pred_cond))
    cm = confusion_matrix(true_cond, pred_cond, labels=labels).tolist()

    # ── 5. Simpan artefak ──
    print("[5/6] Menyimpan model & artefak ...")
    joblib.dump(aux_model, cfg.AUX_MODEL, compress=3)

    np.savez_compressed(
        cfg.CLIM_FILE,
        station_ids=np.array(sorted(clean["station_id"].unique())),
        **{var: arr for var, arr in D.build_store(clean, clim).clim.items()},
    )

    metrics = {
        "generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "dataset": {
            "rows": int(len(clean)),
            "stations": int(clean["station_id"].nunique()),
            "start": str(clean["date"].min().date()),
            "end": str(clean["date"].max().date()),
        },
        "quality": {
            "thermal_swapped": quality["thermal_swapped"],
            "missing_before_interp": quality["missing_before_interp"],
        },
        "main_model": {
            "targets": main_metrics,
            "n_test": int(len(te)),
            "test_start": str(te["date"].min().date()),
            "test_end": str(te["date"].max().date()),
        },
        "aux_model": {
            "targets": aux_metrics,
            "n_test": int(len(aux_te)),
        },
        "condition": {
            "accuracy": round(cond_acc, 4),
            "labels": labels,
            "confusion_matrix": cm,
            "rules": {
                "RR_heavy": cfg.RR_HEAVY,
                "RR_light": cfg.RR_LIGHT,
                "Tx_hot": cfg.TX_HOT,
            },
        },
    }
    cfg.METRICS_FILE.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    # ── 6. Ringkasan ──
    print("[6/6] Selesai.\n")
    print(f"{'Target':<8}{'MAE':>9}{'R²':>9}  model")
    for tgt, m in main_metrics.items():
        print(f"{tgt:<8}{m['mae']:>9.3f}{m['r2']:>9.4f}  utama")
    for tgt, m in aux_metrics.items():
        print(f"{tgt:<8}{m['mae']:>9.3f}{m['r2']:>9.4f}  tambahan")
    print(f"\nAkurasi kondisi cuaca: {cond_acc * 100:.2f}%")
    print(f"Total waktu: {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
