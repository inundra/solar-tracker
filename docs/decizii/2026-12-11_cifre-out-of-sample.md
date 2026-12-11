# Ce cifre ale pipeline-ului citim ca cinstite (out-of-sample), pipeline P17, P18, P23

**Data:** 11 decembrie 2026

## Context

Regulile și pragurile pipeline-ului au fost alese privind scorurile pe parcurile evaluate. Pe acele parcuri, cifrele sunt deci **în eșantion**, adică optimiste. O cifră e cinstită (**out-of-sample**) doar pe un parc adăugat după înghețarea codului și scorat o singură dată, fără nicio ajustare după scor.

Toate cele 15 parcuri evaluate inițial au fost privite între timp, deci acum sunt toate în eșantion.

## Cifrele cinstite, așa cum au ieșit prima dată

| Parc (când) | Cod înghețat | Etapa corectă | MWp: interval față de raportat |
|---|---|---|---|
| Giurgiu (P17, 9 dec) | `8d89bfc` | **65%**; defrișare −205 zile, module +95 zile | [47,4; 96,5] față de 52: **în interval** (+38% la mijloc) |
| Teiuș (P18, 11 dec) | setările `35c8071` | **91%**; module −7 zile | [16,1; 23,3] față de 60,2: în afară (−67%) |
| Stâlpu 2 (P18) | setările `35c8071` | **11%** (zonă de schimbare de 0,1 ha, reparată apoi cu `zone_min_ha`) | fără MWp (fără dată a modulelor) |
| Stâlpu 1, Iepurești, Ghimpați (P18) | setările `35c8071` | fără stadii lunare | −31%, −15%, −39%: toate sub, niciunul în interval |
| Răscăeți, Mihăilești (P23, 11 dec) | `ac3e9e9` | fără stadii lunare | 80 → [67,4; 105,4], **+8,0%**; 63 → [54,0; 84,5], **+9,9%**: ambele în interval |

**Etapa, out-of-sample:** Giurgiu, Teiuș și Stâlpu 2 dau o medie de 56% (58% cu Giurgiu la 71%, după reparația zonei din 11 decembrie). Trei parcuri dau un ordin de mărime, nu o cifră precisă.

**MWp, out-of-sample:**
- Prima rundă P18 a arătat că parcurile noi și dense erau subestimate. Reparațiile ulterioare (ON2, ON3, ON6) au fost alese privind aceste parcuri, deci cifrele lor de acum sunt în eșantion.
- Cea mai bună măsură independentă e setul de **21 de parcuri OSM de test**, nefolosite nici la antrenare, nici la alegeri: intervalul conține valoarea etichetată la **11 din 21 (52%)**, iar la parcurile ≥ 20 MW la **7 din 11 (64%)**. Eroarea mediană a mijlocului e 31%. Etichetele OSM amestecă AC și DC, deci cifra e zgomotoasă.
- Cu densitatea de acum (`quantile`, decizia `2026-12-11_mwp-densitate-cuartile.md`), Răscăeți iese +2,6% și Mihăilești −1,4%. Aceste două parcuri au contribuit însă la acea decizie, deci cifrele cinstite rămân cele din tabel (+8,0%, +9,9%).
- Ariceștii (P23) nu contează: conturul folosit e un parc construit înainte de 2022, nu parcul Engie.

## Decizie

1. **În orice material** (README, deck, `validare/rezultate/metrici_finale.md`), fiecare cifră se marchează „în eșantion” sau „out-of-sample”.
2. **Cifrele de citat pentru v1 (`458e29e`):**
   - Etapa:
     - **80%** în eșantion pe 9 parcuri și etapa curentă corectă la **14 din 15**;
     - out-of-sample **~56–58% pe 3 parcuri** (Giurgiu 65%, Teiuș 91%, Stâlpu 2 11%).
   - MWp:
     - în eșantion eroare medie **24,3%**, valoarea reală în interval la **5 din 11**;
     - out-of-sample **11 din 21** parcuri OSM în interval;
     - pe parcurile noi, Răscăeți și Mihăilești sunt în interval (+8,0%, +9,9%).
3. Cifrele de 81% (6 parcuri) și 65% (Giurgiu) din 9 decembrie sunt înlocuite de cele de mai sus.

## Ce trebuie să știe echipele

- **Validare și Business:** PR-ul #80 (cifrele finale în metrici, README, script și deck) folosește încă cifrele din 9 decembrie și trebuie actualizat cu cele de la punctul 2.
- **Date/Backend:** nimic de schimbat.
