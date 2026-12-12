"""P29 final: v2 = 6-forest ensemble (round 4) + forward-only decoder with min build months.

1. Monthly stage, 9 ground-truth parks: nested leave-one-park-out (see data/check_runs/v2_ens.md) and the
   final decoder's LOPO table.
2. Current stage, fresh parks never used for anything (backend outlines, + 200 m): model trained on every labelled
   park; compared with the validation team's `stadiu_curent` in parcuri.csv. Also Călugăreni (left out of training).
3. Writes experiments/v2_monthly/results/etape_lunare_v2.csv (stage per park and month) for the backend / site.
Usage (in pipeline/): python -m checks.final_v2
"""
import pandas as pd

from checks import tune_v2 as tv
from checks import tune_v2_ens as te

mv = tv.mv
FINAL_DECODER = (0.5, 4)   # (advance, min build months): best on all 9 in LOPO; honest estimate is the nested score
FRESH = {"x_bh001": "BH-001", "x_bv001": "BV-001", "x_ms001": "MS-001", "x_sj001": "SJ-001", "x_sm001": "SM-001",
         "calugareni": "GR-004"}
CUR = {"teren_gol": "neînceput", "santier": "în construcție", "panouri": "în construcție", "gata": "construit"}


def main():
    ids, gts, sites, T, Y = te.build()
    cols = mv.features(T[sites[0]])
    rows, monthly_rows = [], []
    park = pd.read_csv(tv.GT.parent / "parcuri.csv").set_index("parc_id")
    # GT parks, LOPO with the final decoder
    for s in gts:
        p = te.ens_proba([T[k] for k in sites if k != s], T[s], cols)
        st = tv.decode(p, FINAL_DECODER[0], 1.0, FINAL_DECODER[1])
        pr = pd.Series(st, index=T[s].index)
        acc = float((pr.reindex(Y[s].index).values == Y[s].values).mean() * 100)
        cur = mv.STAGES[st[T[s]["n_obs"].values > 0][-1]]
        rows.append({"park": s, "parc_id": ids[s], "kind": "ground truth (LOPO)", "monthly_acc": round(acc, 1),
                     "current_v2": cur, "current_truth": CUR[park.loc[ids[s], "stadiu_curent"]]})
        monthly_rows += [{"site_id": s, "parc_id": ids[s], "luna": str(k), "etapa_v2": mv.STAGES[v]} for k, v in pr.items()]
    # fresh parks: train on everything labelled
    for s, pid in FRESH.items():
        m = mv.monthly(s)
        p = te.ens_proba([T[k] for k in sites if k != s], m, cols)
        st = tv.decode(p, FINAL_DECODER[0], 1.0, FINAL_DECODER[1])
        cur = mv.STAGES[st[m["n_obs"].values > 0][-1]]
        first2 = next((str(m.index[i]) for i in range(len(st)) if st[i] == 2), None)
        rows.append({"park": s, "parc_id": pid, "kind": "fresh (never used)", "monthly_acc": None, "current_v2": cur,
                     "current_truth": CUR[park.loc[pid, "stadiu_curent"]], "first_construit": first2})
        monthly_rows += [{"site_id": s, "parc_id": pid, "luna": str(k), "etapa_v2": mv.STAGES[v]}
                         for k, v in zip(m.index, st)]
    t = pd.DataFrame(rows)
    t["current_ok"] = t["current_v2"] == t["current_truth"]
    md = t.to_markdown(index=False)
    g = t[t.kind.str.startswith("ground")]
    f = t[t.kind.str.startswith("fresh")]
    md += (f"\n\nFinal decoder {FINAL_DECODER}: monthly mean over 9 GT parks (LOPO, decoder picked on all 9) "
           f"{g.monthly_acc.mean():.1f}%; current stage right: GT parks {g.current_ok.sum()}/{len(g)}, "
           f"fresh parks {f.current_ok.sum()}/{len(f)}\n")
    (tv.OUT / "v2_final.md").write_text(md, encoding="utf-8")
    out = mv.HERE / "results"
    out.mkdir(exist_ok=True)
    pd.DataFrame(monthly_rows).to_csv(out / "etape_lunare_v2.csv", index=False)
    print(md)


if __name__ == "__main__":
    main()
