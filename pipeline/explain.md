# How the MWitness pipeline works, and how we got here

**State described:** v1 as frozen on `main` at `458e29e` (params hash `8072bacb406b`), 11 Dec 2026, the version in the hand-in zip `data/handin/mwitness_pipeline_outputs_458e29e.zip`.
**Other docs:** `APPROACH.md` is the short current-approach table, `LOG.md` the full dated history, `CONTRACT.md` the output format, `README.md` the commands. This file is the long explanation in one place: what the pipeline does, how each step works and why, what it scores, and which steps got it there. Dead ends are covered only where they explain a design choice or a limit.

---

## 1. What the pipeline does

For each solar park in `config/sites.yaml`, the pipeline reads Sentinel-2 (optical) and Sentinel-1 (radar) imagery from 2022-01-01 to today and writes one file, `outputs/<site_id>.json`. The file holds:

| Output | Meaning |
|---|---|
| `stage_series` | The construction stage over time, one entry per **change**: `neînceput` (not started), `în construcție` (works visible), `construit` (built), `nesigur` (too few clear images to decide). A stage holds until the next entry. |
| `current_stage` | The stage today. |
| `clearing_date` | When the land was cleared for works, as an interval `{from, to}`: the last clear image before the change, and the image that confirmed it. |
| `modules_date` | When the panels appeared, as the same kind of interval. |
| `mwp` | Estimated DC capacity, **always an interval** `{low, high}`. |
| `mwac` | `mwp` divided by a DC/AC ratio range (1.10–1.40). |
| `panel_area_ha` | Area of 10 m pixels the panel detector calls panel. |
| `evidence[]` | Every claim cites the images behind it: date, collection, scene id (`system:index`), tile, clear fraction, and the numbers used. |
| `timelapse` | Path of a monthly true-colour GIF of the park. |
| `provenance` | Commit, params hash, collections, date range, which parks trained the classifier and the density, and `held_out` (true = this park trained nothing that scores it). |

The format is fixed by `CONTRACT.md` and checked against `CONTRACT.schema.json` before each file is written. The backend imports the files with `backend/src/importa_iesiri_pipeline.py`.

### The design in one sentence

**Earth Engine only extracts numbers; every decision (stage, dates, MWp) is pure Python over cached tables.** Extraction is slow and costs quota, so it runs once per park and is cached in `data/`. The decision logic (`src/stage.py`, `src/mwp.py`, `src/evidence.py`) runs in seconds, is unit-tested offline (109 tests), and can be re-run on every park after any change.

```
config/sites.yaml ─► Earth Engine extraction (S2 + Cloud Score+, S1)
                          │   per-scene class shares, indices, radar  ─► data/timeseries/<site>.csv
                          │   change zone (where the park changed)    ─► data/changezone/<site>.geojson
                          │   annual panel mask (P16 detector)        ─► data/p16/panelmask/<site>.json
                          ▼
                 pure Python (tested offline)
                 ├─ stage.py    → stage per date, clearing / modules dates
                 ├─ mwp.py      → MWp interval (leave-one-park-out density), MWac
                 └─ evidence.py → evidence rows
                          ▼
                 outputs/<site>.json  ─► backend import, check-run vs ground truth
```

---

## 2. The rules everything is built around

These rules shape every number in this file.

1. **Ground truth is never training data.** The validation team's files (`../validare/`: monthly stages, reported MWp, mapped outlines) are read only by the scorer `checks/check_run.py`, read-only. Nothing in `src/`, `labels/` or `config/` reads them, and `tests/test_no_leakage.py` enforces this. Park outlines were drawn by hand from Sentinel-2 images and press reports, not copied from the validation polygons.
2. **Leave-one-park-out for anything fitted.** The pixel classifier for park X is trained on the other labelled parks. The MWp density for park X comes from the other parks. `provenance.held_out` records this per output.
3. **Every threshold lives in `config/params.yaml`.** The code has no magic numbers.
4. **A rule is written down before it is scored.** Each experiment first commits its adoption rule to `LOG.md` (what must improve, on which parks), then runs once and is judged on that rule. If it fails, it is rejected even when a tweak would have rescued it, because a tweak chosen after seeing the numbers is fitting to the test.
5. **Results are labelled in-sample or out-of-sample.** A park whose numbers were looked at while choosing a rule is in-sample for that rule. Honest figures come only from parks added after the rules were frozen and scored once.

---

## 3. Inputs

### 3.1 Parks (`config/sites.yaml`)

Each park has an id, a name, a role, an S1 orbit, an outline, and optionally a reported MWp with its press source. The outline is the fence plus about 200 m, drawn by hand from Sentinel-2 images (summer before vs after the works). There are 21 parks:

| Role | Parks | Used for |
|---|---|---|
| TRACK (under construction) | Tismana 1, Tismana 2, Rovinari (Gorj), Ișalnița (Dolj) | Follow the works month by month. |
| CHECK (built or nearly built) | Văcărești, Titu, Giurgiu, Teiuș, Stâlpu 1, Stâlpu 2, Iepurești, Ghimpați, Călugăreni, Lazuri, Cornățelu, Răscăeți, Mihăilești, Ariceștii | Verify the model: known dates and MWp. |
| CALIB (calibration only) | Rătești 155 MWp, Studina 174 MWp, Ciorani 1+2 85 MWp | Only feed the MWp density. They get no output. |

Notes:
- `calibration: false` keeps a park out of the density: Titu and Teiuș (the mask misses their tracker rows), Cornățelu (not built), and the three P23 fresh parks (scored only).
- The **S1 orbit is fixed per park** (`s1_orbit`). It is the relative orbit with the most distinct dates 2022→2026, ties to the lowest. Mixing orbits fakes change, because each orbit sees the ground from a different angle.
- **Ariceștii's outline is a park built before 2022**, not the Engie park it was meant to be (found 2026-12-11 from a 2022 image). Its output is left out of the hand-in and its score is void.

### 3.2 Hand-drawn training labels (`labels/<site>.geojson`)

Six parks have hand-clicked training points: Tismana 1, Tismana 2, Rovinari, Ișalnița, Titu, Văcărești. Each point has a class (`panel`, `bare`, `vegetation`, `other`), the exact scene it was read from (`image_id`, `image_date`), and must lie inside its own park's outline. They are drawn in `notebooks/p5_draw_labels.ipynb`, and `python -m src.labels` reports progress.
- `panel` points exist only where panels were built: Titu, Văcărești, Ișalnița.
- `other` (roads, roofs, water, concrete) is not required at Tismana 2 and Rovinari, which have none.
- 2398 points sample cleanly on their scenes (the rest fall on cloud or outside the outline).

### 3.3 OSM solar parks (`labels/osm_parks.geojson`)

The second panel source is OpenStreetMap. We took 588 Romanian solar polygons (`power=plant/generator solar`, ODbL). We shortlisted the finished ones of 10–300 ha that lie at least 5 km from every park in `sites.yaml`, and picked 36 with the fixed seed. Two were then dropped (one is a ground-truth park, one is mostly not panel), leaving **34 training parks**. Their neighbouring OSM polygons are marked `exclude`, so they are never sampled as "not panel".

A separate set of **21 OSM parks with an MW tag** (`checks/osm_test_parks.geojson`, 656 MW tagged) was chosen the same way but kept apart from the training parks. It is used only for scoring MWp, never for training or tuning.

---

## 4. Step by step: how each output is made

### 4.1 Optical data (`src/s2.py`)

- **Collection:** `COPERNICUS/S2_SR_HARMONIZED` (surface reflectance), linked to `GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED`.
- **Cloud mask:** a pixel is clear if Cloud Score+ `cs_cdf ≥ 0.60` (`s2.clear_threshold`).
- **Usable scene:** a scene counts as an observation only if at least 80% of the park outline is clear (`s2.min_clear_frac`). Partly cloudy scenes give false class shares. No-data counts as not clear.
- **Features per pixel:** bands B2, B3, B4, B8, B11, B12, plus NDVI, NDBI and BSI.
- **Several tiles:** where a park lies on two MGRS tiles, each tile is a separate scene. Stage logic takes the median of a date's tiles. The panel mask treats tiles separately (§4.7).

### 4.2 Radar data (`src/s1.py`)

- **Collection:** `COPERNICUS/S1_GRD`, IW mode, VV and VH in dB, the park's fixed relative orbit only.
- **Filtering:** speckle is reduced with a 30 m focal median.
- **Change measure:** the log-ratio against the mean, in linear power, of the previous 90 days (`s1.baseline_days`).
- **Usable pass:** a pass counts only if it covers at least 95% of the outline (`s1.min_cover_frac`), because a partial pass sees a different area.

Radar fills cloudy periods in one specific way. A stage becomes `nesigur` only when optical data is too thin **and** radar shows no decisive change (|log-ratio| ≥ 1.5 dB, `s1.decisive_db`). Radar does not date events: tests of radar-based clearing showed farm soil moisture and ploughing swamp it (P19, §7).

### 4.3 Extraction (`src/extract.py`)

One server-side FeatureCollection per park: a row per S2 scene and per S1 date. It is fetched with one `getInfo` per calendar year, because a whole 2022→2026 request exceeds Earth Engine's memory. The result goes to `data/timeseries/<site>.csv`, with provenance in `.meta.json`. Each S2 row holds:
- date, product, `system:index`, tile, `clear_frac`, and whether it counts as an observation;
- `frac_panel`, `frac_bare`, `frac_vegetation`, `frac_other`: the share of the clear pixels the 4-class classifier gives each class, over the whole outline and, when the park has a change zone, inside the zone (`zone_frac_*`);
- mean NDVI, NDBI, BSI.

Each S1 row holds `vv_db`, `vh_db`, the log-ratios, and the cover fraction. The cache is reused until `--refresh`. A cache made with a different set of labelled parks is flagged.

### 4.4 The 4-class pixel classifier (`src/classify.py`), used for stages

- **Model:** Earth Engine `smileRandomForest`, 200 trees, seed 42, classes panel / bare / vegetation / other, on the §4.1 features.
- **Sampling:** each training point is sampled on its own scene, Cloud Score+ masked.
- **Leave-one-park-out:** the model that classifies park X is always trained on the other labelled parks.
- **Use:** it makes the per-scene class shares in the time series. Those shares drive the stage logic.

Simple and explainable was the point: with six labelled parks and three with panels, a bigger model would only memorise them. `python -m src.classify` prints a confusion matrix per held-out park.

### 4.5 Change zone (`src/changezone.py`)

**Problem:** the outline is fence + ~200 m, so it holds farmland around the park. At Titu the park is about 38% of the outline. Seasonal crops swing the class shares far more than the works do.

**What it does:** for each leaf-on season (April–October), it classifies every clear scene with the park's held-out classifier.
- A pixel is vegetated that summer if classed vegetation in at least half its clear scenes, given at least 6 of them.
- A pixel changed in year Y if it was vegetated in every known summer before Y and not vegetated in Y and every summer after. The change must last.
- The zone is the changed pixels, as polygons with their change year, saved to `data/changezone/<site>.geojson`.

**Use:** the extraction then also reports the class shares inside the zone, and the stage logic uses those.
- A zone under 10 ha (`stage.zone_min_ha`) is ignored and the whole outline is used. Recent parks got 0.2–8 ha zones of old field patches that hid the park (P18).
- Fixed on 2026-12-11: multi-part outlines are now painted planar and in full. Before, some parks ran on 9–25% of their zone.

The zone helps most where works replace stable vegetation (the Gorj mine dumps) and least on farmland, where fallow changes earlier.

### 4.6 Stage and dates (`src/stage.py`, pure Python)

The input is the cleared S2 observations with their class shares (zone shares where a zone is used), one per date. All thresholds come from `stage.*` in `params.yaml`.

**Clearing.** A hit needs both of these:
- vegetation ≤ (1 − 0.40) × the median vegetation of the **same calendar month in earlier years**. The drop is relative, so the crop season cancels out.
- bare ≥ 0.25.

Then:
- **Confirmation:** a clearing needs 2 consecutive hits (`confirm_n`).
- **It must last:** every peak season (May–August) from the event through the next full one must stay cleared. A summer that greens again means crop rotation, so the event is rejected. If the next peak season isn't observed yet, the clearing is neither confirmed nor rejected: the stage reads `nesigur` from that date until the summer is seen.
- **Tied to the panels:** a clearing after the modules date, or more than 548 days before it (`max_lead_days`), is farming, not works, and is ignored (Titu, P12g).

**Modules.** A hit is panel share ≥ 0.10 (`panel_min`) on a leaf-on scene; winter scenes misread dark ground as panel. It needs 2 consecutive hits, and must last through the next peak season the same way.

**Built (`construit`).** Only after modules: 2 leaf-on observations reach ≥ 90% (`built_frac`) of the final panel plateau. The plateau is the median of the last 45 days (`window_days`), and it counts as final only if it grew at most 15% (`plateau_growth`) over the 45 days before. A TRACK park still filling up must not read as built.

**Uncertain (`nesigur`).** Either a clearing is pending (above), or fewer than 2 clear S2 observations fall in the last 45 days **and** no S1 change of 1.5 dB or more. The product prefers "uncertain" over a wrong confident stage.

**Stage at any date:** `neînceput` before clearing, `în construcție` from clearing (or modules), `construit` from the built date. Stages never go backwards.

**Dates are intervals:** `[last clear observation before the event, the observation that confirmed it]`, with the image ids. The pipeline never claims a single day.

### 4.7 Panel area for MWp: the P16 detector and the annual panel mask

MWp needs panel **area**. Per-scene shares are too noisy for that, so area comes from a separate per-pixel annual mask with a separate detector.

**The P16 detector** (`src/osmpanels.py`) is a binary panel / not-panel random forest (200 trees, seed 42) trained on two sources:
- **OSM samples:** for each of the 34 OSM parks, take the 3 least cloudy June–August 2026 scenes with at least 95% clear. Put 150 random points per class on each: panels at least 20 m inside the outline (no mixed edge pixels), not-panels in a 100–600 m ring around it, with other solar polygons cut out. This gives 29,935 samples.
- **Hand labels** of every labelled park **except the one being mapped** (panel vs everything else).

The features are the §4.1 bands and indices plus six band ratios (`swir_ratio`, `blue_red`, `ndwi`, `mndwi`, `blue_swir`, `nir_swir2`). Training data is uploaded to Earth Engine as compact number lists; the request limit is 10 MB.

**Why a second detector:** the 4-class classifier had learned panels from only three parks. It missed most panels on new, dense parks (Ișalnița −95% MWp). OSM gives dozens of independent panel outlines without touching ground truth. On the 21 OSM test parks, switching the area to P16 cut the median MWp error from 69% to 27% (2026-12-10, decision `docs/decizii/2026-12-10_mwp-p16.md`).

**The annual panel mask** (`src/panelmask.py`, built with `python -m src.osmpanels mask --site <id>`):
- **Window:** clear leaf-on (April–October) scenes, starting at the stage modules date (`panel_mask.from_modules`) but never fewer than the 6 latest scenes, over the last 12 months.
- **Vote:** a pixel is panel if classed panel in at least half of its clear scenes (`min_share` 0.5), given at least 6 of them (`min_obs`), one vote per date.
- **Two-tile parks:** each MGRS tile is masked separately and the larger area is kept. Each tile has its own atmospheric correction, and the detector undercounts on one of them (Teiuș 15.3 vs 52.5 ha). Fixed in ON2 and ON6.
- **Area:** summed on the scene's UTM grid as pixel count × pixel area, saved to `data/p16/panelmask/<site>.json`.

**Leak-free chain:** a scored park with hand labels (Titu, Ișalnița, Văcărești) must not have its own labels inside the masks that calibrate its density. So calibration masks for those parks come from `data/p16/panelmask/without_<park>/`, made with `--without <park>`.

### 4.8 MWp and MWac (`src/mwp.py`, pure Python)

**Why a calibrated density:** 10 m pixels cover whole panel rows including the gaps between them, so nameplate W/m² does not apply. Instead the pipeline uses a density in MWp per hectare of mapped panel, learned from parks with a public MWp.

**Calibration parks:** every park with a reported MWp and `calibration` not false. Today that is 11: Văcărești, Giurgiu, Stâlpu 1, Stâlpu 2, Iepurești, Ghimpați, Călugăreni, Lazuri, plus the CALIB parks Rătești, Studina and Ciorani.

**For park X:**
1. Take the densities `reported_mwp / panel area` of the calibration parks **other than X**.
2. The density interval is their 25th and 75th percentiles (`density_quantiles`), each end widened by 8% (`target_rel_error`). Min–max was replaced on 2026-12-08 because one outlier set the whole width.
3. `mwp = panel_area × [low density, high density]`.
4. `mwac = mwp / [1.40, 1.10]`.

**Two further rules:**
- **No MWp without a modules date.** A park with no panels gets `null`, not a guess.
- **Always an interval.** The README's ±8% point target is not reachable with one density at 10 m (decision `docs/decizii/2026-12-08_mwp-interval.md`).

The interval is a plausible range, not a calibrated confidence interval. It contains the true value about half the time (§6).

`python -m src.mwp` prints the calibration table.

### 4.9 Evidence and the output file (`src/evidence.py`, `src/run.py`)

`python -m src.run --site <id>` reads the cached tables, runs stage and MWp, builds the evidence, validates against the schema, and writes `outputs/<id>.json`.
- **Stage entries:** each one cites every scene on its date, plus the clear observations behind the stage.
- **Clearing and modules:** each cites its confirming images.
- **Evidence values:** each row carries the numbers the decision used (class shares, indices; for radar `vv_db`, `vh_db`, the log-ratios and the cover fraction), so a reviewer can open the same scene in Earth Engine.
- **Run log:** every run logs the params hash, collections, scene and observation counts, and each stage decision with its evidence id to `data/logs/<site>_<time>.log`.

### 4.10 Time-lapse (`src/timelapse.py`)

One frame per month, made from the median true colour of that month's clear observations. These are the same scenes the stage logic uses, so the GIF shows what the numbers saw. The outline is drawn in yellow, one `getVideoThumbURL` per park produces `data/timelapse/<id>.gif`, and `src.run` adds the path to the output when the file exists. It is display only and never changes a number.

---

## 5. How results are scored (`checks/check_run.py`, `/check-run`)

The check-run is the only code that reads ground truth. It compares `outputs/*.json` with the validation team's files and saves a table to `data/check_runs/<date>_<commit>.md`. The commit gets a `-dirty` suffix if the tree had uncommitted changes.

**Stage accuracy:** for every ground-truth month that is not `nesigur`, take the pipeline's stage on that month's image date and compare. The ground-truth stages map as follows:

| Ground truth | Pipeline stage |
|---|---|
| `teren_gol` | `neînceput` |
| `santier`, `panouri` | `în construcție` |
| `gata` | `construit` |

**Clearing date error:** the pipeline's confirming date minus the first ground-truth month in `santier`/`panouri`/`gata`. The **modules date error** uses the first month in `panouri`/`gata`. If the ground truth starts already past the event, the error is unknown, not zero.

**MWp error:** the midpoint of the interval vs the reported MWp, plus whether the interval contains it. The ±8% target is flagged when missed.

**Current stage:** `current_stage` vs the validation team's `stadiu_curent`.

**Flags:** a park that isn't held out; a date off by more than 30 days; MWp outside ±8%; and 100% stage accuracy over 6 or more months, which suggests leakage.

**Three kinds of score:**
- **In-sample:** the original 6 parks and every park whose errors were looked at while choosing a rule. All 15 original scored parks are in-sample now.
- **Out-of-sample, fresh parks:** parks added after a freeze and scored exactly once. These were Giurgiu (P17); Teiuș, Stâlpu 1/2, Iepurești, Ghimpați (P18, before later fixes saw them); and Răscăeți and Mihăilești (P23).
- **OSM MWp test set:** 21 parks never used for training or choosing. They only test MWp, against OSM MW tags that mix AC and DC.

---

## 6. Current results (v1, `458e29e`)

From `data/check_runs/2026-12-11_458e29e.md`:

| Metric | Value | Kind |
|---|---|---|
| Stage accuracy, mean over parks with monthly ground truth (9) | **80%** (Tismana 2 97%, Teiuș 91%, Titu 88%, Ișalnița 85%, Rovinari 84%, Văcărești 77%, Giurgiu 71%, Stâlpu 2 71%, Tismana 1 59%) | in-sample |
| Current stage right | **14 of 15** (Lazuri reads `în construcție`, is built) | in-sample |
| Parks ending `nesigur` | 0 | |
| Mean \|clearing date error\| | 189 days, mostly **early**: Tismana 1 −430, Stâlpu 2 −285, Rovinari / Văcărești −228, Giurgiu −200, Teiuș −198 | in-sample |
| Mean \|modules date error\| | 105 days, mostly late: Titu +250, Ișalnița +150, Văcărești +108, Giurgiu +95 | in-sample |
| MWp, 11 original parks with a public MWp | mean midpoint error **24.3%**, true value inside the interval **5 of 11** (Ișalnița +7.7%, Giurgiu −1.3%, Teiuș +2.3%, Iepurești +1.3% within ±8%) | in-sample |
| MWp, fresh parks scored once | Răscăeți 80 MWp → [61.7, 102.5], **+2.6%**; Mihăilești 63 MWp → [46.7, 77.6], **−1.4%**; both inside | out-of-sample, 2 parks only |
| MWp, 21 OSM test parks | median midpoint error **31%**, inside **11 of 21 (52%)**; parks ≥ 20 MW: **7 of 11 (64%)** inside, mean error 31.2% | out-of-sample, noisy tags |

The check-run's own mean MWp error, 22.8%, includes the void Ariceștii row. Use the figures above instead.

**Biggest remaining misses, and their causes:**
- **Early clearings** on the Gorj dumps and on farmland. Dry summers (Tismana 1, 2024) and crop rotation look like clearing. Vegetation outside the park was tested as a reference and didn't separate them reliably.
- **Late modules dates** at Titu and Ișalnița. The 4-class classifier only reaches the panel threshold once most of the park is filled.
- **MWp:** Văcărești +53% and Călugăreni +64% are over (older layouts with wide row gaps; Călugăreni's 63 MW may be AC). Titu −43% is under (single-axis trackers the detector misses), as are Ghimpați −30% and Stâlpu 2 −32% (new dense parks).
- **Lazuri and Mihăilești** are finished but still `în construcție`, because the classifier reads too little panel or the area is still growing at the end of the series.

---

## 7. How we got here (the steps that shaped v1)

Dates are 2026. P-numbers refer to `BACKLOG.md` and `LOG.md`.

### Foundations (14 Nov – 1 Dec)
- **P0–P1:** scaffold, the ground-truth leakage test, logging, the Earth Engine client and the site loader. The first outlines were drawn by hand.
- **P2–P4:** Sentinel-2 with Cloud Score+ per-scene rows; Sentinel-1 VV/VH on one fixed orbit, with the 95% cover rule; extraction for the first 6 parks.
- **W1:** a monthly baseline random forest on indices, as a first yardstick.
- **P5–P6:** the label-drawing notebook and label checks; the 4-class classifier with leave-one-park-out training and class shares per scene.
- **P7:** the stage logic with relative, same-month vegetation drops. The absolute 0.50 bare threshold was unreachable on fence + buffer outlines, so it became 0.25.
- **P8:** MWp as area × leave-one-park-out density.
- **P9–P10:** evidence rows, the output file and schema, the time-lapse GIFs.
- **P11:** the check-run tool.

### Making stages real (2 – 9 Dec)
- **Labels** for all 6 parks were drawn between 2 and 9 December.
- **First real check-run (P11, 9 Dec):** stage accuracy **36%**. Clearings came about two years early everywhere, from crop rotation against a one-year baseline, and winter scenes misread panels.
- **P12, events must last:** a clearing or modules event must hold through the next full peak season, and modules come from leaf-on scenes only. Accuracy 36% → **61%**.
- **P12 phase B, change zone (§4.5):** accuracy → **73%**. It helped the dumps most.
- **P12d, `panel_min` 0.20 → 0.10:** Titu's built leaf-on median is 0.12. Modules error 135 → 73 days.
- **P12g:** a clearing is only accepted within 548 days before the modules date (Titu's fallow fields).
- **P12b:** all caches rebuilt with the 6-park classifier, giving the first consistent run at **81%** (in-sample).

### Making MWp real (8 – 11 Dec)
- **Panel area from an annual per-pixel vote** instead of per-scene shares (step 1a). Winter, water and dark soil stopped counting as panel: unbuilt parks went from 31–129 ha to about 0.
- **Calibration parks and quantiles (P8/P13):** Rătești, Studina and Ciorani were added for calibration only. The interval became quantiles, not min–max, and MWp is reported as an interval only.
- **P17, first honest score:** Giurgiu, added after the freeze and scored once: stage 65%, MWp interval contained the true value (+38%).
- **P16, the OSM-trained panel detector (§4.7):** 34 OSM parks plus hand labels, a leak-free calibration chain, and the 21-park OSM test set. MWp area switched to P16 on the test-set evidence (median 69% → 27%), not on the scored parks.
- **P14, freeze; then the change-zone geometry fix** (multi-part outlines were partly ignored). Re-frozen at `35c8071`: stage 80%.
- **P18, eight more parks:** stages held up (Teiuș 91%), but MWp was biased low on new dense parks. Fix adopted: `zone_min_ha` 10.
- **Overnight ON1–ON6:**
  - ON1: mask window from the modules date with a 6-scene floor.
  - ON2: a bug that dropped the second tile of every date. Lazuri's mask covered only part of the park.
  - ON3: every park with a public MWp calibrates, except known mask misses.
  - ON6: per-tile masks, keeping the larger.

  MWp error 42.1% → **24.3%**, inside 1 → 5 of 11.
- **P23, fresh parks:** found from press and checked on images, scored once: Răscăeți +2.6% and Mihăilești −1.4%.
- **P24, density stays on quantiles:** a size-based density (P21a) looked better in-sample, 24.3% → 19.7%. But it put only 2 of 21 OSM test parks inside, against 11 of 21, so it was reverted (decision `docs/decizii/2026-12-11_mwp-densitate-cuartile.md`).

### Tried and rejected, and what each taught us
Each was rejected under its own pre-written rule. The code stays on local branches.

| Idea | Result | Lesson |
|---|---|---|
| Radar year-over-year gate on clearings (P19) | Stage 80 → 77%; killed real clearings at Ișalnița and Titu | Radar change on farmland is ploughing and moisture, not works. |
| Panel detector per 3-month window for modules (P20) | Lazuri still not built; ~22 min per park | Windows mix the build ramp into the plateau. |
| Density from mask size (P21a) | In-sample 19.7%, but OSM test 2/21 inside | A fit on 11 parks overfits; check on parks not used to choose. |
| In-mask indices as density proxy (P21b) | No correlation | 10 m pixels don't see row spacing. |
| Monthly P16 composites for modules / built (P25) | Current stage 14 → 11/15 | One composite per month is too noisy; summer-only training breaks in other years. |
| Drought reference from forest (ON5) or grassland (P26) | Ring drop 8% / 18% vs the 25% rule | Grassland does track drought; a relative rule is parked for fresh parks. |
| Retraining P16 on multi-year samples (P27) | False panels up (Lazuri 5.2 ha in 2023) | The pixel classifier has hit its ceiling. |
| Other clearing picks (ON4), per-orbit votes, ratios in the 4-class model, Apr–Oct OSM samples | Each lost on its rule | See LOG. |

---

## 8. Known limits

- **Small samples.** 15 scored parks, 9 with monthly ground truth, all in-sample now. Out-of-sample: Giurgiu, the P18 group (partly) and 2 P23 parks. Out-of-sample error estimates rest on very few parks.
- **10 m pixels.** They can't resolve row spacing or tracker rows. Hence MWp as an interval, and the misses on Titu and Teiuș (trackers) and Văcărești and Călugăreni (wide rows).
- **Clearing dates run early** on dry summers and rotated fields, despite the lasting rule.
- **Thin haze can pass Cloud Score+** at 0.60. Single dips are absorbed by needing 2 hits.
- **Ground-truth questions are open** (P22, sent to the validation team): Teiuș 60.2 looks like AC (press: 69 MWp DC); is Călugăreni's 63 MW AC or DC; which park is at the Ariceștii outline; does Titu's 54.28 MWp cover one block or more.
- **Masks and caches are not in git.** A new machine rebuilds them with the commands in `README.md` (about 10 min per park).

---

## 9. Next (v2, after the hand-in)

- **Score once:** record the validation team's answers, then score 2–3 more untouched parks once on the frozen pipeline (P23 needs 5).
- **Parked rule:** the relative drought rule (P26), tested on fresh parks only. It ignores a clearing hit when the grassland ring around the park dropped at least as much as the park.
- **The real next step is the detector, not more rules.** Options are 2D spatial segmentation on Sentinel-2 patches (e.g. a U-Net), or Earth observation foundation embeddings (AlphaEarth, Clay, Prithvi) with a small head. Either way it would be trained leave-one-park-out and scored once on untouched parks (BACKLOG "Later").

---

## 10. Reproducing v1

From `pipeline/`, with `EE_PROJECT` set and `earthengine authenticate` done. The full table is in `README.md`.

```
python -m pytest -q                                   # 109 offline tests
python -m src.extract --site <id> --refresh           # time series
python -m src.changezone --site <id>                  # change zone, then extract again
python -m src.osmpanels sample --park <osm id>        # P16 samples (each train park), --hand <id> (each labelled park)
python -m src.osmpanels mask --site <id>              # P16 panel mask (+ --without <scored> for calibration masks)
python -m src.timelapse --site <id>                   # GIF
python -m src.run --site <id>                         # outputs/<id>.json
python -m checks.check_run                            # score vs ground truth
```

Run one park per command on a low-memory machine. Each step caches its result under `data/`, so re-runs are cheap.
