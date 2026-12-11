"""Dev grid on TRAINING labels only (LOPO). Picks the design before the single ground-truth score."""
import itertools, pandas as pd, numpy as np, model_v2 as mv
labels = mv.load_labels()
all_sites = sorted({p.stem for p in mv.CACHE.glob("*.csv")})
tables = {}
for s in all_sites:
    m = mv.monthly(s); m["y"] = mv.labels_from_dates(m.index, labels.get(s)); tables[s] = m
cols_all = mv.features(next(iter(tables.values())))
def run(train_excl, cols, adv, leaf):
    mv.PARAMS["advance_p"] = adv; mv.PARAMS["min_samples_leaf"] = leaf
    accs = {}
    for s in all_sites:
        if tables[s]["y"].isna().all() or s in ("ratesti", "ciorani"): continue
        train = pd.concat([t for k, t in tables.items() if k != s and k not in train_excl])
        rf = mv.fit(train, cols); p = mv.proba(rf, tables[s], cols); st = mv.decode(p)
        r = pd.DataFrame({"st": st, "y": tables[s]["y"].values}, index=tables[s].index)
        r = r[r.index >= pd.Period("2024-01", "M")]
        accs[s] = (r.st == r.y).mean() * 100
    return accs
simple = [c for c in cols_all if not any(x in c for x in ["_tmax12","_tmin12","_tmed12","_fmax12","_fmin12","_fmed12","_fmed6","_tmed6"])]
for excl, cname, adv, leaf in itertools.product([(), ("ratesti","ciorani")], ["all","simple"], [0.02, 0.05, 0.1], [3]):
    a = run(excl, cols_all if cname=="all" else simple, adv, leaf)
    print(len(excl), cname, adv, leaf, round(np.mean(list(a.values())),1), {k: round(v) for k,v in a.items()})
