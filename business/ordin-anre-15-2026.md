# Golul din Ordinul ANRE 15/2026

**Pentru:** slide-ul de problemă din pitch · Issue #48 · Detalii și surse: [nota de decizie](../docs/decizii/2026-11-12_ordin-anre-15-2026.md)

## Ce cere ordinul

Ordinul ANRE 15/2026 (Monitorul Oficial nr. 436 din 25 mai 2026) le dă deținătorilor de contracte de racordare **peste 1 MW** **12 luni** să obțină **autorizația de înființare** (art. V alin. 3). Termenul cade în jurul lui **mai 2027**. Operatorul de rețea îl poate prelungi o dată, cu până la 12 luni, iar dacă nu răspunde în 10 zile lucrătoare prelungirea e automată.

Cine nu obține autorizația pierde ATR-ul și contractul de racordare, iar garanția (20% din tariful de racordare) se execută.

## Ce nu cere

- **Nu cere dovada că se construiește.** Testul e pe acte: „dovada obținerii autorizațiilor de construire și de înființare” (art. 36 alin. 5^8).
- **Nimeni nu verifică terenul.** Nu există inspecție, nici raport de progres fizic.
- **Nu există un registru public** cu stadiul lucrărilor sau cu ATR-urile căzute.

Un proiect poate deci păstra capacitatea în rețea cu toate actele în regulă, fără nicio lucrare pe teren.

## Cât de mare e miza

Lista Guvernului cu titularii de ATR (aprilie–mai 2026, toate tehnologiile):

| | ATR-uri peste 1 MW | Putere aprobată |
|---|---|---|
| România | 1.365 | ≈ 81 GW |
| din care Dolj + Gorj | 231 | ≈ 7,6 GW |
| din care Dâmbovița + Giurgiu | 78 | ≈ 4,9 GW |

Doar 84 de linii din listă sunt marcate „Finalizat cu PIF”. Lista dă locația doar la nivel de **județ**, deci din ea nu se poate afla ce se întâmplă pe teren.

## Ce aduce MWitness

**Legea verifică actele. MWitness verifică terenul.** Din imagini satelitare Sentinel-1 și Sentinel-2, la fiecare 5–12 zile, MWitness arată pentru fiecare amplasament dacă e teren gol, șantier, panouri sau parc gata, cu imaginea și data ca dovadă.

> Formularea pentru pitch: *ANRE Order 15/2026 gives holders 12 months to obtain an establishment authorisation, a paper test. Nobody checks the site.*

Nu spunem că ordinul cere dovada construcției: nu o cere.

## Note despre cifre

- Calculate din `backend/date_brute/atr_guvern_2026.csv` (extras din [lista Guvernului](https://gov.ro/fisiere/stiri_fisiere/Lista_titularilor_care_detin_ATR.pdf)). „Peste 1 MW” = coloana `mw` > 1. Județele sunt scrise în mai multe feluri în listă (ex. „Dambovita”, „DÂMBOVIȚA”) și au fost unificate.
- Lista nu spune tehnologia: cifrele includ solar, eolian și stocare.
- Data exactă de intrare în vigoare a ordinului nu e scrisă explicit în text (probabil 25 mai 2026). De verificat varianta consolidată.
