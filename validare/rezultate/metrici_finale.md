# Metricile MWitness pe cele 6 parcuri

**Issue:** #42 · **Stare:** versiunea din 9 decembrie 2026, din ultima rulare de verificare a pipeline-ului. Se înlocuiește cu rularea finală (#41) dacă aceasta se face înainte de predare.

## De unde vin cifrele

- Comanda: `python -m checks.check_run` în `pipeline/`, pe seriile din cache, comparat cu `validare/parcuri.csv` și `validare/stadii_lunare.csv` (36 de luni pe parc, ianuarie 2024 – decembrie 2026). Legătura între id-uri: `pipeline/checks/parc_ids.yaml`.
- Commit: `88bf455` cu modificări locale (tabelul `pipeline/data/check_runs/2026-12-09_88bf455-dirty.md`, local, nu e în repo). Intrarea din `pipeline/LOG.md`: „2026-12-09 · P12g”.
- Leave-one-park-out: clasificatorul de pixeli și densitatea MWp/ha pentru fiecare parc au fost antrenate fără acel parc.

## Tabelul

| Parc | `parc_id` | Rol | Etapa corectă pe lună | Eroare defrișare | Eroare module | MWp: interval față de raportat |
|---|---|---|---|---|---|---|
| Tismana 1 | GJ-001 | TRACK | 100% | −36 zile | – (fără module încă) | – |
| Tismana 2 | GJ-002 | TRACK | 97% | −76 zile | – | – |
| Rovinari | GJ-003 | TRACK | 84% | −246 zile | – | – |
| Ișalnița | DJ-001 | TRACK | 97% | −17 zile | ~+105 zile | 3,5–4,7 față de 90 (−95%) |
| Văcărești | DB-002 | CHECK | 63% | −228 zile | ~+108 zile | 126–169 față de 126 (în interval, +17% la mijloc) |
| Titu (parcul de test) | DB-001 | CHECK | 91% | +2 zile | +5 zile | 20,5–27,8 față de 54,28 (−55%) |
| **Media** | | | **89%** | **101 zile** (în valoare absolută) | **73 de zile** | **eroare medie 56%; 1 din 3 parcuri în interval** |

Eroarea negativă înseamnă că pipeline-ul a datat evenimentul mai devreme decât setul de adevăr.

IoU-ul panourilor față de `proiecte_cartate/` nu a fost calculat în rularea de verificare: masca de panouri e pe pixel, dar comparația cu poligoanele nu e încă în `check_run`. Rămâne de făcut.

## Pentru slide-ul din pitch (#51)

- **89%** din luni cu etapa corectă, pe 6 parcuri (optimist: regulile au fost alese pe aceleași parcuri).
- Defrișarea datată în medie la **~3 luni** de adevăr, modulele la **~2,5 luni**.
- Titu, parcul de demo: etapa corectă în **91%** din luni, modulele la **5 zile** de adevăr.
- MWp: doar **1 din 3** parcuri construite în interval; la 10 m clasificatorul subestimează panourile, deci MWp rămâne interval și e principalul lucru de îmbunătățit (P16).

## Ce trebuie spus deschis

- **Cifrele sunt în eșantion.** Pragurile (P12d, P12g) au fost alese după ce am văzut scorurile pe aceste 6 parcuri. Verificarea curată e un parc nou, scorat o singură dată după înghețare: Giurgiu Simtel, GR-003 (P17).
- **Titu și Văcărești nu au fost etichetate „orb”:** cine a pus datele de etapă în `pipeline/labels/stage_dates.yaml` văzuse deja setul de adevăr.
- Seriile din cache au ponderile pe clase calculate înainte de etichetele Rovinari (P12b); o re-extragere poate muta puțin cifrele.
- TRACK fără module (Tismana 1/2, Rovinari) au acuratețe mare și pentru că sunt multe luni de `teren_gol` / `santier`, ușor de prins.
