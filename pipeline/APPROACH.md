# Pipeline approach (living document)

**Last updated:** 2026-12-10 · **by:** P14 freeze · **backlog at:** P14 done (frozen at `d9c27a1`); P16 done (MWp area switched, `mwp.area_mask: p16`); P5 all 6 labelled; P8 calibrated (in-sample); P12 stages: lasting events + change zone, 36% → 73%; P12d panel_min 0.10, P12g; P12b consistent caches: stage 81% (in-sample); P12e blocked (classifier); next: panel mask window (P12e), zone clean-up, OSM-trained panel detector (BACKLOG "Next after P12")

> This file describes the approach **as it is right now**. Rewrite sections when the approach changes. Don't append history here; history goes in `LOG.md`.
> Update it at the end of every task that changes *what* the pipeline does or *why*. Keep it readable in 5 minutes by a teammate who missed a week.

## 1. Goal in one paragraph

For each solar / BESS project, use Sentinel-2 (optical) and Sentinel-1 (radar) to report the construction stage over time (`neînceput`, `în construcție`, `construit`, `nesigur`), the clearing and modules dates, MWp / MWac intervals, and an evidence log citing every image used. Output per `CONTRACT.md`, deadline 11 Dec 2026.

## 2. Current approach, step by step

| # | Step | How (current) | Why this way | Status |
|---|---|---|---|---|
| 1 | Sites | Hand-drawn AOIs in `config/sites.yaml` (fence + ~200 m) | Backend site geometry not ready yet; GT polygons in `validare/` are off-limits | working (P1: loaded by `src/sites.py`, area checked in EE) |
| 2 | Optical data | S2 SR harmonized, Cloud Score+ `cs_cdf ≥ 0.60`, scene kept if ≥ 80% of AOI clear | Cloud Score+ is the README's chosen mask; partial-cloud scenes give false fractions | working (P2: `src/s2.py`; no-data counts as not clear) |
| 3 | Radar data | S1 GRD IW VV/VH, one relative orbit per site **fixed in `sites.yaml` (`s1_orbit`)**, log-ratio vs 90-day baseline; a pass counts only if it covers ≥ 95% of the AOI (`s1.min_cover_frac`) | Fills cloudy weeks; mixing orbits creates fake change; orbit picked once by most distinct dates 2022→2026 so a different date range can't switch it; partial passes see a different area | working (P3/P4) |
| 4 | Extraction | One server-side FeatureCollection (S2 scenes + S1 dates) per site, one `getInfo` → `data/timeseries/<site>.csv` + `.meta.json` (provenance); cached, `--refresh` to redo | Cheap on quota; decision logic becomes testable offline | working (P4: all 6 sites, 2022-01-01 → 2026-11-13) |
| 5 | Classification | RF (panel / bare / vegetation / other), leave-one-park-out. Training points hand-clicked in `notebooks/p5_draw_labels.ipynb` → `labels/<site>.geojson`, each with `class`, `image_id` (S2 `system:index`) and `image_date`, so P6 samples each point on the exact scene it was read from; target ≥ 50 per class per park inside the AOI, `panel` only in built parks (`labels.panel_sites`: Titu, Văcărești, Ișalnița) EE `smileRandomForest` (`classifier.trees`, `seed`) on `classifier.bands` + NDVI/NDBI/BSI; each point sampled on its own scene, Cloud Score+ masked, and only if inside its own park's AOI. A park's model is always trained on the **other** labelled parks (evaluation and its own fractions alike). Per S2 scene: `frac_<class>` = share of the clear AOI pixels → `data/timeseries/<site>.csv`; extraction fetches one `getInfo` per calendar year | Simple, explainable, works with few labels; only 3 parks have panels, so panel can't be required elsewhere; per-scene classification of 2022→today in one request exceeds the EE memory limit | in progress (P5 tooling + P6 code done, labels pending) |
| 6 | Stage + dates | `src/stage.py` (pure), clear S2 obs with `frac_*` only. Clearing: vegetation ≤ (1 − `veg_drop`) × median of the **same month in earlier years** (relative drop) and bare ≥ `bare_min`; modules: panel ≥ `panel_min` (0.10, was 0.20 until P12d: Titu missed, in-sample); each confirmed by `confirm_n` consecutive hits, dated `[last obs before, confirming obs]` with image ids. `construit` only after modules: `confirm_n` leaf-on obs ≥ `built_frac` × plateau, plateau = median of last `window_days` grown ≤ `plateau_growth` (0.15) over the window before. A clearing after modules or > `max_lead_days` (548) before it is ignored (fallow farmland, Titu; P12g in-sample). `nesigur` when < `min_obs_window` obs in `window_days` and no S1 \|log-ratio\| ≥ `decisive_db`. Stages are monotonic. Where a park has a change zone (`src/changezone.py`: pixels vegetated in every earlier summer, lastingly not after), stage logic uses the class fractions inside it (`zone_frac_*`), else the whole outline. Clearing and modules must **last**: every May–Aug from the event through the next full one stays cleared / panel, else rejected; unseen yet → `nesigur` (P12, 2026-12-09); modules from leaf-on scenes only | Fractions cover fence + ~200 m farmland (park ≈ 38% of Titu's AOI), so absolute drops can't reach the thresholds; same-month baseline removes the crop season; a TRACK park still filling up must not read as built | working (P7, fixtures); real run waits on labels |
| 7 | MWp | `src/mwp.py` (pure): panel area = per-pixel annual panel mask (`src/panelmask.py`), **classifier = P16 binary panel detector** (`mwp.area_mask: p16`, since 2026-12-10; was the 4-class RF): EE RF on samples from 34 OSM solar parks in Romania + every hand-labelled park except the scored one, with band ratios (`osm_panels.ratios`); masks in `data/p16/panelmask/` via `python -m src.osmpanels mask --site <id> [--without <scored>]`, and a scored labelled park's calibration masks come from `without_<scored>/` (`panelmask.for_mwp`), so the density never saw its labels. Pixel is panel if classed panel in ≥ `panel_mask.min_share` of its clear leaf-on scenes, one per date, over the last `months_back` months, with ≥ `min_obs` of them; summed on the scene UTM grid) × pixel area; replaced the P12 leaf-on median of `frac_panel` (season and dark ground flipped it); density = `reported_mwp` / panel area of the **other** parks with a public MWp and `calibration` not false (`sites.yaml`; today Văcărești + CALIB-only Rătești, Studina, Ciorani; Titu excluded); interval = quantiles `density_quantiles` (25–75%) of their densities, each end widened by `target_rel_error` (min–max replaced 2026-12-08: one outlier set it); **reported as an interval only (P13)**; MWac = MWp / `dc_ac_ratio` range. `python -m src.mwp` prints the calibration table | 10 m pixels include row gaps, so a calibrated factor beats nameplate W/m²; ±8% widening keeps a one-park calibration from pretending precision | working, interval only (2026-12-08, after review fixes: 4 calibration parks each from the other 3: 3 of 4 inside, mid errors −1% to −22%, densities 1.16–1.58 MWp/ha; **in-sample**: rule chosen on these parks, frozen, to be scored on new parks) |
| 9 | Time-lapse | `python -m src.timelapse --site <id> \| --all`: one frame per month = median true colour of that month's clear S2 obs (the same scenes the stage logic uses), AOI outline in yellow, one `getVideoThumbURL` per park → `data/timelapse/<id>.gif`; `src.run` puts the path in the output when the file exists (so output depends on having run it). Frames have no date label (shortcut) | Visual check for humans and the demo; reusing the obs scenes means the GIF shows what the numbers saw | working (P10, all 6 parks) |
| 8 | Evidence + output | `src/evidence.py` (pure): `stage_series` = one entry per stage change; each cites every scene on its date plus, for a known stage, the clear S2 obs behind it; clearing / modules cite their confirming images. `python -m src.run --site <id>` → `outputs/<id>.json`, validated against `CONTRACT.schema.json` before writing; `provenance` names the classifier and density training parks behind `held_out` | Core product promise: "dated evidence report"; one entry per change is lossless (step function) and keeps the file small; a schema catches contract drift before backend does | working (P9); real stages wait on labels |

Status values: `planned` / `in progress` / `working` / `replaced` (say by what; reason in LOG).

## 3. Current results

**2026-12-10 P14 freeze (final, `d9c27a1`, params `cdfc31612a75`; check-run `data/check_runs/2026-12-10_d9c27a1.md`):** stage acc 79%, |clearing err| 123 d, |modules err| 189 d, |MWp mid err| 40% (none of 4 inside); same numbers as the P16 switch below. P16 stage dates and the modules-date mask window were tested and rejected the same day (LOG steps 10–11).

**2026-12-10 P16 MWp switch (check-run `data/check_runs/2026-12-10_850ce04-dirty.md`):** MWp mean |mid err| 60% → 40% on the 4 scored parks (Ișalnița −95% → −66%, Văcărești +69% → +22%, Titu −40% → −55%, Giurgiu +38% → −18%); inside interval 1/4 → 0/4 (P16 intervals are narrower; Giurgiu [35.1, 50.6] vs 52 just misses). Switch chosen on the 21-park OSM test (median 69% → 27%), not on these parks; Giurgiu's second score, not tuned on. Stages unchanged (79% mean).

**2026-12-09 P17 out-of-sample (the honest figure):** Giurgiu (Simtel, 52 MWp), added after the freeze at `8d89bfc` and scored once: stage acc 65%, clearing −205 d, modules +95 d, MWp [47.4, 96.5] contains 52 (midpoint +38%). The 6 tuned parks are in-sample (81%). Before:

**2026-12-09 P12b, all caches rebuilt with the 6-park classifier (current, in-sample):** stage acc mean 81% (Tismana 1 59% `nesigur`, Tismana 2 97%, Rovinari 84%, Ișalnița 85%, Văcărești 71%, Titu 91%); |clearing err| 107 d; |modules err| 220 d (Titu +232, Văcărești +278); MWp Titu −40%, Văcărești +69%, Ișalnița −95%. Numbers below were on stale caches. Before:

**2026-12-09 P12g Titu stage (in-sample):** stage acc mean 89% (Tismana 1 100%, Tismana 2 97%, Rovinari 84%, Ișalnița 97%, Văcărești 63%, Titu 91%); |clearing err| 101 d, |modules err| 73 d; MWp unchanged (Titu −55%, Ișalnița −95%: classifier, P12e blocked). Before:

**2026-12-09 P12d `panel_min` 0.10 (in-sample):** stage acc unchanged (mean 73%, Titu 26%); |modules err| 135 → 73 d (Titu +5 d, Ișalnița 105 d, Văcărești 108 d); Titu MWp [20.5, 27.8] vs 54.28 (−55%); |MWp rel err| 56%. Before:

**2026-12-09 after the change zone (P12 phase B, in-sample, branch `pipeline/change-zone`):** stage accuracy mean 73% (Tismana 1 100%, Tismana 2 97%, Rovinari 84%, Ișalnița 71%, Văcărești 60%, Titu 26%); |clearing err| 292 d, |modules err| 135 d; 0/6 `nesigur`; no MWp without a modules date (Titu now null). The zone helps where the works replace stable vegetation (dumps), not on farmland (fallow changes earlier). Before: **2026-12-09 after stage persistence (P12, in-sample):** stage accuracy mean 61% (Rovinari 94%, Ișalnița 68%, Văcărești 60%, Tismana 1/2 59%, Titu 26%); |clearing err| 361 d, |modules err| 214 d; 2/6 end `nesigur`. Before: 2026-12-09 check-run (commit cb89668, 5 labelled parks, `data/check_runs/2026-12-09_cb89668-dirty.md`):** stage accuracy 26–50% (mean 36%); clearing detected ~2 years early at all 6 parks (crop rotation against a one-year same-month baseline), modules early where found (winter panel misreads); MWp Văcărești +17% (in interval), Titu −55%, Ișalnița −95% (mask undercount); 0/6 `nesigur`. Stages are the weak part now.

After each `/check-run`, replace this with the latest summary (mean stage accuracy, date error, MWp rel. error vs ±8%, # `nesigur`) and the date / commit it came from.

## 4. Known limitations and risks

- Labels are hand-drawn by the pipeline team; quality and quantity are still unknown.
- 6 parks is a small sample: metrics will be noisy.
- Thin haze can pass Cloud Score+ at `cs_cdf ≥ 0.60`: Tismana 1 on 2026-10-09 and 2026-10-17 counted as clear (1.000, 0.916) with NDVI 0.24 / 0.21 vs ~0.37 around them. AOI buffers also hold farmland with seasonal NDVI swings. `confirm_n` should absorb single dips; tightening `clear_threshold` is a human decision.
- Single S1 dates can jump > `decisive_db` (1.5 dB) and fall back next pass (Tismana 1: +2.3 dB 2026-05-12, +2.5 dB 2026-10-22, likely wet soil). S1 change needs confirming over consecutive passes before it counts as decisive (P7).
- Where a pass splits the AOI across two S1 slices, overlap pixels count twice (Tismana 2: 15 dates, Rovinari: 6); small bias, marked `shortcut:` in `s1.py`.
- MWp at 10 m may not reach ±8% → plan B: report the interval only.

## 5. Open questions (owner)

- Which CHECK park is in Giurgiu? (team lead)
- Who draws training labels, and when? Tooling is ready (`p5_draw_labels.ipynb`, progress: `python -m src.labels`); the people and the date are still open. (pipeline team)
- `CONTRACT.md` sign-off (backend + validation)
- Which public sources count for developer-reported MWp? (validation)

## 6. Rejected alternatives (and why)

- **openEO / CDSE as the main platform**: no Cloud Score+; would need another cloud mask. Kept as a fallback only.
- **Decision logic inside Earth Engine**: hard to unit-test and expensive to iterate on.
