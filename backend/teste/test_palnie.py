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


class TestFisierul(unittest.TestCase):
    """Fișierul din date_brute/: se încarcă și are cifrele din PDF-ul ANRE de la 1 noiembrie 2026."""

    @classmethod
    def setUpClass(cls):
        cls.p = json.loads(api.PALNIE.read_text(encoding="utf-8"))
        cls.trepte = {t["cheie"]: t for t in cls.p["trepte"]}

    def test_treptele_in_ordine(self):
        self.assertEqual([t["cheie"] for t in self.p["trepte"]],
                         ["atr_lista", "contract", "contract_ac_ai", "racordat_2026"])

    def test_cifrele_din_pdf(self):
        self.assertEqual((self.trepte["contract"]["mw"], self.trepte["contract"]["proiecte"]), (66046, 1076))
        self.assertEqual((self.trepte["contract_ac_ai"]["mw"], self.trepte["contract_ac_ai"]["proiecte"]), (17289, 283))
        alte = self.p["alte_cifre_anre"]
        self.assertEqual((alte["atr_valabile"]["mw"], alte["atr_valabile"]["proiecte"]), (114210, 1634))
        self.assertEqual((alte["contract_ac"]["mw"], alte["contract_ac"]["proiecte"]), (41200, 765))
        for k in ("contract", "contract_ac_ai"):
            self.assertEqual(self.trepte[k]["url"], PDF_ANRE)
            self.assertEqual(self.trepte[k]["la_data"], "2026-11-01")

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

    def test_prima_treapta_vine_din_baza(self):
        t = self.trepte["atr_lista"]
        self.assertTrue(t["din_baza"])
        self.assertIsNone(t["mw"])
        self.assertIsNone(t["proiecte"])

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
        # un ATR sub 1 MW, care nu intră în prima treaptă (ANRE numără „mai mari sau egale cu 1 MW”)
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

    def test_prima_treapta_din_baza(self):
        p = self.client.get("/api/palnie").raise_for_status().json()
        t = p["trepte"][0]
        self.assertEqual(t["cheie"], "atr_lista")
        self.assertEqual((t["proiecte"], float(t["mw"])), self.asteptat)
        self.assertEqual(self.asteptat[0], self.toate - 1)   # fără ATR-ul de 0,5 MW
        self.assertEqual(p["trepte"][1]["mw"], 66046)        # restul vin din fișier, neschimbate

    def test_exportul_scrie_palnie_json(self):
        import exporta_demo

        iesire = self.dosar / "json"
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=iesire), 0)
        p = json.loads((iesire / "palnie.json").read_text(encoding="utf-8"))
        self.assertEqual(p, self.client.get("/api/palnie").json())
        self.assertEqual(p["trepte"][0]["proiecte"], self.asteptat[0])


if __name__ == "__main__":
    unittest.main()
