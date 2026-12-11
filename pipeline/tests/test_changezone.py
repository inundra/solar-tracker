import pandas as pd
import pytest

from src import changezone, ee_client, extract, params, sites

P = {"mwp": {"area_months": [4, 5, 6, 7, 8, 9, 10]}}


def frame(rows):
    return pd.DataFrame([{"sensor": "S2", "date": d, "system_index": i, "obs": o} for d, i, o in rows]).reindex(
        columns=extract.COLS).assign(date=lambda d: pd.to_datetime(d["date"]))


def test_seasons_group_clear_leaf_on_scenes_by_year_one_per_date():
    df = frame([("2023-03-01", "winter", True), ("2023-05-01", "a", True), ("2023-05-01", "a2", True),
                ("2023-06-01", "cloudy", False), ("2024-07-01", "b", True), ("2024-11-01", "late", True)])
    assert changezone.seasons(df, P) == {2023: ["a"], 2024: ["b"]}
    assert changezone.seasons(df.iloc[0:0], P) == {}


def test_load_missing_zone_is_none(tmp_path):
    assert changezone.load("nowhere", tmp_path) is None


@pytest.mark.ee
def test_zone_ee_small():
    ee_client.init()
    p = params.load()
    df, _ = extract.load("tismana_2")
    s = {y: ids[:6] for y, ids in changezone.seasons(df, p).items() if y >= 2024}
    fc = changezone.make(sites.get("tismana_2"), s, p)
    assert fc["type"] == "FeatureCollection"


def test_polygons_keeps_multipolygon_parts():
    sq = lambda x: [[[x, 0], [x + 1, 0], [x + 1, 1], [x, 0]]]
    fc = {"features": [{"geometry": {"type": "Polygon", "coordinates": sq(0)}},
                       {"geometry": {"type": "MultiPolygon", "coordinates": [sq(2), sq(4)]}}]}
    assert changezone.polygons(fc) == [sq(0), sq(2), sq(4)]
    assert changezone.polygons(None) == []


@pytest.mark.ee
def test_painted_zone_area_matches_its_pixel_count():
    """Painted geodesic, Isalnita's 22.5 ha zone covered 310 ha of the AOI (2026-12-11)."""
    import ee

    ee_client.init()
    fc, site = changezone.load("isalnita"), sites.get("isalnita")
    if not fc:
        pytest.skip("no cached change zone")
    painted = ee.Image(0).paint(ee.FeatureCollection([ee.Feature(changezone.geometry(fc))]), 1)
    ha = painted.multiply(ee.Image.pixelArea()).divide(1e4).reduceRegion(
        ee.Reducer.sum(), sites.aoi(site), 10, maxPixels=1e9).values().get(0).getInfo()
    assert ha == pytest.approx(sum(f["properties"]["count"] for f in fc["features"]) * 0.01, rel=0.02)


def test_area_ha_from_pixel_counts():
    fc = {"features": [{"properties": {"count": 250}}, {"properties": {"count": 50}}]}
    assert changezone.area_ha(fc) == 3.0 and changezone.area_ha(None) == 0
