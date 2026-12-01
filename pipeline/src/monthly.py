"""Pure: per-scene time series CSV -> one row per site and month, plus stage labels from change dates.

Week-1 baseline only (notebooks/w1_*). Monthly medians over clear S2 scenes and S1 dates, plus each
feature's year-over-year difference (same month, previous year), which removes most of the farmland
seasonality that dominates whole-AOI means.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

LABELS = Path(__file__).resolve().parents[1] / "labels" / "stage_dates.yaml"
S2_FEATS = ["ndvi", "ndbi", "bsi"]
S1_FEATS = ["vv_db", "vh_db"]


def monthly(df: pd.DataFrame, site_id: str, features: list[str]) -> pd.DataFrame:
    """Scene rows (extract.COLS) -> one row per month with medians, obs counts and `<f>_yoy` columns."""
    d = df.copy()
    d["date"] = pd.to_datetime(d["date"])
    d["obs"] = d["obs"].astype(str).str.lower().eq("true")
    d["luna"] = d["date"].dt.to_period("M")
    s2 = d[(d["sensor"] == "S2") & d["obs"]]
    s1 = d[(d["sensor"] == "S1") & d["obs"]]
    f2 = [f for f in features if f in S2_FEATS]
    f1 = [f for f in features if f in S1_FEATS]
    months = pd.period_range(d["luna"].min(), d["luna"].max(), freq="M")
    out = pd.DataFrame(index=pd.Index(months, name="luna"))
    out = out.join(s2.groupby("luna")[f2].median()).join(s1.groupby("luna")[f1].median())
    out["n_s2"] = s2.groupby("luna").size().reindex(months, fill_value=0).values
    out["n_s1"] = s1.groupby("luna").size().reindex(months, fill_value=0).values
    for f in f2 + f1:
        out[f"{f}_yoy"] = out[f] - out[f].shift(12)
    out.insert(0, "site_id", site_id)
    return out.reset_index()


def load_dates(path: Path = LABELS) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def stage_labels(months: pd.Series, dates: dict, stages: list[str]) -> pd.Series:
    """Stage per month from {santier_from, panouri_from, gata_from}; all NaN if the park is not labelled."""
    if not dates or not dates.get("santier_from"):
        return pd.Series(np.nan, index=months.index, dtype=object)
    keys = ["santier_from", "panouri_from", "gata_from"]
    starts = [pd.Period(dates[k], freq="M") if dates.get(k) else None for k in keys]
    known = [s for s in starts if s is not None]
    if known != sorted(known):
        raise ValueError(f"stage dates out of order: {dates}")
    lab = pd.Series(stages[0], index=months.index, dtype=object)
    for stage, start in zip(stages[1:], starts):
        if start is not None:
            lab[months >= start] = stage
    return lab


def is_uncertain(m: pd.DataFrame, p_base: dict) -> pd.Series:
    """Too few observations of either sensor in the month to say anything."""
    return (m["n_s2"] < p_base["min_s2_obs_month"]) & (m["n_s1"] < p_base["min_s1_obs_month"])
