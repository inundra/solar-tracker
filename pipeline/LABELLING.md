# Drawing training labels (backlog P5)

**What you're making:** about 50 clicked points per class per park, each saying what one 10 m Sentinel-2 pixel shows. The classifier (P6) learns from them. Points are saved to `labels/<park>.geojson`, which is committed.

## One-time setup (per person)

1. Get the repo and install:
   ```
   git clone <repo> && cd solar-tracker/pipeline     # or: git pull on main
   python -m venv ../.venv
   ../.venv/Scripts/pip install -r requirements.txt
   ```
2. Earth Engine sign-in. `earthengine authenticate` is blocked by Google ("This app is blocked"), so use:
   ```
   gcloud auth application-default login
   ```
   If an old `~/.config/earthengine/credentials` file exists, rename it (for example to `credentials.old`), or Earth Engine keeps using it.
   Then set **your own** Earth Engine Cloud project and open a new terminal:
   ```
   setx EE_PROJECT <your-ee-project>
   ```
3. Build the scene list for each park you will label (only if `data/timeseries/<park>.csv` is missing; `data/` is not in git). A few minutes per park:
   ```
   ../.venv/Scripts/python -m src.extract --site titu
   ```

## Drawing

1. From `pipeline/`, start JupyterLab and open `notebooks/p5_draw_labels.ipynb` in the browser tab it opens:
   ```
   ..\.venv\Scripts\python.exe -m jupyterlab
   ```
   Use `python -m jupyterlab`, not `jupyter-lab.exe`: the `.exe` launchers keep the path the venv was created at and silently do nothing if the venv was moved. Leave the terminal open while you work.
2. **Cell 1:** set `SITE = "titu"` (or `vacaresti`, `isalnita`, `tismana_1`, `tismana_2`, `rovinari`) and run it.
3. **Cell 2** lists the clearest scene per month, newest first. **Pick a summer scene** (June–August); November scenes are too dark.
4. **Cell 3:** set `SCENE = scenes.iloc[k]` to the row you picked and run it.
5. **Cell 4** shows the map with the park outline in yellow. Choose a class with the buttons, then click pixels:

   | Class | Click on | Parks |
   |---|---|---|
   | `panel` | solid inside of the panel rows (blue-grey) | **only** Titu, Văcărești, Ișalnița |
   | `bare` | bare soil, levelled ground, gravel | all |
   | `vegetation` | crops, grass, trees | all |
   | `other` | roads, roofs, water, concrete | all |

6. Press **Save** often; nothing is written to disk until you do. **Undo last** removes the latest point.
7. The status line shows the counts and what is still missing. Re-run cells 3–4 with a second scene (for example late autumn) and add more points, so the classifier sees the seasons.

## Rules that matter

- **Label what this image shows, not what you know is there.** If the panels are not built yet in that scene, the pixel is not `panel`.
- **Skip mixed pixels** at edges (array/field border, road edge). When in doubt, don't click.
- **Stay inside the yellow outline.** Points outside are saved but not counted.
- **Spread points** over the whole park, not 50 in one corner.
- **Never copy from `validare/`.** Ground truth is only for checking the model, never for training it (CLAUDE.md hard rule 1).

## Order and time

Do **Titu, then Văcărești** first: they calibrate MWp and carry panels. Then Ișalnița, then the three Gorj parks (bare, vegetation, other only). Each park takes roughly 1–2 hours.

## Check and hand in

```
../.venv/Scripts/python -m src.labels        # counts per park; "missing" should reach none
git switch -c pipeline/labels-<park>
git add labels/<park>.geojson && git commit -m "pipeline: training labels for <park> (P5)"
```

Push the branch and tell the pipeline owner. Next steps after labels: `python -m src.classify`, `python -m src.extract --all --refresh`, `python -m src.run --site <park>`, then `python -m checks.check_run --run`.
