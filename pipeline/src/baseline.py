"""Pure: leave-one-park-out random forest on monthly rows -> predicted stage per held-out park and month."""
from __future__ import annotations

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

from src import monthly


def feature_cols(features: list[str]) -> list[str]:
    return features + [f"{f}_yoy" for f in features]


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
