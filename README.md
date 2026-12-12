# MWitness

> **English summary (for Demo Day reviewers).** MWitness is Team Inundra's project for the Rospin Satellite Data Processing Masterclass (Enterprise Software track). Romania has issued 1,432 grid connection permits (ATRs) held by 847 companies: 81.6 GW approved on paper, against about 2.5 GW connected in 2026. Every permit reserves grid capacity, the official list gives only the county, and ANRE Order 15/2026 checks paperwork only, with no site check and no public registry. MWitness uses free Sentinel-2 images to show, month by month since 2024, whether each project is not started, under construction or built, links it to the permit holder and tax ID, and gives a dated evidence report.
>
> - **Results** (model v2, nested leave-one-park-out on 9 hand-labelled parks): monthly stage correct in 88% of months exactly, 94% within ±2 months, above 90% on 7 of 9 parks; current stage correct on 6 of 6 new parks. Details: [`validare/rezultate/metrici_finale.md`](validare/rezultate/metrici_finale.md) (Romanian).
> - **Run the demo:** `python backend/demo.py`, then open <http://localhost:8000/> (Python 3 only, no database, works offline).
> - **Repo map:** `pipeline/` satellite processing and model, `backend/` permit database, API and web app, `validare/` hand-checked ground truth, `business/` market, pricing, Business Model Canvas, pitch, `docs/` architecture and decisions.
> - **Demo video:** [`business/video/inregistreaza-en.js`](business/video/inregistreaza-en.js) records the English version (1:42) from the running app. The rest of the documentation is in Romanian.

Proiectul echipei Inundra pentru Satellite Data Processing Masterclass (Rospin), track Enterprise Software, domeniul Energie și resurse naturale.

MWitness folosește imagini satelitare ca să arate care dintre proiectele solare și de stocare (BESS) aprobate în România se construiesc cu adevărat, cât de avansate sunt și ce putere reală au în MWp, legate de avizul de racordare (ATR), proprietarul și tranzacțiile fiecărui proiect.

## Problema

- România a emis 1.432 de ATR-uri, deținute de 847 de companii: 81,6 GW aprobați pe hârtie (lista Guvernului, aprilie–mai 2026), față de 2.514 MW racordați în 2026. Fiecare ATR rezervă loc în rețea, deci un aviz pe un proiect care nu se construiește blochează proiectele care chiar se construiesc.
- Registrele publice dau doar județul, fără locație, și nu spun dacă lucrările au început.
- Ordinul ANRE 15/2026 cere deținătorilor peste 1 MW să obțină autorizația de înființare în 12 luni (termen în jurul lui mai 2027, prelungibil o dată cu până la 12 luni). Testul e doar pe acte: nimeni nu verifică terenul și nu există un registru public cu stadiul lucrărilor. Detalii în [`docs/decizii/2026-11-12_ordin-anre-15-2026.md`](docs/decizii/2026-11-12_ordin-anre-15-2026.md).

Investitorii și echipele de M&A, traderii, Transelectrica și ANRE, apoi băncile nu au o sursă independentă despre ce se întâmplă pe teren. MWitness o oferă.

## Ce face

- Caută o firmă după nume sau CUI și arată toate ATR-urile ei (lista Guvernului).
- Arată parcurile pe hartă, cu câte o imagine Sentinel-2 pe lună și conturul parcului.
- Dă stadiul: `neînceput`, `în construcție`, `construit` sau `nesigur` (când imaginile nu sunt concludente), cu data defrișării și a panourilor.
- Estimează MWp din suprafața panourilor, ca interval.
- Exportă un raport de dovezi datat, cu ID-ul fiecărei imagini.

## Stare la predare (12 decembrie 2026)

| Livrabil promis | Stare | Unde |
|---|---|---|
| 1. Hartă națională: aprobat față de construit | **gata**: 1.432 de ATR-uri, 81,6 GW aprobați, 847 de companii, pe 42 de județe; 30 de parcuri verificate pe un fundal Sentinel-2 | `backend/`, [demo](docs/demo.md) |
| 2. 30 de proiecte cu pagină proprie | **gata**: 30 de parcuri în `validare/parcuri.csv`, 9 cu numărul ATR, dintre care 8 găsite în lista Guvernului; 9 verificate lună de lună (ian. 2024 – dec. 2026), restul cu o imagine de vară pe an; 7 fără loc public (știm doar comuna) | `validare/`, pagina `#parc-<id>` |
| 3. Defrișarea și panourile detectate și datate, cu `nesigur` | **gata pe 15 parcuri** (pipeline v1, înghețat la `458e29e`); precizia e în [Rezultate](#rezultate-pe-scurt); pe site, în secțiunea „Ce spune modelul” a fiecărei fișe | `pipeline/` |
| 4. Jurnalul dovezilor (data imaginii, produs, tile) | **gata**: în fiecare `outputs/<site>.json` și în raportul de dovezi din site | `pipeline/CONTRACT.md`, `backend/src/raport.py` |
| MWp din suprafața panourilor | **ca interval**, nu ca o singură cifră: ținta de ±8% nu se atinge la 10 m ([decizia](docs/decizii/2026-12-08_mwp-interval.md)) | `pipeline/src/mwp.py` |

Ce **nu** e gata: detecția pe toată țara (modelul a rulat pe 15 parcuri alese), MWp la ±8%, BESS (containerele nu se văd la 10 m), interviurile cu clienți (#17), legarea tuturor ATR-urilor de teren (lista publică dă doar județul, vezi [decizia detect-first](docs/decizii/2026-11-26_detect-first.md)). Ieșirile complete ale pipeline-ului (`outputs/*.json`, 17 parcuri) sunt în arhiva predată de echipa de pipeline, nu în repo.

Mai târziu: detector pe imagini (segmentare) în loc de pixeli singuri, MWp și stadiul pilonilor din imagini VHR plătite, numărarea containerelor BESS, Build-out Feed pentru traderi.

## Demo

Varianta rapidă, fără bază de date și fără Docker (doar Python 3, merge și fără internet), din rădăcina repo-ului:

```bash
python backend/demo.py
```

Se deschide <http://localhost:8000/>: pagina de start, harta, fișa fiecărui parc cu imaginile Sentinel-2 lună de lună și ce spune modelul, căutarea în ATR-uri (Ctrl K / ⌘K).

Varianta completă (baza + API), cu Docker Desktop pornit:

```bash
docker compose -f backend/docker-compose.yml up --build
```

apoi <http://localhost:8000/>. Pașii, scenariul de 3 minute și ce faceți dacă ceva nu merge: [`docs/demo.md`](docs/demo.md).

## Rezultate pe scurt

Versiunea predată a pipeline-ului e **v1**, înghețată pe 11 decembrie la commit-ul `458e29e`. Clasificatorul de pixeli și densitatea MWp/ha pentru fiecare parc sunt antrenate fără acel parc (leave-one-park-out). Etapa lună de lună vine din modelul **v2** (PR #91, încă deschis: ansamblu de Random Forest pe trăsături lunare + un decodor care nu lasă etapa să meargă înapoi); restul cifrelor sunt din v1. Tabelul complet, cu sursa fiecărei cifre: [`validare/rezultate/metrici_finale.md`](validare/rezultate/metrici_finale.md). Explicația lungă: [`pipeline/explain.md`](pipeline/explain.md).

| Ce măsurăm | Rezultat | De știut |
|---|---|---|
| Etapa corectă pe lună | **88%** cu modelul v2 (PR #91), media pe 9 parcuri, fiecare scorat fără să fi fost văzut; **94%** cu toleranță de ±2 luni (cât e incertitudinea etichetelor); 7 din 9 peste 90% | v1 dădea 80% în eșantion și 65% pe Giurgiu scorat o dată; reglajele v2 au fost alese după scoruri, prima scorare v2 a dat 78% |
| Etapa de azi pe parcuri noi (v2) | **6 din 6** | parcuri fără etape lunare verificate |
| Etapa de azi | corectă la **14 din 15** parcuri | Lazuri apare „în construcție”, dar e construit |
| Data defrișării | eroare medie **189 de zile**, de obicei prea devreme | rotația culturilor arată ca o defrișare |
| Data panourilor | eroare medie **105 zile**, de obicei prea târziu | clasificatorul vede panourile abia când parcul e aproape plin |
| MWp | interval care cuprinde valoarea reală la **5 din 11** parcuri, la ambele parcuri noi și la **11 din 21** parcuri OSM de test | de aceea dăm interval, nu o cifră |

Etichetele pentru Titu și Văcărești nu au fost puse „orb” (setul de adevăr fusese citit înainte); spunem asta deschis în metrici.

## Prezentarea

- Pitch deck-ul și scriptul: [`business/pitch/`](business/pitch/)
- Business Model Canvas și ipotezele rămase: [`business/bmc/`](business/bmc/)
- Video-ul demo: [`business/video/`](business/video/)
- Piața, prețul, concurența, golul legal: [`business/`](business/)
- Arhitectura și fluxul de date: [`docs/arhitectura.md`](docs/arhitectura.md)

## Zone de studiu

| Rol | Județe | Parcuri | La ce folosește |
|---|---|---|---|
| TRACK | Dolj, Gorj | Tismana, Rovinari, Ișalnița | parcuri în construcție acum: urmărim progresul |
| CHECK | Dâmbovița, Giurgiu | Văcărești, Titu | parcuri terminate, cu MWp și date cunoscute: verificăm modelul |
| CHECK, adăugate după înghețare | Giurgiu, Alba, Buzău, Dâmbovița, Satu Mare | Giurgiu (Simtel), Teiuș, Stâlpu 1 și 2, Iepurești, Ghimpați, Călugăreni, Cornățelu, Lazuri; Răscăeți și Mihăilești doar pentru MWp | parcuri scorate o dată, ca test cinstit |

Validarea se face leave-one-park-out: modelul e evaluat pe un parc pe care nu l-a văzut la antrenare.

## Date

| Sursă | Rezoluție | Revizitare | Acces | Folosit pentru |
|---|---|---|---|---|
| Sentinel-2 L2A | 10 m (RGB, NIR), 20 m (SWIR) | 2–3 zile | CDSE, Earth Engine | defrișare și module, cu date |
| Sentinel-1 GRD | 10 m, VV + VH | 6 zile | CDSE, Earth Engine | extras și pus în dovezi; în v1 nu mai schimbă etapa (vezi `pipeline/explain.md`) |
| Cloud Score+ | 10 m | la fiecare scenă S2 | Earth Engine | mască de nori, scor de cer senin ≥ 0,60 |

Date administrative: lista guvernamentală de ATR-uri (deținător, CUI, MW, județ, etapă), rapoartele de racordare Transelectrica, Ordinul ANRE 15/2026, rezultatele licitațiilor CfD, MWp raportat de dezvoltatori (pentru validare).

## Plan de lucru: ce am plănuit și ce s-a întâmplat

| Săptămâna | Perioada | Plan | Ce s-a întâmplat |
|---|---|---|---|
| 1 | 7–13 nov | acces la date: ATR, Sentinel, arhivă | Ideea MWitness și repo-ul (12 nov), echipele și primele issue-uri; decizia despre Ordinul ANRE 15/2026 |
| 2 | 14–20 nov | pipeline Sentinel-1/2; încep modelul de stadiu și MWp | Schema CSV comună și baza de date cu importul CSV (#22, #23); primele serii S1/S2 pe Tismana |
| 3 | 21–27 nov | model de stadiu și MWp; hartă și pagini de proiect | Am aflat că ATR-urile publice au doar județul: trecem pe **detect-first** (#24); lista reală de ATR-uri importată (#25) |
| 4 | 28 nov–4 dec | validare (MWp, leave-one-park-out); pitch și business | Pipeline-ul complet pe 6 parcuri (P0–P10), baseline-ul RF (#27), pragurile de etapă și MWp (#29) |
| 5 | 5–11 dec | README, video demo, predare | Setul de adevăr pe 26 de parcuri (#30, #31, #62, #63); backend-ul cu demo într-o comandă (#55–#59); etichetele de antrenare pe toate parcurile; MWp ca interval; piața, prețul, concurența, pilotul (#60, #61, #66, #67); predarea |

## Riscuri și plan B: ce s-a întâmplat

| Risc | Plan B | Ce s-a întâmplat |
|---|---|---|
| Legarea ATR-urilor de amplasamente durează prea mult | limităm demo-ul la 30 de proiecte și parcuri ≥ 10 MWac | S-a întâmplat: lista publică are doar județul. Am trecut pe detect-first (găsim șantierul, apoi propunem ATR-ul) și pe un pilot cu ANRE/Transelectrica pentru lista cu amplasamente. |
| Sentinel-2 nu estimează MWp la ±8% | raportăm MWp ca interval; vindem stadiul și datele | S-a întâmplat: MWp e raportat ca interval (P13). |
| Niciun client nu plătește peste datele gratuite | 10 interviuri înainte de 11 decembrie | Interviurile nu sunt încă făcute (#17); prețul și piața sunt ipoteze, cu planul de testare în [`business/bmc/`](business/bmc/). |
| Earth Engine e gratuit doar pentru uz necomercial | openEO / CDSE ca alternativă | Rămâne de rezolvat la comercializare (≈ $500 / lună, vezi `business/pret.md`). |

## Structura repo-ului

| Folder | Echipa | Ce conține |
|---|---|---|
| [`business/`](business/) | Business | interviuri cu clienți, pitch, Business Model Canvas, video demo |
| [`backend/`](backend/) | Date / Backend | PostgreSQL + PostGIS: ATR-uri, companii, CUI-uri, amplasamente, CfD, tranzacții |
| [`pipeline/`](pipeline/) | Pipeline Satelitar | Earth Engine / openEO, Sentinel-2, Sentinel-1, Cloud Score+, stadiu și MWp |
| [`validare/`](validare/) | Setul de adevăr și validarea | 30 de proiecte cartate manual, legate de ATR-uri, metrici de validare |
| [`docs/`](docs/) | toată echipa | [arhitectură](docs/arhitectura.md), [decizii](docs/decizii/), [demo](docs/demo.md), [predare](docs/predare.md) |

## Cum lucrăm

- Fiecare echipă lucrează în folderul ei. Schimbările în folderele altor echipe trec prin pull request cu review de la echipa respectivă.
- Ramuri: `<echipa>/<scurta-descriere>`, de exemplu `pipeline/cloud-score-mask`.
- Nu se urcă în repo date mari (rastere, GeoTIFF, `.zip`), chei API sau fișiere `.env`. Vezi [`.gitignore`](.gitignore).
- Setul de adevăr din `validare/` nu se folosește la antrenare: e păstrat separat pentru evaluare.
- Deciziile importante se notează pe scurt în [`docs/decizii/`](docs/decizii/).

## Echipa Inundra

Alexandru Achille Flueraru (team lead), Rareș Rolea, Denis Andrei Robu, Gabriel Dobrin, Andrei Mănescu, Rareș Păun Bogdan, Silvius Suchea.

## Pornire rapidă

```bash
git clone https://github.com/inundra/solar-tracker.git
cd solar-tracker
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

Fiecare folder are propriul README cu pașii specifici.

## Licență

[MIT](LICENSE)
