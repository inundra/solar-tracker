# Pitch MWitness: structura și scriptul

**Issue:** #20 (structura), #51 (deck-ul și scriptul) · Prezentare: 11 decembrie 2026 · Deck: [`deck.html`](deck.html) (se deschide în browser, săgeți stânga/dreapta) și [`MWitness-pitch.pdf`](MWitness-pitch.pdf) (rezerva)

> Timpul primit de la organizatori nu e notat în repo. Scriptul e gândit pentru **8 minute + întrebări**. Dacă avem mai puțin, se scurtează întâi slide-urile 8 (concurența) și 10 (pașii următori). Cine prezintă ce e o **propunere**, se confirmă la repetiția de joi (#53).

Regula pentru cifre (din #51): doar cifre care se pot verifica în repo sau în sursele citate. MWp se spune ca interval. Unde ceva e ipoteză (preț, clienți), spunem „ipoteză”.

## Structura

| # | Slide | Timp | Cine (propunere) | Sursa cifrelor |
|---|---|---|---|---|
| 1 | MWitness: cine suntem | 0:20 | Alexandru | |
| 2 | Problema: 81 GW pe hârtie, 2,5 GW racordați în 2026 | 0:50 | Alexandru | `business/piata.md` [1][2] |
| 3 | Golul legal: Ordinul ANRE 15/2026 testează doar acte | 0:40 | Andrei | `business/ordin-anre-15-2026.md` |
| 4 | Soluția: ce se vede pe teren, lună de lună, cu dovadă | 0:40 | Silvius | `docs/arhitectura.md` |
| 5 | Demo live (3 min) | 3:00 | Alexandru (tastatura) + Silvius (vorbește) | `docs/demo.md` |
| 6 | Cât de bine merge | 0:45 | Silvius | `validare/rezultate/metrici_finale.md` (#42) |
| 7 | Piața și primul client | 0:30 | Andrei | `business/piata.md` |
| 8 | Concurența | 0:20 | Andrei | `business/concurenta.md` |
| 9 | Modelul de business și prețul | 0:30 | Andrei | `business/pret.md`, `business/bmc/` |
| 10 | Ce urmează: pilotul ANRE/Transelectrica, interviuri | 0:20 | Alexandru | `business/pilot-anre-transelectrica.md` |
| 11 | Echipa și ce cerem | 0:15 | Alexandru | |
| | **Total** | **≈ 8:10** | | |

## Scriptul

### 1. MWitness (0:20)
„Suntem echipa Inundra și am construit MWitness: un martor din satelit pentru proiectele de energie aprobate în România.”

### 2. Problema (0:50)
„Guvernul a publicat lista titularilor de aviz tehnic de racordare: peste 1.400 de ATR-uri, la peste 850 de companii, cu 81 de gigawați aprobați pe hârtie. În 2026 s-au racordat efectiv 2,5 gigawați, adică în jur de 3%. Lista dă doar județul. Nu spune unde e proiectul și nici dacă s-a pus vreo lopată în pământ. Cine cumpără un astfel de proiect, cine îl finanțează sau cine planifică rețeaua nu are o sursă independentă despre ce se întâmplă pe teren.”

### 3. Golul legal (0:40)
„Din mai 2026, Ordinul ANRE 15 le cere titularilor peste 1 megawatt să obțină autorizația de înființare în 12 luni, altfel pierd avizul. Termenul cade în jurul lui mai 2027. Dar testul e doar pe acte: nimeni nu verifică terenul și nu există un registru public cu stadiul lucrărilor. Un proiect poate păstra capacitatea în rețea fără nicio lucrare. Acesta e golul pe care îl umplem.”

### 4. Soluția (0:40)
„MWitness folosește imagini Sentinel-1 și Sentinel-2, gratuite, arhivate din 2022. Pentru fiecare parc spunem lună de lună dacă e neînceput, în construcție, construit, sau nesigur când norii nu ne lasă să decidem. Datăm defrișarea și apariția panourilor, estimăm puterea construită ca interval și legăm totul de titularul și CUI-ul din lista de ATR-uri. Fiecare afirmație are dovada: imaginea, data și cât de senin era cerul.”

### 5. Demo (3:00)
Urmați scenariul din [`docs/demo.md`](../../docs/demo.md): harta națională → căutare după CUI → județ → pagina parcului de test (Titu) → raportul de dovezi. Dacă demo-ul live nu pornește în 20 de secunde, rulați video-ul (#50).

### 6. Cât de bine merge (0:45)
„Am verificat modelul cinstit: fiecare parc e evaluat cu un model care nu l-a văzut la antrenare. Pe 6 parcuri din Dolj, Gorj și Dâmbovița, etapa lunară iese corectă în 81% din luni. Regulile au fost alese pe aceleași parcuri, așa că am făcut și testul curat: un parc nou, Giurgiu, scorat o singură dată după ce am înghețat codul. Acolo etapa iese corectă în 65% din luni, iar puterea reală, 52 MWp, cade în intervalul nostru. Unde nu suntem buni încă: datarea panourilor are erori de luni, iar la 10 metri pe pixel subestimăm panourile, de aceea dăm puterea ca interval.”

Cifrele vin din [`validare/rezultate/metrici_finale.md`](../../validare/rezultate/metrici_finale.md) (#42), rularea din 9 decembrie cu codul înghețat la `8d89bfc`. Dacă rularea finală (#41) le schimbă, se actualizează aici și pe slide-ul 6.

### 7. Piața și primul client (0:30)
„Primul client: investitorii și echipele de M&A care cumpără proiecte cu ATR. După mai 2027, un ATR fără autorizație valorează zero, deci au nevoie să știe ce e real. Apoi băncile care finanțează parcuri în construcție. Piața adresabilă, la prețurile noastre, e în jur de 1–2 milioane de euro pe an în România, iar ținta pentru primul an e în jur de 60.000 de euro. Sunt ipoteze: interviurile cu clienți urmează.”

### 8. Concurența (0:20)
„Bazele de date ca Rystad sau Blackridge iau stadiul din presă. Monitorizarea satelitară ca Terra Trace lucrează doar pe amplasamentele date de client. TZ-SAM vede doar parcurile terminate și nu se poate folosi comercial. Nimeni nu pornește de la lista ATR-urilor și nu verifică pe teren.”

### 9. Modelul de business (0:30)
„Vindem două lucruri: screening de portofoliu la 200 de euro pe ATR, pentru tranzacții, și monitorizare lunară la 125 de euro pe proiect, pentru bănci. Imaginile ne costă zero; costul real e timpul de verificare umană, câțiva euro pe proiect.”

### 10. Ce urmează (0:20)
„În ianuarie propunem ANRE și Transelectrica un pilot gratuit de 6 luni pe Dolj și Gorj: 211 ATR-uri, 7,6 gigawați, înainte de termenul din mai 2027. În paralel, interviuri cu fonduri și bănci ca să validăm prețul.”

### 11. Echipa și ce cerem (0:15)
„Suntem șapte: teledetecție, date și business. Căutăm un prim client de M&A sau o bancă pentru un pilot plătit și o discuție cu ANRE. Mulțumim.”

## Întrebări probabile

| Întrebare | Răspuns scurt |
|---|---|
| De ce nu imagini de rezoluție mare? | Costă per kilometru pătrat; la 1.400 de ATR-uri lunar nu se justifică. Le folosim doar unde clientul plătește pentru MWp precis. |
| Cum găsiți proiectul dacă lista dă doar județul? | Detect-first: găsim șantierele din satelit, apoi propunem ATR-ul după județ, putere și titular; un om confirmă. Pilotul cu ANRE ar aduce lista cu amplasamente. |
| Cât de sigur e „construit”? | Pe 10 m, „panouri” și „gata” se separă greu; de aceea avem `nesigur` și dovada pe imagine. |
| Earth Engine e gratuit doar pentru uz necomercial. | La comercializare: ≈ $500 / lună, acoperit de 4 proiecte monitorizate; alternativa e openEO / CDSE. |
| Ce face BESS? | Pentru stocare spunem dacă a început șantierul; containerele nu se numără la 10 m. |

## Surse
1. Lista titularilor de ATR, Guvernul României (aprilie–mai 2026), extrasă în `backend/date_brute/atr_guvern_2026.csv`.
2. Transelectrica, puterea racordată în 2026, citată în `business/piata.md`.
