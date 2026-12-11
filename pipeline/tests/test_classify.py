import pandas as pd
import pytest

from src import classify, ee_client, extract, labels, params, s2

CLASSES = ["panel", "bare", "vegetation", "other"]
P = {"classifier": {"classes": CLASSES}, "s2": {"min_clear_frac": 0.8}}


def test_folds_hold_out_each_park_and_never_train_on_it():
    f = classify.folds(["c", "a", "b"])
    assert [h for h, _ in f] == ["a", "b", "c"]
    for held, train in f:
        assert held not in train and len(train) == 2


def test_folds_need_two_parks():
    with pytest.raises(ValueError, match="2 labelled parks"):
        classify.folds(["a"])


def test_matrix_frame_scores():
    m = [[8, 2, 0, 0], [1, 9, 0, 0], [0, 0, 10, 0], [0, 0, 0, 0]]  # rows = true, cols = predicted
    df, acc = classify.matrix_frame(m, CLASSES)
    assert list(df.index) == CLASSES and list(df.columns) == CLASSES
    assert acc == pytest.approx(27 / 30)
    assert df.loc["panel", "bare"] == 2


def test_by_image_groups_points_on_their_scene():
    pt = lambda cls, img: labels.point(24.0, 45.0, cls, img, "2026-08-01", P)
    g = classify.by_image([pt("bare", "A"), pt("panel", "B"), pt("other", "A")])
    assert {k: [f["properties"]["class"] for f in v] for k, v in g.items()} == {"A": ["bare", "other"], "B": ["panel"]}


def test_usable_drops_points_outside_own_park():
    square = {"id": "a", "geometry": [[[23.9, 44.9], [24.1, 44.9], [24.1, 45.1], [23.9, 45.1], [23.9, 44.9]]]}
    pts = [labels.point(24.0, 45.0, "bare", "A", "d", P), labels.point(24.2, 45.0, "bare", "A", "d", P)]
    assert [f["geometry"]["coordinates"] for f in classify.usable(pts, square)] == [[24.0, 45.0]]


def test_fraction_columns_in_schema_and_old_caches_load(tmp_path):
    fracs = [f"frac_{c}" for c in params.load()["classifier"]["classes"]]
    both = fracs + ["frac_p16"]
    assert extract.COLS[-2 * len(both) - 1:-1] == both + [f"zone_{f}" for f in both] and s2.FRAC == fracs
    assert extract.COLS[-1] == "ring_ndvi"
    fc = {"features": [{"properties": {"sensor": "S2", "date": "2026-01-05", "system_index": "x", "clear_frac": 0.9,
                                       "csp_frac": 1.0, "frac_panel": 0.25, "frac_bare": 0.75}}]}
    df = extract.to_frame(fc, {"s2": {"min_clear_frac": 0.8}, "s1": {"baseline_days": 90, "min_cover_frac": 0.95}})
    assert df.loc[0, "frac_panel"] == 0.25 and pd.isna(df.loc[0, "frac_vegetation"])
    df.drop(columns=fracs).to_csv(tmp_path / "t.csv", index=False)  # a cache from before P6
    back, _ = extract.load("t", tmp_path)
    assert list(back.columns) == extract.COLS and back[fracs].isna().all().all()


@pytest.mark.ee
def test_sample_train_classify_ee_smoke():
    """Plumbing only: throwaway points on one Tismana 1 scene, never saved to labels/, no metric reported."""
    ee_client.init()
    p = params.load()
    img = "20260830T092031_20260830T092623_T34TFQ"
    pts = [labels.point(23.080 + i * 0.002, 44.938, c, img, "2026-08-30", p)
           for i, c in enumerate(["bare", "vegetation", "other", "bare", "vegetation", "other"])]
    fc = classify.sample("tismana_1", pts, p)
    got = fc.getInfo()["features"]
    assert got and set(s2.feature_names(p)) <= set(got[0]["properties"])
    clf = classify.train(fc, p)
    aoi = s2.sites.aoi(s2.sites.get("tismana_1"))
    df = s2.to_frame(s2.scene_rows(aoi, "2026-08-29", "2026-08-31", p, clf).getInfo(), p["s2"]["min_clear_frac"])
    row = df[df.system_index == img].iloc[0]
    assert row[s2.FRAC].sum() == pytest.approx(1.0, abs=1e-6)
