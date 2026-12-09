import json
from pathlib import Path

import jsonschema
import pandas as pd

from src import evidence, run, stage
from tests.test_stage import P, every, farm, frame, s1, s2

SCHEMA = json.loads((Path(__file__).parents[1] / "CONTRACT.schema.json").read_text(encoding="utf-8"))


def built_park():
    rows = farm(every("2023-01-01", "2023-12-31")) + farm(every("2024-01-05", "2024-04-25"))
    rows += [s2(d, 0.30, 0.50) for d in every("2024-05-05", "2024-08-30")]
    rows += [s2(d, 0.30, 0.30, 0.30) for d in every("2024-09-05", "2025-06-30")]
    rows += [s2("2025-07-03", None, None, None, obs=False), s1("2025-07-04", 0.2)]
    return frame(rows)


def test_every_stage_change_has_evidence_that_resolves():
    df = built_park()
    res = stage.decide(df, P)
    series, ev = evidence.build(df, res)
    ids = {e["id"] for e in ev}
    assert len(ids) == len(ev)
    changes = [s["stage"] for s in series]
    assert changes == ["nesigur", "neînceput", "în construcție", "construit"]   # one entry per change, not per date
    assert all(s["evidence_ids"] and set(s["evidence_ids"]) <= ids for s in series)
    built = next(s for s in series if s["stage"] == "construit")
    cited = [e for e in ev if e["id"] in built["evidence_ids"]]
    assert all(e["image_date"] == built["date"] and e["product"] == "COPERNICUS/S2_SR_HARMONIZED" for e in cited)
    assert cited[0]["values"]["frac_panel"] == 0.30 and cited[0]["clear_frac"] == 1.0


def test_events_cite_their_confirming_images():
    df = built_park()
    res = stage.decide(df, P)
    _, ev = evidence.build(df, res)
    clearing = [e for e in ev if e["claim"] == "clearing"]
    assert [e["image_id"] for e in clearing] == res["clearing_date"]["image_ids"]
    assert {e["claim"] for e in ev} == {"stage", "clearing", "modules"}


def test_s1_row_evidence_has_no_tile_or_clear_frac():
    row = pd.Series({**s1("2025-07-04", 2.0), "date": pd.Timestamp("2025-07-04")})
    e = evidence.row("e1", "stage", row)
    assert e["product"] == "COPERNICUS/S1_GRD" and e["tile"] is None and e["clear_frac"] is None
    assert e["values"] == {"vv_lr": 2.0, "vh_lr": 0.0}                       # NaN fields dropped, JSON-safe


def test_output_matches_contract_schema():
    df = built_park()
    site = {"id": "titu", "role": "CHECK", "atr_id": None}
    meta = {"date_range": ["2022-01-01", "2026-11-15"], "collections": ["c"], "classifier_trained_on": ["vacaresti"]}
    est = {"mwp": {"low": 40.0, "high": 60.0}, "mwac": {"low": 30.0, "high": 55.0}, "density": [0.8, 1.2],
           "train_parks": ["vacaresti"], "held_out": True}
    out = run.build_output(site, df, meta, stage.decide(df, P), 50.0, est, "abc1234", "h")
    jsonschema.validate(out, SCHEMA)
    assert out["provenance"]["held_out"] is True and out["mwp"] == {"low": 40.0, "high": 60.0}
    none = run.build_output(site, df, meta, stage.decide(df, P), None, None, "abc1234", "h")
    jsonschema.validate(none, SCHEMA)
    assert none["mwp"] is None and none["panel_area_ha"] is None and none["timelapse"] is None
    gif = run.build_output(site, df, meta, stage.decide(df, P), None, None, "a", "h", "data/timelapse/titu.gif")
    jsonschema.validate(gif, SCHEMA)
    assert gif["timelapse"] == "data/timelapse/titu.gif"
    leaked = run.build_output(site, df, {**meta, "classifier_trained_on": ["titu"]}, stage.decide(df, P), 50.0, est, "a", "h")
    assert leaked["provenance"]["held_out"] is False
    unbuilt = run.build_output(site, df, meta, {**stage.decide(df, P), "modules_date": None}, 0.05, est, "a", "h")
    jsonschema.validate(unbuilt, SCHEMA)
    assert unbuilt["mwp"] is None and unbuilt["mwac"] is None     # no modules seen: no MWp, not a tiny one
