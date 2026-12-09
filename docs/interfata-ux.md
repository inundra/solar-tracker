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

- **Stil:** pagini de date ca la Global Energy Monitor și Ember: fundal alb, text bleumarin, harta ca element principal, o singură culoare de accent. Păstrăm culorile MWitness din logo: bleumarin `#0A1A30`, chihlimbar `#F5B301` doar pentru accente (selecție, butonul principal), albastrul panourilor `#3B82F6`.
- **Font:** Inter (Google Fonts, cu `system-ui` ca rezervă când nu e internet). Patru mărimi de text.
- **Culorile etapelor** sunt mereu însoțite de text (eticheta etapei), nu doar de culoare.
- **Navigare:** trei secțiuni (Hartă, Parcuri, Companii și ATR) și căutarea. „Despre date” e în subsol.
- **Dezvăluire progresivă:** clasamentul județelor, tabelul de dovezi, notele echipei și raportul se deschid doar la cerere.
- **Fără scroll intern** în panouri pe telefon; totul curge pe o coloană.

## Cum se verifică

`python backend/demo.py`, apoi treceți prin scenariul din [`demo.md`](demo.md). Scriptul de verificare folosit e descris în PR-ul care a adus a doua versiune.
