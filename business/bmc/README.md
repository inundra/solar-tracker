# Business Model Canvas MWitness

**Data:** 9 decembrie 2026 · Issue: #49 · Pornește de la [concurență](../concurenta.md) (#18), [preț](../pret.md) (#19), [piață](../piata.md) (#47) și [pilotul ANRE/Transelectrica](../pilot-anre-transelectrica.md) (#48)

![Business Model Canvas MWitness](canvas.png)

Imaginea e generată din [`canvas.html`](canvas.html) (se deschide în browser; textul de mai jos e aceeași informație).

> **De știut:** până pe 9 decembrie nu avem răspunsuri notate din interviuri (#17). Tot ce ține de clienți, prețuri și canale e **ipoteză** construită din surse publice. Lista de la final spune cum testăm fiecare ipoteză după 11 decembrie.

## Canvas-ul

| Bloc | Ce punem |
|---|---|
| **Segmente de clienți** | Pornim de la ATR-urile care blochează rețeaua. 1. **Investitori, echipe de M&A și traderi**: cine cumpără SPV-uri cu ATR (primul client) și cine vrea să știe câți MW intră efectiv în funcțiune. 2. **Transelectrica / ANRE**, ca pilot neplătit: credibilitate și capacitate de eliberat. 3. **Bănci** și consultanții lor tehnici, pentru proiectele finanțate în construcție. |
| **Propunerea de valoare** | Pentru oricare dintre cele 1.436 de ATR-uri (81 GW pe hârtie): ce se vede pe teren, lună de lună din 2024, cu imaginea datată ca dovadă. Stadiu (`neînceput`, `în construcție`, `construit`, `nesigur`), data defrișării și a modulelor, MWp estimat ca interval, comparat cu MW din ATR. Legat de titular și CUI. Umple golul din Ordinul ANRE 15/2026: testul de acum e doar pe acte. |
| **Canale** | Vânzare directă către echipele de M&A și de project finance (LinkedIn, recomandări, evenimente de energie). Raport PDF de dovezi pentru data room. Hartă web și API pentru clienții cu abonament. Pilotul ANRE/Transelectrica ca referință publică. |
| **Relația cu clienții** | Screening la cerere, per tranzacție. Abonament lunar cu alertă când se schimbă stadiul. Un om verifică fiecare raport înainte de livrare (5–10 min / amplasament). |
| **Surse de venit** | **Screening de portofoliu:** 200 € / ATR, minim 10 (150 € peste 50). **Monitorizare:** 125 € / proiect / lună, minim 3 proiecte, 12 luni. **După pilot:** 25–50 € / ATR / trimestru pentru instituții. Primul an estimat: ≈ 60.000 € (3 investitori × 50 ATR + 2 bănci × 10 proiecte), vezi `pret.md`. |
| **Resurse cheie** | Pipeline-ul Sentinel-1/2 + Cloud Score+ (cod în `pipeline/`). Baza cu ATR-uri, titulari, CUI-uri și legături ATR → amplasament (`backend/`). Setul de adevăr verificat de mână (`validare/`). Echipa: teledetecție, date, business. |
| **Activități cheie** | Legarea ATR → teren (detect-first: găsim șantierele, apoi le legăm de titular). Rularea lunară a pipeline-ului. Verificarea umană a schimbărilor de stadiu. Validarea pe parcuri cunoscute (leave-one-park-out). |
| **Parteneri cheie** | Copernicus / ESA (imagini gratuite). Google Earth Engine (procesare; openEO / CDSE ca alternativă). ANRE și Transelectrica (lista cu amplasamente, pilot). Consultanți tehnici (DNV, TÜV) ca revânzători sau clienți. OpenStreetMap pentru parcurile deja construite. |
| **Structura costurilor** | Imagini: 0 €. Earth Engine: 0 € acum (uz necomercial), ≈ $500 / lună la uz comercial, acoperit de 4 proiecte monitorizate. Timp de om: ≈ 6 € legarea unui ATR, 2–4 € o verificare (la 25 € / oră). Mai târziu: imagini de rezoluție mare, doar dacă clientul plătește pentru MWp mai precis. |

## Ipotezele încă nevalidate și cum le testăm după 11 decembrie

| # | Ipoteza | De ce contează | Cum o testăm | Semnal că e greșită |
|---|---|---|---|---|
| H1 | Echipele de M&A plătesc 200 € / ATR pentru un raport de dovezi datat. | Primul client și primul venit. | 5 interviuri cu fonduri și IPP-uri care cumpără proiecte în RO (#17), apoi o ofertă concretă pe un portofoliu real de 10 ATR-uri. | Răspunsul tipic e „ne uităm singuri pe Google Earth” sau prețul acceptat e sub 50 € / ATR. |
| H2 | Băncile plătesc 125 € / proiect / lună pentru monitorizare. | Venit recurent. | 3 discuții cu echipe de project finance (BCR, BT, Raiffeisen) și cu un consultant tehnic al lor. | Consultantul tehnic face deja vizite lunare incluse în mandat și nu vrea un strat în plus. |
| H3 | Stadiul pe imagini de 10 m e suficient de bun pentru o decizie de investiție. | Fără asta, produsul e o hartă frumoasă. | Metricile finale (#42) pe parcuri ținute deoparte; arătăm 3 rapoarte unui analist și întrebăm ce lipsește. | Clientul cere pilon cu pilon sau MWp la ±5%, ce cere imagini plătite. |
| H4 | ATR-urile se pot lega de amplasamente fără lista oficială cu locații. | Lista publică dă doar județul. | Măsurăm cât din cele 211 ATR-uri din Dolj + Gorj legăm cu detect-first + presă + APM în 2 săptămâni. | Sub 30% legate, sau peste 30 min / ATR. |
| H5 | ANRE sau Transelectrica acceptă un pilot și ne dau amplasamentele. | Credibilitate și lista cu locații. | Trimitem propunerea de pilot (`pilot-anre-transelectrica.md`) în ianuarie 2027, cu termenul din mai 2027 ca argument. | Niciun răspuns până în martie 2027, sau refuz pe motiv de confidențialitate. |
| H6 | Costul Earth Engine comercial (≈ $500 / lună) se acoperă repede. | Marja. | Rulăm extracția și pe openEO / CDSE și comparăm rezultatele și costul. | Sub 4 proiecte plătite după 6 luni: trecem pe openEO / CDSE. |
| H7 | Concurenții (TZ-SAM, Blackridge, Terra Trace) nu adaugă curând legătura cu ATR-urile românești. | Diferențierea. | Urmărim lunar paginile lor de produs; întrebăm clienții ce folosesc acum. | Un concurent anunță stadiu de construcție pentru RO legat de ATR. |
