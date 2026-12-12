"""P29 add-on: how much of the nested-LOPO error is timing. Same nested r4 predictions as v2_ens.md; a month counts
as right within ±k months if the true stage occurs in the predicted series within k months (k = 0, 1, 2).
Ground-truth months are themselves set by eye from the clearest monthly scene (± 1–2 months per stage_dates.yaml).
Usage (in pipeline/): python -m checks.tolerance_v2 -> data/check_runs/v2_tolerance.md
"""
import itertools

import numpy as np
import pandas as pd

from checks import tune_v2 as tv
from checks import tune_v2_ens as te


def main():
    ids, gts, sites, T, Y = te.build()
    cols = tv.mv.features(T[sites[0]])
    cache = {}

    def P(held, target):
        k = (held, target)
        if k not in cache:
            cache[k] = te.ens_proba([T[s] for s in sites if s not in held], T[target], cols)
        return cache[k]

    def acc(s, st, k=0):
        pr = pd.Series(st, index=T[s].index)
        ok = []
        for mo, y in Y[s].items():
            win = pr.loc[mo - k: mo + k]
            ok.append(y in set(win.values))
        return float(np.mean(ok) * 100)

    configs = list(itertools.product(te.ADVANCE, te.MINB))
    rows = []
    for p_ in gts:
        inner = [q for q in gts if q != p_]
        sc = {c: np.mean([acc(q, tv.decode(P(tuple(sorted((p_, q))), q), c[0], 1.0, c[1])) for q in inner]) for c in configs}
        c = max(sc, key=sc.get)
        st = tv.decode(P((p_,), p_), c[0], 1.0, c[1])
        rows.append({"site": p_, "parc_id": ids[p_], "exact": round(acc(p_, st, 0), 1), "within_1_month": round(acc(p_, st, 1), 1),
                     "within_2_months": round(acc(p_, st, 2), 1)})
    t = pd.DataFrame(rows).sort_values("exact", ascending=False)
    md = t.to_markdown(index=False)
    md += f"\n\nMean: exact {t.exact.mean():.1f}% | ±1 month {t.within_1_month.mean():.1f}% | ±2 months {t.within_2_months.mean():.1f}%\n"
    (tv.OUT / "v2_tolerance.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
