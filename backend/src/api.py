"""API-ul MWitness și harta (issue #16), peste baza PostgreSQL + PostGIS.

Pornire:
    pip install -r backend/requirements.txt
    uvicorn api:app --app-dir backend/src --reload
    # harta: http://localhost:8000/   documentația API: http://localhost:8000/docs

Toate răspunsurile sunt doar citire. Geometriile sunt GeoJSON în WGS84.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row

import comun
import raport
from db import BACKEND, REPO, citeste_env

HARTA = BACKEND / "web" / "harta.html"
ID_SIGUR = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
# Pâlnia de la aviz la racordare (cifrele ANRE din 1 nov. 2026 și Transelectrica), cu sursele; prima treaptă din bază.
PALNIE = BACKEND / "date_brute" / "palnie_anre_2026-11-01.json"

# --- radarul de termene ANRE (migrările 004 și 006, docs/decizii/2026-12-09_radar-termene.md) ---
# Semnalele, în ordinea în care le decide v_radar_termene (anulat bate construit, care bate restul).
SEMNALE = ("anulat", "construit", "pif_depasit_dar_cfd", "pif_depasit_neverificat", "pif_depasit_santier",
           "pif_depasit_teren_gol", "in_termen", "termen_alta_sursa", "alta_sursa_depasita", "fara_pif")
# Ordinea rândurilor, alta decât cea de mai sus: întâi ce cere atenție (ORDINE_RADAR), apoi firmele cu cele mai multe
# date (CAMPURI_COMPLET: CUI-ul și cele 6 date ANAF, oricâți MW ar avea), apoi MW descrescător și id-ul, ca ordinea să
# fie stabilă. Aceeași în /api/radar, în /api/radar.csv și pe pagină (app.js, ordineRadar; testul o compară).
ORDINE_RADAR = ("pif_depasit_dar_cfd", "pif_depasit_neverificat", "pif_depasit_santier", "pif_depasit_teren_gol",
                "alta_sursa_depasita", "termen_alta_sursa", "in_termen", "fara_pif", "construit", "anulat")
CAMPURI_COMPLET = ("cui", "firma_stare", "firma_infiintata", "an_bilant", "firma_salariati", "firma_cifra_afaceri",
                   "firma_active")
# câte dintre CAMPURI_COMPLET are rândul; un text gol nu contează (ca în app.js)
SQL_COMPLET = " + ".join(f"(nullif({k}::text, '') IS NOT NULL)::int" for k in CAMPURI_COMPLET)
# "" = toate semnalele, ca opțiunea „Toate semnalele” din formularul paginii
Semnal = Literal["", "anulat", "construit", "pif_depasit_dar_cfd", "pif_depasit_neverificat", "pif_depasit_santier",
                 "pif_depasit_teren_gol", "in_termen", "termen_alta_sursa", "alta_sursa_depasita", "fara_pif"]
TERMEN, TERMEN_PRELUNGIT = "anre_15_2026_art_v", "anre_15_2026_art_v_prelungit"
# Garanția de 30 EUR/kW la cererea autorizației de înființare: beneficiarii CfD nu o depun. Un ATR e „cu CfD” când are
# o dată țintă CfD în pif_alte_surse (tip cfd_data_tinta); în radar asta înseamnă data_cfd nenul. Suma rămâne în date
# și în CSV, iar pagina arată nota în locul ei.
NOTA_GARANTIE_CFD = "beneficiarii CfD sunt scutiți (Ordinul ANRE 16/2026, după CMS, 28.05.2026)"
# data țintă CfD a unui rând din v_atr, la fel ca data_cfd din v_radar_termene (migrarea 006)
SQL_DATA_CFD = ("(SELECT max(p.data) FROM pif_alte_surse p WHERE p.atr_id = v_atr.id"
                " AND p.tip_sursa = 'cfd_data_tinta') AS data_cfd")


def nota_garantie(r: dict) -> str | None:
    """Nota despre garanția unui ATR: textul scutirii CfD sau None (atunci se aplică suma)."""
    return NOTA_GARANTIE_CFD if r["data_cfd"] is not None else None


# Coloanele unui rând din radar (răspunsul JSON și pachetul demo).
# Coloanele firmei (migrarea 007, date ANAF) sunt la final, ca un radar.json vechi să se citească la fel;
# garantie_nota nu e în vedere: o calculează nota_garantie().
CAMPURI_RADAR = ("id", "titular", "cui", "judet", "mw", "numar", "data_atr", "operator", "semnal", "zile_depasire",
                 "pif_text", "stare_pif", "data_pif", "regula", "etapa", "stare_teren", "sursa_teren", "parc_id",
                 "detectie_id", "data_cfd", "mw_cfd", "alte_surse", "conflict_surse",
                 "firma_infiintata", "firma_salariati", "firma_cifra_afaceri", "an_bilant", "firma_stare",
                 "garantie_ai_eur", "firma_active", "garantie_nota")
# Firmele din firme_anaf (migrarea 007), pentru /api/firme și json/firme.json. den_caen_registru nu e o coloană:
# vine din SQL_FIRME.
CAMPURI_FIRMA = ("cui", "gasit_registru", "denumire", "data_inregistrare", "cod_caen", "den_caen_registru", "stare",
                 "stare_text", "judet_sediu", "an_bilant", "cifra_afaceri", "salariati", "profit_net", "active",
                 "caen_bilant", "den_caen", "descarcat_la")
# Registrul TVA dă doar codul CAEN, fără descriere. Descrierea e textul ANAF al aceluiași cod din bilanțurile pe 2025,
# care folosesc deja nomenclatorul nou (CAEN Rev.3, ca registrul); cele pe 2024 au încă textele vechi (Rev.2), deci
# nu le folosim. În cache-ul din 11.12.2026 fiecare cod are un singur text pe 2025. Cod fără bilanț 2025 → NULL.
SQL_FIRME = ("WITH caen_2025 AS (SELECT caen_bilant, min(den_caen) AS den_caen FROM firme_anaf"
             " WHERE an_bilant = 2025 AND caen_bilant IS NOT NULL GROUP BY caen_bilant) SELECT "
             + ", ".join("n.den_caen AS den_caen_registru" if k == "den_caen_registru" else f"f.{k}"
                         for k in CAMPURI_FIRMA)
             + ", f.sursa FROM firme_anaf f LEFT JOIN caen_2025 n ON n.caen_bilant = f.cod_caen")
# Coloanele CSV-ului: codurile, plus texte de citit, ca fișierul trimis mai departe să nu piardă nuanțele.
# Coloanele din alte surse (migrarea 006) și garanția sunt la final, ca vechile coloane să rămână pe aceleași poziții.
CAMPURI_CSV = ("titular", "cui", "judet", "mw", "numar_atr", "data_atr", "operator", "semnal", "semnal_text",
               "zile_depasire", "pif_text", "stare_pif", "data_pif", "regula", "regula_text", "etapa",
               "termen_estimat", "termen_confirmat", "pe_teren", "stare_teren", "sursa_teren", "id",
               "data_cfd", "mw_cfd", "alte_surse", "conflict_surse", "garantie_ai_eur", "garantie_nota")
ETICHETE_RADAR = {
    # etichetele fixe (cartonașele, lista „Semnal”, CSV-ul); pe rânduri, pagina face din ele texte cu cifrele
    # rândului (app.js, textSemnal), cu eticheta fixă când lipsește un câmp
    "semnal": {
        "anulat": "Anulat",
        "construit": "Construit",
        "pif_depasit_neverificat": "Termen trecut, teren neverificat",
        "pif_depasit_santier": "Termen trecut, dar șantierul e pornit",
        "pif_depasit_teren_gol": "Termen trecut, teren gol",
        "pif_depasit_dar_cfd": "Termene care se contrazic",
        "fara_pif": "Rețea rezervată, fără niciun termen public",
        "in_termen": "În termen",
        "termen_alta_sursa": "Termen anunțat în afara listei",
        "alta_sursa_depasita": "Termen anunțat și trecut",
    },
    # datele din alte surse decât lista (migrarea 006): mereu cu tipul și linkul lor
    "tip_sursa": {
        "cfd_data_tinta": "CfD",
        "declaratie_companie": "anunțat de firmă",
        "pus_sub_tensiune": "pus sub tensiune parțial",
    },
    "regula": {
        "contract": "contract existent: termenul general (art. V)",
        "doar_atr": "regulă diferită: fără contract încă",
        "necunoscut": "nu știm: etapa lipsește din listă",
    },
    # „fără șantier legat” înseamnă că n-am legat încă nimic de ATR, nu că nu s-a construit nimic
    "teren": {
        "fara_santier_legat": "neverificat pe teren",
        "teren_gol": "teren gol",
        "santier": "șantier",
        "panouri": "panouri montate",
        "gata": "gata",
        "nesigur": "nori, fără verdict",
    },
    "sursa_teren": {"detectie": "detecție din satelit", "setul_de_adevar": "verificat de echipă (setul de adevăr)"},
}


def numar_ro(x) -> str:
    """Număr cu virgulă zecimală, fără zerouri la coadă (770.980 → „770,98”), cum îl citește Excel în română."""
    if x is None:
        return ""
    s = f"{x:f}" if isinstance(x, Decimal) else str(x)
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


def alte_surse_text(r: dict) -> str:
    """Datele din alte surse ale unui rând, de citit în Excel: „CfD: 2028-09-15 (zi), 520 din 1043,7 MW, <link>”,
    despărțite de „ | ”. MW-ul sursei e arătat față de MW-ul ATR-ului: un CfD acoperă doar o parte din ATR."""
    e = ETICHETE_RADAR["tip_sursa"]
    return " | ".join(
        f"{e.get(s['tip'], s['tip'])}: {s['data']} ({s['precizie']}), "
        + (f"{numar_ro(s['mw'])} din {numar_ro(r['mw'])} MW, " if s["mw"] is not None else "") + s["url"]
        for s in r["alte_surse"] or [])


def csv_radar(randuri: list[dict], termen: dict | None) -> str:
    """CSV-ul radarului: separator „;” și virgulă zecimală (Excel în română), cu BOM ca să se vadă diacriticele.
    Aceleași coloane și valori ca descărcarea din pagină (web/app/app.js, csvRadar)."""
    e = ETICHETE_RADAR
    iesire = io.StringIO()
    w = csv.writer(iesire, delimiter=";", lineterminator="\r\n")
    w.writerow(CAMPURI_CSV)
    for r in randuri:
        contract = r["regula"] == "contract" and termen
        w.writerow([
            r["titular"], r["cui"], r["judet"], numar_ro(r["mw"]), r["numar"], r["data_atr"], r["operator"],
            r["semnal"], e["semnal"][r["semnal"]], r["zile_depasire"], r["pif_text"], r["stare_pif"], r["data_pif"],
            r["regula"], e["regula"][r["regula"]], r["etapa"],
            termen["data"] if contract else None, ("da" if termen["confirmat"] else "nu") if contract else None,
            e["teren"].get(r["stare_teren"], r["stare_teren"]), r["stare_teren"], r["sursa_teren"], r["id"],
            r["data_cfd"], numar_ro(r["mw_cfd"]), alte_surse_text(r), "da" if r["conflict_surse"] else "nu",
            numar_ro(r["garantie_ai_eur"]), r["garantie_nota"],
        ])
    return "﻿" + iesire.getvalue()


def folder_timelapse() -> Path | None:
    """Folderul cu GIF-urile time-lapse (<detectie_id>.gif sau <parc_id>.gif), din MWITNESS_TIMELAPSE_DIR.
    GIF-urile nu intră în repo; pipeline-ul le face cu `python -m src.timelapse`."""
    citeste_env()
    v = os.environ.get("MWITNESS_TIMELAPSE_DIR")
    cale = Path(v) if v else REPO / "pipeline" / "data" / "timelapse"   # unde le scrie pipeline-ul
    return cale if cale.is_dir() else None


def gif_timelapse(*iduri: str | None) -> Path | None:
    folder = folder_timelapse()
    if not folder:
        return None
    for i in iduri:
        if i and ID_SIGUR.match(i):
            for nume in (i, i.lower()):
                cale = folder / f"{nume}.gif"
                if cale.is_file():
                    return cale
    return None


def _feature_collection(randuri: list[dict], camp_geometrie: str = "geometrie") -> dict:
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": r.pop(camp_geometrie), "properties": r} for r in randuri
    ]}


def creeaza_app(dsn: str | None = None) -> FastAPI:
    app = FastAPI(title="MWitness API", version="0.2",
                  description="Parcuri solare, detecții satelitare, ATR-uri și harta aprobat vs construit.")

    def conexiune() -> psycopg.Connection:
        citeste_env()
        adresa = dsn or os.environ.get("DATABASE_URL")
        if not adresa:
            raise HTTPException(500, "Lipsește DATABASE_URL")
        return psycopg.connect(adresa, row_factory=dict_row)

    def interogare(sql: str, params: dict | tuple | None = None) -> list[dict]:
        with conexiune() as conn:
            return conn.execute(sql, params).fetchall()

    def unul(sql: str, params, mesaj: str) -> dict:
        randuri = interogare(sql, params)
        if not randuri:
            raise HTTPException(404, mesaj)
        return randuri[0]

    @app.get("/", include_in_schema=False)
    def acasa():
        # interfața demo (web/app/), care citește pachetul static făcut de exporta_demo.py
        return RedirectResponse("/web/app/")

    @app.get("/harta", include_in_schema=False)
    def harta():
        return FileResponse(HARTA)

    # Leaflet servit local (web/vendor/), ca demo-ul să nu depindă de un CDN
    app.mount("/web", StaticFiles(directory=BACKEND / "web", html=True), name="web")

    @app.get("/api/sanatate", summary="Starea bazei: câte înregistrări are fiecare tabel")
    def sanatate():
        return unul(
            "SELECT (SELECT count(*) FROM parcuri) AS parcuri, (SELECT count(*) FROM detectii) AS detectii,"
            " (SELECT count(*) FROM atr) AS atr, (SELECT count(*) FROM legaturi_atr WHERE stare = 'confirmata')"
            " AS legaturi_confirmate, (SELECT max(importat_la) FROM importuri) AS ultimul_import", None, "")

    @app.get("/api/judete", summary="Harta națională: MW aprobați (ATR) față de MWp detectați, pe județ")
    def judete():
        randuri = interogare(
            "SELECT ST_AsGeoJSON(coalesce(contur, ST_SetSRID(ST_MakePoint(lon, lat), 4326)), 5)::json AS geometrie,"
            " judet, nume, resedinta, lat, lon, nr_atr, mw_aprobat, mw_aprobat_fotovoltaic, mw_aprobat_stocare,"
            " nr_detectii, mwp_construit, mwp_in_constructie, nr_santiere, nr_legate_de_atr, procent_vizibil_pe_teren"
            " FROM v_judete ORDER BY mw_aprobat DESC, judet")
        return _feature_collection(randuri)

    @app.get("/api/parcuri", summary="Parcurile din setul de adevăr, cu stadiul curent")
    def parcuri(judet: str | None = None, rol: str | None = None):
        randuri = interogare(
            "SELECT ST_AsGeoJSON(coalesce(poligon, geom), 6)::json AS geometrie, parc_id, nume, judet, uat, lat, lon,"
            " mwp, mwac, detinator, cui, atr_numar, rol, stadiu_curent, stadiu_produs, data_verificare, suprafata_ha"
            " FROM v_parcuri WHERE (%(j)s::text IS NULL OR judet = %(j)s) AND (%(r)s::text IS NULL OR rol = %(r)s)"
            " ORDER BY parc_id", {"j": judet and judet.upper(), "r": rol})
        return _feature_collection(randuri)

    @app.get("/api/parcuri/{parc_id}", summary="Un parc: stadiile lunare (adevăr și pipeline) și detecțiile legate")
    def parc(parc_id: str):
        p = unul("SELECT ST_AsGeoJSON(coalesce(poligon, geom), 6)::json AS geometrie, * FROM v_parcuri WHERE parc_id = %s",
                 (parc_id,), f"Nu există parcul {parc_id}")
        p.pop("geom", None)
        p.pop("poligon", None)
        p["stadii_adevar"] = interogare(
            "SELECT to_char(luna, 'YYYY-MM') AS luna, stadiu, sursa_imagine, data_imagine, id_imagine, verificat_de, note"
            " FROM stadii_adevar WHERE parc_id = %s ORDER BY luna", (parc_id,))
        p["stadii_pipeline"] = interogare(
            "SELECT to_char(s.luna, 'YYYY-MM') AS luna, s.versiune_model, s.stadiu, s.incredere, s.mwp_estimat,"
            " s.mwp_min, s.mwp_max, o.data_imagine, o.sursa_imagine, o.id_imagine"
            " FROM stadii_pipeline s LEFT JOIN observatii o ON o.id = s.observatie_id"
            " WHERE s.parc_id = %s ORDER BY s.luna, s.versiune_model", (parc_id,))
        p["detectii"] = interogare(
            "SELECT detectie_id, sursa, stadiu_curent, stadiu_produs, mwp, mwp_min, mwp_max, data_defrisare,"
            " data_module, atr_id, atr_numar, atr_titular, atr_cui, atr_mw, duplicat_al"
            " FROM v_detectii WHERE parc_id = %s ORDER BY (sursa = 'pipeline') DESC, detectie_id", (parc_id,))
        ids = [d["detectie_id"] for d in p["detectii"]]
        p["jurnal"] = interogare(
            "SELECT detectie_id, data_imagine, stadiu, sursa_imagine, id_imagine, tile, cer_senin, note"
            " FROM jurnal_detectii WHERE detectie_id = ANY(%s) ORDER BY data_imagine, sursa_imagine", (ids,))
        # ATR-ul: cel confirmat pe o detecție a parcului, altfel cel trecut în setul de adevăr (număr + CUI)
        p["atr"] = next(({"id": d["atr_id"], "numar": d["atr_numar"], "titular": d["atr_titular"], "cui": d["atr_cui"],
                          "mw": d["atr_mw"], "sursa_legaturii": "confirmată"} for d in p["detectii"] if d["atr_id"]), None)
        if p["atr"] is None and p.get("atr_numar"):
            gasite = interogare(
                "SELECT id, numar, titular, cui, mw, etapa, data_pif FROM atr WHERE numar = %s"
                " ORDER BY (cui IS NOT DISTINCT FROM %s) DESC, (judet = %s) DESC LIMIT 1",
                (p["atr_numar"], p.get("cui"), p["judet"]))
            p["atr"] = (gasite[0] | {"sursa_legaturii": "setul de adevăr"}) if gasite else \
                {"numar": p["atr_numar"], "titular": p.get("detinator"), "cui": p.get("cui"), "mw": p.get("atr_mw"),
                 "sursa_legaturii": "setul de adevăr (nu e în lista Guvernului)"}
        gif = gif_timelapse(parc_id, *ids)
        p["timelapse_url"] = f"/api/timelapse/{gif.stem}.gif" if gif else None
        return p

    @app.get("/api/detectii", summary="Detecțiile (parcuri și șantiere găsite pe imagini), ca GeoJSON")
    def detectii(judet: str | None = None, stadiu: str | None = None, sursa: str | None = None,
                 cu_duplicate: bool = False):
        randuri = interogare(
            "SELECT ST_AsGeoJSON(poligon, 6)::json AS geometrie, detectie_id, sursa, judet, uat, tip, stadiu_curent,"
            " stadiu_produs, data_stadiu, data_defrisare, data_module, incredere, lat, lon, suprafata_ha, mwp, mwp_min,"
            " mwp_max, mwp_din_suprafata, parc_id, duplicat_al, atr_id, atr_numar, atr_titular, atr_cui, atr_mw"
            " FROM v_detectii WHERE (%(j)s::text IS NULL OR judet = %(j)s) AND (%(s)s::text IS NULL OR stadiu_curent = %(s)s)"
            " AND (%(src)s::text IS NULL OR sursa = %(src)s) AND (%(dup)s OR duplicat_al IS NULL)"
            " ORDER BY judet, detectie_id",
            {"j": judet and judet.upper(), "s": stadiu, "src": sursa, "dup": cu_duplicate})
        return _feature_collection(randuri)

    @app.get("/api/detectii/{detectie_id}", summary="O detecție: jurnalul de dovezi și ATR-urile candidate")
    def detectie(detectie_id: str):
        d = unul("SELECT ST_AsGeoJSON(poligon, 6)::json AS geometrie, * FROM v_detectii WHERE detectie_id = %s",
                 (detectie_id,), f"Nu există detecția {detectie_id}")
        d.pop("poligon", None)
        d["jurnal"] = interogare(
            "SELECT data_imagine, stadiu, sursa_imagine, id_imagine, tile, cer_senin, suprafata_ha, versiune_pipeline, note"
            " FROM jurnal_detectii WHERE detectie_id = %s ORDER BY data_imagine, sursa_imagine", (detectie_id,))
        d["legaturi_atr"] = interogare(
            "SELECT l.atr_id, l.stare, l.scor, l.motive, l.decis_de, l.decis_la, l.note, a.numar, a.titular, a.cui,"
            " a.mw, a.etapa, a.data_pif FROM legaturi_atr l JOIN atr a ON a.id = l.atr_id"
            " WHERE l.detectie_id = %s ORDER BY (l.stare = 'confirmata') DESC, l.scor DESC", (detectie_id,))
        gif = gif_timelapse(detectie_id, d.get("parc_id"))
        d["timelapse_url"] = f"/api/timelapse/{gif.stem}.gif" if gif else None
        return d

    @app.get("/api/timelapse/{nume}.gif", summary="GIF-ul time-lapse Sentinel-2 (din MWITNESS_TIMELAPSE_DIR)")
    def timelapse(nume: str):
        gif = gif_timelapse(nume)
        if not gif:
            raise HTTPException(404, f"Nu există time-lapse pentru {nume} (setați MWITNESS_TIMELAPSE_DIR)")
        return FileResponse(gif, media_type="image/gif")

    @app.get("/api/cauta", summary="Caută un proiect după nume, deținător, CUI sau județ")
    def cauta(q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=100)):
        text = q.strip()
        cui = text.upper().removeprefix("RO").strip()
        cui = cui if cui.isdigit() else None
        judet = None if cui else comun.cod_judet(text)
        params = {"q": text, "cui": cui, "j": judet, "limit": limit}
        parcuri = interogare(
            "SELECT 'parc' AS tip, parc_id AS id, nume AS titlu, judet, detinator, cui, stadiu_produs, lat, lon"
            " FROM v_parcuri WHERE nume ILIKE '%%' || %(q)s || '%%' OR detinator ILIKE '%%' || %(q)s || '%%'"
            " OR parc_id ILIKE %(q)s OR cui = %(cui)s OR judet = %(j)s OR uat ILIKE '%%' || %(q)s || '%%'"
            " ORDER BY (cui = %(cui)s) IS TRUE DESC, parc_id LIMIT %(limit)s", params)
        detectii = interogare(
            "SELECT 'detectie' AS tip, detectie_id AS id, coalesce(atr_titular, uat, detectie_id) AS titlu, judet,"
            " atr_titular AS detinator, atr_cui AS cui, stadiu_produs, lat, lon FROM v_detectii"
            " WHERE duplicat_al IS NULL AND (detectie_id ILIKE '%%' || %(q)s || '%%' OR atr_titular ILIKE '%%' || %(q)s || '%%'"
            " OR uat ILIKE '%%' || %(q)s || '%%' OR atr_cui = %(cui)s OR (judet = %(j)s AND sursa = 'pipeline'))"
            " ORDER BY (atr_cui = %(cui)s) IS TRUE DESC, detectie_id LIMIT %(limit)s", params)
        companii = interogare(
            "SELECT 'companie' AS tip, c.cui AS id, c.nume AS titlu, count(a.id) AS nr_atr, sum(a.mw) AS mw"
            " FROM companii c JOIN atr a ON a.cui = c.cui"
            " WHERE c.cui = %(cui)s OR c.nume ILIKE '%%' || %(q)s || '%%'"
            " GROUP BY c.cui, c.nume ORDER BY sum(a.mw) DESC LIMIT %(limit)s", params)
        return {"parcuri": parcuri, "detectii": detectii, "companii": companii}

    @app.get("/api/atr", summary="Caută ATR-uri după titular, CUI sau județ, cu ce s-a găsit pe teren")
    def atr(q: str | None = Query(None, description="text din numele titularului sau numărul ATR"),
            cui: str | None = None, judet: str | None = None,
            stare_teren: str | None = Query(None, description="fara_santier_legat, santier, panouri, gata, ..."),
            limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
        filtru = ("(%(q)s::text IS NULL OR titular ILIKE '%%' || %(q)s || '%%' OR numar ILIKE '%%' || %(q)s || '%%')"
                  " AND (%(cui)s::text IS NULL OR cui = %(cui)s) AND (%(j)s::text IS NULL OR judet = %(j)s)"
                  " AND (%(st)s::text IS NULL OR stare_teren = %(st)s)")
        params = {"q": q, "cui": cui and cui.upper().removeprefix("RO").strip(), "j": judet and judet.upper(),
                  "st": stare_teren, "limit": limit, "offset": offset}
        total = interogare(f"SELECT count(*) AS n, coalesce(sum(mw), 0) AS mw FROM v_atr WHERE {filtru}", params)[0]
        randuri = interogare(
            "SELECT id, numar, data_atr, titular, cui, judet, judet_nume, judete_secundare, mw, operator, etapa,"
            " data_pif, pif_text, stare_pif, an_pif, tehnologie, reparat,"
            " localitate, sursa, detectie_id, stare_teren, stadiu_produs, mwp_detectat, data_defrisare, data_module,"
            f" candidati, {SQL_DATA_CFD} FROM v_atr WHERE {filtru} ORDER BY mw DESC, id LIMIT %(limit)s OFFSET %(offset)s",
            params)
        for r in randuri:
            r["garantie_nota"] = nota_garantie(r)
        return {"total": total["n"], "mw_total": total["mw"], "rezultate": randuri}

    @app.get("/api/companii/{cui}", summary="O companie (după CUI) și toate ATR-urile ei")
    def companie(cui: str):
        cui = cui.upper().removeprefix("RO").strip()
        c = unul("SELECT * FROM companii WHERE cui = %s", (cui,), f"Nu există compania cu CUI {cui}")
        c["atr"] = interogare(
            "SELECT id, numar, data_atr, judet, mw, etapa, data_pif, tehnologie, detectie_id, stare_teren, stadiu_produs,"
            f" {SQL_DATA_CFD} FROM v_atr WHERE cui = %s ORDER BY mw DESC", (cui,))
        for a in c["atr"]:
            a["garantie_nota"] = nota_garantie(a)
        # datele publice ANAF ale firmei (migrarea 007); None = nu am găsit date ANAF
        anaf = interogare(f"{SQL_FIRME} WHERE f.cui = %s", (cui,))
        c["anaf"] = anaf[0] if anaf else None
        # garanția estimată la cererea autorizației de înființare: 30 EUR/kW, pentru ATR-urile peste 1 MW fără CfD;
        # garantie_nota spune când o parte (sau toate) sunt scutite
        peste_1 = [a for a in c["atr"] if a["mw"] > 1]
        c["garantie_ai_eur"] = sum(a["mw"] for a in peste_1 if not a["garantie_nota"]) * 30000
        c["garantie_nota"] = NOTA_GARANTIE_CFD if any(a["garantie_nota"] for a in peste_1) else None
        return c

    @app.get("/api/firme", summary="Firmele care dețin ATR-uri, cu datele publice ANAF (registrul TVA și ultimul bilanț)")
    def firme():
        randuri = interogare(f"{SQL_FIRME} ORDER BY f.cui")
        # sursa e aceeași pe toate rândurile (un singur import): o dăm o singură dată
        sursa = {r.pop("sursa") for r in randuri}
        return {"sursa": sursa.pop() if len(sursa) == 1 else None, "total": len(randuri), "firme": randuri}

    def radar_din_baza(judet: str | None, cui: str | None, semnal: str | None, mw_min: float,
                       limit: int | None, offset: int) -> dict:
        """Termenul, totalurile și rândurile radarului, citite într-o singură tranzacție, ca „azi” să fie același
        în toate interogările (azi_ro() se calculează din now(), adică ora de început a tranzacției)."""
        filtru = ("(%(j)s::text IS NULL OR judet = %(j)s) AND (%(cui)s::text IS NULL OR cui = %(cui)s)"
                  " AND mw >= %(mw_min)s::numeric")
        cu_semnal = f"{filtru} AND (%(s)s::text IS NULL OR semnal = %(s)s)"
        cui = (cui or "").strip()
        # doar un câmp gol înseamnă „fără filtru”; „RO” singur nu se potrivește cu nimic, ca la /api/atr
        params = {"j": (judet or "").strip().upper() or None,
                  "cui": cui.upper().removeprefix("RO").strip() if cui else None,
                  "s": semnal or None, "mw_min": mw_min, "limit": limit, "offset": offset,
                  "ordine": list(ORDINE_RADAR)}
        with conexiune() as conn:
            termene = {t["cheie"]: t for t in conn.execute(
                "SELECT cheie, data, confirmat, descriere, sursa, data - azi_ro() AS zile_ramase FROM termene_legale"
                " WHERE cheie IN (%s, %s)", (TERMEN, TERMEN_PRELUNGIT)).fetchall()}
            azi = conn.execute("SELECT azi_ro() AS azi").fetchone()["azi"]
            pe_semnal = {s: {"n": 0, "mw": 0} for s in SEMNALE}
            for r in conn.execute(f"SELECT semnal, count(*) AS n, sum(mw) AS mw FROM v_radar_termene WHERE {filtru}"
                                  " GROUP BY semnal", params).fetchall():
                pe_semnal[r["semnal"]] = {"n": r["n"], "mw": r["mw"]}
            total = conn.execute(f"SELECT count(*) AS n, coalesce(sum(mw), 0) AS mw FROM v_radar_termene"
                                 f" WHERE {cu_semnal}", params).fetchone()
            randuri = conn.execute(
                f"SELECT {', '.join(k for k in CAMPURI_RADAR if k != 'garantie_nota')} FROM v_radar_termene"
                f" WHERE {cu_semnal} ORDER BY array_position(%(ordine)s::text[], semnal), ({SQL_COMPLET}) DESC, mw DESC, id"
                " LIMIT %(limit)s OFFSET %(offset)s", params).fetchall()
        for r in randuri:
            r["garantie_nota"] = nota_garantie(r)
        return {"termen": termene.get(TERMEN), "termen_prelungit": termene.get(TERMEN_PRELUNGIT), "calculat_la": azi,
                "total": total["n"], "mw_total": total["mw"], "pe_semnal": pe_semnal, "rezultate": randuri}

    @app.get("/api/palnie", summary="Pâlnia de la aviz la racordare: cifrele ANRE (1 nov. 2026) și racordările din 2026")
    def palnie():
        # treptele vin toate din fișier; doar nota despre lista Guvernului se calculează din bază, cu ATR-urile
        # de la 1 MW, ca ANRE („mai mari sau egale cu 1 MW”)
        p = json.loads(PALNIE.read_text(encoding="utf-8"))
        n = unul("SELECT count(*) AS proiecte, coalesce(sum(mw), 0) AS mw FROM atr WHERE mw >= 1", None, "")
        p["lista_guvern"]["mw"], p["lista_guvern"]["proiecte"] = n["mw"], n["proiecte"]
        return p

    @app.get("/api/radar", summary="Radarul de termene ANRE: ATR-urile peste 1 MW, cu termenul, PIF-ul și ce e pe teren")
    def radar(judet: str | None = None, cui: str | None = None,
              semnal: Semnal | None = Query(None, description="un semnal: " + ", ".join(SEMNALE)),
              mw_min: float = Query(0, ge=0, description="doar ATR-urile cu cel puțin atâția MW (tot peste 1 MW)"),
              limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)):
        # pe_semnal ignoră filtrul de semnal, ca pagina să arate mereu toate totalurile
        return radar_din_baza(judet, cui, semnal, mw_min, limit, offset)

    @app.get("/api/radar.csv", summary="Radarul de termene ca CSV (Excel în română: „;”, virgulă zecimală, BOM)")
    def radar_csv(judet: str | None = None, cui: str | None = None, semnal: Semnal | None = None,
                  mw_min: float = Query(0, ge=0)):
        r = radar_din_baza(judet, cui, semnal, mw_min, None, 0)
        return Response(csv_radar(r["rezultate"], r["termen"]), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="radar_termene_{r["calculat_la"]}.csv"'})

    @app.get("/api/detectii/{detectie_id}/raport", response_class=PlainTextResponse,
             summary="Raportul de dovezi datat al unei detecții (Markdown)")
    def raport_detectie(detectie_id: str):
        d = detectie(detectie_id)
        return PlainTextResponse(raport.detectie(d, date.today()), media_type="text/markdown; charset=utf-8")

    @app.get("/api/parcuri/{parc_id}/raport", response_class=PlainTextResponse,
             summary="Raportul de dovezi datat al unui parc din setul de adevăr (Markdown)")
    def raport_parc(parc_id: str):
        p = parc(parc_id)
        return PlainTextResponse(raport.parc(p, date.today()), media_type="text/markdown; charset=utf-8")

    return app


app = creeaza_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", 8000)))
