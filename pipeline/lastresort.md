# Pipeline Accuracy Improvement Analysis

**Date:** 2026-12-11  
**Analyzed state:** `main` synced with `origin/main` at `ce673ce` (P14 freeze `d9c27a1` / P15 README, 103/103 offline tests passing, check-run `data/check_runs/2026-12-10_d9c27a1.md` + Dec 10 cached `data/timeseries/`, `data/changezone/`, `data/p16/`, `data/ratios_test/`, `outputs/`).

**Baseline metrics (`2026-12-10_d9c27a1.md`):**
- **Stage accuracy:** 79% mean over 7 parks (81% in-sample on the 6 tuned parks; **65% out-of-sample on Giurgiu**; `1/7` ends `nesigur` = Tismana 1 at 59%).
- **Event dates:** `|clearing err|` **123 d**, `|modules err|` **189 d** (Ișalnița `+150 d`, Titu `+232 d`, Văcărești `+278 d`, Giurgiu `+95 d`).
- **MWp:** mean `|mid err|` **40.3%**, **0/4 inside the interval** (Titu `−55%`, Ișalnița `−66%`, Văcărești `+22%`, Giurgiu `−18%`); on the 21-park OSM test set, median `|mid err|` improved from 69% → 27% with P16 (`0` empty masks vs `7` for `rf4`).

Diagnostics on the Dec 10 caches show that **tuning thresholds or swapping pixel classifiers alone will keep hitting diminishing returns** (as seen in P16 steps 9–11, where +7% pixel accuracy still *dropped* stage accuracy from 79% → 76%). To raise overall accuracy meaningfully—both retrospectively and in live monitoring—focus on these **6 highest-ROI fixes**, ordered by impact.

---

## 1. Fix the live `changezone.py` bug and decouple `modules_date` from it
*(Fixes Tismana 1 `59%` `nesigur`, Rovinari's step-9 collapse, and Titu/Văcărești `+232/+278 d` delays)*

- **Still unfixed on `main` (`ce673ce`):** [`src/changezone.py`](src/changezone.py#L81-L88) keeps only `geometry.type == "Polygon"`, silently dropping **60%–91%** of every park's change zone (`MultiPolygon`s emitted by EE `reduceToVectors`): **87%** on `tismana_1` (147 ha dropped vs 22.6 ha kept), **91%** on `giurgiu`, **83%** on `vacaresti`, **79%** on `titu`, **74%** on `rovinari`. Combined with geodesic painting in [`src/s2.py`](src/s2.py#L73), `zone_frac_vegetation` collapses back onto whole-AOI `frac_vegetation` (`0.484` vs `0.476` on Tismana 1), explaining why Tismana 1 still ends `nesigur`.
- **Fix:**
  1. Filter speckle *before* vectorizing (`connectedPixelCount >= 50–100 px`), unpack **both** `Polygon` and `MultiPolygon` with `geodesic=False`, and stop unioning 2023–2026 noise into one polygon (keep recent contiguous patches).
  2. **Stop running `modules` / `construit` on `zone_frac_panel`:** `changezone` tracks *vegetation loss*, which on cropland (`titu`, `vacaresti`) lands on 2023 fallow strips instead of 2025–2026 panel blocks. Trigger `modules` on **absolute contiguous panel area in hectares (`panel_ha`)** across the whole AOI (buffer-size-invariant) rather than an AOI/zone percentage.

---

## 2. Fix why P16 failed Step 10 — late-summer haze/drought shift & dirty OSM positives
*(Unlocks P16 for `modules_date` AND unblocks Step 11's MWp fix for Ișalnița)*

In Step 10, `panel_source: p16` improved Ișalnița (`85% → 94%` stage, `+150 → +55 d` modules, and with Step 11 cut MWp error `−66% → −40%`), and was rejected **only** because `tismana_2` got a false `modules_date` on `2022-08-09`. Inspecting the Dec 10 `frac_p16` CSVs reveals why—and it isn't just lignite ground:

- **Cross-site haze/drought spikes:** `tismana_1` and `tismana_2` `frac_p16` correlate at **`r = 0.88`** on identical scenes, spiking simultaneously to **`0.32–0.69`** on the exact same days (`2022-08-09/14/16/29`, `2023-08-21`, `2023-09-28`). On `2024-08-15`, *every* pre-works park across Romania spiked together (`tismana_2: 0.62`, `isalnita: 0.27`, `titu: 0.21`).
- **Extreme seasonal & year bias:** Across all pre-works parks (`tismana_2`, `titu`, `giurgiu`, `studina`), `frac_p16 >= 0.15` occurs on **0%–4% of Apr–Jun scenes** vs **21%–40% of Aug–Sep scenes**, and drops ~10× in **2026 (`N0512`)** vs **2022–2025 (`N0400–N0511`)**.
  - Why? [`src/osmpanels.py`](src/osmpanels.py#L165-L166) sorts `2026-06-01..2026-09-01` by `CLOUDY_PIXEL_PERCENTAGE` ascending and takes 3 scenes, so **100%** of P16's ~30k OSM points come from **2026** (`65%` from dry August 2026 alone) on ultra-clear (`>= 0.95`) scenes—AND **16.1%** of OSM `cls=1` points are still non-panel noise (`osm-w209983471` has **83.8%** OOF failure at `NDVI=0.54`; `osm-w1510675484` has **52.2%**). Thin late-summer haze passing `cs_cdf >= 0.60` adds blue path radiance (`B2`), pushing `blue_red` (**P16's #2 feature at 15% importance**) straight into the panel regime on dry stubble/grass.
- **Fixes:**
  1. **OOF purity filter on OSM training data:** Drop OSM parks with mean OOF panel probability `< 0.65` and individual `cls=1` rows with OOF `< 0.50` (removes internal roads, grass gaps, and mislabelled parks).
  2. **Sample negatives across multiple years (2022–2026) and moderate-haze scenes** (`0.60 <= cs_cdf < 0.85`), add **Red-Edge (`B5, B6, B7, B8A`)** + **3×3 spatial `focalStdDev`** (panel rows have distinct 10 m texture vs uniform fields/haze), and test raising `s2.clear_threshold` (`0.60 → 0.65–0.70`) or dropping haze-sensitive `blue_red`.
  3. **Classify 30–60 day median composites** (with `connectedPixelCount >= 20 px`, `>= 0.2 ha`) instead of single-scene AOI fractions. Notice `tismana_2`'s per-pixel P16 mask is already **`0.00 ha`** even while single-scene `zone_frac_p16` hit `0.68`—compositing eliminates transient haze spikes, single-orbit BRDF flips, *and* the ~50 min/park `fetch_months: 1` EE extraction bottleneck (note also that [`src/extract.py`](src/extract.py#L116) currently runs the P16 detector on every scene even when `stage.panel_source: rf4`).

---

## 3. Fix MWp accuracy (`40.3%` error, `0/4` inside interval) on all three fronts
Data from the 21-park OSM test set + 4 scored parks cleanly separates the three causes of MWp error:

1. **Shorten [`src/panelmask.py`](src/panelmask.py)'s 12-month majority vote:** Requiring `>= 50%` over `months_back: 12` mathematically erases parks built in the last 6 months (`isalnita` jumped `30.8 → 55.4 ha` when windowed from modules; `Glodeni II` in the OSM test set has `fill_ratio = 0.33`). Switch to the **most recent `K = 8–12` clear leaf-on scenes** (or a **60–90 day leaf-on median composite** + `setOutputMode('PROBABILITY')` + 1-pixel morphological closing `focalMax → focalMin` to bridge inter-row grass gaps).
2. **Fix calibration coverage (`0/4` inside!):** With only `N = 4` calibration parks (`0.85, 0.88, 1.03, 1.20 MWp/ha`), `density_quantiles: [0.25, 0.75]` + `±8%` creates an overly tight `[0.80, 1.16] MWp/ha` band (inner 50% of 3 parks). Across the 11 utility-scale (`>= 20 MW`) OSM test parks, actual `MW / p16_ha` has **median `1.16`** and **IQR `[0.92, 1.53]`**—`giurgiu` (`1.19`) missed `[35.1, 50.6]` by just `1.4 MWp`.
   - Expand `CALIB` in [`config/sites.yaml`](config/sites.yaml) from 4 to **15–30 modern Romanian utility parks** with verified **DC MWp** (disjoint from `validare/`, excluding pre-2016 `< 0.5 MWp/ha` parks), and widen the interval quantiles (e.g. `[0.10, 0.90]`) so coverage matches nominal confidence.
3. **Account for Ground Coverage Ratio (GCR) & audit Titu:** A single `MWp/ha` constant hits a ~±25% physical floor because compact arrays (`~1.5–1.8 MWp/ha`, e.g., Titu, Sebiș) pack ~2× the MWp/ha of wide-row trackers (`~0.85 MWp/ha`, Văcărești). With 15–30 `CALIB` parks, fit a 2-parameter model using **closed-footprint area + within-footprint mean `NDBI` (or `1 − NDVI` / mean `P(panel)`)** as a row-density proxy. Visually overlay Titu's `24.6 ha` P16 mask on S2 imagery first to separate missed blocks from high GCR.

---

## 4. Make [`src/stage.py`](src/stage.py) causal, close the winter blind spot, and drop greedy triggers
- **Hindsight instability & 15-month live lag:** As noted in `codex_opinion.md`, historical cutoff replays disagreed with final archived stages in **13/36** cases (`modules` accepts `lasting() is None`, `plateau()` only checks the series end, and `max_lead_days = 548` only suppresses fallow farmland *after* panels exist). Meanwhile, `lasting()` leaves any post-May-1 clearing stuck in `nesigur` for up to 15 months.
- **5-month winter blind spot (`area_months: [4..10]`):** In the Dec 10 CSVs, `giurgiu`'s `zone_frac_p16` already hit **`0.309` in March 2025**, yet ignoring Nov–Mar forces `+95 d` to `+278 d` delays (`giurgiu`, `vacaresti`).
- **Fixes:**
  1. **Panel-footprint back-projection:** Once a confirmed summer panel footprint exists, project *that exact mask* backward across **all 12 months** to date `modules_date` (YoY jump in `swir_ratio` / `NDBI` / `P(panel)` inside the footprint—recovers winter installs) and `clearing_date` (eliminates surrounding cropland noise without `max_lead_days` hindsight).
  2. **Causal provisional decoder:** Compute `plateau()` as-of each reporting date (60–90 d trailing stability), mark unconfirmed events as provisional (never promote to `construit` until confirmed), and replace greedy `runs()` with a **global monotonic 4-state Viterbi / dynamic-programming decoder** (`teren_gol → santier → panouri → gata`) over bi-weekly/monthly composite features so a single noisy threshold crossing can't lock the rest of the timeline.

---

## 5. Replace noisy Sentinel-1 `decisive_db` with same-month YoY `VH − VV`
- Current trailing 90-day `|lr| >= 1.5 dB` in [`src/s1.py`](src/s1.py#L94-L96) compares across seasons and fires on **35%–87% of pre-works 2023 passes** (`vacaresti 87%`, `tismana_2 45%`, `titu 40%`, `giurgiu 39%`), overriding winter `nesigur` with noise.
- Switch to **same-month YoY difference on a 3-pass (~36 d) rolling median**, using **`VH − VV`** (cancels rain/soil-moisture spikes) + **per-pixel `mean(|ΔVV|)` / `mean(|ΔVH|)`** (prevents steel-rack double-bounce `+dB` and smooth-glass specular `−dB` from cancelling in an AOI mean). On the cached S1 series, summer `VH − VV` cleanly drops **`−0.5 to −0.7 dB`** on dump clearing (`tismana_1/2`, `rovinari`) and **rises `+0.7 to +1.2 dB`** on cropland construction/racks (`titu`, `vacaresti`)—precisely where optical NDVI fails.

---

## 6. Evaluation & v2 architecture (so gains are real, not in-sample)
- **Upgrade [`checks/check_run.py`](checks/check_run.py):**
  - Report **4-class stage accuracy** (`santier` vs `panouri` separated), **event recall** (don't silently drop missed `modules_date`s from mean error), **rolling historical-cutoff accuracy** (live performance), and **Panel IoU** against `../validare/proiecte_cartate/`.
  - Add an automated **OSM-train vs `validare/` overlap guard** and hold out **3–5 fresh parks** (including cropland sites, not just ash platforms like Giurgiu) untouched until the next freeze.
- **v2 step-change (post-freeze):** Replace pixel-wise RF with a **2D spatial segmentation model** (U-Net / SegFormer, or a lightweight head over frozen EO foundation embeddings such as **AlphaEarth / Clay / Prithvi**) trained on cleaned Romanian/European OSM solar polygons. Seeing 2D array-row geometry directly solves Titu-style tracker recall, eliminates haze false alarms, and enables true county-wide **detect-first** discovery across all 1,432 ATRs (moving off commercial GEE onto CDSE/Planetary Computer STAC + `odc-stac` + OmniCloudMask).

---

## Suggested Execution Order
1. **Fix the `changezone.py` `MultiPolygon` bug** + **OOF purity filter / multi-year negatives for P16** (high accuracy gain, zero overfitting risk; also gate [`src/extract.py`](src/extract.py#L116) so `frac_p16` isn't computed when `stage.panel_source == "rf4"`).
2. **Switch `panelmask.py` to 60–90 d leaf-on median composites + morphological closing + 15–30 `CALIB` parks** (fixes Ișalnița MWp, interval coverage, and EE runtime).
3. **Redesign `stage.py` + `s1.py`** (contiguous `panel_ha`, footprint back-projection, `VH − VV` YoY, causal monotonic 4-state decoder), then freeze and score once on fresh held-out parks.
