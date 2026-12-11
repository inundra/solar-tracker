# Pipeline Review & Next Accuracy Improvements

**Date:** 2026-12-11  
**Analyzed state:** `main` at `c269eef` (overnight branch `pipeline/overnight` merged; clean-commit outputs at `7401eb8`, `params_hash: 9517fbd10666`, check-run [`data/check_runs/2026-12-11_7401eb8.md`](data/check_runs/2026-12-11_7401eb8.md), cached 15-park `data/timeseries/`, `data/changezone/`, `data/p16/`, `outputs/`).

---

## 1. Latest approaches tried (P16 → Change-zone fix → P18 → Overnight ON1–ON6)

From [`LOG.md`](LOG.md), [`APPROACH.md`](APPROACH.md), and [`data/check_runs/2026-12-11_7401eb8.md`](data/check_runs/2026-12-11_7401eb8.md):

| Step | What was tried | Outcome | Impact |
|---|---|---|---|
| **P16 (step 8)** | Switched MWp panel mask from 4-class RF to OSM+hand binary RF + 6 band ratios ([`src/osmpanels.py`](src/osmpanels.py)) | **Adopted** | 21-park OSM median `|err|` `69% → 27%` (empty masks `7 → 0`); 4 scored parks `60% → 40%` |
| **P16 (steps 9–11)** | Band ratios in 4-class stage RF; `stage.panel_source: p16`; strict `from_modules` mask window (no floor) | **Rejected** | Ratios hurt stages (`79% → 76%`); P16 stage gave Tismana 2 a false 2022 modules date; strict `from_modules` dropped Ișalnița's MWp (`< 6` scenes) |
| **Change-zone fix** | Unpacked `MultiPolygon` + planar geometry in [`src/changezone.py`](src/changezone.py) (was dropping 60–91% of zones) | **Adopted** | Stage `79% → 80%`, `|modules|` `189 → 151 d`, `nesigur` `1/7 → 0/7` |
| **P8 coverage check** | Compared `[0.25, 0.75]` vs `[0.0, 1.0]` density quantiles on 21 OSM parks | **Kept `[0.25, 0.75]`** | Neither hit the 60% rule (`43%` vs `48%` coverage) |
| **P18 (8 fresh parks)** | Added 5 fresh + 3 held-out parks (15 total); `stage.zone_min_ha: 10`; calibrating on 4 recent parks only | **`zone_min_ha` adopted**; recent-only calib **rejected** | Stâlpu 2 stage `11% → 71%`, Călugăreni modules fixed; exposed low MWp bias (`40%`, `1/8` inside) |
| **ON1** | `panel_mask.from_modules: true` **with `min_obs` (6-scene) floor** ([`src/panelmask.py`](src/panelmask.py)) | **Adopted** | Ișalnița MWp `-66% → -11%` (inside); overall `|MWp|` `42.1% → 36.9%` |
| **ON2** | Kept all MGRS tiles per date + averaged same-date tiles (tile-edge parks were clipped) | **Adopted** | Lazuri mask `11.2 → 42.9 ha` (`-80% → -24%`); overall `|MWp|` `36.9% → 31.5%` |
| **ON3** | Calibrated MWp density on all 11 MWp parks except known misses (`titu`, `teius`), LOO + leak-free masks | **Adopted** | `|MWp|` `31.5% → 30.3%`, inside `1 → 4/11` |
| **ON4** | Clearing pick variants (`last` before modules; `max_lead_days: 365`) | **Rejected** | Broke Ișalnița (`85% → 44%` / `62%`, clearing `+543 / +393 d`); couldn't reach TRACK parks |
| **ON5** | Regional drought ring guard (`200 m–1.5 km` outside AOI, `ring_drop: 0.25`) | **Stopped / removed** | Forest around Tismana 1 only dropped `~8%` in dry 2024 (`0.61/0.64 → 0.57`) while dump grassland browned |
| **ON6** | Run [`src/panelmask.py`](src/panelmask.py) separately per MGRS tile and keep the larger area | **Adopted** | `|MWp|` `30.3% → 24.3%`, inside `4 → 5/11` (Teiuș `-33.6% → +2.3%`, Giurgiu `-1.3%`, Iepurești `+1.3%`) |

**Current baseline at `7401eb8` (15 parks — note: *all 15 are now in-sample*):**
- **Stage accuracy:** **80%** (9 parks with monthly GT); **current stage: 14/15** (only miss: `lazuri` stuck in `în construcție`); **0/15 `nesigur`**.
- **Event dates:** `|clearing err|` **189 d** (early by −73 to −430 d on 7/9 parks); `|modules err|` **105 d** (`titu +250 d`, `isalnita +150 d`, `vacaresti +108 d`, `giurgiu +95 d`).
- **MWp:** mean `|mid err|` **24.3%**, **5/11 inside interval**. Remaining big misses: **over** on `calugareni (+63.5%)`, `vacaresti (+53.3%)`; **under** on `titu (-43.2%)`, `stalpu_2 (-32.0%)`, `ghimpati (-30.4%)`, `stalpu_1 (-22.6%)`.

---

## 2. What to try next to improve accuracy (ranked by expected ROI)

Diagnostic checks on the current 15-park caches (`data/timeseries/`, `data/changezone/`, `data/p16/`) point to **6 concrete, high-impact improvements** that directly attack the remaining errors rather than re-tuning thresholds:

### 1. Fix `panelmask.py` window & multi-tile logic (MWp undercounts on `stalpu_1`, `stalpu_2`, `ghimpati`, `titu`)
- **What the caches show:** ON1's `from_modules: true` only shortened the window for parks whose `modules_date` fell within the last 12 months (`isalnita`, `titu`, `lazuri`). Parks that started mounting in spring 2025 and ramped up through spring/summer 2026 (`stalpu_1`, `stalpu_2`, `ghimpati`) still use a **full 12-month Oct 2025–Oct 2026 window** (68–84 scenes), so newer blocks get diluted/outvoted. Comparing P16 masks against their OSM outlines confirms a 12–21% undercount: `stalpu_1` `33.7 / 42.9 ha` (79%), `ghimpati` `92.1 / 108.6 ha` (85%), `stalpu_2` `38.8 / 44.0 ha` (88%).
- **Lurking ON6 edge case:** [`src/panelmask.py`](src/panelmask.py#L72-L77) keeps `max(per_tile_ha)` across tiles — fine when both tiles cover 100% of the park, but if a future park straddles a tile boundary (e.g. 60%/40%), it drops 40% of the park.
- **Try:**
  1. Replace the 12-month vote with a **most recent 60–90 leaf-on days (or last 10–12 clear leaf-on dates) band-median composite** per MGRS tile (eliminates single-orbit BRDF flips like `ratesti` `R050` `0.28` vs `R093` `0.10`, cuts EE memory ~10×).
  2. Combine tiles with a **per-pixel logical OR / max probability across tiles** instead of taking only one tile's scalar area.
  3. Apply `connectedPixelCount >= 20 px` (`>= 0.2 ha`) + **1-pixel morphological closing** (`focalMax → focalMin`) to bridge single-pixel inter-row grass gaps and export a real polygon (also unlocks **Panel IoU** in [`checks/check_run.py`](checks/check_run.py)).

### 2. Clean P16 training data & features (fixes mask instability AND unblocks P16 for `modules_date`)
- **What the caches show:** In `data/p16/samples/`, **100% of the 29,935 OSM rows still come from summer 2026** (65% August 2026 alone) on ultra-clear (`>= 0.95`) scenes, and **16.1% of OSM `cls=1` rows fail out-of-fold consensus (`oof < 0.5`)** — including `osm-w209983471` (`83.8%` bad, median NDVI `0.544`), `osm-w1510675484` (`52.2%` bad), and `osm-w972291808` (`38.0%` bad). Meanwhile, 29,935 noisy OSM rows drown ~1,500 hand rows 20:1, which helps explain why `stalpu_1`'s mask swung from `33.7 → 25.6 ha` when dropping Văcărești's 206 hand points.
- **Try:**
  1. **OOF purity filter:** Drop OSM parks with mean OOF `< 0.65` and individual `cls=1` points with OOF `< 0.50` (can be tested immediately on the cached CSVs before re-running masks).
  2. **Multi-year / multi-season / moderate-haze negatives:** Re-sample OSM parks across 2024–2026, Apr–May / Jun–Aug / Sep–Oct, both S2 orbits, and moderate-haze scenes (`0.60 <= cs_cdf < 0.85`).
  3. **Add Red-Edge (`B5, B6, B7, B8A`) + 3×3 `focalStdDev` texture** (captures periodic row structure vs uniform haze/ash/lignite) and test dropping/downweighting haze-sensitive `blue_red`.

### 3. Account for Ground Coverage Ratio (GCR) in MWp (`+64%` / `+53%` over vs `-43%` / `-32%` under)
- **Why a single constant hits a ~±25% wall:** Even with accurate footprints, true density across the 11 calibration parks spans **2×**: wide-row/tracker parks (`calugareni 0.76`, `vacaresti 0.85`, `ciorani 0.88 MWp/ha`) vs dense fixed-tilt parks (`lazuri 1.28`, `stalpu_1 1.43`, `ghimpati 1.59`, `stalpu_2 1.62 MWp/ha`, plus `titu 2.15`).
- **Try:**
  1. **2-parameter GCR-adjusted estimate:** Use `setOutputMode('PROBABILITY')` and extract within-mask spectral density proxies (**mean `NDBI`**, **mean `1 − NDVI`**, or **continuous `sum(P_panel)` / closed area**) — sparse wide-row parks expose more inter-row grass/soil per closed hectare than tight fixed-tilt arrays.
  2. **Expand calibration parks + widen interval quantiles:** Add 15–20 verified-DC Romanian utility parks (strictly disjoint from `validare/`) to `CALIB` in [`config/sites.yaml`](config/sites.yaml), and switch `density_quantiles` from `[0.25, 0.75]` (only 45% empirical coverage) to `[0.10, 0.90]` (or residual quantiles around the GCR fit).
  3. **Data audits:** Reconcile `teius` (`60.2` AC in `validare/` vs `69` DC in [`config/sites.yaml`](config/sites.yaml#L86)) with the validation team, and confirm whether `titu`'s 25.2 ha visible block is the full 54.28 MWp or only one phase.

### 4. Decouple `modules` / `construit` from `changezone` + back-project the panel mask (fixes `lazuri` `14/15 → 15/15` and `+95..+250 d` delays)
- **What the caches show:** [`src/changezone.py`](src/changezone.py) unions all 2023–2026 vegetation loss, so on cropland parks **70%–98%** of the zone is 2023 fallow strips (`cornatelu 98%`, `lazuri 77%`, `vacaresti 73%`, `titu 70%`).
  - **This is why `lazuri` is the only wrong `current_stage` (14/15):** its `14.1 ha` zone (`10.9 ha` from 2023) barely passed `zone_min_ha: 10`, so [`src/stage.py`](src/stage.py) read `frac_panel` on 2023 fallow fields (`end_w` median `0.000` → `plateau = None`), completely missing the `42.9 ha` 2026 panel array.
  - Similarly, on `isalnita`, the ash platform wasn't vegetated in 2022–2024, so the 22.5 ha zone covers peripheral scrub (`end_w` `0.022`) instead of the 81.7 ha panel field.
- **Try:**
  1. **Run `modules` & `construit` on whole-AOI contiguous `panel_ha(t)` from 30-day composites of the cleaned P16 detector** (`connectedPixelCount >= 20 px`, trigger e.g. `panel_ha >= 2.0 ha` and `>= 5×` pre-works baseline). Notice `tismana_2`'s composite/masked P16 area is already `0.00 ha` (and `tismana_1` / `rovinari` are `0.1 ha`), so compositing + speckle filtering avoids the single-scene haze spikes that blocked Step 10 while removing AOI-buffer dilution (`titu`), tile-edge dilution (`lazuri`), and `rf4` misses (`isalnita`).
  2. **Panel-footprint back-projection across all 12 months:** Once a summer panel footprint exists, project *that exact mask* backward over all clear months (including Nov–Mar, closing the 5-month `area_months` blind spot behind `giurgiu +95 d` and `vacaresti +108 d`) to date both `modules_date` (YoY jump in `swir_ratio` / `NDBI` / `P_panel`) and `clearing_date` (strictly inside the real build area, eliminating 2023 fallow noise without the hindsight `max_lead_days` hack).

### 5. Fix `clearing_date` (`|189 d|`) using Sentinel-1 `VH − VV` YoY + land-cover-matched drought reference
- **Major finding in the cached S1 data across all 15 parks:**
  - Current trailing 90-day `|lr| >= 1.5 dB` in [`src/s1.py`](src/s1.py#L94-L96) fires on **35%–87% of pre-works 2023 passes** on 13 of 15 parks (`vacaresti 87%`, `stalpu_1/2 80%`, `cornatelu 80%`, `calugareni 74%`, `lazuri 65%`), making S1 unusable today.
  - In contrast, **same-month YoY `VH − VV`** (Jun–Aug median) is **completely immune to the 2024 optical drought** that fooled Tismana 1 (and broke ON5):
    - `tismana_1`: `2023: -6.16 dB` → **`2024 (drought): -6.16 dB`** → `2025: -6.32 dB` → **`2026 (real works): -6.82 dB`**
    - `tismana_2`: `2023: -6.23 dB`, `2024: -6.26 dB` → **`2026: -6.89 dB`**
    - `rovinari`: `2023: -6.14 dB`, `2024: -6.20 dB` → **`2026: -6.87 dB`**
    - Optical browning leaves scrub roughness intact in radar; bulldozers leveling the dump drop `VH − VV` by `~0.6 dB`. Meanwhile on cropland parks (`titu`, `iepuresti`, `lazuri`), steel racks / smooth glass produce clear multi-dB `VH` / `VH − VV` shifts (e.g., `lazuri` summer `VH` drops `-15.4..-17.3 → -21.86 dB` in 2026).
- **Try:**
  1. Replace trailing 90-day `lr` with **same-month YoY 3-pass rolling median of `VH − VV`** plus **per-pixel `mean(|ΔVV|)` / `mean(|ΔVH|)`** (so positive rack double-bounce and negative glass specular reflection don't cancel in an AOI mean), and require S1 confirmation (or a **grassland/cropland-masked** regional NDVI reference via ESA WorldCover, fixing ON5's forest mismatch) before confirming an optical clearing.
  2. In [`src/changezone.py`](src/changezone.py), separate change years and require contiguous patches (`connectedPixelCount >= 200 px` = `>= 2 ha`) rather than unioning 2023–2026 speckles.

### 6. Causal stage decoding + fresh out-of-sample protocol (and v2 spatial model)
- **Live-monitoring gap:** [`src/stage.py`](src/stage.py) still evaluates `plateau()` only at the end of the series and holds post-May clearings in `nesigur` until August of the next year via `lasting()` (causing 13/36 disagreements in [`codex_opinion.md`](codex_opinion.md)'s historical cutoff replays). Replace greedy `runs()` + hindsight `plateau()` with a **causal monotonic 4-state Viterbi / dynamic-programming decoder** (`neînceput → șantier → panouri → construit`) over monthly/bi-weekly composites, with provisional events marked explicitly until confirmed.
- **Evaluation prerequisite (do this *before* trying any of the above):** All 15 parks have now been inspected and tuned on. Add **5–10 brand-new untouched parks** (mixing cropland, brownfield, fixed-tilt, and trackers) and lock them away until the next freeze. Also extend [`checks/check_run.py`](checks/check_run.py) to report **4-class stage accuracy** (`santier` vs `panouri` separate), **event recall**, **rolling historical-cutoff accuracy**, and **Panel IoU**.
- **v2 step-change (if pixel-wise RF plateaus):** Move from per-pixel RF to a **2D spatial segmentation head** (U-Net / SegFormer, or a lightweight head over frozen EO foundation embeddings like AlphaEarth / Clay / Prithvi) trained on cleaned Romanian/European OSM solar polygons — seeing 2D parallel array geometry directly solves tracker recall (`titu`, `teius`), atmospheric tile drift (`ON6`), and haze false positives.

---

## 3. Suggested order of attack

1. **Offline first (fast, zero EE cost):** Run the P16 OSM OOF purity filter + GCR proxy correlation test on cached data, and add 5–10 untouched out-of-sample test parks before changing any production rules.
2. **MWp sprint:** 60–90 d composite per-tile OR + 1-px closing in `panelmask.py` + cleaned P16 + expanded `CALIB` & GCR model.
3. **Stages/dates sprint:** Decouple `modules`/`construit` from `changezone` (composite `panel_ha`), add panel-mask back-projection + S1 `VH − VV` YoY clearing confirmation, then freeze and score once on the fresh held-out parks.
