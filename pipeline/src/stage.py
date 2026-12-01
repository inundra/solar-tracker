"""Pure: per-site time series (extract.COLS) -> stage per date, clearing and modules dates (P7).

Only clear S2 observations (obs) with class fractions count as evidence; fractions are over the whole AOI
(fence + ~200 m buffer), decided 2026-12-01:
- clearing hit: vegetation <= (1 - veg_drop) x baseline (relative drop) AND bare >= bare_min, where the baseline
  is the median vegetation of the same calendar month in earlier years (removes the crop season).
- modules hit: panel >= panel_min.
- an event is confirmed by confirm_n consecutive hits; its date is [last obs before, obs that confirms].
- construit: after modules, panel >= built_frac x plateau, and the plateau (median of the last confirm_n obs) grew
  by <= plateau_growth of its level over the last window_days; a park still filling up stays în construcție.
- nesigur: fewer than min_obs_window clear S2 obs in (t - window_days, t] and no decisive S1 change
  (|log-ratio| >= s1.decisive_db) in that window.
"""
from __future__ import annotations

import pandas as pd

STAGES = ("neînceput", "în construcție", "construit", "nesigur")
NOT, BUILDING, BUILT, UNSURE = STAGES


def observations(df: pd.DataFrame) -> pd.DataFrame:
    """One row per date: same-day scenes (separate datatakes, 33 dates at Tismana 1) would otherwise confirm an
    event, or fill the nesigur window, on their own. Fractions = median; system_index = all ids joined by '|'."""
    s2 = df[(df["sensor"] == "S2") & df["obs"].astype(bool) & df["frac_vegetation"].notna()]
    fr = [c for c in s2.columns if c.startswith("frac_")]
    return (s2.sort_values(["date", "system_index"]).groupby("date", as_index=False)
            .agg(system_index=("system_index", "|".join), **{c: (c, "median") for c in fr}))


def veg_baseline(o: pd.DataFrame) -> pd.Series:
    """Median vegetation of the same month in earlier years; NaN in the first year of a series."""
    m, y = o["date"].dt.month, o["date"].dt.year
    return pd.Series([o.loc[(m == mi) & (y < yi), "frac_vegetation"].median() for mi, yi in zip(m, y)], index=o.index)


def confirmed(o: pd.DataFrame, hits: pd.Series, n: int) -> dict | None:
    h = hits.to_numpy()
    for i in range(len(h) - n + 1):
        if h[i:i + n].all():
            day = lambda k: o["date"].iloc[k].strftime("%Y-%m-%d")
            return {"from": day(i - 1) if i else None, "to": day(i + n - 1),
                    "image_ids": "|".join(o["system_index"].iloc[i:i + n]).split("|")}
    return None


def plateau(o: pd.DataFrame, n: int, window_days: int, growth: float) -> float | None:
    """Final panel level if it has stopped growing, else None.
    shortcut: judged once at the series end and applied to all dates, so a noisy last window can remove construit
    from a park finished years ago; judge as-of each date if P11 shows it."""
    if len(o) < n:
        return None
    end = o["frac_panel"].iloc[-n:].median()
    before = o[o["date"] <= o["date"].iloc[-1] - pd.Timedelta(days=window_days)]
    if end <= 0 or len(before) < n:
        return None
    start = before["frac_panel"].iloc[-n:].median()
    return end if end - start <= growth * end else None


def decide(df: pd.DataFrame, p: dict) -> dict:
    ps, n = p["stage"], p["stage"]["confirm_n"]
    o = observations(df)
    clearing = modules = None
    obs_stage = pd.Series(dtype=object, index=pd.DatetimeIndex([]))
    if len(o):
        hit_clear = (o["frac_vegetation"] <= (1 - ps["veg_drop"]) * veg_baseline(o)) & (o["frac_bare"] >= ps["bare_min"])
        clearing = confirmed(o, hit_clear, n)
        modules = confirmed(o, o["frac_panel"] >= ps["panel_min"], n)
        started = min(pd.Timestamp(e["to"]) for e in (clearing, modules) if e) if (clearing or modules) else None
        level = plateau(o, n, ps["window_days"], ps["plateau_growth"]) if modules else None
        built = None
        if level is not None:
            ok = (o["date"] >= pd.Timestamp(modules["to"])) & (o["frac_panel"] >= ps["built_frac"] * level)
            built = o.loc[ok, "date"].min() if ok.any() else None
        obs_stage = pd.Series([BUILT if built is not None and t >= built else
                               BUILDING if started is not None and t >= started else NOT for t in o["date"]],
                              index=o["date"])

    s1 = df[(df["sensor"] == "S1") & df["obs"].astype(bool)]
    s1_change = s1[["vv_lr", "vh_lr"]].abs().max(axis=1) >= p["s1"]["decisive_db"]
    window = pd.Timedelta(days=ps["window_days"])
    rows = []
    for t in sorted(df["date"].unique()):
        t = pd.Timestamp(t)
        in_win = lambda d: (d > t - window) & (d <= t)
        thin = in_win(o["date"]).sum() < ps["min_obs_window"] if len(o) else True
        decisive = bool(s1_change[in_win(s1["date"]).to_numpy()].any())
        past = obs_stage[obs_stage.index <= t]
        last = o[o["date"] <= t]
        stage = UNSURE if (thin and not decisive) or past.empty else past.iloc[-1]
        rows.append({"date": t, "stage": stage, "image_id": last["system_index"].iloc[-1] if len(last) else None})
    series = pd.DataFrame(rows, columns=["date", "stage", "image_id"])
    return {"series": series, "clearing_date": clearing, "modules_date": modules,
            "current_stage": series["stage"].iloc[-1] if len(series) else UNSURE}
