# Project & Pipeline Analysis — Opinion and Improvement Plan

**Date:** 2026-12-09  
**Analyzed state:** `main` at `97e8a6c` (+ uncommitted `changezone.py` / `stage.py` WIP in working tree) and unmerged branches (`origin/decizii/parc-test-si-gata`, `origin/decizii/mwp-interval`, `origin/pipeline/labels-rovinari`).

---

## 1. Executive Summary

- **The product & backend are surprisingly strong for a 5-week build.** There is a sharp regulatory hook (ANRE Order 15/2026’s May 2027 paper-test cliff in [`../business/ordin-anre-15-2026.md`](../business/ordin-anre-15-2026.md)), a clean **detect-first** PostGIS backend ([`../backend/src/incarca_tot.py`](../backend/src/incarca_tot.py), [`../backend/src/importa_iesiri_pipeline.py`](../backend/src/importa_iesiri_pipeline.py)), real parsed ATR data (1,432 ATRs / ~81 GW), a self-contained Docker Compose demo, and disciplined pipeline engineering (83 passing offline tests, [`tests/test_no_leakage.py`](tests/test_no_leakage.py), [`CONTRACT.schema.json`](CONTRACT.schema.json), and honest logging in [`LOG.md`](LOG.md)).
- **The satellite pipeline is the weakest link — and is now hitting diminishing returns from patching its core design.** Stage accuracy rose `36% → 61% → 73%`, **but**:
  1. The latest `61% → 73%` jump in `data/check_runs/2026-12-09_97e8a6c-dirty.md` comes from an **uncommitted WIP directly on `main`** whose S1 early-confirm rule is effectively a no-op `True` (82–100% false-positive rate) and whose `changezone.py` mixes 2023–2026 noise into one polygon (actually degrading Rovinari from `94% / +32 d` to `84% / -246 d`).
  2. **Titu** — the exact park `origin/decizii/parc-test-si-gata` makes the live demo centerpiece — is currently the **worst-performing site** (`26%` stage accuracy, `modules_date = null`, stuck in `în construcție`, MWp `-55%`).
  3. **Ișalnița** gets `panel_area_ha = 3.15 ha` (`-95.5%` MWp error) purely because [`src/panelmask.py`](src/panelmask.py) uses a 12-month trailing majority vote that erases newly built parks.

---

## 2. Branch & Working-Tree Audit

### Unmerged branches (`git branch -a --no-merged main`)

| Branch | Status & Contents | Assessment / Action |
|---|---|---|
| `origin/decizii/parc-test-si-gata` | Switches demo test park from Stâlpu 2 (`BZ-002`) to Titu (`DB-001`), aligns visual `gata` definition (#33) across [`../docs/demo.md`](../docs/demo.md), [`../validare/parcuri.csv`](../validare/parcuri.csv), [`../validare/schema_csv.md`](../validare/schema_csv.md), and [`labels/stage_dates.yaml`](labels/stage_dates.yaml). | **High priority — but mind the demo trap:** `main` still points demo step 4 at `#parc/BZ-002` (not in `sites.yaml`). Merge this **only after fixing Titu’s pipeline output**, or you will live-demo a `26%`-accurate `în construcție` Titu. |
| `origin/decizii/mwp-interval` *(local `decizii/mwp-interval` is 1 commit behind)* | Adds `docs/decizii/2026-12-08_mwp-interval.md` (P8/P13 interval decision + in-sample caveat + notice to backend on `panel_area_ha`). | **Merge immediately** (fast-forward local from `origin/decizii/mwp-interval` first so commit `0dd1576` with corrected review figures is included). |
| `origin/pipeline/labels-rovinari` | Adds `pipeline/labels/rovinari.geojson` (439 pts: `208 bare`, `231 vegetation`, `0 other`). | **Ready to merge** after adding `rovinari` to `labels.no_other_sites` in [`config/params.yaml`](config/params.yaml) (same as `tismana_2`), then re-running `src.classify`. |

### Working tree & local branches

- **Uncommitted WIP sitting directly on `main`**: [`src/changezone.py`](src/changezone.py), [`tests/test_changezone.py`](tests/test_changezone.py), and edits to [`src/stage.py`](src/stage.py), [`src/s2.py`](src/s2.py), [`src/extract.py`](src/extract.py), [`src/evidence.py`](src/evidence.py), and [`notebooks/p5_draw_labels.ipynb`](notebooks/p5_draw_labels.ipynb).
  - A local `pipeline/change-zone` branch already exists at `97e8a6c`, yet the edits were made on `main` (violating [`CLAUDE.md`](CLAUDE.md) rule 8), and `changezone` only completed for 3 of 6 parks (`tismana_1`, `tismana_2`, `rovinari`; the 4th run at `02:40:33` never returned).
  - **Opinion:** Move these WIP changes onto `pipeline/change-zone` and **do not merge them to `main` as-is** (see Root Cause 3 below).
- **6 stale local branches already merged into `main`** (`docs/decizii-pipeline-praguri`, `pipeline/calibration-parks`, `pipeline/p12-leaf-on-panel-area`, `pipeline/panel-mask`, `pipeline/review-fixes`, `pipeline/stage-persistence`): safe to prune.

---

## 3. Project-Wide Findings (Beyond the Pipeline)

1. **`CALIB` vs `validare/` overlap (answering the open question in `decizii/mwp-interval`)**:
   - `Rătești` (`AG-001`) and `Studina` (`OT-001`) in [`config/sites.yaml`](config/sites.yaml) **are both present** in [`../validare/parcuri.csv`](../validare/parcuri.csv) (`AG-001`, line 3; `OT-001`, line 22). `Ciorani` is not.
   - No active metric leakage today because neither has `stadii_lunare.csv` rows or `parc_ids.yaml` links (`rol=lista`), **but** they must be explicitly marked as calibration-used so Validation never scores MWp on them as held-out parks.
2. **Missing Giurgiu `CHECK` park**: [`../README.md`](../README.md) promises `Dâmbovița, Giurgiu` for CHECK, and `validare/` already has `GR-003` (Giurgiu Simtel, 52 MWp, polygon + 36 monthly stages in [`../validare/stadii_lunare.csv`](../validare/stadii_lunare.csv)), yet `sites.yaml` still has both CHECK parks in Dâmbovița (`titu`, `vacaresti`). Adding `GR-003` gives a clean out-of-sample test of frozen MWp & stage rules.
3. **Ground-truth human sign-off gap**: 4 of the 6 tracked parks in [`../validare/stadii_lunare.csv`](../validare/stadii_lunare.csv) (`DJ-001`, `GJ-001`, `GJ-002`, `GJ-003`) are flagged *"etichetat de Claude ... neverificat încă de un om"*. A quick human audit is essential before presenting accuracy numbers at the pitch.
4. **Pipeline garbage MWp hurts backend ATR matching**:
   - `outputs/tismana_1.json` and `outputs/rovinari.json` emit `mwp: [0.055, 0.075]` (and `tismana_2` emits `[0.0, 0.0]`) even though `modules_date` is `null`.
   - In [`../backend/src/leaga_atr.py`](../backend/src/leaga_atr.py), MW carries **55% of the ATR-matching score**. Emitting `0.065 MWp` instead of `null` produces a `0.0` MW score AND overrides `v_detectii`’s null-MWp area fallback (`0.7 MWp/ha`).
5. **Product vs Pipeline “detect-first” gap**: [`../docs/decizii/2026-11-26_detect-first.md`](../docs/decizii/2026-11-26_detect-first.md) positions the pipeline as discovering new sites across counties, whereas `pipeline/` currently only monitors hand-drawn AOIs in `sites.yaml`. Frame this honestly in the pitch: today OSM/TZ-SAM + manual AOIs provide discovery while the pipeline provides automated stage/date/MWp verification; wide-area discovery is the v2 roadmap.
6. **Business deliverables (2 days before deadline)**: `business/interviuri/`, `bmc/`, `pitch/`, and `video/` are still empty `.gitkeep` folders, so [`../business/piata.md`](../business/piata.md) and [`../business/pret.md`](../business/pret.md) remain unvalidated hypotheses. Keep front-of-mind the two commercial licensing cliffs already noted in `pret.md` / `backend/README.md`: **TZ-SAM is `CC BY-NC 4.0`** (non-commercial) and **Google Earth Engine commercial starts at ~$500/mo**.

---

## 4. Deep Pipeline Analysis: 6 Proven Root Causes

Diagnostics over the cached time series (`data/timeseries/*.csv`), outputs, and classifier logs (`data/logs/classify_20261208-231737.log`) reveal **six structural flaws** behind every check-run failure:

### Root Cause 1: Buffer-diluted AOI fractions (`frac_panel >= 0.20`) break Titu and delay Văcărești by 9 months
Every threshold in [`src/stage.py`](src/stage.py) (`veg_drop`, `bare_min`, `panel_min`) operates on **fractions of an arbitrarily drawn AOI** (`fence + ~200 m buffer`).
- **Titu**: The AOI is 156 ha, while the actual panels cover ~30–35 ha (and the classifier catches ~19 ha). In the cached CSV, Titu’s `frac_panel` jumps **20×** from its 2022–2024 baseline (`0.006`) to a rock-solid summer-2026 plateau of **`0.115–0.143`** (May–Oct 2026). The signal is crystal clear — **the only reason Titu has `modules_date = null`, never reaches `construit`, and scores 26% is that `0.143 < panel_min (0.20)`**.
- **Văcărești**: `frac_panel` rises from `0.000` to **`0.062` (~18 ha) in Aug 2025** and **`0.183` (~55 ha) in Oct 2025**, yet `panel_min = 0.20` ignores 55 hectares of mounted panels and delays `modules_date` by **+278 days** until Apr 2026.

### Root Cause 2: One-size-fits-all “deforestation” clearing logic fails fundamentally on cropland
The 6 sites belong to **two physically opposite land-cover transitions**:
- **Type A — Perennial vegetation / mine dumps** (`tismana_1`, `tismana_2`, `rovinari`): Stable summer canopy before works → clearing produces a clean multi-year NDVI drop (`-0.11` to `-0.16` YoY) and S1 VH drop (`-0.6` to `-0.8 dB` YoY as scrub/trees are removed).
- **Type B — Active cropland** (`titu`, `vacaresti`, and most Romanian utility PV): Fields are ploughed/harvested bare every year (during the 2024 summer drought, `frac_bare` hit `0.65` at Titu and `0.92` at Văcărești, with `ndvi_vs_prev = -0.24 / -0.42` — **before works started**). Even worse, **after panels are built, grass grows permanently between rows**, so post-construction summer NDVI (`0.50–0.58`) is **higher** than pre-construction (`0.29–0.40`).
- Meanwhile, **Sentinel-1 year-over-year backscatter (`vh_db_yoy` / `vv_db_yoy`)** on cropland shows a clean structural jump in the cached CSVs:
  - **Văcărești**: `teren_gol` median `vh_db_yoy = -0.44 dB` → **`santier` `+2.81 dB`**, **`panouri` `+2.72 dB`**.
  - **Titu**: `teren_gol` median `vh_db_yoy = -0.61 dB` → **`santier` `+1.43 dB`**, **`panouri` `+1.40 dB`**, **`gata` `+1.24 dB`**.
  - Steel piles, racks, fences, and gravel roads create a sustained **double-bounce / corner-reflector jump** in SAR exactly where optical NDVI fails.

### Root Cause 3: Why the uncommitted `changezone.py` + S1 early-confirm patch is a trap
The jump from `61%` (`2026-12-09_ef64988-dirty.md`) to `73%` (`2026-12-09_97e8a6c-dirty.md`) has **two fatal defects**:
1. **S1 `decisive_db = 1.5` fires almost everywhere, all the time.** Because [`src/s1.py`](src/s1.py) compares each single pass against a **trailing 90-day baseline** (a different season), seasonal moisture/crop swings trigger `|lr| >= 1.5 dB` constantly:
   - Fraction of `±45 d` windows with a “decisive” S1 hit: **Văcărești `100%`**, **Tismana 2 `97%`**, **Tismana 1 `94%`**, **Titu `93%`**, **Rovinari `82%`**, **Ișalnița `66%`** (`41–97%` for trailing 45 d).
   - Thus the uncommitted S1 early-confirm rule in [`src/stage.py`](src/stage.py) effectively turns `ok is None` into `ok = True` automatically — bypassing `lasting()` for late-series runs, and suppressing `nesigur` during cloudy winters.
2. **`changezone.py` has 4 structural bugs**:
   - *Unions all change years (`2023+2024+2025+2026`)*: On `tismana_1`, **86.9 ha of the 171 ha change zone is `year=2023`** (2 years pre-works). On `rovinari`, mixing 56 ha of 2023–2025 noise with 51 ha of 2026 works **degraded Rovinari** from `94% (+32 d)` down to `84% (-246 d)`.
   - *Speckle explosion*: `reduceToVectors` without `connectedPixelCount` or morphological opening outputs **675–849 tiny polygons per park** (line 76 checks total pixel sum `< 6`, not per-polygon area), causing EE `503` retries and slow `reduceRegion` calls.
   - *Fails on cropland*: Requiring a pixel to be vegetated *every* summer before `Y` and *not* vegetated in `Y` and *every* summer after fails on rotated crops and grass-between-panel-rows (`titu`, `vacaresti`).
   - *Retrospective look-ahead*: Uses 2026 imagery to mask 2022–2025, which cannot run causally on active live monitoring.

### Root Cause 4: Starved 2-park pixel RF + incoherent `other` class
From `data/logs/classify_20261208-231737.log`:
- Because only 3 parks have `panel` labels, every LOPO fold trains `panel` on **only 2 parks** (2 summer dates each).
  - Titu & Văcărești panels have green grass between rows (`NDVI ~0.39–0.43`); Ișalnița panels sit over grey ash (`NDVI ~0.14`).
  - Result: on held-out `isalnita`, **71% of vegetation (40/56) is classified as `panel`** (producing `frac_panel = 0.28–0.40` in autumn/winter 2024–2025 before any panels existed); on `vacaresti`, 28% of panels are misread as vegetation; on `titu`, ~40% of panels are missed.
- `other` means **lake water** in `tismana_1`, **roofs/concrete** in `titu`/`vacaresti`/`isalnita`, and **nothing (0 pts)** in `tismana_2`/`rovinari` → **100% (55/55) of Tismana 1’s lake water is classified as `vegetation`**, and 34% of Titu’s bare soil as `other`.
- Missing discriminative features: no Red-Edge (`B5, B6, B7, B8A`), no `NDWI` (water), no PV brightness/blue-red/SWIR ratios, no spatial neighborhood texture, and no S1 backscatter. Also [`src/s2.py`](src/s2.py) classifies even 100% cloudy scenes, burning EE memory.

### Root Cause 5: `panelmask.py` 12-month trailing vote erases newly built parks
- [`src/panelmask.py`](src/panelmask.py) requires a pixel to be classed `panel` in `>= 50%` of clear leaf-on scenes across the **last 12 months**.
- **Ișalnița** installed panels in Jul–Oct 2026 (only ~25% of the trailing 12-month leaf-on scenes) → voted out down to `3.15 ha` (`-95.5%` MWp error). **Studina** (finished Feb 2026) is similarly undercounted (`110 ha` vs `164 ha` published land), inflating its calibrated MWp/ha density (`1.58`).

### Root Cause 6: Scoring, offline execution, and in-sample tuning drift
- [`checks/check_run.py`](checks/check_run.py) maps both `santier` and `panouri` to `în construcție`, so missing or delaying `modules_date` by +150–278 days doesn’t penalize `stage acc` during the `panouri` months.
- [`src/stage.py`](src/stage.py) computes `plateau()` from only the **last 2 leaf-on scenes** (`confirm_n=2`), making `construit` brittle to a single hazy October scene (e.g., Titu’s last 2 leaf-on scenes are `0.006` and `0.259`).
- [`src/run.py`](src/run.py) calls `sites.area_ha(site)` (an EE `getInfo` call) even on cached runs, blocking offline runs.
- **In-sample overfitting risk**: As `LOG.md` candidly flags, P12 stage rules and P13 MWp rules were chosen after viewing errors on these exact 6 parks. Notably, running the untouched Week-1 monthly RF ([`src/baseline.py`](src/baseline.py)) on the cached CSVs yields **73.3% 4-class / 73.9% 3-class LOPO accuracy** (vs 70.8% majority-class floor) — outperforming the committed pixel-fraction pipeline (`61%`) with zero pixel labels. That confirms whole-scene YoY S1+S2 temporal dynamics carry strong signal that the current rule-based stage logic discards.

---

## 5. Opinion: A Better Approach

Stop trying to force one 2-park 4-class per-scene pixel RF + loose-AOI percentage thresholds to simultaneously detect clearing, panels, completion, and MWp across forests, mine dumps, and cropland. Instead, **separate the physics into three AOI-size-invariant components**:

### Core Architectural Redesign

1. **Train a Romania-wide Binary PV Panel Detector (`panel` vs `not-panel`), not a 2-park 4-class RF**
   - **Data**: Sample 25–40 diverse built Romanian solar farms from **OpenStreetMap** (`power=plant`, `plant:source=solar` — **ODbL, commercial-safe**, strictly excluding every park in `validare/` and `sites.yaml`) spanning fixed-tilt + trackers, grass-between-rows + bare-earth, and multiple leaf-on months (Apr–Oct), plus diverse hard negatives (water, roofs, dark ploughed soil, greenhouses, forest, crops).
   - **Features**: Add Red-Edge (`B5, B6, B7, B8A`), `NDWI` (eliminates water confusion), blue/red & SWIR ratios, brightness, **3×3 local spatial stdDev/texture** (panel rows have distinct 10 m texture), and **S1 `VV`, `VH`, `VH/VV`** fused on **30–60 day median composites** (instead of noisy single-scene pixel classification).
   - **Spatial post-processing (inside EE)**: Apply `connectedPixelCount` (drop speckles `< 20–50 px` = `0.2–0.5 ha`) + 1-pixel morphological closing (`focalMax`→`focalMin`) to produce a **clean contiguous panel footprint polygon & area in hectares `panel_ha(t)`** per 30–60 day window.
   - **Why this single change solves 4 problems at once**:
     - `modules_date` triggers on **absolute contiguous panel area** (e.g., `panel_ha >= 2.0 ha` persisting across 2 consecutive windows, or `panel_ha` ≥ 5× site pre-works noise floor) → **100% invariant to AOI buffer size** (immediately fixes **Titu** and **Văcărești**).
     - Current MWp uses the **most recent 60–90 day leaf-on panel mask** (last `K=6–8` clear leaf-on scenes, NOT 12 months back) → immediately fixes **Ișalnița** (`3.15 ha → ~65–75 ha`) and **Studina**.
     - Morphological closing fills inter-row grass gaps → stabilizes `MWp/ha` across tracker vs fixed-tilt parks (fixing Titu’s 60% undercount).
     - Exporting the closed panel polygon unlocks **Panel IoU** in `check_run.py` and gives the backend a real array geometry instead of a loose hand-drawn AOI.

2. **Dual-Mode Clearing Detection (S2 Optical + YoY S1 SAR) + Panel-Footprint Back-Projection**
   - **Fix Sentinel-1 baseline**: Replace trailing 90-day `vv_lr`/`vh_lr` with **multi-year same-season YoY difference** (`vv_db`, `vh_db` minus median of the same calendar month in prior years) smoothed over a **3-pass (~36 day) rolling median**. Require **≥ 2–3 consecutive passes** (or sustained 30–60 d shift) before calling an S1 change decisive — dropping false positives from ~90% to near zero while capturing the `+1.2 to +2.8 dB` structural backscatter jump on cropland parks (`titu`, `vacaresti`).
   - **Spatial localization done right**:
     - *When panels exist (`panel_ha` detected)*: **Project the detected panel footprint polygon backward in time** and compute S2/S1 indices strictly *inside that footprint* to date `clearing_date` (zero buffer farmland dilution, zero `validare/` leakage, works identically on cropland AND dumps).
     - *When no panels exist yet (`tismana_1/2`, `rovinari`)*: Compare each rolling 60-day median composite against the site’s 2022–2023 same-season baseline in EE, threshold pixel-level `ΔNDVI < -0.15 & ΔBSI > +0.08`, apply `connectedPixelCount >= 200` (≥ 2 ha contiguous earthworks patch — no 849 speckles, no unioning old 2023 noise), and track the **contiguous cleared area in hectares `cleared_ha(t)`**.

3. **Replace Greedy `runs()` with a Monotonic State-Sequence Decoder (4-State Viterbi / Step-Function Fit)**
   - Right now, `stage.py` is monotonic and greedy: one early false trigger locks the entire timeline forever.
   - Instead, compute monthly (or bi-weekly) feature vectors `[panel_ha, Δpanel_ha, cleared_ha, Δndvi_yoy, Δvh_yoy, n_s2_clear, n_s1_obs]` and decode the globally optimal **non-decreasing sequence** over `{teren_gol, santier, panouri, gata}` (a ~30-line pure-Python dynamic-programming / Viterbi monotonic segmenter, with `nesigur` layered on windows lacking both clear S2 and steady S1).
   - Directly outputs the **4 stages** (`teren_gol`, `santier`, `panouri`, `gata`) matching `validare/` and `backend/`, and judges `construit`/`gata` from multi-month plateau stability (`panel_ha` change `< 10%` over 60–90 days, not just the last 2 scenes).

4. **Post-11 Dec (v2 Commercial Architecture)**
   - **Escape GEE ($500/mo) and TZ-SAM (CC BY-NC)**: Move extraction to **CDSE / Microsoft Planetary Computer STAC** + `odc-stac` + **OmniCloudMask** (open-source, Cloud Score+-class accuracy on raw S2 L2A), and train a lightweight **SegFormer / U-Net** (or fine-tune **Prithvi / Clay** EO foundation embeddings) on OSM European PV polygons. That enables **true county-wide “detect-first” discovery** across all 1,432 ATRs without hand-drawn AOIs.

---

## 6. Pragmatic 48-Hour Action Plan (Before 11 Dec Freeze / P14)

Do **not** attempt a full rewrite 2 days before the deadline. Execute these **6 surgical, low-risk, high-impact steps** instead:

1. **Clean up branches first**:
   - Move the uncommitted `changezone.py` + `stage.py` WIP off `main` onto `pipeline/change-zone` (keep as a documented experiment, don’t merge).
   - Merge `origin/decizii/mwp-interval` (after pulling commit `0dd1576`) and `origin/pipeline/labels-rovinari` (adding `rovinari` to `labels.no_other_sites`).
   - Hold `origin/decizii/parc-test-si-gata` until step 3–4 makes Titu demo-ready, then merge it so `docs/demo.md` points cleanly to Titu (`DB-001`).
2. **Fix `panelmask.py` window (fixes Ișalnița `-95.5%` immediately)**:
   - Replace the fixed 12-month trailing majority vote with the **last 8–12 clear leaf-on scenes** (e.g., `last_k_scenes: 10` or `months_back: 3` of leaf-on scenes — Aug–Oct 2026), keeping `min_share: 0.5`, `min_obs: 5`. Add `connectedPixelCount` (`>= 10` px) to drop single-pixel speckle.
   - In `run.py`, set `mwp = null`, `mwac = null` when `modules_date is None` (or `panel_area_ha < 1.0`) so unbuilt TRACK parks stop feeding `0.06 MWp` garbage into `leaga_atr.py`.
3. **Switch `stage.py` modules detection from AOI-fraction to absolute panel area / relative jump (fixes Titu `26%` & Văcărești `+278 d`)**:
   - Compute `panel_ha = frac_panel * aoi_area_ha` (storing AOI area once in `meta.json`, which also makes `src.run` offline-capable) and trigger `modules` when `panel_ha >= 5.0 ha` (or `>= 5×` the site’s pre-works leaf-on median, with a `>= 2.0 ha` floor) rather than `frac_panel >= 0.20`.
   - Compute `plateau()` over the last **30–45 days of leaf-on scenes** (median of ≥ 4 scenes), not just `iloc[-2:]`.
4. **Fix S1 noise & cropland clearing**:
   - Do **not** use single-pass 90-day `|lr| >= 1.5 dB` for `decisive`. Require a **sustained YoY S1 shift** (`vv_db_yoy` or `vh_db_yoy` rolling 3-pass median `>= +1.0 dB` for structural works, or `<= -0.8 dB` for canopy clearing) so S1 detects cropland construction (`titu`, `vacaresti`) AND stops suppressing winter `nesigur`.
5. **Add `GR-003` (Giurgiu Simtel) as a clean out-of-sample check park** (and note the `AG-001`/`OT-001` CALIB overlap in `docs/decizii/`):
   - Freezing parameters on the 6 parks and scoring once on `GR-003` gives a **genuinely out-of-sample metric** for the 11 Dec pitch (resolving the reviewer’s blocking in-sample critique).
6. **Final freeze (P14) + Demo verification**:
   - Re-run `classify` (with Rovinari labels), `extract --all --refresh`, `panelmask --all`, `timelapse --all`, `check_run --run`, and verify `docker compose -f backend/docker-compose.yml up --build` end-to-end with `outputs/*.json` imported and checked on `#parc/DB-001` (Titu) and `#parc/GJ-001` (Tismana 1).
