"""Lapisan data: pemuatan, pembersihan, feature engineering, dan store siap-saji."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as cfg

TEMP_COLS = ["Tn", "Tavg", "Tx"]
SENSOR_COLS = ["Tn", "Tx", "Tavg", "RH_avg", "RR", "ss", "ff_avg"]
STORE_VARS = ["Tavg", "Tn", "Tx", "RR", "RH_avg", "ss", "ff_avg"]

CARDINALS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


# ══════════════════════════════════════════════════════════════
# LOAD
# ══════════════════════════════════════════════════════════════
def load_raw() -> pd.DataFrame:
    df = pd.read_csv(cfg.DATA_CSV, parse_dates=["date"], dayfirst=True)
    df = df.sort_values(["station_id", "date"]).reset_index(drop=True)
    return df


def load_stations() -> pd.DataFrame:
    st = pd.read_csv(cfg.STATION_CSV)
    pr = pd.read_csv(cfg.PROVINCE_CSV)
    st = st.merge(pr, on="province_id", how="left")
    st["station_name"] = st["station_name"].str.replace(r"\s+", " ", regex=True).str.strip()
    st["region_name"] = st["region_name"].str.replace(r"\s+", " ", regex=True).str.strip()
    st["province_name"] = st["province_name"].fillna("Tidak diketahui")
    return st


# ══════════════════════════════════════════════════════════════
# CLEAN
# ══════════════════════════════════════════════════════════════
def clean_data(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Membersihkan data mentah mengikuti notebook UAS (sensor sentinel,
    konsistensi termal, batas fisis atmosfer tropis, interpolasi per stasiun)."""
    df = df.copy()
    report: dict = {}

    # 1. Sentinel BMKG: 8888 = trace rain / galat, 9999 = sensor rusak
    if "RR" in df:
        df["RR"] = df["RR"].replace(8888, 0.0)
    for col in SENSOR_COLS:
        df[col] = df[col].replace({9999: np.nan, 8888: np.nan})

    report["sentinels_removed"] = int(
        df[["Tn", "Tx", "Tavg", "RH_avg", "RR", "ss", "ff_avg"]].isna().sum().sum()
    )

    # 2. Konsistensi termal Tn <= Tavg <= Tx
    swap = (df["Tn"].notna()) & (df["Tx"].notna()) & (df["Tn"] > df["Tx"])
    report["thermal_swapped"] = int(swap.sum())
    if report["thermal_swapped"]:
        df.loc[swap, ["Tn", "Tx"]] = df.loc[swap, ["Tx", "Tn"]].to_numpy()

    valid = df[["Tavg", "Tn", "Tx"]].notna().all(axis=1)
    df.loc[valid, "Tavg"] = df.loc[valid, "Tavg"].clip(
        lower=df.loc[valid, "Tn"], upper=df.loc[valid, "Tx"]
    )

    # 3. Batas fisis atmosfer tropis
    df.loc[df["RR"] < 0, "RR"] = 0.0
    df.loc[df["RR"] > 350.0, "RR"] = np.nan
    df.loc[df["ss"] < 0, "ss"] = 0.0
    df.loc[df["ss"] > 12.0, "ss"] = np.nan
    df.loc[(df["RH_avg"] < 10.0) | (df["RH_avg"] > 100.0), "RH_avg"] = np.nan
    df.loc[df["ff_avg"] < 0, "ff_avg"] = 0.0
    df.loc[df["ff_avg"] > 35.0, "ff_avg"] = np.nan
    for col in TEMP_COLS:
        df.loc[(df[col] < -5.0) | (df[col] > 50.0), col] = np.nan
    df.loc[(df["ddd_x"] < 0) | (df["ddd_x"] > 360.0), "ddd_x"] = np.nan

    report["missing_before_interp"] = {c: int(df[c].isna().sum()) for c in SENSOR_COLS}

    # 4. Interpolasi linier dua arah per stasiun
    for col in SENSOR_COLS:
        df[col] = df.groupby("station_id")[col].transform(
            lambda s: s.interpolate(method="linear", limit_direction="both")
        )
        df[col] = df.groupby("station_id")[col].transform(lambda s: s.bfill().ffill())

    # 5. Fallback median stasiun lalu nasional
    for col in SENSOR_COLS:
        if df[col].isna().any():
            df[col] = df.groupby("station_id")[col].transform(lambda s: s.fillna(s.median()))
        if df[col].isna().any():
            df[col] = df[col].fillna(df[col].median())

    # 6. Arah/kecepatan angin maksimum — hanya untuk tampilan, boleh kosong
    for col in ["ddd_x", "ff_x"]:
        if col in df:
            df[col] = df.groupby("station_id")[col].transform(
                lambda s: s.interpolate(method="linear", limit_direction="both")
            ).bfill().ffill()

    report["missing_after_interp"] = {c: int(df[c].isna().sum()) for c in SENSOR_COLS}
    return df, report


# ══════════════════════════════════════════════════════════════
# FEATURES
# ══════════════════════════════════════════════════════════════
def add_calendar(df: pd.DataFrame) -> pd.DataFrame:
    month = df["date"].dt.month
    doy = df["date"].dt.dayofyear
    df["month"] = month
    df["month_sin"] = np.sin(2 * np.pi * month / 12)
    df["month_cos"] = np.cos(2 * np.pi * month / 12)
    df["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    return df


def monthly_climatology(df: pd.DataFrame) -> dict[str, np.ndarray]:
    """Rata-rata bulanan per stasiun untuk setiap variabel, [12, n_station]."""
    out = {}
    for var in STORE_VARS + ["ff_x", "ddd_x"]:
        tbl = (
            df.groupby(["month", "station_id"])[var]
            .mean()
            .unstack("station_id")
            .reindex(index=range(1, 13))
        )
        out[var] = tbl
    return out


def build_training_frame(clean: pd.DataFrame, clim: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Feature engineering global (per stasiun) + kolom fitur iklim."""
    df = clean
    g = df.groupby("station_id")

    f = pd.DataFrame(index=df.index)
    f["Tavg_lag1"] = g["Tavg"].shift(1)
    f["Tavg_lag7"] = g["Tavg"].shift(7)
    f["Tavg_roll7"] = g["Tavg"].transform(lambda s: s.rolling(7, min_periods=1).mean())
    f["RH_lag1"] = g["RH_avg"].shift(1)
    f["RH_roll7"] = g["RH_avg"].transform(lambda s: s.rolling(7, min_periods=1).mean())
    f["RR_lag1"] = g["RR"].shift(1)
    f["RR_roll7"] = g["RR"].transform(lambda s: s.rolling(7, min_periods=1).mean())
    f["ss_lag1"] = g["ss"].shift(1)
    f["ss_roll7"] = g["ss"].transform(lambda s: s.rolling(7, min_periods=1).mean())
    f["Tx_lag1"] = g["Tx"].shift(1)
    f["Tn_lag1"] = g["Tn"].shift(1)
    f["ff_lag1"] = g["ff_avg"].shift(1)
    f["ff_roll7"] = g["ff_avg"].transform(lambda s: s.rolling(7, min_periods=1).mean())

    m = df["date"].dt.month.to_numpy()
    f["month_sin"] = np.sin(2 * np.pi * m / 12)
    f["month_cos"] = np.cos(2 * np.pi * m / 12)

    # Klimatologi sebagai fitur penstabil (dihitung dari seluruh periode observasi)
    for var, key in [("RH_avg", "RH_clim"), ("ss", "ss_clim"), ("ff_avg", "ff_clim")]:
        table = clim[var]
        lookup = table.to_numpy()  # [12, n_station]
        sid_index = {sid: i for i, sid in enumerate(table.columns)}
        idx = df["station_id"].map(sid_index).to_numpy()
        f[key] = lookup[m - 1, idx]

    out = pd.concat([df[["date", "station_id", "month"] + STORE_VARS + ["ddd_x"]], f], axis=1)
    return out


# ══════════════════════════════════════════════════════════════
# STORE SIAP-SAJI
# ══════════════════════════════════════════════════════════════
class Store:
    """Array padat [tanggal, stasiun, variabel] untuk pencarian cepat."""

    __slots__ = ("dates", "station_ids", "values", "wind_dir", "wind_max", "clim", "vars")

    def __init__(self, dates, station_ids, values, wind_dir, wind_max, clim, variables):
        self.dates = dates
        self.station_ids = station_ids
        self.values = values
        self.wind_dir = wind_dir
        self.wind_max = wind_max
        self.clim = clim
        self.vars = variables

    @property
    def date_index(self) -> pd.DatetimeIndex:
        return pd.DatetimeIndex(self.dates)

    def date_pos(self, date) -> int | None:
        ts = pd.Timestamp(date)
        pos = self.dates.searchsorted(np.datetime64(ts, "D"))
        if pos < len(self.dates) and self.dates[pos] == np.datetime64(ts, "D"):
            return int(pos)
        return None

    def snapshot(self, pos: int, var: str):
        vi = self.vars.index(var)
        return self.values[pos, :, vi]

    def series(self, sid: int, var: str):
        si = self.station_ids.index(sid)
        vi = self.vars.index(var)
        return self.values[:, si, vi]

    def station_index(self, sid: int) -> int:
        return self.station_ids.index(sid)

    def last_valid_pos(self, si: int) -> int:
        valid = ~np.isnan(self.values[:, si, 0])
        if not valid.any():
            return 0
        return int(np.where(valid)[0][-1])

    def station_climatology(self, si: int, var: str, month: int) -> float:
        return float(self.clim[var][month - 1, si])


def build_store(clean: pd.DataFrame, clim: dict[str, pd.DataFrame]) -> Store:
    station_ids = sorted(clean["station_id"].unique().tolist())
    dates = pd.date_range(clean["date"].min(), clean["date"].max(), freq="D")
    n_d, n_s = len(dates), len(station_ids)

    sid_pos = {sid: i for i, sid in enumerate(station_ids)}
    date_pos = {d: i for i, d in enumerate(dates)}

    values = np.full((n_d, n_s, len(STORE_VARS)), np.nan, dtype=np.float32)
    wind_dir = np.full((n_d, n_s), np.nan, dtype=np.float32)
    wind_max = np.full((n_d, n_s), np.nan, dtype=np.float32)

    vi = {v: i for i, v in enumerate(STORE_VARS)}
    di = clean["date"].map(date_pos).to_numpy()
    si_idx = clean["station_id"].map(sid_pos).to_numpy()
    mask = ~pd.isna(di)
    di, si_idx = di[mask].astype(int), si_idx[mask].astype(int)
    sub = clean.loc[mask]

    for var, idx in vi.items():
        values[di, si_idx, idx] = sub[var].to_numpy(dtype=np.float32)
    wind_dir[di, si_idx] = sub["ddd_x"].to_numpy(dtype=np.float32)
    wind_max[di, si_idx] = sub["ff_x"].to_numpy(dtype=np.float32)

    clim_arr = {}
    for var in STORE_VARS + ["ddd_x"]:
        table = clim[var].reindex(columns=station_ids)
        arr = table.to_numpy(dtype=np.float32)
        # isi celah klimatologi dengan rata-rata kolom lalu rata-rata global
        col_mean = np.nanmean(arr, axis=0)
        arr = np.where(np.isnan(arr), col_mean[None, :], arr)
        arr = np.where(np.isnan(arr), np.nanmean(arr), arr)
        clim_arr[var] = arr

    return Store(dates.to_numpy(), station_ids, values, wind_dir, wind_max, clim_arr, STORE_VARS)


def cardinal_of(deg: float) -> str:
    if deg is None or (isinstance(deg, float) and np.isnan(deg)):
        return "—"
    names = CARDINALS
    idx = int(((deg % 360) + 22.5) // 45) % 8
    return names[idx]
