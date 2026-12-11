import pandas as pd

from src import extract, params, stage

P = {"stage": {"veg_drop": 0.40, "bare_min": 0.25, "panel_min": 0.20, "built_frac": 0.90, "confirm_n": 2,
               "window_days": 45, "min_obs_window": 2, "plateau_growth": 0.10, "peak_months": [5, 6, 7, 8],
               "max_lead_days": 548},
     "s1": {"decisive_db": 1.5}, "mwp": {"area_months": [4, 5, 6, 7, 8, 9, 10]}}
NOT, BUILDING, BUILT, UNSURE = "neînceput", "în construcție", "construit", "nesigur"


def s2(date, veg, bare, panel=0.0, obs=True):
    return {"sensor": "S2", "date": date, "system_index": f"img_{date}", "tile": "34TFQ", "clear_frac": 1.0 if obs else 0.1,
            "obs": obs, "frac_vegetation": veg, "frac_bare": bare, "frac_panel": panel,
            "frac_other": None if veg is None else max(0.0, 1 - veg - bare - panel)}


def s1(date, lr):
    return {"sensor": "S1", "date": date, "system_index": f"s1_{date}", "obs": True, "vv_lr": lr, "vh_lr": 0.0}


def frame(rows):
    return pd.DataFrame(rows).reindex(columns=extract.COLS).assign(date=lambda d: pd.to_datetime(d["date"]))


def every(start, end, days=10):
    return [d.strftime("%Y-%m-%d") for d in pd.date_range(start, end, freq=f"{days}D")]


def farm(dates, veg=0.8, bare=0.1):
    return [s2(d, veg, bare) for d in dates]


def stages(res):
    return res["series"].set_index(res["series"]["date"].dt.strftime("%Y-%m-%d"))["stage"]


def test_clean_build():
    rows = farm(every("2023-01-01", "2023-12-31"))
    rows += farm(every("2024-01-05", "2024-04-25"))                                 # untouched until late April
    rows += [s2(d, 0.30, 0.50) for d in every("2024-05-05", "2024-08-30")]          # cleared
    rows += [s2(d, 0.30, 0.30, 0.30) for d in every("2024-09-05", "2025-06-30")]    # panels, stable
    res = stage.decide(frame(rows), P)
    assert (res["clearing_date"]["from"], res["clearing_date"]["to"]) == ("2024-04-24", "2024-05-15")
    assert (res["modules_date"]["from"], res["modules_date"]["to"]) == ("2024-08-23", "2024-09-15")
    st = stages(res)
    assert st["2024-04-24"] == NOT and st["2024-05-15"] == BUILDING and st["2024-09-05"] == BUILDING
    assert st["2024-09-15"] == BUILDING and st["2024-09-25"] == BUILT and res["current_stage"] == BUILT  # construit confirmed like any event
    order = {NOT: 0, BUILDING: 1, BUILT: 2}
    known = res["series"]["stage"][res["series"]["stage"] != UNSURE]
    assert known.map(order).is_monotonic_increasing
    assert st["2023-01-01"] == UNSURE  # the very first image alone is too thin a window


def test_event_cites_confirming_images():
    rows = farm(every("2023-01-01", "2023-12-31")) + [s2(d, 0.3, 0.5) for d in every("2024-01-05", "2024-08-31")]
    ev = stage.decide(frame(rows), P)["clearing_date"]
    assert ev["image_ids"] == ["img_2024-01-05", "img_2024-01-15"]


def test_two_scenes_on_one_day_count_once():
    rows = farm(every("2023-01-01", "2024-12-31"))
    twin = dict(s2("2024-06-14", 0.3, 0.5), system_index="img_2024-06-14b")
    rows = [s2(r["date"], 0.3, 0.5) if r["date"] == "2024-06-14" else r for r in rows] + [twin]
    res = stage.decide(frame(rows), P)
    assert res["clearing_date"] is None                     # a one-day double hit is still one day
    gap = [s2("2024-03-01", 0.8, 0.1), dict(s2("2024-03-01", 0.8, 0.1), system_index="img_b")]
    st = stages(stage.decide(frame(farm(every("2023-01-01", "2023-12-31")) + gap), P))
    assert st["2024-03-01"] == UNSURE                       # one date with two scenes is still one observation


def test_never_started():
    res = stage.decide(frame(farm(every("2023-01-01", "2025-06-30"))), P)
    assert res["clearing_date"] is None and res["modules_date"] is None
    assert set(res["series"]["stage"].iloc[1:]) == {NOT} and res["current_stage"] == NOT


def test_single_flicker_is_not_confirmed():
    rows = farm(every("2023-01-01", "2024-12-31"))
    rows = [s2(r["date"], 0.3, 0.5) if r["date"] == "2024-06-14" else r for r in rows]
    res = stage.decide(frame(rows), P)
    assert res["clearing_date"] is None and res["current_stage"] == NOT


def test_seasonal_low_is_not_clearing():
    """Winter vegetation is low every year: against the same month of earlier years it isn't a drop."""
    winter = ("12", "01", "02")
    rows = [s2(d, 0.35 if d[5:7] in winter else 0.8, 0.3 if d[5:7] in winter else 0.1)
            for d in every("2023-01-01", "2025-03-31")]
    assert stage.decide(frame(rows), P)["clearing_date"] is None


def test_cloudy_gap_is_nesigur_unless_s1_decisive():
    clear = farm(every("2023-01-01", "2023-12-31")) + farm(every("2024-01-05", "2024-05-31"))
    gap = [s2(d, None, None, None, obs=False) for d in every("2024-06-05", "2024-08-31", 5)]
    after = farm(every("2024-09-05", "2024-10-31"))
    quiet = [s1(d, 0.3) for d in every("2024-06-02", "2024-08-31", 12)]
    st = stages(stage.decide(frame(clear + gap + after + quiet), P))
    assert st["2024-05-24"] == NOT and st["2024-08-04"] == UNSURE and st["2024-10-25"] == NOT
    loud = [s1(d, 2.5) for d in every("2024-06-02", "2024-08-31", 12)]
    st = stages(stage.decide(frame(clear + gap + after + loud), P))
    assert st["2024-08-04"] == NOT


def test_panels_still_growing_is_not_construit():
    rows = farm(every("2023-01-01", "2023-12-31"))
    rows += [s2(d, 0.3, 0.5) for d in every("2024-01-05", "2024-03-31")]
    rows += [s2(d, 0.3, 0.3, 0.20 + 0.01 * i) for i, d in enumerate(every("2024-04-05", "2024-07-31"))]
    res = stage.decide(frame(rows), P)
    assert res["modules_date"] is not None and res["current_stage"] == BUILDING
    assert BUILT not in set(res["series"]["stage"])


def test_no_observations_at_all_is_nesigur():
    rows = [s2(d, None, None, None, obs=False) for d in every("2024-01-01", "2024-03-01")]
    res = stage.decide(frame(rows), P)
    assert res["current_stage"] == UNSURE and res["clearing_date"] is None


def test_crop_rotation_is_not_clearing():
    """A field bare one summer and green again the next is farming, not works (check-run 2026-12-09: Titu 2023)."""
    rows = farm(every("2022-01-01", "2023-05-31"))
    rows += [s2(d, 0.3, 0.5) for d in every("2023-06-05", "2023-10-31")]        # harvested early, ploughed
    rows += farm(every("2023-11-05", "2024-12-31"))                              # green again next summer
    res = stage.decide(frame(rows), P)
    assert res["clearing_date"] is None and res["current_stage"] == NOT


def test_clearing_waits_for_next_summer():
    """Cleared, but the next May-August not seen yet: nesigur, not a confident în construcție."""
    rows = farm(every("2023-01-01", "2024-08-31")) + [s2(d, 0.3, 0.5) for d in every("2024-09-05", "2024-12-31")]
    res = stage.decide(frame(rows), P)
    assert res["clearing_date"] is None
    st = stages(res)
    assert st[st.index <= "2024-08-31"].iloc[-1] == NOT and res["current_stage"] == UNSURE


def test_winter_panel_spike_is_not_modules():
    """Winter scenes misread as panel (Ișalnița Dec 2022, 54%) must not date the modules."""
    rows = farm(every("2023-01-01", "2025-06-30"))
    rows = [s2(r["date"], 0.3, 0.2, 0.5) if r["date"][5:7] in ("12", "01") and r["date"][:4] == "2024" else r
            for r in rows]
    res = stage.decide(frame(rows), P)
    assert res["modules_date"] is None


def test_dip_then_green_summer_is_not_the_clearing():
    """A spring dip followed by a green summer is not the start, even if the next year is bare (Văcărești 2023)."""
    rows = farm(every("2022-01-01", "2023-04-30"))
    rows += [s2(d, 0.3, 0.5) for d in every("2023-05-05", "2023-05-25")]         # short dip
    rows += farm(every("2023-06-04", "2023-12-31"))                              # green all summer
    rows += [s2(d, 0.2, 0.6) for d in every("2024-03-01", "2025-09-30")]         # real works from March 2024
    res = stage.decide(frame(rows), P)
    assert res["clearing_date"]["to"][:7] == "2024-03"


def test_panel_spike_one_summer_only_is_not_modules():
    """Panel read in one leaf-on season and gone the next is not modules (Ișalnița Aug 2022, dark ground)."""
    rows = farm(every("2022-01-01", "2024-09-30"))
    rows = [s2(r["date"], 0.3, 0.2, 0.5) if "2022-08-01" <= r["date"] <= "2022-08-31" else r for r in rows]
    assert stage.decide(frame(rows), P)["modules_date"] is None


def zoned(r, veg, bare, panel=0.0):
    return {**r, "zone_frac_vegetation": veg, "zone_frac_bare": bare, "zone_frac_panel": panel,
            "zone_frac_other": max(0.0, 1 - veg - bare - panel)}


def test_partial_clearing_found_inside_the_change_zone():
    """Half the outline cleared, the rest forest: the outline mean barely moves, the change zone drops (Tismana 1)."""
    rows = [zoned(s2(d, 0.6, 0.3), 0.8, 0.1) for d in every("2022-01-01", "2024-03-31")]
    rows += [zoned(s2(d, 0.45, 0.45), 0.1, 0.8) for d in every("2024-04-05", "2025-09-30")]
    res = stage.decide(frame(rows), P)
    assert res["clearing_date"]["to"][:7] == "2024-04" and res["current_stage"] == BUILDING
    plain = stage.decide(frame([{k: v for k, v in r.items() if not k.startswith("zone_")} for r in rows]), P)
    assert plain["clearing_date"] is None                      # same series without a zone: diluted, not found


def test_decisive_s1_does_not_confirm_a_pending_clearing():
    """Single-pass S1 vs a 90-day baseline is 'decisive' near 64-100% of S2 obs (2026-12-09): no early confirm."""
    rows = farm(every("2023-01-01", "2024-08-31")) + [s2(d, 0.3, 0.5) for d in every("2024-09-05", "2024-12-31")]
    loud = [s1(d, 2.5) for d in every("2024-09-01", "2024-12-31", 12)]
    res = stage.decide(frame(rows + loud), P)
    assert res["clearing_date"] is None and res["current_stage"] == UNSURE


def test_noisy_stable_panels_reach_construit():
    """Per-scene panel noise of +-0.1 around a flat level is a plateau; a last-two-scenes test misses it (Titu 2026)."""
    rows = farm(every("2023-01-01", "2023-12-31"))
    rows += [s2(d, 0.3, 0.5) for d in every("2024-01-05", "2024-03-31")]
    noise = [0.30, 0.22, 0.36, 0.26, 0.34]
    rows += [s2(d, 0.3, 0.3, noise[i % 5]) for i, d in enumerate(every("2024-04-05", "2025-10-10", 3))]  # Titu cadence
    rows += [s2("2025-10-15", 0.3, 0.3, 0.45)]                                      # autumn high at the very end
    res = stage.decide(frame(rows), P)
    assert res["modules_date"] is not None and res["current_stage"] == BUILT


def test_clearing_long_before_modules_is_not_the_start():
    """Fallow farmland years before the works looks cleared and lasts; panels 2 years later date the start
    (Titu: bare 2023-24, works 2025-05, panels 2025-08)."""
    rows = farm(every("2022-01-01", "2023-05-31"))
    rows += [s2(d, 0.3, 0.5) for d in every("2023-06-05", "2025-07-31")]            # fallow, then works
    rows += [s2(d, 0.3, 0.3, 0.30) for d in every("2025-08-05", "2026-10-31")]      # panels
    res = stage.decide(frame(rows), P)
    assert res["clearing_date"] is None and res["modules_date"]["to"][:7] == "2025-08"
    st = stages(res)
    to = res["modules_date"]["to"]
    assert st[st.index < to].iloc[-1] == NOT and st[to] == BUILDING


def test_params_block():
    p = params.load()["stage"]
    assert {"veg_drop", "bare_min", "panel_min", "built_frac", "confirm_n", "window_days", "min_obs_window",
            "plateau_growth", "peak_months", "max_lead_days"} <= set(p)
    assert stage.STAGES == (NOT, BUILDING, BUILT, UNSURE)


def test_panel_source_p16_reads_frac_p16_and_needs_it():
    """stage.panel_source: p16 dates modules from the P16 detector's share; the 4-class frac_panel is ignored."""
    rows = farm(every("2023-01-01", "2023-12-31")) + [s2(d, 0.3, 0.5) for d in every("2024-01-05", "2024-03-31")]
    rows += [s2(d, 0.3, 0.3, 0.0) for d in every("2024-04-05", "2025-10-10")]  # 4-class sees no panels
    df = frame(rows)
    df["frac_p16"] = df["frac_panel"]
    df.loc[df["date"] >= "2024-05-01", "frac_p16"] = 0.4                        # P16 sees them from May 2024
    p16 = {**P, "stage": {**P["stage"], "panel_source": "p16"}}
    assert stage.decide(df, P)["modules_date"] is None
    assert stage.decide(df, p16)["modules_date"]["to"] == "2024-05-15"
    try:
        stage.decide(frame(rows), p16)
        assert False, "no frac_p16 must raise"
    except ValueError:
        pass


def test_regional_drought_flags_ring_greenness_loss():
    o = pd.DataFrame({"date": pd.to_datetime(["2023-07-01", "2024-07-01", "2025-07-01"]), "ring_ndvi": [0.6, 0.3, 0.55]})
    p = {"stage": {"ring_drop": 0.25}}
    assert stage.regional_drought(o, p).tolist() == [False, True, False]  # first year: no baseline
    assert not stage.regional_drought(o.drop(columns="ring_ndvi"), p).any()
