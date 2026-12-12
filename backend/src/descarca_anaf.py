"""Datele publice ANAF despre firmele care dețin ATR-uri: registrul TVA și situațiile financiare anuale (bilanțul).

Folosire:
    python backend/src/descarca_anaf.py descarca          # cere de la ANAF doar ce lipsește din cache
    python backend/src/descarca_anaf.py descarca --nou    # o interogare nouă, cu data de azi (alt dosar de cache)
    python backend/src/descarca_anaf.py importa           # din cache în tabelul firme_anaf, fără internet
    python backend/src/descarca_anaf.py importa --verifica

CUI-urile sunt toate cele distincte din tabelul `atr` (importați întâi lista Guvernului). Pentru fiecare:
- registrul TVA (POST https://webservicesp.anaf.ro/api/PlatitorTvaRest/v9/tva, câte 100 de CUI-uri într-o cerere):
  denumirea oficială, data înregistrării, codul CAEN, starea (activă / inactivă / dizolvată / radiată) și județul
  sediului social. Inactivă = declarată inactivă fiscal; dizolvată = „DIZOLVARE FARA LICHIDARE(FUZIUNE)”, adică
  absorbită de altă firmă; radiată = „RADIERE” sau cu data radierii;
- bilanțul (GET https://webservicesp.anaf.ro/bilant?an=2025&cui=..., câte un CUI): cifra de afaceri netă, numărul
  mediu de salariați, profitul net (negativ = pierdere) și activele (imobilizate + circulante), în lei, plus codul
  CAEN și descrierea lui, cum le-a declarat firma în bilanț (`caen`, `den_caen`). Dacă bilanțul pe 2025 lipsește, îl
  luăm pe cel din 2024. Indicatorii se recunosc după text (`val_den_indicator`), nu după cod: codurile I1, I2...
  diferă de la un tip de bilanț la altul. Un răspuns cu denumirea goală și lista de indicatori goală
  ({"deni": "", "caen": 0, "den_caen": "", "i": []}) înseamnă că firma n-a depus bilanț pe anul acela.

Regulile ANAF (fișierele de instrucțiuni doc_WS_V9.txt și doc_WS_Bilant_V1.txt de pe static.anaf.ro): cel mult 100 de
CUI-uri într-o cerere TVA și cel mult o cerere pe secundă. Lăsăm 1,1 s între oricare două cereri, inclusiv la
reîncercări. User-Agent: „MWitness/1.0” (firewall-ul ANAF respinge un User-Agent cu paranteze). Dacă firewall-ul
respinge o cerere, scriptul se oprește imediat, fără să insiste.

Răspunsurile brute stau în backend/date_brute/cache/anaf/<data interogării>/ (nu intră în repo):
    tva_<primul CUI>_<n>.json    un lot din registrul TVA (câmpurile found și notFound)
    bilant_<an>_<cui>.json       bilanțul unui CUI pe un an
O rulare nouă folosește cel mai recent dosar și cere doar ce lipsește din el; cu --nou pornește un dosar cu data de azi.

Un bilanț care lipsește dă NULL, nu 0: o firmă fără date nu e o firmă cu zero salariați.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

import comun
from db import BACKEND, conecteaza

CACHE = BACKEND / "date_brute" / "cache" / "anaf"
URL_TVA = "https://webservicesp.anaf.ro/api/PlatitorTvaRest/v9/tva"
URL_BILANT = "https://webservicesp.anaf.ro/bilant?an={an}&cui={cui}"
ANI_BILANT = (2025, 2024)          # întâi 2025; 2024 doar dacă 2025 lipsește
LOT_TVA = 100                      # regula ANAF: cel mult 100 de CUI-uri într-o cerere
PAUZA = 1.1                        # secunde între cereri (regula ANAF: cel mult o cerere pe secundă)
USER_AGENT = "MWitness/1.0"
GARANTIE_EUR_PE_MW = 30_000        # 30 EUR/kW (Ordinul ANRE 16/2026, după rezumatul CMS din 28.05.2026)
SURSA = ("ANAF, servicii web publice: registrul TVA (" + URL_TVA + ") și situațiile financiare anuale"
         " (https://webservicesp.anaf.ro/bilant)")
STARI = ("activa", "inactiva", "dizolvata", "radiata")


def garantie_ai_eur(mw) -> Decimal | None:
    """Garanția cerută la autorizația de înființare: 30 EUR/kW = 30.000 EUR/MW."""
    return None if mw is None else Decimal(str(mw)) * GARANTIE_EUR_PE_MW


# --- citirea răspunsurilor (fără rețea, testate pe răspunsuri reale salvate în backend/teste/date/) ---

def _text(s) -> str:
    """Textul unui indicator, comparabil: fără diacritice, litere mici, spații simple, fără „:” la final."""
    return comun.fara_diacritice(str(s or "")).rstrip(" :")


def _caen(v) -> str | None:
    """Codul CAEN cu 4 cifre: ANAF îl dă uneori ca număr, fără zeroul din față (322 = 0322); 0 sau gol = fără cod."""
    s = str(v or "").strip()
    return s.zfill(4) if s.isdigit() and int(s) else None


def _data(s) -> date | None:
    s = (s or "").strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return comun.data(s)


def citeste_tva(raspuns: dict) -> tuple[dict[str, dict], set[str]]:
    """Un răspuns al registrului TVA → ({cui: câmpurile noastre}, {CUI-urile negăsite})."""
    gasite = {}
    for f in raspuns.get("found") or []:
        g = f.get("date_generale") or {}
        inactiv = f.get("stare_inactiv") or {}
        sediu = f.get("adresa_sediu_social") or {}
        stare_text = (g.get("stare_inregistrare") or "").strip()
        text = comun.fara_diacritice(stare_text)
        # „RADIERE din data ...” vine cu dataRadiere goală; „DIZOLVARE FARA LICHIDARE(FUZIUNE)” = absorbită de altă firmă
        if (inactiv.get("dataRadiere") or "").strip() or text.startswith("radiere"):
            stare = "radiata"
        elif text.startswith("dizolvare"):
            stare = "dizolvata"
        elif inactiv.get("statusInactivi") is True:
            stare = "inactiva"
        else:
            stare = "activa"
        judet = (sediu.get("scod_JudetAuto") or "").strip().upper()
        if judet not in comun.JUDETE:
            judet = comun.cod_judet(sediu.get("sdenumire_Judet"), aproximativ=True)
        cui = comun.cui(str(g.get("cui") or ""))
        if not cui:
            continue
        gasite[cui] = {
            "denumire": (g.get("denumire") or "").strip() or None,
            "data_inregistrare": _data(g.get("data_inregistrare")),
            "cod_caen": _caen(g.get("cod_CAEN")),
            "stare": stare,
            "stare_text": stare_text or None,
            "judet_sediu": judet,
        }
    negasite = {comun.cui(str(c)) for c in raspuns.get("notFound") or [] if comun.cui(str(c))}
    return gasite, negasite


def fara_depunere(raspuns: dict) -> bool:
    """Răspunsul ANAF pentru un an fără bilanț depus: denumirea goală și lista de indicatori goală."""
    return not str(raspuns.get("deni") or "").strip() and not raspuns.get("i")


def citeste_bilant(raspuns: dict) -> dict | None:
    """Un răspuns al serviciului de bilanț → {an, cifra_afaceri, salariati, profit_net, active, caen_bilant,
    den_caen} sau None dacă firma nu are bilanț pe anul cerut (fără depunere sau fără niciun indicator): None, nu
    zerouri, ca o firmă fără date să nu se numere la „0 salariați”. Un indicator care lipsește din tipul acesta de
    bilanț rămâne None; doar un indicator raportat cu 0 dă 0."""
    indicatori = raspuns.get("i") or []
    if fara_depunere(raspuns) or not indicatori:
        return None
    val = {}
    for x in indicatori:
        v = x.get("val_indicator")
        if v is not None:
            val[_text(x.get("val_den_indicator"))] = Decimal(str(v))

    def unul(*nume):
        for n in nume:
            if n in val:
                return val[n]
        return None

    profit, pierdere = unul("profit net"), unul("pierdere neta")
    imobilizate = next((v for k, v in val.items() if k.startswith("active imobilizate")), None)
    circulante = next((v for k, v in val.items() if k.startswith("active circulante")), None)
    salariati = unul("numar mediu de salariati")
    return {
        "an": int(raspuns["an"]) if raspuns.get("an") else None,
        "cifra_afaceri": unul("cifra de afaceri neta"),
        "salariati": int(salariati) if salariati is not None else None,
        "profit_net": None if profit is None and pierdere is None else (profit or 0) - (pierdere or 0),
        "active": None if imobilizate is None and circulante is None else (imobilizate or 0) + (circulante or 0),
        "caen_bilant": _caen(raspuns.get("caen")),
        "den_caen": str(raspuns.get("den_caen") or "").strip() or None,
    }


# --- cache ---

def dosar_recent() -> Path | None:
    """Cel mai recent dosar de cache (numit după data interogării)."""
    dosare = sorted(d for d in CACHE.glob("*") if d.is_dir() and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.name))
    return dosare[-1] if dosare else None


def tva_din_cache(dosar: Path) -> tuple[dict[str, dict], set[str]]:
    gasite, negasite = {}, set()
    for cale in sorted(dosar.glob("tva_*.json")):
        g, n = citeste_tva(json.loads(cale.read_text(encoding="utf-8")))
        gasite |= g
        negasite |= n
    return gasite, negasite - set(gasite)


def bilant_din_cache(dosar: Path, cui: str) -> tuple[dict | None, bool]:
    """(bilanțul cel mai recent găsit, dacă toți anii necesari sunt în cache)."""
    for an in ANI_BILANT:
        cale = dosar / f"bilant_{an}_{cui}.json"
        if not cale.exists():
            return None, False
        b = citeste_bilant(json.loads(cale.read_text(encoding="utf-8")))
        if b:
            b["an"] = b["an"] or an
            return b, True
    return None, True


def scrie_atomic(cale: Path, text: str) -> None:
    tmp = cale.with_suffix(".part")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(cale)


# --- rețeaua ---

class Respins(Exception):
    """Firewall-ul ANAF a respins cererea: ne oprim, nu insistăm."""


class Client:
    def __init__(self, pauza: float = PAUZA):
        self.pauza, self.ultima, self.cereri = pauza, 0.0, 0

    def cere(self, url: str, corp: bytes | None = None) -> dict:
        for incercare in range(3):
            asteapta = self.ultima + self.pauza - time.monotonic()
            if asteapta > 0:
                time.sleep(asteapta)
            antet = {"User-Agent": USER_AGENT, "Accept": "application/json"}
            if corp is not None:
                antet["Content-Type"] = "application/json"
            cerere = urllib.request.Request(url, data=corp, headers=antet, method="POST" if corp else "GET")
            try:
                with urllib.request.urlopen(cerere, timeout=60) as r:
                    text = r.read().decode("utf-8")
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                eroare = str(e)
                text = None
            finally:
                self.ultima = time.monotonic()
                self.cereri += 1
            if text is not None:
                if "Request Rejected" in text:
                    raise Respins(f"ANAF a respins cererea ({url}): {re.sub(r'<[^>]+>', ' ', text).strip()[:200]}")
                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    eroare = f"răspunsul nu e JSON: {text[:200]!r}"
            print(f"  încercarea {incercare + 1} a eșuat ({eroare}); reîncerc în 5 s", flush=True)
            time.sleep(5)
        raise SystemExit(f"ANAF nu răspunde la {url} după 3 încercări; reluați mai târziu (cache-ul rămâne).")


def cuiuri_din_baza(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT cui FROM atr WHERE cui IS NOT NULL ORDER BY cui")]


def descarca(cuiuri: list[str], dosar: Path, client: Client | None = None) -> dict:
    """Cere de la ANAF ce lipsește din `dosar` pentru `cuiuri`. Întoarce câte cereri a făcut, pe tip."""
    client = client or Client()
    dosar.mkdir(parents=True, exist_ok=True)
    data_interogarii = dosar.name
    nr = {"tva": 0, "bilant": 0}

    gasite, negasite = tva_din_cache(dosar)
    lipsa = [c for c in cuiuri if c not in gasite and c not in negasite]
    for i in range(0, len(lipsa), LOT_TVA):
        lot = lipsa[i:i + LOT_TVA]
        corp = json.dumps([{"cui": int(c), "data": data_interogarii} for c in lot]).encode()
        raspuns = client.cere(URL_TVA, corp)
        if "found" not in raspuns and "notFound" not in raspuns:
            raise SystemExit(f"Registrul TVA a dat un răspuns neașteptat: {str(raspuns)[:300]}")
        scrie_atomic(dosar / f"tva_{lot[0]}_{len(lot)}.json", json.dumps(raspuns, ensure_ascii=False))
        nr["tva"] += 1
        print(f"  registrul TVA: {min(i + LOT_TVA, len(lipsa))}/{len(lipsa)} CUI-uri", flush=True)

    for k, cui in enumerate(cuiuri, start=1):
        for an in ANI_BILANT:
            cale = dosar / f"bilant_{an}_{cui}.json"
            if not cale.exists():
                raspuns = client.cere(URL_BILANT.format(an=an, cui=cui))
                if not isinstance(raspuns, dict) or not ("i" in raspuns or "an" in raspuns):
                    raise SystemExit(f"Bilanțul {an} pentru {cui}: răspuns neașteptat: {str(raspuns)[:300]}")
                scrie_atomic(cale, json.dumps(raspuns, ensure_ascii=False))
                nr["bilant"] += 1
            if citeste_bilant(json.loads(cale.read_text(encoding="utf-8"))):
                break   # avem bilanțul cel mai recent; nu mai cerem anul dinainte
        if k % 50 == 0 or k == len(cuiuri):
            print(f"  bilanțuri: {k}/{len(cuiuri)} CUI-uri ({client.cereri} cereri până acum)", flush=True)
    return nr


# --- importul în bază ---

SQL_FIRMA = """
INSERT INTO firme_anaf (cui, gasit_registru, denumire, data_inregistrare, cod_caen, stare, stare_text, judet_sediu,
                        an_bilant, cifra_afaceri, salariati, profit_net, active, caen_bilant, den_caen,
                        descarcat_la, sursa)
VALUES (%(cui)s, %(gasit_registru)s, %(denumire)s, %(data_inregistrare)s, %(cod_caen)s, %(stare)s, %(stare_text)s,
        %(judet_sediu)s, %(an_bilant)s, %(cifra_afaceri)s, %(salariati)s, %(profit_net)s, %(active)s,
        %(caen_bilant)s, %(den_caen)s, %(descarcat_la)s, %(sursa)s)
"""

# Contorul din #radar, pe aceleași rânduri ca pagina (ATR-urile peste 1 MW): firmele cu 0 salariați și cifra de
# afaceri 0 în bilanțul găsit. Fără bilanț, cifrele sunt NULL și nu intră aici (NULL = 0 nu e adevărat în SQL), ci în
# `fara_cui` (lista nu dă CUI-ul, n-am avut ce căuta) sau `fara_bilant` (are CUI, dar n-am găsit bilanț 2025 sau 2024).
# Pagina (app.js: firmaGoala, contorul) aplică aceeași regulă pe radar.json.
SQL_CONTOR = """
SELECT count(*) FILTER (WHERE firma_salariati = 0 AND firma_cifra_afaceri = 0)                    AS atr,
       coalesce(sum(mw) FILTER (WHERE firma_salariati = 0 AND firma_cifra_afaceri = 0), 0)       AS mw,
       count(*) FILTER (WHERE cui IS NULL)                                                        AS fara_cui,
       count(*) FILTER (WHERE cui IS NOT NULL AND an_bilant IS NULL)                              AS fara_bilant,
       count(*)                                                                                   AS total
FROM v_radar_termene
"""


def contor_firme(conn) -> dict:
    """{atr, mw, fara_cui, fara_bilant, total}: contorul din #radar, pentru toată țara."""
    r = conn.execute(SQL_CONTOR).fetchone()
    return dict(zip(("atr", "mw", "fara_cui", "fara_bilant", "total"), r))


@dataclass
class Rezultat:
    dosar: str
    cuiuri: int = 0
    scrise: int = 0
    in_registru: int = 0
    negasite_registru: int = 0
    pe_an: dict[int, int] = field(default_factory=dict)
    fara_bilant: int = 0
    raspuns_gol: list[str] = field(default_factory=list)   # CUI-uri cu cel puțin un răspuns de bilanț gol
    fara_nimic: list[str] = field(default_factory=list)
    nedescarcate: list[str] = field(default_factory=list)


def randuri_firme(cuiuri: list[str], dosar: Path, rez: Rezultat) -> list[dict]:
    gasite, negasite = tva_din_cache(dosar)
    descarcat_la = date.fromisoformat(dosar.name)
    randuri = []
    for cui in cuiuri:
        bilant, complet = bilant_din_cache(dosar, cui)
        in_tva = cui in gasite or cui in negasite
        if not in_tva or (not complet and not bilant):
            rez.nedescarcate.append(cui)
            continue
        t = gasite.get(cui) or {}
        b = bilant or {}
        randuri.append({
            "cui": cui, "gasit_registru": cui in gasite,
            "denumire": t.get("denumire"), "data_inregistrare": t.get("data_inregistrare"),
            "cod_caen": t.get("cod_caen"), "stare": t.get("stare"), "stare_text": t.get("stare_text"),
            "judet_sediu": t.get("judet_sediu"),
            "an_bilant": b.get("an"), "cifra_afaceri": b.get("cifra_afaceri"), "salariati": b.get("salariati"),
            "profit_net": b.get("profit_net"), "active": b.get("active"),
            "caen_bilant": b.get("caen_bilant"), "den_caen": b.get("den_caen"),
            "descarcat_la": descarcat_la, "sursa": SURSA,
        })
        if any(fara_depunere(json.loads(c.read_text(encoding="utf-8"))) for c in dosar.glob(f"bilant_*_{cui}.json")):
            rez.raspuns_gol.append(cui)
        rez.in_registru += cui in gasite
        rez.negasite_registru += cui in negasite
        if bilant:
            rez.pe_an[b["an"]] = rez.pe_an.get(b["an"], 0) + 1
        else:
            rez.fara_bilant += 1
            if cui not in gasite:
                rez.fara_nimic.append(cui)
    return randuri


def importa(conn, dosar: Path, verifica: bool = False) -> Rezultat:
    """Înlocuiește tot tabelul firme_anaf cu ce e în `dosar`, într-o singură tranzacție."""
    rez = Rezultat(str(dosar))
    cuiuri = cuiuri_din_baza(conn)
    rez.cuiuri = len(cuiuri)
    randuri = randuri_firme(cuiuri, dosar, rez)
    if verifica:
        return rez
    with conn.transaction():
        sterse = conn.execute("DELETE FROM firme_anaf").rowcount
        for r in randuri:
            conn.execute(SQL_FIRMA, r)
        rez.scrise = len(randuri)
        comun.noteaza_import(conn, rez.dosar, amprenta(dosar), rez.scrise, rez.scrise, 0, 0, sterse)
    return rez


def amprenta(dosar: Path) -> str:
    """sha256 peste toate fișierele din cache (nume și conținut), ca două importuri să se poată compara."""
    h = hashlib.sha256()
    for cale in sorted(dosar.glob("*.json")):
        h.update(cale.name.encode() + b"\0" + cale.read_bytes() + b"\0")
    return h.hexdigest()


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("comanda", choices=["descarca", "importa"])
    p.add_argument("--dsn", help="adresa bazei (altfel DATABASE_URL)")
    p.add_argument("--nou", action="store_true", help="descarca: un dosar nou, cu data de azi")
    p.add_argument("--dosar", type=Path, help="dosarul de cache (implicit cel mai recent din date_brute/cache/anaf/)")
    p.add_argument("--verifica", action="store_true", help="importa: doar arată ce ar scrie")
    args = p.parse_args(argv)

    dosar = args.dosar or (None if args.nou else dosar_recent())
    if args.comanda == "descarca":
        dosar = dosar or CACHE / date.today().isoformat()
        with conecteaza(args.dsn) as conn:
            cuiuri = cuiuri_din_baza(conn)
        print(f"{len(cuiuri)} CUI-uri din tabelul atr; cache: {dosar}", flush=True)
        try:
            nr = descarca(cuiuri, dosar)
        except Respins as e:
            print(f"OPRIT: {e}")
            return 1
        print(f"OK: {nr['tva']} cereri la registrul TVA, {nr['bilant']} cereri de bilanț (restul erau în cache).")
        return 0

    if not dosar or not dosar.exists():
        print("Nu există cache ANAF (rulați întâi: python backend/src/descarca_anaf.py descarca).")
        return 1
    with conecteaza(args.dsn) as conn:
        rez = importa(conn, dosar, verifica=args.verifica)
    ani = ", ".join(f"{n} pe {an}" for an, n in sorted(rez.pe_an.items(), reverse=True)) or "niciunul"
    print(f"{dosar.name}: {rez.cuiuri} CUI-uri în atr; {rez.in_registru} găsite în registrul TVA,"
          f" {rez.negasite_registru} negăsite; bilanțuri: {ani}; fără bilanț (nici 2025, nici 2024): {rez.fara_bilant};"
          f" fără nicio dată ANAF: {len(rez.fara_nimic)}; cu cel puțin un răspuns de bilanț gol: {len(rez.raspuns_gol)}")
    if rez.nedescarcate:
        print(f"AVERTISMENT {len(rez.nedescarcate)} CUI-uri nu sunt încă în cache (rulați descarca):"
              f" {', '.join(rez.nedescarcate[:10])}{' …' if len(rez.nedescarcate) > 10 else ''}")
    print("verificare: nu am scris nimic." if args.verifica else f"OK: {rez.scrise} firme în firme_anaf.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
