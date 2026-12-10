"""Imaginile pentru pagina de start (lanterna din satelit): același cadru Sentinel-2 la Titu, înainte și după.

Ia o fereastră largă (6,4 × 3,6 km, 10 m/pixel) în jurul parcului Titu (DB-001), din două scene de vară
cu aceeași geometrie: iulie 2024 (teren gol, după setul de adevăr) și iulie 2026 (parc gata).
Cele două imagini au exact aceeași extindere, deci se suprapun pixel cu pixel.

    python backend/src/imagini_start.py

Scrie backend/web/app/start/titu-inainte.jpg, titu-dupa.jpg și cadru.json (colțurile în grade,
conturul parcului în pixeli, datele scenelor). Nu are nevoie de baza de date: conturul vine din
backend/web/app/json/parcuri.json. Sursa: arhiva publică Sentinel-2 L2A COG de pe AWS, fără cont.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from imagini_sentinel import BACKEND, citeste, salveaza, scene_din_luna  # noqa: E402

APP = BACKEND / "web" / "app"
IESIRE = APP / "start"
PARC = "DB-001"
TILE, EPSG = "35TLK", 32635
LATIME_M, INALTIME_M = 6400, 3600
POZ_Y = 0.60          # parcul stă puțin sub mijlocul imaginii, sub titlu
# scenele citate în setul de adevăr (stadii_lunare.csv): 2024-07 teren gol, 2026-07 gata
SCENE = {"inainte": ("S2B", "20240713"), "dupa": ("S2A", "20260730")}


def main() -> int:
    parcuri = json.loads((APP / "json" / "parcuri.json").read_text(encoding="utf-8"))
    p = next(x for x in parcuri if x["parc_id"] == PARC)
    inel = p["geometrie"]["coordinates"][0][0]
    tr = Transformer.from_crs(4326, EPSG, always_xy=True)
    inv = Transformer.from_crs(EPSG, 4326, always_xy=True)
    xs, ys = zip(*(tr.transform(x, y) for x, y in inel))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    x0 = round(cx - LATIME_M / 2, -1)
    y1 = round(cy + INALTIME_M * POZ_Y, -1)
    bbox = (x0, y1 - INALTIME_M, x0 + LATIME_M, y1)
    cadru = {"epsg": EPSG, "bbox": bbox, "w": LATIME_M // 10, "h": INALTIME_M // 10}

    IESIRE.mkdir(parents=True, exist_ok=True)
    scene = {}
    for cheie, (sat, data) in SCENE.items():
        an, luna = int(data[:4]), int(data[4:6])
        cand = [s for s in scene_din_luna(TILE, an, luna) if f"/{sat}_{TILE}_{data}_" in s]
        rez = [(s, citeste(s, cadru)) for s in cand]
        rez = [(s, r) for s, r in rez if r]
        if not rez:
            sys.exit(f"nu găsesc scena {sat} {data} pe {TILE}")
        prefix, (rgb, inutil) = min(rez, key=lambda t: t[1][1])
        salveaza(rgb, IESIRE / f"titu-{cheie}.jpg")
        nume = prefix.rstrip("/").rsplit("/", 1)[1]
        scene[cheie] = {"data": f"{data[:4]}-{data[4:6]}-{data[6:]}", "scena": nume, "inutilizabil": round(inutil, 3)}
        print(f"{cheie}: {nume} ({inutil:.1%} nori/fără date)")

    colt = lambda x, y: [round(v, 6) for v in inv.transform(x, y)]  # noqa: E731
    meta = {
        "parc_id": PARC, "nume": "Titu", "judet": p["judet"], "atr_mw": p["atr_mw"], "mwp": p["mwp"],
        "stadiu": p["stadiu_curent"], "atr_data": p["atr_data"],
        # prima lună în care validatorul a văzut parcul gata (stadii_lunare.csv)
        "gata_din": next((s["luna"] for s in p["stadii_adevar"] if s["stadiu"] == "gata"), None), "px": [cadru["w"], cadru["h"]], "tile": TILE,
        # colțurile ferestrei în grade (lon, lat): stânga-sus, dreapta-sus, dreapta-jos, stânga-jos
        "colturi": [colt(bbox[0], bbox[3]), colt(bbox[2], bbox[3]), colt(bbox[2], bbox[1]), colt(bbox[0], bbox[1])],
        "contur": [[round((x - bbox[0]) / 10, 1), round((bbox[3] - y) / 10, 1)] for x, y in zip(xs, ys)],
        "scene": scene,
        "sursa": "Copernicus Sentinel-2 L2A (ESA), arhiva COG de pe AWS (Element 84)",
    }
    (IESIRE / "cadru.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
