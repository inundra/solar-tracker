# Date / Backend

**Responsabil:** echipa Date / Backend

Baza de date PostgreSQL + PostGIS, importurile și API-ul cu harta MWitness. Tabelele sunt descrise în [`schema.md`](schema.md).

Lucrăm pe planul **detect-first** ([decizia](../docs/decizii/2026-11-26_detect-first.md)): lista ATR a Guvernului dă doar județul, deci pornim de la parcurile și șantierele detectate din satelit și le legăm apoi de ATR-uri. Harta națională compară, pe fiecare județ, MW aprobați cu MWp construiți.

## Structură

- `sql/migrari/`: scripturi SQL numerotate (`001_...`, `002_...`), aplicate în ordine de `src/migreaza.py`.
- `src/`:
  - `migreaza.py`: aplică migrările care lipsesc.
  - `importa_csv.py`: setul de adevăr, `validare/parcuri.csv` și `validare/stadii_lunare.csv` (#15).
  - `extrage_atr_pdf.py`: tabelul din PDF-ul Guvernului cu ATR-uri → CSV.
  - `importa_atr.py`: ATR-urile și companiile (CUI).
  - `importa_pif_alte_surse.py`: datele PIF din alte surse decât lista (date țintă CfD, anunțuri ale firmelor, puneri sub tensiune), din `date_brute/pif_alte_surse.csv`, legate de ATR-uri după număr și CUI sau titular; nu schimbă PIF-ul din listă ([decizia](../docs/decizii/2026-12-09_radar-termene.md)).
  - `descarca_anaf.py`: firma din spatele fiecărui aviz, din datele publice ANAF (registrul TVA și bilanțul), pentru fiecare CUI din `atr`: `descarca` (rețea → cache), `importa` (cache → `firme_anaf`).
  - `importa_judete.py`: conturul județelor (opțional).
  - `descarca_construite.py`: parcurile deja construite din OSM (Overpass) și TZ-SAM, în contractul de detecții (#39).
  - `importa_detectii.py`: detecțiile de la pipeline (sau TZ-SAM / OSM) și jurnalul lor de dovezi.
  - `importa_iesiri_pipeline.py`: ieșirile pipeline-ului direct din `pipeline/outputs/<site_id>.json` (contractul din `pipeline/CONTRACT.md`): detecția, jurnalul de dovezi și stadiile lunare (#40).
  - `importa_stadii_pipeline.py`: stadiul prezis lună de lună pentru parcurile din setul de adevăr (pentru validare).
  - `leaga_atr.py`: propune ATR-uri candidate pentru fiecare detecție; un om le confirmă sau le respinge.
  - `api.py` + `raport.py`: API-ul (FastAPI), harta și rapoartele de dovezi (#16).
- `web/app/`: interfața demo (hartă pe județe, fișa fiecărui parc cu imaginile Sentinel-2 lună de lună, căutare în ATR-uri și companii). Citește doar pachetul static `web/app/json/`, deci merge servită de API (`/` → `/web/app/`), fără bază (`python backend/demo.py`) sau publicată ca pagină.
  - `src/imagini_sentinel.py`: decupează din arhiva publică Sentinel-2 L2A (AWS) imaginile citate în `stadii_adevar` (sau câte o vară pe an), în `date_brute/cache/imagini/`.
  - `src/exporta_demo.py`: scrie pachetul `web/app/json/` din API (plus imaginile, ca data: URI).
- `web/harta.html`: harta veche (Leaflet), servită de API la `/harta`.
- `teste/`: teste pe o bază reală.
- `date_brute/`: doar fișiere mici: exemplele (inventate) și CSV-ul extras din lista ATR. Datele mari nu intră în repo.

## Totul de la zero, cu o comandă

Demo-ul fără bază și fără Docker (doar Python 3): `python backend/demo.py`, apoi <http://localhost:8000/>. Demo-ul complet (baza + API + interfața, cu datele reale): `docker compose -f backend/docker-compose.yml up --build`, apoi <http://localhost:8000/>. Scenariul de prezentare e în [`docs/demo.md`](../docs/demo.md).

Fără Docker pentru API:

```bash
docker compose -f backend/docker-compose.yml up -d db  # sau orice PostgreSQL cu PostGIS
pip install -r backend/requirements.txt
cp backend/.env.exemplu backend/.env
bash backend/incarca_tot.sh                             # sau: python backend/src/incarca_tot.py
uvicorn api:app --app-dir backend/src                   # harta: http://localhost:8000/
```

`incarca_tot.py` golește baza (doar dacă e pe localhost; altfel cere `--da`), aplică migrările și încarcă, în ordine: conturul județelor, ATR-urile, datele PIF din alte surse, firmele din cache-ul ANAF, setul de adevăr, ieșirile pipeline-ului (`pipeline/outputs/*.json`), parcurile construite din TZ-SAM și OSM, apoi propune legăturile cu ATR-urile și scrie totalurile. Ce lipsește (de exemplu ieșirile pipeline-ului înainte de rularea finală) e sărit, cu un mesaj. Cu `--fara-reset` doar completează baza.

Descărcările mari stau în `backend/date_brute/cache/` (nu intră în repo):

| Fișier | Sursa | Licența | Descărcat |
|---|---|---|---|
| `osm_solar_romania.geojson` | OpenStreetMap prin Overpass API: `power=plant` + `plant:source=solar`, generatoare PV ≥ 1 ha | © contribuitorii OpenStreetMap, ODbL 1.0 | `python backend/src/descarca_construite.py osm` |
| `tz_sam_romania.geojson` | TransitionZero Solar Asset Mapper 2025Q3 (Earth Engine: `projects/sat-io/open-datasets/TZERO/TZ-SOLAR-2025Q3_ANALYSIS_POLYGONS`, `country = Romania`) | CC BY-NC 4.0, atribuire TransitionZero; **necomercial**: bun pentru masterclass și demo, nu pentru un produs plătit fără acordul lor | `python backend/src/descarca_construite.py tz-sam --din-ee` (contul Earth Engine al echipei Pipeline) |
| `anaf/<data interogării>/` | ANAF, servicii web publice: registrul TVA (`PlatitorTvaRest/v9/tva`) și situațiile financiare (`/bilant`), câte un fișier JSON pe răspuns | date publice ANAF | `python backend/src/descarca_anaf.py descarca` (~20 de minute, o cerere pe secundă) |
| `geoBoundaries-ROU-ADM1_simplified.geojson` | [geoBoundaries](https://www.geoboundaries.org) gbOpen ROU ADM1 (Banca Mondială, 2017), 42 de județe | CC BY 4.0 | automat, la prima rulare (sha256 verificat) |

Parcurile deja construite (#39) intră ca detecții cu sursa `osm` / `tz-sam`, stadiul `gata` (sau `santier` pentru OSM cu `construction=*`) și MW declarați în sursă; fără MW, `v_detectii` îi estimează din suprafață (0,7 MWp/ha). Un parc găsit în mai multe surse se numără o singură dată (IoU ≥ 0,3; prioritate manual > pipeline > tz-sam > osm). La final, `incarca_tot.py` compară MWp construiți cu cei ~2.514 MW racordați oficial în 2026. Diferențele așteptate: TZ-SAM și OSM numără tot ce e construit (nu doar 2026), MWp (DC) față de MW (AC), parcurile mici de pe acoperișuri lipsesc din ambele.

Totalurile la 5 decembrie 2026, pe datele din repo: 1.432 ATR-uri, 81.637 MW aprobați, 847 de companii; 26 de parcuri în setul de adevăr, cu 180 de stadii lunare; 42/42 județe cu contur.

## Pornire rapidă

```bash
# 1. Baza locală (sau un PostgreSQL cu PostGIS deja instalat)
docker compose -f backend/docker-compose.yml up -d db

# 2. Dependențe și conexiune
pip install -r backend/requirements.txt
cp backend/.env.exemplu backend/.env      # editați DATABASE_URL dacă e nevoie

# 3. Schema
python backend/src/migreaza.py

# 4. Datele, în ordinea asta
python backend/src/importa_csv.py                                   # setul de adevăr (validare/)
python backend/src/extrage_atr_pdf.py Lista_titularilor_care_detin_ATR.pdf backend/date_brute/atr_guvern_2026.csv
python backend/src/importa_atr.py backend/date_brute/atr_guvern_2026.csv
python backend/src/importa_pif_alte_surse.py                        # CfD, anunțuri ale firmelor (după ATR-uri)
python backend/src/importa_detectii.py <detectii_pipeline>.geojson  # de la Pipeline Satelitar
python backend/src/leaga_atr.py propune

# 5. API și harta
uvicorn api:app --app-dir backend/src --reload
# harta: http://localhost:8000/    documentația API: http://localhost:8000/docs
```

Ca să vedeți totul funcționând fără date reale, folosiți exemplele (valori inventate):

```bash
python backend/src/importa_csv.py --parcuri validare/exemplu_parcuri.csv --stadii validare/exemplu_stadii_lunare.csv
python backend/src/importa_atr.py backend/date_brute/exemplu_atr.csv
python backend/src/importa_detectii.py backend/date_brute/exemplu_detectii.geojson
python backend/src/leaga_atr.py propune && python backend/src/leaga_atr.py lista
```

Toate importurile validează întâi fișierul și, la orice eroare, nu scriu nimic. Scriu totul într-o singură tranzacție, pot fi rulate de câte ori vreți fără duplicate și notează fiecare rulare în tabelul `importuri`. Cu `--verifica`, simulează importul fără să scrie.

## Lista ATR a Guvernului

PDF-ul: <https://gov.ro/fisiere/stiri_fisiere/Lista_titularilor_care_detin_ATR.pdf> (aprilie–mai 2026, date de la Transelectrica).

```bash
python backend/src/migreaza.py                       # aplică și migrarea 003 (coloanele PIF)
python backend/src/extrage_atr_pdf.py Lista_titularilor_care_detin_ATR.pdf backend/date_brute/atr_guvern_2026.csv
python backend/src/importa_atr.py backend/date_brute/atr_guvern_2026.csv --verifica   # simulare
python backend/src/importa_atr.py backend/date_brute/atr_guvern_2026.csv
```

`extrage_atr_pdf.py` recunoaște tabelul după antet (titular, CUI, județ, MW, operator, etapă, PIF), indiferent de ordinea coloanelor, desparte „Nr. și dată ATR” dacă sunt în aceeași celulă, păstrează textul care trece peste marginea celulei întreg (fără litere amestecate între coloane) și scoate literele dublate.

Lista are celule scrise în multe feluri, așa că `importa_atr.py` repară ce se poate și sare doar ce nu se poate citi:

| În listă | În bază |
|---|---|
| „PIF estimat la 31.12.2027”, „Pif estimat 2033”, „PIF/11.04.2012”, „Finalizat cu PIF”, „Anulat” | textul în `pif_text`; `stare_pif` (estimat / realizat / anulat / retehnologizat), `data_pif`, `an_pif` |
| „Dambovta”, „BISTRITA NASAU”, „Caraș – Severin”, „Timisoara”, „BBUUCCUURREESSTTII” | codul județului (DB, BN, CS, TM, B) |
| „Arad si Timis”, „Dâmbovița, Ilfov” | primul județ în `judet`, restul în `judete_secundare` |
| CUI „L. 45427207”, „SRL21566895” | `45427207`, `21566895` (`reparat` = true, sursa în `note`) |
| fără număr ATR | `fara-numar-<hash>`, stabil între rulări |
| MW ilizibil („3S2R1L7).16”), județ necunoscut | linia e sărită și scrisă în `atr_guvern_2026_respinse.csv`, cu motivul |

Corecturile se văd cu `--detalii`. Cu `--strict`, orice linie cu probleme oprește tot importul. Verificați câteva linii din CSV cu PDF-ul; PDF-ul nu intră în repo, CSV-ul da, în `date_brute/`.

## Ieșirile pipeline-ului

```bash
python backend/src/importa_iesiri_pipeline.py pipeline/outputs/*.json --verifica   # simulare
python backend/src/importa_iesiri_pipeline.py pipeline/outputs/*.json
```

Backend-ul citește direct JSON-ul din `pipeline/CONTRACT.md` (validat cu `CONTRACT.schema.json`), deci pipeline-ul nu scrie un al doilea format:

| În JSON | În bază |
|---|---|
| `site_id` | `detectii.detectie_id`, sursa `pipeline`; geometria = AOI-ul din `pipeline/config/sites.yaml` |
| `current_stage`, `stage_series` | `neînceput` → `teren_gol`, `în construcție` → `santier` (sau `panouri` de la `modules_date.to`), `construit` → `gata`, `nesigur` → `nesigur` |
| `clearing_date.to`, `modules_date.to` | `data_defrisare`, `data_module` (prima imagine care arată evenimentul) |
| `mwp.low` / `mwp.high` | `mwp_min` / `mwp_max`; `mwp_estimat` = mijlocul |
| `evidence[]` | `jurnal_detectii`: data imaginii, produs (S2 / S1), `image_id`, tile, `clear_frac`; claim și valorile în `note` |
| `stage_series` lună de lună | `stadii_pipeline`, cu `parc_id` din `pipeline/checks/parc_ids.yaml`; luna ia etapa de la sfârșitul ei → `v_comparatie_stadii` |

`pipeline/outputs/` nu e în git: copiați acolo ieșirile rulării finale, iar `incarca_tot.py` le importă singur. Un exemplu valid (inventat) e în `backend/teste/date/iesire_tismana_1_proba.json`.

## Legarea detecțiilor de ATR-uri

```bash
python backend/src/leaga_atr.py propune --judet DJ
python backend/src/leaga_atr.py lista --judet DJ
python backend/src/leaga_atr.py confirma DJ-2026-0007 412 --de <login-github> --note "APM Dolj, anunț 2025"
python backend/src/leaga_atr.py respinge DJ-2026-0007 398 --de <login-github>
```

Scorul se bazează pe județ, MW (MWp detectați comparați cu MW din ATR), localitatea detecției în numele titularului și data ATR-ului. E doar o propunere: pentru cele 30 de proiecte din livrabil, legătura se confirmă manual, cu sursa (APM, primărie, presă) în `--note`.

## API

| Ruta | Ce dă |
|---|---|
| `GET /` | interfața demo (`/web/app/`); harta veche la `/harta` |
| `GET /api/judete` | GeoJSON, pe județ: MW aprobați, MWp construiți și în construcție, % vizibil pe teren |
| `GET /api/detectii?judet=&stadiu=&sursa=` | GeoJSON cu detecțiile |
| `GET /api/detectii/{id}` | o detecție, cu jurnalul de imagini și ATR-urile candidate |
| `GET /api/detectii/{id}/raport` | raportul de dovezi datat (Markdown) |
| `GET /api/parcuri?judet=&rol=` | GeoJSON cu parcurile din setul de adevăr |
| `GET /api/parcuri/{parc_id}` și `/raport` | stadiile lunare (adevăr și pipeline) și raportul |
| `GET /api/atr?q=&cui=&judet=&stare_teren=` | căutare ATR după titular, număr, CUI sau județ |
| `GET /api/companii/{cui}` | o companie și toate ATR-urile ei |
| `GET /api/cauta?q=` | caută un proiect după nume, deținător, CUI sau județ: parcuri, detecții, companii |
| `GET /api/timelapse/{id}.gif` | GIF-ul time-lapse Sentinel-2 (`<detectie_id>.gif` sau `<parc_id>.gif`) din folderul `MWITNESS_TIMELAPSE_DIR` |
| `GET /api/radar?judet=&cui=&semnal=&mw_min=&limit=&offset=` | radarul de termene ANRE: termenul estimat, totalurile pe semnal și ATR-urile peste 1 MW |
| `GET /api/radar.csv?judet=&cui=&semnal=&mw_min=` | același radar ca CSV pentru Excel în română („;”, virgulă zecimală, BOM); la final, garanția estimată (`garantie_ai_eur`) și `garantie_nota` pentru ATR-urile cu CfD |
| `GET /api/firme` | firmele care dețin ATR-uri, cu datele publice ANAF (registrul TVA și ultimul bilanț); `/api/companii/{cui}` le dă în `anaf`, plus garanția estimată a companiei (`garantie_ai_eur`, `garantie_nota`) |
| `GET /api/palnie` | pâlnia de deasupra radarului: cifrele ANRE (1 nov. 2026) și racordările din 2026, fiecare cu sursa și data; în `lista_guvern`, MW și ATR-urile de la 1 MW din bază |
| `GET /api/sanatate` | câte înregistrări are fiecare tabel |

## Radarul de termene ANRE

Pagina `#radar` și `/api/radar` arată fiecare ATR peste 1 MW cu termenul din Ordinul ANRE 15/2026 care i se aplică (după etapa din listă: contract existent, doar ATR sau necunoscut), PIF-ul estimat de operator, cu textul original și zilele de depășire, și ce am văzut pe teren. Toate se rezumă într-un semnal, de la „PIF depășit, neverificat pe teren” la „construit”. Termenul general (25 mai 2027; cel târziu 25 mai 2028 cu prelungirea, care după textul ordinului e doar pentru contractele încheiate în 2026) e **estimat și neconfirmat**, pentru că data intrării în vigoare a ordinului nu e sigură. Stă în tabelul `termene_legale` și se schimbă cu un `UPDATE`. Semnalele se calculează în vederea `v_radar_termene` (migrarea 004), iar `exporta_demo.py` le scrie în `web/app/json/radar.json`. Pagina îl încarcă doar când e deschisă, deci fără el restul demo-ului merge la fel. Definițiile și ce **nu** spune radarul (de exemplu, „neverificat pe teren” nu înseamnă „nimic construit”) sunt în [decizie](../docs/decizii/2026-12-09_radar-termene.md).

Deasupra radarului, antetul „De la aviz la priză” arată cinci pași, fiecare cu GW, o bară față de primul pas și numărul de proiecte: ATR valabil, contract de racordare, autorizație de construire, autorizație de înființare ANRE (toate patru din informarea ANRE de la 1 noiembrie 2026, cu scăderea în GW între ei) și MW racordați în 2026 până la 20 august (Transelectrica, prin cursdeguvernare.ro). Pasul 4 are termenul estimat (25 mai 2027). Dedesubt, trei cifre din lista Guvernului (`radar.json`, cu aceleași reguli ca tabelul): GW la firme cu 0 salariați și cifra de afaceri 0 în ultimul bilanț (fără CUI sau fără bilanț = nu știm, nu 0), GW fără niciun termen public (`fara_pif`) și parcurile verificate din `rezumat.json`, plus primul rând din radar, cu semnalul lui. Sursele, cu link și dată, sunt sub antet, în „Surse”; ce nu știm despre termen, în „Ce nu știm încă”. Cifrele publicate stau în `date_brute/palnie_anre_2026-11-01.json`; `/api/palnie` completează lista Guvernului din baza de date, iar `exporta_demo.py` scrie `web/app/json/palnie.json`. Niciun număr din antet nu e scris de mână în pagină. Fără `palnie.json` (un pachet vechi), antetul nu apare și radarul merge la fel.

## Firma din spatele fiecărui aviz (date ANAF)

```bash
python backend/src/descarca_anaf.py descarca    # ~20 de minute prima dată; apoi doar ce lipsește din cache
python backend/src/descarca_anaf.py importa     # din cache în firme_anaf (îl rulează și incarca_tot.py)
```

Pentru fiecare CUI din lista ATR: din registrul TVA ANAF, denumirea oficială, data înregistrării, codul CAEN, starea (activă, inactivă fiscal, dizolvată prin fuziune, radiată) și județul sediului; din bilanț (2025, altfel 2024), cifra de afaceri netă, numărul mediu de salariați, rezultatul net, activele și codul CAEN declarat în bilanț. Registrul TVA dă doar codul CAEN, fără descriere; pagina companiei îl arată cu textul ANAF al aceluiași cod din bilanțurile pe 2025, care folosesc deja nomenclatorul nou (CAEN Rev.3). Bilanțurile pe 2024 au încă textele vechi (Rev.2) și nu le folosim pentru descriere. Codul din bilanț apare doar când registrul n-are cod; dacă e 3511, pagina spune că în nomenclatorul vechi 3511 însemna orice producție de energie electrică. Respectăm regulile ANAF din fișierele lor de instrucțiuni: cel mult 100 de CUI-uri într-o cerere TVA și o cerere pe secundă (lăsăm 1,1 s), cu User-Agent `MWitness/1.0`. Răspunsurile stau în `date_brute/cache/anaf/<data interogării>/`; o rulare nouă le refolosește, iar `--nou` pornește o interogare cu data de azi.

În detaliile fiecărui ATR din `#radar` sunt un rând despre firmă („firmă înființată în 2023 · 0 salariați · cifră de afaceri 2025: 0 lei · active: …”; fără CUI în listă: „lista Guvernului nu dă CUI-ul firmei, deci n-am putut-o căuta la ANAF”) și un rând „Garanție la AI” („~22,5 mil. EUR, estimată la cererea autorizației de înființare (30 EUR/kW)”). Pagina mai are un filtru pentru firmele fără salariați și cu cifra de afaceri 0 în anul raportat și un contor cu ATR-urile și MW-ul lor. Același bloc apare pe pagina companiei (`#companie-<cui>`). Garanția e `mw × 30.000 EUR` (30 EUR/kW, cerută la autorizația de înființare, Ordinul ANRE 16/2026, după rezumatul CMS din 28.05.2026). Beneficiarii CfD sunt scutiți: la ATR-urile cu o dată țintă CfD în `pif_alte_surse`, pagina nu arată suma, ci „beneficiarii CfD sunt scutiți (Ordinul ANRE 16/2026, după CMS, 28.05.2026)”; în CSV suma rămâne, iar `garantie_nota` are același text. Regula și textul stau o singură dată, în `api.py` (`nota_garantie`, `NOTA_GARANTIE_CFD`). Lângă contor, pagina spune că multe proiecte reale sunt dezvoltate prin firme-vehicul fără angajați: datele descriu firma care deține avizul, nu proiectul. Unde nu avem date, pagina scrie „nu am găsit date ANAF”, niciodată 0. Un `radar.json` exportat înainte de migrarea 007 se încarcă la fel, fără linia firmei.

## Pagina proiectului pe hartă

Click pe un parc sau o detecție (sau un rezultat din căutare) deschide pagina proiectului în panoul din stânga: etapa lună de lună (adevăr față de pipeline, cu câte luni se potrivesc), time-lapse-ul, ATR-ul legat cu deținătorul și CUI-ul, jurnalul dovezilor și butonul pentru raportul datat. Adresa se poate trimite direct: `http://localhost:8000/#parc/BZ-002`, `#detectie/tismana_1`, `#companie/1590082`.

GIF-urile nu intră în repo. Pipeline-ul le face cu `python -m src.timelapse` (în `pipeline/`); copiați-le într-un folder, redenumite `<site_id>.gif` sau `<parc_id>.gif`, și porniți API-ul cu `MWITNESS_TIMELAPSE_DIR=<folder>` (sau puneți variabila în `backend/.env`).

## Teste

Pe o bază separată, care se golește la fiecare test:

```bash
TEST_DATABASE_URL=postgresql://mwitness:mwitness@localhost:5432/mwitness_test \
    python -m unittest discover -s backend/teste -v
```

Conexiunea la baza de date se configurează prin variabile de mediu (`.env`, care nu se urcă în repo).
