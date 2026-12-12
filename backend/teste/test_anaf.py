"""Teste pentru firmele din spatele avizelor (date publice ANAF, migrarea 007): cititorii răspunsurilor, importul din
cache, coloanele noi din radar, contorul din #radar, API-ul și pachetul demo.

Totul rulează pe răspunsuri reale ANAF, salvate în backend/teste/date/ (interogarea din 11 decembrie 2026):
    anaf_tva_2026-12-11.json              registrul TVA, 8 CUI-uri: active, una radiată (KRAFTPAX), una dizolvată prin
                                          fuziune (SUN CHALLENGE), una inactivă (ALPHA SOLAR CORPORATE), una negăsită
    anaf_bilant_2025_42378010.json        West Power Investments, bilanț 2025
    anaf_bilant_2025_48216522.json        Worldwide Solar Energy, bilanț 2025
    anaf_bilant_<an>_32335748.json        Beta Hydro Energie: 2025 nedepus (răspuns gol), 2024 cu date
    anaf_bilant_<an>_48987667.json        KRAFTPAX: 2025 nedepus, 2024 cu date
    anaf_bilant_<an>_45294089.json        AOT ENERGY: în registru, dar fără bilanț nici pe 2025, nici pe 2024
    anaf_bilant_<an>_477777934.json       CUI negăsit în registru: răspunsuri goale

Rulare (ATENȚIE: baza de test e golită, folosiți una separată):
    TEST_DATABASE_URL=postgresql://mwitness:mwitness@localhost:5432/mwitness_test \\
        python -m unittest discover -s backend/teste -p test_anaf.py -v
"""

from __future__ import annotations

import copy
import csv
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
DATE = Path(__file__).resolve().parent / "date"
sys.path.insert(0, str(SRC))

import psycopg  # noqa: E402

import api  # noqa: E402
import descarca_anaf as anaf  # noqa: E402
import importa_atr  # noqa: E402
import migreaza  # noqa: E402

DSN = os.environ.get("TEST_DATABASE_URL")
WEST_POWER, WORLDWIDE, BETA_HYDRO = "42378010", "48216522", "32335748"
RADIATA, DIZOLVATA, INACTIVA = "48987667", "43498040", "45876680"   # KRAFTPAX, SUN CHALLENGE, ALPHA SOLAR CORPORATE
FARA_BILANT, NEGASITA = "45294089", "477777934"                     # AOT ENERGY; CUI greșit în listă
# coloanele radarului dinainte de 007, în ordinea lor: un radar.json vechi trebuie să se citească la fel
CAMPURI_VECHI = ("id", "titular", "cui", "judet", "mw", "numar", "data_atr", "operator", "semnal", "zile_depasire",
                 "pif_text", "stare_pif", "data_pif", "regula", "etapa", "stare_teren", "sursa_teren", "parc_id",
                 "detectie_id", "data_cfd", "mw_cfd", "alte_surse", "conflict_surse")
CAMPURI_007 = ("firma_infiintata", "firma_salariati", "firma_cifra_afaceri", "an_bilant", "firma_stare",
               "garantie_ai_eur", "firma_active", "firma_den_caen")
# în radar.json: coloanele 007 fără firma_den_caen (pagina nu mai arată activitatea), plus nota garanției
CAMPURI_RADAR_NOI = ("firma_infiintata", "firma_salariati", "firma_cifra_afaceri", "an_bilant", "firma_stare",
                     "garantie_ai_eur", "firma_active", "garantie_nota")
NEREGENERABILE = "Producţia de energie electrică din resurse neregenerabile"   # textul ANAF pentru 3511 (CAEN Rev.3)


def proba(nume: str) -> dict:
    return json.loads((DATE / nume).read_text(encoding="utf-8"))


class TestCititori(unittest.TestCase):
    def test_registrul_tva(self):
        gasite, negasite = anaf.citeste_tva(proba("anaf_tva_2026-12-11.json"))
        wp = gasite[WEST_POWER]
        self.assertEqual(wp["denumire"], "WEST POWER INVESTMENTS S.R.L.")
        self.assertEqual(wp["data_inregistrare"], date(2020, 3, 9))
        self.assertEqual(wp["cod_caen"], "3512")
        self.assertEqual(wp["stare"], "activa")                 # „TRANSFER(SOSIRE) din data ...” e tot activă
        self.assertEqual(wp["judet_sediu"], "B")
        self.assertEqual(gasite[WORLDWIDE]["data_inregistrare"], date(2023, 5, 23))
        self.assertEqual(gasite[BETA_HYDRO]["judet_sediu"], "BH")
        self.assertEqual(gasite[RADIATA]["stare"], "radiata")       # „RADIERE din data ...”, cu dataRadiere goală
        self.assertEqual(gasite[DIZOLVATA]["stare"], "dizolvata")   # „DIZOLVARE FARA LICHIDARE(FUZIUNE)”
        self.assertEqual(gasite[INACTIVA]["stare"], "inactiva")     # statusInactivi = true
        self.assertEqual(negasite, {NEGASITA})
        self.assertTrue(all(g["stare"] in anaf.STARI for g in gasite.values()))

    def test_codul_caen(self):
        self.assertEqual(anaf._caen(322), "0322")   # ANAF dă uneori codul ca număr, fără zeroul din față
        self.assertEqual(anaf._caen("3512"), "3512")
        self.assertIsNone(anaf._caen(0))
        self.assertIsNone(anaf._caen(""))

    def test_bilant_cu_date(self):
        r = proba("anaf_bilant_2025_42378010.json")
        self.assertEqual(anaf.citeste_bilant(r), {
            "an": 2025, "cifra_afaceri": Decimal(0), "salariati": 0, "profit_net": Decimal(-25897783),
            "active": Decimal(408168553), "caen_bilant": "3511", "den_caen": r["den_caen"]})

    def test_bilant_lipsa_da_none_nu_zero(self):
        for nume in ("anaf_bilant_2025_32335748.json", "anaf_bilant_2025_45294089.json",
                     "anaf_bilant_2024_45294089.json", "anaf_bilant_2025_477777934.json"):
            r = proba(nume)
            self.assertTrue(anaf.fara_depunere(r), nume)
            self.assertIsNone(anaf.citeste_bilant(r), nume)
        b = anaf.citeste_bilant(proba("anaf_bilant_2024_32335748.json"))
        self.assertEqual((b["an"], b["salariati"], b["cifra_afaceri"]), (2024, 0, Decimal(0)))   # 0 raportat, nu lipsă

    def test_indicatorii_dupa_text_nu_dupa_cod(self):
        r = proba("anaf_bilant_2025_42378010.json")
        altfel = copy.deepcopy(r)
        coduri = [x["indicator"] for x in altfel["i"]]
        for x, cod in zip(altfel["i"], reversed(coduri)):   # alte coduri, aceleași texte
            x["indicator"] = cod
        altfel["i"].reverse()
        for x in altfel["i"]:   # diacritice, majuscule și spații în plus nu contează
            if x["val_den_indicator"].strip() == "Numar mediu de salariati":
                x["val_den_indicator"] = "  Număr   mediu de salariați "
        self.assertEqual(anaf.citeste_bilant(altfel), anaf.citeste_bilant(r))

    def test_indicator_lipsa_ramane_none(self):
        r = proba("anaf_bilant_2025_42378010.json")
        r["i"] = [x for x in r["i"] if "salariati" not in x["val_den_indicator"].lower()
                  and "cifra de afaceri" not in x["val_den_indicator"].lower()]
        b = anaf.citeste_bilant(r)
        self.assertIsNone(b["salariati"])
        self.assertIsNone(b["cifra_afaceri"])
        self.assertEqual(b["profit_net"], Decimal(-25897783))

    def test_garantia(self):
        # 30 EUR/kW = 30.000 EUR/MW
        self.assertEqual(anaf.garantie_ai_eur(750.35), Decimal("22510500"))
        self.assertEqual(anaf.garantie_ai_eur(Decimal("1043.7")), Decimal("31311000"))
        self.assertEqual(anaf.garantie_ai_eur(1), Decimal(30000))
        self.assertIsNone(anaf.garantie_ai_eur(None))

    def test_cache_ia_2024_cand_2025_lipseste(self):
        dosar = Path(tempfile.mkdtemp()) / "2026-12-11"
        self.addCleanup(shutil.rmtree, dosar.parent)
        dosar.mkdir()
        shutil.copy(DATE / "anaf_bilant_2025_32335748.json", dosar / "bilant_2025_32335748.json")
        self.assertEqual(anaf.bilant_din_cache(dosar, BETA_HYDRO), (None, False))   # 2024 nu e încă descărcat
        shutil.copy(DATE / "anaf_bilant_2024_32335748.json", dosar / "bilant_2024_32335748.json")
        b, complet = anaf.bilant_din_cache(dosar, BETA_HYDRO)
        self.assertTrue(complet)
        self.assertEqual(b["an"], 2024)

    def test_coloanele_vechi_ale_radarului_raman_pe_loc(self):
        self.assertEqual(api.CAMPURI_RADAR[:len(CAMPURI_VECHI)], CAMPURI_VECHI)
        self.assertEqual(api.CAMPURI_RADAR[len(CAMPURI_VECHI):], CAMPURI_RADAR_NOI)


ATR_CSV = """numar_atr,data_atr,titular,cui,judet,mw,operator,etapa,data_pif,tehnologie,localitate,sursa,note
6/13061,22.03.2022,West Power Investments SRL,42378010,Arad,1043.7,CNTEE Transelectrica S.A.,contract de racordare,,,,test,
6/2609,27.01.2026,Worldwide Solar Energy SRL,48216522,Constanța,750.35,CNTEE Transelectrica SA,Aviz tehnic de racordare,,,,test,
T1,01.01.2024,Beta Hydro Energie SRL,32335748,Bihor,2,Rețele Electrice,ATR,,,,test,
T2,01.01.2024,Kraftpax SRL,48987667,Dolj,5,Distribuție Energie Oltenia,ATR,,,,test,
T3,01.01.2024,Firma Negasita SRL,477777934,Dolj,3,Distribuție Energie Oltenia,ATR,,,,test,
T4,01.01.2024,Firma Fara Cui SRL,,Dolj,4,Distribuție Energie Oltenia,ATR,,,,test,
T5,01.01.2024,Firma Nedescarcata SRL,11111111,Dolj,6,Distribuție Energie Oltenia,ATR,,,,test,
T6,01.01.2024,AOT Energy SRL,45294089,Dolj,7,Distribuție Energie Oltenia,ATR,,,,test,
"""


@unittest.skipUnless(DSN, "setați TEST_DATABASE_URL ca să rulați testele cu baza de date")
class TestCuBaza(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        cls.tmp = Path(tempfile.mkdtemp())
        (cls.tmp / "atr.csv").write_text(ATR_CSV, encoding="utf-8")
        # cache-ul interogării din 11.12.2026, doar cu răspunsuri reale; 11111111 lipsește (nedescărcat)
        cls.dosar = cls.tmp / "anaf" / "2026-12-11"
        cls.dosar.mkdir(parents=True)
        shutil.copy(DATE / "anaf_tva_2026-12-11.json", cls.dosar / "tva_42378010_8.json")
        for cale in DATE.glob("anaf_bilant_*.json"):
            shutil.copy(cale, cls.dosar / cale.name.removeprefix("anaf_"))

        cls.conn = psycopg.connect(DSN, autocommit=True)
        cls.conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
        cls.conn.autocommit = False
        migreaza.aplica(cls.conn)
        importa_atr.importa(cls.conn, cls.tmp / "atr.csv")
        cls.rez = anaf.importa(cls.conn, cls.dosar)
        # West Power are o dată țintă CfD (ca în date_brute/pif_alte_surse.csv): garanția ei e scutită
        cls.conn.execute(
            "INSERT INTO pif_alte_surse (atr_id, numar_atr, cui, titular, judet, mw_atr, tip_sursa, data, precizie,"
            " mw_acoperit, sursa_url, potrivire, cui_confirmat)"
            " SELECT id, numar, cui, titular, 'Arad', mw, 'cfd_data_tinta', '2028-09-15', 'zi', 520,"
            " 'https://energie.gov.ro/test-cfd', 'nume', false FROM atr WHERE cui = %s", (WEST_POWER,))
        cls.conn.commit()
        cls.client = TestClient(api.creeaza_app(DSN))

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.conn.rollback()

    def firma(self, cui: str) -> dict | None:
        r = self.conn.execute("SELECT * FROM firme_anaf WHERE cui = %s", (cui,))
        rand = r.fetchone()
        return dict(zip([c.name for c in r.description], rand)) if rand else None

    def radar(self, cui: str | None) -> dict:
        r = self.conn.execute("SELECT * FROM v_radar_termene WHERE cui IS NOT DISTINCT FROM %s", (cui,))
        return dict(zip([c.name for c in r.description], r.fetchone()))

    def test_importul(self):
        self.assertEqual(self.rez.cuiuri, 7)
        self.assertEqual(self.rez.scrise, 6)
        self.assertEqual(self.rez.nedescarcate, ["11111111"])
        self.assertEqual(self.rez.fara_nimic, [NEGASITA])
        self.assertEqual(self.rez.pe_an, {2025: 2, 2024: 2})
        self.assertEqual(self.rez.fara_bilant, 2)   # AOT ENERGY și CUI-ul negăsit
        self.assertEqual(sorted(self.rez.raspuns_gol), sorted([BETA_HYDRO, RADIATA, FARA_BILANT, NEGASITA]))

    def test_firma_cu_bilant(self):
        f = self.firma(WEST_POWER)
        self.assertEqual((f["salariati"], f["cifra_afaceri"], f["an_bilant"]), (0, 0, 2025))
        self.assertEqual(f["profit_net"], -25897783)
        self.assertEqual(f["active"], 408168553)
        self.assertEqual(f["data_inregistrare"], date(2020, 3, 9))
        self.assertEqual((f["cod_caen"], f["caen_bilant"]), ("3512", "3511"))   # registrul și bilanțul diferă
        self.assertEqual(f["descarcat_la"], date(2026, 12, 11))
        self.assertIn("webservicesp.anaf.ro", f["sursa"])

    def test_bilantul_lipsa_e_null_nu_zero(self):
        f = self.firma(FARA_BILANT)
        self.assertTrue(f["gasit_registru"])
        self.assertIsNone(f["an_bilant"])
        for c in ("salariati", "cifra_afaceri", "profit_net", "active", "caen_bilant", "den_caen"):
            self.assertIsNone(f[c], c)
        r = self.radar(FARA_BILANT)
        self.assertIsNone(r["firma_salariati"])
        self.assertIsNone(r["firma_cifra_afaceri"])
        self.assertEqual(r["firma_infiintata"], date(2021, 12, 2))

    def test_2024_cand_2025_lipseste(self):
        self.assertEqual(self.firma(BETA_HYDRO)["an_bilant"], 2024)
        self.assertEqual(self.firma(RADIATA)["an_bilant"], 2024)

    def test_negasita_si_nedescarcata(self):
        f = self.firma(NEGASITA)
        self.assertFalse(f["gasit_registru"])
        self.assertIsNone(f["stare"])
        self.assertIsNone(self.firma("11111111"))
        for cui in (NEGASITA, "11111111", None):   # fără CUI în listă: nimic de căutat la ANAF
            r = self.radar(cui)
            self.assertIsNone(r["firma_stare"], cui)
            self.assertIsNone(r["an_bilant"], cui)
            self.assertIsNone(r["firma_salariati"], cui)

    def test_starea(self):
        self.assertEqual(self.firma(RADIATA)["stare"], "radiata")
        self.assertEqual(self.radar(RADIATA)["firma_stare"], "radiata")

    def test_garantia_in_vedere(self):
        self.assertEqual(self.conn.execute(
            "SELECT count(*) FROM v_radar_termene WHERE garantie_ai_eur IS DISTINCT FROM mw * 30000").fetchone()[0], 0)
        self.assertEqual(self.radar(WEST_POWER)["garantie_ai_eur"], Decimal("31311000"))
        self.assertEqual(self.radar(WORLDWIDE)["garantie_ai_eur"], Decimal("22510500"))
        self.assertEqual(self.radar(None)["garantie_ai_eur"], Decimal("120000"))   # există și fără date ANAF

    def test_coloanele_vederii(self):
        r = self.conn.execute("SELECT * FROM v_radar_termene LIMIT 0")
        self.assertEqual(tuple(c.name for c in r.description)[-len(CAMPURI_007):], CAMPURI_007)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM v_radar_termene").fetchone()[0], 8)   # un rând pe ATR

    def test_contorul(self):
        # 0 salariați și cifra de afaceri 0, raportate: West Power, Worldwide Solar (2025), Beta Hydro, KRAFTPAX (2024).
        # Fără bilanț nu intră în contor: rândul fără CUI e numărat separat de cele cu CUI dar fără bilanț
        # (AOT, CUI negăsit, nedescărcat).
        c = anaf.contor_firme(self.conn)
        self.assertEqual((c["atr"], c["mw"], c["fara_cui"], c["fara_bilant"], c["total"]),
                         (4, Decimal("1801.050"), 1, 3, 8))

    @unittest.skipUnless(shutil.which("node"), "node lipsește: nu putem rula codul paginii")
    def test_contorul_din_pagina_e_acelasi(self):
        # Regula firmaGoala din app.js, rulată pe radar.json exportat acum, numără la fel ca SQL_CONTOR.
        import exporta_demo

        iesire = self.tmp / "json_contor"
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=iesire), 0)
        js = r"""
const fs = require("fs");
const [app, radar] = process.argv.slice(1);
const src = fs.readFileSync(app, "utf8");
const linie = src.slice(src.indexOf("const firmaGoala ="), src.indexOf("\n", src.indexOf("const firmaGoala =")));
const firmaGoala = new Function(linie + "; return firmaGoala;")();
const R = JSON.parse(fs.readFileSync(radar, "utf8"));
const randuri = R.randuri.map(v => Object.fromEntries(R.campuri.map((k, i) => [k, v[i]])));
const grup = randuri.filter(firmaGoala);
process.stdout.write(JSON.stringify([grup.length, grup.reduce((s, r) => s + r.mw, 0)]));
"""
        app_js = SRC.parent / "web" / "app" / "app.js"
        rez = subprocess.run(["node", "-e", js, str(app_js), str(iesire / "radar.json")],
                             capture_output=True, check=True, text=True)
        n, mw = json.loads(rez.stdout)
        c = anaf.contor_firme(self.conn)
        self.assertEqual(n, c["atr"])
        self.assertAlmostEqual(mw, float(c["mw"]), places=3)

    def test_api_radar_si_companie(self):
        rez = {r["cui"]: r for r in self.client.get("/api/radar?limit=500").raise_for_status().json()["rezultate"]}
        self.assertEqual(rez[WEST_POWER]["firma_salariati"], 0)
        self.assertNotIn("firma_den_caen", rez[WEST_POWER])   # pagina nu mai arată activitatea din bilanț
        self.assertIsNone(rez[FARA_BILANT]["firma_cifra_afaceri"])
        c = self.client.get(f"/api/companii/{WORLDWIDE}").raise_for_status().json()
        self.assertEqual(c["anaf"]["salariati"], 0)
        self.assertEqual((c["garantie_ai_eur"], c["garantie_nota"]), (22510500, None))
        self.assertIsNone(self.client.get("/api/companii/11111111").json()["anaf"])
        self.assertEqual(self.client.get("/api/firme").json()["total"], 6)

    def test_ordinea_dupa_firma(self):
        # în același semnal, firmele cu mai multe date (CUI-ul și cele 6 date ANAF) vin primele, oricâți MW ar avea:
        # Beta Hydro (2 MW, complet) înaintea lui AOT (7 MW, fără bilanț) și a firmei fără CUI (4 MW)
        rez = self.client.get("/api/radar?limit=500").json()["rezultate"]
        complet = lambda r: sum(r[k] not in (None, "") for k in api.CAMPURI_COMPLET)  # noqa: E731
        cheie = [(api.ORDINE_RADAR.index(r["semnal"]), -complet(r), -r["mw"], r["id"]) for r in rez]
        self.assertEqual(cheie, sorted(cheie))
        self.assertEqual([r["cui"] for r in rez],
                         [WEST_POWER, WORLDWIDE, RADIATA, BETA_HYDRO, FARA_BILANT, "11111111", NEGASITA, None])

    @unittest.skipUnless(shutil.which("node"), "node lipsește: nu putem rula codul paginii")
    def test_ordinea_din_pagina_e_aceeasi(self):
        # ordineRadar din app.js, pe radar.json exportat acum (cu datele ANAF), sortează ca /api/radar
        import exporta_demo

        iesire = self.tmp / "json_ordine"
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=iesire), 0)
        js = r"""
const fs = require("fs");
const [app, radar] = process.argv.slice(1);
const src = fs.readFileSync(app, "utf8");
const start = src.indexOf("const ORDINE_RADAR =");
const ordineRadar = new Function(src.slice(start, src.indexOf("// Grupuri", start)) + "; return ordineRadar;")();
const R = JSON.parse(fs.readFileSync(radar, "utf8"));
const randuri = R.randuri.map(v => Object.fromEntries(R.campuri.map((k, i) => [k, v[i]])));
process.stdout.write(JSON.stringify(randuri.reverse().sort(ordineRadar).map(r => r.id)));
"""
        app_js = SRC.parent / "web" / "app" / "app.js"
        rez = subprocess.run(["node", "-e", js, str(app_js), str(iesire / "radar.json")],
                             capture_output=True, check=True, text=True)
        self.assertEqual(json.loads(rez.stdout),
                         [r["id"] for r in self.client.get("/api/radar?limit=500").json()["rezultate"]])

    def test_garantia_cfd(self):
        # ATR-ul cu CfD păstrează suma în date, dar are nota; fără CfD, nota e None
        rez = {r["cui"]: r for r in self.client.get("/api/radar?limit=500").json()["rezultate"]}
        self.assertEqual((rez[WEST_POWER]["garantie_ai_eur"], rez[WEST_POWER]["garantie_nota"]),
                         (31311000, api.NOTA_GARANTIE_CFD))
        self.assertEqual((rez[WORLDWIDE]["garantie_ai_eur"], rez[WORLDWIDE]["garantie_nota"]), (22510500, None))
        # aceeași regulă în lista ATR (atr.json) și în radar, rând cu rând
        atr = {a["id"]: a["garantie_nota"] for a in self.client.get("/api/atr?limit=500").json()["rezultate"]}
        self.assertEqual({r["id"]: r["garantie_nota"] for r in rez.values()},
                         {i: atr[i] for i in (r["id"] for r in rez.values())})
        # compania cu un singur ATR, cu CfD: nicio sumă de plată, doar nota
        c = self.client.get(f"/api/companii/{WEST_POWER}").json()
        self.assertEqual((c["garantie_ai_eur"], c["garantie_nota"]), (0, api.NOTA_GARANTIE_CFD))

    def test_csv_cu_garantia(self):
        # coloanele firmei nu intră în CSV; garanția da: suma pe toate rândurile, nota doar la cele cu CfD
        text = self.client.get("/api/radar.csv").content.decode("utf-8-sig")
        antet, *linii = csv.reader(io.StringIO(text, newline=""), delimiter=";")
        self.assertEqual(antet, list(api.CAMPURI_CSV))
        self.assertEqual(antet[-2:], ["garantie_ai_eur", "garantie_nota"])
        self.assertFalse([k for k in antet if k.startswith("firma_")])
        randuri = {r["cui"]: r for r in (dict(zip(antet, linie)) for linie in linii)}
        self.assertEqual((randuri[WEST_POWER]["garantie_ai_eur"], randuri[WEST_POWER]["garantie_nota"]),
                         ("31311000", api.NOTA_GARANTIE_CFD))
        self.assertEqual((randuri[WORLDWIDE]["garantie_ai_eur"], randuri[WORLDWIDE]["garantie_nota"]), ("22510500", ""))

    def test_caen_din_registru(self):
        # registrul dă doar codul; textul vine din bilanțurile pe 2025 cu același cod (aici: 3511 la West Power
        # și Worldwide Solar). 3512 nu apare în niciun bilanț pe 2025 din probe; 4291 doar într-unul pe 2024.
        firme = {f["cui"]: f for f in self.client.get("/api/firme").json()["firme"]}
        self.assertEqual((firme[FARA_BILANT]["cod_caen"], firme[FARA_BILANT]["den_caen_registru"]), ("3511", NEREGENERABILE))
        self.assertEqual((firme[WEST_POWER]["cod_caen"], firme[WEST_POWER]["den_caen_registru"]), ("3512", None))
        self.assertEqual((firme[BETA_HYDRO]["cod_caen"], firme[BETA_HYDRO]["den_caen_registru"]), ("4291", None))
        self.assertNotIn("sursa", firme[WEST_POWER])
        c = self.client.get(f"/api/companii/{FARA_BILANT}").json()
        self.assertEqual(c["anaf"]["den_caen_registru"], NEREGENERABILE)
        self.assertIn("webservicesp.anaf.ro", c["anaf"]["sursa"])

    @unittest.skipUnless(shutil.which("node"), "node lipsește: nu putem rula codul paginii")
    def test_textele_din_pagina(self):
        # caenFirma, garantieRand și garantieCompanie din app.js, decupate din fișier și rulate în node
        js = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const bucata = (de, pana) => src.slice(src.indexOf(de), src.indexOf(pana, src.indexOf(de)));
const cod = [bucata("const fmt =", "\n"), bucata("const GARANTIE_EUR_PE_MW", "// „firmă înființată"),
             bucata("function caenFirma(", "\nlet firmeCerut")].join("\n");
const { caenFirma, garantieRand, garantieCompanie } =
  new Function(cod + "; return { caenFirma, garantieRand, garantieCompanie };")();
const nota = process.argv[2];
process.stdout.write(JSON.stringify({
  caen_registru: caenFirma({ cod_caen: "3512", den_caen_registru: "Producţia de energie electrică din resurse regenerabile",
                             caen_bilant: "3511", den_caen: "Producţia de energie electrică din resurse neregenerabile" }),
  caen_registru_fara_text: caenFirma({ cod_caen: "3512", den_caen_registru: null }),
  caen_bilant_3511: caenFirma({ cod_caen: null, caen_bilant: "3511", den_caen: "Producţia de energie electrică din resurse neregenerabile", an_bilant: 2025 }),
  caen_bilant_alt: caenFirma({ cod_caen: null, caen_bilant: "4291", den_caen: "Constructii hidrotehnice", an_bilant: 2024 }),
  caen_nimic: caenFirma({ cod_caen: null, caen_bilant: null }),
  rand_suma: garantieRand({ garantie_ai_eur: 22510500, garantie_nota: null }),
  rand_cfd: garantieRand({ garantie_ai_eur: 31311000, garantie_nota: nota }),
  companie_cfd: garantieCompanie([{ mw: 1043.7, garantie_nota: nota }]),
  companie_mixta: garantieCompanie([{ mw: 1043.7, garantie_nota: nota }, { mw: 750.35, garantie_nota: null },
                                    { mw: 0.5, garantie_nota: null }]),
  companie_sub_1mw: garantieCompanie([{ mw: 0.5, garantie_nota: null }]),
}));
"""
        app_js = SRC.parent / "web" / "app" / "app.js"
        rez = subprocess.run(["node", "-e", js, str(app_js), api.NOTA_GARANTIE_CFD],
                             capture_output=True, check=True, text=True, encoding="utf-8")
        t = json.loads(rez.stdout)
        eticheta = "garanție estimată la cererea autorizației de înființare (30 EUR/kW)"
        self.assertEqual(t["caen_registru"], "3512 – Producţia de energie electrică din resurse regenerabile (registrul TVA)")
        self.assertEqual(t["caen_registru_fara_text"], "3512 (registrul TVA)")
        self.assertEqual(t["caen_bilant_3511"],
                         "3511 în bilanț (în nomenclatorul vechi CAEN Rev.2, 3511 însemna orice producție de energie electrică)")
        self.assertEqual(t["caen_bilant_alt"], "4291 – Constructii hidrotehnice (în bilanțul 2024)")
        self.assertEqual(t["caen_nimic"], "")
        # pe rândul „Garanție la AI” din detaliile radarului: eticheta e chiar numele rândului
        self.assertEqual(t["rand_suma"], "~22,5 mil. EUR, estimată la cererea autorizației de înființare (30 EUR/kW)")
        self.assertEqual(t["rand_cfd"], api.NOTA_GARANTIE_CFD)
        self.assertNotIn("EUR:", t["rand_cfd"])
        self.assertEqual(t["companie_cfd"], f"{eticheta}: {api.NOTA_GARANTIE_CFD}")
        self.assertEqual(t["companie_mixta"],
                         f"{eticheta}: ~22,5 mil. EUR (pentru 1 ATR peste 1 MW, 750,4 MW); 1 ATR cu CfD: {api.NOTA_GARANTIE_CFD}")
        self.assertEqual(t["companie_sub_1mw"], "")

    def test_exportul(self):
        import exporta_demo

        iesire = self.tmp / "json"
        self.assertEqual(exporta_demo.main(dsn=DSN, iesire=iesire), 0)
        radar = json.loads((iesire / "radar.json").read_text(encoding="utf-8"))
        self.assertEqual(radar["campuri"], list(api.CAMPURI_RADAR))
        firme = json.loads((iesire / "firme.json").read_text(encoding="utf-8"))
        wp = dict(zip(firme["campuri"], firme["firme"][WEST_POWER]))
        self.assertEqual((wp["salariati"], wp["cifra_afaceri"], wp["an_bilant"]), (0, 0, 2025))
        aot = dict(zip(firme["campuri"], firme["firme"][FARA_BILANT]))
        self.assertIsNone(aot["salariati"])
        self.assertEqual(aot["den_caen_registru"], NEREGENERABILE)
        self.assertNotIn("11111111", firme["firme"])
        # atr.json duce nota garanției, pentru pagina companiei
        atr = {a["cui"]: a for a in json.loads((iesire / "atr.json").read_text(encoding="utf-8"))}
        self.assertEqual(atr[WEST_POWER]["garantie_nota"], api.NOTA_GARANTIE_CFD)
        self.assertIsNone(atr[WORLDWIDE]["garantie_nota"])


if __name__ == "__main__":
    unittest.main()
