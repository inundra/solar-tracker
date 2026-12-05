# Pragurile pentru etapă și MWp (pipeline P5–P8)

**Data:** 1 decembrie 2026

## Context

Pipeline-ul decide etapa fiecărui parc (`neînceput`, `în construcție`, `construit`, `nesigur`) din fracțiile de clase pe fiecare imagine Sentinel-2: panouri, sol gol, vegetație, altceva. Fracțiile se calculează pe gard plus o zonă tampon de ~200 m. La Titu, de exemplu, parcul ocupă ~60 din 156 ha. Pragurile de pornire (`pipeline/config/params.yaml`) nu se potriveau cu asta.

## Decizie

1. **Defrișarea = scădere relativă a vegetației.** Vegetația trebuie să scadă cu cel puțin 40% (`veg_drop: 0.40`) față de mediana aceleiași luni din anii anteriori. Așa iarna nu e confundată cu defrișarea.
2. **Pragul de sol gol scade de la 0,50 la 0,25** (`bare_min`). Cu zona tampon inclusă, 0,50 nu putea fi atins. Se reglează la verificarea pe toate parcurile (P11).
3. **„Construit” doar după un platou stabil.** Fracția de panouri e considerată finală doar dacă a crescut cu cel mult 10% în ultimele 45 de zile (`plateau_growth: 0.10`).
4. **Densitatea MWp/ha nu se mai fixează de mână.** Se calculează pentru fiecare parc din celelalte parcuri cu MWp raportat: intervalul min–max, lărgit cu ±8% la fiecare capăt. Parcul evaluat nu intră niciodată în propria calibrare. Ișalnița rămâne deocamdată în afara calibrării.
5. **Etichete de antrenare:** punctele de panou se cer doar în parcurile construite (Titu, Văcărești, Ișalnița).

## Ce înseamnă

Toate valorile de mai sus schimbă datele și MW raportate. Rezultatele vor fi validate după ce echipa desenează etichetele (P5) și rulăm verificarea leave-one-park-out (P11).

## Rămâne deschis

Ce facem când imaginile Sentinel-2 clare lipsesc, dar radarul Sentinel-1 arată o schimbare clară. Acum etapa rămâne ultima cunoscută; alternativa e `nesigur`.
