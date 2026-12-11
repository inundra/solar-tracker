import pytest

from src import ee_client, sites
from src.run import main


def test_load_all_sites_have_role_and_geometry():
    all_sites = sites.load()
    ids = [s["id"] for s in all_sites]
    assert len(ids) == 18 and len(set(ids)) == 18  # 6 + giurgiu (P17) + 5 P18 fresh + 3 P18 held-out + 3 P23 fresh
    assert {s["role"] for s in all_sites} == {"TRACK", "CHECK"}
    assert all(s["geometry"] for s in all_sites)


def test_calibration_parks_only_in_load_all():
    # CALIB parks only calibrate MWp density: never a product output, never in product loops
    calib = [s for s in sites.load_all() if s["role"] == "CALIB"]
    assert calib and all(s.get("reported_mwp") and s.get("reported_source") and s.get("s1_orbit") for s in calib)
    assert not {s["id"] for s in calib} & {s["id"] for s in sites.load()}
    assert sites.get(calib[0]["id"])["role"] == "CALIB"
    with pytest.raises(SystemExit):
        main(["--site", calib[0]["id"]])


def test_get_known_and_unknown():
    assert sites.get("isalnita")["name"] == "Ișalnița"  # diacritics survive utf-8 load
    with pytest.raises(KeyError, match="tismana_1"):
        sites.get("../x")


def test_unknown_site_rejected_before_logging(tmp_path):
    with pytest.raises(SystemExit):
        main(["--site", "../x", "--dry"], log_dir=tmp_path)
    assert not list(tmp_path.iterdir())


def test_missing_ee_project_is_clear(monkeypatch):
    monkeypatch.delenv("EE_PROJECT", raising=False)
    with pytest.raises(RuntimeError, match="EE_PROJECT"):
        ee_client.init()


@pytest.mark.ee
def test_tismana_1_area_ee():
    ee_client.init()
    assert 400 < sites.area_ha(sites.get("tismana_1")) < 470  # LOG: ~434 ha
