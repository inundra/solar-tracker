"""Teste pentru descarca_construite.py (#39): OSM / TZ-SAM → contractul de detecții, apoi importul cu duplicate.

Rulare (ATENȚIE: baza de test e golită, folosiți una separată):
    TEST_DATABASE_URL=postgresql://mwitness:mwitness@localhost:5432/mwitness_test \\
        python -m unittest discover -s backend/teste -v
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

import psycopg  # noqa: E402

import descarca_construite as dc  # noqa: E402
import importa_detectii  # noqa: E402
import migreaza  # noqa: E402

DSN = os.environ.get("TEST_DATABASE_URL")


def inel(lon: float, lat: float, d: float) -> list[dict]:
    return [{"lon": x, "lat": y} for x, y in
            [(lon - d, lat - d), (lon + d, lat - d), (lon + d, lat + d), (lon - d, lat + d), (lon - d, lat - d)]]


def overpass() -> list[dict]:
    """Un răspuns Overpass (out tags geom) inventat: un parc way, unul relație din două bucăți, un acoperiș mic."""
    a = inel(23.72, 44.38, 0.004)
    jumatate1 = [{"lon": 25.50, "lat": 44.82}, {"lon": 25.52, "lat": 44.82}, {"lon": 25.52, "lat": 44.83}]
    jumatate2 = [{"lon": 25.52, "lat": 44.83}, {"lon": 25.50, "lat": 44.83}, {"lon": 25.50, "lat": 44.82}]
    return [
        {"type": "way", "id": 11, "tags": {"power": "plant", "plant:source": "solar", "name": "Parc Ișalnița",
                                          "plant:output:electricity": "90 MW"}, "geometry": a},
        {"type": "relation", "id": 22, "tags": {"power": "plant", "plant:source": "solar",
                                               "plant:output:electricity": "126000 kW", "construction": "yes"},
         "members": [{"type": "way", "role": "outer", "geometry": jumatate1},
                     {"type": "way", "role": "outer", "geometry": list(reversed(jumatate2))}]},
        {"type": "way", "id": 33, "tags": {"power": "generator", "generator:source": "solar",
                                          "generator:method": "photovoltaic"}, "geometry": inel(26.1, 44.43, 0.0002)},
        {"type": "node", "id": 44, "tags": {"power": "plant", "plant:source": "solar"}, "lat": 45, "lon": 25},
    ]


class TestFaraBaza(unittest.TestCase):
    def test_mw_din_text(self):
        self.assertEqual(dc.mw_din_text("90 MW"), 90)
        self.assertEqual(dc.mw_din_text("12,5 MWp"), 12.5)
        self.assertEqual(dc.mw_din_text("800 kW"), 0.8)
        self.assertIsNone(dc.mw_din_text("da"))

    def test_relatia_se_lipeste_in_inel(self):
        inele = dc.inele_din_segmente([[[0, 0], [1, 0], [1, 1]], [[0, 0], [0, 1], [1, 1]]])
        self.assertEqual(len(inele), 1)
        self.assertEqual(inele[0][0], inele[0][-1])

    def test_osm_in_contract(self):
        f = {x["properties"]["detectie_id"]: x for x in dc.din_osm(overpass())}
        self.assertEqual(sorted(f), ["osm-r22", "osm-w11"])        # acoperișul și nodul sunt sărite
        self.assertEqual(f["osm-w11"]["properties"]["stadiu_curent"], "gata")
        self.assertEqual(f["osm-w11"]["properties"]["mwp_estimat"], 90)
        self.assertEqual(f["osm-r22"]["properties"]["stadiu_curent"], "santier")
        self.assertEqual(f["osm-r22"]["geometry"]["type"], "MultiPolygon")
        self.assertAlmostEqual(dc.aria_ha([[p["lon"], p["lat"]] for p in inel(23.72, 44.38, 0.004)]), 56, delta=3)

    def test_tzsam_in_contract(self):
        brute = [{"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
                  "properties": {"cluster_id": 7, "capacity_mw": 42.25, "constructed_before": "2024-06-30T00:00:00",
                                 "constructed_after": "2023-12-31", "country": "Romania"}},
                 {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
                  "properties": {"cluster_id": 8, "capacity_mw": 5, "country": "Bulgaria"}}]
        (f,) = dc.din_tzsam(brute, "2025Q3")
        self.assertEqual((f["properties"]["detectie_id"], f["properties"]["mwp_estimat"], f["properties"]["data_module"]),
                         ("tzsam-7", 42.25, "2024-06-30"))


@unittest.skipUnless(DSN, "setați TEST_DATABASE_URL ca să rulați testele cu baza de date")
class TestCuBaza(unittest.TestCase):
    def setUp(self):
        self.conn = psycopg.connect(DSN, autocommit=True)
        self.addCleanup(self.conn.close)
        self.conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
        self.conn.autocommit = False
        migreaza.aplica(self.conn)
        with self.conn.transaction():            # contururi aproximative, doar pentru test
            for cod, (x0, y0, x1, y1) in {"DJ": (23.0, 43.6, 24.4, 44.8), "DB": (25.0, 44.5, 25.9, 45.4)}.items():
                self.conn.execute("UPDATE judete SET contur = ST_Multi(ST_MakeEnvelope(%s, %s, %s, %s, 4326))"
                                  " WHERE cod = %s", (x0, y0, x1, y1, cod))
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def test_osm_si_tzsam_se_importa_fara_dublura(self):
        osm = self.dir / "osm.geojson"
        dc.scrie(dc.din_osm(overpass()), osm, "test", "ODbL")
        # același parc ca osm-w11 în TZ-SAM, puțin decalat
        tz = [{"type": "Feature", "properties": {"cluster_id": 1, "capacity_mw": 88, "country": "Romania"},
               "geometry": {"type": "Polygon", "coordinates": [[[p["lon"] + 0.0005, p["lat"]] for p in inel(23.72, 44.38, 0.004)]]}}]
        tzf = self.dir / "tz.geojson"
        dc.scrie(dc.din_tzsam(tz, "2025Q3"), tzf, "test", "CC BY-NC 4.0")
        for cale, sursa in ((osm, "osm"), (tzf, "tz-sam")):
            rez = importa_detectii.importa(self.conn, cale, sursa)
            self.assertEqual(rez.erori, [])
        self.conn.commit()
        rows = dict(self.conn.execute("SELECT detectie_id, duplicat_al FROM detectii").fetchall())
        self.assertEqual(rows, {"osm-w11": "tzsam-1", "osm-r22": None, "tzsam-1": None})
        judete = dict(self.conn.execute("SELECT judet, mwp_construit FROM v_judete WHERE mwp_construit > 0").fetchall())
        self.assertEqual(list(judete), ["DJ"])           # o singură dată, din TZ-SAM
        self.assertEqual(float(judete["DJ"]), 88.0)


if __name__ == "__main__":
    unittest.main()
