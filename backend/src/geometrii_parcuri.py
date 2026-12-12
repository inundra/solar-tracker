"""Pentru harta din demo: unde stă pe hartă fiecare decupaj Sentinel-2 și conturul fiecărui parc.

Refolosește încadrarea din imagini_sentinel.py (același centru și aceeași latură), ca imaginea
din fișa parcului să poată fi pusă exact pe hartă când se face zoom. Scrie
backend/web/app/json/geometrii.json: {parc_id: {"colturi": [[lat, lon] NV, NE, SE, SV], "poligon": [[[lat, lon], ...]]}}.

Rulare: python backend/src/geometrii_parcuri.py   (nu cere baza de date)
"""
import json
from pathlib import Path

from pyproj import Transformer

RAD = Path(__file__).resolve().parents[2]
APP = RAD / "backend" / "web" / "app"
MARGINE_M, LATURA_MIN_M = 350, 1600   # la fel ca în imagini_sentinel.py


def poligon(pid):
    # conturul din fișa parcului (model sau trasat pe imagine), altfel cel din setul de validare
    f = RAD / "backend" / "date_brute" / "contururi" / f"{pid}.geojson"
    if not f.exists():
        f = RAD / "validare" / "proiecte_cartate" / f"{pid}.geojson"
    if not f.exists():
        return None
    g = json.loads(f.read_text())
    geoms = [x["geometry"] for x in g.get("features", [g])] if g.get("type") == "FeatureCollection" else [g.get("geometry", g)]
    inele = []
    for geo in geoms:
        if geo["type"] == "Polygon":
            inele.append(geo["coordinates"][0])
        elif geo["type"] == "MultiPolygon":
            inele += [p[0] for p in geo["coordinates"]]
    return inele or None


def main():
    parcuri = json.loads((APP / "json" / "parcuri.json").read_text())
    rez = {}
    for p in parcuri:
        pid = p["parc_id"]
        fim = APP / "json" / "imagini" / f"{pid}.json"
        if not fim.exists():
            continue
        im = json.loads(fim.read_text())
        epsg = 32600 + int(im["tile"][:2])
        tr = Transformer.from_crs(4326, epsg, always_xy=True)
        inv = Transformer.from_crs(epsg, 4326, always_xy=True)
        inele = poligon(pid)
        pts = [tr.transform(x, y) for inel in (inele or [[[p["lon"], p["lat"]]]]) for x, y in inel]
        xs, ys = zip(*pts)
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        lat = im["latura_m"]
        b = (cx - lat / 2, cy - lat / 2, cx + lat / 2, cy + lat / 2)
        colt = lambda x, y: [round(v, 6) for v in reversed(inv.transform(x, y))]
        if im.get("bbox"):   # decupajul dat explicit (fișele refăcute pe tot parcul)
            b = im["bbox"]
        rez[pid] = {
            "colturi": [colt(b[0], b[3]), colt(b[2], b[3]), colt(b[2], b[1]), colt(b[0], b[1])],
            "poligon": [[[round(y, 6), round(x, 6)] for x, y in inel] for inel in inele] if inele else None,
        }
    (APP / "json" / "geometrii.json").write_text(json.dumps(rez, ensure_ascii=False, separators=(",", ":")))
    print(len(rez), "parcuri,", sum(1 for v in rez.values() if v["poligon"]), "cu contur")


if __name__ == "__main__":
    main()
