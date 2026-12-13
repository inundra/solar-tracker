# Etape: pragurile schimbate după prima comparație cu adevărul de teren (pipeline P12, P12d, P12g, P18)

**Data:** 11 decembrie 2026 (schimbările s-au făcut între 9 și 11 decembrie) · completează `2026-12-01_praguri-etapa-mwp.md`

## Context

Prima comparație cu stadiile lunare ale echipei de validare (9 decembrie) a dat **36%** luni cu etapa corectă. Defrișarea ieșea cu circa doi ani prea devreme peste tot, iar modulele erau citite greșit pe scenele de iarnă.

Logica de etapă (`pipeline/src/stage.py`) a fost refăcută în pași. Fiecare prag de mai jos e în `pipeline/config/params.yaml`, secțiunea `stage`.

**Atenție: toate aceste praguri au fost alese după ce am văzut scorurile pe aceleași parcuri.** Cifrele „după” sunt deci în eșantion (prea optimiste). Cifrele cinstite sunt în `2026-12-11_cifre-out-of-sample.md`.

## Decizie

| Parametru | Înainte | Acum | De ce |
|---|---|---|---|
| `peak_months` (nou, P12) | – | mai–august | O defrișare sau apariția modulelor contează doar dacă se mențin toată vara următoare. O vară în care terenul se înverzește din nou înseamnă rotație de culturi, nu șantier. Dacă vara următoare nu s-a văzut încă, etapa e `nesigur`. |
| `panel_min` (P12d) | 0,20 | **0,10** | La Titu, construit, mediana fracției de panouri pe scenele de vară e 0,12, deci pragul de 0,20 nu era atins niciodată. Cel mai mare vârf de vară fără panouri, pe toate parcurile, e 0,091. |
| `max_lead_days` (nou, P12g) | – | **548** (18 luni) | O defrișare cu mai mult de 18 luni înainte de module (sau după ele) e agricultură, nu șantier. Pragul a fost fixat înainte de scor (avansul real la Ișalnița e ~400 de zile). Motivul: terenul lăsat pârloagă în 2023–2024 la Titu. |
| `plateau_growth` (P12g) | 0,10 | **0,15** | Un parc e `construit` abia când suprafața de panouri s-a stabilizat: mediana ultimelor 45 de zile crește cu cel mult 15% față de cele 45 de zile dinainte. La Văcărești, fracția de panouri crește ~12% în fiecare toamnă (iarba dintre rânduri se usucă). **Ales pe Văcărești.** |
| data `construit` (P12g) | prima scenă | **prima serie confirmată** | Ca orice alt eveniment: două observații consecutive peste 90% din platou. |
| `zone_min_ha` (nou, P18) | – | **10 ha** | Zona de schimbare (pixelii care au trecut de la vegetație stabilă la altceva) se folosește doar dacă are cel puțin 10 ha; altfel se folosește tot conturul. La parcurile recente, zonele de 0,2–8 ha erau petice vechi de câmp care ascundeau parcul. |

## Efect (în eșantion)

| Pas | Etapa corectă, media parcurilor | Ce s-a schimbat |
|---|---|---|
| Prima rulare | 36% | |
| Evenimentele trebuie să se mențină (P12) | 61% | |
| Zona de schimbare (P12) | 73% | |
| `panel_min` 0,10 (P12d) | 73% | eroarea datei modulelor 135 → 73 de zile; Titu primește o dată a modulelor (+5 zile) |
| P12g | 89% | Titu 26% → 91% |
| Toate cache-urile refăcute cu clasificatorul pe 6 parcuri (P12b) | 81% | cifrele de 89% erau pe cache-uri vechi |
| `zone_min_ha` 10 (P18) | – | Stâlpu 2: 11% → 71% (în eșantion); Călugăreni (nevăzut): data modulelor devine compatibilă cu punerea în funcțiune; cele 7 parcuri ajustate nu se schimbă |

**Starea de acum (v1, `458e29e`, `pipeline/data/check_runs/2026-12-11_458e29e.md`):** etapa corectă în medie **80%** pe cele 9 parcuri cu stadii lunare, etapa curentă corectă la **14 din 15** parcuri, niciun parc pe `nesigur`. Toate în eșantion.

## Ce trebuie să știe echipele

- **Date/Backend:** schema nu se schimbă. Se schimbă doar datele și etapele din ieșiri, care sunt deja în arhiva predată.
- **Validare:** cifrele de etapă din materiale trebuie marcate „în eșantion”. Cifrele cinstite sunt în nota despre out-of-sample.
