# MWitness

Proiectul echipei Inundra pentru Satellite Data Processing Masterclass (Rospin), track Enterprise Software, domeniul Energie și resurse naturale.

MWitness folosește imagini satelitare ca să arate care dintre proiectele solare și de stocare (BESS) aprobate în România se construiesc cu adevărat, cât de avansate sunt și ce putere reală au în MWp, legate de avizul de racordare (ATR), proprietarul și tranzacțiile fiecărui proiect.

## Problema

- România a emis peste 1.400 de ATR-uri, deținute de peste 1.000 de companii: peste 80.000 MW aprobați pe hârtie (aprilie 2026), față de 2.514 MW racordați în 2026.
- Registrele publice dau doar județul, fără locație, și nu spun dacă lucrările au început.
- Ordinul ANRE 15/2026 cere deținătorilor peste 1 MW să obțină autorizația de înființare în 12 luni (termen în jurul lui mai 2027, prelungibil o dată cu până la 12 luni). Testul e doar pe acte: nimeni nu verifică terenul și nu există un registru public cu stadiul lucrărilor. Detalii în [`docs/decizii/2026-11-12_ordin-anre-15-2026.md`](docs/decizii/2026-11-12_ordin-anre-15-2026.md).

Investitorii, echipele de M&A, traderii și consultanții tehnici ai băncilor nu au o sursă independentă despre ce se întâmplă pe teren. MWitness o oferă.

## Ce face

- Caută un proiect după titular, CUI sau județ.
- Îl arată pe hartă, cu imagini satelitare datate.
- Dă stadiul: `neînceput`, `în construcție`, `construit` sau `nesigur` (când imaginile nu sunt concludente).
- Estimează MWp din suprafața panourilor și un interval de MWac.
- Leagă actele (ATR, CfD, tranzacții) și exportă un raport de dovezi datat.

## Stare la predare (11 decembrie 2026)

| Livrabil promis | Stare | Unde |
|---|---|---|
| 1. Hartă națională cu totaluri pe județ: aprobat față de construit | **gata**: 1.432 de ATR-uri, 81,6 GW aprobați, 847 de companii, 42 de județe; construit din pipeline + OSM + TZ-SAM | `backend/`, [demo](docs/demo.md) |
| 2. 30 de proiecte legate manual, cu pagină proprie și time-lapse | **parțial**: 30 de parcuri în `validare/parcuri.csv`, 9 legate de ATR-ul din lista Guvernului, restul cu motivul în `note`; 9 cu stadii lunare (ian. 2024 – dec. 2026) și 8 cu poligon; time-lapse pe cele 6 parcuri ale pipeline-ului | `validare/`, pagina `#parc/<id>` din hartă |
| 3. Defrișarea și modulele detectate și datate, cu `nesigur` | **gata pe 6 parcuri** (4 în construcție, 2 terminate), cu intervale de date și dovada pe imagine; precizia e în [Rezultate](#rezultate-pe-scurt) | `pipeline/` |
| 4. Jurnalul dovezilor (data imaginii, produs, tile) | **gata**: în fiecare `outputs/<site>.json` și în raportul de dovezi din hartă | `pipeline/CONTRACT.md`, `backend/src/raport.py` |
| MWp din suprafața panourilor | **ca interval**, nu ca o singură cifră: ținta de ±8% nu se atinge la 10 m ([decizia](docs/decizii/2026-12-08_mwp-interval.md)) | `pipeline/src/mwp.py` |

Ce **nu** e gata: MWp la ±8%, BESS (containerele nu se văd la 10 m), interviurile cu clienți (#17), legarea tuturor ATR-urilor de teren (lista publică dă doar județul, vezi [decizia detect-first](docs/decizii/2026-11-26_detect-first.md)).

Mai târziu: MWp și stadiul pilonilor din imagini VHR plătite, numărarea containerelor BESS, Build-out Feed pentru traderi, radar de termene.

## Demo

Varianta rapidă, fără bază de date și fără Docker (doar Python 3, merge și fără internet), din rădăcina repo-ului:

```bash
python backend/demo.py
```

Se deschide <http://localhost:8000/>: harta pe județe, fișa fiecărui parc cu imaginile Sentinel-2 lună de lună și căutarea în ATR-uri. Există și un demo publicat, pe care echipa îl poate partaja.

Varianta completă (baza + API), cu Docker Desktop pornit:

```bash
docker compose -f backend/docker-compose.yml up --build
```

apoi <http://localhost:8000/>. Pașii, scenariul de 3 minute și ce faceți dacă ceva nu merge: [`docs/demo.md`](docs/demo.md).

## Rezultate pe scurt

Versiunea predată a pipeline-ului e **v1**, înghețată pe 11 decembrie la commit-ul `458e29e`. Clasificatorul de pixeli și densitatea MWp/ha pentru fiecare parc sunt antrenate fără acel parc (leave-one-park-out). Tabelul complet, cu sursa fiecărei cifre: [`validare/rezultate/metrici_finale.md`](validare/rezultate/metrici_finale.md). Explicația lungă: [`pipeline/explain.md`](pipeline/explain.md).

| Ce măsurăm | Rezultat | De știut |
|---|---|---|
| Etapa corectă pe lună | **80%** pe 9 parcuri; **65%** pe Giurgiu, scorat o singură dată după înghețare | 80% e în eșantion (regulile au fost alese văzând aceste parcuri), deci optimist |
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

Validarea se face leave-one-park-out: modelul e evaluat pe un parc pe care nu l-a văzut la antrenare.

## Date

| Sursă | Rezoluție | Revizitare | Acces | Folosit pentru |
|---|---|---|---|---|
| Sentinel-2 L2A | 10 m (RGB, NIR), 20 m (SWIR) | 2–3 zile | CDSE, Earth Engine | defrișare și module, cu date |
| Sentinel-1 GRD | 10 m, VV + VH | 6 zile | CDSE, Earth Engine | detectarea schimbărilor în săptămânile cu nori |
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
