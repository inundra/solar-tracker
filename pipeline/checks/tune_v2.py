"""P29: tune the v2 monthly stage model with ground-truth labels, scored with NESTED leave-one-park-out.

The human asked (2026-12-12) to adjust the model as much as needed for the highest accuracy. To keep the number honest:
- training labels for a park = its ground-truth months (validation team) if it has them, else the blind stage dates;
- for every scored park P: the model is trained WITHOUT P, and the settings (RF leaf, feature set, decoder) are chosen
  by an inner leave-one-park-out over the other 8 ground-truth parks only. P's months never choose anything.
- also reported: the best single setting picked on all 9 parks (in-sample, optimistic, like v1's 80%).
Usage (in pipeline/): python -m checks.tune_v2
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "v2_monthly"))
import model_v2 as mv  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
GT = ROOT / "validare" / "stadii_lunare.csv"
IDS = ROOT / "pipeline" / "checks" / "parc_ids.yaml"
MAP = {"teren_gol": 0, "santier": 1, "panouri": 1, "gata": 2}
V1 = {"tismana_2": 97, "teius": 91, "titu": 88, "isalnita": 85, "rovinari": 84, "vacaresti": 77, "giurgiu": 71,
      "stalpu_2": 71, "tismana_1": 59}
OUT = ROOT / "pipeline" / "data" / "check_runs"

LEAVES = [1, 3, 8]
FEATSETS = ["no_fwd", "no_fwd_no_vs2023"]
ADVANCE = [0.2, 0.35, 0.5, 0.7]
SHARP = [0.5, 1.0, 1.5]
MINB = [1, 4, 7, 10]       # min months in în construcție (decoder)         # emission = p ** sharp (lower = trust the RF less, the decoder more)
EXCL_PREBUILT = ["ratesti", "ciorani"]


def featset(cols, name):
    fwd = ("_fmax12", "_fmin12", "_fmed12", "_fmed6")
    if name == "no_fwd_no_vs2023":
        return [c for c in cols if "_vs2023" not in c and not any(x in c for x in fwd)]
    if name == "no_fwd_no_ring":
        return [c for c in cols if not c.startswith(("rel_", "ring_")) and not any(x in c for x in fwd)]
    if name == "no_fwd":
        return [c for c in cols if not any(x in c for x in ("_fmax12", "_fmin12", "_fmed12", "_fmed6"))]
    return cols


def decode(p, adv, sharp, minb=1):
    mv.PARAMS["advance_p"] = adv
    mv.PARAMS["min_build_months"] = minb
    return mv.decode(np.clip(p, 1e-3, 1) ** sharp)


def main():
    ids = yaml.safe_load(open(IDS, encoding="utf-8"))
    inv = {v: k for k, v in ids.items()}
    gt = pd.read_csv(GT)
    gt["luna"] = pd.PeriodIndex(gt["luna"], freq="M")
    gt_sites = sorted(inv[p] for p in gt["parc_id"].unique())
    blind = mv.load_labels()
    sites = sorted(p.stem for p in mv.CACHE.glob("*.csv") if p.stem not in EXCL_PREBUILT)
    T, Ytrue = {}, {}
    for s in sites:
        m = mv.monthly(s)
        if s in gt_sites:
            g = gt[gt["parc_id"] == ids[s]].set_index("luna")["stadiu"].map(MAP)
            m["y"] = g.reindex(m.index).values           # GT months; nesigur / outside -> NaN (not trained on)
            Ytrue[s] = g.dropna()
        else:
            m["y"] = mv.labels_from_dates(m.index, blind.get(s))
        T[s] = m
    cols_all = mv.features(T[sites[0]])

    def acc(s, stage):
        y = Ytrue[s]
        pr = pd.Series(stage, index=T[s].index).reindex(y.index)
        return float((pr.values == y.values).mean() * 100)

    # probabilities for every (held-out set, leaf, featset): train on all sites not in `held`
    cache = {}

    def probs(held: tuple, target: str, leaf, fs):
        key = (held, target, leaf, fs)
        if key not in cache:
            cols = featset(cols_all, fs)
            mv.PARAMS["min_samples_leaf"] = leaf
            rf = mv.fit(pd.concat([T[k] for k in sites if k not in held]), cols)
            cache[key] = mv.proba(rf, T[target], cols)
        return cache[key]

    configs = list(itertools.product(LEAVES, FEATSETS, ADVANCE, SHARP, MINB))
    # single-level LOPO score of every config on every GT park (in-sample selection uses this)
    flat = {}
    for c in configs:
        leaf, fs, adv, sh, mb = c
        flat[c] = {s: acc(s, decode(probs((s,), s, leaf, fs), adv, sh, mb)) for s in gt_sites}
    best_in = max(configs, key=lambda c: np.mean(list(flat[c].values())))
    # nested: for outer park P choose config by inner LOPO over the other GT parks, with P also removed from training
    nested, chosen = {}, {}
    for P in gt_sites:
        inner = [s for s in gt_sites if s != P]
        scores = {}
        for c in configs:
            leaf, fs, adv, sh, mb = c
            scores[c] = np.mean([acc(q, decode(probs(tuple(sorted((P, q))), q, leaf, fs), adv, sh, mb)) for q in inner])
        cP = max(scores, key=scores.get)
        chosen[P] = cP
        leaf, fs, adv, sh, mb = cP
        nested[P] = acc(P, decode(probs((P,), P, leaf, fs), adv, sh, mb))
    rows = [{"site": s, "parc_id": ids[s], "v1": V1[s], "v2_P28": None, "nested": round(nested[s], 1),
             "nested_config": "leaf %d, %s, adv %.2f, sharp %.1f, minb %d" % chosen[s],
             "best_single_in_sample": round(flat[best_in][s], 1)} for s in gt_sites]
    t = pd.DataFrame(rows).sort_values("nested", ascending=False)
    md = t.drop(columns=["v2_P28"]).to_markdown(index=False)
    md += (f"\n\nMean over 9 parks: v1 {np.mean(list(V1.values())):.1f}% | nested LOPO {np.mean(list(nested.values())):.1f}%"
           f" | best single config in-sample {np.mean(list(flat[best_in].values())):.1f}% "
           f"{best_in}\n")
    top = sorted(configs, key=lambda c: -np.mean(list(flat[c].values())))[:8]
    md += "\nTop configs (LOPO model, config picked on all 9 = in-sample):\n"
    for c in top:
        md += f"- {c}: {np.mean(list(flat[c].values())):.1f}% {dict((k, round(v)) for k, v in flat[c].items())}\n"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"v2_tune_{sys.argv[1] if len(sys.argv) > 1 else 'r'}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
