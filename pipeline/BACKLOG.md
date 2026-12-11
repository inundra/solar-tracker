# Pipeline backlog

Status: `todo` / `doing` / `done` / `blocked(<reason>)`. Do items in order unless told otherwise; each one ends with the Definition of done in `CLAUDE.md`.

## Week 2 (14–20 Nov): data path and filtering

| ID | Status | Task | Done when |
|---|---|---|---|
| P0 | done | Scaffold: `src/` package, `tests/`, `pytest.ini` (marker `ee`), `pipeline/.gitignore` with `data/` and `outputs/`, `tests/test_no_leakage.py` (fails if any file under `src/`, `labels/`, `config/` mentions `validare`), `src/log.py` (one `setup_logging(site)` helper: console INFO + `data/logs/` DEBUG file) | `pytest -q` green with the leakage test; a dry run writes a log file (done: scaffold, leakage test, `src/log.py`, `run --dry` writes log) |
| P1 | done | `ee_client.py` + `sites.py`; `config/sites.yaml` from the example (geometry drawn by human) | `python -m src.run --site tismana_1 --dry` prints AOI area in ha; clear error when `EE_PROJECT` missing (done: `--dry` logs AOI ha for all 6 sites; unknown id rejected) |
| P2 | done | `s2.py`: S2 SR harmonized + Cloud Score+ (`cs_cdf ≥ 0.60`), per-scene `clear_frac`, indices (NDVI, NDBI, BSI) | For one park and 3 months: table of scenes with clear_frac; spot-check 2 scenes visually in a notebook (done: Tismana 1 Aug–Oct 2026, 55 scenes / 40 obs; notebook `p2_s2_spotcheck.ipynb`) |
| P3 | done | `s1.py`: GRD IW VV/VH, single relative orbit, focal-median speckle filter, log-ratio vs baseline window | Same park: VV/VH series per date, orbit recorded (done: Tismana 1 May–Oct 2026, orbit 7, 34 dates) |
| P4 | done | `extract.py`: one server-side FeatureCollection → `data/timeseries/<site>.csv`; cached, `--refresh` to redo | All 6 parks extracted 2022-01-01 → today; one `getInfo`/export per site; small fixture CSV saved under `tests/fixtures/` (done: 6 sites 2022-01-01 → 2026-11-13, one getInfo each, fixture 14 KB; orbit fixed per site) |

## Week 3 (21–27 Nov): stage, dates, MWp

| ID | Status | Task | Done when |
|---|---|---|---|
| P5 | done | `labels/`: panel / bare / vegetation / other points per park (**human-drawn**; agent prepares the notebook to draw them) | ≥ 50 points per class per park (panel only in `labels.panel_sites`, decided 2026-12-01), source image date recorded (tooling done 2026-12-01: `p5_draw_labels.ipynb` + `src/labels.py`; EE tile display checked on Titu; 2026-12-02: Titu 572 pts and Văcărești 444 pts done, 2 scenes each; 2026-12-06: Tismana 1 195 pts done, 2 scenes; 2026-12-08: Ișalnița 433 pts done, 2 scenes; Tismana 2 315 pts and Rovinari 439 pts, 2 scenes each, no `other` (none in either outline): all 6 parks drawn, `other` target open for the two Gorj dumps) |
| P6 | done | `classify.py`: RF, fixed seed, leave-one-park-out training; class fractions per scene added to the CSV | Per held-out park: confusion matrix printed; fractions in CSV (code done 2026-12-01: `python -m src.classify`, `frac_*` columns, yearly fetch; waits on P5 labels for the real run; 2026-12-09: real run on all 6 labelled parks, held-out accuracy 0.66–1.00, see LOG P5) |
| P7 | done | `stage.py` (pure) | Unit tests on fixture series: clean build, cloudy gap → `nesigur`, never-started, flicker not confirmed (done 2026-12-01: 9 tests; relative veg drop, same-month baseline, stable-plateau `construit`) |
| P8 | done | `mwp.py` (pure) + density factor calibration leave-one-park-out | Unit tests; calibration table per held-out park (code + 5 tests + run log done 2026-12-01; 2026-12-08: area from per-pixel annual panel mask `src/panelmask.py`, first table on Titu + Văcărești misses ±8%; 2026-12-08: 3 CALIB parks added, 4-park calibration, interval only; done: interval reporting per P13, frozen at 8d89bfc) |
| P9 | done | `evidence.py` + `run.py` writes `outputs/<site>.json` per `CONTRACT.md`; JSON-schema check in tests | Tismana 1 output validates; every stage change has ≥ 1 evidence row (done: `CONTRACT.schema.json`, validated before write; Tismana 1 all `nesigur` until labels exist) |
| P10 | done | Time-lapse GIF per park (monthly clear composites) | 6 GIFs in `data/timelapse/`, paths in output (done: `src/timelapse.py`, 59 monthly frames per park, no date labels yet) |
| — | | **Intermediate presentation** (date TBC): demo P9 output for one TRACK + one CHECK park | |

## Week 4 (28 Nov–4 Dec): validation

| ID | Status | Task | Done when |
|---|---|---|---|
| P11 | doing | `/check-run` on all 6 parks; hand results to validation team (they own `validare/rezultate/`) | Metric table: stage accuracy, date error (days), MWp error % vs ±8%, panel IoU (2026-12-01: checker `python -m checks.check_run [--run]` built and run as a baseline; real metrics wait on labels (P5) and the validation team's `parcuri.csv` / `stadii_lunare.csv`) |
| P12 | done | Fix the worst failure mode found in P11 (one change, re-run, decision note if params change) | Before/after table (done 2026-12-08: panel area from leaf-on scenes only, `mwp.area_months`; MWp error Titu −88% → −67%, Văcărești +736% → +199%; table in LOG; decision note pending) |
| P13 | done | If MWp misses ±8%: switch reporting to interval only (README plan B), draft note for `docs/decizii/` | Decision note PR opened (done 2026-12-08: quantile density interval, Titu out of calibration, 3 CALIB parks; note `docs/decizii/2026-12-08_mwp-interval.md`, PR pending) |

## Week 5 (5–11 Dec): freeze

| ID | Status | Task | Done when |
|---|---|---|---|
| P14 | done | Freeze params; run all sites; export final outputs for backend import | Outputs carry the commit hash in `provenance` (2026-12-10: 7 outputs at d9c27a1, params cdfc31612a75; 2026-12-11 re-frozen at 35c8071 after the change-zone fix; see LOG) |
| P15 | done | Update `pipeline/README.md` (English, short): add what each output field means; setup and run steps already there (2026-12-10: Giurgiu, P16 mask steps 4a–4c, P16 panel area) | Teammate can run one site from scratch following it |

## Next after P12 (from the 2026-12-09 handover in LOG.md; in-sample unless noted)

| ID | Status | Task | Done when |
|---|---|---|---|
| P12b | done | Re-extract the 5 parks still on the old zone reduce (all but Titu) | Same check-run numbers source for all 6 (2026-12-09: all 6 + CALIB masks; mean stage 81%, see LOG) |
| P12c | dropped(any zone rule is fitted to the 6 scored parks; human chose P17 instead, 2026-12-09) | Zone clean-up: drop small patches (`connectedPixelCount`), keep the latest contiguous change | Rovinari back near +32 d without losing Tismana 1/2 |
| P12d | done | Modules on panel area (ha) or a jump over the pre-works level, not `frac_panel` ≥ 0.20; plateau over more scenes | Titu gets a modules date and MWp (2026-12-09: `panel_min` 0.20 → 0.10, in-sample; Titu modules +5 d, MWp [20.5, 27.8]) |
| P12e | blocked(classifier: Ișalnița reads no panel in summer 2026, same Oct spike in 2025 before works; Titu undercount in a full summer window; see LOG 2026-12-09; 2026-12-10 step 11: works only with P16 modules dates, rejected with them (Tismana 2 false 2022 modules)) | Panel mask window from the modules date / last K clear scenes | Ișalnița MWp error well under −95% |
| P12f | todo | S1 vs same months of earlier years, sustained over passes; use for farmland works and `nesigur` | Fires on far fewer than 64–100% of obs |
| P12g | done | Titu stage: clearing tied to modules (`max_lead_days`), plateau over windows, construit confirmed | Titu stage acc well over 26% (2026-12-09: 91%, mean 89%, in-sample) |
| P16 | done | Binary panel detector trained on 25–40 OSM solar parks in Romania (none from `sites.yaml` / `validare/`) | Held-out panel accuracy per park beats the 2-park RF (2026-12-09 step 1: 36 OSM parks sampled, `src.osmpanels`; better on Ișalnița, not on Titu / Văcărești; step 2: MWp mean |err| 57% → 31% with the P16 mask, in-sample, switch waits on the human; step 7: leak-free chain unchanged (Titu −55%, Ișalnița −66%), 21-park OSM test median |err| 69% → 27%, inside 9/21 both; step 8: MWp area switched to P16, `mwp.area_mask`, 2026-12-10; see LOG) |
| P17 | done | GR-003 Giurgiu Simtel as out-of-sample CHECK park, outline drawn by us; score once after freeze | One clean, not in-sample, stage + MWp score (2026-12-09: stage 65%, MWp [47.4, 96.5] vs 52, inside; see LOG) |
| P18 | done(2026-12-11: 5 fresh + 3 held-out parks scored, `zone_min_ha` adopted; overnight ON1–ON6 after it; see LOG) | 3–5 fresh out-of-sample parks (public MWp + construction / commissioning month, outline drawn from S2, not in training or `validare/`), cropland ones too; rule fixed before scoring; then test a guarded P16 modules rule (clearing before modules) and a drought guard for clearings | Each park scored once after the rule is committed (plan agreed 2026-12-10/11, kept for after the hand-in) |

## Next after hand-in (from `finaltry.md` review, claims spot-checked 2026-12-11; all 15 parks are in-sample, so every gain here is in-sample unless new parks are added)

Order: P19, then P20, then P21. Each on its own branch `pipeline/<id>-...`; write the adopt rule in LOG.md **before** scoring (as ON1–ON6); score with all 15 parks + `/check-run` against the baseline below; one park per EE command.

Baseline (`main` `c269eef`, outputs `7401eb8`, `data/check_runs/2026-12-11_7401eb8.md`): stage 80%, |clearing| 189 d, |modules| 105 d, current stage 14/15 (Lazuri), MWp |mid err| 24.3%, inside 5/11.

| ID | Status | Task | Done when |
|---|---|---|---|
| P19 | rejected | (2026-12-11: stage acc 80 → 77%, Ișalnița / Titu lose their clearing; see LOG) Clearing confirmed by S1 same-month YoY `vh_db − vv_db` (supersedes P12f). Checked in caches: Jun–Aug median flat through the 2024 drought, drops only with real works (Tismana 1 −6.16 / −6.16 / −6.82 dB for 2023 / 2024 / 2026; Tismana 2 −6.23 / −6.26 / −6.89; Rovinari −6.14 / −6.20 / −6.87). Use as a **gate** on optical clearings only, not a trigger: noisy on cropland (Văcărești moves without works). Threshold from the idea (e.g. ≥ 0.4 dB below the earlier-years same-month median, sustained over passes), in params | Rule written before scoring; mean \|clearing err\| falls (Tismana 1 −430 d, Rovinari −228 d) with stage acc not falling and current stage ≥ 14/15 |
| P20 | rejected | (2026-12-11: per-window P16 masks date Lazuri's modules, but its area still grows 35 → 43 ha, so no construit; see LOG) Modules date and `construit` from the P16 panel area instead of the 4-class `frac_panel`. Checked: the 4-class RF sees no panels at Lazuri in leaf-on 2026 (monthly medians 0.00–0.08, whole AOI and zone alike; only Nov–Dec winter misreads high), while the P16 mask finds 42.9 ha: this is why Lazuri is the 14/15 miss (`finaltry.md` blames the zone; it is the classifier). Same symptom likely behind Titu +250 d, Ișalnița +150 d. P16 per-scene stage was rejected before (step 10: false 2022 modules at Tismana 2 from haze spikes), so use monthly leaf-on composites + `connectedPixelCount` floor + a jump over the pre-works level | Lazuri current stage right (15/15); \|modules err\| falls; no false modules date on TRACK parks |
| P21 | done | (2026-12-11: density from mask size adopted in-sample, then reverted in P24: 2/21 OSM test parks inside vs 11/21; in-mask NDBI / NDVI / P16 share do not track density; see LOG P21a/b) MWp density proxy, offline first: does mean NDBI / (1 − NDVI) / P16 probability inside the panel mask track MWp/ha across the 11 parks with public MWp (densities 0.76–1.62)? Only build a 2-parameter density if the LOO correlation is clear | Correlation table in LOG; adopt only if LOO mean \|MWp err\| falls below 24.3% |
| P22 | todo | Ask the validation team (outside `pipeline/`, propose only): Teiuș GT 60.2 looks like approved MW (AC); press says 69 MWp DC. If DC is right, Teiuș MWp is −11%, not +2% | Answer recorded in LOG |
| P23 | partial | (2026-12-11: 2 valid fresh parks of 5 (Răscăeți +2.6%, Mihăilești −1.4% with quantile; Ariceștii polygon is a pre-2022 park, row void); see LOG) Fresh untouched parks for an honest score (no unused `validare/` park left): needs public MWp + month, new outlines, locked away until the next freeze | ≥ 5 parks, scored once |
| P25 | rejected | (2026-12-11: modules/construit from monthly P16 composites: current stage 14 → 11/15, modules 105 → 154 d; code archived on branch `pipeline/p25-monthly-p16-stage`, not merged; see LOG) | – |
| P26 | parked | Grassland drought reference for clearings: ESA WorldCover class 30 in a 1–5 km ring. Tismana 1 sanity test failed the absolute 25% rule (2024 ring −18%), but the signal tracked (2024 ring −18% vs park −12%; 2026 works: ring flat vs park −20%). Later, on fresh parks only: relative rule, ignore a clearing hit when the ring's drop vs earlier years ≥ the AOI's (no new threshold). | Scored on ≥ 5 fresh parks, mean |clearing err| falls, stage acc does not |
| P27 | rejected | (2026-12-11: step 1 purity filter / hand weight rejected offline; step 2 matched multi-year samples + red-edge / texture failed on Lazuri, 5.2 ha false panels Jul 2023; branch only) Retrain the P16 detector: step 1 offline OOF purity filter + hand weight; step 2 multi-year / multi-season sampling + red-edge / texture features (design proposed before any EE run; Apr–Oct × both orbits already rejected 2026-12-10). | Tismana 1 / Rovinari / Cornățelu false panels and the autumn drops gone in the monthly series without losing Lazuri; then a stage re-score |

Not now (multi-day): U-Net / EO-foundation segmentation, causal Viterbi stage decoder, OSM sample purity / multi-season resampling (`finaltry.md` §2, §6). Known limit: ON6 keeps the larger tile's area; a park only partly on one tile would need a per-pixel OR (none today).

## Later (not before 11 Dec)

VHR imagery for MWp and pile stage, BESS container counting, national-scale run over all ATR sites, Build-out Feed.

**v2 detector (after P19–P27, 2026-12-11):** 10 m per-pixel RF + rule tweaks have hit their ceiling (P25: summer-2026-only P16 samples give false panels in other years; P27: matched multi-year samples add false panels on bare / dry ground). Next real step: 2D spatial segmentation (e.g. a U-Net on S2 patches) or EO foundation embeddings (AlphaEarth, Clay, Prithvi) with a small head, trained leave-one-park-out and scored once on untouched fresh parks.
