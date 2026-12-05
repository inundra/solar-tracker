"""Importă direct ieșirile pipeline-ului, `pipeline/outputs/<site_id>.json` (issue #40).

Folosire:
    python backend/src/importa_iesiri_pipeline.py pipeline/outputs/*.json
    python backend/src/importa_iesiri_pipeline.py pipeline/outputs/tismana_1.json --verifica   # simulează

Formatul e cel din pipeline/CONTRACT.md (validat cu pipeline/CONTRACT.schema.json, dacă `jsonschema` e instalat).
Pentru fiecare fișier:
- o detecție cu `detectie_id` = `site_id`, sursa „pipeline”, geometria = AOI-ul din pipeline/config/sites.yaml;
- etapa: neînceput → teren_gol, în construcție → santier (panouri după `modules_date`), construit → gata,
  nesigur → nesigur;
- `clearing_date.to` / `modules_date.to` → data_defrisare / data_module (prima imagine care arată evenimentul);
- `mwp.low/high` → mwp_min/mwp_max (mwp_estimat = mijlocul intervalului);
- jurnalul de dovezi din `evidence` (data imaginii, produs, tile, clear_frac; claim și valorile în note);
- stadiile lunare în `stadii_pipeline` (pentru v_comparatie_stadii), doar dacă site-ul are un `parc_id` în
  pipeline/checks/parc_ids.yaml; luna ia etapa în vigoare la sfârșitul lunii (stage_series e o funcție în trepte).
Totul într-o singură tranzacție; la orice eroare nu scrie nimic. Rularea repetată actualizează, fără duplicate.
"""

from __future__ import annotations

import argparse
import calendar
import json
import sys
from datetime import date
from pathlib import Path

import yaml

import comun
import importa_detectii
import importa_stadii_pipeline
from db import REPO, conecteaza

SITES_YAML = REPO / "pipeline" / "config" / "sites.yaml"
PARC_IDS_YAML = REPO / "pipeline" / "checks" / "parc_ids.yaml"
SCHEMA = REPO / "pipeline" / "CONTRACT.schema.json"

ETAPE = {"neînceput": "teren_gol", "în construcție": "santier", "construit": "gata", "nesigur": "nesigur"}


def sursa_imagine(produs: str) -> str:
    p = produs.upper()
    if "S2" in p or "SENTINEL-2" in p or "SENTINEL2" in p:
        return "sentinel-2"
    if "S1" in p or "SENTINEL-1" in p or "SENTINEL1" in p:
        return "sentinel-1"
    return "alta"


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def _sfarsit_luna(luna: date) -> date:
    return luna.replace(day=calendar.monthrange(luna.year, luna.month)[1])


def etapa(stage: str, la: date, data_module: date | None) -> str:
    """Etapa din contract → stadiul din bază; „în construcție” devine „panouri” de la data modulelor."""
    cod = ETAPE[stage]
    if cod == "santier" and data_module and la >= data_module:
        return "panouri"
    return cod


def stadiu_la(serie: list[dict], la: date, data_module: date | None) -> str | None:
    """Etapa în vigoare la data `la` (ultima schimbare de până atunci), sau None înainte de prima."""
    curent = None
    for intrare in serie:
        if _d(intrare["date"]) <= la:
            curent = intrare
    return etapa(curent["stage"], la, data_module) if curent else None


def valideaza(obj: dict, schema: dict | None) -> list[str]:
    if schema is not None:
        try:
            import jsonschema
        except ImportError:
            schema = None
        else:
            v = jsonschema.Draft202012Validator(schema)
            return [f"{'/'.join(map(str, e.path)) or '(rădăcină)'}: {e.message}" for e in v.iter_errors(obj)]
    erori = [f"lipsește câmpul {c}" for c in ("site_id", "current_stage", "stage_series", "evidence", "provenance")
             if c not in obj]
    if not erori and obj["current_stage"] not in ETAPE:
        erori.append(f"current_stage „{obj['current_stage']}” nu e în contract")
    return erori


def converteste(obj: dict, site: dict, parc_id: str | None) -> tuple[dict, list[dict]]:
    """Un JSON din contract → (Feature pentru importa_detectii, rânduri pentru stadii_pipeline)."""
    prov = obj["provenance"]
    versiune = f"pipeline-{prov['git_commit']}-{prov['params_hash']}"
    data_module = _d((obj.get("modules_date") or {}).get("to"))
    data_defrisare = _d((obj.get("clearing_date") or {}).get("to"))
    serie = sorted(obj["stage_series"], key=lambda x: x["date"])
    dovezi = {e["id"]: e for e in obj["evidence"]}

    jurnal = []
    for e in sorted(obj["evidence"], key=lambda x: (x["image_date"], x["id"])):
        la = _d(e["image_date"])
        valori = ", ".join(f"{k}={v}" for k, v in sorted((e.get("values") or {}).items()))
        jurnal.append({
            "data_imagine": e["image_date"], "stadiu": stadiu_la(serie, la, data_module) or "nesigur",
            "sursa_imagine": sursa_imagine(e["product"]), "id_imagine": e["image_id"], "tile": e.get("tile"),
            "cer_senin": e.get("clear_frac"), "note": f"{e['id']} {e['claim']} ({e['product']}): {valori}".strip(),
        })

    mwp = obj.get("mwp") or None
    generat = _d(obj["generated_at"][:10])
    ultima_decisiva = max((x["data_imagine"] for x in jurnal if x["stadiu"] != "nesigur"), default=None)
    props = {
        "detectie_id": obj["site_id"], "sursa": "pipeline", "judet": site.get("county"), "uat": site.get("name"),
        "stadiu_curent": etapa(obj["current_stage"], generat, data_module),
        "data_stadiu": ultima_decisiva, "data_defrisare": data_defrisare and data_defrisare.isoformat(),
        "data_module": data_module and data_module.isoformat(),
        "mwp_estimat": round((mwp["low"] + mwp["high"]) / 2, 3) if mwp else None,
        "mwp_min": mwp["low"] if mwp else None, "mwp_max": mwp["high"] if mwp else None,
        "parc_id": parc_id, "versiune_pipeline": versiune, "jurnal": jurnal,
    }
    feature = {"type": "Feature", "properties": props,
               "geometry": {"type": "Polygon", "coordinates": site["geometry"]}}

    stadii = []
    if parc_id and serie:
        luna = _d(serie[0]["date"]).replace(day=1)
        ultima = _d(prov["date_range"][1]) if prov.get("date_range") else generat
        ultima = min(ultima, generat).replace(day=1)
        while luna <= ultima:
            sfarsit = _sfarsit_luna(luna)
            rand = {"parc_id": parc_id, "luna": luna.strftime("%Y-%m"), "versiune_model": versiune,
                    "stadiu": stadiu_la(serie, sfarsit, data_module) or "nesigur",
                    "mwp_estimat": props["mwp_estimat"], "mwp_min": props["mwp_min"], "mwp_max": props["mwp_max"],
                    "suprafata_panouri_ha": obj.get("panel_area_ha")}
            # dovada lunii: o imagine S2 din aceeași lună, citată de schimbarea de etapă din luna asta
            for intrare in reversed(serie):
                if _d(intrare["date"]).replace(day=1) == luna:
                    citate = [dovezi[i] for i in intrare["evidence_ids"] if i in dovezi]
                    citate = [e for e in citate if _d(e["image_date"]).replace(day=1) == luna]
                    citate.sort(key=lambda e: (sursa_imagine(e["product"]) != "sentinel-2", -(e.get("clear_frac") or 0)))
                    if citate:
                        e = citate[0]
                        rand |= {"sursa_imagine": sursa_imagine(e["product"]), "data_imagine": e["image_date"],
                                 "id_imagine": e["image_id"], "cer_senin": e.get("clear_frac")}
                    break
            stadii.append({k: ("" if v is None else str(v)) for k, v in rand.items()})
            luna = date(luna.year + luna.month // 12, luna.month % 12 + 1, 1)
    return feature, stadii


def citeste_yaml(cale: Path) -> dict:
    return yaml.safe_load(cale.read_text(encoding="utf-8")) or {} if cale.exists() else {}


def importa(conn, fisiere: list[Path], verifica: bool = False, sites_yaml: Path = SITES_YAML,
            parc_ids_yaml: Path = PARC_IDS_YAML, schema: Path | None = SCHEMA) -> tuple[list[str], dict]:
    """Întoarce (erori, statistici). La orice eroare nu scrie nimic."""
    erori: list[str] = []
    sites = {s["id"]: s for s in citeste_yaml(sites_yaml).get("sites", [])}
    parc_ids = citeste_yaml(parc_ids_yaml)
    sch = json.loads(schema.read_text(encoding="utf-8")) if schema and schema.exists() else None
    parcuri_in_baza = {r[0] for r in conn.execute("SELECT parc_id FROM parcuri")}

    features, stadii = [], []
    for cale in fisiere:
        try:
            obj = json.loads(cale.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            erori.append(f"{cale.name}: nu pot citi JSON-ul ({e})")
            continue
        probleme = valideaza(obj, sch)
        if probleme:
            erori += [f"{cale.name}: {p}" for p in probleme]
            continue
        site = sites.get(obj["site_id"])
        if not site or not site.get("geometry"):
            erori.append(f"{cale.name}: site-ul {obj['site_id']} nu are AOI în {sites_yaml.name}")
            continue
        parc_id = parc_ids.get(obj["site_id"])
        if parc_id and parc_id not in parcuri_in_baza:
            erori.append(f"{cale.name}: parcul {parc_id} nu e în bază (importați întâi validare/parcuri.csv)")
            continue
        try:
            f, s = converteste(obj, site, parc_id)
        except (KeyError, TypeError, ValueError) as e:
            erori.append(f"{cale.name}: {e!r}")
            continue
        features.append(f)
        stadii += s

    stat = {"fisiere": len(fisiere), "detectii": 0, "jurnal": 0, "stadii_noi": 0, "stadii_actualizate": 0}
    if erori:
        return erori, stat
    valori_stadii = importa_stadii_pipeline.pregateste(stadii, parcuri_in_baza, erori)
    if erori:
        return erori, stat

    class Simulare(Exception):
        pass

    nume = ", ".join(c.name for c in fisiere)
    try:
        with conn.transaction():
            rez = importa_detectii.Rezultat(nume, "-")
            importa_detectii.importa_features(conn, features, rez)
            if rez.erori:
                erori += rez.erori
                raise Simulare
            stat["detectii"], stat["jurnal"] = rez.linii, rez.jurnal
            stat["stadii_noi"], stat["stadii_actualizate"] = importa_stadii_pipeline.scrie(conn, valori_stadii)
            for cale in fisiere:
                comun.noteaza_import(conn, str(cale), comun.sha256(cale), 1, 0, 0, 0)
            if verifica:
                raise Simulare
    except Simulare:
        pass
    return erori, stat


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("json", type=Path, nargs="+", help="pipeline/outputs/<site_id>.json")
    p.add_argument("--sites", type=Path, default=SITES_YAML, help="AOI-urile (implicit pipeline/config/sites.yaml)")
    p.add_argument("--parc-ids", type=Path, default=PARC_IDS_YAML, help="site_id → parc_id")
    p.add_argument("--dsn", help="adresa bazei (altfel DATABASE_URL)")
    p.add_argument("--verifica", action="store_true", help="simulează importul și anulează la final")
    args = p.parse_args(argv)
    lipsa = [c for c in args.json if not c.exists()]
    if lipsa:
        print(f"Nu găsesc {', '.join(map(str, lipsa))}")
        return 1
    with conecteaza(args.dsn) as conn:
        erori, s = importa(conn, args.json, args.verifica, args.sites, args.parc_ids)
    for e in erori:
        print(f"EROARE      {e}")
    if erori:
        print(f"\n{len(erori)} erori: nu am importat nimic.")
        return 1
    print(f"OK: {s['fisiere']} ieșiri → {s['detectii']} detecții, {s['jurnal']} intrări în jurnal,"
          f" {s['stadii_noi']} stadii lunare noi, {s['stadii_actualizate']} actualizate.")
    if args.verifica:
        print("Simulare: nimic nu a fost scris în bază.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
