# v2 monthly stage model (P28)

Experiment on top of v1. v1 (`src/`) is unchanged. See `LOG.md` entry P28 for the rule and the result.

| Step | Command (in `pipeline/`) | Output |
|---|---|---|
| Extract per-scene features from AWS `sentinel-cogs` (no Earth Engine, ~3 min/park) | `python experiments/v2_monthly/extract_aws.py titu vacaresti ...` | `data/v2_aws/<site>.csv` |
| Contact sheet for blind labelling | `python experiments/v2_monthly/contact_sheet.py <site>` | `data/v2_aws/sheets/<site>.png` |
| Choose the design on training labels only | `cd experiments/v2_monthly && python dev_grid.py` | printed |
| Score once against ground truth | `python -m checks.check_v2` | `data/check_runs/v2_score.md`, `v2_months.csv` |

Needs `rasterio shapely pyproj mgrs scikit-learn pandas pyyaml pillow`.

Labels: `labels/stage_dates.yaml` (pipeline) + `stage_dates_v2.yaml` (10 parks without ground truth, labelled blind).
Nothing here reads `../validare/`; only `checks/check_v2.py` does.
