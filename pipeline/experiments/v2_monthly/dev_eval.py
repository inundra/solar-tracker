"""Development check: LOPO accuracy against the TRAINING labels (stage_dates*.yaml), never ground truth."""
import numpy as np, pandas as pd, model_v2 as mv
labels = mv.load_labels()
sites = sorted({p.stem for p in mv.CACHE.glob("*.csv")})
res = mv.lopo(sites, labels)
rows=[]
for s in sites:
    r = res[s]; r = r[(r.index >= pd.Period("2024-01","M"))].dropna(subset=["y"])
    if len(r)==0: continue
    rows.append((s, len(r), round((r.raw==r.y).mean()*100), round((r.stage==r.y).mean()*100)))
t=pd.DataFrame(rows,columns=["site","months","raw","decoded"]); print(t.to_string(index=False)); print("mean", t.raw.mean().round(1), t.decoded.mean().round(1))
