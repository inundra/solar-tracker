# Video-ul demo MWitness (#50)

O înregistrare de 2:32 a demo-ului, după scenariul din [docs/demo.md](../../docs/demo.md). E și rezerva dacă demo-ul live nu merge. Nu are sunet: ce spune prezentatorul apare ca subtitrare.

**Fișierul:** `MWitness-demo.mp4` (1440×900, 7 MB), în fișierele proiectului MWitness din Claude (`demo-mwitness/`). Video-ul nu intră în repo. După ce îl urcați pe Drive sau YouTube, puneți linkul aici:

- Link: _(de completat)_

## Ce se vede

| Timp | Ecran | Subtitrarea |
|---|---|---|
| 0:00 | Harta pe județe | Statul a dat 1.432 de ATR-uri: 82 GW, la 847 de companii. Nimeni nu verifică pe teren dacă se construiește. |
| 0:20 | Județul Dolj | Dolj are 5.478 MW aprobați; parcurile verificate aici și cine are cei mai mulți MW. |
| 0:35 | Parcul Titu (`#parc-DB-001`), „Redă” | Fiecare pătrățel e o lună: teren gol până în aprilie 2025, șantier din mai, panouri din august, gata în martie 2026. |
| 1:10 | „Înainte și după”, linia trasă peste imagine | Ianuarie 2024 față de decembrie 2026; linia galbenă e gardul parcului. |
| 1:25 | Raportul de dovezi | Raport datat, cu ID-ul fiecărei imagini. |
| 1:40 | Dovezile, lună de lună | Luna, etapa și imaginea Sentinel-2 folosită. |
| 1:55 | Căutare `1590082` → OMV Petrom | 16 ATR-uri, 224 MW, niciunul verificat încă pe teren. |
| 2:15 | Parcuri, filtrul „În construcție” | Cum se pornește demo-ul și unde e codul. |

## Cum se reînregistrează

Cu demo-ul pornit (`python backend/demo.py`) și Playwright instalat (`npm i playwright && npx playwright install chromium`):

```bash
node business/video/inregistreaza.js
ffmpeg -i business/video/video-brut/*.webm -c:v libx264 -pix_fmt yuv420p -movflags +faststart MWitness-demo.mp4
```

Altă adresă: `MWITNESS_URL=http://localhost:8080/ node business/video/inregistreaza.js`.
