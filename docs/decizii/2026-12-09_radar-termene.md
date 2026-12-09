# Radarul de termene ANRE: ce arată și ce nu

**Data:** 9 decembrie 2026 · Contextul legal: [2026-11-12_ordin-anre-15-2026.md](2026-11-12_ordin-anre-15-2026.md) · Cod: `backend/sql/migrari/004_radar_termene.sql`, `/api/radar`, pagina `#radar` din demo

## Context

Traderii, investitorii care cumpără ATR-uri și pilotul cu ANRE / Transelectrica vor aceeași listă: fiecare ATR peste 1 MW, ce termen îi cere Ordinul ANRE 15/2026, când a estimat operatorul punerea în funcțiune (PIF) și ce s-a văzut pe teren. Radarul le pune pe toate pe un rând și le rezumă într-un singur semnal.

## Definiții

### Ce ATR-uri intră

Doar cele cu `mw > 1` (ordinul spune „peste 1 MW”), deci fără cele de exact 1 MW. Pe 9 decembrie 2026: **1.375 ATR-uri, 81.608,5 MW, 841 de companii**.

### Termenul

Pentru contractele de racordare existente, titularul trebuie să obțină autorizația de înființare în cel mult 12 luni de la intrarea în vigoare a ordinului (art. V alin. 3). Prelungirea (art. 36 alin. 5^5–5^7: o singură dată, cel mult 12 luni, cerută de titular cu documente justificative) se aplică, după textul publicat, doar contractelor încheiate în 2026 până la intrarea în vigoare (art. V alin. 4). Pentru contractele mai vechi ordinul nu prevede prelungire.

Data intrării în vigoare **nu e confirmată**. Presupunem 25 mai 2026, ziua publicării în Monitorul Oficial nr. 436, deci:

| Cheie în `termene_legale` | Data | Confirmat |
|---|---|---|
| `anre_15_2026_art_v` | 25 mai 2027 | nu |
| `anre_15_2026_art_v_prelungit` | 25 mai 2028 (cu prelungirea; după art. V alin. 4, doar contractele din 2026) | nu |

Termenul apare o singură dată, sus pe pagină („termen estimat, neconfirmat”, cu zilele rămase), nu pe fiecare rând. Când aflăm data sigură, o schimbăm cu `UPDATE termene_legale SET data = ..., confirmat = true WHERE cheie = ...`, fără migrare nouă.

### Ce regulă se aplică: coloana `etapa`

`etapa` e text liber, scris diferit de fiecare operator. Funcția `regula_etapa()` (în SQL) îl traduce în trei reguli:

- `contract`: are contract de racordare, deci i se aplică termenul de mai sus;
- `doar_atr`: are doar ATR, fără contract încă. Ordinul îi dă altă regulă (12 luni de la contract, 18 de la ATR), pe care radarul **n-o calculează**: scrie doar „regulă diferită”;
- `necunoscut`: etapa lipsește sau nu se înțelege.

Toate cele 16 valori din lista Guvernului (ATR-uri peste 1 MW):

| `etapa` în listă | ATR-uri | MW | Regula |
|---|---|---|---|
| (goală) | 587 | 10.270 | necunoscut |
| IAContract de racordare in derulare | 249 | 4.201 | contract |
| contract de racordare | 155 | 25.941 | contract |
| Contract de racordare | 66 | 10.857 | contract |
| Contract racordare semnat | 33 | 838 | contract |
| TI Contract racordare semnat | 3 | 69 | contract |
| Contract de racordare - PIF | 1 | 194 | contract |
| Probe | 4 | 11 | contract |
| Cerere pentru perioada de probe | 1 | 5 | contract |
| Pus in Functiune | 2 | 230 | contract |
| IATR emis - Asteapta cerere Contract Racordare | 119 | 2.159 | doar_atr |
| Aviz tehnic de racordare | 105 | 20.926 | doar_atr |
| Aviz Tehnic de Racordare | 20 | 4.410 | doar_atr |
| ATR Valabil | 28 | 1.014 | doar_atr |
| IATR Emis | 1 | 1 | doar_atr |
| în curs semnare Contract de racordare | 1 | 483 | doar_atr |
| **Total** | **1.375** | **81.609** | contract 514 (42,3 GW) · doar_atr 274 (29,0 GW) · necunoscut 587 (10,3 GW) |

Prefixele „IA”, „I”, „TI” sunt litere rămase de la extragerea din PDF. „Aviz tehnic de racordare” l-am pus la `doar_atr`: etapa spune că ATR-ul a fost emis, fără contract. Testul `test_lista_reala_nu_are_alte_etape` pică dacă o listă nouă aduce o etapă nemaivăzută, ca cineva să-i decidă regula.

### Ce s-a văzut pe teren

- Detecția din satelit confirmată pentru ATR (`v_atr.stare_teren`). Dacă un ATR are mai multe, o luăm pe cea mai avansată, ca ATR-ul să se numere o singură dată.
- Altfel, etapa parcului din setul de adevăr care trimite la ATR prin `atr_numar`. Parcul e ales la fel ca în `/api/parcuri/{id}`: același număr, apoi același CUI, apoi același județ.
- Altfel, `fara_santier_legat`: **n-am legat încă nimic de ATR**. Pagina scrie „neverificat pe teren”, niciodată „nimic construit”.

### Semnalul, în ordinea priorității

„Azi” e ziua din România (`azi_ro()`), ca semnalul să nu depindă de fusul orar al bazei. Un PIF dat doar cu anul („Pif estimat 2033”) se socotește la 31 decembrie a acelui an.

| Semnal | Când | Pe pagină |
|---|---|---|
| `anulat` | PIF „anulat” în listă | anulat |
| `construit` | PIF realizat în listă sau parc „gata” pe teren | construit |
| `pif_depasit_neverificat` | PIF estimat, trecut, și pe teren nimic legat sau doar nori | PIF depășit, neverificat pe teren |
| `pif_depasit_santier` | PIF estimat, trecut, și pe teren șantier sau panouri | PIF depășit, șantier pe teren |
| `pif_depasit_teren_gol` | PIF estimat, trecut, și pe teren teren gol | PIF depășit, teren gol |
| `fara_pif` | niciun PIF estimat cu dată sau an în listă (lipsește, ilizibil sau „retehnologizat”) | fără dată PIF în listă |
| `in_termen` | PIF estimat azi sau mai târziu | PIF în viitor |

`zile_depasire` = câte zile au trecut de la PIF-ul estimat. Textul PIF original (`pif_text`) rămâne pe fiecare rând.

Am adăugat față de propunerea inițială, de acord cu echipa (9 decembrie): `pif_depasit_teren_gol` și „nori” tratat ca neverificat, ca `in_termen` să însemne mereu „PIF în viitor”; etapa din setul de adevăr când nu există detecție. „Retehnologizat” (RAAN ROMAG, 238 MW) și etapele „Pus in Functiune” / „Contract de racordare - PIF” rămân la `fara_pif`, după regula PIF, chiar dacă lângă „retehnologizat” apare un an. Pe rând se vede textul original.

### CSV-ul

`/api/radar.csv` și butonul din pagină dau același fișier: „;” între coloane, virgulă zecimală și BOM, ca Excel în română să-l deschidă corect cu dublu clic. Pe lângă coduri, are coloane de citit (`semnal_text`, `regula_text`, `pe_teren`) și termenul (`termen_estimat`, `termen_confirmat = nu`) pe rândurile cu contract, ca fișierul trimis mai departe să nu-și piardă nuanțele.

## Rezultat pe 9 decembrie 2026

| Semnal | ATR-uri | MW |
|---|---|---|
| PIF depășit, neverificat pe teren | 114 | 1.034,9 |
| PIF depășit, șantier pe teren | 1 | 37,1 (DJ-003, Danube Solar Twelve, verificat de echipă) |
| PIF depășit, teren gol | 0 | 0 |
| PIF în viitor | 186 | 2.928,5 |
| fără dată PIF în listă | 955 | 76.797,6 |
| construit | 118 | 769,5 |
| anulat | 1 | 41,1 |
| **Total** | **1.375** | **81.608,5** |

**Operatorii au completat coloane diferite.** Transelectrica, Rețele Electrice România și Delgaz (785 de ATR-uri), plus Electrocentrale Borzești (3), dau etapa, fără PIF: 788 ATR-uri, 71,3 GW. Distribuție Energie Oltenia și CEZ dau PIF-ul, fără etapă (420 ATR-uri, 5,0 GW). DEER nu dă niciuna (167 ATR-uri). De aceea, la **toate** ATR-urile cu PIF depășit regula e „nu știm”, iar toate cele 514 cu contract sunt „fără dată PIF”. Radarul nu poate spune încă despre niciun ATR că are contract *și* PIF depășit.

Cum se leagă de cifrele verificate pe 9 decembrie:

- 1.382 ATR-uri, 847 companii (cu `mw >= 1`) → 1.375 și 841: cele 7 ATR-uri de exact 1 MW nu intră.
- 117 ATR-uri (1.073 MW) cu PIF estimat trecut, numărate fără filtru de MW → 115 (1.071,9 MW): cele două în plus au 0,4 MW (VEL PITAR SA, ROGEN DREAM SRL). Niciun ATR de exact 1 MW nu are PIF trecut. Dintre cele 115, unul e șantier verificat (DJ-003), deci 114 neverificate.
- 962 fără text PIF (cu `mw >= 1`) → 955 `fara_pif`. Cifrele coincid, dar mulțimile diferă puțin: fără cele 7 ATR-uri de 1 MW rămân 955 fără text PIF; dintre ele, 2 trec la `construit` (parc „gata” în setul de adevăr), iar 2 cu text PIF intră la `fara_pif` (RAAN ROMAG „retehnologizat” și Chimcomplex, cu o dată ilizibilă).
- `business/ordin-anre-15-2026.md` dă 1.365 de ATR-uri peste 1 MW, citite direct din CSV, unde 14 celule MW nu se pot citi. Importul repară o parte din ele, deci în bază sunt 1.375.

## Ce NU spune radarul

- **Nu e o opinie juridică.** Termenul e o estimare a noastră, cu o dată de intrare în vigoare neconfirmată.
- **Un PIF depășit nu înseamnă că ordinul a fost încălcat.** Ordinul cere autorizația de înființare (acte), nu construcția sau punerea în funcțiune. PIF-ul e estimarea operatorului din listă, nu un termen legal.
- **Nu știm cine are deja autorizația de înființare** și nici cine a primit prelungirea. Nu există un registru public.
- **„Neverificat pe teren” nu înseamnă „nimic construit”.** Înseamnă doar că n-am legat încă o imagine de ATR. Pe 9 decembrie nu există nicio detecție confirmată; tot ce e „pe teren” vine din cele 8 parcuri din setul de adevăr.
- **„Construit” vine aproape mereu din listă** (PIF realizat, după operator), nu din satelit: 116 din 118.
- **Regula se deduce din text liber** (`etapa`), nu din contractul de racordare.
- **Lista e o fotografie din aprilie–mai 2026.** Etapa și PIF-ul s-au putut schimba de atunci.
- **Pachetul demo e și el o fotografie.** Semnalele și zilele de depășire sunt cele din ziua exportului (`calculat_la`); numărătoarea până la termen merge cu ceasul. Când exportul e mai vechi decât azi, pagina o spune deasupra cifrelor. `/api/radar` calculează mereu pentru azi.

## Ce nu am confirmat

- Data intrării în vigoare (presupusă 25 mai 2026).
- Dacă ordinul a fost modificat după publicare. Am citit textul publicat de Transelectrica, nu varianta consolidată.
- Cine poate cere prelungirea. Citim art. V alin. (4) așa: prelungirea se aplică doar contractelor încheiate în 2026 până la intrarea în vigoare; pentru contractele mai vechi ordinul nu prevede prelungire, deci 25 mai 2028 e cel mult o limită pentru contractele din 2026. N-am confirmat lectura cu un jurist.
- Cine a cerut sau a primit prelungirea. Dacă operatorul nu răspunde în 10 zile lucrătoare, termenul crește automat cu durata întârzierii, cel mult 12 luni (art. 36 alin. 5^7); prelungirea cere documente justificative (alin. 5^5).
- Că regula pentru contractele noi (12 / 18 luni) și prelungirea se aplică ATR-urilor care nu aveau contract la intrarea în vigoare. Așa citim noi nota juridică.

## Surse

- [Textul ordinului, publicat de Transelectrica](https://www.transelectrica.ro/documents/10179/14698239/Ordinul+ANRE+nr.+15+din+2026.pdf/e3a8e115-b441-44fa-8176-7f7c689ab5ab)
- [Lista titularilor de ATR, Guvernul României](https://gov.ro/fisiere/stiri_fisiere/Lista_titularilor_care_detin_ATR.pdf), extrasă în `backend/date_brute/atr_guvern_2026.csv`
