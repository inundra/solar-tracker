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
3. **Cell 2** lists the clearest scene per month, newest first, for the last 15 months. For older scenes (needed for Tismana 1/2 and Rovinari, see "Which scenes" below) change `n=15` to `n=60` in that cell to list every month since 2022.
4. **Cell 3:** set `SCENE` to the row you picked and run it: `scenes.iloc[k]`, or by date `scenes[scenes.date == "2025-04-12"].iloc[0]`.
5. **Cell 4** shows the map with the park outline in yellow. Choose a class with the buttons, then click pixels:

   | Class | Click on | Parks |
   |---|---|---|
   | `panel` | solid inside of the panel rows (blue-grey) | **only** Titu, Văcărești, Ișalnița |
   | `bare` | bare soil, levelled ground, gravel | all |
   | `vegetation` | crops, grass, trees | all |
   | `other` | roads, roofs, water, concrete | all |

6. Press **Save** often; nothing is written to disk until you do. **Undo last** removes only the latest point; to remove points from the middle, ask the pipeline owner.
7. The status line shows the counts and what is still missing. Then re-run cells 3–4 with the next scene (see below) and add more points.

## The yellow outline

The outline is the park (fence) plus a ~200 m margin, so most of it is fields and roads: that is intended and gives you `bare` / `vegetation` / `other` points. **All of the park's panel rows must be inside it.** If you see the park's own panel rows sticking out, stop and tell the pipeline owner where: the outline gets redrawn before labelling continues (it sets the panel area and so the MWp).

## What to click

| Class | Click on | Avoid |
|---|---|---|
| `panel` | middle of the dark grey / near-black panel rows | row edges; **bright light-blue roofs** (farm buildings with rooftop panels: not the park, skip them entirely) |
| `bare` | clearly brown soil: ploughed fields, levelled construction ground, gravel | summer stubble or sparse weeds that still look greenish |
| `vegetation` | crops, grass, trees, spread over many fields | field edges |
| `other` | wide asphalt roads, roofs, yards, concrete, water: surfaces **wider than ~20 m** | lanes between panel rows and narrow farm tracks (a 10 m pixel there is mostly panels or grass); rooftop-panel buildings |

- **Label what this image shows, not what you know is there.** If the panels are not built yet in that scene, the pixel is not `panel`.
- **Not sure what a pixel is? Skip it.** A wrong label hurts more than a missing one. Click the middle of large uniform areas, 2–3 pixels away from any edge. Zooming past ~16 only enlarges the pixels; zoom out for context. Google Maps satellite view helps to identify a place, but click it only if it looks the same in your Sentinel-2 scene.
- **Spread points** over the whole park, and over different surfaces: not 50 on one road or in one corner (several clicks on the same 10 m pixel count as one).
- **Stay inside the yellow outline.** Points outside are saved but not counted.
- **Never copy from `validare/`.** Ground truth is only for checking the model, never for training it (CLAUDE.md hard rule 1).

## Which scenes

The classifier runs on every clear scene since 2022, in every season, so label on **2–3 scenes per park** and split each class's points over them (for example 30 on the main scene, 20 on the second).

| Scene | What it adds |
|---|---|
| Summer (June–August): main scene | clear `vegetation`, `panel`, `other` |
| Spring (March–May) | real `bare`: ploughed fields, levelled ground |
| Autumn (September–October), optional | stubble and harvested fields, so they aren't read as `bare` or `panel` |

Avoid winter scenes (dark, low sun, sometimes snow; there is no snow class) and hazy ones.

Per park:
- **Titu, Văcărești:** `panel` only on scenes after the panels were built (Titu: 2026).
- **Ișalnița:** `panel` only where panels are already up in that scene; the levelled ground is good `bare`.
- **Tismana 1, Tismana 2, Rovinari:** one recent scene (2026, levelling works: lots of `bare`) and one from before the works (2023–2024, mostly `vegetation`). Use `n=60` in cell 2 to reach those years.

## Order and time

Do **Titu, then Văcărești** first: they calibrate MWp and carry panels. Then Ișalnița, then the three Gorj parks (bare, vegetation, other only). Each park takes roughly 1–2 hours.

## Check and hand in

```
../.venv/Scripts/python -m src.labels        # counts per park; "missing" should reach none
git switch -c pipeline/labels-<park>
git add labels/<park>.geojson && git commit -m "pipeline: training labels for <park> (P5)"
```

Before committing, ask the pipeline owner for a quick check: they sample what the satellite sees at each point and send back a map, flagging points that don't match their class (rooftop panels, narrow lanes, green "bare").

Push the branch and tell the pipeline owner. Next steps after labels: `python -m src.classify`, `python -m src.extract --all --refresh`, `python -m src.run --site <park>`, then `python -m checks.check_run --run`.
