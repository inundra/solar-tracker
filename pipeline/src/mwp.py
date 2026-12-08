"""Pure: panel area -> MWp interval -> MWac interval, density factor calibrated leave-one-park-out (P8).

10 m panel pixels include the gaps between rows, so MWp = mapped array area x density (MWp per ha), with the
density taken from the OTHER parks that have a developer-reported MWp (sites.yaml `reported_mwp`): their
min-max, each end widened by mwp.target_rel_error (decided 2026-12-01). MWac = MWp / DC-AC ratio range.
CLI: python -m src.mwp   -> calibration table, one row per held-out park (needs frac_* from P6 labels)
"""
from __future__ import annotations

import logging

import pandas as pd

from src import stage

log = logging.getLogger(__name__)


def panel_area_ha(df: pd.DataFrame, aoi_ha: float, p: dict) -> float | None:
    """Median panel fraction of the clear leaf-on observations (months in mwp.area_months) in the stage.window_days
    up to the newest one, times the AOI area; None if that window holds fewer than stage.min_obs_window observations."""
    o = stage.observations(df)
    o = o[o["date"].dt.month.isin(p["mwp"]["area_months"])]  # winter scenes misread panels (P12)
    if o.empty:
        return None
    recent = o[o["date"] > o["date"].max() - pd.Timedelta(days=p["stage"]["window_days"])]
    med = recent["frac_panel"].median()
    return None if len(recent) < p["stage"]["min_obs_window"] or pd.isna(med) else float(med * aoi_ha)


def density_range(densities: list[float], widen: float) -> list[float]:
    if not densities:
        raise ValueError("no calibration park with panel area and reported MWp")
    return [min(densities) * (1 - widen), max(densities) * (1 + widen)]


def interval(area_ha: float, dens: list[float]) -> dict:
    return {"low": area_ha * dens[0], "high": area_ha * dens[1]}


def mwac(mwp_iv: dict, dc_ac: list[float]) -> dict:
    return {"low": mwp_iv["low"] / max(dc_ac), "high": mwp_iv["high"] / min(dc_ac)}


def usable(table: pd.DataFrame) -> pd.DataFrame:
    """Parks that can calibrate: panel area and reported MWp both known."""
    t = table.dropna(subset=["panel_area_ha", "reported_mwp"])
    return t[t["panel_area_ha"] > 0].assign(density=lambda d: d["reported_mwp"] / d["panel_area_ha"])


def estimate(site_id: str, area_ha: float | None, table: pd.DataFrame, p: dict) -> dict | None:
    """MWp / MWac for one park from a density fitted on every other usable park (never on itself);
    None when the area is unknown or no other park can calibrate."""
    train = usable(table)
    train = train[train["site_id"] != site_id]
    if area_ha is None or pd.isna(area_ha) or train.empty:
        return None
    dens = density_range(list(train["density"]), p["mwp"]["target_rel_error"])
    m = interval(area_ha, dens)
    return {"mwp": m, "mwac": mwac(m, p["mwp"]["dc_ac_ratio"]), "density": dens,
            "train_parks": sorted(train["site_id"]), "held_out": True}


def calibrate(table: pd.DataFrame, widen: float) -> pd.DataFrame:
    """One row per usable park held out: density from the others, MWp interval, reported value, hit/miss."""
    u = usable(table)
    rows = []
    for _, r in u.sort_values("site_id").iterrows():
        train = u[u["site_id"] != r["site_id"]]
        if train.empty:
            continue
        dens = density_range(list(train["density"]), widen)
        m = interval(r["panel_area_ha"], dens)
        mid = (m["low"] + m["high"]) / 2
        rows.append({"site_id": r["site_id"], "train_parks": ",".join(sorted(train["site_id"])),
                     "panel_area_ha": r["panel_area_ha"], "density_low": dens[0], "density_high": dens[1],
                     "mwp_low": m["low"], "mwp_high": m["high"], "reported_mwp": r["reported_mwp"],
                     "within": m["low"] <= r["reported_mwp"] <= m["high"],
                     "mid_rel_error": (mid - r["reported_mwp"]) / r["reported_mwp"]})
    return pd.DataFrame(rows)


def main() -> None:
    from src import ee_client, extract, params, sites
    from src.log import setup_logging

    p = params.load()
    try:
        project = ee_client.init()
    except RuntimeError as e:
        raise SystemExit(str(e))
    path = setup_logging("mwp")
    log.info("log=%s params_hash=%s ee_project=%s widen=%s dc_ac=%s", path, params.hash_(), project,
             p["mwp"]["target_rel_error"], p["mwp"]["dc_ac_ratio"])
    rows = []
    for s in sites.load():  # one small getInfo per site (AOI area), not per scene
        df, meta = extract.load(s["id"])
        log.info("%s cache range=%s classifier_trained_on=%s", s["id"], meta.get("date_range"),
                 meta.get("classifier_trained_on"))
        rows.append({"site_id": s["id"], "panel_area_ha": panel_area_ha(df, sites.area_ha(s), p),
                     "reported_mwp": s.get("reported_mwp")})
    table = pd.DataFrame(rows)
    log.info("panel area and reported MWp:\n%s", table.to_string(index=False))
    cal = calibrate(table, p["mwp"]["target_rel_error"])
    log.info("calibration, one row per held-out park:\n%s", cal.to_string(index=False, float_format="%.3f") if len(cal)
             else "no calibration yet: needs >= 2 parks with panel area (frac_panel, from P6 labels) and reported_mwp")


if __name__ == "__main__":
    main()
