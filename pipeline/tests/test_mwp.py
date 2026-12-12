import pandas as pd
import pytest

from src import mwp

P = {"mwp": {"dc_ac_ratio": [1.10, 1.40], "target_rel_error": 0.08, "density_quantiles": [0.0, 1.0], "area_months": [4, 5, 6, 7, 8, 9, 10]}, "stage": {"window_days": 45, "min_obs_window": 2}}


def test_density_range_widened_by_target_error():
    assert mwp.density_range([1.0], 0.08, [0.25, 0.75]) == pytest.approx([0.92, 1.08])
    assert mwp.density_range([0.9, 1.2, 1.0], 0.08, [0.0, 1.0]) == pytest.approx([0.9 * 0.92, 1.2 * 1.08])
    with pytest.raises(ValueError, match="no calibration park"):
        mwp.density_range([], 0.08, [0.25, 0.75])


def test_density_range_quantiles_ignore_one_outlier():
    # 2026-12-08: min-max let one park (Titu, 2.76 MWp/ha vs 1.06-1.61) set the whole interval
    d = [1.06, 1.16, 1.25, 2.76]
    lo, hi = mwp.density_range(d, 0.0, [0.25, 0.75])
    assert (lo, hi) == pytest.approx((pd.Series(d).quantile(0.25), pd.Series(d).quantile(0.75)))
    assert hi < 2.0


def test_calibration_mwp_respects_exclusion():
    assert mwp.calibration_mwp({"reported_mwp": 54.28}) == 54.28
    assert mwp.calibration_mwp({"reported_mwp": 54.28, "calibration": False}) is None
    assert mwp.calibration_mwp({}) is None


def test_interval_and_mwac():
    m = mwp.interval(50.0, [0.9, 1.1])
    assert (m["low"], m["high"]) == pytest.approx((45.0, 55.0))
    ac = mwp.mwac(m, [1.10, 1.40])
    assert (ac["low"], ac["high"]) == pytest.approx((45.0 / 1.40, 55.0 / 1.10))  # widest honest range


def table():
    return pd.DataFrame({"site_id": ["a", "b", "c", "d"], "panel_area_ha": [50.0, 100.0, 40.0, None],
                         "reported_mwp": [50.0, 110.0, 36.0, 70.0]})


def test_calibrate_never_uses_the_held_out_park():
    cal = mwp.calibrate(table(), 0.08, [0.0, 1.0]).set_index("site_id")
    assert list(cal.index) == ["a", "b", "c"]                       # d has no panel area: not usable
    assert cal.loc["a", "train_parks"] == "b,c"
    assert (cal.loc["a", "density_low"], cal.loc["a", "density_high"]) == pytest.approx((0.9 * 0.92, 1.1 * 1.08))
    changed = table().assign(reported_mwp=[500.0, 110.0, 36.0, 70.0])
    again = mwp.calibrate(changed, 0.08, [0.0, 1.0]).set_index("site_id")
    assert again.loc["a", "mwp_low"] == pytest.approx(cal.loc["a", "mwp_low"])   # own MWp never enters its row
    assert bool(cal.loc["a", "within"]) == (cal.loc["a", "mwp_low"] <= 50.0 <= cal.loc["a", "mwp_high"])


def test_estimate_excludes_target_park():
    est = mwp.estimate("a", 50.0, table(), P)
    assert est["train_parks"] == ["b", "c"] and est["held_out"] is True
    assert est["mwp"]["low"] == pytest.approx(50.0 * 0.9 * 0.92)
    assert mwp.estimate("a", None, table(), P) is None
    assert mwp.estimate("a", float("nan"), table(), P) is None
    assert mwp.estimate("a", 50.0, table().iloc[[0, 3]], P) is None   # no other park can calibrate


def test_density_log_area_follows_mask_size():
    """P21a: density = a + b ln(ha) on the training parks; interval = fit x residual quantiles, widened."""
    import math
    ha = pd.Series([20.0, 50.0, 100.0, 200.0])
    dens = 2.0 - 0.2 * ha.map(math.log)                     # exact fit: residuals 0
    lo, hi = mwp.density_log_area(ha, dens, 40.0, 0.08, [0.25, 0.75])
    fit = 2.0 - 0.2 * math.log(40.0)
    assert abs(lo - fit * 0.92) < 1e-9 and abs(hi - fit * 1.08) < 1e-9
    with pytest.raises(ValueError):
        mwp.density_log_area(ha[:2], dens[:2], 40.0, 0.08, [0.25, 0.75])   # fewer than 3 parks
    with pytest.raises(ValueError):
        mwp.density_log_area(ha, dens, 1e6, 0.08, [0.25, 0.75])            # far beyond the parks: fit <= 0


def test_estimate_log_area_model_excludes_target_park():
    t = pd.DataFrame({"site_id": ["a", "b", "c", "d"], "panel_area_ha": [20.0, 50.0, 100.0, 30.0],
                      "reported_mwp": [30.0, 60.0, 100.0, 999.0]})
    p = {**P, "mwp": {**P["mwp"], "density_model": "log_area"}}
    est = mwp.estimate("d", 30.0, t, p)
    assert est["train_parks"] == ["a", "b", "c"] and est["mwp"]["low"] < 41 < est["mwp"]["high"]  # ~1.37 MWp/ha at 30 ha
    assert mwp.estimate("d", 0.0, t, p) is None      # empty mask: no MWp (log(0) would give inf / NaN)
    assert mwp.estimate("d", 1e6, t, p) is None      # fit <= 0: no MWp, the run still writes its stage output
    with pytest.raises(ValueError):                   # diagnostic table: 2 training parks per held-out park, too few
        mwp.calibrate(t.iloc[:3], 0.08, [0.0, 1.0], "log_area")
