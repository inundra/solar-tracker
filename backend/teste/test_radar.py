"""Teste pentru radarul de termene ANRE: regula după etapă, semnalele, datele PIF din alte surse (migrarea 006),
API-ul, CSV-ul și pachetul demo.

Rulare (ATENȚIE: baza de test e golită, folosiți una separată):
    TEST_DATABASE_URL=postgresql://mwitness:mwitness@localhost:5432/mwitness_test \\
        python -m pytest -q backend/teste/test_radar.py
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import psycopg  # noqa: E402

import api  # noqa: E402
import comun  # noqa: E402
import importa_pif_alte_surse  # noqa: E402
import migreaza  # noqa: E402

DSN = os.environ.get("TEST_DATABASE_URL")
LISTA_ATR = SRC.parent / "date_brute" / "atr_guvern_2026.csv"
ALTE_SURSE = SRC.parent / "date_brute" / "pif_alte_surse.csv"

# Fiecare valoare distinctă a coloanei `etapa` din lista Guvernului, cu regula așteptată (decizia din 9 dec. 2026).
ETAPE_REALE = {
    "": "necunoscut",
    "IAContract de racordare in derulare": "contract",
    "contract de racordare": "contract",
    "Contract de racordare": "contract",
    "Contract racordare semnat": "contract",
    "TI Contract racordare semnat": "contract",
    "Contract de racordare - PIF": "contract",
    "Probe": "contract",
    "Cerere pentru perioada de probe": "contract",
    "Pus in Functiune": "contract",
    "IATR emis - Asteapta cerere Contract Racordare": "doar_atr",
    "Aviz tehnic de racordare": "doar_atr",
    "Aviz Tehnic de Racordare": "doar_atr",
    "ATR Valabil": "doar_atr",
    "IATR Emis": "doar_atr",
    "în curs semnare Contract de racordare": "doar_atr",
}
# Aceleași reguli, scrise altfel: diacritice cu virgulă și cu sedilă, majuscule, spații în plus, valori necunoscute.
ETAPE_VARIANTE = {
    None: "necunoscut",
    "   ": "necunoscut",
    "Așteaptă  cerere contract": "doar_atr",
    "ÎN CURS SEMNARE CONTRACT": "doar_atr",
    "Pus în funcțiune": "contract",
    "Pus în funcţiune": "contract",
    "  contract   de racordare ": "contract",
    "Racordat?": "necunoscut",
    "altceva": "necunoscut",
}

ANTET_CSV = ("titular;cui;judet;mw;numar_atr;data_atr;operator;semnal;semnal_text;zile_depasire;pif_text;stare_pif;"
             "data_pif;regula;regula_text;etapa;termen_estimat;termen_confirmat;pe_teren;stare_teren;sursa_teren;id;"
             "data_cfd;mw_cfd;alte_surse;conflict_surse;garantie_ai_eur;garantie_nota")
# un titular cu „;”, ghilimele și rând nou: CSV-ul trebuie să-l pună între ghilimele
TITULAR_GHILIMELE = 'Firma "Soare; Vânt"\nSRL'


class TestFaraBaza(unittest.TestCase):
    def test_lista_reala_nu_are_alte_etape(self):
        # dacă lista nouă aduce o etapă nemaivăzută, cineva trebuie să decidă regula ei (și s-o pună mai sus)
        etape = {(r.get("etapa") or "") for r in comun.citeste_csv(LISTA_ATR)}
        self.assertEqual(etape - set(ETAPE_REALE), set())

    def test_numere_cu_virgula(self):
        from decimal import Decimal
        for x, asteptat in [(Decimal("770.980"), "770,98"), (Decimal("1000.000"), "1000"), (Decimal("12.500"), "12,5"),
                            (1043.7, "1043,7"), (1000, "1000"), (None, "")]:
            self.assertEqual(api.numar_ro(x), asteptat, x)

    def test_antetul_csv(self):
        self.assertEqual(";".join(api.CAMPURI_CSV), ANTET_CSV)
        self.assertTrue(api.csv_radar([], None).startswith("﻿" + ANTET_CSV + "\r\n"))
        # fiecare semnal din API are o etichetă, la fel fiecare tip de sursă
        self.assertEqual(set(api.ETICHETE_RADAR["semnal"]), set(api.SEMNALE))
        # ordinea rândurilor are fiecare semnal o singură dată
        self.assertEqual(sorted(api.ORDINE_RADAR), sorted(api.SEMNALE))
        self.assertEqual(set(api.ETICHETE_RADAR["tip_sursa"]), importa_pif_alte_surse.TIPURI)
        # coloanele vechi rămân pe aceleași poziții; cele din alte surse (006) vin după cele din 004, iar cele ale
        # firmei (007) după ele (test_anaf.py verifică ordinea completă)
        self.assertEqual(api.CAMPURI_RADAR[19:23], ("data_cfd", "mw_cfd", "alte_surse", "conflict_surse"))

    def test_fisierul_real_de_alte_surse_e_valid(self):
        # fișierul din repo trece validarea, fără avertismente (lunile și trimestrele sunt la sfârșitul perioadei)
        rez = importa_pif_alte_surse.Rezultat(str(ALTE_SURSE), "")
        valori = importa_pif_alte_surse.citeste(ALTE_SURSE, rez)
        self.assertEqual((rez.erori, rez.avertismente, len(valori)), ([], [], 22))

    def test_sfarsit_de_perioada(self):
        f = importa_pif_alte_surse.sfarsit_de_perioada
        self.assertTrue(f(date(2027, 12, 31), "trimestru"))
        self.assertTrue(f(date(2028, 2, 29), "luna"))
        self.assertFalse(f(date(2027, 11, 30), "trimestru"))   # sfârșit de lună, dar nu de trimestru
        self.assertFalse(f(date(2028, 1, 15), "luna"))
        self.assertTrue(f(date(2028, 1, 15), "zi"))


def adauga_atr(conn, numar: str, mw: float, *, titular: str | None = None, cui: str | None = None,
               judet: str = "DJ", etapa: str | None = None, stare_pif: str | None = None,
               data_pif: date | None = None, an_pif: int | None = None) -> int:
    pif_text = None
    if stare_pif == "estimat":
        pif_text = f"PIF estimat la {data_pif:%d.%m.%Y}" if data_pif else f"Pif estimat {an_pif}"
    elif stare_pif:
        pif_text = {"realizat": "Finalizat cu PIF", "anulat": "Anulat", "retehnologizat": "retehnologizat"}[stare_pif]
    return conn.execute(
        "INSERT INTO atr (numar, titular, cui, judet, mw, operator, etapa, stare_pif, data_pif, an_pif, pif_text, sursa)"
        " VALUES (%s, %s, %s, %s, %s, 'Operator Test', %s, %s, %s, %s, %s, 'test') RETURNING id",
        (numar, titular or f"Test {numar} SRL", cui, judet, mw, etapa, stare_pif, data_pif,
         an_pif or (data_pif.year if data_pif else None), pif_text)).fetchone()[0]


def leaga_detectie(conn, detectie_id: str, atr_id: int, stadiu: str) -> None:
    conn.execute("INSERT INTO detectii (detectie_id, sursa, judet, poligon, stadiu_curent) VALUES"
                 " (%s, 'manual', 'DJ', ST_Multi(ST_MakeEnvelope(23.70, 44.30, 23.71, 44.31, 4326)), %s)",
                 (detectie_id, stadiu))
    conn.execute("INSERT INTO legaturi_atr (detectie_id, atr_id, scor, stare, decis_de)"
                 " VALUES (%s, %s, 0.9, 'confirmata', 'tester')", (detectie_id, atr_id))


def adauga_parc(conn, parc_id: str, stadiu: str, atr_numar: str, cui: str | None = None) -> None:
    conn.execute(
        "INSERT INTO parcuri (parc_id, nume, judet, geom, rol, stadiu_curent, data_verificare, sursa, verificat_de,"
        " atr_numar, cui) VALUES (%s, %s, 'DJ', ST_SetSRID(ST_MakePoint(23.8, 44.3), 4326), 'check', %s,"
        " '2026-11-01', 'test', 'tester', %s, %s)", (parc_id, f"Parc test {parc_id}", stadiu, atr_numar, cui))


def incarca_fixturi(conn) -> date:
    """ATR-uri care ating fiecare semnal. Datele sunt relative la azi_ro(), ca testele să nu expire.
    Întoarce ziua de azi folosită de vedere."""
    azi = conn.execute("SELECT azi_ro()").fetchone()[0]
    with conn.transaction():
        conn.execute("INSERT INTO companii (cui, nume) VALUES ('12345678', 'Ișalnița Soare SRL'),"
                     " ('22222222', 'Parc Șantier SRL'), ('33333333', 'Alt Titular SRL')")
        a = lambda numar, mw, **k: adauga_atr(conn, numar, mw, **k)  # noqa: E731
        trecut = lambda zile: azi - timedelta(days=zile)  # noqa: E731

        leaga_detectie(conn, "D-ANULAT", a("ANULAT", 15, stare_pif="anulat"), "gata")      # anulat bate „gata”
        a("REALIZAT", 20, stare_pif="realizat", data_pif=date(2013, 6, 5))
        leaga_detectie(conn, "D-GATA", a("GATA-DEPASIT", 25, stare_pif="estimat", data_pif=trecut(100)), "gata")
        leaga_detectie(conn, "D-GATA-2", a("GATA-FARA-PIF", 30), "gata")                    # construit bate fara_pif
        a("NEVERIFICAT", 12.5, titular="Ișalnița Soare SRL", cui="12345678", stare_pif="estimat", data_pif=trecut(40))
        leaga_detectie(conn, "D-NESIGUR", a("NESIGUR", 35, stare_pif="estimat", data_pif=trecut(10)), "nesigur")
        santier = a("SANTIER", 40, judet="GJ", stare_pif="estimat", data_pif=trecut(20))
        leaga_detectie(conn, "D-SANTIER", santier, "santier")
        leaga_detectie(conn, "D-PANOURI", a("PANOURI", 45, stare_pif="estimat", data_pif=trecut(5)), "panouri")
        leaga_detectie(conn, "D-GOL", a("TEREN-GOL", 50, stare_pif="estimat", data_pif=trecut(3)), "teren_gol")
        a("AN-TRECUT", 55, stare_pif="estimat", an_pif=azi.year - 2)                         # → 31 dec. acum 2 ani
        a("AN-VIITOR", 60, stare_pif="estimat", an_pif=azi.year + 2)
        a("AZI", 65, stare_pif="estimat", data_pif=azi)                                      # azi nu e depășit
        a("VIITOR", 70, cui="12345678", judet="GJ", stare_pif="estimat", data_pif=azi + timedelta(days=100))
        a("FARA-PIF", 75, judet="GJ", etapa="Contract de racordare")
        a("RETEHNOLOGIZAT", 80, stare_pif="retehnologizat")
        # un an sau o dată lângă „retehnologizat” nu face din ATR unul „în termen” (nici în trecut, nici în viitor)
        a("RETEHNOLOGIZAT-AN", 76, stare_pif="retehnologizat", an_pif=azi.year - 5)
        a("RETEHNOLOGIZAT-DATA", 77, stare_pif="retehnologizat", data_pif=azi + timedelta(days=200))
        a("UN-MW", 1.000, stare_pif="estimat", data_pif=trecut(40))                          # nu intră: doar > 1 MW
        doua = a("DOUA-DETECTII", 85, cui="12345678")
        leaga_detectie(conn, "D-DOUA-1", doua, "santier")
        leaga_detectie(conn, "D-DOUA-2", doua, "gata")                                       # cea mai avansată
        # setul de adevăr: parcul numește ATR-ul prin număr; la numere egale câștigă același CUI
        a("P-SANTIER", 90, cui="22222222", stare_pif="estimat", data_pif=trecut(30))
        a("P-SANTIER", 3, titular="Alt Titular SRL", cui="33333333", stare_pif="estimat", data_pif=trecut(30))
        adauga_parc(conn, "DJ-901", "santier", "P-SANTIER", cui="22222222")
        a("P-GATA", 95)
        adauga_parc(conn, "DJ-902", "gata", "P-GATA")
        adauga_parc(conn, "DJ-903", "teren_gol", "SANTIER")       # detecția confirmată bate setul de adevăr
        a("AVIZ", 100, etapa="Aviz tehnic de racordare")
        a("PESTE-UN-MW", 1.001, titular=TITULAR_GHILIMELE)                                 # CSV: „;”, ghilimele, rând nou
        # ATR-uri cu date din alte surse (migrarea 006); liniile lor sunt în linii_alte_surse(). Toate sub 80 MW,
        # în DJ (doar unul în OT) și cu CUI-uri noi, ca filtrele testate mai jos să dea aceleași rezultate.
        conn.execute("INSERT INTO companii (cui, nume) VALUES ('44444444', 'CfD Test SRL'), ('55555555', 'Anunț Test SRL')")
        a("CFD-DAR-DEPASIT", 21.5, cui="44444444", stare_pif="estimat", data_pif=trecut(50))
        a("CFD-TRECUT", 22.5, cui="44444444", stare_pif="estimat", data_pif=trecut(50))
        a("FIRMA-DAR-DEPASIT", 23.5, cui="44444444", stare_pif="estimat", data_pif=trecut(50))
        a("CFD-VIITOR", 24.5, titular="CfD Viitor SRL", cui="55555555")
        a("FIRMA-VIITOR", 26.5, titular="Firmă Viitor SRL")                               # fără CUI
        a("FIRMA-TRECUT", 27.5, cui="55555555")
        a("TRECUT-SUB-TENSIUNE", 28.5, cui="55555555")
        a("DOAR-TENSIUNE", 29.5, cui="55555555")
        a("TRECUT-SI-AZI", 31.5, cui="55555555")
        a("GATA-CFD", 33.5, stare_pif="realizat", data_pif=date(2020, 5, 1))
        a("ANULAT-CFD", 34.5, stare_pif="anulat")
        a("VIITOR-CFD-TRECUT", 36.5, cui="55555555", stare_pif="estimat", data_pif=azi + timedelta(days=100))
        a("DUBLU", 37.5, titular="Dublu SRL")
        a("DUBLU", 38.5, titular="Dublu SRL", judet="OT")         # același număr și titular în alt județ: ambiguu
    return azi


def sfarsit_de_trimestru(d: date) -> date:
    luna = (d.month - 1) // 3 * 3 + 3
    return (date(d.year + (luna == 12), luna % 12 + 1, 1)) - timedelta(days=1)


def linii_alte_surse(azi: date) -> list[dict]:
    """Liniile CSV-ului de alte surse pentru fixturi; datele sunt relative la azi."""
    z = lambda zile: (azi + timedelta(days=zile)).isoformat()  # noqa: E731

    def linie(numar, tip, data, mw="", *, cui="", titular=None, mw_atr="", precizie="zi", nota=""):
        return {"numar_atr": numar, "cui": cui, "titular": titular or f"Test {numar} SRL", "judet": "Dolj",
                "mw_atr": mw_atr, "tip_sursa": tip, "data": data, "precizie": precizie, "mw_acoperit": mw,
                "sursa_url": f"https://exemplu.ro/{numar.lower()}", "sursa_publicata_la": "2025-08-19",
                "potrivire": "nume", "cui_confirmat": "nu", "nota": nota}

    return [
        # legate după număr + CUI („RO” și spațiile din CUI nu contează)
        linie("CFD-DAR-DEPASIT", "cfd_data_tinta", z(600), "30", cui="RO 44444444", mw_atr="21.5"),
        linie("CFD-TRECUT", "cfd_data_tinta", z(-10), "10", cui="44444444"),
        linie("FIRMA-DAR-DEPASIT", "declaratie_companie", z(100), cui="44444444"),
        linie("CFD-VIITOR", "cfd_data_tinta", z(300), "12.25", cui="55555555", mw_atr="24.500",
              nota='rundă de test; cu „ghilimele" și ;'),
        linie("FIRMA-TRECUT", "declaratie_companie", z(-30), cui="55555555", mw_atr="99"),   # MW diferit: avertisment
        linie("TRECUT-SUB-TENSIUNE", "declaratie_companie", z(-30), cui="55555555"),
        linie("TRECUT-SUB-TENSIUNE", "pus_sub_tensiune", z(-60), "10", cui="55555555"),
        linie("DOAR-TENSIUNE", "pus_sub_tensiune", z(-5), "29.5", cui="55555555"),
        linie("TRECUT-SI-AZI", "cfd_data_tinta", z(-5), "15", cui="55555555"),
        linie("TRECUT-SI-AZI", "declaratie_companie", z(0), cui="55555555"),                 # azi nu e trecut
        linie("VIITOR-CFD-TRECUT", "cfd_data_tinta", z(-20), "20", cui="55555555"),
        # legate după număr + titular (fără CUI), scris altfel decât în listă
        linie("FIRMA-VIITOR", "declaratie_companie", sfarsit_de_trimestru(azi + timedelta(days=200)).isoformat(),
              titular="FIRMA  VIITOR srl", precizie="trimestru"),
        linie("GATA-CFD", "cfd_data_tinta", z(400), "33.5"),
        linie("ANULAT-CFD", "cfd_data_tinta", z(400), "34.5"),
        # nelegate: rămân cu atr_id NULL. Dacă s-ar lega greșit, ar schimba semnalul sau conflictul unui ATR.
        linie("NU-EXISTA", "cfd_data_tinta", z(300), "5", cui="44444444"),
        linie("CFD-VIITOR", "declaratie_companie", z(-100), cui="99999999", titular="CfD Viitor SRL"),  # alt CUI
        linie("DUBLU", "cfd_data_tinta", z(300), "5", titular="Dublu SRL"),
    ]


def scrie_csv_alte_surse(cale: Path, linii: list[dict]) -> Path:
    with cale.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=importa_pif_alte_surse.COLOANE)
        w.writeheader()
        w.writerows(linii)
    return cale



# numărul ATR → semnalul așteptat (titlul „P-SANTIER” apare de două ori: 90 MW e al parcului, 3 MW nu)
SEMNAL_ASTEPTAT = {
    "ANULAT": "anulat", "REALIZAT": "construit", "GATA-DEPASIT": "construit", "GATA-FARA-PIF": "construit",
    "NEVERIFICAT": "pif_depasit_neverificat", "NESIGUR": "pif_depasit_neverificat",
    "SANTIER": "pif_depasit_santier", "PANOURI": "pif_depasit_santier", "TEREN-GOL": "pif_depasit_teren_gol",
    "AN-TRECUT": "pif_depasit_neverificat", "AN-VIITOR": "in_termen", "AZI": "in_termen", "VIITOR": "in_termen",
    "FARA-PIF": "fara_pif", "RETEHNOLOGIZAT": "fara_pif", "RETEHNOLOGIZAT-AN": "fara_pif",
    "RETEHNOLOGIZAT-DATA": "fara_pif", "DOUA-DETECTII": "construit", "P-GATA": "construit",
    "AVIZ": "fara_pif", "PESTE-UN-MW": "fara_pif",
    # cu date din alte surse
    "CFD-DAR-DEPASIT": "pif_depasit_dar_cfd",           # PIF din listă trecut, CfD în viitor
    "CFD-TRECUT": "pif_depasit_neverificat",            # și CfD-ul a trecut: rămâne depășit
    "FIRMA-DAR-DEPASIT": "pif_depasit_neverificat",     # doar un CfD schimbă semnalul, nu anunțul firmei
    "CFD-VIITOR": "termen_alta_sursa", "FIRMA-VIITOR": "termen_alta_sursa",
    "TRECUT-SI-AZI": "termen_alta_sursa",               # un termen e azi: nu e trecut
    "FIRMA-TRECUT": "alta_sursa_depasita",
    "TRECUT-SUB-TENSIUNE": "fara_pif",                  # termen trecut, dar ceva e pus sub tensiune
    "DOAR-TENSIUNE": "fara_pif",                        # punerea sub tensiune nu face ATR-ul „construit”
    "GATA-CFD": "construit", "ANULAT-CFD": "anulat",    # anulat și construit bat orice CfD
    "VIITOR-CFD-TRECUT": "in_termen",
}
PE_SEMNAL = {"anulat": 2, "construit": 6, "pif_depasit_dar_cfd": 1, "pif_depasit_neverificat": 6,
             "pif_depasit_santier": 3, "pif_depasit_teren_gol": 1, "in_termen": 4, "termen_alta_sursa": 3,
             "alta_sursa_depasita": 1, "fara_pif": 10}
TOTAL = sum(PE_SEMNAL.values())   # 37 de ATR-uri peste 1 MW
# sursele de termen nu sunt de acord dacă termenul a trecut (una înainte de azi, alta azi sau după)
CU_CONFLICT = {"CFD-DAR-DEPASIT", "FIRMA-DAR-DEPASIT", "TRECUT-SI-AZI", "VIITOR-CFD-TRECUT"}
# coloanele din `atr` pe care importul de alte surse nu are voie să le atingă
COLOANE_LISTA = "id, numar, titular, cui, mw, data_pif, pif_text, stare_pif, an_pif, actualizat_la"


@unittest.skipUnless(DSN, "setați TEST_DATABASE_URL ca să rulați testele cu baza de date")
class TestRadar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        cls.conn = psycopg.connect(DSN, autocommit=True)
        cls.conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
        cls.conn.autocommit = False
        migreaza.aplica(cls.conn)
        cls.azi = incarca_fixturi(cls.conn)
        cls.conn.commit()
        # PIF-ul din listă înainte de importul din alte surse, ca să verificăm că importul nu-l schimbă
        cls.lista_inainte = cls.conn.execute(f"SELECT {COLOANE_LISTA} FROM atr ORDER BY id").fetchall()
        cls.dosar = Path(tempfile.mkdtemp())
        cls.csv_alte = scrie_csv_alte_surse(cls.dosar / "alte_surse.csv", linii_alte_surse(cls.azi))
        cls.import_alte = importa_pif_alte_surse.importa(cls.conn, cls.csv_alte)
        cls.conn.commit()
        cls.client = TestClient(api.creeaza_app(DSN))

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        shutil.rmtree(cls.dosar, ignore_errors=True)

    def setUp(self):
        # datele fixturilor sunt relative la ziua în care s-au încărcat; peste miezul nopții semnalele se schimbă
        if self.conn.execute("SELECT azi_ro()").fetchone()[0] != self.azi:
            self.skipTest("a trecut miezul nopții (ora României) în timpul testelor; rulați-le din nou")
        self.conn.rollback()   # fiecare test pornește fără tranzacție deschisă

    def get(self, url: str):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, r.text)
        return r

    def vedere(self) -> dict:
        randuri = self.conn.execute(
            "SELECT numar, mw::float8, semnal, zile_depasire, data_pif_calcul, azi, stare_teren, sursa_teren, parc_id,"
            " detectie_id FROM v_radar_termene").fetchall()
        return {(r[0], r[1]): r[2:] for r in randuri}

    # --- regula după etapă ---

    def test_regula_pentru_fiecare_etapa(self):
        for etapa, regula in (ETAPE_REALE | ETAPE_VARIANTE).items():
            self.assertEqual(self.conn.execute("SELECT regula_etapa(%s)", (etapa,)).fetchone()[0], regula, etapa)

    # --- semnalele ---

    def test_semnalul_fiecarui_atr(self):
        v = self.vedere()
        semnale = {numar: r[0] for (numar, mw), r in v.items() if numar not in ("P-SANTIER", "DUBLU")}
        self.assertEqual(semnale, SEMNAL_ASTEPTAT)
        self.assertEqual(v[("P-SANTIER", 90.0)][0], "pif_depasit_santier")
        self.assertEqual(v[("P-SANTIER", 3.0)][0], "pif_depasit_neverificat")
        self.assertEqual((v[("DUBLU", 37.5)][0], v[("DUBLU", 38.5)][0]), ("fara_pif", "fara_pif"))

    def test_doar_peste_un_mw_si_un_rand_pe_atr(self):
        n, distincte, sub = self.conn.execute(
            "SELECT count(*), count(DISTINCT id), count(*) FILTER (WHERE mw <= 1) FROM v_radar_termene").fetchone()
        self.assertEqual((n, distincte, sub), (TOTAL, TOTAL, 0))
        self.assertNotIn("UN-MW", {numar for numar, _ in self.vedere()})
        # ATR-ul cu două detecții confirmate apare o dată, cu cea mai avansată
        self.assertEqual(self.vedere()[("DOUA-DETECTII", 85.0)][4:], ("gata", "detectie", None, "D-DOUA-2"))

    def test_zilele_de_depasire(self):
        v = self.vedere()
        self.assertEqual(v[("NEVERIFICAT", 12.5)][1], 40)
        self.assertEqual(v[("AN-TRECUT", 55.0)][1], (self.azi - date(self.azi.year - 2, 12, 31)).days)
        self.assertIsNone(v[("AZI", 65.0)][1])
        self.assertIsNone(v[("FARA-PIF", 75.0)][1])

    def test_invarianti(self):
        for (numar, _), (semnal, zile, pif, azi, *_rest) in self.vedere().items():
            if semnal == "in_termen":           # eticheta „În termen” rămâne adevărată
                self.assertGreaterEqual(pif, azi, numar)
            if semnal.startswith("pif_depasit"):
                self.assertGreater(zile, 0, numar)
        for numar, stare_pif, pif, azi, semnal, data_cfd in self.conn.execute(
                "SELECT numar, stare_pif, data_pif_calcul, azi, semnal, data_cfd FROM v_radar_termene").fetchall():
            if semnal == "pif_depasit_dar_cfd":   # PIF-ul din listă a trecut, CfD-ul nu
                self.assertLess(pif, azi, numar)
                self.assertGreaterEqual(data_cfd, azi, numar)
            if semnal in ("termen_alta_sursa", "alta_sursa_depasita"):   # lista nu are PIF
                self.assertFalse(stare_pif == "estimat" and pif is not None, numar)

    # --- datele din alte surse (migrarea 006) ---

    def alte(self) -> dict:
        randuri = self.conn.execute(
            "SELECT numar, data_cfd, mw_cfd::float8, alte_surse, conflict_surse FROM v_radar_termene"
            " WHERE numar NOT IN ('P-SANTIER', 'DUBLU')").fetchall()
        return {r[0]: r[1:] for r in randuri}

    def test_import_alte_surse(self):
        rez = self.import_alte
        self.assertEqual(rez.erori, [])
        self.assertEqual((rez.linii, rez.dupa_cui, rez.dupa_titular, len(rez.nelegate)), (17, 11, 3, 3))
        self.assertEqual(len(rez.avertismente), 1)
        self.assertIn("FIRMA-TRECUT", rez.avertismente[0])          # MW din sursă diferit de cel din listă
        self.assertEqual(self.conn.execute("SELECT count(*) FROM pif_alte_surse").fetchone()[0], 17)

    def test_legare_dupa_numar_si_cui(self):
        legate = self.conn.execute(
            "SELECT p.numar_atr, a.numar, a.cui FROM pif_alte_surse p JOIN atr a ON a.id = p.atr_id"
            " WHERE p.cui IS NOT NULL").fetchall()
        self.assertEqual(len(legate), 11)
        self.assertTrue(all(numar_sursa == numar for numar_sursa, numar, _ in legate))
        # CUI-ul „RO 44444444” din sursă e citit ca 44444444
        self.assertIn(("CFD-DAR-DEPASIT", "CFD-DAR-DEPASIT", "44444444"), legate)

    def test_legare_dupa_numar_si_titular(self):
        # „FIRMA  VIITOR srl” (fără CUI) e „Firmă Viitor SRL” din listă: litere mari, diacritice și spații nu contează
        r = self.conn.execute(
            "SELECT a.numar, a.titular FROM pif_alte_surse p JOIN atr a ON a.id = p.atr_id"
            " WHERE p.titular = 'FIRMA  VIITOR srl'").fetchone()
        self.assertEqual(r, ("FIRMA-VIITOR", "Firmă Viitor SRL"))
        legate = {r[0] for r in self.conn.execute(
            "SELECT a.numar FROM pif_alte_surse p JOIN atr a ON a.id = p.atr_id WHERE p.cui IS NULL").fetchall()}
        self.assertEqual(legate, {"FIRMA-VIITOR", "GATA-CFD", "ANULAT-CFD"})

    def test_nelegate_raman_cu_atr_id_null(self):
        nelegate = self.conn.execute(
            "SELECT numar_atr, cui FROM pif_alte_surse WHERE atr_id IS NULL ORDER BY numar_atr").fetchall()
        self.assertEqual(nelegate, [("CFD-VIITOR", "99999999"), ("DUBLU", None), ("NU-EXISTA", "44444444")])
        motive = {v["numar_atr"]: motiv for _, v, motiv in self.import_alte.nelegate}
        self.assertEqual(motive, {"NU-EXISTA": "numărul ATR nu e în listă",
                                  "CFD-VIITOR": "numărul ATR e în listă, dar cu alt CUI",   # nu cade pe titular
                                  "DUBLU": "2 ATR-uri cu același număr și același titular"})
        # nelegatele nu ajung în radar: DUBLU n-are date, CFD-VIITOR n-are conflictul pe care l-ar aduce
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM v_radar_termene WHERE numar = 'DUBLU' AND alte_surse <> '[]'").fetchone()[0], 0)
        self.assertFalse(self.alte()["CFD-VIITOR"][3])

    def test_pif_din_lista_neschimbat(self):
        self.assertEqual(self.conn.execute(f"SELECT {COLOANE_LISTA} FROM atr ORDER BY id").fetchall(),
                         self.lista_inainte)
        # și la o a doua rulare: importul înlocuiește tabelul, fără duplicate
        rez = importa_pif_alte_surse.importa(self.conn, self.csv_alte)
        self.conn.commit()
        self.assertEqual((rez.erori, rez.linii, rez.sterse), ([], 17, 17))
        self.assertEqual(self.conn.execute("SELECT count(*) FROM pif_alte_surse").fetchone()[0], 17)
        self.assertEqual(self.conn.execute(f"SELECT {COLOANE_LISTA} FROM atr ORDER BY id").fetchall(),
                         self.lista_inainte)

    def test_import_cu_erori_nu_scrie_nimic(self):
        linii = linii_alte_surse(self.azi)[:2]
        linii[0] = {**linii[0], "tip_sursa": "zvon"}
        linii[1] = {**linii[1], "sursa_url": "javascript:alert(1)"}
        rez = importa_pif_alte_surse.importa(self.conn, scrie_csv_alte_surse(self.dosar / "gresit.csv", linii))
        self.conn.commit()
        self.assertEqual(len(rez.erori), 2, rez.erori)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM pif_alte_surse").fetchone()[0], 17)

    def test_coloanele_din_alte_surse(self):
        x = self.alte()
        z = lambda zile: self.azi + timedelta(days=zile)  # noqa: E731
        data_cfd, mw_cfd, surse, conflict = x["CFD-DAR-DEPASIT"]
        self.assertEqual((data_cfd, mw_cfd, conflict), (z(600), 30.0, True))
        self.assertEqual(surse, [{"tip": "cfd_data_tinta", "data": z(600).isoformat(), "precizie": "zi", "mw": 30,
                                  "url": "https://exemplu.ro/cfd-dar-depasit", "nota": None}])
        # anunțul firmei nu e un CfD: data_cfd și mw_cfd rămân goale
        self.assertEqual(x["FIRMA-VIITOR"][:2], (None, None))
        self.assertEqual(x["FIRMA-VIITOR"][2][0]["precizie"], "trimestru")
        # mai multe surse: în ordinea datei
        self.assertEqual([s["tip"] for s in x["TRECUT-SUB-TENSIUNE"][2]], ["pus_sub_tensiune", "declaratie_companie"])
        # fără date din alte surse: listă goală, fără conflict
        self.assertEqual(x["VIITOR"][1:], (None, [], False))
        self.assertEqual({numar for numar, r in x.items() if r[3]}, CU_CONFLICT)

    def test_ce_s_a_vazut_pe_teren(self):
        v = self.vedere()
        self.assertEqual(v[("NEVERIFICAT", 12.5)][4:6], ("fara_santier_legat", None))
        self.assertEqual(v[("P-SANTIER", 90.0)][4:7], ("santier", "setul_de_adevar", "DJ-901"))
        self.assertEqual(v[("P-GATA", 95.0)][4:7], ("gata", "setul_de_adevar", "DJ-902"))
        self.assertEqual(v[("SANTIER", 40.0)][4:7], ("santier", "detectie", None))

    # --- API ---

    def test_api_totaluri_si_termen(self):
        r = self.get("/api/radar?limit=500").json()
        self.assertEqual(r["total"], TOTAL)
        self.assertEqual({k: v["n"] for k, v in r["pe_semnal"].items()}, PE_SEMNAL)
        self.assertAlmostEqual(r["mw_total"], sum(x["mw"] for x in r["rezultate"]))
        # rândurile: întâi după semnal (ORDINE_RADAR), apoi câte date are firma (aici doar CUI-ul: fixturile n-au
        # date ANAF; test_anaf.py verifică restul), apoi MW descrescător, apoi id
        complet = lambda x: sum(x[k] not in (None, "") for k in api.CAMPURI_COMPLET)  # noqa: E731
        cheie = [(api.ORDINE_RADAR.index(x["semnal"]), -complet(x), -x["mw"], x["id"]) for x in r["rezultate"]]
        self.assertEqual(cheie, sorted(cheie))
        self.assertEqual(r["rezultate"][0]["numar"], "CFD-DAR-DEPASIT")
        # la PIF depășit și neverificat: cele cu CUI întâi, oricâți MW ar avea (AN-TRECUT și NESIGUR, fără CUI, la final)
        self.assertEqual([x["numar"] for x in r["rezultate"] if x["semnal"] == "pif_depasit_neverificat"],
                         ["FIRMA-DAR-DEPASIT", "CFD-TRECUT", "NEVERIFICAT", "P-SANTIER", "AN-TRECUT", "NESIGUR"])
        self.assertEqual(r["calculat_la"], self.azi.isoformat())
        t, p = r["termen"], r["termen_prelungit"]
        self.assertEqual((t["data"], t["confirmat"], p["data"], p["confirmat"]), ("2027-05-25", False, "2028-05-25", False))
        self.assertEqual(t["zile_ramase"], (date(2027, 5, 25) - self.azi).days)
        self.assertIn("autorizația de înființare", t["descriere"])
        x = next(x for x in r["rezultate"] if x["numar"] == "NEVERIFICAT")
        self.assertEqual((x["pif_text"], x["regula"], x["stare_teren"]),
                         (f"PIF estimat la {self.azi - timedelta(days=40):%d.%m.%Y}", "necunoscut", "fara_santier_legat"))
        self.assertEqual(set(x), set(api.CAMPURI_RADAR))
        x = next(x for x in r["rezultate"] if x["numar"] == "CFD-VIITOR")
        self.assertEqual((x["semnal"], x["data_cfd"], x["mw_cfd"], x["conflict_surse"]),
                         ("termen_alta_sursa", (self.azi + timedelta(days=300)).isoformat(), 12.25, False))
        self.assertEqual(x["alte_surse"], [{"tip": "cfd_data_tinta", "data": x["data_cfd"], "precizie": "zi",
                                            "mw": 12.25, "url": "https://exemplu.ro/cfd-viitor",
                                            "nota": 'rundă de test; cu „ghilimele" și ;'}])
        r = self.get("/api/radar?semnal=pif_depasit_dar_cfd").json()
        self.assertEqual([x["numar"] for x in r["rezultate"]], ["CFD-DAR-DEPASIT"])

    def test_api_filtre(self):
        toate = self.get("/api/radar?limit=500").json()
        r = self.get("/api/radar?semnal=pif_depasit_santier").json()
        self.assertEqual(r["total"], 3)
        self.assertEqual({x["semnal"] for x in r["rezultate"]}, {"pif_depasit_santier"})
        self.assertEqual(r["pe_semnal"], toate["pe_semnal"])        # totalurile pe semnal ignoră filtrul de semnal
        self.assertEqual({x["numar"] for x in self.get("/api/radar?judet=gj").json()["rezultate"]},
                         {"SANTIER", "VIITOR", "FARA-PIF"})
        r = self.get("/api/radar?cui=RO 12345678").json()
        self.assertEqual({x["numar"] for x in r["rezultate"]}, {"NEVERIFICAT", "VIITOR", "DOUA-DETECTII"})
        self.assertEqual(sum(v["n"] for v in r["pe_semnal"].values()), 3)
        self.assertEqual(self.get("/api/radar?mw_min=80").json()["total"], 5)
        self.assertEqual(self.get("/api/radar?judet=GJ&semnal=in_termen&mw_min=50").json()["total"], 1)
        pagina = self.get("/api/radar?limit=2&offset=1").json()["rezultate"]
        self.assertEqual([x["id"] for x in pagina], [x["id"] for x in toate["rezultate"][1:3]])
        # câmpurile goale înseamnă „fără filtru” (formularul paginii trimite semnal="" pentru „Toate semnalele”)
        for gol in ["judet=", "cui=", "cui=%20", "semnal="]:
            self.assertEqual(self.get(f"/api/radar?{gol}").json()["total"], TOTAL, gol)
        # „RO” fără cifre nu e un CUI: nu se potrivește cu nimic, nu întoarce tot radarul
        self.assertEqual(self.get("/api/radar?cui=RO").json()["total"], 0)
        self.assertEqual(self.get("/api/radar.csv?cui=ro").content.decode("utf-8-sig"), ANTET_CSV + "\r\n")
        for gresit in ["semnal=nimic_construit", "mw_min=-1", "limit=0", "limit=501", "offset=-1"]:
            self.assertEqual(self.client.get(f"/api/radar?{gresit}").status_code, 422, gresit)

    def test_csv(self):
        r = self.get("/api/radar.csv")
        self.assertTrue(r.headers["content-type"].startswith("text/csv"))
        self.assertIn(f'radar_termene_{self.azi.isoformat()}.csv', r.headers["content-disposition"])
        self.assertTrue(r.content.startswith(b"\xef\xbb\xbf"))
        text = r.content.decode("utf-8-sig")
        self.assertTrue(text.startswith(ANTET_CSV + "\r\n"))
        self.assertTrue(text.endswith("\r\n"))
        antet, *linii = csv.reader(io.StringIO(text, newline=""), delimiter=";")
        self.assertEqual(antet, list(api.CAMPURI_CSV))
        self.assertTrue(all(len(linie) == len(antet) for linie in linii))
        randuri = [dict(zip(antet, linie)) for linie in linii]
        self.assertEqual(len(randuri), TOTAL)
        # aceeași ordine ca /api/radar
        self.assertEqual([x["id"] for x in randuri],
                         [str(x["id"]) for x in self.get("/api/radar?limit=500").json()["rezultate"]])
        # titularul cu „;”, ghilimele și rând nou se citește înapoi întreg
        self.assertEqual(next(x for x in randuri if x["numar_atr"] == "PESTE-UN-MW")["titular"], TITULAR_GHILIMELE)
        self.assertIn('"Firma ""Soare; Vânt""\nSRL"', text)
        x = next(x for x in randuri if x["numar_atr"] == "NEVERIFICAT")
        self.assertEqual((x["titular"], x["mw"], x["semnal_text"], x["pe_teren"], x["termen_estimat"]),
                         ("Ișalnița Soare SRL", "12,5", "Termen trecut, teren neverificat", "neverificat pe teren", ""))
        x = next(x for x in randuri if x["numar_atr"] == "FARA-PIF")
        self.assertEqual((x["regula"], x["regula_text"], x["termen_estimat"], x["termen_confirmat"]),
                         ("contract", "contract existent: termenul general (art. V)", "2027-05-25", "nu"))
        x = next(x for x in randuri if x["numar_atr"] == "AVIZ")
        self.assertEqual((x["regula_text"], x["termen_estimat"]), ("regulă diferită: fără contract încă", ""))
        self.assertEqual((x["data_cfd"], x["mw_cfd"], x["alte_surse"], x["conflict_surse"]), ("", "", "", "nu"))
        x = next(x for x in randuri if x["numar_atr"] == "CFD-VIITOR")
        data = (self.azi + timedelta(days=300)).isoformat()
        self.assertEqual((x["data_cfd"], x["mw_cfd"], x["conflict_surse"]), (data, "12,25", "nu"))
        self.assertEqual(x["alte_surse"], f"CfD: {data} (zi), 12,25 din 24,5 MW, https://exemplu.ro/cfd-viitor")
        x = next(x for x in randuri if x["numar_atr"] == "TRECUT-SUB-TENSIUNE")
        self.assertEqual(x["alte_surse"], " | ".join([
            f"pus sub tensiune parțial: {self.azi - timedelta(days=60)} (zi), 10 din 28,5 MW, https://exemplu.ro/trecut-sub-tensiune",
            f"anunțat de firmă: {self.azi - timedelta(days=30)} (zi), https://exemplu.ro/trecut-sub-tensiune"]))
        self.assertEqual(next(x for x in randuri if x["numar_atr"] == "CFD-DAR-DEPASIT")["conflict_surse"], "da")
        filtrat = self.get("/api/radar.csv?semnal=fara_pif&judet=gj").content.decode("utf-8-sig").split("\r\n")
        self.assertEqual(len(filtrat), 3)                           # antet, FARA-PIF, rândul gol de la final

    # --- pachetul demo ---

    def test_exportul_scrie_radar_json(self):
        import exporta_demo

        dosar = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, dosar)
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=dosar), 0)
        radar = json.loads((dosar / "radar.json").read_text(encoding="utf-8"))
        self.assertEqual(radar["calculat_la"], self.azi.isoformat())
        self.assertEqual(radar["termen"]["data"], "2027-05-25")
        self.assertFalse(radar["termen"]["confirmat"])
        self.assertEqual(radar["campuri"], list(api.CAMPURI_RADAR))
        self.assertEqual(radar["campuri_csv"], list(api.CAMPURI_CSV))
        self.assertEqual(len(radar["randuri"]), radar["total"])
        self.assertEqual(radar["total"], TOTAL)
        i = radar["campuri"].index("mw")
        self.assertTrue(all(r[i] > 1 for r in radar["randuri"]))
        self.assertEqual(radar["etichete"]["teren"]["fara_santier_legat"], "neverificat pe teren")
        for nume in ["rezumat.json", "judete.json", "parcuri.json", "detectii.json", "atr.json"]:
            self.assertTrue((dosar / nume).exists(), nume)

    @unittest.skipUnless(shutil.which("node"), "node lipsește: nu putem rula codul paginii")
    def test_csv_din_pagina_e_identic_cu_api(self):
        # Rulăm funcția csvRadar() din app.js, decupată din fișier, pe radar.json exportat acum, și comparăm octet
        # cu octet cu /api/radar.csv: cine descarcă din pagină trebuie să primească același fișier.
        import exporta_demo

        dosar = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, dosar)
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=dosar), 0)
        js = r"""
const fs = require("fs");
const [app, radar] = process.argv.slice(1);
const src = fs.readFileSync(app, "utf8");
const fn = src.slice(src.indexOf("function csvRadar("), src.indexOf("function descarcaRadar("));
const R = JSON.parse(fs.readFileSync(radar, "utf8"));
R.randuri = R.randuri.map(v => Object.fromEntries(R.campuri.map((k, i) => [k, v[i]])));
process.stdout.write(new Function("D", fn + "; return csvRadar;")({ radar: R })(R.randuri));
"""
        app_js = SRC.parent / "web" / "app" / "app.js"
        rez = subprocess.run(["node", "-e", js, str(app_js), str(dosar / "radar.json")], capture_output=True, check=True)
        self.assertEqual(rez.stdout, self.get("/api/radar.csv").content)

    @unittest.skipUnless(shutil.which("node"), "node lipsește: nu putem rula codul paginii")
    def test_ordinea_si_textele_din_pagina(self):
        # ordineRadar și textSemnal din app.js, decupate din fișier și rulate în node pe radar.json exportat acum:
        # pagina sortează rândurile ca API-ul, iar textul de pe rând vine din datele rândului.
        import exporta_demo

        dosar = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, dosar)
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=dosar), 0)
        js = r"""
const fs = require("fs");
const [app, radar] = process.argv.slice(1);
const src = fs.readFileSync(app, "utf8");
const bucata = (de, pana) => src.slice(src.indexOf(de), src.indexOf(pana, src.indexOf(de)));
const cod = [bucata("const fmt =", "\n"), bucata("const deN =", "\n"), bucata("const ORDINE_RADAR =", "// Grupuri"),
             bucata("const LUNI_LUNG =", "const chipSemnal")].join("\n");
const R = JSON.parse(fs.readFileSync(radar, "utf8"));
R.randuri = R.randuri.map(v => Object.fromEntries(R.campuri.map((k, i) => [k, v[i]])));
const { ORDINE_RADAR, CAMPURI_COMPLET, ordineRadar, textSemnal, nrZile } =
  new Function("D", cod + "; return { ORDINE_RADAR, CAMPURI_COMPLET, ordineRadar, textSemnal, nrZile };")({ radar: R });
process.stdout.write(JSON.stringify({
  ordine: ORDINE_RADAR, complet: CAMPURI_COMPLET,
  ids: R.randuri.slice().reverse().sort(ordineRadar).map(r => r.id),
  texte: Object.fromEntries(R.randuri.map(r => [r.numar, textSemnal(r)])),
  zile: [1, 2, 19, 20, 101, 120, 1234].map(nrZile),
  lipsa: [textSemnal({ semnal: "pif_depasit_dar_cfd", zile_depasire: 50, data_cfd: null }),
          textSemnal({ semnal: "pif_depasit_santier", zile_depasire: null }),
          textSemnal({ semnal: "in_termen", data_pif: null, pif_text: null }),
          textSemnal({ semnal: "termen_alta_sursa", alte_surse: [] })],
}));
"""
        app_js = SRC.parent / "web" / "app" / "app.js"
        rez = subprocess.run(["node", "-e", js, str(app_js), str(dosar / "radar.json")],
                             capture_output=True, check=True, text=True, encoding="utf-8")
        t = json.loads(rez.stdout)
        self.assertEqual(tuple(t["ordine"]), api.ORDINE_RADAR)
        self.assertEqual(tuple(t["complet"]), api.CAMPURI_COMPLET)
        self.assertEqual(t["ids"], [x["id"] for x in self.get("/api/radar?limit=500").json()["rezultate"]])
        luni = ["ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie",
                "octombrie", "noiembrie", "decembrie"]
        luna_an = lambda d: f"{luni[d.month - 1]} {d.year}"  # noqa: E731
        z = lambda zile: self.azi + timedelta(days=zile)  # noqa: E731
        texte = t["texte"]
        self.assertEqual(texte["CFD-DAR-DEPASIT"], f"Termen trecut de 50 de zile, dar cu termen nou în {z(600).year}")
        self.assertEqual(texte["NEVERIFICAT"], "Termen trecut de 40 de zile")   # neverificat: doar termenul
        self.assertEqual(texte["SANTIER"], "Termen trecut de 20 de zile · șantier pe teren")
        self.assertEqual(texte["NESIGUR"], "Termen trecut de 10 zile")   # nori = neverificat
        self.assertEqual(texte["TEREN-GOL"], "Termen trecut de 3 zile · teren gol")
        self.assertEqual(texte["CFD-VIITOR"], f"Termen anunțat: {luna_an(z(300))}")
        self.assertEqual(texte["FIRMA-VIITOR"], f"Termen anunțat: {luna_an(sfarsit_de_trimestru(z(200)))}")
        # un CfD trecut și un anunț pentru azi: cel mai apropiat termen care n-a trecut e azi
        self.assertEqual(texte["TRECUT-SI-AZI"], f"Termen anunțat: {luna_an(self.azi)}")
        self.assertEqual(texte["FIRMA-TRECUT"], f"Termen anunțat pentru {luna_an(z(-30))}, trecut")
        self.assertEqual(texte["VIITOR"], f"În termen până în {z(100).year}")
        self.assertEqual(texte["AN-VIITOR"], f"În termen până în {self.azi.year + 2}")   # „Pif estimat <an>”, fără zi
        self.assertEqual(texte["FARA-PIF"], "Rețea rezervată, fără termen")
        self.assertEqual((texte["ANULAT"], texte["REALIZAT"]), ("Anulat", "Construit"))
        self.assertEqual(t["zile"], ["1 zi", "2 zile", "19 zile", "20 de zile", "101 zile", "120 de zile", "1.234 de zile"])
        # cu un câmp lipsă rămâne eticheta fixă
        self.assertEqual(t["lipsa"], [api.ETICHETE_RADAR["semnal"][s] for s in
                                      ("pif_depasit_dar_cfd", "pif_depasit_santier", "in_termen", "termen_alta_sursa")])


if __name__ == "__main__":
    unittest.main()
