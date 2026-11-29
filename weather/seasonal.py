"""Proyeksi musiman mingguan dari klimatologi historis.

Ini BUKAN prakiraan cuaca harian. Untuk rentang setahun atau beberapa tahun,
model autoregresif 7 hari tidak lagi valid. Yang dilakukan di sini adalah
menghitung pola mingguan rata-rata per stasiun dari seluruh periode observasi
(2010-2020), beserta rentang antar-tahun (persentil 10-90) sebagai gambaran
variabilitas musiman.
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np
import pandas as pd

from . import config as cfg

SMOOTH_WEEKS = 2       # penghalusan sirkular +/- 2 minggu agar kurva tidak bergerigi
LOW_PCT, HIGH_PCT = 10, 90


def _num(value, digits: int = 2):
    """Nilai JSON-aman: NaN/inf menjadi None."""
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return round(out, digits) if np.isfinite(out) else None


def _smooth(values: np.ndarray) -> np.ndarray:
    """Rata-rata bergerak sirkular yang aman terhadap NaN."""
    n = len(values)
    out = np.full(n, np.nan, dtype=float)
    if n == 0:
        return out
    for i in range(n):
        idx = [(i + j) % n for j in range(-SMOOTH_WEEKS, SMOOTH_WEEKS + 1)]
        chunk = np.asarray(values)[idx]
        chunk = chunk[np.isfinite(chunk)]
        if chunk.size:
            out[i] = float(chunk.mean())
    return out


def _condition_of(rr_daily: float | None, tx: float | None) -> str | None:
    if rr_daily is None or tx is None:
        return None
    if rr_daily >= cfg.RR_HEAVY:
        return "Hujan Lebat"
    if rr_daily >= cfg.RR_LIGHT:
        return "Hujan Ringan"
    if tx >= cfg.TX_HOT:
        return "Panas Terik"
    return "Cerah"


def _weekly_stats(store, si: int):
    """Pola mingguan per variabel: (median/mean, P10, P90) untuk 52 minggu.

    Blok minggu mengikuti kalender tetap 7 hari dari 1 Januari (1-7, 8-14, ...).
    Hari ke-365/366 tidak dipakai agar semua tahun punya 52 blok yang sama.
    """
    dates = pd.DatetimeIndex(store.dates)
    frame = pd.DataFrame(store.values[:, si, :], index=dates, columns=store.vars)

    doy = dates.dayofyear.to_numpy()
    keep = doy <= cfg.SEASONAL_WEEKS * 7
    frame = frame.loc[keep].copy()
    frame["year"] = dates[keep].year
    frame["week"] = ((doy[keep] - 1) // 7).astype(int)

    g = frame.groupby(["year", "week"], sort=True)
    weekly = pd.DataFrame({
        "Tavg": g["Tavg"].mean(),
        "Tn": g["Tn"].mean(),
        "Tx": g["Tx"].mean(),
        # RR adalah total hujan selama blok 7 hari, bukan rata-rata harian
        "RR": g["RR"].sum(min_count=1),
        "RH_avg": g["RH_avg"].mean(),
        "ss": g["ss"].mean(),
        "ff_avg": g["ff_avg"].mean(),
    })

    wet = (
        frame.assign(wet=(frame["RR"] >= cfg.RR_LIGHT).astype(float))
        .groupby(["year", "week"])["wet"].sum()
    )

    stats = {}
    for var in store.vars:
        table = weekly[var].unstack("week").reindex(columns=range(cfg.SEASONAL_WEEKS))
        arr = table.to_numpy(dtype=float)       # (tahun, 52)
        center = np.nanmean(arr, axis=0)
        low = np.nanpercentile(arr, LOW_PCT, axis=0)
        high = np.nanpercentile(arr, HIGH_PCT, axis=0)

        center = _smooth(center)
        low = np.minimum(_smooth(low), center)
        high = np.maximum(_smooth(high), center)
        stats[var] = (center, low, high)

    wet_table = wet.unstack("week").reindex(columns=range(cfg.SEASONAL_WEEKS))
    stats["rain_days"] = _smooth(np.nanmean(wet_table.to_numpy(dtype=float), axis=0))
    return stats


def weekly_projection(store, si: int, start, years: int = 1):
    """Baris proyeksi mingguan untuk satu stasiun.

    Nilai RR adalah total mm per minggu; variabel lain adalah rata-rata mingguan.
    `lo`/`hi` adalah persentil 10/90 antar-tahun dari pola historis.
    """
    years = max(1, min(int(years), cfg.SEASONAL_YEARS_MAX))
    start = pd.Timestamp(start).normalize()
    stats = _weekly_stats(store, si)

    rows = []
    for year_idx in range(years):
        for week_idx in range(cfg.SEASONAL_WEEKS):
            ws = start + timedelta(days=(year_idx * cfg.SEASONAL_WEEKS + week_idx) * 7)
            we = ws + timedelta(days=6)

            values, lo, hi = {}, {}, {}
            for var in store.vars:
                center, low, high = stats[var]
                values[var] = _num(center[week_idx])
                lo[var] = _num(low[week_idx])
                hi[var] = _num(high[week_idx])

            rr_daily = None if values["RR"] is None else values["RR"] / 7.0
            rows.append({
                "week": year_idx * cfg.SEASONAL_WEEKS + week_idx + 1,
                "year": year_idx + 1,
                "weekOfYear": week_idx + 1,
                "start": ws.strftime("%Y-%m-%d"),
                "end": we.strftime("%Y-%m-%d"),
                **values,
                "lo": lo,
                "hi": hi,
                "rain_days": _num(stats["rain_days"][week_idx], 1),
                "condition": _condition_of(rr_daily, values["Tx"]),
            })
    return rows
