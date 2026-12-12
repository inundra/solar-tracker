"""Refă baza MWitness de la zero, cu toate datele reale din repo (issue #38).

Folosire:
    python backend/src/incarca_tot.py               # șterge tot din baza din DATABASE_URL și reîncarcă
    python backend/src/incarca_tot.py --fara-reset  # doar completează / actualizează (importurile sunt idempotente)
    bash backend/incarca_tot.sh                     # același lucru, din shell

Pașii, în ordine:
 1. golește schema public (doar fără --fara-reset; cere --da dacă baza nu e pe localhost);
 2. migrările din sql/migrari/;
 3. conturul județelor (geoBoundaries ROU ADM1, CC BY 4.0), descărcat o dată în date_brute/cache/;
 4. ATR-urile din date_brute/atr_guvern_2026.csv (lista Guvernului);
 5. PIF-urile din alte surse (CfD, anunțuri ale firmelor) din date_brute/pif_alte_surse.csv, legate de ATR-uri;
 6. firmele care dețin ATR-uri, din datele publice ANAF descărcate în date_brute/cache/anaf/ (descarca_anaf.py);
 7. setul de adevăr: validare/parcuri.csv și validare/stadii_lunare.csv;
 8. ieșirile pipeline-ului: backend/date_brute/pipeline/*.json (puse în repo prin PR, #41), altfel pipeline/outputs/*.json (#40), dacă există;
 9. parcurile deja construite din TZ-SAM și OSM, din date_brute/cache/ (#39), dacă au fost descărcate;
10. candidații ATR pentru fiecare detecție (leaga_atr.py propune);
11. totalurile, ca în /api/sanatate și /api/judete.

Pașii 6, 8 și 9 sunt săriți (cu un mesaj) când fișierele lor lipsesc, ca scriptul să meargă și înainte de predare.
Pasul 6 nu descarcă nimic: citește doar cache-ul (descărcarea, ~20 de minute: descarca_anaf.py descarca).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from db import BACKEND, REPO, citeste_env, conecteaza
from descarca_anaf import contor_firme
from descarca_anaf import dosar_recent as dosar_anaf

SRC = BACKEND / "src"
CACHE = BACKEND / "date_brute" / "cache"

JUDETE_URL = ("https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/"
              "gbOpen/ROU/ADM1/geoBoundaries-ROU-ADM1_simplified.geojson")
JUDETE_SHA256 = "575dd44adcf34264baf4cf9fe5e4d5ed79dabcd1ccc11e592cb4c4a5895d6968"
JUDETE_FISIER = CACHE / "geoBoundaries-ROU-ADM1_simplified.geojson"

ATR_CSV = BACKEND / "date_brute" / "atr_guvern_2026.csv"
PIF_ALTE_SURSE_CSV = BACKEND / "date_brute" / "pif_alte_surse.csv"
# #41: ieșirile finale intră în repo prin PR în backend/date_brute/pipeline/ (pipeline/outputs/ e în .gitignore).
# Dacă acolo nu e nimic, se folosesc cele de pe calculatorul care a rulat pipeline-ul.
PIPELINE_OUTPUTS_REPO = BACKEND / "date_brute" / "pipeline"
PIPELINE_OUTPUTS = REPO / "pipeline" / "outputs"
OFICIAL_RACORDAT_2026 = 2514  # MW racordați în 2026 până la 20.08 (Transelectrica; sursa în date_brute/palnie_anre_*.json)
SURSE_CONSTRUITE = [("tz-sam", CACHE / "tz_sam_romania.geojson"), ("osm", CACHE / "osm_solar_romania.geojson")]


def pas(titlu: str) -> None:
    print(f"\n== {titlu}", flush=True)


def ruleaza(script: str, *argumente: str | Path) -> None:
    cmd = [sys.executable, str(SRC / script), *map(str, argumente)]
    r = subprocess.run(cmd, cwd=REPO)
    if r.returncode != 0:
        raise SystemExit(f"EȘUAT: {' '.join(cmd[1:])} (cod {r.returncode})")


def descarca(url: str, cale: Path, sha256: str | None = None) -> Path:
    if not cale.exists():
        cale.parent.mkdir(parents=True, exist_ok=True)
        print(f"descarc {url}")
        tmp = cale.with_suffix(cale.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            f.write(r.read())
        tmp.replace(cale)
    if sha256:
        h = hashlib.sha256(cale.read_bytes()).hexdigest()
        if h != sha256:
            raise SystemExit(f"{cale.name}: sha256 {h} diferă de cel așteptat ({sha256}); ștergeți fișierul și reluați.")
    return cale


def goleste(conn) -> None:
    with conn.transaction():
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")


def totaluri(conn) -> dict:
    r = conn.execute(
        "SELECT (SELECT count(*) FROM atr), (SELECT coalesce(sum(mw), 0) FROM atr),"
        " (SELECT count(*) FROM companii), (SELECT count(*) FROM parcuri), (SELECT count(*) FROM stadii_adevar),"
        " (SELECT count(*) FROM detectii), (SELECT count(*) FROM detectii WHERE duplicat_al IS NULL),"
        " (SELECT count(*) FROM stadii_pipeline), (SELECT count(*) FROM legaturi_atr WHERE stare = 'propusa'),"
        " (SELECT count(*) FROM judete WHERE contur IS NOT NULL),"
        " (SELECT coalesce(sum(mwp_construit), 0) FROM v_judete),"
        " (SELECT coalesce(sum(mwp_in_constructie), 0) FROM v_judete)").fetchone()
    chei = ["atr", "mw_aprobat", "companii", "parcuri", "stadii_adevar", "detectii", "detectii_unice",
            "stadii_pipeline", "legaturi_propuse", "judete_cu_contur", "mwp_construit", "mwp_in_constructie"]
    return dict(zip(chei, r))


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fara-reset", action="store_true", help="nu golește baza; doar aplică ce lipsește")
    p.add_argument("--da", action="store_true", help="confirmă golirea unei baze care nu e pe localhost")
    p.add_argument("--fara-judete", action="store_true", help="sare peste conturul județelor (fără internet)")
    args = p.parse_args(argv)

    citeste_env()
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise SystemExit("Lipsește DATABASE_URL (setați-o în mediu sau în backend/.env).")
    os.environ["DATABASE_URL"] = dsn
    gazda = urlparse(dsn).hostname or "localhost"

    with conecteaza(dsn) as conn:
        if not args.fara_reset:
            if gazda not in ("localhost", "127.0.0.1", "db", "::1") and not args.da:
                raise SystemExit(f"Baza e pe {gazda}, nu local. Rulați cu --da ca s-o goliți și s-o reîncărcați.")
            pas(f"1. golesc baza de pe {gazda}")
            goleste(conn)

    pas("2. migrări")
    ruleaza("migreaza.py")

    pas("3. conturul județelor (geoBoundaries ROU ADM1, CC BY 4.0)")
    if args.fara_judete:
        print("sărit (--fara-judete): harta folosește reședințele de județ")
    else:
        try:
            cale = descarca(JUDETE_URL, JUDETE_FISIER, JUDETE_SHA256)
        except OSError as e:
            print(f"AVERTISMENT nu pot descărca conturul județelor ({e}); harta folosește reședințele de județ")
        else:
            ruleaza("importa_judete.py", cale)

    pas("4. ATR-urile (lista Guvernului)")
    ruleaza("importa_atr.py", ATR_CSV)

    pas("5. PIF-uri din alte surse (CfD, anunțuri ale firmelor)")
    if PIF_ALTE_SURSE_CSV.exists():
        ruleaza("importa_pif_alte_surse.py", PIF_ALTE_SURSE_CSV)
    else:
        print(f"sărit: lipsește {PIF_ALTE_SURSE_CSV.relative_to(REPO)}")

    pas("6. firmele care dețin ATR-uri (date publice ANAF, din cache)")
    if dosar_anaf():
        ruleaza("descarca_anaf.py", "importa")
    else:
        print("sărit: lipsește date_brute/cache/anaf/ (rulați python backend/src/descarca_anaf.py descarca)")

    pas("7. setul de adevăr (validare/)")
    ruleaza("importa_csv.py")

    pas("8. ieșirile pipeline-ului (backend/date_brute/pipeline/ sau pipeline/outputs/)")
    iesiri = []
    for folder in (PIPELINE_OUTPUTS_REPO, PIPELINE_OUTPUTS):
        iesiri = sorted(folder.glob("*.json")) if folder.exists() else []
        if iesiri:
            print(f"din {folder.relative_to(REPO)}/: {len(iesiri)} fișiere")
            break
    if not iesiri:
        print(f"sărit: nu există {PIPELINE_OUTPUTS_REPO.relative_to(REPO)}/*.json sau "
              f"{PIPELINE_OUTPUTS.relative_to(REPO)}/*.json (rulați pipeline-ul sau copiați ieșirile, #41)")
    elif not (SRC / "importa_iesiri_pipeline.py").exists():
        print("sărit: lipsește importa_iesiri_pipeline.py (#40)")
    else:
        ruleaza("importa_iesiri_pipeline.py", *iesiri)

    pas("9. parcuri deja construite (TZ-SAM, OSM)")
    for sursa, cale in SURSE_CONSTRUITE:
        if cale.exists():
            ruleaza("importa_detectii.py", cale, "--sursa", sursa)
        else:
            print(f"sărit {sursa}: lipsește {cale.relative_to(REPO)} (vedeți backend/README.md, #39)")

    pas("10. candidați ATR pentru detecții")
    ruleaza("leaga_atr.py", "propune")

    pas("11. totaluri")
    with conecteaza(dsn) as conn:
        t = totaluri(conn)
    print(f"ATR-uri: {t['atr']} ({t['mw_aprobat']:,.0f} MW aprobați, {t['companii']} companii)")
    print(f"Parcuri în setul de adevăr: {t['parcuri']} ({t['stadii_adevar']} stadii lunare)")
    print(f"Detecții: {t['detectii']} ({t['detectii_unice']} fără duplicate), stadii pipeline: {t['stadii_pipeline']}")
    print(f"MWp construiți: {t['mwp_construit']:,.0f}, în construcție: {t['mwp_in_constructie']:,.0f}")
    print(f"Județe cu contur: {t['judete_cu_contur']}/42, legături ATR propuse: {t['legaturi_propuse']}")
    with conecteaza(dsn) as conn:
        surse = conn.execute(
            "SELECT sursa, count(*), coalesce(sum(mwp), 0) FROM v_detectii"
            " WHERE duplicat_al IS NULL AND stadiu_curent = 'gata' GROUP BY sursa ORDER BY sursa").fetchall()
    for sursa, n, mwp in surse:
        print(f"  construit, {sursa}: {n} parcuri, {mwp:,.0f} MWp (fără duplicate)")
    if t["mwp_construit"]:
        print(f"Construit detectat {t['mwp_construit']:,.0f} MWp față de ~{OFICIAL_RACORDAT_2026:,} MW racordați oficial"
              f" în 2026 ({100 * float(t['mwp_construit']) / OFICIAL_RACORDAT_2026:.0f}%; vedeți backend/README.md)")
    with conecteaza(dsn) as conn:
        firme = conn.execute("SELECT count(*), count(*) FILTER (WHERE an_bilant IS NULL) FROM firme_anaf").fetchone()
        c = contor_firme(conn)   # același contor ca în #radar
    if firme[0]:
        print(f"Firme ANAF: {firme[0]} CUI-uri, {firme[1]} fără bilanț pe 2025 sau 2024. Radar (ATR-uri peste 1 MW):"
              f" {c['atr']} din {c['total']} ATR-uri ({c['mw']:,.0f} MW) la firme fără salariați și cu cifra de afaceri 0"
              f" în ultimul bilanț găsit; {c['fara_cui']} fără CUI în listă (n-am avut ce căuta la ANAF),"
              f" {c['fara_bilant']} cu CUI, dar fără bilanț ANAF pe 2025 sau 2024")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
