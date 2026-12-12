"""Score the v2 monthly stage model against the validation team's monthly ground truth, once.

The only v2 file that reads ../validare/. Same stage mapping as checks/check_run.py:
teren_gol -> neînceput, santier/panouri -> în construcție, gata -> construit; `nesigur` months are skipped.
Usage (in pipeline/): python -m checks.check_v2 -> prints per-park accuracy, writes data/check_runs/v2_score.md
and data/check_runs/v2_months.csv
"""
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments" / "v2_monthly"))
import model_v2 as mv  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
GT = ROOT / "validare" / "stadii_lunare.csv"
IDS = ROOT / "pipeline" / "checks" / "parc_ids.yaml"
MAP = {"teren_gol": 0, "santier": 1, "panouri": 1, "gata": 2}
V1 = {"tismana_2": 97, "teius": 91, "titu": 88, "isalnita": 85, "rovinari": 84, "vacaresti": 77, "giurgiu": 71,
      "stalpu_2": 71, "tismana_1": 59}  # explain.md §6, check-run 2026-12-11_458e29e


def main():
    ids = yaml.safe_load(open(IDS, encoding="utf-8"))
    inv = {v: k for k, v in ids.items()}
    gt = pd.read_csv(GT)
    gt = gt[gt["stadiu"].isin(MAP)]
    gt_sites = [inv[p] for p in gt["parc_id"].unique()]
    labels = mv.load_labels()
    all_sites = sorted({p.stem for p in mv.CACHE.glob("*.csv")})
    res = mv.lopo(all_sites, labels)
    rows, months = [], []
    for s in gt_sites:
        g = gt[gt["parc_id"] == ids[s]].copy()
        g["luna"] = pd.PeriodIndex(g["luna"], freq="M")
        r = res[s].reindex(g["luna"])
        g["true"] = g["stadiu"].map(MAP).values
        g["pred"] = r["stage"].values
        g["raw"] = r["raw"].values
        acc = (g["true"] == g["pred"]).mean() * 100
        raw = (g["true"] == g["raw"]).mean() * 100
        rows.append({"site": s, "parc_id": ids[s], "months": len(g), "v1": V1.get(s), "v2_raw": round(raw),
                     "v2": round(acc, 1)})
        g["site"] = s
        months.append(g[["site", "parc_id", "luna", "stadiu", "true", "pred", "raw"]])
    t = pd.DataFrame(rows).sort_values("v2", ascending=False)
    allm = pd.concat(months)
    pooled = (allm["true"] == allm["pred"]).mean() * 100
    out = ROOT / "pipeline" / "data" / "check_runs"
    out.mkdir(exist_ok=True)
    allm.to_csv(out / "v2_months.csv", index=False)
    md = t.to_markdown(index=False)
    md += f"\n\nMean over parks: v1 {t['v1'].mean():.1f}%, v2 raw {t['v2_raw'].mean():.1f}%, v2 {t['v2'].mean():.1f}%"
    md += f"\nPooled over {len(allm)} months: v2 {pooled:.1f}%\n"
    (out / "v2_score.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
