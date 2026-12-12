"""v2 monthly stage model: per-month features from cache/<site>.csv -> RF class probabilities -> forward-only decoding.

Pure Python. Labels come from the pipeline's own stage dates (labels/stage_dates.yaml) plus blind eye labels of
extra parks (stage_dates_v2.yaml); never from ../validare/.
Classes: 0 neînceput (teren_gol), 1 în construcție (santier + panouri), 2 construit (gata).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestClassifier

HERE = Path(__file__).resolve().parent
PIPE = HERE.parents[1]
CACHE = PIPE / "data" / "v2_aws"
STAGES = ["neînceput", "în construcție", "construit"]

# Fixed before any scoring (see LOG entry P28). Not tuned on ground truth.
PARAMS = {
    "trees": 200,
    "min_samples_leaf": 3,
    "seed": 42,
    "advance_p": 0.10,     # per-month prior probability of moving to the next stage (dev grid on training labels)
    "skip_p": 0.002,      # neînceput -> construit in one month
    "exclude_train": ["ratesti", "ciorani"],  # built / building before the first scene: no "before" year (dev grid)
    "first_month": "2023-01",
    "last_month": "2026-12",
}

BASE = ["ndvi", "ndbi", "bsi", "bright", "blue_red", "b08", "b11", "b12", "b02"]
RING = ["ndvi", "ndbi", "bsi", "bright", "blue_red", "b08", "b11", "b12", "b02"]


def monthly(site_id: str) -> pd.DataFrame:
    f = CACHE / f"{site_id}.csv"
    df = pd.read_csv(f if f.exists() else CACHE / "fresh" / f"{site_id}.csv")
    df = df[df["kept"] == 1].copy()
    df["luna"] = pd.PeriodIndex(df["date"].str[:7], freq="M")
    for f in RING:
        df[f"rel_{f}"] = df[f"{f}_p50"] - df[f"ring_{f}_p50"]
    num = [c for c in df.columns if c not in ("site_id", "scene", "date", "tile", "luna", "kept")]
    months = pd.period_range(PARAMS["first_month"], PARAMS["last_month"], freq="M")
    m = df.groupby("luna")[num].median().reindex(months)
    m["n_obs"] = df.groupby("luna").size().reindex(months, fill_value=0).values
    key = ["ndvi_p50", "ndvi_p25", "ndvi_p75", "bsi_p50", "bright_p50", "b11_p50", "b12_p50", "blue_red_p50",
           "frac_panel_like", "frac_bare_like", "frac_ndvi_lt02", "frac_ndvi_lt03", "ndvi_sd", "b08_sd",
           "rel_ndvi", "rel_bsi", "rel_bright", "rel_b11", "rel_blue_red", "rel_b08"]
    # same calendar month: last year, and the park's own earliest year (2023) as a fixed reference
    for k in key:
        m[f"{k}_yoy"] = m[k] - m[k].shift(12)
        ref = m[k].iloc[:12].values
        m[f"{k}_vs2023"] = m[k] - np.tile(ref, len(m) // 12 + 1)[: len(m)]
    # smoothed leaf-on context: rolling 3-month median of the key features (fills single gaps)
    for k in key:
        m[f"{k}_r3"] = m[k].rolling(3, min_periods=1, center=True).median()
    # longer context: a park changes for good, fields change every season. Trailing and forward 12-month windows
    # (monitoring is retrospective, like stage.py's "event must last through the next peak season").
    for k in ["ndvi_p50", "ndvi_p75", "ndvi_p90", "rel_ndvi", "frac_ndvi_lt03", "frac_panel_like", "frac_bare_like",
              "b11_p50", "rel_b11", "bright_p50", "rel_bright", "ndvi_sd"]:
        x = m[k]
        m[f"{k}_tmax12"] = x.rolling(12, min_periods=3).max()
        m[f"{k}_tmin12"] = x.rolling(12, min_periods=3).min()
        m[f"{k}_tmed12"] = x.rolling(12, min_periods=3).median()
        rev = x[::-1]
        m[f"{k}_fmax12"] = rev.rolling(12, min_periods=3).max()[::-1]
        m[f"{k}_fmin12"] = rev.rolling(12, min_periods=3).min()[::-1]
        m[f"{k}_fmed12"] = rev.rolling(12, min_periods=3).median()[::-1]
        m[f"{k}_fmed6"] = rev.rolling(6, min_periods=2).median()[::-1]
        m[f"{k}_tmed6"] = x.rolling(6, min_periods=2).median()
    mo = m.index.month
    m["sin_m"], m["cos_m"] = np.sin(2 * np.pi * mo / 12), np.cos(2 * np.pi * mo / 12)
    m.insert(0, "site_id", site_id)
    return m


def labels_from_dates(index: pd.PeriodIndex, d: dict) -> pd.Series:
    """{santier_from, panouri_from, gata_from} (YYYY-MM or null) -> class per month (0/1/2), NaN if unlabelled."""
    if not d or d.get("santier_from") is None and d.get("gata_from") is None:
        return pd.Series(np.nan, index=index)
    y = pd.Series(0.0, index=index)
    s = d.get("santier_from")
    g = d.get("gata_from")
    if s:
        y[index >= pd.Period(s, "M")] = 1
    if g:
        y[index >= pd.Period(g, "M")] = 2
    return y


def features(m: pd.DataFrame) -> list[str]:
    return [c for c in m.columns if c not in ("site_id", "y", "n_obs")]


def fit(train: pd.DataFrame, cols: list[str]) -> RandomForestClassifier:
    t = train.dropna(subset=["y"])
    t = t[t["n_obs"] > 0]
    rf = RandomForestClassifier(n_estimators=PARAMS["trees"], min_samples_leaf=PARAMS["min_samples_leaf"],
                                class_weight="balanced", random_state=PARAMS["seed"], n_jobs=-1)
    rf.fit(t[cols].fillna(-9).values, t["y"].astype(int).values)
    return rf


def proba(rf, m: pd.DataFrame, cols: list[str]) -> np.ndarray:
    p = np.full((len(m), 3), 1 / 3)
    have = m["n_obs"].values > 0
    if have.any():
        pr = rf.predict_proba(m.loc[have, cols].fillna(-9).values)
        full = np.zeros((have.sum(), 3))
        full[:, rf.classes_.astype(int)] = pr
        p[have] = full
    return np.clip(p, 1e-3, 1)


def decode(p: np.ndarray) -> np.ndarray:
    """Viterbi with forward-only transitions: a park never goes back to an earlier stage.
    PARAMS["min_build_months"] = D: a park stays at least D months in `în construcție` before `construit`
    (explicit-duration chain 1_1 -> ... -> 1_D), unless it skips 0 -> 2 directly."""
    D = int(PARAMS.get("min_build_months", 1))
    if D > 1:
        return _decode_dur(p, D)
    a, s = PARAMS["advance_p"], PARAMS["skip_p"]
    T = np.array([[1 - a - s, a, s], [0, 1 - a, a], [0, 0, 1]])
    lT = np.log(np.where(T > 0, T, 1e-300))
    lp = np.log(p)
    n = len(p)
    dp = np.zeros((n, 3))
    bp = np.zeros((n, 3), int)
    dp[0] = np.log([0.6, 0.3, 0.1]) + lp[0]
    for t in range(1, n):
        sc = dp[t - 1][:, None] + lT
        bp[t] = sc.argmax(0)
        dp[t] = sc.max(0) + lp[t]
    path = np.zeros(n, int)
    path[-1] = dp[-1].argmax()
    for t in range(n - 1, 0, -1):
        path[t - 1] = bp[t, path[t]]
    return path


def load_labels() -> dict:
    out = {}
    for f in [PIPE / "labels" / "stage_dates.yaml", HERE / "stage_dates_v2.yaml"]:
        if f.exists():
            d = yaml.safe_load(open(f, encoding="utf-8")) or {}
            out.update({k: v for k, v in d.items() if isinstance(v, dict)})
    return out


def lopo(sites: list[str], labels: dict) -> dict[str, pd.DataFrame]:
    """For every site: fit on all *other* labelled sites, predict this one. Returns per-site month table."""
    tables = {}
    for s in sites:
        m = monthly(s)
        m["y"] = labels_from_dates(m.index, labels.get(s))
        tables[s] = m
    cols = features(next(iter(tables.values())))
    res = {}
    for s in sites:
        train = pd.concat([t for k, t in tables.items() if k != s and k not in PARAMS["exclude_train"]])
        rf = fit(train, cols)
        p = proba(rf, tables[s], cols)
        out = pd.DataFrame({"raw": p.argmax(1), "stage": decode(p), "p0": p[:, 0], "p1": p[:, 1], "p2": p[:, 2],
                            "n_obs": tables[s]["n_obs"].values, "y": tables[s]["y"].values}, index=tables[s].index)
        res[s] = out
    return res


def _decode_dur(p: np.ndarray, D: int) -> np.ndarray:
    a, s = PARAMS["advance_p"], PARAMS["skip_p"]
    K = D + 2                       # 0, 1_1..1_D, 2
    T = np.zeros((K, K))
    T[0, 0], T[0, 1], T[0, K - 1] = 1 - a - s, a, s
    for i in range(1, D):
        T[i, i + 1] = 1.0
    T[D, D], T[D, K - 1] = 1 - a, a
    T[K - 1, K - 1] = 1.0
    lT = np.log(np.where(T > 0, T, 1e-300))
    cls = np.array([0] + [1] * D + [2])
    lp = np.log(p)[:, cls]
    n = len(p)
    start = np.full(K, -1e300)
    start[0], start[1], start[D], start[K - 1] = np.log(0.6), np.log(0.15), np.log(0.15), np.log(0.1)
    dp = np.zeros((n, K)); bp = np.zeros((n, K), int)
    dp[0] = start + lp[0]
    for t in range(1, n):
        sc = dp[t - 1][:, None] + lT
        bp[t] = sc.argmax(0)
        dp[t] = sc.max(0) + lp[t]
    path = np.zeros(n, int)
    path[-1] = dp[-1].argmax()
    for t in range(n - 1, 0, -1):
        path[t - 1] = bp[t, path[t]]
    return cls[path]


# ---- P29 round 5: per-pixel cumulative features (data/v2_aws/px/<site>.npz from extract_px.py) ----
PX_DIR = CACHE / "px"


def px_features(site_id: str, px_dir: Path = PX_DIR) -> pd.DataFrame:
    """Per month: share of AOI pixels that stayed non-green over trailing / forward 6 and 12 months, panel-like
    shares, and pixels whose 12-month NDVI max fell vs their own 2023 max."""
    z = np.load(px_dir / f"{site_id}.npz", allow_pickle=True)
    x = z["x"].astype("float32")              # scenes x [ndvi, b11, blue_red] x pixels
    luna = pd.PeriodIndex(pd.to_datetime(z["dates"]), freq="M")
    months = pd.period_range(PARAMS["first_month"], PARAMS["last_month"], freq="M")
    n_px = x.shape[2]
    med = np.full((len(months), 3, n_px), np.nan, dtype="float32")
    for i, mo in enumerate(months):
        sel = luna == mo
        if sel.any():
            with np.errstate(all="ignore"):
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    med[i] = np.nanmedian(x[sel], axis=0)
    nd = med[:, 0]
    panel = ((med[:, 0] < 0.3) & (med[:, 1] < 0.22) & (med[:, 2] > 0.85)).astype("float32")
    panel[np.isnan(med[:, 0])] = np.nan
    out = pd.DataFrame(index=months)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        base = np.nanmax(nd[:12], axis=0)       # each pixel's 2023 max NDVI
        for w in (6, 12):
            for direction in ("t", "f"):
                mx = np.full((len(months), n_px), np.nan, dtype="float32")
                mn = np.full((len(months), n_px), np.nan, dtype="float32")
                b11m = np.full((len(months), n_px), np.nan, dtype="float32")
                nobs = np.zeros((len(months), n_px), dtype="int16")
                pm = np.full((len(months), n_px), np.nan, dtype="float32")
                for i in range(len(months)):
                    sl = slice(max(0, i - w + 1), i + 1) if direction == "t" else slice(i, min(len(months), i + w))
                    mx[i] = np.nanmax(nd[sl], axis=0)
                    mn[i] = np.nanmin(nd[sl], axis=0)
                    b11m[i] = np.nanmax(med[sl, 1], axis=0)
                    nobs[i] = (~np.isnan(nd[sl])).sum(0)
                    pm[i] = np.nanmean(panel[sl], axis=0)
                ok = nobs >= 2
                for thr in (0.3, 0.4, 0.5):
                    v = np.where(ok, mx < thr, np.nan)
                    out[f"px_{direction}{w}_maxndvi_lt{int(thr*10)}"] = np.nanmean(v, axis=1)
                amp = mx - mn
                for thr in (0.15, 0.25, 0.35):
                    out[f"px_{direction}{w}_amp_lt{int(thr*100)}"] = np.nanmean(np.where(ok, amp < thr, np.nan), axis=1)
                out[f"px_{direction}{w}_amp_med"] = np.nanmedian(np.where(ok, amp, np.nan), axis=1)
                out[f"px_{direction}{w}_b11max_med"] = np.nanmedian(np.where(ok, b11m, np.nan), axis=1)
                out[f"px_{direction}{w}_panel_major"] = np.nanmean(np.where(ok, pm > 0.5, np.nan), axis=1)
                if direction == "t" and w == 12:
                    drop = base[None, :] - mx
                    out["px_t12_drop03"] = np.nanmean(np.where(ok, drop > 0.3, np.nan), axis=1)
                    out["px_t12_drop02"] = np.nanmean(np.where(ok, drop > 0.2, np.nan), axis=1)
        out["px_panel_month"] = np.nanmean(panel, axis=1)
    return out


def monthly_px(site_id: str, px_dir: Path = PX_DIR) -> pd.DataFrame:
    m = monthly(site_id)
    p = px_features(site_id, px_dir)
    return m.join(p)
