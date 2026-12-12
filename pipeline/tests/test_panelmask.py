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
    # ON1: every tile kept (a park on a tile edge needs both); make() mosaics per date, one vote
    assert panelmask.window(df, P) == ["a_T35TLK", "a_T35TMK", "b_T35TLK"]
    assert panelmask.by_date(["a_T35TLK", "a_T35TMK", "b_T35TLK"]) == [["a_T35TLK", "a_T35TMK"], ["b_T35TLK"]]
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


def test_for_mwp_takes_calibration_masks_made_without_the_scored_park(tmp_path, monkeypatch):
    p16 = {"mwp": {"area_mask": "p16"}}
    panelmask.save({"panel_ha": 10.0}, "ratesti", tmp_path)                       # trained with every hand park
    panelmask.save({"panel_ha": 9.0}, "ratesti", tmp_path / "without_titu")       # trained without Titu's labels
    panelmask.save({"panel_ha": 5.0}, "titu", tmp_path)
    assert panelmask.for_mwp("ratesti", "titu", p16, tmp_path)["panel_ha"] == 9.0
    assert panelmask.for_mwp("titu", "titu", p16, tmp_path)["panel_ha"] == 5.0   # own mask: own folder
    assert panelmask.for_mwp("ratesti", "rovinari", p16, tmp_path)["panel_ha"] == 10.0  # no without_rovinari folder
    assert panelmask.for_mwp("studina", "titu", p16, tmp_path) is None            # missing: dropped, no leaky fallback
    monkeypatch.setattr(panelmask, "load", lambda site_id, mask_dir=None: (site_id, mask_dir))
    assert panelmask.for_mwp("ratesti", "titu", {"mwp": {"area_mask": "rf4"}}, tmp_path) == ("ratesti", None)  # 4-class folder


def test_window_since_modules_drops_earlier_scenes():
    df = frame([("S2", "2026-05-01", "may", True), ("S2", "2026-07-01", "jul", True), ("S2", "2026-10-20", "oct", True)])
    assert panelmask.window(df, P, "2026-06-15") == ["jul", "oct"]
    assert panelmask.window(df, P, None) == ["may", "jul", "oct"]


def test_window_since_modules_keeps_at_least_min_obs_scenes():
    df = frame([("S2", "2026-05-01", "may", True), ("S2", "2026-07-01", "jul", True), ("S2", "2026-10-20", "oct", True)])
    assert panelmask.window(df, P, "2026-09-01") == ["jul", "oct"]  # only oct since modules: latest min_obs (2) instead


def test_by_tile_groups_scene_ids_by_mgrs_tile():
    assert panelmask.by_tile(["a_T34TFS", "a_T34TGS", "b_T34TFS"]) == [["a_T34TFS", "b_T34TFS"], ["a_T34TGS"]]
