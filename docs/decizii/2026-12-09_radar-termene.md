# Radarul de termene ANRE: ce arată și ce nu

**Data:** 9 decembrie 2026, actualizat pe 10 decembrie 2026 (date PIF din alte surse) și pe 11 decembrie 2026 (etichetele, textul de pe rând, ordinea rândurilor) · Contextul legal: [2026-11-12_ordin-anre-15-2026.md](2026-11-12_ordin-anre-15-2026.md) · Cod: `backend/sql/migrari/004_radar_termene.sql`, `006_pif_alte_surse.sql`, `backend/src/importa_pif_alte_surse.py`, `/api/radar`, pagina `#radar` din demo

## Context

Traderii, investitorii care cumpără ATR-uri și pilotul cu ANRE / Transelectrica vor aceeași listă: fiecare ATR peste 1 MW, ce termen îi cere Ordinul ANRE 15/2026, când a estimat operatorul punerea în funcțiune (PIF) și ce s-a văzut pe teren. Radarul le pune pe toate pe un rând și le rezumă într-un singur semnal.

## Definiții

### Ce ATR-uri intră

Doar cele cu `mw > 1` (ordinul spune „peste 1 MW”), deci fără cele de exact 1 MW. Pe 10 decembrie 2026, ca pe 9: **1.375 ATR-uri, 81.608,5 MW, 841 de companii**.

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
- Altfel, `fara_santier_legat`: **n-am legat încă nimic de ATR**. Pagina scrie „teren neverificat” pe cartonaș și în filtru, „neverificat pe teren” în detalii și în CSV, iar pe rând doar termenul trecut, niciodată „nimic construit”.

### Date PIF din alte surse (adăugat pe 10 decembrie 2026)

Pe lângă PIF-ul din lista Guvernului, radarul arată date din alte surse, din `backend/date_brute/pif_alte_surse.csv` (22 de linii), importate în tabelul `pif_alte_surse` (migrarea 006). Trei tipuri (`tip_sursa`):

| Tip | Ce e | Pe pagină |
|---|---|---|
| `cfd_data_tinta` | data țintă din lista câștigătorilor de contracte CfD (runda I, ianuarie 2025; runda II, august 2025). **Acoperă doar MW-ii din contract** (`mw_acoperit`), nu tot ATR-ul. | „CfD: 16.09.2028 · 350,1 din 534,5 MW · sursă” |
| `declaratie_companie` | termenul anunțat de firmă (comunicat, presă) | „anunțat de firmă: T4 2027 · sursă” |
| `pus_sub_tensiune` | o parte din parc a fost pusă sub tensiune; data e cea a anunțului | „pus sub tensiune parțial (anunț 02.10.2026, 192 MW) · sursă” |

Reguli:

- **PIF-ul din listă nu se schimbă.** Importul nu scrie în `atr`: `data_pif` și `pif_text` rămân cele ale operatorului. Datele din alte surse stau separat și apar mereu cu tipul și linkul lor (testul `test_pif_din_lista_neschimbat`).
- **Legătura cu ATR-ul:** după numărul ATR și CUI; când CUI-ul lipsește din sursă, după numărul ATR și titular (fără diferențe de litere mari, diacritice sau spații). Când nu găsim exact un ATR, linia rămâne cu `atr_id` NULL, importul o afișează, iar radarul o ignoră. Pe 10 decembrie: 22 de linii legate (21 după număr și CUI, 1 după număr și titular, Nova Solar Systems), niciuna nelegată, deci 21 de ATR-uri cu date din alte surse.
- **Precizia** (`zi`, `luna`, `trimestru`): `data` e ultima zi a perioadei („T4 2027” = 31.12.2027, „ianuarie 2028” = 31.01.2028), ca un termen să fie „trecut” abia după ce s-a terminat toată perioada. Importul avertizează când o dată lunară sau trimestrială nu e la sfârșitul perioadei.
- **Termenele din alte surse** sunt doar `cfd_data_tinta` și `declaratie_companie`. O punere sub tensiune e doar o notă: nu face ATR-ul „construit”, pentru că acoperă doar o parte din MW.
- **Coloanele noi din `v_radar_termene`**, adăugate la final, ca nimic din ce citea vederea să nu se strice: `data_cfd` și `mw_cfd` (cea mai târzie dată CfD și suma MW-ilor din CfD, dacă sunt mai multe), `alte_surse` (lista JSON `{tip, data, precizie, mw, url, nota}`, după dată) și `conflict_surse`.

**`conflict_surse`**: sursele de termen ale unui ATR (PIF-ul estimat din listă, data CfD, data anunțată de firmă) nu sunt de acord dacă termenul a trecut: una e înainte de azi (`azi_ro()`), alta e azi sau mai târziu. Punerea sub tensiune nu intră în calcul. Pagina colorează rândul și scrie „sursele nu se potrivesc”, cu regula în tooltip. Am ales regula asta în locul comparației pe ani calendaristici, care ar fi semnalat date aflate la câteva săptămâni distanță, de o parte și de alta a Anului Nou. Pe 10 decembrie e un singur ATR în conflict: Nova Solar Systems (PIF 02.07.2026 în listă, CfD 30.07.2028).

### Semnalul, în ordinea priorității

„Azi” e ziua din România (`azi_ro()`), ca semnalul să nu depindă de fusul orar al bazei. Un PIF dat doar cu anul („Pif estimat 2033”) se socotește la 31 decembrie a acelui an. Un termen e „trecut” când e înainte de azi; azi nu e trecut.

| Semnal | Când | Eticheta (cartonașe, filtru, CSV) |
|---|---|---|
| `anulat` | PIF „anulat” în listă | Anulat |
| `construit` | PIF realizat în listă sau parc „gata” pe teren (niciodată doar dintr-o punere sub tensiune) | Construit |
| `pif_depasit_dar_cfd` | PIF estimat, trecut, dar o dată țintă CfD e azi sau mai târziu. Înlocuiește semnalele `pif_depasit_*` de mai jos. | Termene care se contrazic |
| `pif_depasit_neverificat` | PIF estimat, trecut, și pe teren nimic legat sau doar nori | Termen trecut, teren neverificat |
| `pif_depasit_santier` | PIF estimat, trecut, și pe teren șantier sau panouri | Termen trecut, dar șantierul e pornit |
| `pif_depasit_teren_gol` | PIF estimat, trecut, și pe teren teren gol | Termen trecut, teren gol |
| `in_termen` | PIF estimat azi sau mai târziu | În termen |
| `termen_alta_sursa` | niciun PIF în listă, dar o dată CfD sau anunțată de firmă e azi sau mai târziu | Termen anunțat în afara listei |
| `alta_sursa_depasita` | niciun PIF în listă, toate datele CfD și anunțate de firmă sunt trecute și nimic nu a fost pus sub tensiune | Termen anunțat și trecut |
| `fara_pif` | niciun PIF estimat cu dată sau an în listă (lipsește, ilizibil sau „retehnologizat”) și niciun termen din altă sursă care să decidă | Rețea rezervată, fără niciun termen public |

Etichetele sunt în `api.ETICHETE_RADAR` și ajung în pagină prin `radar.json`. Până pe 11 decembrie erau formulate după PIF („PIF depășit, neverificat pe teren”, „PIF în viitor”, „fără dată PIF în listă”); cheile semnalelor au rămas aceleași.

### Textul de pe rând și ordinea rândurilor (11 decembrie 2026)

Pe fiecare rând din tabel, pagina (`app.js`, `textSemnal`) face textul semnalului din datele rândului. Când lipsește câmpul de care are nevoie, rămâne eticheta din tabelul de mai sus. Numerele sunt scrise ca în română („1 zi”, „2 zile”, „20 de zile”, „1.234 de zile”).

| Semnal | Pe rând | Exemplu (11.12.2026) |
|---|---|---|
| `pif_depasit_dar_cfd` | Termen trecut de {zile_depasire}, dar cu termen nou în {anul din data_cfd} | Termen trecut de 162 de zile, dar cu termen nou în 2028 |
| `pif_depasit_neverificat` | Termen trecut de {zile_depasire} (pe rând nu scriem „teren neverificat”; e în detalii, la „Pe teren”) | Termen trecut de 456 de zile |
| `pif_depasit_santier` | Termen trecut de {zile_depasire} · șantier pe teren | |
| `pif_depasit_teren_gol` | Termen trecut de {zile_depasire} · teren gol | |
| `termen_alta_sursa` | Termen anunțat: {luna și anul celui mai apropiat termen CfD sau anunțat de firmă care n-a trecut} | Termen anunțat: septembrie 2028 |
| `alta_sursa_depasita` | Termen anunțat pentru {luna și anul celui mai târziu termen CfD sau anunțat de firmă}, trecut | |
| `in_termen` | În termen până în {anul PIF-ului din listă} | În termen până în 2029 |
| `fara_pif` | Rețea rezervată, fără termen | |
| `construit`, `anulat` | eticheta | Construit |

Datele unui termen anunțat sunt ultima zi a perioadei (vedeți „Precizia” mai sus), deci un „T4 2027” apare pe rând ca „decembrie 2027”; în detalii rămâne „T4 2027”, cu tipul și linkul sursei. La „PIF estimat 2033” (fără zi), anul vine din textul PIF.

Rândurile sunt ordonate după semnal, apoi după cât de completă e firma, apoi după MW (descrescător), apoi după `id`, la fel în `/api/radar`, în `/api/radar.csv` și pe pagină (după filtre). Ordinea semnalelor (`api.ORDINE_RADAR`, aceeași în `app.js`; testul `test_ordinea_si_textele_din_pagina` le compară): `pif_depasit_dar_cfd`, `pif_depasit_neverificat`, `pif_depasit_santier`, `pif_depasit_teren_gol`, `alta_sursa_depasita`, `termen_alta_sursa`, `in_termen`, `fara_pif`, `construit`, `anulat`. E ordinea în care un rând cere atenție, nu cea în care vederea decide semnalul. „Cât de completă e firma” = câte dintre CUI și cele 6 date ANAF (`firma_stare`, `firma_infiintata`, `an_bilant`, `firma_salariati`, `firma_cifra_afaceri`, `firma_active`) are rândul (`api.CAMPURI_COMPLET`): în același semnal, firmele cu toate datele vin primele, oricâți MW ar avea, apoi cele doar din registru, cele doar cu CUI și, la final, ATR-urile fără CUI. Pe 11 decembrie: 915 ATR-uri au toate cele 7, 34 au 3, 31 doar CUI-ul, 395 nu au CUI. Pe 11 decembrie, primul rând, și pe `#radar`, și pe `#radar-cfd`, e Nova Solar Systems (singurul `pif_depasit_dar_cfd`); pe `#radar-cfd` detaliile lui se deschid singure.

„Niciun PIF în listă” înseamnă exact rândurile care ar fi `fara_pif` fără datele din alte surse, deci și „retehnologizat”. `in_termen` cere un PIF estimat în listă, iar semnalele din alte surse cer să nu existe niciunul, deci nu se suprapun. Un PIF din listă trecut cu un anunț al firmei în viitor (nu un CfD) rămâne `pif_depasit_*`, cu `conflict_surse`. Un termen din altă sursă trecut, dar cu o parte din parc sub tensiune, rămâne `fara_pif`.

`zile_depasire` = câte zile au trecut de la PIF-ul estimat **din listă**, și la `pif_depasit_dar_cfd`. Textul PIF original (`pif_text`) rămâne pe fiecare rând. La `pif_depasit_dar_cfd`, pagina arată ambele fapte: „PIF-ul din listă e depășit cu N zile” și „termenul CfD e încă înainte: mai sunt M zile”.

Am adăugat față de propunerea inițială, de acord cu echipa (9 decembrie): `pif_depasit_teren_gol` și „nori” tratat ca neverificat, ca `in_termen` să însemne mereu un PIF în viitor; etapa din setul de adevăr când nu există detecție. „Retehnologizat” (RAAN ROMAG, 238 MW) și etapele „Pus in Functiune” / „Contract de racordare - PIF” rămân la `fara_pif`, după regula PIF, chiar dacă lângă „retehnologizat” apare un an. Pe rând se vede textul original.

### CSV-ul

`/api/radar.csv` și butonul din pagină dau același fișier, cu rândurile în aceeași ordine: „;” între coloane, virgulă zecimală și BOM, ca Excel în română să-l deschidă corect cu dublu clic. Pe lângă coduri, are coloane de citit (`semnal_text`, `regula_text`, `pe_teren`) și termenul (`termen_estimat`, `termen_confirmat = nu`) pe rândurile cu contract, ca fișierul trimis mai departe să nu-și piardă nuanțele.

Din 10 decembrie, după `id` urmează `data_cfd`, `mw_cfd`, `alte_surse` și `conflict_surse` (da / nu), ca vechile coloane să rămână pe aceleași poziții. `alte_surse` e text de citit, câte o sursă despărțită de „ | ”: `CfD: 2028-09-15 (zi), 520 din 1043,7 MW, <link>`. Notele surselor nu intră în CSV; sunt pe pagină, în tooltip.

## Rezultat pe 10 decembrie 2026

După `incarca_tot.py`, cu datele din alte surse:

| Semnal | ATR-uri | MW |
|---|---|---|
| Termene care se contrazic | 1 | 48,7 (Nova Solar Systems) |
| Termen trecut, teren neverificat | 114 | 989,9 |
| Termen trecut, dar șantierul e pornit | 1 | 37,1 (DJ-003, Danube Solar Twelve, verificat de echipă) |
| Termen trecut, teren gol | 0 | 0 |
| Termen anunțat și trecut | 0 | 0 |
| Termen anunțat în afara listei | 20 | 4.952,8 |
| În termen | 185 | 2.924,8 |
| Rețea rezervată, fără niciun termen public | 935 | 71.844,7 |
| Construit | 118 | 769,5 |
| Anulat | 1 | 41,1 |
| **Total** | **1.375** | **81.608,5** |

Un singur ATR are `conflict_surse`: Nova Solar Systems.

**Operatorii au completat coloane diferite.** Transelectrica, Rețele Electrice România și Delgaz (785 de ATR-uri), plus Electrocentrale Borzești (3), dau etapa, fără PIF: 788 ATR-uri, 71,3 GW. Distribuție Energie Oltenia și CEZ dau PIF-ul, fără etapă (420 ATR-uri, 5,0 GW). DEER nu dă niciuna (167 ATR-uri). De aceea, la **toate** cele 116 ATR-uri cu PIF depășit în listă regula e „nu știm”, iar niciunul dintre cele 514 cu contract nu are PIF în listă: 499 sunt „fără dată PIF”, iar 15 au un termen în viitor dintr-o altă sursă (CfD sau anunțul firmei). Radarul nu poate spune încă despre niciun ATR că are contract *și* PIF depășit.

Ce s-a schimbat față de 9 decembrie:

- Nova Solar Systems (ATR 1500048207, 48,7 MW) a trecut din `pif_depasit_neverificat` în `pif_depasit_dar_cfd`: PIF 02.07.2026 în listă, dată țintă CfD 30.07.2028.
- 20 de ATR-uri (4.952,8 MW) au trecut din `fara_pif` în `termen_alta_sursa`: 18 cu o dată CfD, 2 cu un termen anunțat de firmă (First Look Solutions, Agrovoltaics). `fara_pif`: 955 → 935.
- DOIMAN ENERGY SRL (ATR 1500059746, 3,7 MW, „PIF estimat la 09.12.2026”) a trecut din `in_termen` în `pif_depasit_neverificat`: pe 9 decembrie PIF-ul era azi, deci nedepășit. Nu are legătură cu datele noi. Cu el, PIF-uri trecute în listă: 116 ATR-uri, 1.075,6 MW.

Cum se legau, pe 9 decembrie, cifrele radarului de cifrele verificate în aceeași zi:

- 1.382 ATR-uri, 847 companii (cu `mw >= 1`) → 1.375 și 841: cele 7 ATR-uri de exact 1 MW nu intră.
- 117 ATR-uri (1.073 MW) cu PIF estimat trecut, numărate fără filtru de MW → 115 (1.071,9 MW): cele două în plus au 0,4 MW (VEL PITAR SA, ROGEN DREAM SRL). Niciun ATR de exact 1 MW nu are PIF trecut. Dintre cele 115, unul e șantier verificat (DJ-003), deci 114 neverificate.
- 962 fără text PIF (cu `mw >= 1`) → 955 `fara_pif`. Cifrele coincid, dar mulțimile diferă puțin: fără cele 7 ATR-uri de 1 MW rămân 955 fără text PIF; dintre ele, 2 trec la `construit` (parc „gata” în setul de adevăr), iar 2 cu text PIF intră la `fara_pif` (RAAN ROMAG „retehnologizat” și Chimcomplex, cu o dată ilizibilă).
- `business/ordin-anre-15-2026.md` dă 1.365 de ATR-uri peste 1 MW, citite direct din CSV, unde 14 celule MW nu se pot citi. Importul repară o parte din ele, deci în bază sunt 1.375.

## Ce NU spune radarul

- **Nu e o opinie juridică.** Termenul e o estimare a noastră, cu o dată de intrare în vigoare neconfirmată.
- **Un PIF depășit nu înseamnă că ordinul a fost încălcat.** Ordinul cere autorizația de înființare (acte), nu construcția sau punerea în funcțiune. PIF-ul e estimarea operatorului din listă, nu un termen legal.
- **Nu știm cine are deja autorizația de înființare** și nici cine a primit prelungirea. Nu există un registru public.
- **„Teren neverificat” nu înseamnă „nimic construit”.** Înseamnă doar că n-am legat încă o imagine de ATR. Pe 10 decembrie, ca pe 9, nu există nicio detecție confirmată; tot ce e „pe teren” vine din cele 8 parcuri din setul de adevăr.
- **„Construit” vine aproape mereu din listă** (PIF realizat, după operator), nu din satelit: 116 din 118.
- **Regula se deduce din text liber** (`etapa`), nu din contractul de racordare.
- **Lista e o fotografie din aprilie–mai 2026.** Etapa și PIF-ul s-au putut schimba de atunci.
- **Datele din alte surse acoperă doar 21 de ATR-uri** (22 de linii), adunate din presă: câștigătorii CfD din rundele I și II și trei anunțuri ale firmelor. Restul de 1.354 de ATR-uri n-au nicio dată din alte surse în fișier. Pagina o spune sub cartonașe.
- **Legătura cu ATR-ul e făcută după numele firmei; CUI-ul nu e confirmat** (`cui_confirmat = nu` pe toate liniile). Numărul ATR și CUI-ul din CSV au fost completate după nume, din lista Guvernului; o firmă cu nume asemănător ar putea fi legată greșit.
- **Un CfD acoperă doar o parte din ATR.** Data țintă e pentru MW-ii din contract (`mw_acoperit`), nu pentru tot ATR-ul: West Power Investments are CfD pentru 520 din 1.043,7 MW. Pagina scrie mereu „X din Y MW”. La 3 ATR-uri, CfD-ul are mai mulți MW decât ATR-ul (Nova Solar Systems: 49,5 față de 48,7 MW; Cheap Energy Company: 48 față de 46,5; ECO BEIDAUD: 6 față de 4,5), iar pagina o spune sub linie. Nu știm dacă ATR-ul a fost mărit între timp sau legătura e greșită.
- **Data țintă CfD nu e un termen din Ordinul ANRE 15/2026**, iar un anunț al firmei e o intenție. Semnalele din alte surse spun doar ce au declarat alții.
- **O punere sub tensiune nu înseamnă „construit”.** First Look Solutions (parcul eolian VIFOR) are 192 din 441 MW puși sub tensiune pe 2 octombrie 2026; ATR-ul rămâne cu termenul anunțat pentru faza 2 (T4 2027).
- **Un termen anunțat poate fi deja ratat.** Agrovoltaics (31/23343, 410 MW) a anunțat în 2024 finalizarea până la 31.12.2026; nota din sursă spune că nu s-a mai găsit nicio urmă de șantier după aceea, deci termenul e probabil ratat. Pe 10 decembrie e încă `termen_alta_sursa`; din 1 ianuarie 2027 devine `alta_sursa_depasita`, dacă nu aflăm altceva.
- **Pachetul demo e și el o fotografie.** Semnalele și zilele de depășire sunt cele din ziua exportului (`calculat_la`); numărătoarea până la termen merge cu ceasul. Când exportul e mai vechi decât azi, pagina o spune deasupra cifrelor. `/api/radar` calculează mereu pentru azi.

## Ce nu am confirmat

- Data intrării în vigoare (presupusă 25 mai 2026).
- Dacă ordinul a fost modificat după publicare. Am citit textul publicat de Transelectrica, nu varianta consolidată.
- Cine poate cere prelungirea. Citim art. V alin. (4) așa: prelungirea se aplică doar contractelor încheiate în 2026 până la intrarea în vigoare; pentru contractele mai vechi ordinul nu prevede prelungire, deci 25 mai 2028 e cel mult o limită pentru contractele din 2026. N-am confirmat lectura cu un jurist.
- Cine a cerut sau a primit prelungirea. Dacă operatorul nu răspunde în 10 zile lucrătoare, termenul crește automat cu durata întârzierii, cel mult 12 luni (art. 36 alin. 5^7); prelungirea cere documente justificative (alin. 5^5).
- Că regula pentru contractele noi (12 / 18 luni) și prelungirea se aplică ATR-urilor care nu aveau contract la intrarea în vigoare. Așa citim noi nota juridică.
- CUI-ul firmelor din datele din alte surse: legăturile sunt după nume.
- Datele țintă CfD: le-am luat din presă (economedia.ro, economica.net), nu din contractele semnate. La runda I presa dă doar luna (Radramo Power: ianuarie 2028).
- Dacă datele țintă CfD sau termenele anunțate s-au schimbat după publicare.

## Surse

- [Textul ordinului, publicat de Transelectrica](https://www.transelectrica.ro/documents/10179/14698239/Ordinul+ANRE+nr.+15+din+2026.pdf/e3a8e115-b441-44fa-8176-7f7c689ab5ab)
- [Lista titularilor de ATR, Guvernul României](https://gov.ro/fisiere/stiri_fisiere/Lista_titularilor_care_detin_ATR.pdf), extrasă în `backend/date_brute/atr_guvern_2026.csv`
- Datele PIF din alte surse, în `backend/date_brute/pif_alte_surse.csv`, fiecare cu linkul ei: [câștigătorii CfD, runda II (economedia.ro, 19 august 2025)](https://economedia.ro/?p=284161); [contractele CfD din runda I (economica.net, 22 ianuarie 2025)](https://www.economica.net/s-au-semnat-toate-contractele-cfd-pentru-regenerabile-21-de-companii-vor-beneficia-15-ani-de-schema-de-sprijin-platita-din-bani-de-la-ue-lista-proiectelor-si-preturile_804151.html/amp); [VIFOR, faza 2 (romania-insider.com, 23 iulie 2025)](https://www.romania-insider.com/rezolv-energy-funding-vifor-romania-2025); [VIFOR, faza 1 sub tensiune (romania-insider.com, 2 octombrie 2026)](https://www.romania-insider.com/rezolv-energy-energises-first-192-mw-phase-vifor); [Agrovoltaics / Restart Energy, 500 MW în Arad (economica.net, 3 iunie 2024)](https://www.economica.net/grupul-restart-energy-a-incheiat-un-contract-cu-transelectrica-in-valoare-de-56-de-milioane-de-lei-pentru-racordarea-unui-nou-parc-fotovoltaic-de-500-mw-din-judetul-arad_751538.html/amp)
