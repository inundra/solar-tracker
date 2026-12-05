from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import baseline, monthly, params

FIXTURE = Path(__file__).parent / "fixtures" / "tismana_1_sample.csv"
STAGES = ["teren_gol", "santier", "panouri", "gata"]
FEATS = ["ndvi", "ndbi", "bsi", "vv_db", "vh_db"]


def test_monthly_from_fixture():
    m = monthly.monthly(pd.read_csv(FIXTURE), "tismana_1", FEATS)
    assert list(m["luna"].astype(str)) == ["2026-08", "2026-09", "2026-10"]
    assert (m["n_s2"] > 0).all() and (m["n_s1"] > 0).all()
    assert m["ndvi_yoy"].isna().all()  # no previous year in a 3-month fixture
    raw = pd.read_csv(FIXTURE)
    aug = raw[(raw.sensor == "S2") & raw.obs & raw.date.str.startswith("2026-08")]
    assert m.loc[0, "ndvi"] == pytest.approx(aug["ndvi"].median())


def test_yoy_is_same_month_previous_year():
    rows = [{"sensor": "S2", "date": f"{y}-{mo:02d}-10", "obs": True, "ndvi": 0.1 * (y - 2020) + mo / 100,
             "ndbi": 0, "bsi": 0} for y in (2022, 2023) for mo in range(1, 13)]
    m = monthly.monthly(pd.DataFrame(rows), "x", ["ndvi"])
    assert m["ndvi_yoy"].iloc[12:].tolist() == pytest.approx([0.1] * 12)


def test_stage_labels():
    months = pd.Series(pd.period_range("2025-01", "2026-05", freq="M"))
    lab = monthly.stage_labels(months, {"santier_from": "2025-02", "panouri_from": "2025-10", "gata_from": "2026-03"}, STAGES)
    assert lab.iloc[0] == "teren_gol" and lab.iloc[1] == "santier"
    assert lab.iloc[9] == "panouri" and lab.iloc[14] == "gata"
    assert monthly.stage_labels(months, {"santier_from": None}, STAGES).isna().all()
    with pytest.raises(ValueError):
        monthly.stage_labels(months, {"santier_from": "2026-01", "panouri_from": "2025-01"}, STAGES)


def test_label_file_parses_and_is_ordered():
    p = params.load()
    for site, d in monthly.load_dates().items():
        monthly.stage_labels(pd.Series(pd.period_range("2022-01", "2026-12", freq="M")), d, p["baseline"]["stages"])


def test_table_labels_each_park_from_its_own_dates():
    p = params.load()
    raw = pd.read_csv(FIXTURE)
    dates = {"a": {"santier_from": "2026-09", "panouri_from": None, "gata_from": None}, "b": {"santier_from": None}}
    t = baseline.table({"a": raw, "b": raw}, dates, p)
    a, b = t[t.site_id == "a"], t[t.site_id == "b"]
    assert list(a["stage"]) == ["teren_gol", "santier", "santier"]
    assert b["stage"].isna().all()  # unlabelled park: kept as rows, left out of fitting
    assert set(baseline.feature_cols(p["baseline"]["features"])) <= set(t.columns)


def test_leave_one_park_out_never_trains_on_held_out_park():
    p = params.load()
    rng = np.random.default_rng(0)
    parts = []
    for site, shift in (("a", 0.0), ("b", 0.05), ("c", -0.05)):
        m = pd.DataFrame({"site_id": site, "luna": pd.period_range("2022-01", "2023-12", freq="M"),
                          "n_s2": 3, "n_s1": 3})
        for f in p["baseline"]["features"]:
            m[f] = rng.normal(size=len(m)) + shift
            m[f"{f}_yoy"] = rng.normal(size=len(m))
        m["stage"] = np.where(np.arange(len(m)) < 12, "teren_gol", "santier")
        m.loc[m.index >= 12, "bsi"] += 3  # learnable signal
        parts.append(m)
    pred = baseline.leave_one_park_out(pd.concat(parts, ignore_index=True), p)
    for site, g in pred.groupby("site_id"):
        assert site not in g["train_parks"].iloc[0].split(",")
    assert baseline.scores(pred)["accuracy"].min() > 0.8
