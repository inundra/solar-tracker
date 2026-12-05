"""Teste pentru importa_iesiri_pipeline.py (#40): JSON-ul din pipeline/CONTRACT.md → detecții și stadii lunare.

Rulare (ATENȚIE: baza de test e golită, folosiți una separată):
    TEST_DATABASE_URL=postgresql://mwitness:mwitness@localhost:5432/mwitness_test \\
        python -m unittest discover -s backend/teste -v
"""

from __future__ import annotations

import copy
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

import importa_csv  # noqa: E402
import importa_iesiri_pipeline as iesiri  # noqa: E402
import migreaza  # noqa: E402

DSN = os.environ.get("TEST_DATABASE_URL")
PROBA = Path(__file__).resolve().parent / "date" / "iesire_tismana_1_proba.json"
VALIDARE = importa_csv.REPO / "validare"


def proba() -> dict:
    return json.loads(PROBA.read_text(encoding="utf-8"))


class TestFaraBaza(unittest.TestCase):
    def test_proba_respecta_schema_pipeline(self):
        schema = json.loads(iesiri.SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(iesiri.valideaza(proba(), schema), [])

    def test_schema_prinde_o_etapa_necunoscuta(self):
        obj = proba()
        obj["current_stage"] = "aproape gata"
        schema = json.loads(iesiri.SCHEMA.read_text(encoding="utf-8"))
        self.assertTrue(iesiri.valideaza(obj, schema))
        self.assertTrue(iesiri.valideaza(obj, None))

    def test_maparea_etapelor(self):
        module = date(2025, 9, 10)
        self.assertEqual(iesiri.etapa("neînceput", date(2025, 1, 1), module), "teren_gol")
        self.assertEqual(iesiri.etapa("în construcție", date(2025, 9, 1), module), "santier")
        self.assertEqual(iesiri.etapa("în construcție", date(2025, 9, 30), module), "panouri")
        self.assertEqual(iesiri.etapa("în construcție", date(2025, 9, 30), None), "santier")
        self.assertEqual(iesiri.etapa("construit", date(2026, 1, 1), module), "gata")
        self.assertEqual(iesiri.etapa("nesigur", date(2026, 1, 1), module), "nesigur")

    def test_conversia_probei(self):
        site = {"county": "Gorj", "name": "Tismana 1", "geometry": [[[23.0, 44.9], [23.1, 44.9], [23.1, 45.0], [23.0, 44.9]]]}
        f, stadii = iesiri.converteste(proba(), site, "GJ-001")
        p = f["properties"]
        self.assertEqual((p["detectie_id"], p["stadiu_curent"], p["data_defrisare"], p["data_module"]),
                         ("tismana_1", "santier", "2025-10-27", None))
        self.assertEqual([j["sursa_imagine"] for j in p["jurnal"]],
                         ["sentinel-2", "sentinel-2", "sentinel-1", "sentinel-2", "sentinel-2"])
        luni = {s["luna"]: s for s in stadii}
        self.assertEqual(list(luni)[0], "2025-08")
        self.assertEqual(list(luni)[-1], "2026-11")
        self.assertEqual([luni[m]["stadiu"] for m in ("2025-09", "2025-10", "2026-01", "2026-02", "2026-03")],
                         ["teren_gol", "santier", "nesigur", "nesigur", "santier"])
        # dovada lunii e imaginea S2 (nu S1) din luna schimbării de etapă
        self.assertEqual(luni["2025-10"]["id_imagine"], "20251027T092111_20251027T092447_T34TFQ")
        self.assertNotIn("id_imagine", luni["2025-09"])


@unittest.skipUnless(DSN, "setați TEST_DATABASE_URL ca să rulați testele cu baza de date")
class TestCuBaza(unittest.TestCase):
    def setUp(self):
        self.conn = psycopg.connect(DSN, autocommit=True)
        self.addCleanup(self.conn.close)
        self.conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
        self.conn.autocommit = False
        migreaza.aplica(self.conn)
        importa_csv.importa(self.conn, VALIDARE / "parcuri.csv", VALIDARE / "stadii_lunare.csv")
        self.assertEqual(self.unu("SELECT count(*) > 20 FROM parcuri"), (True,))
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def unu(self, sql: str, params=None):
        return self.conn.execute(sql, params).fetchone()

    def scrie(self, obj: dict) -> Path:
        cale = self.dir / f"{obj['site_id']}.json"
        cale.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return cale

    def test_proba_tismana_1_cu_verifica_apoi_real(self):
        erori, s = iesiri.importa(self.conn, [PROBA], verifica=True)
        self.assertEqual((erori, s["detectii"]), ([], 1))
        self.assertEqual(self.unu("SELECT count(*) FROM detectii"), (0,))
        erori, s = iesiri.importa(self.conn, [PROBA])
        self.assertEqual(erori, [])
        self.assertEqual(self.unu("SELECT sursa, judet, stadiu_curent, parc_id, data_defrisare::text FROM detectii"),
                         ("pipeline", "GJ", "santier", "GJ-001", "2025-10-27"))
        self.assertEqual(self.unu("SELECT count(*), count(tile), max(cer_senin)::float FROM jurnal_detectii"), (5, 4, 0.99))
        self.assertEqual(self.unu("SELECT count(*) FROM stadii_pipeline WHERE parc_id = 'GJ-001'"), (16,))
        # a doua rulare nu dublează nimic
        erori, s = iesiri.importa(self.conn, [PROBA])
        self.assertEqual((erori, s["stadii_noi"], s["stadii_actualizate"]), ([], 0, 16))
        self.assertEqual(self.unu("SELECT count(*) FROM jurnal_detectii"), (5,))

    def test_comparatia_cu_adevarul_pentru_titu_si_vacaresti(self):
        fisiere = []
        for site_id, curatare, module, gata in (("titu", "2025-05-02", "2025-08-15", "2026-01-12"),
                                                ("vacaresti", "2025-02-11", "2025-07-26", "2025-12-30")):
            obj = copy.deepcopy(proba())
            obj["site_id"], obj["role"] = site_id, "CHECK"
            obj["provenance"]["date_range"] = ["2024-01-01", "2026-11-20"]
            obj["clearing_date"] = {"from": None, "to": curatare}
            obj["modules_date"] = {"from": None, "to": module}
            obj["current_stage"] = "construit"
            obj["mwp"] = {"low": 50.0, "high": 60.0}
            obj["evidence"] = [{"id": f"e{i}", "claim": "stage", "image_date": d, "product": "COPERNICUS/S2_SR_HARMONIZED",
                                "image_id": f"{d}_T35TLK", "tile": "T35TLK", "clear_frac": 0.9, "values": {}}
                               for i, d in enumerate(("2024-01-20", curatare, gata))]
            obj["stage_series"] = [{"date": "2024-01-20", "stage": "neînceput", "evidence_ids": ["e0"]},
                                   {"date": curatare, "stage": "în construcție", "evidence_ids": ["e1"]},
                                   {"date": gata, "stage": "construit", "evidence_ids": ["e2"]}]
            fisiere.append(self.scrie(obj))
        erori, _ = iesiri.importa(self.conn, fisiere)
        self.assertEqual(erori, [])
        self.assertEqual(self.unu("SELECT mwp_estimat::float FROM detectii WHERE detectie_id = 'titu'"), (55.0,))
        n, corecte = self.unu("SELECT count(*), count(*) FILTER (WHERE corect) FROM v_comparatie_stadii"
                              " WHERE parc_id IN ('DB-001', 'DB-002')")
        self.assertGreater(n, 40)
        self.assertGreater(corecte, n // 2)
        self.assertEqual(self.unu("SELECT stadiu_pipeline FROM v_comparatie_stadii"
                                  " WHERE parc_id = 'DB-002' AND luna = '2025-09-01'"), ("panouri",))

    def test_o_iesire_gresita_nu_scrie_nimic(self):
        rau = copy.deepcopy(proba())
        rau["site_id"] = "titu"
        del rau["evidence"]
        erori, _ = iesiri.importa(self.conn, [PROBA, self.scrie(rau)])
        self.assertTrue(any("evidence" in e for e in erori), erori)
        self.assertEqual(self.unu("SELECT count(*) FROM detectii"), (0,))
        necunoscut = copy.deepcopy(proba())
        necunoscut["site_id"] = "nicaieri"
        erori, _ = iesiri.importa(self.conn, [self.scrie(necunoscut)])
        self.assertTrue(any("AOI" in e for e in erori), erori)


if __name__ == "__main__":
    unittest.main()
