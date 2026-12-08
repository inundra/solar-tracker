# MWp: ținta de ±8% nu se atinge, raportăm un interval (pipeline P8, P12, P13)

**Data:** 8 decembrie 2026 · înlocuiește punctul 4 (min–max) din `2026-12-01_praguri-etapa-mwp.md`

## Context

MWp se calculează ca suprafață de panouri × densitate (MWp/ha), cu densitatea luată din alte parcuri cu MWp public. Prima calibrare (Titu și Văcărești) a ratat cu −88% și +736%. Am făcut trei schimbări, fiecare verificată pe imagini:

1. **Suprafața de panouri vine dintr-o mască pe pixel pe un an**, nu din media pe scenă. Un pixel e panou dacă e clasat panou în cel puțin jumătate din scenele lui clare din aprilie–octombrie, pe ultimele 12 luni, și are cel puțin 6 scene clare (`panel_mask`, `pipeline/src/panelmask.py`; o singură scenă pe zi). Iarna, apa și solul închis la culoare nu mai sunt citite ca panouri: parcurile neconstruite au acum ~0 ha (înainte 31–129 ha).
2. **Trei parcuri noi doar pentru calibrare** (rol `CALIB`, fără ieșire, fără etichete): Rătești 155 MWp, Studina 174 MWp, Ciorani 1+2 85 MWp. Contururile le-am desenat din imagini Sentinel-2 (2024 și 2026), iar MWp e din presă, cu sursa în `pipeline/config/sites.yaml`.
3. **Densitățile diferă real între parcuri:**

| Parc | Panouri cartate | MWp raportat | MWp/ha |
|---|---|---|---|
| Văcărești | 108 ha | 126 | 1,16 |
| Ciorani 1+2 | 70 ha | 85 | 1,21 |
| Rătești | 118 ha | 155 | 1,31 |
| Studina | 110 ha | 174 | 1,58 |
| Titu | 19 ha | 54,28 | 2,91 |

Diferențele (trackere sau structuri fixe, distanța dintre rânduri, puterea modulelor) dau o împrăștiere de cam ±15% în jurul valorii de 1,3 MWp/ha.

## Decizie

1. **Raportăm MWp doar ca interval** (planul B din README): ±8% nu se atinge cu un singur factor de densitate la 10 m.
2. **Intervalul folosește cuartilele 25–75% ale densităților celorlalte parcuri**, nu min–max, lărgite cu 8% la fiecare capăt (`mwp.density_quantiles: [0.25, 0.75]`). Cu min–max, un singur parc atipic (Titu) făcea intervalul de trei ori mai lat.
3. **Titu nu intră în calibrare** (`calibration: false` în `sites.yaml`). Masca prinde doar ~60% din panourile lui (verificat pe imagini), iar densitatea lui iese de 2× față de celelalte. Rămâne parc CHECK: MWp-ul lui raportat îl evaluează în continuare.
4. **`panel_area_ha` din ieșire înseamnă acum** suprafața pixelilor clasați panou în majoritatea scenelor clare dintr-un an, nu media fracției pe ultimele 45 de zile. Schema ieșirii nu se schimbă. Echipa Date/Backend trebuie să știe.

## Rezultat (fiecare parc evaluat din celelalte trei)

**Atenție: nu e o măsurătoare curată.** Cuartilele 25–75% și scoaterea lui Titu (la fel și lunile aprilie–octombrie) le-am ales după ce am văzut erorile pe aceleași parcuri. Cifrele de mai jos sunt deci prea optimiste. Regula rămâne înghețată așa. Precizia o măsurăm abia pe parcurile de calibrare următoare (Părău 1, Călugăreni etc.), care n-au participat la alegere.

| Parc | Interval estimat (MWp) | Raportat | În interval | Eroare la mijlocul intervalului |
|---|---|---|---|---|
| Ciorani 1+2 | 80–110 | 85 | da | +12% |
| Rătești | 129–178 | 155 | da | −1% |
| Studina | 120–150 | 174 | nu | −22% |
| Văcărești | 126–169 | 126 | da (la limită) | +17% |

## Rămâne deschis

- Masca subestimează parcurile cu panouri închise la culoare și dense (Titu) și pe cele terminate de mai puțin de un an (Ișalnița). Studina are 110 ha cartate față de 164 ha de teren publicate.
- Mai multe parcuri de calibrare (Părău 1, Călugăreni, Kinisi, Șimleu cu structuri fixe), după ce confirmăm dacă MW-ul publicat e DC sau AC.
- Echipa Setul de adevăr: verificați dacă Rătești, Studina sau Ciorani sunt și în datele voastre de validare. Pipeline-ul nu are voie să le citească.
