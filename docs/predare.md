# Predarea din 11 decembrie 2026

**Issue:** #53 (repetiția și predarea), #54 (planul pe zile) · Responsabil general: Alexandru (team lead)

Lista de mai jos se bifează joi seara și vineri dimineață. Ce e marcat **[om]** nu se poate face din repo: trebuie făcut de cineva din echipă.

## Ce predăm și unde

| Ce | Unde | Cine încarcă | Gata când |
|---|---|---|---|
| Repo-ul | <https://github.com/inundra/solar-tracker>, ramura `main` (tag `predare-2026-12-11`) | Alexandru | `main` înghețat joi seara; tag-ul pus vineri dimineață |
| Pitch deck-ul (PDF) | `business/pitch/` + linkul din formularul de predare | Business | PDF exportat joi seara |
| Video-ul demo (2–3 min) | link în `business/video/README.md` (fișierul nu intră în repo) | Business | linkul merge dintr-o fereastră privată |
| Demo-ul live | laptopul de prezentare, `docker compose -f backend/docker-compose.yml up --build` | Date/Backend | pornit o dată joi, cu internet (vezi `docs/demo.md`) |
| Metricile finale | `validare/rezultate/metrici_finale.md` | Setul de adevăr + Pipeline | cifrele din deck sunt aceleași cu cele din fișier |

Ora-limită și formularul de predare: **[om]** de completat de Alexandru din anunțul organizatorilor Rospin.

## Joi, 10 decembrie

- [ ] **[om]** Repetiție cu toată echipa, cronometrată, cu demo-ul live; notați timpul pe fiecare secțiune în `business/pitch/script.md`.
- [ ] Toate PR-urile deschise sunt fie unite, fie închise cu motiv.
- [ ] `main` înghețat joi seara: după asta doar corecturi de text.
- [ ] Rezervele pregătite:
  - [ ] deck-ul în PDF;
  - [ ] video-ul demo;
  - [ ] capturi de ecran cu harta națională, pagina parcului de test (Titu, `#parc/DB-001`) și raportul de dovezi, puse lângă PDF.
- [ ] Laptopul de prezentare: demo pornit o dată, fiecare link din scenariu deschis o dată (cache), încărcătorul în geantă.

## Vineri, 11 decembrie

- [ ] Tag pe `main`: `git tag predare-2026-12-11 && git push origin predare-2026-12-11`.
- [ ] **[om]** Încărcați linkurile (repo, deck, video) în formularul de predare, înainte de ora-limită.
- [ ] **[om]** Demo-ul pornit pe laptop cu 30 de minute înainte de prezentare; dacă nu pornește, se rulează video-ul.
- [ ] Toate issue-urile din milestone-ul „Predare 11 dec” sunt închise.

## Dacă ceva nu merge în ziua predării

| Problemă | Rezerva |
|---|---|
| Demo-ul live nu pornește | video-ul demo, apoi capturile de ecran |
| Proiectorul nu ia laptopul | PDF-ul deck-ului de pe stick / alt laptop |
| Întrebări despre cifre | `validare/rezultate/metrici_finale.md` și `pipeline/LOG.md` deschise într-un tab |
