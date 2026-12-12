"""Teste pentru pâlnia de deasupra radarului: fișierul cu cifrele ANRE și Transelectrica, /api/palnie și pachetul demo.

Rulare (ATENȚIE: baza de test e golită, folosiți una separată):
    TEST_DATABASE_URL=postgresql://mwitness:mwitness@localhost:5432/mwitness_test \\
        python -m unittest backend.teste.test_palnie -v
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import psycopg  # noqa: E402

import api  # noqa: E402
import importa_atr  # noqa: E402
import migreaza  # noqa: E402

DSN = os.environ.get("TEST_DATABASE_URL")
PDF_ANRE = "https://anre.ro/wp-content/uploads/2026/12/Informare-proiecte-RES_1-noiembrie-2026.pdf"
ANRE = ("atr_valabile", "contract", "contract_ac", "contract_ac_ai")   # treptele din raportul ANRE, în ordine


class TestFisierul(unittest.TestCase):
    """Fișierul din date_brute/: se încarcă și are cifrele din PDF-ul ANRE de la 1 noiembrie 2026."""

    @classmethod
    def setUpClass(cls):
        cls.p = json.loads(api.PALNIE.read_text(encoding="utf-8"))
        cls.trepte = {t["cheie"]: t for t in cls.p["trepte"]}

    def test_treptele_in_ordine(self):
        self.assertEqual([t["cheie"] for t in self.p["trepte"]],
                         ["atr_valabile", "contract", "contract_ac", "contract_ac_ai", "racordat_2026"])

    def test_cifrele_din_pdf(self):
        cifre = {k: (self.trepte[k]["mw"], self.trepte[k]["proiecte"]) for k in ANRE}
        self.assertEqual(cifre, {"atr_valabile": (114210, 1634), "contract": (66046, 1076),
                                 "contract_ac": (41200, 765), "contract_ac_ai": (17289, 283)})

    def test_o_singura_sursa_pentru_treptele_anre(self):
        # treptele ANRE vin din același PDF și din aceeași zi; doar ultima e de la Transelectrica
        self.assertEqual([t["cheie"] for t in self.p["trepte"][:4]], list(ANRE))
        for k in ANRE:
            self.assertEqual((self.trepte[k]["url"], self.trepte[k]["la_data"]), (PDF_ANRE, "2026-11-01"), k)
        self.assertNotIn("alte_cifre_anre", self.p)
        mw = [t["mw"] for t in self.p["trepte"]]
        self.assertEqual(mw, sorted(mw, reverse=True))   # o pâlnie: fiecare treaptă mai mică decât cea dinainte

    def test_racordat_2026(self):
        r = self.trepte["racordat_2026"]
        self.assertEqual(r["mw"], 2514)
        self.assertIsNone(r["proiecte"])   # sursa nu dă numărul de proiecte
        self.assertEqual(r["la_data"], "2026-08-20")
        self.assertIn("cursdeguvernare.ro", r["url"])

    def test_fiecare_treapta_are_sursa_si_data(self):
        for t in self.p["trepte"]:
            self.assertTrue(t["url"].startswith("https://"), t["cheie"])
            self.assertTrue(t["sursa"], t["cheie"])
            date.fromisoformat(t["la_data"])

    def test_lista_guvernului_e_doar_nota(self):
        # lista din aprilie e o selecție: nu e o treaptă, iar cifrele ei le pune /api/palnie din tabelul atr
        self.assertFalse(any(t.get("din_baza") for t in self.p["trepte"]))
        g = self.p["lista_guvern"]
        self.assertTrue(g["din_baza"])
        self.assertIsNone(g["mw"])
        self.assertIsNone(g["proiecte"])
        self.assertEqual(g["la_data"], "2026-04-25")
        self.assertIn("gov.ro", g["url"])

    def test_termenul_ai(self):
        t = self.p["termen_ai"]
        self.assertEqual(t["data"], "2027-05-25")
        self.assertFalse(t["confirmat"])
        self.assertIn("art. V alin. 3", t["text"])
        # același termen ca în baza radarului (migrarea 004)
        sql = (SRC.parent / "sql" / "migrari" / "004_radar_termene.sql").read_text(encoding="utf-8")
        self.assertIn("('anre_15_2026_art_v', '2027-05-25', false", sql)


@unittest.skipUnless(DSN, "setați TEST_DATABASE_URL ca să rulați testele cu baza de date")
class TestApiSiExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        cls.dosar = Path(tempfile.mkdtemp())
        exemplu = (SRC.parent / "date_brute" / "exemplu_atr.csv").read_text(encoding="utf-8")
        # un ATR sub 1 MW, care nu intră în nota despre lista Guvernului (ANRE numără „mai mari sau egale cu 1 MW”)
        exemplu += "3001,2024-02-01,Mic Solar SRL,55555555,Dolj,0.5,Distribuție Energie Oltenia,ATR,,,,exemplu inventat,\n"
        csv = cls.dosar / "atr.csv"
        csv.write_text(exemplu, encoding="utf-8")
        with psycopg.connect(DSN, autocommit=True) as conn:
            conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
            conn.autocommit = False
            migreaza.aplica(conn)
            importa_atr.importa(conn, csv)
            conn.commit()
            cls.asteptat = conn.execute("SELECT count(*), sum(mw)::float8 FROM atr WHERE mw >= 1").fetchone()
            cls.toate = conn.execute("SELECT count(*) FROM atr").fetchone()[0]
        cls.client = TestClient(api.creeaza_app(DSN))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dosar, ignore_errors=True)

    def test_lista_guvernului_din_baza(self):
        p = self.client.get("/api/palnie").raise_for_status().json()
        g = p["lista_guvern"]
        self.assertEqual((g["proiecte"], float(g["mw"])), self.asteptat)
        self.assertEqual(self.asteptat[0], self.toate - 1)   # fără ATR-ul de 0,5 MW
        # treptele vin din fișier, neschimbate: prima e ANRE, nu lista Guvernului
        fisier = json.loads(api.PALNIE.read_text(encoding="utf-8"))
        self.assertEqual(p["trepte"], fisier["trepte"])
        self.assertEqual(p["trepte"][0]["mw"], 114210)

    def test_exportul_scrie_palnie_json(self):
        import exporta_demo

        iesire = self.dosar / "json"
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=iesire), 0)
        p = json.loads((iesire / "palnie.json").read_text(encoding="utf-8"))
        self.assertEqual(p, self.client.get("/api/palnie").json())
        self.assertEqual(p["lista_guvern"]["proiecte"], self.asteptat[0])


if __name__ == "__main__":
    unittest.main()
