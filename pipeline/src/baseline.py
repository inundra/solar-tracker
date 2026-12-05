"""Pure: leave-one-park-out random forest on monthly rows -> predicted stage per held-out park and month.

Week-1 baseline (issue #12). CLI: python -m src.baseline   (reads data/timeseries/<site>.csv from src.extract and
labels/stage_dates.yaml; logs accuracy per held-out park; writes outputs/baseline_rf_monthly.csv)
"""
from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

from src import monthly


OUT = Path(__file__).resolve().parents[1] / "outputs" / "baseline_rf_monthly.csv"
log = logging.getLogger(__name__)


def feature_cols(features: list[str]) -> list[str]:
    return features + [f"{f}_yoy" for f in features]


def table(frames: dict[str, pd.DataFrame], dates: dict, p: dict) -> pd.DataFrame:
    """{site_id: scene rows (extract.COLS)} -> monthly rows of all parks with a `stage` column from each park's own
    dates (NaN for parks without dates: kept, but never fitted on or scored)."""
    pb = p["baseline"]
    parts = []
    for site_id, df in frames.items():
        m = monthly.monthly(df, site_id, pb["features"])
        m["stage"] = monthly.stage_labels(m["luna"], dates.get(site_id), pb["stages"])
        parts.append(m)
    return pd.concat(parts, ignore_index=True)


def leave_one_park_out(data: pd.DataFrame, p: dict) -> pd.DataFrame:
    """`data`: monthly rows of all parks with a `stage` column (NaN = unlabelled, left out).
    Each labelled park is predicted by a model fitted on the other labelled parks only."""
    pb = p["baseline"]
    cols = feature_cols(pb["features"])
    lab = data[data["stage"].notna()]
    parks = sorted(lab["site_id"].unique())
    if len(parks) < 2:
        raise ValueError(f"need >= 2 labelled parks for leave-one-park-out, have {parks}")
    preds = []
    for held in parks:
        train, test = lab[lab["site_id"] != held], lab[lab["site_id"] == held]
        model = make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            RandomForestClassifier(n_estimators=pb["trees"], random_state=p["seed"], n_jobs=-1),
        )
        model.fit(train[cols], train["stage"])
        proba = model.predict_proba(test[cols])
        out = test[["site_id", "luna", "stage", "n_s2", "n_s1"]].copy()
        out["pred"] = model.classes_[proba.argmax(axis=1)]
        out["incredere"] = proba.max(axis=1).round(3)
        out.loc[monthly.is_uncertain(test, pb).values, "pred"] = pb["uncertain"]
        out["train_parks"] = ",".join(x for x in parks if x != held)
        out["train_classes"] = ",".join(model.classes_)
        preds.append(out)
    return pd.concat(preds, ignore_index=True)


def scores(pred: pd.DataFrame) -> pd.DataFrame:
    """Accuracy per held-out park (nesigur months counted as wrong, and also reported)."""
    g = pred.assign(ok=pred["pred"] == pred["stage"], unc=pred["pred"] == "nesigur").groupby("site_id")
    return pd.DataFrame({"months": g.size(), "accuracy": g["ok"].mean().round(3), "nesigur": g["unc"].sum(),
                         "train_classes": g["train_classes"].first()})


def majority(pred: pd.DataFrame) -> pd.Series:
    """Accuracy per park of always predicting that park's most common label: the floor the RF must beat."""
    return pred.groupby("site_id")["stage"].agg(lambda s: s.value_counts(normalize=True).iloc[0]).round(3)


def main() -> None:
    from src import extract, params, sites
    from src.log import setup_logging

    p = params.load()
    path = setup_logging("baseline")
    ids = [s["id"] for s in sites.load()]
    missing = [s for s in ids if not (extract.TS_DIR / f"{s}.csv").exists()]
    if missing:
        raise SystemExit(f"no cache for {missing}: run python -m src.extract --all first (needs Earth Engine)")
    frames = {s: pd.read_csv(extract.TS_DIR / f"{s}.csv", encoding="utf-8") for s in ids}
    log.info("log=%s params_hash=%s features=%s trees=%s seed=%s", path, params.hash_(),
             p["baseline"]["features"], p["baseline"]["trees"], p["seed"])
    data = table(frames, monthly.load_dates(), p)
    log.info("labelled months per park and stage:\n%s",
             data.groupby("site_id")["stage"].value_counts().unstack(fill_value=0).to_string())
    pred = leave_one_park_out(data, p)
    sc = scores(pred).assign(majority_floor=majority(pred))
    log.info("leave-one-park-out, one row per held-out park:\n%s", sc.to_string())
    for site, g in pred.groupby("site_id"):
        log.info("%s month by month (label -> predicted):\n%s", site,
                 g[["luna", "stage", "pred", "incredere", "n_s2", "n_s1"]].to_string(index=False))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pred.assign(luna=pred["luna"].astype(str), versiune_model="baseline-rf-w1", params_hash=params.hash_()) \
        .to_csv(OUT, index=False, encoding="utf-8")
    log.info("wrote %s", OUT)


if __name__ == "__main__":
    main()
