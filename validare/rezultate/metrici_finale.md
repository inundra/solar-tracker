# Metricile MWitness

**Issue:** #42 · **Stare:** 9 decembrie 2026, codul și parametrii înghețați la `8d89bfc` (amprenta parametrilor `d4a0c7efa73a`). Se înlocuiește cu rularea finală (#41) dacă aceasta se face înainte de predare.

## De unde vin cifrele

- Comanda: `python -m checks.check_run` în `pipeline/`, comparat cu `validare/parcuri.csv` și `validare/stadii_lunare.csv` (36 de luni pe parc, ianuarie 2024 – decembrie 2026). Legătura între id-uri: `pipeline/checks/parc_ids.yaml`.
- Cele 6 parcuri: toate re-extrase cu clasificatorul antrenat pe toate cele 6 seturi de etichete, deci cifrele sunt consistente între ele (`pipeline/LOG.md`, „2026-12-09 · P12b”; tabelul local `pipeline/data/check_runs/2026-12-09_31aafc8.md`).
- Parcul nevăzut: Giurgiu (GR-003), adăugat după înghețare și scorat o singură dată, fără nicio ajustare după scor (`pipeline/LOG.md`, „2026-12-09 · P17”; tabelul local `2026-12-09_8d89bfc-dirty.md`).
- Leave-one-park-out: clasificatorul de pixeli și densitatea MWp/ha pentru fiecare parc au fost antrenate fără acel parc.

## Tabelul

| Parc | `parc_id` | Rol | Etapa corectă pe lună | MWp: interval față de raportat |
|---|---|---|---|---|
| Tismana 1 | GJ-001 | TRACK | 59% (se termină pe `nesigur`, fără defrișare datată) | – (fără module încă) |
| Tismana 2 | GJ-002 | TRACK | 97% | – |
| Rovinari | GJ-003 | TRACK | 84% | – |
| Ișalnița | DJ-001 | TRACK | 85% | −95% față de 90 |
| Văcărești | DB-002 | CHECK | 71% | 138,2–288,0 față de 126 (în afară, +69% la mijloc) |
| Titu (parcul de demo) | DB-001 | CHECK | 91% | 21,5–43,8 față de 54,28 (în afară, −40% la mijloc) |
| **Media celor 6** | | | **81%** | **0 din 3 parcuri construite în interval; eroare medie 68%** |
| **Giurgiu (nevăzut)** | GR-003 | CHECK | **65%** | **47,4–96,5 față de 52: în interval (+38% la mijloc)** |

Datele, ca eroare medie în valoare absolută:

- defrișarea: **107 zile** pe cele 5 parcuri unde e datată (Titu +2 zile); Giurgiu −205 zile;
- modulele: **220 de zile** pe cele 3 parcuri cu module (Titu +232, Văcărești +278); Giurgiu +95 zile.

Eroarea negativă înseamnă că pipeline-ul a datat evenimentul mai devreme decât setul de adevăr.

IoU-ul panourilor față de `proiecte_cartate/` nu a fost calculat: comparația cu poligoanele nu e încă în `check_run`.

## Pentru slide-ul din pitch (#51)

- **81%** din luni cu etapa corectă pe cele 6 parcuri (optimist: regulile au fost alese pe aceleași parcuri).
- **65%** pe un parc nevăzut (Giurgiu), iar MWp-ul lui real (52) cade în intervalul nostru.
- MWp rămâne interval și e principalul lucru de îmbunătățit (P16, un detector de panouri antrenat pe alte parcuri).

## Ce trebuie spus deschis

- **Cifrele pe cele 6 parcuri sunt în eșantion.** Pragurile (P12d, P12g) au fost alese după ce am văzut scorurile pe aceste parcuri. Cifra curată e Giurgiu: un singur parc, deci un ordin de mărime, nu o cifră precisă.
- **Titu și Văcărești nu au fost etichetate „orb”:** cine a pus datele de etapă în `pipeline/labels/stage_dates.yaml` văzuse deja setul de adevăr.
- **Cifrele s-au mișcat mult cu un singur parc etichetat în plus** (89% → 81% după etichetele Rovinari): sunt instabile.
- **Titu, parcul de demo:** etapa e corectă în 91% din luni, dar data modulelor iese cu 232 de zile prea târziu. Demo-ul arată setul de adevăr verificat de echipă, nu ieșirea pipeline-ului.
