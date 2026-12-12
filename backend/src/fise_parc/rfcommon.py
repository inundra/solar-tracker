import os,json,urllib.request,xml.etree.ElementTree as ET
from pathlib import Path
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN","EMPTY_DIR");os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS",".tif")
os.environ.setdefault("CURL_CA_BUNDLE",str(Path.home()/".ccr"/"ca-bundle.crt"))
import numpy as np,rasterio
from rasterio.windows import from_bounds
B="https://sentinel-cogs.s3.us-west-2.amazonaws.com";P="sentinel-s2-l2a-cogs"
NS="{http://s3.amazonaws.com/doc/2006-03-01/}"
BANDS=["B02","B03","B04","B08","B11","B12"]
def scenes(tile,an,l):
    z,b,q=tile[:2],tile[2],tile[3:]
    x=ET.fromstring(urllib.request.urlopen(f"{B}/?list-type=2&delimiter=/&prefix={P}/{int(z)}/{b}/{q}/{an}/{l}/",timeout=60).read())
    return [p.text for p in x.findall(f"{NS}CommonPrefixes/{NS}Prefix")]
def cc(pr):
    n=pr.rstrip('/').rsplit('/',1)[1]
    try: return float(json.load(urllib.request.urlopen(f"{B}/{pr}{n}.json",timeout=60))["properties"].get("eo:cloud_cover",100))
    except Exception: return 100
def read(pr,b,bb,n,epsg):
    with rasterio.open(f"{B}/{pr}{b}.tif") as s:
        if s.crs.to_epsg()!=epsg: raise ValueError("crs")
        return s.read(1,window=from_bounds(*bb,transform=s.transform),boundless=True,fill_value=0,out_shape=(n,n),resampling=rasterio.enums.Resampling.nearest).astype(float)
def stack(pr,bb,n,epsg):
    """features as in pipeline/src/s2.py: B2 B3 B4 B8 B11 B12 + ndvi ndbi bsi; reflectance with the -1000 offset removed"""
    raw={b:read(pr,b,bb,n,epsg) for b in BANDS}
    nodata=raw["B02"]==0
    r={b:np.clip(raw[b]-1000,0,None)/10000 for b in BANDS}
    nd=lambda a,c:(a-c)/(a+c+1e-9)
    bsi=((r["B11"]+r["B04"])-(r["B08"]+r["B02"]))/((r["B11"]+r["B04"])+(r["B08"]+r["B02"])+1e-9)
    f=np.dstack([r[b] for b in BANDS]+[nd(r["B08"],r["B04"]),nd(r["B11"],r["B08"]),bsi])
    scl=read(pr,"SCL",bb,n,epsg)
    bad=nodata|np.isin(scl,[0,1,3,8,9,10,11])
    return f,bad,r
