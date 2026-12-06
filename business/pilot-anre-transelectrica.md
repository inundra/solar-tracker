# Propunere de pilot pentru ANRE / Transelectrica

**Issue #48** · Contextul legal: [ordin-anre-15-2026.md](ordin-anre-15-2026.md) · Stare: **propunere de discutat în echipă**, prețul e o ipoteză (vezi #19)

## Problema lor

Până în jurul lui **mai 2027**, deținătorii de ATR peste 1 MW trebuie să arate autorizația de înființare (Ordinul ANRE 15/2026). ANRE și operatorii de rețea vor vedea acte, dar nu și ce se întâmplă pe teren. Capacitatea rezervată de proiecte care nu se construiesc blochează rețeaua pentru proiectele care chiar se construiesc.

## Ce oferim

**Verificarea trimestrială, din satelit, a ATR-urilor peste 1 MW din 2 județe: Dolj și Gorj.**

Pentru fiecare amplasament, la fiecare trimestru:

- **stadiul pe teren:** teren gol, șantier, panouri sau parc gata (sau „nesigur” când imaginile nu permit decizia);
- **dovada:** imaginea Sentinel-2 sau Sentinel-1 pe care s-a decis, cu data;
- **luna în care a început lucrarea**, dacă a început;
- **o estimare a puterii construite (MWp)** pentru parcurile solare, comparată cu puterea din ATR;
- **un raport pe județ**: câte ATR-uri și câți MW sunt pe teren gol, în șantier sau construiți.

De ce Dolj și Gorj: e zona de studiu a pipeline-ului nostru, cu parcuri deja urmărite (Ișalnița, Tismana 1 și 2, Rovinari). Conform listei Guvernului (aprilie–mai 2026), acolo sunt:

| | ATR-uri peste 1 MW, fără „Finalizat cu PIF” | Putere aprobată |
|---|---|---|
| Dolj + Gorj | 211 | ≈ 7,6 GW |
| din care operator Transelectrica | 34 | ≈ 5,4 GW |
| din care operatori de distribuție | 177 | ≈ 2,1 GW |

Două variante, după partener:

- **Transelectrica:** doar ATR-urile emise de ea, 34 de amplasamente mari, dar ≈ 72% din MW.
- **ANRE:** toate cele 211, de la toți operatorii.

## Ce ne trebuie de la ei

1. **Lista ATR-urilor cu amplasamentul**: coordonate, număr cadastral sau măcar localitatea. Lista publică dă doar județul; fără amplasament nu putem lega un ATR de un teren.
2. **Stadiul autorizațiilor** (construire, înființare), ca să comparăm actele cu terenul.
3. **O persoană de contact** care primește rapoartele și ne spune ce e util și ce nu.
4. **Acordul de a folosi pilotul ca referință**, fără date nominale dacă vor.

## Cât durează

**6 luni, ianuarie–iunie 2027**, ca să prindem termenul din mai 2027:

| Când | Ce |
|---|---|
| Săptămânile 1–3 | Primim lista, legăm fiecare ATR de amplasament, calculăm istoricul din 2024 încoace |
| Sfârșit de martie 2027 | Raportul 1: stadiul fiecărui amplasament înainte de termen |
| Sfârșit de iunie 2027 | Raportul 2: cine a obținut autorizația și ce se vede pe teren |
| Iulie 2027 | Discuție: ce a fost util, continuăm sau nu |

## Cât costă

**Pilotul: gratuit**, în schimbul listei cu amplasamente, al feedback-ului și al dreptului de a-l cita ca referință. Imaginile Sentinel sunt gratuite. Costul nostru real e timpul de verificare umană.

**După pilot (ipoteză de preț, de validat în #19 și #47):** **25–50 € per ATR pe trimestru**. De unde vine:

- legarea inițială a unui ATR de amplasament: ≈ 15 minute de om, o singură dată;
- verificarea trimestrială: pipeline-ul face clasificarea, un om verifică ≈ 5–10 minute pe amplasament, mai mult unde s-a schimbat stadiul;
- pentru Dolj + Gorj ar însemna ≈ 5.300–10.600 € pe trimestru pentru toate cele 211 ATR-uri, sau ≈ 850–1.700 € doar pentru cele 34 ale Transelectrica.

## Riscuri și limite

- **Pe imagini de 10 m, „panouri” și „gata” se separă greu.** Diferența dintre un parc aproape terminat și unul terminat nu se vede mereu.
- **Iarna, norii și zăpada lasă luni fără imagine bună.** Radarul Sentinel-1 ajută, dar nu înlocuiește complet imaginea optică.
- **Lista ATR nu spune tehnologia.** Pentru eolian și stocare putem spune dacă a început șantierul, dar estimarea MWp e doar pentru solar.
- **Fără lista cu amplasamente, pilotul nu se poate face** pentru ATR-uri: putem doar detecta șantierele noi din județ și le lega manual, cu încredere mai mică.

## Note despre cifre

Calculate din `backend/date_brute/atr_guvern_2026.csv` (extras din [lista Guvernului](https://gov.ro/fisiere/stiri_fisiere/Lista_titularilor_care_detin_ATR.pdf)): coloana `mw` > 1, județele unificate (listă scrisă neuniform), excluse liniile cu „Finalizat cu PIF” în coloana `data_pif`. Operatorul e luat din coloana `operator`. De verificat de Date/Backend.
