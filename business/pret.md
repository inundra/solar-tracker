# Prima propunere de preț

**Data:** 6 decembrie 2026 · Issue: #19 · Folosită în: piață (#47, [`piata.md`](piata.md)), pilot (#48, [`pilot-anre-transelectrica.md`](pilot-anre-transelectrica.md)), Business Model Canvas (#49), pitch (#51)

> **De știut înainte de pitch:** în #17 nu există încă răspunsuri de la clienți, iar pagina de concurență (#18) nu e scrisă. Prețurile de mai jos sunt **ipoteze** sprijinite pe prețurile publice ale concurenților și pe costul nostru. Nu sunt prețuri confirmate de cineva care ar plăti. Le schimbăm după interviuri (întrebările sunt la final).

## Pe scurt

| Produs | Pentru cine | Preț propus | Cum se plătește |
|---|---|---|---|
| **Screening de portofoliu** | investitori și echipe de M&A (primul client, vezi `piata.md`) | **200 € / ATR**, minim 10 ATR (2.000 €); **150 € / ATR** peste 50 de ATR-uri | o dată, per tranzacție |
| **Monitorizare lunară** | bănci și consultanții lor tehnici, fonduri cu proiecte în construcție | **125 € / proiect / lună** (1.500 € / an), minim 3 proiecte, contract pe 12 luni | abonament |
| **Pilot ANRE / Transelectrica** | instituția care verifică termenul din Ordinul 15/2026 | **gratuit** 6 luni, apoi **25–50 € / ATR / trimestru** | abonament, după pilot |
| Build-out Feed | traderi | nu îl prețuim încă | după 11 decembrie |

**Plătești per proiect, nu per MW.** Un proiect de 5 MW și unul de 200 MW costă la fel.

## De ce per proiect, și nu per MW sau abonament pentru tot

- **Costul nostru e pe amplasament, nu pe MW.** Imaginile Sentinel sunt gratuite. Ce costă e timpul unui om: ≈ 15 minute ca să lege un ATR de teren (o singură dată) și 5–10 minute pe verificare (estimări din `pilot-anre-transelectrica.md`). Un parc mare nu cere mult mai mult timp decât unul mic.
- **MW-ul pe care l-am factura e nesigur.** MW din ATR sunt „pe hârtie”, iar MWp-ul nostru e un interval estimat la 10 m, care s-ar putea să nu iasă la ±8% (planul B din README). Un preț legat de un număr incert ar crea discuții la fiecare factură.
- **Per MW ar ieși absurd pe un portofoliu.** Un investitor care screenează 50 de ATR-uri de câte 50 MW are 2,5 GW. Orice preț „pe MW” care acoperă costul la proiectele mici devine prea mare la cele mari.
- **Investitorii cumpără per tranzacție, nu lunar.** Când evaluează un portofoliu, au nevoie de răspuns o dată, pentru data room. Abonamentul se potrivește băncilor, care urmăresc tranșele unui credit lună de lună.

## Ce primește clientul

**Screening (per ATR):** stadiul de acum (teren gol / șantier / panouri / gata / nesigur), istoricul lunar din ianuarie 2024, luna defrișării și a apariției modulelor, MWp ca interval (doar solar), raport de dovezi cu fiecare imagine și data ei, legătura cu ATR-ul (titular, CUI, MW aprobați). Livrat ca PDF + CSV.

**Monitorizare (per proiect, lunar):** aceleași câmpuri, actualizate în fiecare lună, plus o alertă când un șantier nu se mai schimbă 2 luni la rând sau când stadiul trece în următorul. Jurnal de modificări al dovezilor.

## Cu ce ne comparăm

| Cine | Ce oferă | Preț public |
|---|---|---|
| Terra Trace IQ | monitorizare satelitară a șantierelor pentru creditori și fonduri; capturi zilnice, alerte, rapoarte | **$199 / amplasament / lună** (1 amplasament), **$149 / amplasament / lună** (până la 25) [1] |
| Ground Stasis | monitorizare satelitară pentru creditori de construcții, detectarea șantierelor oprite | **$9** o verificare, apoi **$19 / lună** (1 amplasament), **$49** (3), **$99** (10); +$15 / amplasament / lună pentru verificarea tranșelor [2] |
| TransitionZero TZ-SAM | parcurile solare deja construite, trimestrial | gratuit, dar licența e necomercială; uz comercial doar la cerere [3] |
| Rystad, Wood Mackenzie | baze de date pe proiecte solare | nepublicat, la ofertă [4] |
| Consultanți tehnici (DNV, TÜV, UL) | due diligence tehnic și monitorizarea construcției pentru bănci | nepublicat, la ofertă [5] |

**Unde ne poziționăm:**
- **Monitorizarea la 125 € / proiect / lună e sub Terra Trace ($149–199).** Folosim imagini gratuite la 10 m, nu imagini comerciale de rezoluție mare, deci nu putem cere mai mult. În schimb dăm ce nu dau ei: legătura cu ATR-ul și cu titularul, istoricul din 2024 și MWp estimat.
- **Ground Stasis e de 5–10 ori mai ieftin**, dar e un produs general pentru creditori din SUA: spune doar dacă se mișcă șantierul, fără stadiu de parc solar, MWp sau ATR. Dacă un client ne compară cu el, argumentul e conținutul, nu prețul.
- **Screeningul la 200 € / ATR** costă cât o lună de Terra Trace, dar acoperă tot istoricul proiectului. Pentru o tranzacție ca EVRYO (~700 mil. €, vezi `piata.md`), 50 de ATR-uri screenate costă 10.000 €.

## Costul nostru

| Cost | Cât | Notă |
|---|---|---|
| Imagini Sentinel-1 / Sentinel-2 | 0 € | date Copernicus gratuite și deschise [6] |
| Earth Engine | **0 € acum, ~$500 / lună dacă vindem** | proiectul e înregistrat pentru uz necomercial (vezi `pipeline/README.md`). Planul comercial Basic e $500 / lună, plus consum peste credit [7]. Alternativa e openEO / CDSE, deja fallback-ul pipeline-ului, dar fără Cloud Score+. |
| Timp de om | ≈ 15 min / ATR o dată + 5–10 min / verificare | la un cost presupus de 25 € / oră: ≈ 6 € legarea, 2–4 € o verificare |
| Imagini de rezoluție mare | 0 € acum | doar mai târziu, pentru piloni și MWp mai precis; ar crește prețul |

Ce rezultă: la 125 € / lună, monitorizarea unui proiect costă ≈ 2–4 € timp de om pe lună. **Taxa Earth Engine se acoperă cu 4 proiecte monitorizate** ($500 ≈ 4 × 125 €). Sub 4 clienți-proiect plătitori, mai ieftin e să mutăm extracția pe openEO / CDSE.

## Ce înseamnă pentru piață (`piata.md`)

- **TAM și SAM rămân la fel.** `piata.md` a folosit 1.500 € / proiect / an, adică exact monitorizarea de 125 € / lună.
- **SOM-ul trebuie corectat.** `piata.md` a numărat și proiectele screenate ca abonamente anuale (170 × 1.500 € ≈ 0,25 mil. €). Cu prețurile de aici:
  - 3 investitori × 50 de ATR-uri × 200 € = 30.000 € (o dată);
  - 2 bănci × 10 proiecte × 1.500 € = 30.000 € / an;
  - **total ≈ 60.000 € în primul an**, nu 0,25 mil. €. Ajunge mai sus doar dacă investitorii trec și pe monitorizare după tranzacție.

## Ce trebuie aflat în interviuri (#17)

1. Cât plătiți acum pentru due diligence tehnic pe o tranzacție și cât din el e verificarea amplasamentelor?
2. Câte ATR-uri sau proiecte evaluați pe an?
3. Ați plăti 200 € pe ATR pentru un raport de dovezi datat? Ce preț ar fi „prea scump” și ce preț „prea ieftin ca să fie serios”?
4. (Bănci) Câte proiecte în construcție urmăriți acum și cât costă o vizită a consultantului tehnic?
5. Ați prefera plata pe proiect, pe portofoliu sau un abonament anual?

Dacă răspunsurile arată că screeningul valorează mult mai mult (de exemplu, prin comparație cu taxa unui consultant tehnic), urcăm prețul. Dacă nimeni nu plătește peste datele gratuite, intrăm pe planul B din README.

## Surse

1. Terra Trace IQ, prețuri publice pe pagina principală (citit pe 6 decembrie 2026): <https://terratraceiq.com/>. Cifre din marketingul furnizorului, neverificate.
2. Ground Stasis, fișa din directorul AEC+Tech (citit pe 6 decembrie 2026): <https://www.aecplustech.com/companies/ground-stasis>. Sursă secundară; firma e din SUA, înființată în 2026.
3. TransitionZero, condițiile de utilizare TZ-SAM: <https://transition-zero.vercel.app/terms/tz-sam-terms-of-use>.
4. Rystad Energy, Solar Solution (preț la cerere): <https://www.rystadenergy.com/services/solar-solution>.
5. De exemplu DNV, Solar due diligence: <https://www.dnv.com/services/solar-due-diligence-1>; TÜV Rheinland, servicii pentru creditori: <https://www.tuv.com/landingpage/en/pv-solar-energy/main-navigation/pv-power-plants/services-for-lenders.html>.
6. Copernicus Data Space Ecosystem, termeni și condiții (datele Sentinel sunt „free, full and open”): <https://dataspace.copernicus.eu/terms-and-conditions>.
7. Google Earth Engine, prețuri: <https://cloud.google.com/earth-engine/pricing>. Pagina nu spune explicit că uzul comercial cere un plan plătit; de verificat în condițiile de utilizare înainte de prima vânzare.
