"""Panel / bare / vegetation / other pixel classifier (P6).

EE smileRandomForest (fixed seed) on the hand-drawn points in labels/<site>.geojson. Each point is sampled
on the S2 scene it was labelled on (its image_id), clear pixels only. A park's classifier is always trained
on the OTHER labelled parks (leave-one-park-out), for evaluation and for its own fractions alike.
CLI: python -m src.classify   -> confusion matrix per held-out park (needs >= 2 labelled parks)
"""
from __future__ import annotations

import logging

import pandas as pd

from src import ee_client, labels, params, s2, sites
from src.log import setup_logging

log = logging.getLogger(__name__)


def folds(labelled: list[str]) -> list[tuple[str, list[str]]]:
    """(held-out park, training parks) for each labelled park."""
    parks = sorted(labelled)
    if len(parks) < 2:
        raise ValueError(f"need >= 2 labelled parks for leave-one-park-out, have {parks}")
    return [(h, [x for x in parks if x != h]) for h in parks]


def by_image(points: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for f in points:
        out.setdefault(f["properties"]["image_id"], []).append(f)
    return out


def matrix_frame(m: list[list[int]], classes: list[str]) -> tuple[pd.DataFrame, float]:
    """EE errorMatrix (rows = true, cols = predicted) -> labelled table and overall accuracy."""
    df = pd.DataFrame(m, index=classes, columns=classes).astype(int)
    total = df.values.sum()
    return df, (float(df.values.trace() / total) if total else float("nan"))


def labelled_parks() -> list[str]:
    return [s["id"] for s in sites.load() if labels.load(labels.path(s["id"]))]


def sample(site_id: str, points: list[dict], p: dict):
    """ee.FeatureCollection: classifier features at each point, on its own scene; cloudy points drop out."""
    import ee

    classes = p["classifier"]["classes"]
    parts = []
    for image_id, pts in by_image(points).items():  # builds the graph only; nothing fetched here
        img = ee.Image(f"{s2.S2}/{image_id}")
        clear = ee.Image(f"{s2.CSP}/{image_id}").select("cs_cdf").gte(p["s2"]["clear_threshold"])
        fc = ee.FeatureCollection([ee.Feature(ee.Geometry.Point(f["geometry"]["coordinates"]),
                                              {"class": classes.index(f["properties"]["class"]), "site": site_id})
                                   for f in pts])
        parts.append(s2.features(img, p).updateMask(clear).sampleRegions(
            fc, ["class", "site"], scale=p["s2"]["scale_m"]))
    return ee.FeatureCollection(parts).flatten()


def train(fc, p: dict):
    import ee

    return ee.Classifier.smileRandomForest(numberOfTrees=p["classifier"]["trees"], seed=p["seed"]).train(
        fc, "class", s2.feature_names(p))


def usable(points: list[dict], site: dict) -> list[dict]:
    """Points inside their own park's AOI only: a stray click could fall in a neighbour (Tismana 1/2 are ~60 m
    apart) and leak into that park's training set."""
    return [f for f in points if labels.inside(*f["geometry"]["coordinates"], site["geometry"])]


def training_set(park_ids: list[str], p: dict):
    import ee

    return ee.FeatureCollection([sample(s, usable(labels.load(labels.path(s)), sites.get(s)), p)
                                 for s in park_ids]).flatten()


def for_site(site_id: str, p: dict):
    """(classifier trained on every other labelled park, their ids), or (None, []) if there are none."""
    others = [s for s in labelled_parks() if s != site_id]
    if not others:
        return None, []
    return train(training_set(others, p), p), others


def evaluate(p: dict) -> dict:
    """One getInfo for all folds: {held-out park: error matrix}, each from a model that never saw that park."""
    import ee

    n = len(p["classifier"]["classes"])
    out = {}
    for held, train_parks in folds(labelled_parks()):
        clf = train(training_set(train_parks, p), p)
        out[held] = training_set([held], p).classify(clf).errorMatrix("class", "classification", list(range(n))).array()
    return ee.Dictionary(out).getInfo()


def main() -> None:
    p = params.load()
    try:
        project = ee_client.init()
        parks = labelled_parks()
        folds(parks)
    except (RuntimeError, ValueError) as e:
        raise SystemExit(str(e))
    path = setup_logging("classify")
    log.info("log=%s params_hash=%s ee_project=%s labelled=%s trees=%s seed=%s features=%s", path, params.hash_(),
             project, parks, p["classifier"]["trees"], p["seed"], s2.feature_names(p))
    for held, m in sorted(evaluate(p).items()):
        df, acc = matrix_frame(m, p["classifier"]["classes"])
        log.info("held out %s (trained on the other labelled parks): accuracy %.3f, n=%d\n%s",
                 held, acc, int(df.values.sum()), df.to_string())


if __name__ == "__main__":
    main()
