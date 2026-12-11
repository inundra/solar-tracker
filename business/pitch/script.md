# Pitch MWitness: structura și scriptul

**Issue:** #20 (structura), #51 (deck-ul și scriptul) · Prezentare: 11 decembrie 2026 · Deck: [`deck.html`](deck.html) (se deschide în browser, săgeți stânga/dreapta) și [`MWitness-pitch.pdf`](MWitness-pitch.pdf) (rezerva)

> Timpul primit de la organizatori nu e notat în repo. Scriptul e gândit pentru **8 minute + întrebări**. Dacă avem mai puțin, se scurtează întâi slide-urile 9 (concurența) și 11 (pașii următori). Cine prezintă ce e o **propunere**, se confirmă la repetiția de joi (#53).

Regula pentru cifre (din #51): doar cifre care se pot verifica în repo sau în sursele citate. MWp se spune ca interval. Unde ceva e ipoteză (preț, clienți), spunem „ipoteză”.

## Structura

| # | Slide | Timp | Cine (propunere) | Sursa cifrelor |
|---|---|---|---|---|
| 1 | MWitness: cine suntem | 0:15 | Alexandru | |
| 2 | Problema: 81,6 GW pe hârtie, 2,5 GW racordați în 2026; ATR-urile blochează rețeaua | 0:45 | Alexandru | `business/piata.md` [1][2] |
| 3 | Golul legal: Ordinul ANRE 15/2026 cere doar acte | 0:35 | Andrei | `business/ordin-anre-15-2026.md` |
| 4 | Soluția: ce se vede pe teren, lună de lună, cu dovadă | 0:35 | Silvius | `pipeline/explain.md` |
| 5 | Demo live (3 min) | 3:00 | Alexandru (tastatura) + Silvius (vorbește) | `docs/demo.md` |
| 6 | Ce am găsit deja: 4 parcuri anunțate fără lucrări, 7 fără loc public | 0:30 | Alexandru | `validare/parcuri.csv` |
| 7 | Cât de bine merge modelul | 0:45 | Silvius | `validare/rezultate/metrici_finale.md` (#42) |
| 8 | Cine plătește | 0:30 | Andrei | `business/piata.md` |
| 9 | Concurența | 0:15 | Andrei | `business/concurenta.md` |
| 10 | Modelul de business și prețul | 0:25 | Andrei | `business/pret.md`, `business/bmc/` |
| 11 | Ce urmează: pilotul Transelectrica/ANRE, interviuri, model mai bun | 0:20 | Alexandru | `business/pilot-anre-transelectrica.md` |
| 12 | Echipa și ce cerem | 0:15 | Alexandru | |
| | **Total** | **≈ 8:10** | | |

## Scriptul

### 1. MWitness (0:15)
„Suntem echipa Inundra și am construit MWitness: un martor din satelit pentru proiectele de energie aprobate în România.”

### 2. Problema (0:45)
„Guvernul a publicat lista titularilor de aviz tehnic de racordare: 1.432 de ATR-uri, la 847 de companii, cu 81,6 gigawați aprobați pe hârtie. În 2026 s-au racordat efectiv 2,5 gigawați, în jur de 3%. Fiecare aviz rezervă loc în rețea. Un aviz pe un proiect care nu se construiește blochează proiectele care chiar se construiesc. Iar lista dă doar județul: nu spune unde e proiectul și nici dacă s-a pus vreo lopată în pământ.”

### 3. Golul legal (0:35)
„Ordinul ANRE 15 din mai 2026 le cere titularilor peste 1 megawatt să obțină autorizația de înființare în 12 luni, altfel pierd avizul. Termenul cade în jurul lui mai 2027. Dar ordinul cere doar acte: nimeni nu verifică terenul și nu există un registru public cu stadiul lucrărilor. Acesta e golul pe care îl umplem.”

### 4. Soluția (0:35)
„MWitness folosește imagini Sentinel-2, gratuite, la 10 metri, din 2022. Un clasificator Random Forest împarte fiecare pixel în panouri, sol gol, vegetație sau altceva; e antrenat fără parcul pe care îl evaluăm. Din proporțiile astea, niște reguli scrise dau etapa lunii: neînceput, în construcție, construit, sau nesigur când norii nu ne lasă să decidem. Datăm defrișarea și panourile, estimăm puterea ca interval și legăm totul de titular și CUI. Fiecare afirmație are dovada: imaginea, data și cât de senin era cerul.”

### 5. Demo (3:00)
Urmați scenariul din [`docs/demo.md`](../../docs/demo.md): harta → căutare după CUI → parcul de test (Titu) cu imaginile lunare și secțiunea „Ce spune modelul” → raportul de dovezi. Dacă demo-ul live nu pornește în 20 de secunde, treceți pe capturile din `img/` sau pe video.

### 6. Ce am găsit deja (0:30)
„Am verificat de mână 30 de parcuri pe imagini. La patru dintre ele, presa spune că lucrările au început, dar pe zece kilometri în jurul comunei Sentinel-2 nu arată nimic, în octombrie și noiembrie 2026. La șapte, nici presa, nici actele nu dau locul exact. Și 1.424 din 1.432 de ATR-uri nu pot fi puse pe hartă din lista oficială. De aceea pornim de la imagine: găsim șantierul, apoi propunem ATR-ul, iar un om confirmă.”

### 7. Cât de bine merge modelul (0:45)
„Am scorat modelul cinstit, cu un clasificator antrenat fără parcul evaluat. Pe 9 parcuri cu etape lunare verificate de mână, etapa iese corectă în 80% din luni. Cifra e optimistă, pentru că am ales regulile văzând aceste parcuri. Pe un parc nou, Giurgiu, scorat o singură dată după ce am înghețat regulile, a ieșit 65%. Etapa de azi e corectă la 14 din 15 parcuri. Unde suntem încă slabi: datele. Defrișarea iese de obicei prea devreme, pentru că rotația culturilor arată ca o defrișare, iar panourile prea târziu. Puterea o dăm ca interval; cuprinde valoarea publicată la aproximativ jumătate din parcuri.”

Cifrele vin din [`validare/rezultate/metrici_finale.md`](../../validare/rezultate/metrici_finale.md) (pipeline v1, commit `458e29e`). **Nu mai spuneți 89% sau „5 zile la Titu”:** erau din rulări vechi.

### 8. Cine plătește (0:30)
„Pornim de la problemă: ATR-urile fără lucrări țin rețeaua blocată. Primii care plătesc sunt investitorii și echipele de M&A care cumpără proiecte cu ATR, și traderii care vor să știe câți megawați intră efectiv în funcțiune. După mai 2027, un ATR fără autorizație valorează zero. Transelectrica și ANRE vin prin pilot, pentru că ei pot elibera capacitatea. Băncile, pentru monitorizarea parcurilor finanțate, vin după. Piața adresabilă e în jur de 1–2 milioane de euro pe an în România. Sunt ipoteze: interviurile urmează.”

### 9. Concurența (0:15)
„Bazele de date ca Rystad iau stadiul din presă. Monitorizarea satelitară ca Terra Trace lucrează doar pe amplasamentele date de client. TZ-SAM vede doar parcurile terminate și nu se poate folosi comercial. Nimeni nu pornește de la lista ATR-urilor.”

### 10. Modelul de business (0:25)
„Vindem screening de portofoliu la 200 de euro pe ATR și monitorizare lunară la 125 de euro pe proiect. Imaginile ne costă zero; costul real e verificarea umană.”

### 11. Ce urmează (0:20)
„În ianuarie propunem Transelectrica și ANRE un pilot gratuit de 6 luni pe Dolj și Gorj: 211 ATR-uri, 7,6 gigawați. În paralel, interviuri cu fonduri, traderi și bănci, și un model care se uită la forme, nu doar la pixeli.”

### 12. Echipa și ce cerem (0:15)
„Suntem șapte: teledetecție, date și business. Căutăm un prim client de M&A sau un trader pentru un pilot plătit și o discuție cu Transelectrica și ANRE. Mulțumim.”

## Întrebări probabile

| Întrebare | Răspuns scurt |
|---|---|
| De ce nu imagini de rezoluție mare? | Costă per kilometru pătrat; la 1.400 de ATR-uri lunar nu se justifică. Le folosim doar unde clientul plătește pentru MWp precis. |
| Cum găsiți proiectul dacă lista dă doar județul? | Detect-first: găsim șantierele din satelit, apoi propunem ATR-ul după județ, putere și titular; un om confirmă. Pilotul cu ANRE ar aduce lista cu amplasamente. |
| Cât de sigur e „construit”? | Pe 10 m, „panouri” și „gata” se separă greu; de aceea avem `nesigur` și dovada pe imagine. |
| Earth Engine e gratuit doar pentru uz necomercial. | La comercializare: ≈ $500 / lună, acoperit de 4 proiecte monitorizate; alternativa e openEO / CDSE. |
| Unde e AI-ul? | Un Random Forest (200 de arbori) clasifică fiecare pixel Sentinel-2 în panouri, sol gol, vegetație sau altceva, pe 6 benzi și 3 indici. E antrenat pe ~2.400 de puncte etichetate de mână, mereu fără parcul evaluat. Etapa o dau reguli scrise peste proporțiile pe care le găsește clasificatorul. Pentru MWp folosim un al doilea detector de panouri, antrenat pe 34 de parcuri din OpenStreetMap. |
| De ce 80% și 65%? | 80% e pe parcurile pe care am ales regulile, deci e optimist. 65% e un parc adăugat după înghețare și scorat o singură dată: asta e cifra cinstită. |
| Conturul alb de pe fișă e al modelului? | Nu întotdeauna. Fișa spune de unde vine: la cele mai multe parcuri e masca clasificatorului verificată de un om, la câteva e trasat de mână. Etapele lunare de pe fișă sunt verificarea echipei; ce spune modelul e în secțiunea separată „Ce spune modelul”. |
| Ce face BESS? | Pentru stocare spunem dacă a început șantierul; containerele nu se numără la 10 m. |

## Surse
1. Lista titularilor de ATR, Guvernul României (aprilie–mai 2026), extrasă în `backend/date_brute/atr_guvern_2026.csv`.
2. Transelectrica, puterea racordată în 2026, citată în `business/piata.md`.
