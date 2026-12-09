# Demo MWitness: pornire și scenariul de 3 minute

Pentru predarea din 11 decembrie 2026 (issue #45, #50). Demo-ul arată datele reale din repo: lista ATR a Guvernului, setul de adevăr (26 de parcuri, 9 verificate lună de lună) și imaginile Sentinel-2 citate pentru fiecare lună.

## Pornire

Trei variante, de la cea mai sigură la cea completă:

1. **Linkul publicat** (nu trebuie instalat nimic): pagina MWitness din Claude, pe care Alex o poate partaja cu echipa sau juriul. Merge și de pe telefon.
2. **Local, fără bază și fără Docker** (doar Python 3, merge și fără internet), din rădăcina repo-ului:

   ```bash
   python backend/demo.py
   ```

   Se deschide singur <http://localhost:8000/>.
3. **Complet, cu baza și API-ul** (Docker Desktop pornit):

   ```bash
   docker compose -f backend/docker-compose.yml up --build
   ```

   Prima pornire durează 2–3 minute. Interfața e la <http://localhost:8000/>, documentația API la <http://localhost:8000/docs>, harta veche la `/harta`.

Interfața (`backend/web/app/`) citește doar pachetul `backend/web/app/json/`, care e în repo. Ca să-l refaceți după date noi (de exemplu ieșirile finale ale pipeline-ului în `pipeline/outputs/`):

```bash
bash backend/incarca_tot.sh                 # baza, din datele din repo
python backend/src/imagini_sentinel.py      # imaginile Sentinel-2 (arhiva publică AWS, ~5 min)
python backend/src/exporta_demo.py          # pachetul interfeței
```

### Înainte de prezentare

1. Deschideți o dată demo-ul pe laptopul de prezentare (varianta 2 merge și fără internet).
2. Treceți o dată prin scenariul de mai jos, cu adresele directe.
3. Înregistrați scenariul (OBS sau înregistrarea de ecran a sistemului) ca rezervă (#50).

## Scenariul (3 minute)

| # | Timp | Ce faceți | Ce spuneți |
|---|---|---|---|
| 1 | 0:00–0:30 | Pagina de start (`#harta`). Arătați cifrele de sus și harta pe județe. | „Guvernul a publicat 1.432 de ATR-uri: 81.637 MW aprobați în rețea, la 847 de companii. Nimeni nu verifică public dacă se construiește ceva. Noi verificăm din satelit, lună de lună.” |
| 2 | 0:30–1:00 | Click pe Dolj pe hartă (sau în lista din dreapta). | „Pe județe: Dolj are 5.478 MW aprobați. Vedem cei mai mari titulari și parcurile pe care le-am verificat aici, de exemplu Ișalnița.” |
| 3 | 1:00–2:15 | Deschideți Titu (`#parc-DB-001`). Apăsați „Pornește”, apoi „Înainte / după” și trageți linia peste imagine. | „Titu, 54 MWp. Fiecare pătrățel e o lună, citită pe o imagine Sentinel-2 anume: teren gol până în aprilie 2025, șantier din mai, panouri din august, gata în martie 2026. Linia galbenă e gardul parcului.” |
| 4 | 2:15–2:40 | Apăsați „Raportul de dovezi datat”. | „Asta primește clientul: un raport datat, cu ID-ul fiecărei imagini, pe care oricine îl poate verifica. Îl pune în dosarul de finanțare sau îl trimite la ANRE.” |
| 5 | 2:40–3:00 | În căutarea de sus scrieți `1590082` și alegeți OMV Petrom. | „Un investitor sau o bancă pornește de la o companie: OMV Petrom are 16 ATR-uri, 224 MW. Pentru fiecare vom ști dacă există un șantier pe teren.” |

Adrese directe (se adaugă după adresa demo-ului, de exemplu `http://localhost:8000/#parc-DB-001`):

- harta națională: `#harta`; un județ: `#judet-DJ`
- parcul de test, Titu: `#parc-DB-001`
- un parc în construcție, Tismana 1: `#parc-GJ-001`
- toate parcurile verificate: `#parcuri`
- compania OMV Petrom: `#companie-1590082`; ATR-urile unui județ: `#atr-DJ`
- sursele datelor: `#despre`

## Ce să spuneți dacă vă întreabă

- **„Detectează automat?”** Pipeline-ul (Sentinel-2 + Sentinel-1, Google Earth Engine) dă etapa și MWp pe cele 6 parcuri de studiu. Demo-ul arată setul de adevăr verificat de echipă, cu aceleași imagini pe care se măsoară pipeline-ul. Când ieșirile rulării finale sunt în `pipeline/outputs/`, comenzile de mai sus le adaugă în interfață.
- **„De ce nu e legat fiecare parc de ATR-ul lui?”** Lista Guvernului dă titularul, CUI-ul, puterea și județul, dar nu locul. Legătura se confirmă de un om, cu sursa. Asta e exact golul pe care îl umplem.
- **„De unde sunt imaginile?”** Copernicus Sentinel-2 L2A, 10 m pe pixel, din arhiva publică de pe AWS. Gratuite, cu o imagine nouă la câteva zile.

## Dacă ceva nu merge

| Problemă | Ce faceți |
|---|---|
| `port is already allocated` sau portul 8000 ocupat | `python backend/demo.py 8080` și deschideți <http://localhost:8080/>. |
| Harta fără fundal OpenStreetMap | Normal fără internet sau pe linkul publicat: harta rămâne pe contururile județelor. |
| „Nu pot încărca datele” | Lipsește `backend/web/app/json/`; rulați `python backend/src/exporta_demo.py` sau folosiți linkul publicat. |
