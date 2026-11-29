"""Aplikasi Flask: API + antarmuka peta bergaya Windy."""
from __future__ import annotations

import time
from datetime import timedelta

import numpy as np
import pandas as pd
from flask import Flask, Response, jsonify, render_template, request

from . import config as cfg
from . import data as D
from . import field as F
from . import forecast as FC
from . import seasonal as S

app = Flask(
    __name__,
    template_folder=str(cfg.WEB_DIR / "templates"),
    static_folder=str(cfg.WEB_DIR / "static"),
)
app.json.sort_keys = False

# ── state & cache ──
_LAYER_CACHE: dict[tuple[str, str], tuple[bytes, tuple[float, float]]] = {}
_LAYER_CACHE_ORDER: list[tuple[str, str]] = []
_LAYER_CACHE_MAX = 220

_META = None


def meta() -> dict:
    """Metadata stasiun + konfigurasi variabel (dibangun sekali)."""
    global _META
    if _META is not None:
        return _META

    st = FC.STATE.stations
    stations = []
    for row in st.itertuples():
        stations.append({
            "id": int(row.station_id),
            "name": row.station_name,
            "region": row.region_name,
            "province": row.province_name,
            "lat": round(float(row.latitude), 4),
            "lon": round(float(row.longitude), 4),
        })
    stations.sort(key=lambda s: s["name"])

    _META = {
        "stations": stations,
        "variables": [
            {
                "key": v,
                "label": F.LABELS[v][0],
                "unit": F.LABELS[v][1],
                "ramp": F.RAMPS[v],
            }
            for v in FC.STATE.store.vars
        ],
        "extraLayers": [
            {
                "key": "arah",
                "label": "Arah mata angin",
                "unit": "",
                "ramp": ["#38bdf8", "#a78bfa"],
            }
        ],
        "bounds": {
            "obsStart": FC.STATE.date_bounds()["obs_start"],
            "obsEnd": FC.STATE.date_bounds()["obs_end"],
            "fcStart": FC.STATE.date_bounds()["fc_start"],
            "fcEnd": FC.STATE.date_bounds()["fc_end"],
        },
        "mlHorizon": cfg.ML_HORIZON,
        "conditions": cfg.CONDITIONS,
        "conditionColors": F.COND_COLORS,
        "model": FC.STATE.metrics or {},
    }
    return _META


def _cache_get(key):
    return _LAYER_CACHE.get(key)


def _cache_put(key, value):
    if key in _LAYER_CACHE:
        _LAYER_CACHE[key] = value
        return
    _LAYER_CACHE[key] = value
    _LAYER_CACHE_ORDER.append(key)
    if len(_LAYER_CACHE_ORDER) > _LAYER_CACHE_MAX:
        old = _LAYER_CACHE_ORDER.pop(0)
        _LAYER_CACHE.pop(old, None)


def _clamp_ref(ref: pd.Timestamp):
    """Batasi tanggal acuan ke rentang yang benar-benar dilayani aplikasi."""
    store = FC.STATE.store
    lo = pd.Timestamp(store.dates[0])
    hi = FC.STATE.forecast_start + timedelta(days=cfg.ML_HORIZON - 1)
    if ref < lo or ref > hi:
        return None
    return ref


def _parse_layer_date(raw: str | None):
    """Validasi tanggal lapisan peta.

    Mengembalikan (iso, error). Tanggal yang tidak valid atau di luar cakupan
    menghasilkan error deskriptif, bukan pengecualian 500.
    """
    if not raw:
        return meta()["bounds"]["obsEnd"], None
    try:
        ref = pd.Timestamp(raw).normalize()
    except (ValueError, TypeError):
        return None, f"format tanggal tidak dikenal: {raw}"
    if pd.isna(ref):
        return None, f"format tanggal tidak dikenal: {raw}"
    if _clamp_ref(ref) is None:
        b = FC.STATE.date_bounds()
        return None, (
            f"tanggal {ref.date()} di luar cakupan aplikasi "
            f"({b['obs_start']} s.d. {b['fc_end']})"
        )
    return str(ref.date()), None


def _station_arrays(sids):
    meta_map = FC.STATE.stations.set_index("station_id")
    sub = meta_map.loc[sids]
    return sub["latitude"].to_numpy(), sub["longitude"].to_numpy()


def build_layer(var: str, date: str):
    """Hitung PNG lapisan + rentang legenda untuk satu variabel & tanggal."""
    key = (var, date)
    hit = _cache_get(key)
    if hit is not None:
        return hit

    snap = FC.STATE.snapshot(date, var)
    sids = [s for s, v in (snap["values"] or {}).items() if v is not None]
    if not sids:
        png, rng = F.render_field(var, [], [], [])
    else:
        vals = np.array([snap["values"][s] for s in sids], dtype=float)
        lats, lons = _station_arrays(sids)
        png, rng = F.render_field(var, lats, lons, vals)

    _cache_put(key, (png, rng))
    return png, rng


# ══════════════════════════════════════════════════════════════
# ROUTES
# ══════════════════════════════════════════════════════════════
@app.route("/")
def index():
    cfg.WEB_DIR.joinpath("templates").mkdir(parents=True, exist_ok=True)
    return render_template("index.html")


@app.route("/api/bootstrap")
def api_bootstrap():
    data = meta()
    return jsonify({
        "stations": data["stations"],
        "variables": data["variables"],
        "extraLayers": data["extraLayers"],
        "bounds": data["bounds"],
        "mlHorizon": data["mlHorizon"],
        "conditions": data["conditions"],
        "conditionColors": data["conditionColors"],
    })


@app.route("/api/layer")
def api_layer():
    var = request.args.get("var", "Tavg")

    date, err = _parse_layer_date(request.args.get("date"))
    if err:
        return jsonify({"error": err}), 400

    if var != "kondisi" and var not in FC.STATE.store.vars:
        return jsonify({"error": f"variabel tidak dikenal: {var}"}), 400

    if var == "kondisi":
        return _layer_conditions(date)

    snap = FC.STATE.snapshot(date, var)
    png, (vmin, vmax) = build_layer(var, date)

    return jsonify({
        "mode": snap["mode"],
        "date": snap["date"],
        "lead": snap.get("lead"),
        "image": f"/api/layer.png?var={var}&date={date}",
        "legend": {
            "min": vmin,
            "max": vmax,
            "ticks": F.legend_ticks(vmin, vmax),
            "unit": F.LABELS[var][1],
            "label": F.LABELS[var][0],
            "ramp": F.RAMPS[var],
        },
        "values": snap["values"],
        "dirs": snap.get("dirs", {}),
    })


def _conditions_at(date: str) -> dict:
    """Kondisi cuaca per stasiun pada satu tanggal (dari RR & Tx)."""
    rr_snap = FC.STATE.snapshot(date, "RR")
    tx_snap = FC.STATE.snapshot(date, "Tx")
    out = {}
    for sid, rr in (rr_snap["values"] or {}).items():
        tx = (tx_snap["values"] or {}).get(sid)
        if rr is None or tx is None:
            continue
        out[int(sid)] = FC.condition_of(rr, tx)
    return out


def build_condition_layer(date: str):
    """PNG peta kategori kondisi + legenda kategori."""
    key = ("kondisi", date)
    hit = _cache_get(key)
    if hit is not None:
        return hit

    per_station = _conditions_at(date)
    sids = list(per_station)
    if sids:
        lats, lons = _station_arrays(sids)
        png, legend = F.render_conditions(lats, lons, [per_station[s] for s in sids])
    else:
        png, legend = F.render_conditions([], [], [])

    _cache_put(key, (png, legend))
    return png, legend


def _layer_conditions(date: str):
    snap_mode = FC.STATE.snapshot(date, "RR")
    png, legend = build_condition_layer(date)
    per_station = _conditions_at(date)

    counts: dict[str, int] = {}
    for c in per_station.values():
        counts[c] = counts.get(c, 0) + 1

    return jsonify({
        "mode": snap_mode["mode"],
        "date": snap_mode["date"],
        "lead": snap_mode.get("lead"),
        "image": f"/api/layer.png?var=kondisi&date={date}",
        "categorical": True,
        "legend": {"items": legend},
        "values": {str(k): v for k, v in per_station.items()},
        "dirs": snap_mode.get("dirs", {}),
        "counts": counts,
    })


@app.route("/api/layer.png")
def api_layer_png():
    var = request.args.get("var", "Tavg")

    date, err = _parse_layer_date(request.args.get("date"))
    if err:
        return Response(
            jsonify({"error": err}).get_data(as_text=False),
            status=400,
            mimetype="application/json",
        )

    if var == "kondisi":
        png, _ = build_condition_layer(date)
        resp = Response(png, mimetype="image/png")
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp
    if var not in FC.STATE.store.vars:
        return jsonify({"error": f"variabel tidak dikenal: {var}"}), 400

    png, _ = build_layer(var, date)
    resp = Response(png, mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@app.route("/api/station/<int:sid>")
def api_station(sid):
    """Rangkaian historis 30 hari + prakiraan untuk meteogram stasiun."""
    date = request.args.get("date")
    days = int(request.args.get("days", cfg.ML_HORIZON))
    days = FC.horizon_days(days)   # maksimal 7 hari, berapapun nilai ?days=

    store = FC.STATE.store
    try:
        si = store.station_index(sid)
    except ValueError:
        return jsonify({"error": "stasiun tidak ditemukan"}), 404

    info = FC.STATE.stations[FC.STATE.stations["station_id"] == sid].iloc[0]
    ref = pd.Timestamp(date).normalize() if date else pd.Timestamp(store.dates[-1])
    ref = _clamp_ref(ref)
    if ref is None:
        return jsonify({"error": "tanggal di luar cakupan data"}), 400

    # Rangkaian historis: 30 hari sebelum tanggal acuan (dipotong di batas observasi)
    dates = pd.DatetimeIndex(store.dates)
    end_pos = int(np.searchsorted(dates, ref.to_datetime64(), side="right"))
    lo = max(0, end_pos - 30)
    hist_dates = dates[lo:end_pos]
    history = {
        "dates": [d.strftime("%Y-%m-%d") for d in hist_dates],
        "series": {
            v: [round(float(x), 2) if np.isfinite(x) else None
                for x in store.values[lo:end_pos, si, i]]
            for i, v in enumerate(store.vars)
        },
    }

    # Prakiraan mulai hari setelah tanggal acuan, dipotong di ujung jendela
    start = ref
    last_obs = pd.Timestamp(store.dates[-1])
    if start > last_obs:
        start = last_obs
    remaining = int((FC.STATE.forecast_start + timedelta(days=cfg.ML_HORIZON - 1) - ref).days)
    days = max(1, min(days, remaining))
    fc = FC.STATE.engine.rollout(sid, start, days=days, with_spread=True)
    FC.STATE.attach_bands(fc)

    return jsonify({
        "station": {
            "id": int(info["station_id"]),
            "name": info["station_name"],
            "region": info["region_name"],
            "province": info["province_name"],
            "lat": float(info["latitude"]),
            "lon": float(info["longitude"]),
        },
        "history": history,
        "forecast": fc,
        "mlHorizon": cfg.ML_HORIZON,
    })


@app.route("/api/station/<int:sid>/at")
def api_station_at(sid):
    """Seluruh variabel + kondisi cuaca untuk satu stasiun pada satu tanggal."""
    date = request.args.get("date")
    store = FC.STATE.store
    try:
        si = store.station_index(sid)
    except ValueError:
        return jsonify({"error": "stasiun tidak ditemukan"}), 404

    ref_date = str(date) if date else str(store.dates[-1])[:10]
    ref = pd.Timestamp(ref_date).normalize()
    ref = _clamp_ref(ref)
    if ref is None:
        return jsonify({"error": "tanggal di luar cakupan data"}), 400

    values = {}
    if ref <= pd.Timestamp(store.dates[-1]):
        pos = store.date_pos(ref)
        if pos is not None:
            for i, v in enumerate(store.vars):
                val = float(store.values[pos, si, i])
                values[v] = round(val, 2) if np.isfinite(val) else None
            wd = float(store.wind_dir[pos, si])
            values["dir_deg"] = round(wd, 1) if np.isfinite(wd) else None
        mode = "historis"
        lead = None
    else:
        info = FC.STATE.engine.rollout(
            sid, min(ref - timedelta(days=1), pd.Timestamp(store.dates[-1])),
            days=1, with_spread=False,
        )
        row = info[0] if info else {}
        for v in store.vars:
            values[v] = row.get(v)
        values["dir_deg"] = row.get("dir_deg")
        mode = "prakiraan"
        lead = int((ref - FC.STATE.forecast_start).days) + 1

    rr = values.get("RR")
    tx = values.get("Tx")
    cond = FC.condition_of(rr if rr is not None else 0.0, tx if tx is not None else 0.0)

    return jsonify({
        "station_id": int(sid),
        "date": ref.strftime("%Y-%m-%d"),
        "mode": mode,
        "lead": lead,
        "values": values,
        "direction": D.cardinal_of(values.get("dir_deg")),
        "condition": cond,
    })


@app.route("/api/station/<int:sid>/seasonal")
def api_station_seasonal(sid):
    """Proyeksi musiman 1-3 tahun dengan agregat mingguan.

    Bukan prakiraan harian: nilai dihitung dari pola mingguan historis
    per stasiun (2010-2020) dan rentang P10-P90 antar-tahun.
    """
    try:
        years = int(request.args.get("years", 1))
    except (TypeError, ValueError):
        years = 1
    years = max(1, min(years, cfg.SEASONAL_YEARS_MAX))

    store = FC.STATE.store
    try:
        si = store.station_index(sid)
    except ValueError:
        return jsonify({"error": "stasiun tidak ditemukan"}), 404

    info = FC.STATE.stations[FC.STATE.stations["station_id"] == sid].iloc[0]
    start = FC.STATE.forecast_start
    weeks = S.weekly_projection(store, si, start, years)

    return jsonify({
        "station": {
            "id": int(info["station_id"]),
            "name": info["station_name"],
            "region": info["region_name"],
            "province": info["province_name"],
        },
        "method": "seasonal-climatology",
        "note": (
            "Proyeksi musiman mingguan dari pola historis 2010-2020. "
            "Bukan prakiraan cuaca harian; pita menunjukkan rentang P10-P90 antar-tahun."
        ),
        "source": {
            "start": str(pd.Timestamp(store.dates[0]).date()),
            "end": str(pd.Timestamp(store.dates[-1]).date()),
        },
        "start": weeks[0]["start"] if weeks else None,
        "end": weeks[-1]["end"] if weeks else None,
        "years": years,
        "weeksPerYear": cfg.SEASONAL_WEEKS,
        "weeks": weeks,
    })


@app.route("/api/dirs")
def api_dirs():
    """Arah mata angin per stasiun pada satu tanggal.

    Memakai ddd_x (derajat) untuk observasi dan arah hasil rollout untuk
    prakiraan, lalu menerjemahkannya ke kardinal 8 arah.
    """
    date, err = _parse_layer_date(request.args.get("date"))
    if err:
        return jsonify({"error": err}), 400

    snap = FC.STATE.snapshot(date, "Tavg")
    dirs = snap.get("dirs") or {}

    rows = []
    counts: dict[str, int] = {}
    for sid, deg in dirs.items():
        if deg is None:
            continue
        card = D.cardinal_of(float(deg))
        if card == "—":
            continue
        counts[card] = counts.get(card, 0) + 1
        rows.append({
            "id": int(sid),
            "deg": round(float(deg), 1),
            "cardinal": card,
        })

    return jsonify({
        "mode": snap["mode"],
        "date": snap["date"],
        "lead": snap.get("lead"),
        "dirs": rows,
        "counts": counts,
        "cardinals": D.CARDINALS,
    })


@app.route("/api/metrics")
def api_metrics():
    return jsonify(FC.STATE.metrics or {})


@app.route("/api/uncertainty")
def api_uncertainty():
    """Tabel pita ketidakpastian hasil backtest (lihat weather/calibrate.py)."""
    return jsonify(getattr(FC.STATE, "uncertainty", None) or {})


@app.route("/api/health")
def api_health():
    return jsonify({"status": "ok", "loaded": FC.STATE.store is not None})


def create_app() -> Flask:
    """Muat data & model sebelum server menerima permintaan."""
    t0 = time.time()
    FC.STATE.load()
    meta()
    app.logger.info("Aplikasi siap dalam %.1f s", time.time() - t0)
    return app


def main() -> None:
    create_app()
    print("=" * 62)
    print(f"  IntipCuaca  ·  prakiraan {cfg.ML_HORIZON} hari + proyeksi musiman 1–3 tahun")
    print("  Buka:  http://127.0.0.1:5000")
    print("=" * 62)
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)


if __name__ == "__main__":
    main()
