from pathlib import Path

import pandas as pd
import pytest

from src import labels, params, sites

FIXTURE = Path(__file__).parent / "fixtures" / "tismana_1_sample.csv"
P = {"classifier": {"classes": ["panel", "bare", "vegetation", "other"]},
     "labels": {"min_per_class": 2, "panel_sites": ["titu"], "no_other_sites": ["tismana_2"]}}


def pt(cls, lon=24.0, lat=45.0, image_id="20260801T000000_X_T35TLK", image_date="2026-08-01"):
    return labels.point(lon, lat, cls, image_id, image_date, P)


def test_point_rejects_unknown_class_and_missing_date():
    with pytest.raises(ValueError):
        pt("solar")
    with pytest.raises(ValueError):
        labels.point(24.0, 45.0, "bare", "x", "", P)


def test_save_load_round_trip(tmp_path):
    feats = [pt("bare"), pt("panel", lon=24.123456789)]
    path = tmp_path / "x.geojson"
    labels.save(feats, path)
    back = labels.load(path)
    assert [f["properties"]["class"] for f in back] == ["bare", "panel"]
    assert back[1]["geometry"]["coordinates"] == [24.123457, 45.0]
    assert back[0]["properties"]["image_date"] == "2026-08-01"
    assert labels.load(tmp_path / "missing.geojson") == []


SQUARE = [[[23.9, 44.9], [24.1, 44.9], [24.1, 45.1], [23.9, 45.1], [23.9, 44.9]]]
TISMANA, TITU = {"id": "tismana_1", "geometry": SQUARE}, {"id": "titu", "geometry": SQUARE}


def test_check_panel_only_required_in_built_parks():
    feats = [pt(c) for c in ("bare", "bare", "vegetation", "vegetation", "other", "other")]
    assert labels.check(TISMANA, feats, P)["missing"] == {}
    assert labels.check(TITU, feats, P)["missing"] == {"panel": 2}
    short = labels.check(TISMANA, feats[:3], P)
    assert short["counts"] == {"panel": 0, "bare": 2, "vegetation": 1, "other": 0}
    assert short["missing"] == {"vegetation": 1, "other": 2}


def test_check_other_not_required_where_the_outline_has_none():
    # Tismana 2 (2026-12-08): no water, road, roof or concrete inside the outline
    feats = [pt(c) for c in ("bare", "bare", "vegetation", "vegetation")]
    assert labels.check({**TISMANA, "id": "tismana_2"}, feats, P)["missing"] == {}
    assert labels.check(TISMANA, feats, P)["missing"] == {"other": 2}


def test_check_points_outside_aoi_do_not_count():
    feats = [pt("bare"), pt("bare", lon=25.0), pt("bare", lat=44.0)]
    r = labels.check(TISMANA, feats, P)
    assert r["counts"]["bare"] == 1 and r["outside"] == 2


def test_check_unknown_class_is_a_clear_error():
    bad = pt("bare"); bad["properties"]["class"] = "solar"
    with pytest.raises(ValueError, match="solar"):
        labels.check(TISMANA, [bad], P)


def test_clearest_scenes_from_fixture():
    df = pd.read_csv(FIXTURE)
    top = labels.clearest_scenes(df, n=12)
    assert list(top["date"].str[:7]) == ["2026-10", "2026-09", "2026-08"]  # one per month, newest first
    obs = df[(df.sensor == "S2") & df.obs]
    assert set(top["system_index"]) <= set(obs["system_index"])
    for _, r in top.iterrows():  # the clearest of its month
        assert r.clear_frac == obs[obs.date.str[:7] == r.date[:7]]["clear_frac"].max()


def test_params_label_block_names_real_sites():
    p = params.load()
    assert p["labels"]["min_per_class"] >= 1
    assert set(p["labels"]["panel_sites"]) <= {s["id"] for s in sites.load()}
    assert set(p["labels"]["no_other_sites"]) <= {s["id"] for s in sites.load()}
