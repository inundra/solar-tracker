"""Fundalul hărții tăiat în dale (tiles) XYZ, ca harta să se miște fluid la zoom și pan.

Lipește mozaicul Sentinel-2 (harta/satelit.webp) peste relieful umbrit (harta/relief.png), aplică
întunecarea direct în pixeli (nu cu filtru CSS, care se recalculează la fiecare cadru de animație)
și scrie dalele în backend/web/app/harta/dale/{z}/{x}/{y}.webp, nivelurile 5-9.

Rulare: python backend/src/dale_harta.py   (după relief_romania.py și mozaic_romania.py; câteva secunde)
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

Image.MAX_IMAGE_PIXELS = None
HARTA = Path(__file__).resolve().parents[1] / "web" / "app" / "harta"
R = 20037508.342789244
ZOOM = range(5, 10)                # peste 9, Leaflet mărește dalele de 9 (sursa are oricum 250 m pe pixel)
REZ = 250.0                      # metri Mercator pe pixel în pânza lipită


def merc(lat, lon):
    return lon * R / 180, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) * 6378137


def lipeste():
    (la0, lo0), (la1, lo1) = json.loads((HARTA / "relief.json").read_text())["colturi"]
    x0, y0 = merc(la0, lo0)
    x1, y1 = merc(la1, lo1)
    w, h = round((x1 - x0) / REZ), round((y1 - y0) / REZ)
    panza = Image.open(HARTA / "relief.png").convert("RGB").resize((w, h), Image.BILINEAR)
    panza = ImageEnhance.Brightness(panza).enhance(.85)
    (sa0, so0), (sa1, so1) = json.loads((HARTA / "satelit.json").read_text())["colturi"]
    sx0, sy0 = merc(sa0, so0)
    sx1, sy1 = merc(sa1, so1)
    sat = Image.open(HARTA / "satelit.webp").convert("RGBA")
    sw, sh = round((sx1 - sx0) / REZ), round((sy1 - sy0) / REZ)
    sat = sat.resize((sw, sh), Image.BILINEAR)
    rgb, alfa = sat.convert("RGB"), sat.getchannel("A")
    # aceeași întunecare pe care o făcea CSS-ul: brightness .72, saturate .85, contrast 1.05
    rgb = ImageEnhance.Color(rgb).enhance(.85)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.05)
    rgb = ImageEnhance.Brightness(rgb).enhance(.72)
    panza.paste(rgb, (round((sx0 - x0) / REZ), round((y1 - sy1) / REZ)), alfa)
    return panza, x0, y1


def main():
    panza, X0, Y1 = lipeste()
    W, H = panza.size
    (la0, lo0), (la1, lo1) = json.loads((HARTA / "relief.json").read_text())["colturi"]
    n = 0
    for z in ZOOM:
        latura = 2 * R / 2 ** z
        tx0 = int((merc(la0, lo0)[0] + R) // latura)
        tx1 = int((merc(la1, lo1)[0] + R) // latura)
        ty0 = int((R - merc(la1, lo1)[1]) // latura)
        ty1 = int((R - merc(la0, lo0)[1]) // latura)
        for tx in range(tx0, tx1 + 1):
            for ty in range(ty0, ty1 + 1):
                mx, my = -R + tx * latura, R - ty * latura          # colțul din stânga sus al dalei
                px, py = (mx - X0) / REZ, (Y1 - my) / REZ
                s = latura / REZ
                dala = panza.transform((256, 256), Image.EXTENT, (px, py, px + s, py + s), Image.BILINEAR,
                                       fillcolor=(8, 9, 10))
                d = HARTA / "dale" / str(z) / str(tx)
                d.mkdir(parents=True, exist_ok=True)
                dala.save(d / f"{ty}.webp", quality=78, method=4)
                n += 1
    print(n, "dale scrise în", HARTA / "dale")


if __name__ == "__main__":
    main()
