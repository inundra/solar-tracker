import pandas as pd
import pytest

from src import ee_client, extract, panelmask, params, sites

P = {"mwp": {"area_months": [4, 5, 6, 7, 8, 9, 10]}, "panel_mask": {"months_back": 12, "min_share": 0.5, "min_obs": 2}}


def frame(rows):
    return pd.DataFrame([{"sensor": s, "date": d, "system_index": i, "obs": o} for s, d, i, o in rows]).reindex(
        columns=extract.COLS).assign(date=lambda d: pd.to_datetime(d["date"]))


def test_window_is_last_year_of_clear_leaf_on_s2_scenes():
    df = frame([("S2", "2025-08-01", "old", True),        # > 12 months before the newest leaf-on obs
                ("S2", "2025-11-10", "winter", True),     # not leaf-on
                ("S2", "2026-05-01", "may", True),
                ("S2", "2026-06-01", "cloudy", False),    # not a clear obs
                ("S1", "2026-07-01", "radar", True),
                ("S2", "2026-10-20", "oct", True),
                ("S2", "2026-12-01", "dec", True)])
    assert panelmask.window(df, P) == ["may", "oct"]


def test_window_keeps_one_scene_per_date():
    # overlapping tiles of one datatake must not vote twice (as stage.observations)
    df = frame([("S2", "2026-06-01", "a_T35TLK", True), ("S2", "2026-06-01", "a_T35TMK", True),
                ("S2", "2026-07-01", "b_T35TLK", True)])
    assert panelmask.window(df, P) == ["a_T35TLK", "b_T35TLK"]
    assert panelmask.window(df.iloc[0:0], P) == []


def test_area_needs_enough_scenes():
    assert panelmask.area_ha({"panel_ha": 12.5, "scenes": ["a", "b"], "n_matched": 2}, P) == 12.5
    assert panelmask.area_ha({"panel_ha": 12.5, "scenes": ["a"], "n_matched": 1}, P) is None   # fewer than min_obs
    assert panelmask.area_ha({"panel_ha": 12.5, "scenes": ["a", "b"], "n_matched": 1}, P) is None  # EE found only 1
    assert panelmask.area_ha(None, P) is None                                  # no mask made yet


@pytest.mark.ee
def test_mask_ee_titu():
    ee_client.init()
    p = params.load()
    df, _ = extract.load("titu")
    res = panelmask.make(sites.get("titu"), panelmask.window(df, p)[-3:], p)
    assert res["panel_ha"] >= 0 and len(res["scenes"]) == 3 and res["n_matched"] == 3
