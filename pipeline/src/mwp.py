"""Pure: panel area -> MWp interval -> MWac interval, density factor calibrated leave-one-park-out (P8).

10 m panel pixels include the gaps between rows, so MWp = mapped array area x density (MWp per ha), with the
density taken from the OTHER parks that have a public reported MWp (sites.yaml `reported_mwp`, not
`calibration: false`): quantiles mwp.density_quantiles of their densities, each end widened by mwp.target_rel_error
(decided 2026-12-08, replaced min-max). Panel area from src/panelmask.py. MWac = MWp / DC-AC ratio range.
CLI: python -m src.mwp   -> calibration table, one row per held-out park (needs data/panelmask/, python -m src.panelmask --all)
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)


def density_range(densities: list[float], widen: float, q: list[float]) -> list[float]:
    """Quantiles q of the training parks' densities (not min-max: one outlier park set the whole interval,
    decided 2026-12-08), each end widened by `widen`."""
    if not densities:
        raise ValueError("no calibration park with panel area and reported MWp")
    s = pd.Series(densities, dtype=float)
    return [float(s.quantile(q[0])) * (1 - widen), float(s.quantile(q[1])) * (1 + widen)]


def density_log_area(ha: pd.Series, dens: pd.Series, area_ha: float, widen: float, q: list[float]) -> list[float]:
    """P21a (mwp.density_model log_area): bigger masks have lower MWp/ha (P21 screen, rho -0.71), so fit
    density = a + b ln(ha) on the training parks and take it at area_ha; interval = fit x (1 + quantiles q of their
    relative residuals), each end widened by `widen`."""
    if len(ha) < 3:  # structural: a 2-parameter fit needs more points than parameters to leave any residual
        raise ValueError("log_area density needs >= 3 calibration parks")
    b, a = np.polyfit(np.log(ha), dens, 1)
    fit, at_train = a + b * np.log(area_ha), a + b * np.log(np.asarray(ha))
    if fit <= 0 or (at_train <= 0).any():
        raise ValueError(f"log_area density fit {fit:.3f} at {area_ha:.1f} ha (or at a training park) <= 0: "
                         "park far outside the calibration sizes")
    # shortcut: in-fit residuals (not leave-one-out) make the band a bit narrow on few parks; LOO them if coverage drops
    r = pd.Series(np.asarray(dens) / at_train - 1, dtype=float)
    return [float(fit * (1 + r.quantile(q[0])) * (1 - widen)), float(fit * (1 + r.quantile(q[1])) * (1 + widen))]


def density(train: pd.DataFrame, area_ha: float, widen: float, q: list[float], model: str = "quantile") -> list[float]:
    """[low, high] MWp/ha for a park of area_ha from the usable training parks, per mwp.density_model."""
    if model == "log_area":
        return density_log_area(train["panel_area_ha"], train["density"], area_ha, widen, q)
    return density_range(list(train["density"]), widen, q)


def calibration_mwp(site: dict) -> float | None:
    """Reported MWp if the park may calibrate the density; sites.yaml `calibration: false` keeps it out
    (its reported MWp still scores it in the check-run)."""
    return site.get("reported_mwp") if site.get("calibration", True) else None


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
    if area_ha is None or pd.isna(area_ha) or area_ha <= 0 or train.empty:
        return None
    pm = p["mwp"]
    try:
        dens = density(train, area_ha, pm["target_rel_error"], pm["density_quantiles"], pm.get("density_model", "quantile"))
    except ValueError as e:  # no MWp rather than no output: the stage result still stands
        log.warning("%s: no MWp estimate: %s", site_id, e)
        return None
    m = interval(area_ha, dens)
    return {"mwp": m, "mwac": mwac(m, p["mwp"]["dc_ac_ratio"]), "density": dens,
            "train_parks": sorted(train["site_id"]), "held_out": True}


def calibrate(table: pd.DataFrame, widen: float, q: list[float], model: str = "quantile") -> pd.DataFrame:
    """One row per usable park held out: density from the others, MWp interval, reported value, hit/miss."""
    u = usable(table)
    rows = []
    for _, r in u.sort_values("site_id").iterrows():
        train = u[u["site_id"] != r["site_id"]]
        if train.empty:
            continue
        dens = density(train, r["panel_area_ha"], widen, q, model)
        m = interval(r["panel_area_ha"], dens)
        mid = (m["low"] + m["high"]) / 2
        rows.append({"site_id": r["site_id"], "train_parks": ",".join(sorted(train["site_id"])),
                     "panel_area_ha": r["panel_area_ha"], "density_low": dens[0], "density_high": dens[1],
                     "mwp_low": m["low"], "mwp_high": m["high"], "reported_mwp": r["reported_mwp"],
                     "within": m["low"] <= r["reported_mwp"] <= m["high"],
                     "mid_rel_error": (mid - r["reported_mwp"]) / r["reported_mwp"]})
    return pd.DataFrame(rows)


def main() -> None:
    from src import ee_client, panelmask, params, sites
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
    for s in sites.load_all():  # CALIB parks too: they exist for this table
        mask = panelmask.for_mwp(s["id"], s["id"], p) or {}  # in-sample diagnostic: p16 base masks saw the labelled parks' labels
        log.info("%s mask scenes=%d classifier_trained_on=%s made_at=%s", s["id"], len(mask.get("scenes", [])),
                 mask.get("classifier_trained_on"), mask.get("made_at"))
        rows.append({"site_id": s["id"], "panel_area_ha": panelmask.area_ha(mask, p),
                     "reported_mwp": calibration_mwp(s)})
    table = pd.DataFrame(rows)
    log.info("panel area and reported MWp:\n%s", table.to_string(index=False))
    cal = calibrate(table, p["mwp"]["target_rel_error"], p["mwp"]["density_quantiles"], p["mwp"].get("density_model", "quantile"))
    log.info("calibration, one row per held-out park:\n%s", cal.to_string(index=False, float_format="%.3f") if len(cal)
             else "no calibration yet: needs >= 2 parks with panel area (python -m src.panelmask --all) and reported_mwp")


if __name__ == "__main__":
    main()
