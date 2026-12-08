"""Load config/sites.yaml. Geometry stays raw [lon, lat] rings; aoi() turns it into an ee.Geometry."""
from pathlib import Path

import yaml

SITES = Path(__file__).resolve().parents[1] / "config" / "sites.yaml"


def load_all(path: Path = SITES) -> list[dict]:
    """Every park, calibration-only (role CALIB) included."""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["sites"]


def load(path: Path = SITES) -> list[dict]:
    """Product parks (TRACK / CHECK): CALIB parks only calibrate the MWp density and never get an output."""
    return [s for s in load_all(path) if s["role"] != "CALIB"]


def get(site_id: str, path: Path = SITES) -> dict:
    all_sites = load_all(path)
    for s in all_sites:
        if s["id"] == site_id:
            return s
    raise KeyError(f"unknown site {site_id!r}; valid: {', '.join(s['id'] for s in all_sites)}")


def aoi(site: dict):
    import ee

    if not site.get("geometry"):
        raise ValueError(f"site {site['id']!r} has no geometry in sites.yaml")
    return ee.Geometry.Polygon(site["geometry"])


def area_ha(site: dict) -> float:
    return aoi(site).area(maxError=1).getInfo() / 1e4  # one call per site, not per scene
