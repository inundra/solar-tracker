# MWitness

**Aprobat pe hârtie. Verificat din satelit.**

MWitness arată, lună de lună, care dintre parcurile solare aprobate în România se construiesc cu adevărat. Folosește imagini Sentinel-2 gratuite și leagă fiecare parc de avizul de racordare (ATR) și de firma care îl deține.

Proiectul final al echipei **Inundra** la Satellite Data Processing Masterclass (Rospin), track Enterprise Software, domeniul Energie și resurse naturale. Predat pe 11–12 decembrie 2026.

![Pagina de start: parcul Titu în iulie 2024 (în jur) și în iulie 2026 (în cerc)](docs/img/start.jpg)

```bash
python backend/demo.py      # apoi deschideți http://localhost:8000/
```

Doar Python 3. Nu are nevoie de bază de date, de Docker sau de internet.

> **English summary (for Demo Day reviewers).** Romania has issued 1,432 grid connection permits (ATRs) held by 847 companies: 81.6 GW approved on paper, against about 2.5 GW connected in 2026. Every permit reserves grid capacity, the official list gives only the county, and ANRE Order 15/2026 checks paperwork only, with no site check and no public registry. MWitness uses free Sentinel-2 images to show, month by month since 2024, whether each project is not started, under construction or built, links it to the permit holder and tax ID, and gives a dated evidence report. **Results** (model v2, nested leave-one-park-out on 9 hand-labelled parks): monthly stage correct in 88% of months exactly, 94% within ±2 months, above 90% on 7 of 9 parks; current stage correct on 6 of 6 new parks. **Run it:** `python backend/demo.py`, then open <http://localhost:8000/>. The English demo video (1:42) is recorded from the running app by [`business/video/inregistreaza-en.js`](business/video/inregistreaza-en.js). The rest of the documentation is in Romanian.

## Cuprins

1. [Problema](#problema)
2. [Ce face MWitness: un tur în capturi](#ce-face-mwitness-un-tur-în-capturi)
3. [Cum îl porniți](#cum-îl-porniți)
4. [Cum funcționează](#cum-funcționează)
5. [Rezultate](#rezultate)
6. [Ce nu face încă](#ce-nu-face-încă)
7. [Prezentarea și documentele](#prezentarea-și-documentele)
8. [Structura repo-ului](#structura-repo-ului)
9. [Cum am lucrat](#cum-am-lucrat)
10. [Echipa](#echipa-inundra)

## Problema

- România a emis **1.432 de ATR-uri**, deținute de **847 de companii**: **81,6 GW** aprobați pe hârtie (lista Guvernului, aprilie–mai 2026), față de 2,5 GW racordați în 2026.
- Fiecare ATR rezervă loc în rețea. Un aviz pe un proiect care nu se construiește blochează proiectele care chiar se construiesc.
- Lista publică dă doar județul. Nu spune unde e proiectul și nici dacă lucrările au început.
- [Ordinul ANRE 15/2026](docs/decizii/2026-11-12_ordin-anre-15-2026.md) cere deținătorilor peste 1 MW autorizația de înființare în 12 luni (termen estimat: mai 2027, prelungibil). Testul e doar pe acte: nimeni nu verifică terenul și nu există un registru public cu stadiul lucrărilor.

Investitorii și echipele de M&A, traderii, Transelectrica și ANRE, apoi băncile nu au o sursă independentă despre ce se întâmplă pe teren. MWitness le-o dă, cu dovezi datate.

## Ce face MWitness: un tur în capturi

### 1. Harta țării

30 de parcuri verificate pe un fundal Sentinel-2. Punct plin înseamnă construit, cerc înseamnă în construcție sau neînceput. În stânga: filtre după stadiu, putere și județ, plus județele cu cei mai mulți MW aprobați.

![Harta României cu cele 30 de parcuri verificate](docs/img/harta.jpg)

### 2. Fișa unui parc

Un clic pe parc deschide fișa: o imagine Sentinel-2 pe lună din ianuarie 2024 până în decembrie 2026, conturul parcului, banda de etape lună de lună, deținătorul cu CUI-ul, ATR-ul și secțiunea **„Ce spune modelul”**, unde predicția e pusă lângă verificarea echipei.

<table>
<tr>
<td width="38%"><img src="docs/img/fisa-parc.jpg" alt="Fișa parcului Titu: imaginea lunară, banda de etape, deținătorul, ATR-ul și ce spune modelul"></td>
<td>

**Ce vedeți în fișă (parcul Titu, Dâmbovița, 54,3 MWp):**

- imaginea din luna aleasă și butonul **Redă**, care trece prin toate lunile;
- banda de etape: gri neînceput, galben șantier, albastru panouri montate, verde construit, mov nori;
- deținătorul și CUI-ul, cu link spre toate ATR-urile firmei;
- ATR-ul găsit în lista Guvernului;
- „Ce spune modelul”: etapa de azi, procentul de luni corecte, eroarea la data defrișării și a panourilor, MWp ca interval;
- **Raportul de dovezi**: fiecare lună cu data și ID-ul imaginii Sentinel-2.

</td>
</tr>
</table>

### 3. Înainte și după

Butonul „Înainte și după” pune prima imagine lângă ultima, cu un cursor care se trage. La Titu: teren arabil în ianuarie 2024, parc construit în decembrie 2026.

![Comparația înainte și după pentru parcul Titu](docs/img/inainte-dupa.jpg)

### 4. Toate parcurile verificate

Cele 30 de parcuri, filtrate după stadiu. La 9 dintre ele echipa a notat etapa în fiecare lună; la restul avem câte o imagine de vară pe an.

![Lista parcurilor verificate](docs/img/parcuri.jpg)

### 5. Companii și ATR-uri

Căutare după firmă, CUI sau număr de ATR în toate cele 1.432 de avize. Pentru fiecare firmă: ATR-urile, județele, parcurile pe care le urmărim și datele publice ANAF (angajați, cifră de afaceri, garanția estimată pentru autorizația de înființare).

![Pagina companiei OMV Petrom cu ATR-urile ei și datele ANAF](docs/img/companie.jpg)

### 6. Radarul termenelor ANRE

De la aviz la priză: câți GW au aviz, câți au contract, autorizație și racordare, și ce termen le cere Ordinul ANRE 15/2026. Lângă fiecare aviz punem cine e firma (ANAF), când trebuia să intre în funcțiune și ce se vede pe teren.

![Radarul termenelor ANRE](docs/img/radar.jpg)

### 7. Căutare oriunde (Ctrl K / ⌘K)

Parcuri și firme, din orice pagină. Bara de căutare de pe hartă găsește și localități și județe.

![Căutarea rapidă](docs/img/cautare.jpg)

## Cum îl porniți

**Varianta rapidă** (recomandată), din rădăcina repo-ului:

```bash
git clone https://github.com/inundra/solar-tracker.git
cd solar-tracker
python backend/demo.py
```

Se deschide <http://localhost:8000/>. Site-ul citește doar fișierele din `backend/web/app/json/`, care sunt în repo, deci merge și fără internet. Câteva adrese utile:

| Ce | Adresa |
|---|---|
| pagina de start | <http://localhost:8000/> |
| harta | <http://localhost:8000/index.html#harta> |
| parcul Titu | <http://localhost:8000/index.html#parc-DB-001> |
| o firmă cu multe ATR-uri (OMV Petrom) | <http://localhost:8000/index.html#companie-1590082> |
| radarul termenelor | <http://localhost:8000/index.html#radar> |

**Varianta completă** (PostgreSQL + PostGIS + API FastAPI), cu Docker Desktop pornit:

```bash
docker compose -f backend/docker-compose.yml up --build
```

Pașii, scenariul de demo de 3 minute și ce faceți dacă ceva nu merge: [`docs/demo.md`](docs/demo.md). Cum se refac datele site-ului: [`backend/README.md`](backend/README.md).

## Cum funcționează

```mermaid
flowchart LR
    S2["Sentinel-2 L2A<br/>+ Cloud Score+"] --> P["pipeline/<br/>clasificare pe pixeli<br/>+ etapa lunară"]
    P --> O["outputs/parc.json<br/>etapă, date, MWp, dovezi"]
    GT["validare/<br/>setul de adevăr<br/>(30 de parcuri)"] --> M["metrici<br/>leave-one-park-out"]
    O --> M
    ATR["Lista Guvernului<br/>1.432 ATR-uri"] --> B["backend/<br/>ATR, firme, ANAF,<br/>legare parc ↔ ATR"]
    O --> B
    GT --> B
    B --> W["site-ul<br/>python backend/demo.py"]
```

1. **Imaginile.** Pentru fiecare parc luăm toate scenele Sentinel-2 L2A din 2024 încoace și păstrăm doar pixelii cu cer senin (Cloud Score+ ≥ 0,60).
2. **Clasificarea pixelilor (v1).** Un Random Forest (200 de arbori) pune fiecare pixel într-o clasă: panou, teren gol, vegetație, altceva. Intră benzile B2 B3 B4 B8 B11 B12 și indicii NDVI, NDBI, BSI. E antrenat pe ~2.400 de puncte puse de mână în 6 parcuri.
3. **Etapa lună de lună (v2).** Un ansamblu de 6 Random Forest pe trăsăturile lunare ale parcului, urmat de un decodor care nu lasă etapa să meargă înapoi (teren gol → șantier → construit).
4. **Datele și puterea.** Din ponderea claselor în timp ies data defrișării și data panourilor. MWp = suprafața de panouri × densitatea MWp/ha a altor parcuri cu putere publică, dat ca interval.
5. **Legarea de ATR.** Lista publică nu are locația, așa că lucrăm **detect-first**: găsim parcul din satelit, apoi propunem ATR-ul din același județ cu putere apropiată, iar un om confirmă ([decizia](docs/decizii/2026-11-26_detect-first.md)).
6. **Evaluarea.** Fiecare parc e scorat de un model care nu l-a văzut la antrenare (leave-one-park-out), față de etapele puse de mână în `validare/`.

Detalii: [`docs/arhitectura.md`](docs/arhitectura.md) (fluxul complet), [`pipeline/explain.md`](pipeline/explain.md) (metoda, pas cu pas), [`pipeline/LOG.md`](pipeline/LOG.md) (toate experimentele, inclusiv cele respinse).

## Rezultate

Tabelul complet, cu sursa fiecărei cifre: [`validare/rezultate/metrici_finale.md`](validare/rezultate/metrici_finale.md).

| Ce măsurăm | Rezultat | De știut |
|---|---|---|
| Etapa corectă pe lună (v2) | **88%** din luni exact, **94%** cu toleranță de ±2 luni; peste 90% pe **7 din 9** parcuri | leave-one-park-out imbricat; v1 dădea 80%, iar prima scorare v2, înainte de reglaj, 78% |
| Etapa de azi pe parcuri noi (v2) | **6 din 6** | parcuri fără etape lunare, nefolosite nicăieri |
| Etapa de azi (v1) | **14 din 15** parcuri | Lazuri apare „în construcție”, dar e construit |
| Etapa pe Giurgiu, scorat o singură dată (v1) | **65%** | primul test pe un parc nou |
| Data defrișării (v1) | eroare medie **189 de zile**, de obicei prea devreme | rotația culturilor arată ca o defrișare |
| Data panourilor (v1) | eroare medie **105 zile**, de obicei prea târziu | clasificatorul vede panourile abia când parcul e aproape plin |
| MWp (v1) | intervalul cuprinde valoarea reală la **5 din 11** parcuri, la ambele parcuri noi și la **11 din 21** parcuri OSM | de aceea dăm interval, nu o cifră |

Ce spunem deschis:

- Reglajele v2 au fost alese după ce am văzut scorurile, deci 88% e încă puțin optimist.
- Parcurile slabe în v2 sunt Titu (73,5%), Giurgiu (76,5%) și Teiuș (82,4%).
- Etichetele pentru Titu și Văcărești nu au fost puse „orb”: setul de adevăr fusese citit înainte.
- Pipeline-ul v1 e înghețat la commit-ul `458e29e`. Ieșirile lui complete (`outputs/*.json`, 17 parcuri) sunt în arhiva predată de echipa de pipeline, nu în repo.

## Ce nu face încă

- **Detecția pe toată țara.** Modelul a rulat pe 15 parcuri alese, nu pe toată România.
- **MWp la ±8%.** La 10 m pe pixel nu se poate; de aceea dăm interval ([decizia](docs/decizii/2026-12-08_mwp-interval.md)).
- **Stocarea (BESS).** Containerele nu se văd la 10 m.
- **Legarea tuturor ATR-urilor de teren.** Lista publică are doar județul; avem nevoie de un pilot cu ANRE / Transelectrica pentru amplasamente ([`business/pilot-anre-transelectrica.md`](business/pilot-anre-transelectrica.md)).
- **Interviurile cu clienți** (#17). Prețul și piața sunt încă ipoteze.

Pașii următori: segmentare pe imagini în loc de pixeli singuri, imagini VHR plătite pentru MWp și piloni, numărarea containerelor BESS, un flux de date pentru traderi.

## Prezentarea și documentele

| Ce | Unde |
|---|---|
| Pitch deck (PDF) și scriptul | [`business/pitch/`](business/pitch/) |
| Business Model Canvas | [`business/bmc/`](business/bmc/) |
| Piața, prețul, concurența | [`business/piata.md`](business/piata.md), [`business/pret.md`](business/pret.md), [`business/concurenta.md`](business/concurenta.md) |
| Golul legal (Ordinul ANRE 15/2026) | [`business/ordin-anre-15-2026.md`](business/ordin-anre-15-2026.md) |
| Video-ul demo (scripturi de înregistrare RO și EN) | [`business/video/`](business/video/) |
| Arhitectura și deciziile | [`docs/arhitectura.md`](docs/arhitectura.md), [`docs/decizii/`](docs/decizii/) |
| Ce s-a predat și unde | [`docs/predare.md`](docs/predare.md) |

## Structura repo-ului

| Folder | Echipa | Ce conține |
|---|---|---|
| [`pipeline/`](pipeline/) | Pipeline Satelitar | Earth Engine, Sentinel-2, Cloud Score+, clasificarea pixelilor, etapa lunară, MWp, dovezi |
| [`validare/`](validare/) | Setul de adevăr și validarea | 30 de parcuri cartate de mână, etapele lunare pe 9 parcuri, metricile finale |
| [`backend/`](backend/) | Date / Backend | PostgreSQL + PostGIS, importul ATR-urilor, legarea parc ↔ ATR, API-ul și site-ul (`backend/web/app/`) |
| [`business/`](business/) | Business | piață, preț, concurență, BMC, pitch, video |
| [`docs/`](docs/) | toată echipa | arhitectură, decizii, demo, predare, principiile interfeței |

## Cum am lucrat

- Fiecare echipă a lucrat în folderul ei. Echipele se leagă prin fișiere cu format fix ([`pipeline/CONTRACT.md`](pipeline/CONTRACT.md), [`validare/schema_csv.md`](validare/schema_csv.md)), nu prin cod comun.
- Schimbările au trecut prin pull request; deciziile importante sunt notate scurt în [`docs/decizii/`](docs/decizii/).
- Setul de adevăr din `validare/` e păstrat separat pentru evaluare.
- În repo nu intră date mari (rastere, GeoTIFF, `.zip`), chei API sau fișiere `.env`.

<details>
<summary><b>Planul pe săptămâni: ce am plănuit și ce s-a întâmplat</b></summary>

| Săptămâna | Perioada | Plan | Ce s-a întâmplat |
|---|---|---|---|
| 1 | 7–13 nov | acces la date: ATR, Sentinel, arhivă | Ideea MWitness și repo-ul (12 nov), echipele și primele issue-uri; decizia despre Ordinul ANRE 15/2026 |
| 2 | 14–20 nov | pipeline Sentinel-1/2; încep modelul de stadiu și MWp | Schema CSV comună și baza de date cu importul CSV (#22, #23); primele serii S1/S2 pe Tismana |
| 3 | 21–27 nov | model de stadiu și MWp; hartă și pagini de proiect | Am aflat că ATR-urile publice au doar județul: trecem pe **detect-first** (#24); lista reală de ATR-uri importată (#25) |
| 4 | 28 nov–4 dec | validare (MWp, leave-one-park-out); pitch și business | Pipeline-ul complet pe 6 parcuri (P0–P10), baseline-ul RF (#27), pragurile de etapă și MWp (#29) |
| 5 | 5–12 dec | README, video demo, predare | Setul de adevăr pe 30 de parcuri; backend-ul cu demo într-o comandă (#55–#59); MWp ca interval; site-ul nou (#83); modelul v2 de etapă lunară (#91); radarul termenelor (#90); piața, prețul, concurența, pilotul; Demo Day (#94) |

</details>

<details>
<summary><b>Riscuri și planul B: ce s-a întâmplat</b></summary>

| Risc | Plan B | Ce s-a întâmplat |
|---|---|---|
| Legarea ATR-urilor de amplasamente durează prea mult | limităm demo-ul la 30 de proiecte și parcuri ≥ 10 MWac | S-a întâmplat: lista publică are doar județul. Am trecut pe detect-first și propunem un pilot cu ANRE / Transelectrica pentru lista cu amplasamente. |
| Sentinel-2 nu estimează MWp la ±8% | raportăm MWp ca interval; vindem stadiul și datele | S-a întâmplat: MWp e raportat ca interval (P13). |
| Niciun client nu plătește peste datele gratuite | 10 interviuri înainte de 11 decembrie | Interviurile nu sunt încă făcute (#17); planul de testare e în [`business/bmc/`](business/bmc/). |
| Earth Engine e gratuit doar pentru uz necomercial | openEO / CDSE ca alternativă | Rămâne de rezolvat la comercializare (≈ $500 / lună, vezi [`business/pret.md`](business/pret.md)). |

</details>

<details>
<summary><b>Sursele de date</b></summary>

| Sursă | Rezoluție | Revizitare | Folosit pentru |
|---|---|---|---|
| Sentinel-2 L2A | 10 m (RGB, NIR), 20 m (SWIR) | 2–3 zile | etapa, defrișarea, panourile, MWp, imaginile din site |
| Cloud Score+ | 10 m | la fiecare scenă S2 | mască de nori (cer senin ≥ 0,60) |
| Sentinel-1 GRD | 10 m, VV + VH | 6 zile | extras și pus în dovezi; în v1 nu mai schimbă etapa |

Date administrative: lista Guvernului cu ATR-uri (deținător, CUI, MW, județ, etapă), datele publice ANAF, rapoartele Transelectrica și ANRE, Ordinul ANRE 15/2026, licitațiile CfD, OpenStreetMap și MWp raportat de dezvoltatori (doar pentru validare).

</details>

## Echipa Inundra

Alexandru Achille Flueraru (team lead), Rareș Rolea, Denis Andrei Robu, Gabriel Dobrin, Andrei Mănescu, Rareș Păun Bogdan, Silvius Suchea.

## Licență

[MIT](LICENSE)
