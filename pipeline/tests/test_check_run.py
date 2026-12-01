import pandas as pd
import pytest

from checks import check_run as cr

GT = pd.DataFrame({"parc_id": ["DJ-001"] * 6,
                   "luna": ["2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06"],
                   "stadiu": ["teren_gol", "nesigur", "santier", "santier", "panouri", "gata"],
                   "data_imagine": ["2025-01-19", None, "2025-03-14", "2025-04-22", "2025-05-28", "2025-06-30"]})


def output(**kw):
    out = {"current_stage": "construit", "provenance": {"held_out": True},
           "clearing_date": {"from": "2025-02-20", "to": "2025-03-10"},
           "modules_date": {"from": "2025-05-01", "to": "2025-05-20"},
           "mwp": {"low": 40.0, "high": 50.0},
           "stage_series": [{"date": "2025-01-01", "stage": "neînceput"}, {"date": "2025-03-10", "stage": "în construcție"},
                            {"date": "2025-06-15", "stage": "construit"}]}
    return {**out, **kw}


def test_stage_at_is_last_change_on_or_before_day():
    s = output()["stage_series"]
    assert cr.stage_at(s, pd.Timestamp("2024-12-31")) is None
    assert cr.stage_at(s, pd.Timestamp("2025-03-10")) == "în construcție"
    assert cr.stage_at(s, pd.Timestamp("2025-12-31")) == "construit"


def test_score_against_monthly_ground_truth():
    r = cr.score(output(), GT, 45.0, 0.08)
    assert r["months"] == 5                                # GT nesigur month not scored
    assert r["stage_acc"] == pytest.approx(1.0)
    assert r["clearing_err_days"] == -4                    # 2025-03-10 vs first santier image 2025-03-14
    assert r["modules_err_days"] == -8                     # 2025-05-20 vs first panouri image 2025-05-28
    assert r["mwp_rel_err"] == pytest.approx(0.0) and r["within_8pct"] is True


def test_score_misses_and_unknowns():
    late = output(stage_series=[{"date": "2025-01-01", "stage": "neînceput"}, {"date": "2025-05-15", "stage": "nesigur"}],
                  clearing_date=None, modules_date=None, mwp=None, current_stage="nesigur")
    r = cr.score(late, GT, 60.0, 0.08)
    assert r["stage_acc"] == pytest.approx(1 / 5)          # Jan right; Mar, Apr wrong; May, Jun nesigur ≠ GT
    assert r["clearing_err_days"] is None and r["mwp_rel_err"] is None and r["within_8pct"] is None
    assert cr.score(output(), GT.iloc[0:0], None, 0.08)["stage_acc"] is None   # no GT


def test_flags():
    rows = [{"park": "a", "held_out": True, "mwp_rel_err": 0.12, "clearing_err_days": 45, "modules_err_days": None,
             "stage_acc": 0.5, "months": 10},
            {"park": "b", "held_out": False, "mwp_rel_err": 0.01, "clearing_err_days": 3, "modules_err_days": 2,
             "stage_acc": 1.0, "months": 12}]
    f = " ".join(cr.flags(rows, 0.08, 30))
    assert "a: MWp rel err 12%" in f and "a: clearing date off by 45 days" in f
    assert "b: not held out" in f and "b: stage accuracy 100%" in f


def test_event_before_gt_starts_is_censored_not_an_error():
    built = GT.assign(stadiu=["gata", "nesigur", "gata", "gata", "gata", "gata"])
    r = cr.score(output(), built, None, 0.08)
    assert r["clearing_err_days"] is None and r["modules_err_days"] is None
    assert cr.gt_first(GT.assign(stadiu=["nesigur", "nesigur", "santier", "santier", "panouri", "gata"]),
                       {"santier", "panouri", "gata"}) is None   # cloudy GT months before: start unknown


def test_stage_compared_on_gt_image_date():
    early = output(stage_series=[{"date": "2025-01-01", "stage": "neînceput"}, {"date": "2025-03-12", "stage": "în construcție"},
                                 {"date": "2025-06-20", "stage": "construit"}])
    r = cr.score(early, GT, None, 0.08)
    assert r["stage_acc"] == pytest.approx(1.0)
    late_gt = GT.assign(data_imagine=["2025-01-19", None, "2025-03-11", "2025-04-22", "2025-05-28", "2025-06-30"])
    assert cr.score(early, late_gt, None, 0.08)["stage_acc"] == pytest.approx(4 / 5)   # GT saw March on 03-11, before our 03-12
