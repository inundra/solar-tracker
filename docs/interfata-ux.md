# Interfața MWitness: principii UI/UX, verificarea funcțiilor și deciziile de design

Notă de lucru pentru a doua versiune a interfeței demo (`backend/web/app/`), 9 decembrie 2026.

## Pentru cine e pagina

Cine o deschide vrea răspuns la una din trei întrebări:

1. **Câtă putere s-a aprobat și unde?** (juriu, investitor care vede proiectul prima oară)
2. **Se construiește cu adevărat parcul X?** (bancă, trader, ANRE)
3. **Ce ATR-uri are compania Y și ce se vede pe teren din ele?** (due diligence pe o companie)

Fiecare întrebare are o singură pagină: Harta, Fișa parcului, Companii și ATR. Restul e secundar și stă ascuns până e cerut.

## Ce am citit

- **Global Energy Monitor, trackerele cu hartă** ([Earth Genome, „Making Maps with Global Energy Monitor”](https://www.earthgenome.org/blog/making-maps-with-global-energy-monitor)): harta e pagina principală, filtrele și căutarea stau lângă ea, iar detaliile unei centrale apar doar după click. Toate trackerele folosesc același cod static (HTML/JS/CSS) și un fișier de date, la fel ca pachetul nostru `json/`.
- **Climate TRACE** ([Earth Genome, „Building Climate TRACE’s new global view”](https://www.earthgenome.org/blog/building-climate-traces-new-global-view)): sursele mici sunt ascunse la zoom mic, ca harta să nu fie aglomerată. Culoarea codifică o singură variabilă.
- **Smashing Magazine, „UX Strategies For Real-Time Dashboards”** ([link](https://smashingmagazine.com/2025/09/ux-strategies-real-time-dashboards/)): cel mult cinci elemente principale pe ecran, cifra cea mai importantă sus în stânga, secțiuni pliabile pentru detalii, culoarea niciodată singură (mereu și text), contrast bun, comenzi accesibile din tastatură, animații oprite la `prefers-reduced-motion`.
- **UX Collective, „Designing for information density”** ([link](https://uxdesign.cc/designing-for-information-density-69775165a18e)): un scop clar pe fiecare pagină, dezvăluire progresivă, acordeoane pentru detalii opționale (nu pentru ce se folosește des), ferestre modale doar pentru sarcini închise, defilare normală în locul zonelor cu scroll intern.
- **Reuters Graphics, componenta BeforeAfter** ([documentația](https://cdn.jsdelivr.net/npm/@reuters-graphics/graphics-components@4.7.0/dist/llm-docs/components/BeforeAfter.md)): comparația înainte/după are mâner care se trage și se mișcă din tastatură, etichetă pe fiecare imagine și text alternativ obligatoriu.

## Ce am găsit la verificarea primei versiuni

Am trecut prin toate paginile cu un script Playwright (hartă, județ, parcuri, fișă, redare, comparație, raport, ATR, companie, căutare, parc inexistent, parc fără imagini). Nu a apărut nicio eroare JavaScript. Probleme găsite:

| # | Problemă | Tip | Rezolvare |
|---|---|---|---|
| 1 | Coloana „Pe teren” din ATR-uri arăta „nelegat încă” și pentru cele 8 ATR-uri legate în setul de adevăr (Titu, Ișalnița, Teiuș...). Căuta doar legăturile din detecții. | logică | ATR-ul unui parc din setul de adevăr apare acum ca legat, cu link spre fișă. |
| 2 | Filtrul „În construcție” din lista de parcuri includea și parcurile neîncepute. | logică | Filtre separate: neîncepute, în construcție, gata. |
| 3 | Cifra „19 / 9” (construite / în construcție) se citea greu. | claritate | Două cifre separate. |
| 4 | Prea multe lucruri pe ecran: 4 cifre, legenda, 15 bare pe județe, harta, 5 meniuri. | aglomerare | Harta cu un panou lateral: o propoziție, trei cifre, clasamentul pliat. |
| 5 | Fișa parcului avea 6 blocuri și un tabel de 36 de rânduri vizibil din start. Nota echipei conținea căi de fișiere (`pipeline/config/sites.yaml`). | aglomerare | Imaginea sus, cinci fapte lângă ea. Tabelul de dovezi și notele echipei se deschid la cerere. |
| 6 | Banda lunară și glisorul făceau același lucru, de două ori. | redundanță | O singură bandă, pe care se dă click sau se trage. |
| 7 | Harta mică „Unde e” nu răspundea la nicio întrebare. | zgomot | Înlocuită cu un link la coordonate în OpenStreetMap. |
| 8 | Mesajul pentru un parc fără imagini cerea rularea unui script. | text | Mesaj pentru vizitator; comanda rămâne în README. |
| 9 | Textele aveau ton de raport tehnic („legătura se confirmă de un om, cu sursa”, „stadiu_produs”). | text | Rescrise scurt, la persoana a doua, fără jargon. |
| 10 | Comparația înainte/după nu se putea mișca din tastatură. | accesibilitate | Mânerul e un `input type=range`, cu săgeți. |

Probleme de date (nu de interfață), de corectat de echipa de validare:

- `validare/parcuri.csv` dă Ișalnița (DJ-001) „panouri”, dar ultima lună verificată din `stadii_lunare.csv` e „gata”.
- Titularul ATR-ului de la Titu apare tăiat („MET TITU SOLAR SRL (anterior GREENLIGHT P”), din extragerea PDF-ului Guvernului.
- Lazuri (SM-002) nu are nicio imagine de vară utilizabilă în arhiva Sentinel-2 de pe AWS.

## Deciziile de design

- **Structura (10 decembrie 2026, varianta finală):** o sală de monitorizare, după modelul Global Forest Watch. Harta ocupă tot ecranul. În stânga e un panou îngust cu straturi și filtre (stadiu, putere minimă, județ), care arată câte parcuri rămân pe hartă. Un clic pe parc deschide fișa lui din dreapta, peste hartă: imaginile lunare, cronologia (gol → șantier → construit), înainte/după și ATR-ul. Esc închide fișa și te lasă pe hartă, în același loc.
- **Stil:** sobru, după modelul Linear. Fundal aproape negru `#08090a`, linii de 1 px `#1f2023`, text gri `#8a8f98`, alb doar pentru ce contează. Galbenul `#f2c94c` e rezervat pentru șantiere și alerte; restul etapelor au culori stinse (gol gri, panouri albastru `#4ea7fc`, gata verde `#4cb782`). Componente compacte, aliniate, tranziții scurte (150–200 ms). Variantele anterioare (alb pe 9 decembrie, bleumarin cu chihlimbar pe 10 decembrie dimineața) au fost înlocuite.
- **Căutare rapidă:** Ctrl K / ⌘K sau `/` deschide o paletă care caută în parcuri, firme (nume sau CUI) și județe. Săgețile aleg, Enter deschide.
- **Font:** Inter pentru text, IBM Plex Mono pentru cifre, date, coordonate și etichetele tabelelor. Ambele sunt în `backend/web/app/fonturi/` (licență SIL OFL), deci demo-ul arată la fel fără internet.
- **Culorile etapelor** sunt mereu însoțite de text (eticheta etapei), nu doar de culoare.
- **Navigare:** trei secțiuni (Hartă, Parcuri, Companii și ATR) și butonul de căutare rapidă. „Despre date” e în subsol și în paletă.
- **Dezvăluire progresivă:** clasamentul județelor, tabelul de dovezi, notele echipei și raportul se deschid doar la cerere.
- **Pe telefon:** harta are 60% din ecran, panoul de filtre curge sub ea, iar fișa parcului se deschide pe tot ecranul.

## Pagina de start: lanterna din satelit

`start.html` e prima pagină (adresa fără `#` trimite acolo). E discretă: un singur mesaj („Aprobat pe hârtie. Verificat din satelit.”), butonul „Deschide harta” și lupa; fundalul din 2024 e alb-negru și întunecat, doar lupa are culoare. Fundalul e decupajul Sentinel-2 de lângă Titu din 13 iulie 2024, când terenul era gol. O lupă care urmărește cursorul arată același cadru din 30 iulie 2026, cu parcul gata. Cele două imagini au exact aceeași extindere (12,8 × 7,2 km, 10 m/pixel, ca imaginea să rămână clară pe ecrane mari), deci se suprapun pixel cu pixel; scenele sunt cele citate în setul de adevăr. Lângă lupă apar coordonatele locului de sub cursor, iar peste parc conturul și eticheta devin galbene și eticheta arată „TITU · ATR 41,24 MW · CONSTRUIT”, cu datele din `parcuri.csv`.

- La încărcare lupa merge singură pe parc, apoi se plimbă încet pe o curbă care trece prin el, până mișcați cursorul. Pe telefon se atinge sau se trage; săgețile o mută din tastatură.
- „Deschide harta”, Enter, rotița sau glisarea în jos măresc lupa până acoperă ecranul și deschid harta, pe același fundal închis.
- Cu `prefers-reduced-motion` nu există lupă: imaginea e împărțită, 2024 în stânga, 2026 în dreapta.
- Imaginile se refac cu `python backend/src/imagini_start.py` (nu cere baza de date).

## Cum se verifică

`python backend/demo.py`, apoi treceți prin scenariul din [`demo.md`](demo.md). Scriptul de verificare folosit e descris în PR-ul care a adus a doua versiune.

## Harta (11 decembrie 2026)

După modelul TZ-SAM: fundal din satelit, puncte simple, conturul real la zoom.

- **Fundal:** mozaic Sentinel-2 de vară peste toată țara (`backend/src/mozaic_romania.py` → `web/app/harta/satelit.webp`, 250 m/pixel), peste relieful Copernicus DEM (`relief_romania.py`). Ambele merg fără internet. Când e internet, peste ele se pune Esri World Imagery, pentru detaliu la zoom mare. Totul e întunecat cu un filtru, ca să rămână în tonul interfeței.
- **Parcuri:** un singur galben solar. Plin = construit, inel = în construcție sau neînceput (aceleași trei grupuri ca pe pagina Parcuri și în pipeline: construit 20, în construcție 4, neînceput 6). Etapa exactă apare la hover, împreună cu ultima imagine Sentinel-2.
- **La zoom ≥ 11:** conturul real al parcului, galben (`backend/src/geometrii_parcuri.py` → `json/geometrii.json`), iar fără internet și decupajul Sentinel-2 al parcului, pus exact pe locul lui.
- **Căutare pe hartă:** bara de sus caută locuri, județe, firme și parcuri și duce harta acolo.
