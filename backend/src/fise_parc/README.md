# Fișa fiecărui parc (contur + o imagine pe lună)

Cum s-au făcut fișele din demo pentru parcurile fără contur în setul de validare (11 dec 2026):

1. `rf_train.py` antrenează local același Random Forest ca pipeline-ul (200 arbori, seed 42, benzile B2 B3 B4 B8 B11 B12 + NDVI NDBI BSI) pe punctele din `pipeline/labels/`. Pixelii se citesc din arhiva publică Sentinel-2 COG de pe AWS (`rfcommon.py`).
2. `cand.py ID lat lon latura tile` rulează modelul pe 4 scene de vară 2026, votează pe pixel și scoate zonele „panou” ca poligoane numerotate.
3. Fiecare poligon a fost verificat pe imagine: câmpurile și bălțile prinse greșit au fost scoase (`contours.py`). Unde modelul a prins doar o parte (Iepurești GR-001) sau nu are încă ce vedea (Cornățelu DB-003), conturul e trasat manual și pagina spune asta.
4. `build_park.py` face decupajul pe tot parcul și alege cea mai senină imagine din fiecare lună 2024–2026.
5. `install.py` pune etapa din fiecare lună (verificată pe imagine; pentru parcurile din setul de validare, etapele de acolo), conturul și parcul vecin în `backend/date_brute/cache/imagini/`, apoi `exporta_demo.py` și `geometrii_parcuri.py`.

Contururile rezultate sunt în `backend/date_brute/contururi/`.
