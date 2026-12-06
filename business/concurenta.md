# Concurența

**Data:** 6 decembrie 2026 · Issue: #18 · Folosită în: preț (#19, [`pret.md`](pret.md)), piață (#47, [`piata.md`](piata.md)), Business Model Canvas (#49), pitch (#51)

> **De știut:** informațiile vin din paginile publice ale firmelor, citite pe 6 decembrie 2026. Cele mai multe nu își publică prețul. Nu am testat niciun produs și nu am vorbit cu niciun client care le folosește (#17).

## Pe scurt

- **Nimeni nu face ce face MWitness pentru România:** să ia lista ATR-urilor, să găsească fiecare proiect pe teren și să spună, cu imaginea și data ca dovadă, dacă e teren gol, șantier, panouri sau parc gata.
- Concurenții se împart în trei grupuri:
  1. **Baze de date de proiecte** (Rystad, Wood Mackenzie, Blackridge, Global Energy Monitor). Stadiul vine din anunțuri, avize și presă, nu din ce se vede pe teren.
  2. **Monitorizare satelitară a șantierelor** (Terra Trace IQ, Ground Stasis, Sitemark, Zeitview). Urmăresc amplasamentele pe care le dă clientul. Nu găsesc proiectele singure și nu știu de ATR-uri.
  3. **Hărți de parcuri construite** (TransitionZero TZ-SAM). Găsesc din satelit parcurile terminate, dar nu și șantierele, iar licența nu permite uz comercial.
- **Sursa oficială, ANRE**, publică lunar doar totaluri pe etape de aviz, fără amplasament și fără stadiul lucrărilor.

## Tabelul

| Cine | Ce oferă | Cui | Preț | Ce nu are față de MWitness |
|---|---|---|---|---|
| **ANRE** (rapoarte lunare) | Totalurile proiectelor > 1 MW pe etape de aviz: ATR, contract de racordare, autorizație de construire, autorizație de înființare. La 1 octombrie 2026: 1.625 de proiecte cu ATR valabil, 114,9 GW [1] | public | gratuit | Nu dă amplasamentul și nici stadiul lucrărilor, doar actele. |
| **Global Energy Monitor**, Global Solar Power Tracker | Bază de date globală a parcurilor solare de peste 1 MW, cu stadiu (în funcțiune sau în perspectivă). Ultima versiune: februarie 2026 [2] | ONG-uri, cercetători, presă | gratuit, licență CC BY 4.0 [2] | Stadiul vine din surse publice, nu din imagini. Actualizare rară. Fără legătură cu ATR-urile românești. |
| **Blackridge Research**, baza de proiecte regenerabile din România | Proiecte cu stadiu (de la dezvoltare timpurie la „în construcție” și „în funcțiune”), putere, capex, locație cu coordonate, contacte ale dezvoltatorilor și constructorilor; pagina arată ~387 de proiecte în România [3] | dezvoltatori, constructori, investitori, bănci, traderi | nepublicat, la ofertă [3] | Stadiul vine din anunțuri și licitații, nu din imagini. Acoperă câteva sute de proiecte, față de 1.400–1.600 de ATR-uri. Fără dovadă datată. |
| **Rystad Energy**, Solar Solution | Peste 65.000 de proiecte solare la nivel global, lanțul de aprovizionare, cererea de componente [4] | furnizori, companii energetice, investitori, bănci, guverne | nepublicat, la ofertă [4] | Analiză de piață la nivel global. Pagina nu spune nimic de verificare din satelit sau de ATR-uri. |
| **Wood Mackenzie**, Lens Solar | Baze de date de proiecte solare (globală și SUA), prognoze, lanțul de aprovizionare [5] | investitori, companii energetice | nepublicat, la ofertă | Ca la Rystad: date de piață, nu verificare pe teren. Nu am putut citi fișa produsului. |
| **TransitionZero**, TZ-SAM | Hartă globală a parcurilor solare deja construite, din Sentinel-2 și învățare automată, actualizată trimestrial, cu data estimată a construcției [6] | planificatori de rețea, cercetători | gratuit, dar licență **necomercială** (CC BY-NC 4.0); uz comercial doar la cerere [6][7] | Doar parcuri terminate: nu vede șantierele și nu dă stadiul lunar. Fără ATR, titular sau MWp față de aviz. Nu poate fi revândut. |
| **Terra Trace IQ** | Monitorizare satelitară a șantierelor: capturi zilnice, alerte, rapoarte, portofoliu [8] | creditori, fonduri, dezvoltatori | **$199** / amplasament / lună (1); **$149** (până la 25) [8] | Clientul trebuie să-și dea singur amplasamentele. Fără ATR, titular, istoric de piață sau MWp. |
| **Ground Stasis** | Monitorizare satelitară pentru creditori de construcții, alertă când șantierul stă [9] | creditori de construcții (SUA) | **$9** o verificare; **$19–99** / lună pentru 1–10 amplasamente [9] | Produs general, nu pentru solar: fără stadiu de parc, MWp sau ATR. Sursă secundară. |
| **Sitemark, Zeitview, Raptor Maps** | Monitorizarea construcției parcurilor solare, din scanări aeriene și de pe amplasament (Zeitview: scanări aeriene) [10][11] | dezvoltatori, constructori, proprietari | nepublicat, la ofertă [10][11] | Lucrează pe amplasamentul clientului, deci clientul trebuie să fie proprietarul sau constructorul. Nu verifică proiectul altcuiva. Detaliile tehnice nu le-am verificat. |
| **Consultanți tehnici** (DNV, TÜV Rheinland etc.) | Due diligence tehnic și monitorizarea construcției pentru bănci, cu vizite pe teren [12][13] | bănci, investitori | nepublicat, per mandat | Scumpi și lenți, per proiect. Pentru noi sunt mai degrabă un client posibil decât un concurent. |

## Prin ce se diferențiază MWitness

1. **Pornim de la lista ATR, nu de la lista clientului.** Legăm aprobările de pe hârtie (titular, CUI, MW) de terenul real (decizia detect-first, `docs/decizii/2026-11-26_detect-first.md`). Nici bazele de date, nici monitorizarea satelitară nu fac legătura asta.
2. **Stadiul vine din ce se vede, nu din ce se declară.** Pentru fiecare lună: teren gol / șantier / panouri / gata / nesigur, cu imaginea și data ca dovadă. Exact asta lipsește din testul pe acte al Ordinului ANRE 15/2026 (`ordin-anre-15-2026.md`).
3. **Istoric din 2024, nu doar de la semnarea contractului.** Imaginile Sentinel sunt arhivate, deci putem arăta când a început defrișarea, chiar dacă clientul vine azi.
4. **MWp estimat din suprafața panourilor, comparat cu MW din ATR.** Arată proiectele construite mai mici decât au fost aprobate.
5. **Preț mai mic decât monitorizarea comercială**, pentru că folosim imagini gratuite (vezi `pret.md`).

## Unde sunt alții mai buni (de spus cinstit în pitch)

- **Rezoluția.** Terra Trace promite capturi zilnice și, în planul Enterprise, imagini comerciale de rezoluție mare [8]. Dronele văd pilon cu pilon. Noi lucrăm la 10 m, unde „panouri” și „gata” se separă greu.
- **Acoperirea și numele.** Rystad, Wood Mackenzie și Blackridge acoperă toată lumea, cu contacte și date financiare. Băncile îi folosesc deja.
- **Contactele.** Blackridge vinde și numele și telefoanele dezvoltatorilor [3]. Noi nu.

## Riscuri

- **TransitionZero ar putea adăuga stadiul de construcție.** Are deja date trimestriale de construcție și o metodă din Sentinel-2 [6]. Apărarea noastră e legătura cu ATR-ul și cu titularul, plus lucrul local pe România.
- **Blackridge are deja „în construcție” și coordonate** pentru câteva sute de proiecte românești [3]. Dacă un client îi consideră suficienți, trebuie să arătăm că stadiul lor e declarativ și uneori depășit.
- **Un furnizor de monitorizare ar putea primi lista ATR de la un client** și ar face ce facem noi pe amplasamentele date. Diferența rămâne legarea ATR → teren, care e munca grea.

## De actualizat în alte pagini

- `piata.md` folosește lista Guvernului din aprilie–mai 2026 (1.436 de ATR-uri, 81 GW). ANRE dă, la 1 octombrie 2026, **1.625 de proiecte și 114,9 GW** cu ATR valabil [1]. Cifra mai nouă e mai bună pentru pitch, dar nu se poate descompune pe județ, pentru că ANRE nu publică lista.
- Concluzia pentru #17: întrebați clienții ce folosesc acum (Blackridge? Rystad? consultanți?) și ce le lipsește.

## Surse

1. pv magazine, „Romania's renewable project pipeline surpasses 114 GW”, 10 nov. 2026 (date ANRE la 1 octombrie 2026): <https://www.pv-magazine.com/2026/11/10/romanias-renewable-project-pipeline-surpasses-114-gw/>
2. Global Energy Monitor, Global Solar Power Tracker: <https://globalenergymonitor.org/projects/global-solar-power-tracker>
3. Blackridge Research, Romania Renewable Energy Projects Database: <https://www.blackridgeresearch.com/new-projects-near-me/renewable-energy-database/c/romania/subscribe>. Numărul de proiecte diferă pe pagină (387 și „300+”).
4. Rystad Energy, Solar Solution: <https://www.rystadenergy.com/services/solar-solution>
5. Wood Mackenzie, Lens Solar: <https://woodmac.com/lens/lens-solar/>
6. TransitionZero, TZ-SAM pe Zenodo: <https://zenodo.org/records/11368204>; pagina produsului: <https://transition-zero.vercel.app/products/solar-asset-mapper>
7. TransitionZero, condițiile de utilizare TZ-SAM: <https://transition-zero.vercel.app/terms/tz-sam-terms-of-use>
8. Terra Trace IQ, prețuri pe pagina principală: <https://terratraceiq.com/>. Cifre din marketingul furnizorului.
9. Ground Stasis, fișa din directorul AEC+Tech: <https://www.aecplustech.com/companies/ground-stasis>. Sursă secundară.
10. Sitemark, prețuri (la ofertă): <https://sitemark.com/pricing>
11. Zeitview, monitorizarea construcției solare: <https://blog.zeitview.com/solar-construction-monitoring-with-zeitview>; Raptor Maps: <https://raptormaps.com/products/construction-monitoring>
12. DNV, Solar due diligence: <https://www.dnv.com/services/solar-due-diligence-1>
13. TÜV Rheinland, servicii pentru creditori: <https://www.tuv.com/landingpage/en/pv-solar-energy/main-navigation/pv-power-plants/services-for-lenders.html>
