"""Exportă datele din bază într-un pachet static pentru interfața web (backend/web/app/json/).

Interfața (backend/web/app/index.html) citește doar aceste fișiere JSON, deci merge:
- servită de API (uvicorn, la http://localhost:8000/),
- fără bază și fără Docker: python backend/demo.py  (un server static pe portul 8000),
- publicată ca pagină (link de demo).

Răspunsurile sunt luate chiar din API (FastAPI TestClient), ca pachetul să fie identic cu ce dă serverul.
Imaginile Sentinel-2 vin din backend/date_brute/cache/imagini/ (făcute de imagini_sentinel.py) și se pun
în pachet ca data: URI, câte un fișier pe parc. radar.json (radarul de termene ANRE) are rândurile ca liste,
în ordinea din `campuri`, ca fișierul să rămână mic. palnie.json e pâlnia de deasupra radarului (/api/palnie); firme.json are datele
publice ANAF ale firmelor care dețin ATR-uri (/api/firme, migrarea 007), pentru pagina companiei.

    python backend/src/exporta_demo.py
"""

from __future__ import annotations

import base64
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastapi.testclient import TestClient  # noqa: E402

from api import CAMPURI_CSV, CAMPURI_FIRMA, CAMPURI_RADAR, ETICHETE_RADAR, creeaza_app  # noqa: E402
from db import BACKEND  # noqa: E402

IESIRE = BACKEND / "web" / "app" / "json"
IMAGINI = BACKEND / "date_brute" / "cache" / "imagini"
# garantie_nota: scutirea CfD a ATR-ului (api.nota_garantie), pentru garanția de pe pagina companiei
CAMPURI_ATR = ("id", "numar", "data_atr", "titular", "cui", "judet", "mw", "etapa", "data_pif", "an_pif",
               "tehnologie", "stare_teren", "stadiu_produs", "detectie_id", "garantie_nota")


def simplifica(inel: list, tol: float = 0.004) -> list:
    """Douglas-Peucker pe un inel de coordonate (grade); păstrează capetele."""
    if len(inel) < 5:
        return inel
    (x1, y1), (x2, y2) = inel[0], inel[-1]
    dx, dy = x2 - x1, y2 - y1
    lung = (dx * dx + dy * dy) ** 0.5 or 1e-12
    dist = [abs(dy * (x - x1) - dx * (y - y1)) / lung for x, y in inel[1:-1]]
    k = max(range(len(dist)), key=dist.__getitem__)
    if dist[k] <= tol:
        return [inel[0], inel[-1]]
    return simplifica(inel[:k + 2], tol)[:-1] + simplifica(inel[k + 1:], tol)


def rotunjeste(coord, z: int = 3):
    """Coordonate cu 3 zecimale (~100 m), fără puncte repetate: conturul județelor scade de ~5 ori."""
    if isinstance(coord[0], (int, float)):
        return [round(coord[0], z), round(coord[1], z)]
    rez = [rotunjeste(c, z) for c in coord]
    if rez and isinstance(rez[0][0], (int, float)):
        rez = [p for i, p in enumerate(rez) if i == 0 or p != rez[i - 1]]
        mijloc = len(rez) // 2  # inel închis: îl simplific în două jumătăți ca să nu se strângă într-un punct
        rez = simplifica(rez[:mijloc + 1])[:-1] + simplifica(rez[mijloc:])
    return rez


def scrie(nume: str, date_: object, iesire: Path = IESIRE) -> None:
    cale = iesire / nume
    cale.parent.mkdir(parents=True, exist_ok=True)
    cale.write_text(json.dumps(date_, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf-8")
    print(f"  {cale.relative_to(iesire)}  {cale.stat().st_size / 1024:,.0f} KB")


def imagini_parc(parc_id: str) -> dict | None:
    dosar = IMAGINI / parc_id
    if not (dosar / "index.json").exists():
        return None
    meta = json.loads((dosar / "index.json").read_text(encoding="utf-8"))
    for c in meta["cadre"]:
        c["src"] = "data:image/jpeg;base64," + base64.b64encode((dosar / c.pop("fisier")).read_bytes()).decode()
    return meta


def radar(get) -> dict:
    """Radarul de termene ANRE, toate rândurile (paginat prin API), cu rândurile ca liste."""
    prima = get("/api/radar?limit=500")
    randuri = prima["rezultate"]
    while len(randuri) < prima["total"]:
        randuri += get(f"/api/radar?limit=500&offset={len(randuri)}")["rezultate"]
    return {
        "calculat_la": prima["calculat_la"],
        "termen": prima["termen"], "termen_prelungit": prima["termen_prelungit"],
        "total": prima["total"], "mw_total": prima["mw_total"], "pe_semnal": prima["pe_semnal"],
        "etichete": ETICHETE_RADAR, "campuri_csv": CAMPURI_CSV, "campuri": CAMPURI_RADAR,
        "randuri": [[r[k] for k in CAMPURI_RADAR] for r in randuri],
    }


def firme(get) -> dict:
    """Firmele cu datele ANAF (/api/firme), pe CUI, cu valorile ca liste în ordinea din `campuri`."""
    f = get("/api/firme")
    campuri = [k for k in CAMPURI_FIRMA if k != "cui"]
    return {"sursa": f["sursa"], "total": f["total"], "campuri": campuri,
            "firme": {r["cui"]: [r[k] for k in campuri] for r in f["firme"]}}


def main(dsn: str | None = None, iesire: Path = IESIRE) -> int:
    """Scrie pachetul în `iesire` (implicit backend/web/app/json/), din baza `dsn` (implicit DATABASE_URL)."""
    api = TestClient(creeaza_app(dsn))
    get = lambda url: api.get(url).raise_for_status().json()  # noqa: E731

    judete = get("/api/judete")
    for f in judete["features"]:
        f["geometry"]["coordinates"] = rotunjeste(f["geometry"]["coordinates"])
    atr = get("/api/atr?limit=500")
    toate_atr = atr["rezultate"]
    while len(toate_atr) < atr["total"]:
        toate_atr += get(f"/api/atr?limit=500&offset={len(toate_atr)}")["rezultate"]

    parcuri = []
    for f in get("/api/parcuri")["features"]:
        pid = f["properties"]["parc_id"]
        p = get(f"/api/parcuri/{pid}")
        p["raport"] = api.get(f"/api/parcuri/{pid}/raport").text
        parcuri.append(p)
        # fără locul exact (doar centrul comunei), decupajul ar arăta satul, nu parcul: nu-l punem
        p["loc_aproximativ"] = (p.get("note") or "").startswith("Coordonate aproximative")
        img = None if p["loc_aproximativ"] else imagini_parc(pid)
        if img:
            scrie(f"imagini/{pid}.json", img, iesire)
        elif p["loc_aproximativ"]:
            (iesire / "imagini" / f"{pid}.json").unlink(missing_ok=True)

    detectii = get("/api/detectii")
    rezumat = {
        "exportat_la": date.today().isoformat(),
        "sanatate": get("/api/sanatate"),
        "nr_atr": atr["total"], "mw_aprobat": atr["mw_total"],
        "nr_companii": len({a["cui"] for a in toate_atr if a["cui"]}),
        "nr_parcuri": len(parcuri),
        "nr_parcuri_lunare": sum(1 for p in parcuri if p["stadii_adevar"]),
        "nr_detectii": len(detectii["features"]),
    }
    scrie("rezumat.json", rezumat, iesire)
    scrie("judete.json", judete, iesire)
    scrie("parcuri.json", parcuri, iesire)
    scrie("detectii.json", detectii, iesire)
    scrie("atr.json", [{k: a[k] for k in CAMPURI_ATR} for a in toate_atr], iesire)
    scrie("radar.json", radar(get), iesire)
    scrie("palnie.json", get("/api/palnie"), iesire)
    scrie("firme.json", firme(get), iesire)
    print(f"OK: pachetul demo e în {iesire}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
