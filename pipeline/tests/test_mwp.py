import pandas as pd
import pytest

from src import extract, mwp

P = {"mwp": {"dc_ac_ratio": [1.10, 1.40], "target_rel_error": 0.08, "area_months": [4, 5, 6, 7, 8, 9, 10]}, "stage": {"window_days": 45, "min_obs_window": 2}}


def test_density_range_widened_by_target_error():
    assert mwp.density_range([1.0], 0.08) == pytest.approx([0.92, 1.08])
    assert mwp.density_range([0.9, 1.2, 1.0], 0.08) == pytest.approx([0.9 * 0.92, 1.2 * 1.08])
    with pytest.raises(ValueError, match="no calibration park"):
        mwp.density_range([], 0.08)


def test_interval_and_mwac():
    m = mwp.interval(50.0, [0.9, 1.1])
    assert (m["low"], m["high"]) == pytest.approx((45.0, 55.0))
    ac = mwp.mwac(m, [1.10, 1.40])
    assert (ac["low"], ac["high"]) == pytest.approx((45.0 / 1.40, 55.0 / 1.10))  # widest honest range


def table():
    return pd.DataFrame({"site_id": ["a", "b", "c", "d"], "panel_area_ha": [50.0, 100.0, 40.0, None],
                         "reported_mwp": [50.0, 110.0, 36.0, 70.0]})


def test_calibrate_never_uses_the_held_out_park():
    cal = mwp.calibrate(table(), 0.08).set_index("site_id")
    assert list(cal.index) == ["a", "b", "c"]                       # d has no panel area: not usable
    assert cal.loc["a", "train_parks"] == "b,c"
    assert (cal.loc["a", "density_low"], cal.loc["a", "density_high"]) == pytest.approx((0.9 * 0.92, 1.1 * 1.08))
    changed = table().assign(reported_mwp=[500.0, 110.0, 36.0, 70.0])
    again = mwp.calibrate(changed, 0.08).set_index("site_id")
    assert again.loc["a", "mwp_low"] == pytest.approx(cal.loc["a", "mwp_low"])   # own MWp never enters its row
    assert bool(cal.loc["a", "within"]) == (cal.loc["a", "mwp_low"] <= 50.0 <= cal.loc["a", "mwp_high"])


def test_estimate_excludes_target_park():
    est = mwp.estimate("a", 50.0, table(), P)
    assert est["train_parks"] == ["b", "c"] and est["held_out"] is True
    assert est["mwp"]["low"] == pytest.approx(50.0 * 0.9 * 0.92)
    assert mwp.estimate("a", None, table(), P) is None
    assert mwp.estimate("a", float("nan"), table(), P) is None
    assert mwp.estimate("a", 50.0, table().iloc[[0, 3]], P) is None   # no other park can calibrate


def test_panel_area_from_recent_clear_observations():
    rows = [{"sensor": "S2", "date": d, "system_index": f"i{d}", "obs": True, "frac_vegetation": 0.3,
             "frac_bare": 0.3, "frac_panel": fp, "frac_other": 0.1}
            for d, fp in [("2024-01-01", 0.05), ("2024-05-01", 0.30), ("2024-05-20", 0.40), ("2024-06-01", 0.35)]]
    rows.append({**rows[-1], "system_index": "dup", "frac_panel": 0.95})   # same day: merged, not a 2nd vote
    df = pd.DataFrame(rows).reindex(columns=extract.COLS).assign(date=lambda d: pd.to_datetime(d["date"]))
    area = mwp.panel_area_ha(df, 100.0, P)
    assert area == pytest.approx(100.0 * pd.Series([0.30, 0.40, (0.35 + 0.95) / 2]).median())
    assert mwp.panel_area_ha(df.iloc[0:0], 100.0, P) is None
    assert mwp.panel_area_ha(df.iloc[[0]], 100.0, P) is None                     # one recent obs is too thin
    assert mwp.panel_area_ha(df.assign(frac_panel=float("nan")), 100.0, P) is None


def test_panel_area_ignores_winter_scenes():
    # built park: winter scenes misread as low panel fraction must not set the area (P12, 2026-12-08)
    rows = [{"sensor": "S2", "date": d, "system_index": f"i{d}", "obs": True, "frac_vegetation": 0.3,
             "frac_bare": 0.3, "frac_panel": fp, "frac_other": 0.1}
            for d, fp in [("2026-09-20", 0.40), ("2026-10-15", 0.36), ("2026-11-20", 0.02), ("2026-12-03", 0.06)]]
    df = pd.DataFrame(rows).reindex(columns=extract.COLS).assign(date=lambda d: pd.to_datetime(d["date"]))
    assert mwp.panel_area_ha(df, 100.0, P) == pytest.approx(100.0 * 0.38)
