# Pipeline Review & Accuracy Improvement Ideas

**Date:** 2026-12-10  
**Analyzed state:** branch `pipeline/p16-osm-panel-detector` at `1f8532f` (reviewing [`APPROACH.md`](APPROACH.md), [`LOG.md`](LOG.md), [`opinion.md`](opinion.md), `src/`, cached `data/timeseries/`, `data/changezone/`, `data/panelmask/`, `data/p16/`, and `outputs/`, without reading `validare/`).

---

## 1. Overall Assessment of the Current Approach

The engineering foundation is solid: clean EE-extraction vs. pure-Python decision split, strict anti-leakage discipline (`tests/test_no_leakage.py`), leave-one-park-out evaluation, schema-validated provenance ([`CONTRACT.md`](CONTRACT.md)), and honest reporting of the out-of-sample Giurgiu score (**65% stage acc**, clearing **−205 d**, modules **+95 d**, MWp `[47.4, 96.5]` vs. 52 reported in [`data/check_runs/2026-12-09_8d89bfc-dirty.md`](data/check_runs/2026-12-09_8d89bfc-dirty.md)).

However, diagnostics on the cached data reveal **three concrete, previously unnoticed bugs** hurting current scores, plus **four structural bottlenecks** where rule-patching has hit diminishing returns.

---

## 2. Three Concrete Bugs Found in the Current Pipeline

### Bug A — `changezone.py` silently drops 60%–91% of every change zone (explains `tismana_1` collapsing 100% → 59% `nesigur`)

In [`src/changezone.py`](src/changezone.py) (`geometry()`), features are filtered strictly for `type == "Polygon"`. Earth Engine's `reduceToVectors` emits `MultiPolygon` for **every large contiguous works patch** (any blob with diagonally touching pixels or complex holes):

| Site | Kept (`Polygon`) | Dropped (`MultiPolygon`) | % Dropped | `corr(frac_veg, zone_frac_veg)` |
|---|---:|---:|---:|---:|
| `tismana_1` | 22.6 ha (only 2.9 ha from 2026) | **147.1 ha** (40.2 ha from 2026) | **87%** | **0.9997** |
| `giurgiu` | 4.2 ha (0.9 ha from 2024) | **42.6 ha** (33.2 ha from 2024) | **91%** | 0.8784 |
| `vacaresti` | 16.9 ha | **81.6 ha** | **83%** | **0.9999** |
| `titu` | 3.3 ha | **12.7 ha** | **79%** | 0.8266 |
| `rovinari` | 27.7 ha (7.6 ha from 2026) | **79.9 ha** (43.7 ha from 2026) | **74%** | 0.9301 |
| `tismana_2` | 24.8 ha | **57.9 ha** | **70%** | 0.9416 |
| `isalnita` | 9.0 ha | **13.5 ha** | **60%** | 0.7697 |

On top of dropping the main works polygons, painting the remaining geodesic `MultiPolygon` in [`src/s2.py`](src/s2.py) (`in_zone = ee.Image(0).paint(...)`) caused `zone_frac_*` on `tismana_1` and `vacaresti` to become virtually identical to whole-AOI `frac_*` (`|veg - zveg|` median `0.0053` / `0.0011`). That directly explains why `tismana_1` lost its clearing detection and fell into `nesigur` right after P12b.

- **Fix:** Drop speckle *before* vectorizing (`connectedPixelCount` ≥ 50–100 px), unpack both `Polygon` and `MultiPolygon` into separate planar features (`geodesic=False`), and log `zone_ha / aoi_ha` as a sanity check.

### Bug B — Sentinel-2 viewing-orbit / BRDF glint (`R050` vs. `R093`) wipes out entire solar parks on alternating orbits

In `data/timeseries/ratesti.csv` (a 155 MWp park built in 2023), completely clear (`clear_frac = 1.0`) **same-day** scenes from the two overlapping Sentinel-2 relative orbits give completely opposite predictions:

- `2026-10-11` (`S2B 35TLK R050`): `frac_panel = 0.482` (~130 ha) vs. `2026-10-11` (`S2A 35TLK R093`): **`frac_panel = 0.0003`** (~0 ha; flipped to `bare`).
- Same pattern across Sep–Oct 2026 (`2026-09-06 R050: 0.445` vs. `2026-09-09 R093: 0.001`; `2026-10-08 R050: 0.468` vs. `2026-10-09 R093: 0.0001`).
- On `titu` (single-axis trackers), same-day scenes also swing ~2× between orbits (`2026-08-02`: `R050` `zone_frac_panel = 0.128` vs. `R093` `0.281`; `2026-08-12`: `0.134` vs. `0.247`).

Because tilted PV glass and trackers have strong directional reflectance (BRDF/glint + row shading relative to the viewing azimuth), classifying individual raw scenes and taking a ≥ 50% majority vote in [`src/panelmask.py`](src/panelmask.py) collapsed Rătești's mask from `117.9 ha` to `44.0 ha` (`3.52 MWp/ha`), distorting the density interval for every other park.

### Bug C — P16 OSM training set has dirty positive parks, a `validare/` overlap, and a seasonal blind spot

An out-of-fold purity audit on `data/p16/samples/*.csv` showed:

- **16.3% of OSM `cls=1` points** fail out-of-fold panel consensus (`oof_p < 0.5`): internal roads, substations, grass gaps, plus two mostly non-panel parks tagged `gata` in OSM:
  - `osm-w1530761807` (**`Stalpu 2`**, 44 ha, `oof_p = 0.233`, `med_bsi = +0.38`) — bare construction dirt in summer 2026 **and a ground-truth park (`BZ-002`) in `validare/proiecte_cartate/`**.
  - `osm-w1395681895` (**`Dolj solar project X`**, 12 ha, `oof_p = 0.148`).
- **Seasonal mismatch:** [`config/params.yaml`](config/params.yaml) samples OSM parks only in `2026-06-01..2026-09-01` (dry midsummer), while masks/stages run Apr–Oct. As a result, OSM-only misses **40 of 55** spring (`2026-05-27`) panel pixels at Văcărești where inter-row grass is lush (`NDVI = +0.72`).
- **20:1 sample drowning:** [`src/osmpanels.py`](src/osmpanels.py) merges ~32,000 unweighted OSM rows with ~1,500 hand rows, letting noisy rural OSM rings drown hard negatives (lakes, industrial roofs, concrete, ash platforms).

*(Minor audit bug: [`src/evidence.py`](src/evidence.py) logs whole-AOI `frac_*` even when [`src/stage.py`](src/stage.py) triggered on `zone_frac_*`, so `outputs/titu.json` cites `frac_panel = 0.0938` as evidence for `>= 0.10`.)*

---

## 3. High-Impact Ideas to Improve Accuracy (Ranked)

### Idea 1 — Add illumination-invariant spectral ratios from the *same 6 bands* (immediate, empirically verified offline)

Raw reflectances (`B2..B12`) shift multiplicatively with solar zenith, thin haze, and viewing orbit (`R050` vs. `R093`). Normalized band ratios cancel multiplicative scaling and expose silicon PV's distinct physics:

- **High SWIR1-to-SWIR2 drop:** `swir_ratio = (B11 − B12) / (B11 + B12)` ≈ `+0.27..+0.34` on panels vs. `+0.09` on roofs/concrete and `+0.20` on soil/crops (ranked **#1 most important feature** overall).
- **Neutral/bluish visible cast:** `blue_red = (B2 − B4) / (B2 + B4)` ≈ `-0.08..+0.06` on panels vs. `-0.20..-0.25` on soil/crops. Even the 40 spring Văcărești panels missed by OSM (`NDVI = +0.72`) have `swir_ratio = +0.34` and `blue_red = +0.06`.
- **Water separation:** `ndwi = (B3 − B8) / (B3 + B8)` and `mndwi = (B3 − B11) / (B3 + B11)` (`+0.12` on Tismana 1 lake vs. `-0.39..-0.60` on panels/veg/soil).
- Plus `blue_swir = (B2 − B11) / (B2 + B11)` and `nir_swir2 = (B8 − B12) / (B8 + B12)`.

Tested strictly leave-one-park-out on the cached `data/p16/` CSVs (zero new EE bands needed):

| Model (LOPO on hand sites) | Mean 4-class Acc / Panel F1 | `isalnita` P / R (FP) | `titu` P / R (FP) | `vacaresti` P / R (FP) | `tismana_1` lake `other` acc |
|---|---:|---:|---:|---:|---:|
| Current 4-class RF (9 feats) | Acc **0.856** | 0.86 / 0.97 (21.3%) | 0.95 / 0.98 (2.6%) | 1.00 / 0.74 (0%) | **0%** |
| **4-class RF + derived ratios (20 feats)** | Acc **0.922 (+6.6 pts)** | **0.98 / 0.98 (2.1%)** | **0.98 / 0.98 (0.8%)** | **1.00 / 0.82 (0%)** | **89%** (96% HGB) |
| Current P16 binary RF (9 feats) | OSM CV 0.95/0.81 · F1 **0.906** | 0.98 / 0.92 (2%) | 0.94 / 0.98 (3%) | 0.87 / 0.76 (10%) | *(no-panel FP 1.6%)* |
| **P16 RF + derived + cleanOSM + hand_wt=10** | **OSM CV 0.97/0.85 · F1 0.930** | **1.00 / 1.00 (1%)** | **0.99 / 0.98 (0%)** | 0.85 / 0.76 (11%) | *(no-panel FP **1.0%**)* |

- **Next step when re-sampling:** Add **Red-Edge (`B5, B6, B7, B8A`)** (separates grass-between-rows from bare/roofs), **3×3 spatial `focalStdDev`** on `B8`/`B11`/`NDVI` (captures periodic array row texture vs. smooth crops/water), and sample OSM parks across **3 seasonal slices** (Apr–May, Jun–Aug, Sep–Oct) and **both S2 orbits**, plus OOF purity filtering to drop unbuilt/noisy OSM polygons.

### Idea 2 — Classify temporal median composites + probability maps + morphological closing (fixes BRDF glint, compute, and Titu/Ișalnița MWp)

Instead of hard-classifying 40–70 noisy single scenes per park in [`src/panelmask.py`](src/panelmask.py) and [`src/s2.py`](src/s2.py):

1. **Build clear-pixel band-median composites** (30-day rolling for tracking; most recent 60–90 leaf-on days for current MWp). Taking the per-pixel band median before classification eliminates single-orbit glint outliers (`R093`), thin haze (`cs_cdf = 0.60`), and cuts EE compute/memory by ~15×.
2. **Shorten the MWp mask window from 12 months to the last 60–90 leaf-on days (or last 10–15 clear leaf-on scenes):** Even with P16, `months_back: 12` + `min_share: 0.50` mathematically erases blocks mounted in the second half of the year (on `isalnita`, only 14/43 scenes in the window are Sep–Oct 2026 = 33% → still −66% MWp error). Now that P16 + derived ratios cut Ișalnița's false-panel rate to ~1%, P12e is unblocked.
3. **Use `clf.setOutputMode('PROBABILITY')` + spatial post-processing in EE:** Filter speckles (`connectedPixelCount >= 20–50 px` = 0.2–0.5 ha) to eliminate `0.05–0.35 ha` noise on unbuilt parks, and apply **1-pixel morphological closing** (`focalMax → focalMin`) to bridge single-pixel inter-row grass gaps (stabilizing Titu's undercount without inflating outer boundaries). Export the closed polygon so [`checks/check_run.py`](checks/check_run.py) can score **Panel IoU**.

### Idea 3 — Fix MWp density spread by expanding calibration parks + modeling Ground Coverage Ratio (GCR)

- **Why ±8% fails with a single MWp/ha constant:** Modern utility PV modules vary only ~±8% in pure-glass density (~2.1–2.3 MWp per ha of glass), whereas fenced-footprint density varies 2× (`0.84 MWp/ha` wide-row arrays vs. `1.5–1.6 MWp/ha` compact arrays like Titu) because **Ground Coverage Ratio (GCR = glass area / footprint area)** ranges from ~0.35 (trackers) to ~0.65 (fixed-tilt).
- **Two concrete upgrades:**
  1. Expand `CALIB` in [`config/sites.yaml`](config/sites.yaml) from 4 parks to **15–30 operational Romanian parks** with verified DC MWp (strictly disjoint from `validare/`).
  2. Once calibrated on 15+ parks, test a **2-parameter GCR-adjusted estimate** (or spectral unmixing / continuous `sum(P_panel)` area): use mean `NDBI` or `1 − NDVI` *inside* the closed panel footprint as a physical proxy for row density/GCR (dense fixed-tilt arrays show less grass between rows than wide-spaced trackers).

### Idea 4 — Make `modules_date` AOI-size-invariant, decouple it from `changezone`, and close the 5-month winter blind spot

- **Stop running `modules` on `zone_frac_panel`:** `changezone` is a *vegetation-loss* mask; on cropland (`titu`, `vacaresti`), it captures 2023 fallow strips rather than where panels were mounted in 2025–2026 (which pushed Titu's `modules_date` from +5 d to **+232 d** in P12b).
- **Trigger on absolute contiguous panel area (`panel_ha`):** Using the P16+derived detector + speckle filter, trigger `modules_date` on **hectares** (e.g., `panel_ha >= 2.0 ha` and ≥ 5× pre-works baseline) rather than a buffer-diluted AOI percentage (`panel_min: 0.10`).
- **Recover autumn/winter mounting dates:** Filtering `leaf` to `area_months = [4..10]` in [`src/stage.py`](src/stage.py) forces 5–6 month intervals whenever panels are installed in Oct–Mar (`vacaresti`: `2025-10-29..2026-04-07`, +278 d; `giurgiu`: `2024-10-31..2025-04-24`, +95 d). Once a park has a confirmed summer panel footprint mask, **project that mask backward over *all* clear months (including Nov–Mar)** and detect the jump in `P(panel)` / `swir_ratio` / `NDBI` relative to the same-month prior-year baseline inside that exact footprint.

### Idea 5 — Fix cropland clearing, Sentinel-1 `VH − VV`, and `lasting()`'s 15-month live latency

Three issues currently undermine `clearing_date` and live monitoring:

1. **Back-project panel footprints (no hindsight `max_lead_days` hack):** Currently, `max_lead_days = 548` in [`src/stage.py`](src/stage.py) only filters fallow farmland *after* modules appear — on a live TRACK cropland park with no panels yet, `titu` reverts to `2023-09-07` (−600 d). When panels exist, projecting the panel footprint backward isolates the exact construction zone. When no panels exist yet, track **contiguous newly cleared area (`cleared_ha(t)`)** from pixel-level `ΔNDVI_yoy` & `ΔBSI_yoy` with `connectedPixelCount >= 200` (≥ 2 ha), keeping only active/recent contiguous patches rather than unioning 2023–2026 together.
2. **Fix Sentinel-1 with `VH − VV` (cross-pol ratio) same-month YoY + per-pixel `|ΔSAR|`:**
   - Current trailing 90-day `|lr| >= 1.5 dB` in [`src/s1.py`](src/s1.py) fires on **35%–87% of pre-works 2023 passes** (overriding 46%–62% of winter thin-S2 `nesigur` dates).
   - Diagnostics on the cached S1 series show **`VH − VV` same-month YoY (3-pass rolling median)** cancels soil-moisture rain spikes and cleanly separates both regimes:
     - **Dump clearing (`tismana_1`, `tismana_2`, `rovinari`):** drops **`−0.63` to `−0.76 dB`** in 2026 (vs. `±0.14 dB` in 2023–2025).
     - **Cropland works/racks (`titu`, `vacaresti`):** rises **`+0.20` to `+0.82 dB`** (vs. `−0.45` to `−1.83 dB` when fallow).
   - Also extract **per-pixel `mean(|ΔVV|)` / `mean(|ΔVH|)`** over the AOI: right now, positive double-bounce (steel racks/piles) and negative specular reflection (smooth tilted glass, e.g., `giurgiu` dropping `−1.5 to −1.9 dB`) cancel in an AOI spatial mean.
3. **Replace greedy `runs()` + 15-month `lasting()` wait with a 4-state monotonic Viterbi / change-point decoder:**
   - In [`src/stage.py`](src/stage.py), any clearing after May 1 cannot confirm until **August of the next year** (up to 15 months stuck in `nesigur` — unusable for live ANRE May 2027 tracking), and `plateau()` only checks the final 90 days of the series.
   - A ~40-line pure-Python **monotonic 4-state dynamic-programming / Viterbi segmenter** (`teren_gol → santier → panouri → gata`) over bi-weekly/monthly features `[panel_ha, Δpanel_ha, cleared_ha, Δndvi_yoy, Δ(vh−vv)_yoy]` finds transition dates globally instead of locking forever on the first false hit, evaluates `construit` causally as-of each date (60–90 day stability), and layers `nesigur` only when both clear S2 and steady S1 are absent.

### Idea 6 — Evaluation & v2 Architecture Improvements

- **Fix scoring blind spots in [`checks/check_run.py`](checks/check_run.py):**
  - Report **4-class stage accuracy** (`santier` vs. `panouri` separated, not both merged into `în construcție`) alongside 3-class, so +200 d `modules_date` delays aren't hidden.
  - Add **Panel IoU** against `validare/proiecte_cartate/*.geojson` and an automated **OSM-train vs. `validare/` overlap guard** (would have caught `Stalpu 2` / `BZ-002`).
  - Keep **2–3 fresh parks** (including at least one cropland park, since Giurgiu is an ash platform) strictly untouched for a clean post-freeze out-of-sample score.
- **Post-11 Dec v2 (true "detect-first" + commercial safety):**
  - Replace pixel-wise RF with a lightweight **2D spatial segmentation model** (U-Net / SegFormer, or frozen EO foundation embeddings like **Prithvi / Clay / AlphaEarth** + linear/MLP head) trained on European/Romanian OSM polygons. Spatial context sees parallel tracker/fixed rows directly — fixing Titu-style tracker recall and enabling county-wide discovery without hand-drawn AOIs.
  - Move extraction from commercial GEE (~$500/mo) to **CDSE / Planetary Computer STAC + `odc-stac` + OmniCloudMask** (open-source Cloud Score+-class masking) to remove both GEE and TZ-SAM (`CC BY-NC`) licensing cliffs.

---

## 4. Recommended Sequence (Highest ROI First)

1. **Immediate (offline + fast EE re-run, zero overfitting risk):** Fix the `changezone.py` `MultiPolygon` + planar-paint bug, remove `Stalpu 2` / low-purity OSM parks from P16, and add the 6–7 derived spectral ratios (`swir_ratio`, `ndwi`, `mndwi`, `blue_red`, `blue_swir`, `nir_swir2`) to `s2.features()`.
2. **Next sprint:** Switch `panelmask.py` to a **60–90 day leaf-on median composite** + `connectedPixelCount` + 1-px closing with the P16+derived detector (re-enables Ișalnița, removes `R093` glint collapse on Rătești, and exports panel polygons for IoU).
3. **Stage redesign:** Decouple `modules_date` from `changezone` (use contiguous `panel_ha`), add panel-footprint back-projection + S1 `VH − VV` YoY, and replace greedy `runs()`/`lasting()` with a causal monotonic 4-state decoder — then freeze and score once on 2–3 fresh held-out parks.
