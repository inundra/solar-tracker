"""Pure: per-site time series (extract.COLS) -> stage per date, clearing and modules dates (P7).

Only clear S2 observations (obs) with class fractions count as evidence; fractions are over the whole AOI
(fence + ~200 m buffer), decided 2026-12-01:
- clearing hit: vegetation <= (1 - veg_drop) x baseline (relative drop) AND bare >= bare_min, where the baseline
  is the median vegetation of the same calendar month in earlier years (removes the crop season).
  A confirmed run of hits counts only if it lasts: every peak season (stage.peak_months, May-Aug) from it through
  the next full one keeps vegetation <= (1 - veg_drop) x the peak-season median of earlier years, or modules come
  by then (crop rotation greens up again, decided 2026-12-09). Not observed yet: nesigur from that run on.
- modules hit: panel >= panel_min, leaf-on scenes only (mwp.area_months: winter scenes misread panels), and it
  lasts the same way (peak-season median panel >= panel_min); the plateau and construit use leaf-on scenes too.
- an event is confirmed by confirm_n consecutive hits; its date is [last obs before, obs that confirms].
- construit: after modules, panel >= built_frac x plateau, and the plateau (median of the last confirm_n obs) grew
  by <= plateau_growth of its level over the last window_days; a park still filling up stays în construcție.
- change zone (src/changezone.py): when the series has zone_frac_* values, clearing / modules / construit use
  those instead of the whole-AOI frac_* (a partly cleared outline is not diluted by the rest); else frac_*.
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
    fr = [c for c in s2.columns if c.startswith("frac_") or c == "ring_ndvi"]
    return (s2.sort_values(["date", "system_index"]).groupby("date", as_index=False)
            .agg(system_index=("system_index", "|".join), **{c: (c, "median") for c in fr}))


def veg_baseline(o: pd.DataFrame, col: str = "frac_vegetation") -> pd.Series:
    """Median of `col` in the same month of earlier years; NaN in the first year of a series."""
    m, y = o["date"].dt.month, o["date"].dt.year
    return pd.Series([o.loc[(m == mi) & (y < yi), col].median() for mi, yi in zip(m, y)], index=o.index)


def regional_drought(o: pd.DataFrame, p: dict) -> pd.Series:
    """True where the ring around the park lost greenness too (ring NDVI below (1 - ring_drop) x its same-month
    baseline): a regional dry spell, not works (Tismana 1 2024, ON5). False without ring data."""
    drop = p["stage"].get("ring_drop")
    if drop is None or "ring_ndvi" not in o or o["ring_ndvi"].isna().all():
        return pd.Series(False, index=o.index)
    return (o["ring_ndvi"] < (1 - drop) * veg_baseline(o, "ring_ndvi")).fillna(False)


def runs(o: pd.DataFrame, hits: pd.Series, n: int):
    """Each run of >= n consecutive hits, in order, as an event dated at its n-th hit."""
    h, i = hits.to_numpy(), 0
    day = lambda k: o["date"].iloc[k].strftime("%Y-%m-%d")
    while i <= len(h) - n:
        if h[i:i + n].all():
            yield {"from": day(i - 1) if i else None, "to": day(i + n - 1),
                   "image_ids": "|".join(o["system_index"].iloc[i:i + n]).split("|")}
            while i < len(h) and h[i]:
                i += 1
        else:
            i += 1


def confirmed(o: pd.DataFrame, hits: pd.Series, n: int) -> dict | None:
    return next(runs(o, hits, n), None)


def lasting(o: pd.DataFrame, ev: dict, ok, p: dict, modules: dict | None = None) -> bool | None:
    """Does an event last? Every peak season from just after it through the next full one must have ok(median
    of its peak observations); for a clearing, modules by then also count. None while that season is unseen."""
    ps = p["stage"]
    to, months = pd.Timestamp(ev["to"]), ps["peak_months"]
    year = to.year if to < pd.Timestamp(to.year, min(months), 1) else to.year + 1
    end = pd.Timestamp(year, max(months), 1) + pd.offsets.MonthEnd(0)
    if modules and pd.Timestamp(modules["to"]) <= end:
        return True
    after = o[o["date"].dt.month.isin(months) & (o["date"] > to) & (o["date"] <= end)]
    if (after["date"].dt.year == year).sum() < ps["confirm_n"]:
        return None
    return bool(all(ok(g) for _, g in after.groupby(after["date"].dt.year)))


def plateau(o: pd.DataFrame, n: int, window_days: int, growth: float) -> float | None:
    """Final panel level if it has stopped growing, else None: median panel of the obs in the last window_days vs
    the window_days before it (>= n obs each), so one noisy scene does not decide (Titu, P12 2026-12-09).
    shortcut: judged once at the series end and applied to all dates, so a noisy last window can remove construit
    from a park finished years ago; judge as-of each date if P11 shows it."""
    if o.empty:
        return None
    last, w = o["date"].iloc[-1], pd.Timedelta(days=window_days)
    end_w = o.loc[o["date"] > last - w, "frac_panel"]
    start_w = o.loc[(o["date"] > last - 2 * w) & (o["date"] <= last - w), "frac_panel"]
    if len(end_w) < n or len(start_w) < n:
        return None
    end, start = end_w.median(), start_w.median()
    return end if end > 0 and end - start <= growth * end else None


def use_zone(df: pd.DataFrame) -> pd.DataFrame:
    """zone_frac_* in place of frac_* when the series has any zone values (decided 2026-12-09)."""
    z = [c for c in df.columns if c.startswith("zone_frac_")]
    if not z or df[z].isna().all().all():
        return df.drop(columns=z)
    return df.drop(columns=[c[len("zone_"):] for c in z]).rename(columns={c: c[len("zone_"):] for c in z})


def decide(df: pd.DataFrame, p: dict) -> dict:
    ps, n = p["stage"], p["stage"]["confirm_n"]
    s1 = df[(df["sensor"] == "S1") & df["obs"].astype(bool)]
    s1_change = s1[["vv_lr", "vh_lr"]].abs().max(axis=1) >= p["s1"]["decisive_db"]
    window = pd.Timedelta(days=ps["window_days"])
    if ps.get("panel_source") == "p16":  # panel share from the P16 detector instead of the 4-class RF
        if df.loc[df["sensor"] == "S2", "frac_p16"].isna().all():
            raise ValueError("stage.panel_source is p16 but the series has no frac_p16: re-extract with --refresh")
        df = df.assign(frac_panel=df["frac_p16"], zone_frac_panel=df["zone_frac_p16"])
    o = observations(use_zone(df))
    clearing = modules = None
    obs_stage = pd.Series(dtype=object, index=pd.DatetimeIndex([]))
    if len(o):
        leaf = o[o["date"].dt.month.isin(p["mwp"]["area_months"])].reset_index(drop=True)
        panel_ok = lambda g: g["frac_panel"].median() >= ps["panel_min"]
        modules = next((ev for ev in runs(leaf, leaf["frac_panel"] >= ps["panel_min"], n)
                        if lasting(o, ev, panel_ok, p) is not False), None)
        hit_clear = ((o["frac_vegetation"] <= (1 - ps["veg_drop"]) * veg_baseline(o)) & (o["frac_bare"] >= ps["bare_min"])
                     & ~regional_drought(o, p))
        pending = None
        lead = pd.Timedelta(days=ps["max_lead_days"])
        for ev in runs(o, hit_clear, n):
            if modules and not pd.Timedelta(0) <= pd.Timestamp(modules["to"]) - pd.Timestamp(ev["to"]) <= lead:
                continue  # after the panels, or fallow farmland years before them: not the works (Titu 2023)
            in_peak = o["date"].dt.month.isin(ps["peak_months"])
            base = o.loc[in_peak & (o["date"].dt.year < pd.Timestamp(ev["to"]).year), "frac_vegetation"].median()
            veg_ok = lambda g: g["frac_vegetation"].median() <= (1 - ps["veg_drop"]) * base
            ok = None if pd.isna(base) else lasting(o, ev, veg_ok, p, modules)
            if ok:
                clearing = ev
                break
            if ok is None:  # next summer not seen yet: neither confirmed nor rejected
                pending = pd.Timestamp(ev["to"])
                break
        started = min(pd.Timestamp(e["to"]) for e in (clearing, modules) if e) if (clearing or modules) else None
        level = plateau(leaf, n, ps["window_days"], ps["plateau_growth"]) if modules else None
        built = None
        if level is not None:
            ok = (leaf["date"] >= pd.Timestamp(modules["to"])) & (leaf["frac_panel"] >= ps["built_frac"] * level)
            ev = confirmed(leaf, ok, n)
            built = pd.Timestamp(ev["to"]) if ev else None
        obs_stage = pd.Series([BUILT if built is not None and t >= built else
                               BUILDING if started is not None and t >= started else
                               UNSURE if pending is not None and t >= pending else NOT for t in o["date"]],
                              index=o["date"])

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
