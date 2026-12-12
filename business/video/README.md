# Video-ul demo MWitness (#50)

O înregistrare a demo-ului pe site-ul nou (12 decembrie 2026), după scenariul din [docs/demo.md](../../docs/demo.md). E și rezerva dacă demo-ul live nu merge. Nu are sunet: ce spune prezentatorul apare ca subtitrare.

**Fișierul:** `MWitness-demo.mp4` (1440×900), în fișierele proiectului MWitness din Claude (`demo-mwitness/`). Video-ul nu intră în repo. După ce îl urcați pe Drive sau YouTube, puneți linkul aici:

- Link: _(de completat)_

## Ce se vede, în ordine

1. Pagina de start: lupa peste Titu, iulie 2024 în jur, iulie 2026 în cerc.
2. Harta: 1.432 de ATR-uri, 81,6 GW, 847 de companii; fiecare aviz ține loc în rețea.
3. Județul Dolj: MW aprobați, parcurile verificate aici, cine are cei mai mulți MW.
4. Parcul Titu (`#parc-DB-001`): „Redă” lună de lună, apoi „Înainte și după”.
5. Secțiunea „Ce spune modelul”: etapa modelului și cât de bine s-a potrivit cu verificarea echipei.
6. Raportul de dovezi.
7. Ctrl K → `1590082` → OMV Petrom: 16 ATR-uri, 224 MW, niciunul cu loc public.
8. Pagina Parcuri, filtrul „În construcție”.

## Cum se reînregistrează

Cu demo-ul pornit (`python backend/demo.py`) și Playwright instalat (`npm i playwright && npx playwright install chromium`):

```bash
node business/video/inregistreaza.js
ffmpeg -i business/video/video-brut/*.webm -c:v libx264 -pix_fmt yuv420p -movflags +faststart MWitness-demo.mp4
```

Altă adresă: `MWITNESS_URL=http://localhost:8080/ node business/video/inregistreaza.js`.
