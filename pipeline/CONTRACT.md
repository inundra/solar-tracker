# Pipeline output contract (PROPOSAL: needs OK from Backend and Validation teams)

One JSON file per site: `outputs/<site_id>.json`, UTF-8. Backend imports it into PostGIS; validation compares it against `validare/proiecte_cartate/`.

```json
{
  "site_id": "tismana_1",
  "atr_id": null,
  "role": "TRACK",
  "generated_at": "2026-11-20T10:00:00Z",
  "provenance": {
    "git_commit": "abc1234",
    "params_hash": "sha1 of config/params.yaml",
    "collections": ["COPERNICUS/S2_SR_HARMONIZED", "GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED", "COPERNICUS/S1_GRD"],
    "date_range": ["2022-01-01", "2026-11-20"],
    "held_out": true,
    "classifier_trained_on": ["titu", "vacaresti"],
    "density_mwp_per_ha": [0.82, 1.15],
    "density_train_parks": ["titu", "vacaresti"]
  },
  "current_stage": "în construcție",
  "clearing_date": {"from": "2025-03-04", "to": "2025-03-19"},
  "modules_date":  {"from": "2025-09-10", "to": "2025-10-02"},
  "mwp": {"low": 42.0, "high": 51.0},
  "mwac": {"low": 33.0, "high": 44.0},
  "panel_area_ha": 61.2,
  "stage_series": [
    {"date": "2025-03-19", "stage": "în construcție", "evidence_ids": ["e12"]}
  ],
  "evidence": [
    {
      "id": "e12",
      "claim": "clearing",
      "image_date": "2025-03-19",
      "product": "COPERNICUS/S2_SR_HARMONIZED",
      "image_id": "20250319T092031_20250319T092611_T34TFQ",
      "tile": "T34TFQ",
      "clear_frac": 0.97,
      "values": {"frac_vegetation": 0.08, "frac_bare": 0.81, "frac_panel": 0.0, "frac_other": 0.11, "ndvi": 0.12}
    }
  ],
  "timelapse": null
}
```

Rules:
- Machine-checkable schema: `CONTRACT.schema.json`; `src/run.py` validates every output against it before writing.
- `stage_series` has one entry per stage **change** (stage is a step function between entries). Each entry cites every scene on its date plus, for a known stage, the clear S2 observation(s) behind it. A `nesigur` entry means "too few clear S2 obs in the window and no decisive S1 change", not that the cited (often cloudy) scene caused it.
- `evidence.claim` ∈ `stage`, `clearing`, `modules`. `values` keys are the pipeline's columns: S2 `frac_vegetation`, `frac_bare`, `frac_panel`, `frac_other` (share of clear AOI pixels), `ndvi`, `ndbi`, `bsi`; S1 `vv_lr`, `vh_lr` (dB log-ratio vs baseline), `vv_db`, `vh_db`, `cover_frac`. S1 rows have `tile` and `clear_frac` null. Missing values are left out.
- `provenance.classifier_trained_on` / `density_train_parks`: the parks each fitted part was trained on (never this park when `held_out` is true). `density_mwp_per_ha`: [low, high] used for `mwp`; null with `mwp` when no density could be fitted. `density_train_parks` can name calibration-only parks (role `CALIB` in `config/sites.yaml`: public MWp, no output of their own), so not every id there has an output to join on (since 2026-12-08).
- `mwp` interval: **How often it contains the true value** (2026-12-11): 11 of 21 OSM test parks (52%; 7 of 11, 64%, among parks ≥ 20 MW; MW tags, AC/DC mixed), 5 of 11 scored parks (in-sample) and both fresh parks scored once (Răscăeți +2.6%, Mihăilești −1.4%); the typical error of its midpoint is ~31% on the OSM parks (median over the 21) and 24% on the scored parks (mean over the 11). Read it as a plausible range, not a confidence interval.
- `panel_area_ha` (since 2026-12-08): ha of AOI pixels the P16 detector calls panel (since 2026-12-10) in ≥ half of their clear Apr–Oct scenes over the last 12 months (`src/panelmask.py`), not a per-scene fraction. `mwp`, `mwac`, `panel_area_ha`: null when unknown (no classifier, fewer than `panel_mask.min_obs` matched scenes, or no calibration park). `timelapse`: path of the monthly time-lapse GIF relative to `pipeline/` (`python -m src.timelapse`; local and gitignored, not served to backend yet), null when none was made for this park.
- `stage` ∈ `neînceput`, `în construcție`, `construit`, `nesigur`.
- Dates are intervals; `null` when the event hasn't happened.
- Geometry is not duplicated here; backend owns site geometry (`amplasamente`) and joins on `site_id` / `atr_id`.
- `held_out: true` means the fitted parts (classifier, density factor) did not see this park.
- Breaking changes: bump a `"schema_version"` field and tell both teams.
