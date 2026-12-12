# Metricile MWitness la predare (pipeline v1 + modelul v2 de etapă lunară)

**Issue:** #42 · **Stare:** 11 decembrie 2026, versiunea v1 a pipeline-ului, înghețată pe `main` la commit-ul `458e29e` (amprenta parametrilor `8072bacb406b`). Înlocuiește cifrele din 9 decembrie (89%, apoi 81%), care veneau din rulări mai vechi.

## De unde vin cifrele

- Comanda: `python -m checks.check_run` în `pipeline/`. Compară ieșirile `outputs/<parc>.json` cu `validare/parcuri.csv` și `validare/stadii_lunare.csv`.
- Tabelul rulării: `pipeline/data/check_runs/2026-12-11_458e29e.md`. E local, nu e în repo, dar e inclus în arhiva predată de echipa de pipeline (`mwitness_pipeline_outputs_458e29e.zip`, 17 parcuri).
- Explicația completă, cu fiecare pas: [`pipeline/explain.md`](../../pipeline/explain.md), §5 (cum se scorează) și §6 (rezultatele).
- Clasificatorul de pixeli și densitatea MWp/ha pentru fiecare parc sunt antrenate **fără acel parc** (leave-one-park-out).

## Trei feluri de cifre

- **În eșantion:** parcurile pe care ne-am uitat când am ales regulile. Cifrele lor sunt optimiste.
- **Parcuri noi, scorate o singură dată:** adăugate după înghețarea regulilor. Acestea sunt cifrele cinstite.
- **Testul MWp pe 21 de parcuri OSM:** parcuri nefolosite nicăieri la antrenare. Puterea lor vine din etichetele OpenStreetMap, care amestecă MWac și MWp.

## Tabelul

| Ce măsurăm | Rezultat | Fel |
|---|---|---|
| Etapa corectă pe lună, media pe cele 9 parcuri cu etape lunare | **80%** (Tismana 2 97%, Teiuș 91%, Titu 88%, Ișalnița 85%, Rovinari 84%, Văcărești 77%, Giurgiu 71%, Stâlpu 2 71%, Tismana 1 59%) | în eșantion |
| Etapa corectă pe Giurgiu, prima scorare după înghețare (P17) | **65%** | parc nou, o singură dată |
| Etapa de azi corectă | **14 din 15** parcuri (Lazuri apare „în construcție”, dar e construit) | în eșantion |
| Eroarea medie la data defrișării | **189 de zile**, de obicei prea devreme | în eșantion |
| Eroarea medie la data panourilor | **105 zile**, de obicei prea târziu (Titu +250, Ișalnița +150) | în eșantion |
| MWp: valoarea raportată cade în interval | **5 din 11** parcuri; eroarea medie a mijlocului intervalului e 24% | în eșantion |
| MWp pe parcuri noi | Răscăeți +2,6%, Mihăilești −1,4%, amândouă în interval | parcuri noi, doar 2 |
| MWp pe 21 de parcuri OSM | **11 din 21** în interval (52%); 7 din 11 la parcurile ≥ 20 MW; eroare mediană 31% | parcuri noi, etichete zgomotoase |

## Modelul v2 de etapă lunară (12 decembrie)

Etapa lună de lună are acum un model separat, v2: un ansamblu de 6 Random Forest pe trăsăturile lunare Sentinel-2 ale parcului, plus un decodor care nu lasă etapa să meargă înapoi (teren gol → în construcție → construit). Data defrișării, data panourilor și MWp rămân cele din v1.

- Cod și rezultate: PR #91 (ramura `claude/project-thread-1420b7`, commit `630ba3a`), `pipeline/LOG.md` P29, `v2_ens.md`, `etape_lunare_v2.csv`. PR-ul e încă deschis; site-ul citește cifrele copiate în `backend/web/app/json/model_v1.json` (cheia `v2`).
- Evaluare: leave-one-park-out imbricat (parcul scorat nu e folosit nici la antrenare, nici la alegerea parametrilor).

| Ce măsurăm | Rezultat | Fel |
|---|---|---|
| Etapa corectă pe lună, media pe cele 9 parcuri | **88%** (v1: 80%) | LOPO imbricat |
| Etapa corectă cu toleranță ±1 / ±2 luni | **91,7% / 94,4%** (aceleași predicții; etichetele puse de oameni au ± 1–2 luni, vezi `labels/stage_dates.yaml`; commit `eb1e200`, `v2_tolerance.md`) | LOPO imbricat |
| Parcuri cu ≥ 90% | **7 din 9** (Stâlpu 2 100%, Văcărești 94,3%, Rovinari 93,8%, Ișalnița 91,2%, Tismana 1 90,6%, Tismana 2 90,6%; Teiuș 82,4%, Giurgiu 76,5%, Titu 73,5%) | LOPO imbricat |
| Etapa de azi pe 6 parcuri noi, fără etape lunare | **6 din 6** (Bihor, Brașov, Glodeni, Sălaj, Satu Mare, Giurgiu 4) | parcuri noi |
| Prima scorare, înainte de reglaj (P28) | **78%**, respinsă | o singură dată |

Ce spunem cinstit despre v2:
- Reglajele au fost alese după ce am văzut scorurile imbricate, deci 88% e încă puțin optimist. Prima încercare, scorată o singură dată, a dat 78%.
- Modelul învață din lunile etichetate ale celorlalte parcuri (abatere de la regula din v1, unde învăța doar din pixeli).
- Formularea exactă: „88% din luni exact, 94% cu o toleranță de ±2 luni; peste 90% pe 7 din 9 parcuri”. Nu spunem „90%” ca medie și nici „95%”.
- La Titu v2 e mai slab decât v1 (73,5% față de 88%).

## Ce spunem la prezentare

- Etapa pe lună: modelul v2 o nimerește în **88%** din luni pe 9 parcuri, fiecare scorat fără să-l fi văzut (v1: 80% în eșantion, 65% pe Giurgiu scorat o singură dată).
- Etapa de azi e corectă la **14 din 15** parcuri.
- Datele sunt încă grosiere: defrișarea iese de obicei cu câteva luni prea devreme (rotația culturilor arată ca o defrișare), iar panourile ies prea târziu (clasificatorul le vede abia când parcul e aproape plin).
- MWp e un **interval**, nu o cifră. Cuprinde valoarea reală la aproximativ jumătate din parcuri.

## Ce **nu** mai spunem

- „89%” sau „81%”: au venit din rulări vechi, înainte de corectarea geometriei și de parcurile noi.
- „90%” ca medie: media v2 e 88%.
- „Titu: modulele la 5 zile”: în v1, la Titu, data panourilor e la +250 de zile.
- „1 din 3 parcuri în interval”: în v1 sunt 5 din 11.

## Limite pe care le spunem deschis

- Titu și Văcărești nu au fost etichetate „orb”: cine a pus datele de etapă văzuse deja setul de adevăr.
- IoU-ul panourilor față de `proiecte_cartate/` nu e calculat.
- Ieșirile pipeline-ului nu sunt în repo (sunt în arhiva predată), așa că demo-ul local nu le citește.
