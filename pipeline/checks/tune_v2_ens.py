"""P29 round 4: ensemble v2 (few choices -> stable honest score). Reads ground truth (checks/ only).

Emission = mean RF probability over leaf {1,3,8} x feature sets {no_fwd, no_fwd_no_vs2023} (6 forests, no selection).
Only the decoder (advance, min build months) is chosen, by nested leave-one-park-out over the other GT parks.
Usage (in pipeline/): python -m checks.tune_v2_ens  -> data/check_runs/v2_ens.md
"""
import itertools
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from checks import tune_v2 as tv

mv = tv.mv
LEAVES = [1, 3, 8]
FEATSETS = ["no_fwd", "no_fwd_no_vs2023"]
ADVANCE = [0.2, 0.35, 0.5]
MINB = [1, 4, 7]


def build():
    import yaml
    ids = yaml.safe_load(open(tv.IDS, encoding="utf-8"))
    inv = {v: k for k, v in ids.items()}
    gt = pd.read_csv(tv.GT)
    gt["luna"] = pd.PeriodIndex(gt["luna"], freq="M")
    gts = sorted(inv[p] for p in gt["parc_id"].unique())
    blind = mv.load_labels()
    sites = sorted(p.stem for p in mv.CACHE.glob("*.csv") if p.stem not in tv.EXCL_PREBUILT)
    T, Y = {}, {}
    for s in sites:
        m = mv.monthly_px(s) if os.environ.get("V2_PX") else mv.monthly(s)
        if s in gts:
            g = gt[gt["parc_id"] == ids[s]].set_index("luna")["stadiu"].map(tv.MAP)
            m["y"] = g.reindex(m.index).values
            Y[s] = g.dropna()
        else:
            m["y"] = mv.labels_from_dates(m.index, blind.get(s))
        T[s] = m
    return ids, gts, sites, T, Y


def ens_proba(train_frames, target_frame, cols_all):
    ps = []
    for leaf, fs in itertools.product(LEAVES, FEATSETS):
        cols = tv.featset(cols_all, fs)
        mv.PARAMS["min_samples_leaf"] = leaf
        rf = mv.fit(pd.concat(train_frames), cols)
        ps.append(mv.proba(rf, target_frame, cols))
    return np.mean(ps, 0)


def main(tag="ens"):
    ids, gts, sites, T, Y = build()
    cols_all = mv.features(T[sites[0]])
    cache = {}

    def P(held, target):
        k = (held, target)
        if k not in cache:
            cache[k] = ens_proba([T[s] for s in sites if s not in held], T[target], cols_all)
        return cache[k]

    def acc(s, st):
        pr = pd.Series(st, index=T[s].index).reindex(Y[s].index)
        return float((pr.values == Y[s].values).mean() * 100)

    configs = list(itertools.product(ADVANCE, MINB))
    flat = {c: {s: acc(s, tv.decode(P((s,), s), c[0], 1.0, c[1])) for s in gts} for c in configs}
    nested, chosen = {}, {}
    for p_ in gts:
        inner = [q for q in gts if q != p_]
        sc = {c: np.mean([acc(q, tv.decode(P(tuple(sorted((p_, q))), q), c[0], 1.0, c[1])) for q in inner]) for c in configs}
        c = max(sc, key=sc.get)
        chosen[p_] = c
        nested[p_] = acc(p_, tv.decode(P((p_,), p_), c[0], 1.0, c[1]))
    best = max(configs, key=lambda c: np.mean(list(flat[c].values())))
    t = pd.DataFrame([{"site": s, "parc_id": ids[s], "v1": tv.V1[s], "nested": round(nested[s], 1),
                       "chosen (adv, minb)": chosen[s], "best_fixed_in_sample": round(flat[best][s], 1)} for s in gts])
    t = t.sort_values("nested", ascending=False)
    md = t.to_markdown(index=False)
    md += f"\n\nMean: v1 {np.mean(list(tv.V1.values())):.1f}% | nested {np.mean(list(nested.values())):.1f}% | best fixed decoder in-sample {np.mean(list(flat[best].values())):.1f}% {best}\n\nAll decoder settings (in-sample means):\n"
    for c in configs:
        md += f"- {c}: {np.mean(list(flat[c].values())):.1f}% {dict((k, round(v)) for k, v in flat[c].items())}\n"
    (tv.OUT / f"v2_{tag}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
