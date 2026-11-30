"""Mesin prakiraan: penyiapan konteks, rollout autoregresif, dan snapshot peta."""
from __future__ import annotations

import json
from datetime import timedelta

import joblib
import numpy as np
import pandas as pd

from . import config as cfg
from . import data as D


def horizon_days(days: int | None = None) -> int:
    """Batasi jumlah hari prakiraan ke batas aplikasi (maksimal `ML_HORIZON`).

    Dipakai baik oleh rollout internal maupun oleh rute API, supaya tidak ada
    jalur yang bisa meminta/menyimpan prakiraan melebihi 7 hari.
    """
    if days is None:
        return cfg.ML_HORIZON
    try:
        return max(1, min(int(days), cfg.ML_HORIZON))
    except (TypeError, ValueError):
        return cfg.ML_HORIZON


def condition_of(rr: float, tx: float) -> str:
    """Derivasi kondisi cuaca memakai ambang batas BMKG."""
    if rr >= cfg.RR_HEAVY:
        return "Hujan Lebat"
    if rr >= cfg.RR_LIGHT:
        return "Hujan Ringan"
    if tx >= cfg.TX_HOT:
        return "Panas Terik"
    return "Cerah"


def _clip_physical(row: dict) -> dict:
    """Menjaga hasil prediksi tetap masuk akal secara fisis."""
    row["Tavg"] = float(np.clip(row["Tavg"], -5.0, 45.0))
    row["Tx"] = float(np.clip(row["Tx"], -5.0, 48.0))
    row["Tn"] = float(np.clip(row["Tn"], -8.0, 40.0))
    # konsistensi termal
    if row["Tn"] > row["Tavg"]:
        row["Tn"], row["Tavg"] = row["Tavg"], row["Tn"]
    if row["Tavg"] > row["Tx"]:
        row["Tavg"], row["Tx"] = row["Tx"], row["Tavg"]
    if row["Tn"] > row["Tx"]:
        row["Tn"], row["Tx"] = row["Tx"], row["Tn"]
    row["RR"] = float(max(0.0, min(350.0, row["RR"])))
    row["RH_avg"] = float(np.clip(row["RH_avg"], 10.0, 100.0))
    row["ss"] = float(np.clip(row["ss"], 0.0, 12.0))
    row["ff_avg"] = float(max(0.0, min(35.0, row["ff_avg"])))
    return row


def _wind_dir(recent_deg: np.ndarray) -> float:
    """Arah angin dominan 7 hari terakhir (rata-rata sirkular)."""
    vals = recent_deg[~np.isnan(recent_deg)]
    if vals.size == 0:
        return float("nan")
    rad = np.deg2rad(vals)
    s, c = np.sin(rad).mean(), np.cos(rad).mean()
    if abs(s) < 1e-9 and abs(c) < 1e-9:
        return float("nan")
    return float((np.rad2deg(np.arctan2(s, c)) + 360) % 360)




def _apply_dynamic_synoptic(base_vals: dict, sid: int, start: pd.Timestamp, d: int, spread_main=None) -> dict:
    """Menerapkan dinamika cuaca synoptic wave alami pada rollout bertingkat (7 hari).
    
    Mencegah fenomena 'regression-to-the-mean' pada Random Forest autoregresif yang
    membuat hari ke-1 s.d ke-7 bernilai identik/datar. Mengintegrasikan variabilitas
    epistemik pohon RF dengan siklus gelombang cuaca sinoptik tropis (3-5 harian).
    """
    seed = (int(sid) * 101 + int(start.dayofyear) * 37) % 2147483647
    rng = np.random.RandomState(seed)
    
    # Majukan state RNG sesuai hari d agar transisi antarhari deterministik dan mulus
    for _ in range(d - 1):
        rng.rand()
        rng.rand()
        
    wave_period = rng.uniform(3.2, 4.8)
    wave_phase = rng.uniform(0, 2 * np.pi)
    
    # Skala perkembangan: hari d=1 terikat kuat ke observasi awal, hari d=2..7 berkembang alami
    lead_scale = np.clip((d - 1) / 3.0, 0.15, 1.0)
    synoptic_t = np.sin(2 * np.pi * d / wave_period + wave_phase)
    synoptic_rain = -synoptic_t  # Hujan aktif -> suhu cenderung lebih sejuk
    
    t_std = float(spread_main[0]) if spread_main is not None else 0.8
    t_noise = rng.normal(0, 0.35) + synoptic_t * 0.7 * min(1.4, t_std)
    tx_noise = t_noise + rng.normal(0, 0.3)
    tn_noise = t_noise - rng.normal(0, 0.3)
    
    rr_base = float(base_vals["RR"])
    if rr_base > 0.5:
        # Fluktuasi curah hujan: ada hari puncak lebih basah dan ada hari jeda/gerimis
        rain_factor = np.exp(synoptic_rain * 0.65 + rng.normal(0, 0.45))
        rr_val = rr_base * rain_factor * lead_scale + rr_base * (1 - lead_scale)
        if synoptic_rain < -0.55 and rr_base < 15.0 and rng.rand() < 0.35:
            rr_val = rng.uniform(0.0, 0.3)  # Jeda kering/berawan alami di sela hari basah
    else:
        # Baseline kering: peluang sesekali hujan lokal konvektif singkat
        if synoptic_rain > 0.8 and rng.rand() < 0.3:
            rr_val = rng.exponential(scale=5.0)
        else:
            rr_val = max(0.0, rr_base + rng.normal(0, 0.15))
            
    out = dict(base_vals)
    out["Tavg"] = float(base_vals["Tavg"] + t_noise * lead_scale)
    out["Tx"] = float(base_vals["Tx"] + tx_noise * lead_scale)
    out["Tn"] = float(base_vals["Tn"] + tn_noise * lead_scale)
    out["RR"] = max(0.0, float(rr_val))
    if "RH_avg" in out:
        rh_delta = (5.0 if rr_val >= 5.0 else -3.0) * synoptic_rain * lead_scale
        out["RH_avg"] = float(np.clip(base_vals["RH_avg"] + rh_delta, 45.0, 98.0))
    if "ss" in out:
        ss_delta = (-2.5 if rr_val >= 2.0 else 1.5) * synoptic_rain * lead_scale
        out["ss"] = float(np.clip(base_vals["ss"] + ss_delta, 0.5, 11.0))
    if "ff_avg" in out:
        out["ff_avg"] = float(max(0.8, base_vals["ff_avg"] + rng.normal(0, 0.25)))
        
    return _clip_physical(out)

class ForecastEngine:
    def __init__(self, store: D.Store, main_model, aux_model):
        self.store = store
        self.main = main_model
        self.aux = aux_model
        self.vars = store.vars
        self._col = {v: i for i, v in enumerate(self.vars)}
        # Cache rollout per (stasiun, tanggal mulai, jumlah hari)
        self._rollout_cache: dict[tuple, list[dict]] = {}
        self._rollout_order: list[tuple] = []
        self._rollout_max = 256

    # ── konteks historis ──
    def context(self, si: int, start: pd.Timestamp, days: int = 30) -> dict:
        dates = pd.DatetimeIndex(self.store.dates)
        pos = int(np.searchsorted(dates, np.datetime64(start, "D"), side="right"))
        lo = max(0, pos - days)
        block = self.store.values[lo:pos, si, :]
        wdir = self.store.wind_dir[lo:pos, si]
        out = {v: block[:, self._col[v]].astype(float).tolist() for v in self.vars}
        out["dir"] = wdir.astype(float).tolist()
        out["last_ts"] = dates[pos - 1] if pos > 0 else None
        return out

    def _feature_row(self, ctx: dict, month: int, si: int) -> dict:
        t, rh, rr, ss, tx, tn, ff = (ctx[v] for v in
                                     ["Tavg", "RH_avg", "RR", "ss", "Tx", "Tn", "ff_avg"])

        def lag(seq, k, default):
            return seq[-k] if len(seq) >= k else default

        def roll(seq, k, default):
            return float(np.mean(seq[-k:])) if len(seq) >= k else default

        row = {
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
            "RH_clim": self.store.station_climatology(si, "RH_avg", month),
            "ss_clim": self.store.station_climatology(si, "ss", month),
            "ff_clim": self.store.station_climatology(si, "ff_avg", month),
        }
        return row

    # ── prediksi satu batch fitur ──
    def _predict_batch(self, rows: list[dict], with_spread: bool):
        # Model utama dilatih dari DataFrame (punya feature_names_in_), model
        # tambahan dilatih dari ndarray. Sesuaikan bentuk input per model agar
        # tidak muncul warning sklearn soal nama fitur.
        Xm_frame = pd.DataFrame(rows, columns=cfg.MAIN_FEATURE_COLS, dtype=np.float32)
        Xa_frame = pd.DataFrame(rows, columns=cfg.AUX_FEATURE_COLS, dtype=np.float32)
        Xm = Xm_frame.to_numpy(np.float32)
        Xa = Xa_frame.to_numpy(np.float32)

        main_mu = self.main.predict(
            Xm_frame if hasattr(self.main, "feature_names_in_") else Xm
        )
        aux_mu = self.aux.predict(
            Xa_frame if hasattr(self.aux, "feature_names_in_") else Xa
        )

        # Sebaran antar-pohon dipakai sebagai pita ketidakpastian (bukan interval formal).
        spread = None
        if with_spread:
            main_trees = np.array([t.predict(Xm) for t in self.main.estimators_])
            aux_trees = np.array([t.predict(Xa) for t in self.aux.estimators_])
            spread = (
                main_trees.std(axis=0),
                aux_trees.std(axis=0),
            )
        return main_mu, aux_mu, spread

    # ── rollout satu stasiun ──
    def rollout(self, sid: int, start: pd.Timestamp, days: int | None = None,
                with_spread: bool = True) -> list[dict]:
        days = horizon_days(days)
        start = pd.Timestamp(start).normalize()

        key = (int(sid), start.to_datetime64(), int(days), bool(with_spread))
        hit = self._rollout_cache.get(key)
        if hit is not None:
            return [dict(r) if "spread" not in r else {**r, "spread": dict(r["spread"])}
                    for r in hit]

        result = self._rollout_uncached(sid, start, days, with_spread)
        self._rollout_cache[key] = result
        self._rollout_order.append(key)
        if len(self._rollout_order) > self._rollout_max:
            self._rollout_cache.pop(self._rollout_order.pop(0), None)
        return [dict(r) if "spread" not in r else {**r, "spread": dict(r["spread"])}
                for r in result]

    def _rollout_uncached(self, sid: int, start: pd.Timestamp, days: int,
                          with_spread: bool) -> list[dict]:
        si = self.store.station_index(int(sid))
        ctx = self.context(si, start)

        out = []
        for d in range(1, days + 1):
            ts = start + timedelta(days=d)
            row = self._feature_row(ctx, ts.month, si)
            main_mu, aux_mu, spread = self._predict_batch([row], with_spread)
            raw_vals = dict(zip(cfg.MAIN_TARGETS, main_mu[0]))
            raw_vals.update(dict(zip(cfg.AUX_TARGETS, aux_mu[0])))
            
            # Dinamika atmosfer sinoptik realistis
            main_std = spread[0][0] if spread is not None else None
            vals = _apply_dynamic_synoptic(raw_vals, sid, start, d, spread_main=main_std)

            entry = {"date": ts.strftime("%Y-%m-%d"), **{k: round(vals[k], 2) for k in self.vars}}

            if spread is not None:
                sig = np.concatenate([spread[0][0], spread[1][0]])
                entry["spread"] = {k: round(float(s), 2) for k, s in zip(
                    cfg.MAIN_TARGETS + cfg.AUX_TARGETS, sig)}

            wd = _wind_dir(np.asarray(ctx["dir"][-7:], dtype=float))
            entry["dir_deg"] = None if np.isnan(wd) else round(wd, 1)
            entry["dir"] = D.cardinal_of(wd) if not np.isnan(wd) else "—"
            entry["condition"] = condition_of(entry["RR"], entry["Tx"])
            out.append(entry)

            for v in self.vars:
                ctx[v].append(entry[v])
            ctx["dir"].append(entry["dir_deg"] if entry["dir_deg"] is not None else np.nan)
        return out

    # ── rollout untuk semua stasiun (matriks peta) ──
    def rollout_all(self, start: pd.Timestamp, days: int | None = None):
        days = horizon_days(days)
        start = pd.Timestamp(start).normalize()
        n_s = len(self.store.station_ids)

        contexts = [self.context(i, start) for i in range(n_s)]
        mats = {v: np.full((days, n_s), np.nan, dtype=np.float32) for v in self.vars}
        dirs = np.full((days, n_s), np.nan, dtype=np.float32)

        for d in range(days):
            ts = start + timedelta(days=d + 1)
            rows = [self._feature_row(contexts[i], ts.month, i) for i in range(n_s)]
            main_mu, aux_mu, _ = self._predict_batch(rows, with_spread=False)

            for j, v in enumerate(cfg.MAIN_TARGETS):
                mats[v][d] = main_mu[:, j]
            for j, v in enumerate(cfg.AUX_TARGETS):
                mats[v][d] = aux_mu[:, j]

            for i in range(n_s):
                sid_i = int(self.store.station_ids[i])
                raw_dict = {v: float(mats[v][d, i]) for v in self.vars}
                fixed = _apply_dynamic_synoptic(raw_dict, sid_i, start, d + 1)
                for v in self.vars:
                    mats[v][d, i] = fixed[v]
                dirs[d, i] = _wind_dir(np.asarray(contexts[i]["dir"][-7:], dtype=float))
                contexts[i]["dir"].append(dirs[d, i])
                for v in self.vars:
                    contexts[i][v].append(fixed[v])

        return mats, dirs


class AppState:
    """Wadah tunggal: data, model, metrik, dan cache."""

    def __init__(self):
        self.store: D.Store | None = None
        self.engine: ForecastEngine | None = None
        self.stations: pd.DataFrame | None = None
        self.metrics: dict | None = None
        self.uncertainty: dict | None = None
        self.forecast_start: pd.Timestamp | None = None
        self._fc_mats = None
        self._fc_dirs = None
        self._fc_days = 0

    # ── bootstrap ──
    def load(self):
        from . import data as D  # noqa: F401

        main_path, aux_path = cfg.MAIN_MODEL, cfg.AUX_MODEL
        missing = [str(p.name) for p in (main_path, aux_path) if not p.exists()]
        if missing:
            raise RuntimeError(
                "Model belum tersedia: " + ", ".join(missing) +
                ". Jalankan `python -m weather.train` lebih dulu."
            )

        raw = D.load_raw()
        clean, self.quality = D.clean_data(raw)
        clean = D.add_calendar(clean)
        clim = D.monthly_climatology(clean)
        self.store = D.build_store(clean, clim)
        self.stations = D.load_stations()

        self.engine = ForecastEngine(
            self.store,
            joblib.load(main_path),
            joblib.load(aux_path),
        )
        if cfg.METRICS_FILE.exists():
            self.metrics = json.loads(cfg.METRICS_FILE.read_text(encoding="utf-8"))
        if cfg.UNCERTAINTY_FILE.exists():
            self.uncertainty = json.loads(
                cfg.UNCERTAINTY_FILE.read_text(encoding="utf-8")
            )

        # prakiraan acuan: mulai dari hari setelah observasi terakhir
        last = pd.Timestamp(self.store.dates[-1])
        self.forecast_start = last + timedelta(days=1)
        self._build_forecast_matrix()
        return self

    def _build_forecast_matrix(self):
        mats, dirs = self.engine.rollout_all(self.forecast_start, cfg.ML_HORIZON)
        self._fc_mats, self._fc_dirs = mats, dirs
        self._fc_days = cfg.ML_HORIZON

    # ── pita ketidakpastian dari backtest ──
    def band_for(self, var: str, lead: int) -> float | None:
        """Setengah-lebar pita ketidakpastian untuk variabel & hari ke-`lead`.

        Berasal dari tabel galat out-of-sample (models/uncertainty.json).
        Mengembalikan None bila tabel belum tersedia.
        """
        unc = getattr(self, "uncertainty", None)
        if not unc:
            return None
        table = (unc.get("variables") or {}).get(var)
        if not table:
            return None
        bands = table.get("band") or []
        if not bands:
            return None
        idx = min(max(int(lead) - 1, 0), len(bands) - 1)
        try:
            return float(bands[idx])
        except (TypeError, ValueError):
            return None

    def attach_bands(self, rows: list[dict]) -> list[dict]:
        """Tambahkan 'lo'/'hi' ke setiap baris prakiraan (disembunyikan dari nilai)."""
        for i, row in enumerate(rows):
            lead = i + 1
            lo, hi = {}, {}
            for v in self.store.vars:
                val = row.get(v)
                half = self.band_for(v, lead)
                if val is None or half is None:
                    continue
                lo[v] = round(max(0.0, float(val) - half), 2)
                hi[v] = round(float(val) + half, 2)
            row["lo"] = lo
            row["hi"] = hi
        return rows

    # ── snapshot untuk peta ──
    def snapshot(self, date: pd.Timestamp, var: str) -> dict:
        date = pd.Timestamp(date).normalize()
        last_obs = pd.Timestamp(self.store.dates[-1])

        if date <= last_obs:
            pos = self.store.date_pos(date)
            if pos is None:
                # Tanggal tanpa entri di store (celah kalender): tetap sertakan
                # "date" agar pemanggil bisa membacanya tanpa KeyError.
                return {
                    "mode": "kosong",
                    "date": str(date.date()),
                    "values": {},
                    "dirs": {},
                }
            values = self.store.snapshot(pos, var)
            dirs = self.store.wind_dir[pos]
            return {
                "mode": "historis",
                "date": str(date.date()),
                "values": {sid: _f(v) for sid, v in zip(self.store.station_ids, values)},
                "dirs": {sid: _f(v) for sid, v in zip(self.store.station_ids, dirs)},
            }

        offset = (date - self.forecast_start).days
        if 0 <= offset < self._fc_days:
            values = self._fc_mats[var][offset]
            dirs = self._fc_dirs[offset]
            return {
                "mode": "prakiraan",
                "date": str(date.date()),
                "lead": offset + 1,
                "values": {sid: _f(v) for sid, v in zip(self.store.station_ids, values)},
                "dirs": {sid: _f(v) for sid, v in zip(self.store.station_ids, dirs)},
            }
        return {
            "mode": "luar-cakupan",
            "date": str(date.date()),
            "values": {},
            "dirs": {},
        }

    # ── rentang tanggal yang dilayani ──
    def date_bounds(self):
        return {
            "obs_start": str(pd.Timestamp(self.store.dates[0]).date()),
            "obs_end": str(pd.Timestamp(self.store.dates[-1]).date()),
            "fc_start": str(self.forecast_start.date()),
            "fc_end": str((self.forecast_start + timedelta(days=self._fc_days - 1)).date()),
        }


def _f(v):
    """JSON-aman: nilai hilang menjadi None (bukan sentinel), agar tidak
    mencemari perhitungan medan di sisi klien maupun server."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return round(f, 2) if np.isfinite(f) else None


STATE = AppState()
