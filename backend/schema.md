# Schema bazei de date

**Versiune:** 007 (11 decembrie 2026; 005 e rezervat pentru ramura `backend/harta-construit`) · Issue: #13, #16 · SQL: [`001_schema_initiala.sql`](sql/migrari/001_schema_initiala.sql), [`002_detect_first.sql`](sql/migrari/002_detect_first.sql), [`003_atr_pif.sql`](sql/migrari/003_atr_pif.sql), [`004_radar_termene.sql`](sql/migrari/004_radar_termene.sql), [`006_pif_alte_surse.sql`](sql/migrari/006_pif_alte_surse.sql), [`007_firme_anaf.sql`](sql/migrari/007_firme_anaf.sql)

PostgreSQL 16 + PostGIS 3. Toate geometriile sunt în WGS84 (EPSG:4326). Formatul CSV-urilor de la Setul de adevăr e în [`validare/schema_csv.md`](../validare/schema_csv.md) (#14).

```
stadii ◄──────────────┬──────────────────┬───────────────────┐
                      │                  │                   │
parcuri (parc_id) ◄── stadii_adevar ──── stadii_pipeline ──► observatii
     ▲                (parc_id, luna)    (parc_id, luna,     (o imagine
     │                                    versiune_model)     pe parc)
     └──────────────────────────────────────────────────────────┘
```

| Tabel | O linie = | Cheie | Cine scrie |
|---|---|---|---|
| `stadii` | un stadiu permis | `cod` | migrarea (fix) |
| `parcuri` | un parc solar | `parc_id` | importul CSV, din `parcuri.csv` |
| `stadii_adevar` | stadiul unui parc într-o lună, stabilit manual | (`parc_id`, `luna`) | importul CSV, din `stadii_lunare.csv` |
| `observatii` | o imagine satelitară analizată pentru un parc | `id`; unic (`parc_id`, `sursa_imagine`, `id_imagine`, `versiune_pipeline`) | pipeline-ul |
| `stadii_pipeline` | stadiul prezis pentru un parc într-o lună | (`parc_id`, `luna`, `versiune_model`) | pipeline-ul |
| `importuri` | o rulare a importului pentru un fișier | `id` | importul CSV |
| `schema_migrari` | o migrare aplicată | `fisier` | `migreaza.py` |

## `stadii`

| Cod | Ordine | Stadiul în produs |
|---|---|---|
| `teren_gol` | 0 | neînceput |
| `santier` | 1 | în construcție |
| `panouri` | 2 | în construcție |
| `gata` | 3 | construit |
| `nesigur` | – | nesigur |

`stadii_adevar`, `stadii_pipeline` și `parcuri.stadiu_curent` fac referire la tabelul ăsta, deci baza refuză orice altă valoare.

## `parcuri`

Coloanele din `parcuri.csv`, cu trei diferențe:

- `lat` și `lon` devin `geom` (punct). Le citiți înapoi din `v_parcuri`.
- `poligon` (MultiPolygon) se încarcă din `validare/proiecte_cartate/<parc_id>.geojson`, dacă fișierul există. Mai multe poligoane în același fișier se unesc.
- `are_poligon` nu se salvează: se vede din `poligon IS NOT NULL`.

În plus: `creat_la`, `actualizat_la` (se schimbă doar când linia chiar s-a schimbat la import).

Reguli verificate de bază: format `parc_id` (`DJ-001`), cod de județ de 1–2 litere, `rol` ∈ {`track`, `check`, `test`, `lista`}, MW ≥ 0, `sursa_mw` obligatorie dacă există `mwp` sau `mwac`, `cui` doar cifre.

## `stadii_adevar`

Coloanele din `stadii_lunare.csv`. `luna` e salvată ca dată, prima zi a lunii (`2025-03` → `2025-03-01`). Baza verifică la fel ca scriptul de validare: imaginea e obligatorie dacă stadiul nu e `nesigur`, iar `data_imagine` trebuie să cadă în `luna`.

## `observatii` (pipeline)

| Coloană | Tip | Note |
|---|---|---|
| `parc_id` | text | |
| `data_imagine` | dată | |
| `sursa_imagine` | text | aceleași valori ca în CSV (`sentinel-2`, `sentinel-1`, …) |
| `id_imagine` | text | numele produsului (ex. `S2B_MSIL2A_...`), ca dovada să poată fi regăsită |
| `cer_senin` | 0–1 | Cloud Score+ pe poligonul parcului |
| `indici` | jsonb | orice valori calculate, ex. `{"ndvi_median": 0.21, "vh_db": -14.2}` |
| `versiune_pipeline` | text | ex. `v0.1` sau hash-ul commit-ului |

## `stadii_pipeline` (pipeline)

| Coloană | Tip | Note |
|---|---|---|
| `parc_id`, `luna` | | aceeași cheie ca `stadii_adevar` |
| `versiune_model` | text | permite compararea mai multor versiuni |
| `stadiu` | text | din `stadii` |
| `incredere` | 0–1 | |
| `mwp_estimat`, `mwp_min`, `mwp_max` | zecimal | MWp ca valoare și interval |
| `suprafata_panouri_ha` | zecimal | |
| `observatie_id` | id | imaginea pe care s-a decis (dovada din raport) |

## Vederi

- `v_parcuri`: parcurile cu `lat`, `lon`, `suprafata_ha` (din poligon) și `stadiu_produs`. Pentru hartă (#16) și pagina de proiect.
- `v_comparatie_stadii`: setul de adevăr lângă predicția pipeline-ului, pe parc, lună și versiune, cu `corect` = true/false. Pentru metricile de validare.

## Planul detect-first (migrarea 002)

Lista ATR a Guvernului dă doar județul, nu amplasamentul (vezi [`docs/decizii/2026-11-26_detect-first.md`](../docs/decizii/2026-11-26_detect-first.md)). De aceea pornim de la ce se vede din satelit (detecții) și le legăm apoi de ATR-uri.

```
judete ◄── atr ──► companii (cui)          parcuri (setul de adevăr)
  ▲         ▲                                  ▲
  │         │ legaturi_atr (propusa / confirmata / respinsa)
  │         │                                  │
  └──── detectii ◄── jurnal_detectii           │
          └──────────── parc_id ───────────────┘
```

| Tabel | O linie = | Cheie | Cine scrie |
|---|---|---|---|
| `judete` | un județ (cod auto, nume, reședință, contur opțional) | `cod` | migrarea; conturul cu `importa_judete.py` |
| `companii` | un titular de ATR | `cui` | `importa_atr.py` |
| `atr` | un aviz tehnic de racordare | `id`; unic (`numar`, `titular`, `judet`) | `importa_atr.py` |
| `detectii` | un parc sau șantier găsit pe imagini | `detectie_id` | `importa_detectii.py` (pipeline, TZ-SAM, OSM, manual) |
| `jurnal_detectii` | o imagine pe care s-a văzut stadiul unei detecții | `id`; unic (`detectie_id`, `sursa_imagine`, `id_imagine`, `versiune_pipeline`) | `importa_detectii.py` |
| `legaturi_atr` | o pereche detecție ↔ ATR | (`detectie_id`, `atr_id`) | `leaga_atr.py` |
| `parametri` | o constantă folosită în vederi | `cheie` | migrarea; se schimbă cu `UPDATE` |

`parcuri.judet` face acum referire la `judete.cod`.

### `atr`

| Coloană | Tip | Note |
|---|---|---|
| `numar`, `data_atr` | text, dată | numărul și data avizului |
| `titular`, `cui` | text | `cui` → `companii` |
| `judet` | cod | singura locație din lista publică |
| `mw` | zecimal | puterea aprobată (AC) |
| `operator`, `etapa`, `data_pif` | | operatorul de rețea, etapa din listă, data estimată de punere în funcțiune |
| `tehnologie` | text | `fotovoltaic`, `stocare`, `hibrid`, `eolian`, `alta`, `necunoscuta`; ghicită din titular dacă lipsește |
| `localitate` | text | completată manual (APM, primării) sau din detecția confirmată |
| `sursa` | text | URL-ul listei sau al documentului |
| `pif_text` | text | celula PIF exact cum e în listă (migrarea 003) |
| `stare_pif`, `an_pif` | text, an | `estimat`, `realizat`, `anulat`, `retehnologizat`, `necunoscut`; anul, chiar și fără dată completă |
| `judete_secundare` | text[] | celelalte județe, pentru ATR-urile pe mai multe județe |
| `reparat` | bool | o celulă a fost corectată la import (detaliile în `note`) |

CSV-ul de intrare pentru `importa_atr.py`: `numar_atr, data_atr, titular, cui, judet, mw, operator, etapa, data_pif, tehnologie, localitate, sursa, note`. Obligatorii: `numar_atr`, `titular`, `judet`, `mw`. Exemplu: [`date_brute/exemplu_atr.csv`](date_brute/exemplu_atr.csv). Din PDF-ul Guvernului se obține cu `extrage_atr_pdf.py`.

### `detectii` și `jurnal_detectii`

| Coloană | Note |
|---|---|
| `detectie_id` | dat de pipeline, stabil între rulări (ex. `DJ-2026-0007`) |
| `sursa` | `pipeline`, `tz-sam`, `osm`, `manual` (în ordinea priorității la duplicate: `manual` > `pipeline` > `tz-sam` > `osm`) |
| `judet`, `uat` | județul e obligatoriu (din GeoJSON sau din conturul județelor) |
| `poligon` | MultiPolygon WGS84 |
| `tip` | `fotovoltaic`, `stocare`, `necunoscut` |
| `stadiu_curent`, `data_stadiu` | stadiul și imaginea pe care s-a decis |
| `data_defrisare`, `data_module` | prima imagine cu șantier și prima cu panouri (din jurnal, dacă lipsesc) |
| `mwp_estimat`, `mwp_min`, `mwp_max` | din pipeline; dacă lipsesc, vederea le estimează din suprafață × `parametri.mwp_pe_ha` |
| `parc_id` | parcul din setul de adevăr peste care cade detecția (completat automat la import) |
| `duplicat_al` | aceeași instalație găsită de o sursă cu prioritate mai mare (IoU ≥ 0,3); nu se numără de două ori |

Jurnalul ține dovezile: `data_imagine`, `stadiu`, `sursa_imagine`, `id_imagine` (produsul), `tile`, `cer_senin`, `suprafata_ha`, `versiune_pipeline`.

### Contract: detecții de la pipeline

Pipeline Satelitar predă un GeoJSON `FeatureCollection` (WGS84), un `Feature` pe detecție, cu `Polygon` sau `MultiPolygon`. Exemplu complet: [`date_brute/exemplu_detectii.geojson`](date_brute/exemplu_detectii.geojson).

```json
{"type": "Feature",
 "geometry": {"type": "Polygon", "coordinates": [[[23.69, 44.38], [23.71, 44.38], [23.71, 44.40], [23.69, 44.40], [23.69, 44.38]]]},
 "properties": {
   "detectie_id": "DJ-2026-0007", "sursa": "pipeline", "judet": "DJ", "uat": "Ișalnița",
   "stadiu_curent": "panouri", "incredere": 0.8, "mwp_estimat": 31.2, "mwp_min": 26, "mwp_max": 36,
   "versiune_pipeline": "v0.1",
   "jurnal": [
     {"data_imagine": "2025-05-02", "stadiu": "santier", "sursa_imagine": "sentinel-2",
      "id_imagine": "S2B_MSIL2A_20250502T092029_...", "tile": "T34TFQ", "cer_senin": 0.88},
     {"data_imagine": "2025-09-19", "stadiu": "panouri", "sursa_imagine": "sentinel-2",
      "id_imagine": "S2A_MSIL2A_20250919T092031_...", "tile": "T34TFQ", "cer_senin": 0.97, "suprafata_ha": 21.4}
   ]}}
```

Obligatorii: `detectie_id`, `stadiu_curent`, `sursa` (sau `--sursa` la import), `judet` (dacă nu e încărcat conturul județelor). Stadiile sunt aceleași ca în setul de adevăr. Setul TZ-SAM sau OSM se importă la fel, cu `--sursa tz-sam` / `--sursa osm`.

Pentru parcurile din setul de adevăr, stadiul prezis lună de lună intră separat, ca CSV, cu `importa_stadii_pipeline.py` (`parc_id, luna, versiune_model, stadiu, incredere, mwp_estimat, mwp_min, mwp_max, suprafata_panouri_ha, sursa_imagine, data_imagine, id_imagine, cer_senin`), ca să poată fi comparat cu adevărul în `v_comparatie_stadii`.

### `legaturi_atr`

`leaga_atr.py propune` scrie candidații (`propusa`) pentru detecțiile fără ATR confirmat: ATR-urile din același județ, cu tehnologie compatibilă, cu scor ≥ 0,35 (MW 55%, localitate în numele titularului 35%, dată 10%; CUI identic cu al parcului = 1). Un om confirmă sau respinge (`decis_de` obligatoriu). O detecție are cel mult un ATR confirmat; candidații respinși nu mai sunt propuși.

### Vederi noi

- `v_detectii`: detecțiile cu `lat`, `lon`, `suprafata_ha`, `mwp` (+ interval), `stadiu_produs` și ATR-ul confirmat.
- `v_atr`: fiecare ATR cu detecția confirmată și `stare_teren` (`fara_santier_legat`, `santier`, `panouri`, `gata`, ...).
- `v_judete`: harta națională, pe județ: `nr_atr`, `mw_aprobat` (total, fotovoltaic, stocare), `mwp_construit`, `mwp_in_constructie`, `nr_santiere`, `nr_legate_de_atr`, `procent_vizibil_pe_teren` = (construit + în construcție) / `dc_ac` / aprobat. Duplicatele nu se numără.

### `parametri`

| Cheie | Valoare | Folosită la |
|---|---|---|
| `mwp_pe_ha` (`_min`, `_max`) | 0,70 (0,50–0,90) | MWp estimați din suprafața gardului, când pipeline-ul nu dă MWp |
| `dc_ac` | 1,20 | conversia MWp (DC) → MW din ATR (AC) |

Valorile sunt aproximări de pornire; echipa de validare le poate corecta pe parcurile CHECK (`UPDATE parametri SET valoare = ... WHERE cheie = ...`).

## Radarul de termene ANRE (migrările 004 și 006)

Pentru fiecare ATR peste 1 MW: regula din Ordinul ANRE 15/2026, PIF-ul estimat de operator, datele PIF din alte surse și ce s-a văzut pe teren, într-un singur semnal. Definițiile și ce **nu** spune radarul: [`docs/decizii/2026-12-09_radar-termene.md`](../docs/decizii/2026-12-09_radar-termene.md).

### `termene_legale`

| Coloană | Tip | Note |
|---|---|---|
| `cheie` | text, cheie | ex. `anre_15_2026_art_v` |
| `data` | dată | termenul |
| `confirmat` | bool | `false` cât timp data intrării în vigoare a ordinului nu e sigură |
| `descriere`, `sursa` | text | ce cere legea și de unde știm |

Două rânduri, amândouă neconfirmate: `anre_15_2026_art_v` (25 mai 2027, 12 luni de la intrarea în vigoare presupusă) și `anre_15_2026_art_v_prelungit` (25 mai 2028, cu prelungirea; după art. V alin. 4, prelungirea e doar pentru contractele încheiate în 2026). Datele nu stau în `parametri`, care ține doar numere. Se schimbă cu `UPDATE`, fără migrare.

### Funcții

- `azi_ro()`: ziua de azi în România. Baza rulează în UTC; fără ea, între 00:00 și 02:00 (03:00 vara) un PIF ar ieși „depășit” sau nu după oră.
- `regula_etapa(etapa)`: textul liber din `atr.etapa` → `contract`, `doar_atr` sau `necunoscut`. Compară fără diacritice, cu litere mici și un singur spațiu. Tabelul cu toate valorile din listă e în decizie.

### `pif_alte_surse` (migrarea 006)

Date PIF din alte surse decât lista Guvernului, legate de un ATR. Nu schimbă `atr`: PIF-ul din listă rămâne cel al operatorului. Se încarcă din `backend/date_brute/pif_alte_surse.csv` cu `importa_pif_alte_surse.py` (pasul 5 din `incarca_tot.py`); fiecare rulare înlocuiește tot conținutul tabelului.

| Coloană | Tip | Note |
|---|---|---|
| `id` | bigint, cheie | |
| `atr_id` | bigint → `atr`, poate fi NULL | după `numar_atr` + `cui`; fără CUI, după `numar_atr` + `titular` (fără litere mari, diacritice, spații în plus). NULL când nu găsim exact un ATR |
| `numar_atr`, `cui`, `titular`, `judet` | text | cum apar în sursă; `cui` fără „RO” și spații |
| `mw_atr` | numeric(9,3) | MW-ul ATR-ului, după sursă; importul avertizează când diferă de `atr.mw` |
| `tip_sursa` | text | `cfd_data_tinta`, `declaratie_companie` sau `pus_sub_tensiune` (CHECK) |
| `data` | dată | ultima zi a perioadei, după `precizie` (T4 2027 → 31.12.2027) |
| `precizie` | text | `zi`, `luna` sau `trimestru` (CHECK) |
| `mw_acoperit` | numeric(9,3) | MW la care se referă data; un CfD acoperă doar o parte din ATR |
| `sursa_url` | text | linkul sursei, doar `http(s)://` (CHECK) |
| `sursa_publicata_la` | dată | |
| `potrivire` | text | cum am legat linia de ATR (ex. `nume`) |
| `cui_confirmat` | bool | `da` / `nu` în CSV; pe 10 decembrie, `false` peste tot |
| `nota` | text | |

### `v_radar_termene`

Un rând pe ATR cu `mw > 1`, construit peste `v_atr` (care nu se schimbă):

| Coloană | Note |
|---|---|
| coloanele ATR-ului | `id`, `numar`, `titular`, `cui`, `judet`, `mw`, `operator`, `etapa`, `pif_text`, `stare_pif`, `data_pif`, `an_pif`, ... |
| `regula` | `regula_etapa(etapa)` |
| `data_pif_calcul` | `data_pif`, sau 31 decembrie din `an_pif` când lista dă doar anul |
| `stare_teren`, `sursa_teren` | detecția confirmată (cea mai avansată, dacă sunt mai multe; `sursa_teren = 'detectie'`), altfel etapa parcului din setul de adevăr care trimite la ATR prin `atr_numar` (`'setul_de_adevar'`, cu `parc_id`), altfel `fara_santier_legat` = **neverificat pe teren**, nu „nimic construit” |
| `azi` | `azi_ro()` |
| `semnal` | în ordinea priorității: `anulat`, `construit`, `pif_depasit_dar_cfd`, `pif_depasit_neverificat`, `pif_depasit_santier`, `pif_depasit_teren_gol`, `in_termen`, `termen_alta_sursa`, `alta_sursa_depasita`, `fara_pif`. `in_termen` doar pentru un PIF estimat azi sau mai târziu; `pif_depasit_dar_cfd` = PIF din listă trecut, dar o dată CfD azi sau mai târziu; `termen_alta_sursa` / `alta_sursa_depasita` = fără PIF în listă, cu un termen din altă sursă în viitor / doar trecute și nimic pus sub tensiune; restul (fără dată, „retehnologizat”) e `fara_pif`. O punere sub tensiune nu face ATR-ul `construit` |
| `zile_depasire` | zile de la PIF-ul estimat din listă, dacă a trecut |
| `data_cfd`, `mw_cfd` | (006) data țintă CfD (cea mai târzie, dacă sunt mai multe) și MW acoperiți (suma); NULL fără CfD |
| `alte_surse` | (006) jsonb: lista datelor din alte surse legate de ATR, `{tip, data, precizie, mw, url, nota}`, după dată; `[]` când nu sunt |
| `conflict_surse` | (006) bool: sursele de termen (PIF estimat din listă, data CfD, data anunțată de firmă) nu sunt de acord dacă termenul a trecut: una e înainte de azi, alta azi sau după |
| `firma_infiintata`, `firma_salariati`, `firma_cifra_afaceri`, `an_bilant`, `firma_stare`, `firma_active`, `firma_den_caen` | (007) din `firme_anaf`, după CUI; NULL când n-avem date ANAF sau lista nu dă CUI-ul |
| `garantie_ai_eur` | (007) `mw * 30000`: garanția de 30 EUR/kW cerută la autorizația de înființare (Ordinul ANRE 16/2026, după rezumatul CMS din 28.05.2026); există și fără date ANAF |

Migrările 006 și 007 refac vederea cu `CREATE OR REPLACE VIEW`: coloanele vechi rămân în aceeași ordine, cele noi sunt la final.

**Atenție:** o migrare viitoare care reface `v_atr` (ca 003, cu `DROP VIEW`) trebuie să șteargă întâi `v_radar_termene` și s-o refacă în același fișier, în varianta din 007. Nu folosiți `CASCADE`: ar șterge radarul fără niciun mesaj.

## Firmele din spatele avizelor (migrarea 007)

### `firme_anaf`

Un rând pe CUI din `atr`, din datele publice ANAF: registrul TVA și ultimul bilanț găsit (2025, altfel 2024). Se încarcă din răspunsurile păstrate în `backend/date_brute/cache/anaf/<data interogării>/` cu `descarca_anaf.py importa` (pasul 6 din `incarca_tot.py`, fără internet); descărcarea e separată (`descarca_anaf.py descarca`). Fiecare import înlocuiește tot tabelul. Datele descriu firma care deține avizul, nu proiectul.

| Coloană | Tip | Note |
|---|---|---|
| `cui` | text PK | |
| `gasit_registru` | bool | false: ANAF a pus CUI-ul în `notFound` (CUI greșit în listă sau firmă necunoscută) |
| `denumire`, `data_inregistrare`, `cod_caen` | text, date, text | din registrul TVA |
| `stare` | text | `activa`, `inactiva` (inactivă fiscal), `dizolvata` („DIZOLVARE FARA LICHIDARE(FUZIUNE)”), `radiata` („RADIERE” sau data radierii) |
| `stare_text` | text | cum o scrie ANAF |
| `judet_sediu` | text | codul județului sediului social |
| `an_bilant` | smallint | anul bilanțului folosit; NULL = n-am găsit bilanț nici pe 2025, nici pe 2024 |
| `cifra_afaceri`, `profit_net`, `active` | numeric, lei | cifra de afaceri netă; profitul net minus pierderea netă (negativ = pierdere); active imobilizate + circulante |
| `salariati` | integer | numărul mediu de salariați |
| `caen_bilant`, `den_caen` | text | codul CAEN declarat în același bilanț și descrierea lui, cum o scrie ANAF; pot diferi de `cod_caen` din registru |
| `descarcat_la` | date | data interogării |
| `sursa` | text | serviciile web ANAF folosite |

Indicatorii bilanțului se recunosc după text (`val_den_indicator`), nu după cod. Un bilanț lipsă sau un indicator care lipsește rămâne NULL, nu 0 (un CHECK cere ca fără `an_bilant` toate cifrele să fie NULL).

## Ce urmează

Contractele CfD complete și tranzacțiile, legate de `companii` și `atr`, într-o migrare nouă (`008_...` sau mai departe). Datele țintă CfD sunt deja în `pif_alte_surse`.

Schema se schimbă doar printr-o migrare nouă (`008_...sql`; 005 e rezervat pentru `backend/harta-construit`); migrările deja aplicate nu se editează.
