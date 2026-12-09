# Arhitectura MWitness

**Issue:** #52 · Stare la 9 decembrie 2026

MWitness are patru părți, una pe echipă. Se leagă prin fișiere cu format fix, nu prin cod comun: fiecare echipă poate lucra și testa singură.

```mermaid
flowchart LR
    subgraph Surse["Surse publice"]
        S2["Sentinel-2 L2A<br/>+ Cloud Score+"]
        S1["Sentinel-1 GRD<br/>VV / VH"]
        ATR["Lista Guvernului<br/>cu ATR-uri (PDF)"]
        OSM["OSM / TZ-SAM<br/>parcuri construite"]
    end

    subgraph Pipeline["pipeline/ (Pipeline Satelitar)"]
        EE["Earth Engine:<br/>extragere serii<br/>src/extract.py"]
        CSV["data/timeseries/site_id.csv<br/>(cache, local)"]
        PY["Python pur, testat offline:<br/>stage.py · mwp.py · evidence.py"]
        OUT["outputs/site_id.json<br/>CONTRACT.md"]
        GIF["data/timelapse/site_id.gif"]
    end

    subgraph Validare["validare/ (Setul de adevăr)"]
        GT["parcuri.csv<br/>stadii_lunare.csv<br/>proiecte_cartate/*.geojson"]
        MET["rezultate/<br/>metrici_finale.md"]
    end

    subgraph Backend["backend/ (Date / Backend)"]
        DB[("PostgreSQL + PostGIS<br/>ATR-uri, companii,<br/>detecții, stadii, dovezi")]
        LINK["leaga_atr.py<br/>detecție → ATR<br/>(confirmat de om)"]
        API["FastAPI: api.py<br/>harta + raport de dovezi"]
    end

    subgraph Business["business/"]
        PITCH["pitch, BMC,<br/>preț, piață"]
    end

    S2 --> EE
    S1 --> EE
    EE --> CSV --> PY --> OUT
    EE --> GIF
    ATR -->|extrage_atr_pdf.py| DB
    OSM -->|descarca_construite.py| DB
    OUT -->|importa_iesiri_pipeline.py| DB
    GIF --> API
    GT -->|importa_csv.py| DB
    DB <--> LINK
    DB --> API
    OUT -->|checks/check_run.py| MET
    GT --> MET
    MET --> PITCH
    API -->|demo| PITCH
```

## Pașii, pe scurt

| # | Pas | Unde | Intrare → ieșire |
|---|---|---|---|
| 1 | Extragere | `pipeline/src/extract.py` (Earth Engine) | conturul parcului din `config/sites.yaml` → serie de timp pe scenă: benzi, indici (NDVI, NDBI, BSI), ponderea pixelilor pe clase (panou, teren gol, vegetație, altceva), Sentinel-1 VV/VH |
| 2 | Clasificare pixeli | `pipeline/src/classify.py` | punctele desenate de mână în `labels/` → random forest; fiecare parc e clasificat de un model antrenat **fără** el (leave-one-park-out) |
| 3 | Stadiu și date | `pipeline/src/stage.py` | seria → `neînceput` / `în construcție` / `construit` / `nesigur`, data defrișării și a modulelor, ca intervale între două imagini |
| 4 | MWp | `pipeline/src/panelmask.py`, `mwp.py` | suprafața de panouri (mască anuală pe pixel) × densitate MWp/ha calibrată pe **alte** parcuri → interval MWp și MWac |
| 5 | Dovezi | `pipeline/src/evidence.py`, `run.py` | fiecare schimbare de stadiu citează imaginile (data, produs, tile, cât de senin) → `outputs/<site>.json`, verificat cu `CONTRACT.schema.json` |
| 6 | ATR-uri | `backend/src/extrage_atr_pdf.py`, `importa_atr.py` | PDF-ul Guvernului → 1.432 de ATR-uri, 847 de companii (CUI), doar la nivel de județ |
| 7 | Detect-first | `backend/src/importa_iesiri_pipeline.py`, `descarca_construite.py`, `leaga_atr.py` | detecțiile din satelit (pipeline, OSM, TZ-SAM) intră în bază; pentru fiecare se propun ATR-uri candidate (județ, MW, titular); un om confirmă ([decizia](decizii/2026-11-26_detect-first.md)) |
| 8 | Hartă și rapoarte | `backend/src/api.py`, `raport.py`, `backend/web/` | harta națională (aprobat față de construit, pe județ), pagina proiectului (etape lunare, time-lapse, jurnal), căutare după titular / CUI, raport de dovezi datat |
| 9 | Validare | `validare/`, `pipeline/checks/check_run.py` | ieșirile pipeline-ului față de setul de adevăr verificat de mână → acuratețea etapei, eroarea la date (zile), eroarea MWp (%), IoU panouri |

## Regulile care țin părțile separate

- **Earth Engine doar extrage numere.** Toate deciziile (stadiu, date, MWp) sunt Python pur peste un CSV din cache: se testează offline (`pytest -q`) și nu consumă cota EE.
- **Setul de adevăr nu ajunge la antrenare.** `pipeline/tests/test_no_leakage.py` pică dacă vreun fișier din `pipeline/src/`, `labels/` sau `config/` pomenește `validare`.
- **Contractele sunt fișiere.** `pipeline/CONTRACT.md` (+ schema JSON) între Pipeline și Backend; `validare/schema_csv.md` (+ `valideaza_csv.py`) între Setul de adevăr și Backend.
- **Baza se reface de la zero dintr-o comandă** (`backend/src/incarca_tot.py`), deci nu există stare ascunsă: tot ce arată demo-ul vine din repo și din ieșirile pipeline-ului.
- **Un om confirmă legătura ATR → teren.** Algoritmul doar propune candidați; lista publică nu are locația.

## Ce nu e în repo (și de ce)

| Ce | Unde stă | De ce |
|---|---|---|
| Seriile de timp, măștile, GIF-urile | `pipeline/data/` pe calculatorul care a rulat | mari, se refac din Earth Engine |
| `pipeline/outputs/*.json` | `pipeline/outputs/` (gitignored), pe calculatorul care rulează demo-ul; #41 cere să fie puse și prin PR în repo | `incarca_tot.py` le importă de acolo, dacă există |
| OSM, TZ-SAM, conturul județelor | `backend/date_brute/cache/` | descărcate automat; TZ-SAM e CC BY-NC (doar necomercial) |
| Cheile Earth Engine | `~/.config/earthengine/` | nu intră niciodată în repo |

## Unde citiți mai departe

- Pipeline: [`pipeline/README.md`](../pipeline/README.md) (cum se rulează, ce înseamnă fiecare câmp), [`pipeline/APPROACH.md`](../pipeline/APPROACH.md) (de ce așa).
- Backend: [`backend/README.md`](../backend/README.md), tabelele în [`backend/schema.md`](../backend/schema.md).
- Setul de adevăr: [`validare/README.md`](../validare/README.md), [`validare/schema_csv.md`](../validare/schema_csv.md).
- Demo: [`docs/demo.md`](demo.md).
