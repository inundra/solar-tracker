# Demo MWitness: pornire și scenariul de 3 minute

Pentru predarea din 11 decembrie 2026 (issue #45). Demo-ul rulează local, cu datele reale din repo.

## Pornire (o singură comandă)

Cu Docker Desktop pornit, din rădăcina repo-ului:

```bash
docker compose -f backend/docker-compose.yml up --build
```

Prima pornire durează 2–3 minute (imaginea și conturul județelor se descarcă o dată). La fiecare pornire baza se reface de la zero din datele din repo (`backend/src/incarca_tot.py`). Când apare `Harta: http://localhost:8000/`, deschideți adresa în browser.

Fără Docker: PostgreSQL + PostGIS local, apoi `bash backend/incarca_tot.sh` și `uvicorn api:app --app-dir backend/src` (detalii în `backend/README.md`).

Ce intră în demo, dacă există pe calculatorul de pe care rulați:
- `pipeline/outputs/*.json`: ieșirile rulării finale a pipeline-ului (#41), importate automat;
- `pipeline/data/timelapse/<site_id>.gif`: GIF-urile time-lapse (`python -m src.timelapse --all`, în `pipeline/`);
- `backend/date_brute/cache/osm_solar_romania.geojson` și `tz_sam_romania.geojson`: parcurile construite (#39).

Ce lipsește se sare, cu un mesaj, iar harta merge oricum.

### Înainte de prezentare (cu o zi înainte)

1. Porniți demo-ul o dată pe laptopul de prezentare, cu internet, ca să se descarce tot.
2. Verificați `http://localhost:8000/api/sanatate`: 1.432 ATR-uri, 26 de parcuri, detecții > 0 după #39/#40.
3. Deschideți o dată fiecare link din scenariu, ca să fie în cache.
4. Înregistrați scenariul (OBS sau înregistrarea de ecran a sistemului) ca rezervă (#50). Dacă demo-ul live nu pornește, rulați înregistrarea.

## Scenariul (3 minute)

| # | Timp | Ce faceți | Ce spuneți |
|---|---|---|---|
| 1 | 0:00–0:30 | Deschideți `http://localhost:8000/`. Arătați cifrele de sus: MW aprobați, MWp construiți, în construcție. | „Guvernul a publicat 1.432 de ATR-uri, peste 81 GW aprobați. Nimeni nu verifică pe teren dacă se construiește ceva. Noi verificăm din satelit.” |
| 2 | 0:30–1:00 | În „Caută proiect sau ATR” scrieți CUI-ul `1590082` (OMV Petrom). Apare compania și lista ATR-urilor ei, cu coloana „Pe teren”. | „Un investitor sau o bancă pornește de la o companie: 16 ATR-uri, 224 MW. Pentru fiecare vedem dacă există un șantier legat.” |
| 3 | 1:00–1:30 | Ștergeți căutarea. Pe hartă, click pe Dolj, apoi pe Gorj: popup-ul arată aprobat față de construit și % vizibil pe teren. | „Pe județe: Dolj are 173 de ATR-uri și 5,5 GW aprobați. Cât din asta se vede pe teren? Asta e golul legal pe care îl umplem.” |
| 4 | 1:30–2:30 | Deschideți `http://localhost:8000/#parc/DB-001` (parcul de test, Titu, Enery, 54 MWp). Arătați banda lunară (adevăr față de pipeline), time-lapse-ul și jurnalul. Apoi `#parc/GJ-001` (Tismana 1, în construcție). | „Pentru fiecare proiect: etapa lună de lună, din imagini Sentinel-2 gratuite. Fiecare etapă are dovada: data imaginii, tile-ul, cât de senin era cerul.” |
| 5 | 2:30–3:00 | Click pe „Raportul de dovezi datat”. | „Asta primește clientul: un raport datat, cu sursele, pe care îl poate pune în dosarul de finanțare sau trimite la ANRE.” |

Adrese directe, utile dacă vă pierdeți în timpul demo-ului:
- harta națională: `http://localhost:8000/`
- compania: `http://localhost:8000/#companie/1590082`
- parcul de test: `http://localhost:8000/#parc/DB-001` (Titu); în plus, Stâlpu 2: `#parc/BZ-002`
- un parc în construcție: `http://localhost:8000/#parc/GJ-001`
- documentația API: `http://localhost:8000/docs`

## Dacă ceva nu merge

| Problemă | Ce faceți |
|---|---|
| `port is already allocated` (5432 sau 8000) | Opriți PostgreSQL-ul local sau alt server, ori schimbați portul din stânga în `backend/docker-compose.yml`. |
| Harta fără contururi de județ | N-a fost internet la prima pornire; harta folosește cercuri pe reședințe. Reporniți cu internet o dată. |
| „Time-lapse-ul nu e disponibil” | Lipsesc GIF-urile din `pipeline/data/timelapse/`; cereți-le echipei Pipeline sau sariți peste acest pas. |
| Fundalul hărții e gri | Fără internet, harta de fond OpenStreetMap nu se încarcă; restul merge. Folosiți înregistrarea. |
