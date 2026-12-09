# Satellite Pipeline (MWitness)

**Owner:** Satellite Pipeline team

Turns Sentinel imagery into a dated construction record for each solar / BESS project. Deadline: **11 Dec 2026**.

- **Sources:** Sentinel-2 (optical) and Sentinel-1 (radar, for cloudy periods).
- **Platform:** Google Earth Engine; openEO / CDSE is the fallback only (no Cloud Score+ there).
- **Cloud mask:** Cloud Score+ (`cs_cdf ≥ 0.60`).
- **Outputs per project:** stage per date (`neînceput`, `în construcție`, `construit`, `nesigur`; exact strings, used by the backend), clearing date, modules-appear date, MWp and MWac as intervals estimated from panel area, and an evidence log (image date, product, tile, clear fraction). Format: `CONTRACT.md`.
- **Study areas** (6 parks, `config/sites.yaml`):
  - TRACK (under construction, follow progress): Tismana 1, Tismana 2, Rovinari (Gorj), Ișalnița (Dolj)
  - CHECK (finished, verify the model): Văcărești, Titu (Dâmbovița)

Keys and auth files (Earth Engine, openEO) never go into the repo.

## Layout

```
pipeline/
├── README.md        ← you are here
├── CLAUDE.md        ← agent brief: mission, hard rules, architecture, EE gotchas
├── BACKLOG.md       ← ordered tasks with "done when", weeks 2–5
├── CONTRACT.md      ← output schema the backend and validation teams consume
├── APPROACH.md      ← living doc: current approach, why, status, results
├── LOG.md           ← append-only work log, newest first
├── requirements.txt
├── config/
│   ├── sites.yaml          ← the 6 park AOIs (hand-drawn) and roles
│   ├── sites.example.yaml  ← template
│   └── params.yaml         ← every threshold in one place
├── src/             ← reusable code (extraction, classification, stage, MWp, evidence, CLI)
├── tests/           ← pytest; Earth Engine tests behind marker `ee`
├── notebooks/       ← exploration and prototypes only; clear outputs before commit
├── data/            ← cache, run logs, time-lapses (gitignored)
├── outputs/         ← per-site JSON results (gitignored)
└── .claude/         ← agent settings, reviewer subagent, /pipeline-task and /check-run skills
```

## Setup (once per machine)

1. `python -m venv .venv; .venv\Scripts\activate; pip install -r pipeline\requirements.txt`
2. A Google Cloud project with the Earth Engine API enabled and registered for noncommercial use.
3. `earthengine authenticate` (opens a browser; credentials land in `~/.config/earthengine/`, outside the repo).
4. `setx EE_PROJECT "<your-gcp-project-id>"`, then open a new terminal.

## Run

```
python -m pytest -q                       # offline tests
python -m pytest -q -m ee                 # Earth Engine smoke tests (needs auth)
python -m src.run --site tismana_1 --dry  # set up and log, no data
python -m src.run --site <id> [--refresh]
```

On macOS / Linux use `source .venv/bin/activate` and `export EE_PROJECT=<your-gcp-project-id>` in the setup steps above.

### One park from scratch

All commands from `pipeline/`. Each one caches what it makes under `data/`, so a re-run is cheap. Site ids are in `config/sites.yaml` (`tismana_1`, `tismana_2`, `rovinari`, `isalnita`, `vacaresti`, `titu`; `ratesti`, `studina`, `ciorani` are calibration-only and get no output).

| # | Command | Makes | Time (one park) |
|---|---|---|---|
| 1 | `python -m src.labels` | progress of the hand-drawn training points (`labels/<site>.geojson`) | seconds |
| 2 | `python -m src.classify` | confusion matrix per held-out park, in the log | ~1 min |
| 3 | `python -m src.extract --site <id> --refresh` | S2 + S1 time series with `frac_*` class shares: `data/timeseries/<id>.csv` | 1–3 min |
| 4 | `python -m src.panelmask --all` | annual panel mask and panel ha for every park (MWp calibration needs all of them): `data/panelmask/` | a few min |
| 5 | `python -m src.timelapse --site <id>` | monthly time-lapse: `data/timelapse/<id>.gif` | ~1 min |
| 6 | `python -m src.run --site <id>` | the result: `outputs/<id>.json`, checked against `CONTRACT.schema.json` | seconds (from cache) |
| 7 | `python -m checks.check_run` | metric table against `validare/` (stage accuracy, date error, MWp error) | seconds |

Run logs are in `data/logs/`. If step 3 says the cache was made with other labelled parks, re-run it with `--refresh`.

## Output fields (`outputs/<site_id>.json`)

The full contract, with an example, is `CONTRACT.md`; the machine check is `CONTRACT.schema.json`. What each field means:

| Field | Meaning |
|---|---|
| `site_id` | park id from `config/sites.yaml`; backend joins on it (`validare/` ids via `checks/parc_ids.yaml`) |
| `atr_id` | linked ATR, when the pipeline knows it; usually `null` (backend does the linking) |
| `role` | `TRACK` (under construction, followed) or `CHECK` (finished, used to verify the model) |
| `generated_at` | UTC time the file was written |
| `provenance.git_commit` | commit of the code that made the file (`-dirty` if there were uncommitted changes) |
| `provenance.params_hash` | hash of `config/params.yaml`; same hash = same thresholds |
| `provenance.collections` | Earth Engine collections read (Sentinel-2 SR, Cloud Score+, Sentinel-1 GRD) |
| `provenance.date_range` | first and last date searched for images |
| `provenance.held_out` | `true` = this park was **not** used to train the classifier or the MWp density, so its result is a fair test |
| `provenance.classifier_trained_on` | parks whose training points the pixel classifier used |
| `provenance.density_mwp_per_ha` | [low, high] MWp per ha of panel used for `mwp`; `null` when no density could be fitted |
| `provenance.density_train_parks` | parks the density came from (may include calibration-only parks) |
| `current_stage` | stage today: `neînceput` (not started), `în construcție` (works visible), `construit` (built), `nesigur` (too few clear images to decide) |
| `clearing_date` | `{from, to}`: interval for the land clearing. `from` = last clear image before the change (`null` if none), `to` = image that confirmed it. `null` if not seen |
| `modules_date` | `{from, to}`: same, for the panels appearing; `null` if not seen |
| `mwp` | `{low, high}`: estimated DC power in MWp, always an interval (decision `docs/decizii/2026-12-08_mwp-interval.md`); `null` when unknown or when no `modules_date` was found |
| `mwac` | `{low, high}`: `mwp` divided by the DC/AC ratio range in `params.yaml` |
| `panel_area_ha` | ha of 10 m pixels classed as panel in at least half of their clear Apr–Oct scenes over the last 12 months |
| `stage_series[]` | one entry per stage **change**: `date` it starts, `stage`, and `evidence_ids` that back it; the stage holds until the next entry |
| `evidence[].id` | id cited from `stage_series` |
| `evidence[].claim` | what the image supports: `stage`, `clearing` or `modules` |
| `evidence[].image_date` | acquisition date of the image |
| `evidence[].product`, `image_id`, `tile` | Earth Engine collection, scene id and Sentinel-2 tile, so anyone can open the same image |
| `evidence[].clear_frac` | share of the park outline that was cloud-free in that scene (Cloud Score+ `cs_cdf ≥ 0.60`); `null` for Sentinel-1 |
| `evidence[].values` | numbers the decision used: `frac_vegetation`, `frac_bare`, `frac_panel`, `frac_other` (share of clear pixels per class), `ndvi`, `ndbi`, `bsi`; for Sentinel-1 `vv_db`, `vh_db`, `vv_lr`, `vh_lr` (dB change vs the baseline), `cover_frac` |
| `timelapse` | path of the GIF relative to `pipeline/`, or `null` if it was not made |

## Working with the Claude agent

Start Claude Code **from `solar-tracker/pipeline/`** (not the repo root). That way `CLAUDE.md` and `.claude/` load automatically, and edits outside `pipeline/` (validare, backend, business) need your approval, which matches the team rule that other folders go through PR review.

| You type | What happens |
|---|---|
| `/pipeline-task` | Agent picks the next open item in `BACKLOG.md`, does it test-first, runs on one park, gets a review from the reviewer subagent, commits, asks before pushing. |
| `/pipeline-task P4` | Same, for a specific item. |
| `/check-run` | Leave-one-park-out on all 6 parks; prints the metric table (stage accuracy, date error, MWp error vs ±8%). |

## Keeping track: what's done and why

| Where | What | Updated when |
|---|---|---|
| `APPROACH.md` | The approach **right now**: each step, how, why, status; current results; limits; open questions; rejected alternatives | Every task that changes what or why; every `/check-run` |
| `LOG.md` | History: dated entries (done / why / result / not checked / next / commit), never rewritten | Every task, check-run, notable finding |
| `data/logs/*.log` | Run logs: params hash, scenes, clear obs, each stage decision with evidence ID (gitignored) | Every pipeline run |

The agent must update these (Definition of done in `CLAUDE.md`), and the reviewer subagent blocks commits that skip them. To catch up after a week away: read `APPROACH.md`, then the top of `LOG.md`.

## The workflow in one picture

```
 sites.yaml ─► EE extract (S2+CS+, S1) ─► per-site time series CSV (cached, gitignored)
                                              │
                    pure Python, unit-tested ◄┘
                    ├─ stage.py  → stage per date + clearing / modules dates
                    ├─ mwp.py    → MWp interval, MWac interval
                    └─ evidence.py → evidence log rows
                                              │
                                              ▼
                           outputs/*.json per CONTRACT.md ─► backend (DB) + validare (metrics)
```

The key design choice: **Earth Engine only extracts numbers; all decisions (stage, dates, MWp) are pure Python over a cached CSV.** That keeps the logic testable offline, fast to iterate, and cheap on EE quota.

## Open team decisions

Tracked in `APPROACH.md` § 5 (Open questions). The agent stops and asks on any of them.
