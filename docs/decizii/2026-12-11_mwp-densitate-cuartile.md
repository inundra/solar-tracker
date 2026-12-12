# MWp: densitatea rămâne pe cuartile, modelul după mărimea măștii a fost respins (pipeline P21a, P24)

**Data:** 11 decembrie 2026 · confirmă punctul 2 din `2026-12-08_mwp-interval.md`

## Context

MWp se calculează ca suprafață de panouri × densitate (MWp/ha). Densitatea vine din celelalte parcuri cu MWp public, fiecare parc fiind evaluat fără el însuși.

Pe cele 11 parcuri evaluate, parcurile cu mască mai mare au densitate mai mică (corelație −0,71 cu logaritmul suprafeței). În P21a am încercat o densitate care depinde de mărime: `densitate = 2,306 − 0,257 · ln(ha mască)` (`mwp.density_model: log_area`). Pe aceleași 11 parcuri, eroarea medie a scăzut de la 24,3% la 19,7%, iar intervalul conținea valoarea reală la 7 din 11, nu la 5. Modelul a fost pus în `main` (`fec48ff`), dar **nu a ajuns în nicio arhivă predată**. Arhiva `7401eb8` e dinainte, iar `458e29e` e după revenire.

Câștigul era însă in-sample: modelul a fost ales după ce am văzut erorile pe aceleași parcuri.

## Verificare pe parcuri care n-au participat la alegere

| Set | Cuartile (`quantile`) | După mărime (`log_area`) |
|---|---|---|
| 21 parcuri OSM de test, toate | eroare mediană 31,0%, în interval 11 din 21 | 67,5%, în interval 2 din 21 |
| aceleași, doar cele ≥ 20 MW (11) | eroare medie 31,2%, în interval 7 din 11 | 45,2%, în interval 2 din 11 |
| Răscăeți (80 MWp, parc nou) | +2,6%, în interval | +8,0%, în interval |
| Mihăilești (63 MWp, parc nou) | −1,4%, în interval | +9,9%, în interval |

Rândul Ariceștii nu contează: poligonul folosit e un parc construit înainte de 2022, nu parcul Engie.

În plus, dreapta după logaritm coboară nerealist la parcurile mari: 0,77 MWp/ha la 400 ha și 0,62 la 700 ha, sub orice parc cunoscut. Iar banda ei de eroare era calculată pe aceleași parcuri pe care a fost potrivită, deci era prea îngustă.

## Decizie

1. **Densitatea rămâne pe cuartilele 25–75% ale celorlalte parcuri** (`mwp.density_model: quantile`, ca în `2026-12-08_mwp-interval.md`). Codul pentru `log_area` rămâne în `pipeline/src/mwp.py`, dar nu e folosit.
2. **Un model ales pe parcurile evaluate nu intră în producție** până nu e verificat pe parcuri care n-au participat la alegere. Aici, setul de test OSM a arătat supraînvățarea: 2 din 21 față de 11 din 21.

## Rezultat (ieșirile `458e29e`)

- Cele 15 parcuri inițiale au aceleași cifre MWp ca arhiva `7401eb8`: eroare medie la mijlocul intervalului 24,3%, valoarea reală în interval la 5 din 11 (in-sample).
- Pe cele 2 parcuri noi, scorate o singură dată: Răscăeți +2,6% și Mihăilești −1,4%, ambele în interval. Două parcuri sunt un semnal timpuriu, nu o măsură a erorii.

## Ce trebuie să știe echipele

- **Date/Backend:** schema nu se schimbă. Valorile MWp din arhiva `458e29e` coincid cu `7401eb8` pentru cele 15 parcuri. Ieșirile generate local între `fec48ff` și `77d4d97` (cu `log_area`) nu se folosesc.
- **Validare:** nimic de schimbat. Confirmarea AC/DC pentru Teiuș și Călugăreni (întrebarea P22) poate muta erorile MWp mai mult decât orice model de densitate.
