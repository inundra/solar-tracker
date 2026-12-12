# Piața și cumpărătorii

**Data:** 6 decembrie 2026 · Issue: #47 · Pentru pitch-ul din 11 decembrie

> **De știut înainte de pitch:** în #17 nu sunt notate încă răspunsuri din interviuri. Problemele și criteriile de cumpărare de mai jos sunt **ipoteze** construite din surse publice, nu spuse de clienți. Prețurile sunt **presupuneri** până la propunerea de preț din #19. Unde un interviu confirmă sau infirmă ceva, se înlocuiește aici.

## Pe scurt

- Pe hârtie, România are **1.436 de ATR-uri** și **81.194 MW** aprobați, la **853 de titulari** distincți (după CUI) [1]. În 2026 s-au racordat **2.514 MW**, adică ~3% din ce e aprobat [2].
- Ordinul ANRE 15/2026 face ca o parte din ATR-uri să cadă în jurul lui mai 2027 [3], dar testul e doar pe acte. Nimeni nu publică ce se construiește pe teren.
- **Problema de la care pornim:** ATR-urile fără lucrări țin capacitate de rețea blocată. **Ordinea clienților:** 1. investitorii, echipele de M&A și traderii; 2. Transelectrica / ANRE, prin pilot neplătit, pentru credibilitate și pentru că ei pot elibera capacitatea; 3. băncile. Motivul pentru investitori ca prim client e mai jos.

## Cifrele pieței

Calculate din lista Guvernului cu titularii de ATR (aprilie–mai 2026), extrasă în `backend/date_brute/atr_guvern_2026.csv` [1]:

| | ATR-uri | MW aprobați |
|---|---|---|
| Toate (cu MW citibil) | 1.422 din 1.436 | 81.194 |
| ≥ 1 MW (intră sub Ordinul ANRE 15/2026) | 1.372 | 81.172 |
| ≥ 10 MW (parcuri utilitare) | 701 | 78.281 |
| ≥ 50 MW | 365 | 65.885 |

- Titulari: 853 de CUI-uri distincte, 1.163 de nume distincte (aceeași firmă apare scrisă în mai multe feluri). În README, deck și site folosim 847 de companii, numărul din baza de date (`nr_companii`, după unificarea numelor).
- Piața e fragmentată: primii 20 de titulari au 16% din MW, primii 100 au 47%.
- Racordat în 2026 (până pe 20 august): 2.514 MW, dintre care 1.331 MW fotovoltaic, 663 MW stocare și 496 MW eolian. Transelectrica mai aștepta ~2.000 MW până la final de an [2].
- Ritmul tranzacțiilor: PPC a cumpărat portofoliul EVRYO (629 MW în funcțiune, ~145 MW în dezvoltare) la ~700 mil. € [4]. Dezvoltatori ca Sol Renewables își vând public portofolii de sute de MW [5].
- Finanțarea bancară e activă: BCR, Banca Transilvania, Raiffeisen, UniCredit, ProCredit, BERD și BEI au finanțat parcuri de 34–1.300 MW în 2024–2025 [6][7][8].

## Segmente

| Segment | Problema (ipoteză) | Ce ar cumpăra de la noi | Cum află acum | Cine decide |
|---|---|---|---|---|
| **Investitori și echipe de M&A** (fonduri, IPP-uri, utilități care cumpără proiecte) | Cumpără SPV-uri cu ATR. Din 81 GW pe hârtie, nu știu care proiecte au început lucrări și care sunt doar acte. După mai 2027, un ATR fără autorizație cade, iar valoarea lui ajunge la zero [3]. | Screening pe un portofoliu de ATR-uri: stadiul pe teren, data defrișării și a modulelor, MWp estimat, raport de dovezi datat pentru data room. | Ce spune vânzătorul, vizite pe teren, consultanți tehnici plătiți per tranzacție, Google Earth. | Directorul de investiții / M&A; consultantul tehnic recomandă. |
| **Bănci și consultanții lor tehnici** (lender's technical advisor) | La project finance, banca eliberează banii pe tranșe, după progresul lucrărilor. Verificarea se face prin vizite periodice ale consultantului. | Jurnal lunar independent de progres pe fiecare proiect finanțat, plus alerte când un șantier se oprește. | Rapoartele consultantului tehnic și ale dezvoltatorului. | Echipa de project finance; consultantul tehnic e cumpărătorul direct. |
| **Traderi și furnizori** (PPA, hedging) | Semnează PPA-uri pe producția viitoare a unor parcuri care pot întârzia (exemplu: parcurile CE Oltenia, cu termenul mutat cu cel puțin 2 ani [9]). Prețul la amiază scade pe măsură ce intră capacitate solară [10]. | „Build-out Feed”: câți MW intră efectiv în funcțiune, pe lună și pe zonă, înainte de anunțurile oficiale. | Comunicatele Transelectrica, presa, rețeaua proprie de contacte. | Șeful de trading / risc. |
| **ANRE / Transelectrica / operatorii de distribuție** (pilot) | Țin capacitate de rețea rezervată pentru ATR-uri care poate nu se vor construi. Ordinul 15/2026 verifică doar actele [3]. | Hartă națională: aprobat față de construit, pe județ și pe ATR; lista ATR-urilor fără șantier vizibil. | Declarațiile titularilor. | Conducerea instituției; achiziție publică (lentă). |

## Mărimea pieței (TAM / SAM / SOM)

Formula e numărul de proiecte (sau de cumpărători) înmulțit cu prețul. Prețurile sunt **presupuneri de lucru**: ~1.500 €/proiect/an pentru monitorizare lunară, adică sub ofertele existente de monitorizare satelitară a șantierelor (149–199 $/amplasament/lună [11]). Se înlocuiesc cu cifrele din #19.

| | Ce numărăm | Calcul | Valoare / an |
|---|---|---|---|
| **TAM** | Toate proiectele cu ATR ≥ 1 MW, monitorizate continuu | 1.372 × 1.500 € | **≈ 2,1 mil. €** |
| **SAM** | Proiecte ≥ 10 MW, unde există finanțare, tranzacții sau PPA-uri | 701 × 1.500 € | **≈ 1,05 mil. €** |
| **SOM** (primele 12–18 luni) | 3 investitori × 50 de proiecte screenate + 2 bănci × 10 proiecte monitorizate | 170 × 1.500 € | **≈ 0,25 mil. €** |

Cum se citesc cifrele:
- E o piață de date de nișă, nu una de miliarde. Valoarea pentru client e mult mai mare decât prețul: o tranzacție de 700 mil. € [4] sau un credit de 70 mil. € [7] justifică ușor un raport de câteva mii de euro.
- TAM-ul crește dacă vindem screening pe tranzacție, nu abonament anual, sau dacă extindem la eolian și stocare (aceeași listă ATR) și în alte țări din regiune. Nu le-am numărat aici.
- Concurența gratuită: TZ-SAM (TransitionZero) cartează parcurile solare deja construite, trimestrial, din Sentinel-2. Licența e CC BY-NC, deci nu poate fi folosit comercial, și nu dă stadiul lucrărilor sau legătura cu ATR-ul [12]. Analiza completă a concurenței e în #18.

## Primul client: investitorii și echipele de M&A

De ce ei, și nu băncile sau traderii:

1. **Problema lor e exact produsul nostru.** Screening pe zeci sau sute de ATR-uri ca să afle care proiecte sunt reale. Asta face MWitness pornind de la satelit (decizia detect-first). Băncile monitorizează puține proiecte pe care le finanțează deja și pentru care plătesc oricum vizite pe teren.
2. **Au un termen care îi presează.** Termenul din Ordinul ANRE 15/2026 (în jurul lui mai 2027) [3] creează în 2027 vânzări forțate de ATR-uri și cumpărători care trebuie să aleagă repede.
3. **Rezoluția de 10 m e suficientă pentru ei.** Au nevoie de stadiu (neînceput / în construcție / construit) și de date, nu de numărarea pilonilor. Băncile ar cere probabil imagini VHR plătite, care sunt planificate pentru mai târziu.
4. **Decide o echipă mică**, un director de investiții, fără achiziție publică. Ciclul de vânzare e mai scurt decât la bănci sau la ANRE.

**De validat în interviuri (#17):** cât plătesc acum per tranzacție pentru due diligence tehnic, câte ATR-uri screenează pe an și dacă un raport de dovezi datat intră în data room.

## Surse

1. Guvernul României, *Lista titularilor care dețin ATR* (aprilie–mai 2026, date Transelectrica): <https://gov.ro/fisiere/stiri_fisiere/Lista_titularilor_care_detin_ATR.pdf>. Cifrele sunt calculate de noi din `backend/date_brute/atr_guvern_2026.csv`; 14 linii au MW ilizibil.
2. Forbes România, „Transelectrica: România a conectat în 2026 capacități energetice de peste 2.500 MW”, 21 aug. 2026: <https://www.forbes.ro/transelectrica-romania-a-conectat-in-2026-capacitati-energetice-de-peste-2-500-mw-517503>. Comunicatul Transelectrica: <https://web.transelectrica.ro/noutati/noutati/734_2026.08.20_19-51-16.pdf>.
3. Ordinul ANRE 15/2026 și ce înseamnă pentru noi: [`docs/decizii/2026-11-12_ordin-anre-15-2026.md`](../docs/decizii/2026-11-12_ordin-anre-15-2026.md).
4. Enerdatics, „Romania Solar-Plus-Storage M&A Gains Pace”: <https://www.enerdatics.com/insights/romania-solar-plus-storage-m-a-moves-toward-financed-hybrid-platforms>.
5. New Project Media, „Sol Renewables launches sales process for several hundred-MW PV and BESS pipeline”: <https://newprojectmedia.com/romania-sol-renewables-launches-sales-process-for-several-hundred-mw-pv-and-bess-pipeline/>.
6. Momentum Group, „De ce băncile finanțează energia solară din România”: <https://momentumgroup.ro/blog/inanteaza-energie-solara-romania/>.
7. Financiarul, „Banca Transilvania a creditat cu 71,4 milioane de euro parcul…” (205 MW, Dâmbovița): <https://financiarul.ro/companii/banca-transilvania-a-creditat-cu-71-4-milioane-de-euro-parcul/>.
8. BusinessEdge, „BEI finanțează un parc fotovoltaic din România” (100 mil. €, Dama Solar, 1,3 GWp): <https://businessedge.ro/stiri/bei-acorda-finantare-100-milioane-euro-21924>.
9. Financiarul, „27 de milioane de lei pierderi înainte de primul MWh la proiectele CE Oltenia”: <https://financiarul.ro/companii/27-de-milioane-de-lei-pierderi-inainte-de-primul-mwh-la-proiectele-ce-olten/>.
10. Wall-Street.ro, „Cei 1,8 GW de capacități solare și eoliene noi ai României au nevoie de cumpărători”: <https://www.wall-street.ro/articol/energie/18-gw-de-capacitati-solare-si-eoliene-noi-ai-romaniei-au-nevoie-de-cumparatori.html>.
11. Terra Trace IQ (monitorizare satelitară a șantierelor pentru credite de construcție), prețuri publice: <https://terratraceiq.com/>. Cifrele sunt din marketingul furnizorului, neverificate.
12. TransitionZero, TZ-SAM pe Zenodo (licență CC BY-NC 4.0): <https://zenodo.org/records/11368204>.
