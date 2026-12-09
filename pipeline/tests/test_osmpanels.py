import numpy as np
import pandas as pd
import pytest

from src import osmpanels

P = {"seed": 42, "classifier": {"bands": ["B2"], "classes": ["panel", "bare", "vegetation", "other"]},
     "osm_panels": {"n_parks": 2, "min_ha": 10, "max_ha": 300, "min_km_from_sites": 5, "folds": 2}}


def square(lon, lat, d):
    """Closed lon/lat ring, side 2*d degrees."""
    return [[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]


def osm(fid, lon, lat, d, stage="gata", multi=False):
    ring = square(lon, lat, d)
    geom = {"type": "MultiPolygon", "coordinates": [[ring]]} if multi else {"type": "Polygon", "coordinates": [ring]}
    return {"type": "Feature", "geometry": geom, "properties": {"detectie_id": fid, "stadiu_curent": stage, "nume": ""}}


SITE = {"id": "titu", "geometry": [square(25.0, 45.0, 0.003)]}


def test_ring_ha_matches_a_known_square():
    # 0.01 deg side at 45 N: 0.01*111.32*cos45 km x 0.01*110.54 km = 0.787 x 1.105 km = 87.0 ha
    assert osmpanels.ring_ha(square(25.0, 45.0, 0.005)) == pytest.approx(87.0, rel=0.01)


def test_shortlist_keeps_finished_parks_in_size_range_far_from_sites():
    feats = [
        osm("osm-w1", 26.0, 45.0, 0.01),                 # ~348 ha: too big
        osm("osm-w2", 26.0, 45.0, 0.0025),               # ~22 ha, far: kept
        osm("osm-w3", 25.01, 45.0, 0.0025),              # ~22 ha, 0.8 km from titu: dropped
        osm("osm-w4", 27.0, 45.0, 0.0025, "santier"),    # under construction: dropped
        osm("osm-w5", 27.0, 46.0, 0.001),                # ~3.5 ha: too small
        osm("osm-r6", 24.0, 45.0, 0.0025, multi=True),   # multipolygon, kept
    ]
    got = osmpanels.shortlist(feats, [SITE], P)
    assert [f["properties"]["osm_id"] for f in got] == ["osm-r6", "osm-w2"]
    assert got[0]["properties"]["ha"] == pytest.approx(21.9, rel=0.02)


def test_pick_is_seeded_and_capped():
    feats = [osm(f"osm-w{i}", 20 + i, 45.0, 0.0025) for i in range(10)]
    short = osmpanels.shortlist(feats, [SITE], P)
    a, b = osmpanels.pick(short, P), osmpanels.pick(list(reversed(short)), P)
    assert len(a) == 2 and [f["properties"]["osm_id"] for f in a] == [f["properties"]["osm_id"] for f in b]
    assert len(osmpanels.pick(short[:1], P)) == 1


def test_to_frame_reads_sample_rows():
    fc = {"features": [{"properties": {"cls": 1, "scene": "S1", "B2": 0.1, "ndvi": 0.2}},
                       {"properties": {"cls": 0, "scene": "S1", "B2": 0.3, "ndvi": 0.7}}]}
    df = osmpanels.to_frame(fc, "osm-w2")
    assert list(df["park"]) == ["osm-w2", "osm-w2"] and list(df["cls"]) == [1, 0]


def test_scores_panel_precision_recall_and_false_panel_rate():
    s = osmpanels.scores(np.array([1, 1, 1, 0, 0, 0, 0]), np.array([1, 1, 0, 1, 0, 0, 0]))
    assert s["precision"] == pytest.approx(2 / 3) and s["recall"] == pytest.approx(2 / 3)
    assert s["false_panel"] == pytest.approx(1 / 4) and s["n_panel"] == 3 and s["n"] == 7


def test_scores_without_panel_points_gives_no_recall():
    s = osmpanels.scores(np.array([0, 0]), np.array([0, 1]))
    assert np.isnan(s["recall"]) and s["false_panel"] == 0.5


def test_park_folds_never_test_on_a_training_park():
    df = pd.DataFrame({"park": list("aabbccdd"), "cls": [1, 0] * 4})
    for train, test in osmpanels.park_folds(df, P):
        assert not set(df.park.iloc[train]) & set(df.park.iloc[test])


def test_neighbours_are_other_polygons_near_a_chosen_park_any_size_or_stage():
    p = {**P, "osm_panels": {**P["osm_panels"], "neighbour_km": 3}}
    chosen = [{"geometry": osm("osm-w2", 26.0, 45.0, 0.0025)["geometry"], "properties": {"osm_id": "osm-w2"}}]
    feats = [osm("osm-w2", 26.0, 45.0, 0.0025), osm("osm-w7", 26.01, 45.0, 0.0005, "santier"),
             osm("osm-w8", 26.2, 45.0, 0.0025)]  # w7 0.8 km away (tiny, under construction), w8 15.7 km away
    got = osmpanels.neighbours(feats, chosen, p)
    assert [(f["properties"]["osm_id"], f["properties"]["role"]) for f in got] == [("osm-w7", "exclude")]


def test_compare_calibrates_old_and_new_masks_on_the_same_parks():
    p = {"mwp": {"target_rel_error": 0.0, "density_quantiles": [0.0, 1.0]}}
    old = {"a": 10.0, "b": 20.0, "c": 5.0}
    new = {"a": 20.0, "b": 20.0}                                   # c has no P16 mask yet: dropped from both
    rep = {"a": 20.0, "b": 20.0, "c": 99.0}
    t = osmpanels.compare(old, new, rep, p).set_index(["mask", "site_id"])
    assert set(t.index.get_level_values("site_id")) == {"a", "b"}
    # rf4: a held out, density from b alone = 1.0 -> 10 MWp vs 20; p16: density 1.0 -> 20 MWp, exact
    assert t.loc[("rf4", "a"), "mwp_low"] == pytest.approx(10.0)
    assert t.loc[("p16", "a"), "mid_rel_error"] == pytest.approx(0.0)


def test_with_ratios_turns_them_on_for_p16_only():
    p = {"classifier": {"bands": ["B2"], "ratios": []}, "osm_panels": {"ratios": ["ndwi"]}}
    assert osmpanels.with_ratios(p)["classifier"]["ratios"] == ["ndwi"]
    assert p["classifier"]["ratios"] == []


def test_mark_keeps_dropped_parks_out_of_training_but_in_the_file():
    p = {"osm_panels": {"drop": ["osm-w2"]}}
    got = osmpanels.mark([{"properties": {"osm_id": "osm-w1"}}, {"properties": {"osm_id": "osm-w2"}}], p)
    assert [f["properties"]["role"] for f in got] == ["train", "exclude"]


def test_test_parks_need_a_mw_tag_and_distance_from_training_parks():
    p = {**P, "osm_panels": {**P["osm_panels"], "min_km_from_sites": 5}}
    tagged = lambda fid, lon, mw: {**osm(fid, lon, 45.0, 0.0025),
                                   "properties": {"detectie_id": fid, "stadiu_curent": "gata", "nume": "", "mwp_estimat": mw}}
    feats = [tagged("osm-w1", 26.0, 20.0),    # training park itself
             tagged("osm-w2", 26.03, 20.0),   # 2.4 km from it: too close
             tagged("osm-w3", 27.0, 15.0),    # far, tagged: kept
             tagged("osm-w4", 28.0, None)]    # no MW tag
    used = [{"geometry": feats[0]["geometry"], "properties": {"osm_id": "osm-w1", "role": "train"}}]
    got = osmpanels.test_parks(feats, [SITE], used, p)
    assert [(f["properties"]["osm_id"], f["properties"]["mw"]) for f in got] == [("osm-w3", 15.0)]


def test_score_uses_calibration_density_never_the_test_park():
    p = {"mwp": {"target_rel_error": 0.0, "density_quantiles": [0.0, 1.0], "dc_ac_ratio": [1.1, 1.4]}}
    t = osmpanels.score({"x": 10.0}, {"x": 10.0}, {"a": 10.0, "b": 20.0}, {"a": 10.0, "b": 40.0}, p)
    # densities 1.0 and 2.0 -> interval [10, 20] for 10 ha; tagged 10 MW sits on the low edge
    assert t.loc[0, "mwp_low"] == pytest.approx(10.0) and t.loc[0, "mwp_high"] == pytest.approx(20.0)
    assert bool(t.loc[0, "within"]) and t.loc[0, "mid_rel_error"] == pytest.approx(0.5)
