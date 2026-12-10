"""Importă datele PIF din alte surse decât lista Guvernului în tabelul `pif_alte_surse` (migrarea 006).

Folosire:
    python backend/src/importa_pif_alte_surse.py                 # backend/date_brute/pif_alte_surse.csv
    python backend/src/importa_pif_alte_surse.py alt_fisier.csv

Surse (coloana `tip_sursa`): data țintă din lista câștigătorilor CfD (`cfd_data_tinta`), termenul anunțat de firmă
(`declaratie_companie`) și o punere sub tensiune parțială (`pus_sub_tensiune`). Coloane: numar_atr, cui, titular,
judet, mw_atr, tip_sursa, data, precizie, mw_acoperit, sursa_url, sursa_publicata_la, potrivire, cui_confirmat, nota.

Fiecare linie se leagă de un ATR din tabelul `atr` (importați întâi lista Guvernului):
- după numărul ATR și CUI, când linia are CUI;
- după numărul ATR și titular, când CUI-ul lipsește. Titularul se compară fără litere mari, diacritice și spații
  în plus („FIRMA  VIITOR srl” = „Firmă Viitor SRL”).
Când nu găsim exact un ATR, linia se păstrează cu atr_id NULL și scriptul o afișează, cu motivul.
Liniile au fost potrivite cu ATR-urile după numele firmei; CUI-ul nu e confirmat.

Importul nu atinge tabelul `atr`: PIF-ul din listă (data_pif, pif_text) rămâne cel al operatorului.
Fiecare rulare înlocuiește tot conținutul tabelului cu fișierul dat, deci rularea repetată dă același rezultat.
O linie cu erori (tip sau precizie necunoscută, dată ilizibilă, link care nu e http) oprește importul: nu se scrie
nimic.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

import comun
from db import BACKEND, conecteaza

FISIER = BACKEND / "date_brute" / "pif_alte_surse.csv"
COLOANE = ["numar_atr", "cui", "titular", "judet", "mw_atr", "tip_sursa", "data", "precizie", "mw_acoperit",
           "sursa_url", "sursa_publicata_la", "potrivire", "cui_confirmat", "nota"]
OBLIGATORII = ["numar_atr", "titular", "tip_sursa", "data", "precizie", "sursa_url", "potrivire", "cui_confirmat"]
TIPURI = {"cfd_data_tinta", "declaratie_companie", "pus_sub_tensiune"}
PRECIZII = {"zi", "luna", "trimestru"}

SQL_LINIE = """
INSERT INTO pif_alte_surse (atr_id, numar_atr, cui, titular, judet, mw_atr, tip_sursa, data, precizie, mw_acoperit,
                            sursa_url, sursa_publicata_la, potrivire, cui_confirmat, nota)
VALUES (%(atr_id)s, %(numar_atr)s, %(cui)s, %(titular)s, %(judet)s, %(mw_atr)s, %(tip_sursa)s, %(data)s,
        %(precizie)s, %(mw_acoperit)s, %(sursa_url)s, %(sursa_publicata_la)s, %(potrivire)s, %(cui_confirmat)s,
        %(nota)s)
"""


@dataclass
class Rezultat:
    fisier: str
    sha256: str
    linii: int = 0
    dupa_cui: int = 0
    dupa_titular: int = 0
    sterse: int = 0
    nelegate: list[tuple[int, dict, str]] = field(default_factory=list)   # (linia, valori, motivul)
    avertismente: list[str] = field(default_factory=list)
    erori: list[str] = field(default_factory=list)


def sfarsit_de_perioada(d: date, precizie: str) -> bool:
    """O dată cu precizia „luna” sau „trimestru” trebuie să fie ultima zi a perioadei."""
    ultima_zi_din_luna = (d + timedelta(days=1)).day == 1
    if precizie == "luna":
        return ultima_zi_din_luna
    if precizie == "trimestru":
        return ultima_zi_din_luna and d.month % 3 == 0
    return True


def citeste(cale: Path, rez: Rezultat) -> list[tuple[int, dict]]:
    """Liniile fișierului, validate și convertite. Problemele merg în rez.erori și rez.avertismente."""
    randuri = comun.citeste_csv(cale)
    if randuri:
        lipsa = [c for c in COLOANE if c not in randuri[0]]
        if lipsa:
            rez.erori.append(f"lipsesc coloanele: {', '.join(lipsa)}")
            return []
    valori = []
    for nr, r in enumerate(randuri, start=2):   # linia 1 e antetul
        erori = [f"lipsește `{c}`" for c in OBLIGATORII if not r.get(c)]
        if r.get("tip_sursa") and r["tip_sursa"] not in TIPURI:
            erori.append(f"tip_sursa necunoscut: „{r['tip_sursa']}”")
        if r.get("precizie") and r["precizie"] not in PRECIZII:
            erori.append(f"precizie necunoscută: „{r['precizie']}”")
        if r.get("sursa_url") and not r["sursa_url"].lower().startswith(("http://", "https://")):
            erori.append(f"sursa_url nu e un link http(s): „{r['sursa_url']}”")
        if r.get("cui_confirmat") and r["cui_confirmat"] not in ("da", "nu"):
            erori.append(f"cui_confirmat trebuie să fie „da” sau „nu”, nu „{r['cui_confirmat']}”")
        v = {c: r.get(c) for c in COLOANE}
        for c in ("data", "sursa_publicata_la"):
            if r.get(c):
                try:
                    v[c] = date.fromisoformat(r[c])
                except ValueError:
                    erori.append(f"{c} nu e o dată AAAA-LL-ZZ: „{r[c]}”")
        for c in ("mw_atr", "mw_acoperit"):
            if r.get(c):
                try:
                    v[c] = Decimal(r[c])
                except InvalidOperation:
                    erori.append(f"{c} nu e un număr: „{r[c]}”")
        if erori:
            rez.erori += [f"linia {nr}: {e}" for e in erori]
            continue
        v["cui"] = comun.cui(r.get("cui"))
        v["cui_confirmat"] = r["cui_confirmat"] == "da"
        if not sfarsit_de_perioada(v["data"], v["precizie"]):
            rez.avertismente.append(f"linia {nr}: data {v['data']} cu precizia „{v['precizie']}” nu e ultima zi a"
                                    " perioadei; termenul s-ar socoti trecut prea devreme")
        valori.append((nr, v))
    return valori


def leaga(conn, v: dict) -> tuple[int | None, str]:
    """ATR-ul liniei: după număr + CUI, sau după număr + titular când CUI-ul lipsește.
    Întoarce (atr_id, regula) sau (None, motivul)."""
    candidati = conn.execute("SELECT id, cui, titular, mw FROM atr WHERE numar = %s ORDER BY id",
                             (v["numar_atr"],)).fetchall()
    if v["cui"]:
        regula, gasite = "numar+cui", [c for c in candidati if c[1] == v["cui"]]
    else:
        titular = comun.fara_diacritice(v["titular"])
        regula, gasite = "numar+titular", [c for c in candidati if comun.fara_diacritice(c[2]) == titular]
    dupa = "CUI" if v["cui"] else "titular"
    if len(gasite) == 1:
        return gasite[0][0], regula
    if not candidati:
        return None, "numărul ATR nu e în listă"
    if not gasite:
        return None, f"numărul ATR e în listă, dar cu alt {dupa}"
    return None, f"{len(gasite)} ATR-uri cu același număr și același {dupa}"


def importa(conn, cale: Path = FISIER) -> Rezultat:
    rez = Rezultat(str(cale), comun.sha256(cale))
    valori = citeste(cale, rez)
    if rez.erori:
        return rez
    with conn.transaction():
        rez.sterse = conn.execute("DELETE FROM pif_alte_surse").rowcount
        for nr, v in valori:
            atr_id, cum = leaga(conn, v)
            if atr_id is None:
                rez.nelegate.append((nr, v, cum))
            else:
                rez.dupa_cui += cum == "numar+cui"
                rez.dupa_titular += cum == "numar+titular"
                mw = conn.execute("SELECT mw FROM atr WHERE id = %s", (atr_id,)).fetchone()[0]
                if v["mw_atr"] is not None and abs(v["mw_atr"] - mw) > Decimal("0.01"):
                    rez.avertismente.append(f"linia {nr}: ATR {v['numar_atr']} are {mw} MW în listă, sursa spune"
                                            f" {v['mw_atr']} MW; verificați legătura")
            conn.execute(SQL_LINIE, {**v, "atr_id": atr_id})
            rez.linii += 1
        comun.noteaza_import(conn, rez.fisier, rez.sha256, rez.linii, rez.linii, 0, 0, rez.sterse)
    return rez


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv", type=Path, nargs="?", default=FISIER)
    p.add_argument("--dsn", help="adresa bazei (altfel DATABASE_URL)")
    args = p.parse_args(argv)
    if not args.csv.exists():
        print(f"Nu găsesc {args.csv}")
        return 1
    with conecteaza(args.dsn) as conn:
        rez = importa(conn, args.csv)
    for e in rez.erori:
        print(f"EROARE      {e}")
    if rez.erori:
        print(f"\n{len(rez.erori)} erori: nu am importat nimic.")
        return 1
    for a in rez.avertismente:
        print(f"AVERTISMENT {a}")
    legate = rez.dupa_cui + rez.dupa_titular
    print(f"{args.csv.name}: {rez.linii} linii, {legate} legate de un ATR ({rez.dupa_cui} după număr + CUI,"
          f" {rez.dupa_titular} după număr + titular), {len(rez.nelegate)} nelegate (rămân cu atr_id NULL)")
    for nr, v, motiv in rez.nelegate:
        print(f"NELEGATĂ    linia {nr}: ATR {v['numar_atr']}, {v['titular']}, CUI {v['cui'] or '–'},"
              f" {v['tip_sursa']} {v['data']}: {motiv}")
    print("Legăturile sunt făcute după numele firmei; CUI-ul nu e confirmat.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
