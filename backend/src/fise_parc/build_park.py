"""Fișă ca Văcărești pentru un parc: contur din modelul RF + o imagine pe lună 2024-2026 cu etapa dată de model.
usage: build_park.py ID lat lon search_m tile [contur_geojson_existent]"""
import sys,json,pickle,io
sys.path.insert(0,'/home/user/scripts'); from rfcommon import *
from pyproj import Transformer
from scipy import ndimage as nd
from rasterio import features
from shapely.geometry import shape,mapping
from shapely.ops import unary_union
import shapely
from PIL import Image
pid,lat,lon,size,tile=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),sys.argv[5]
given=sys.argv[6] if len(sys.argv)>6 and sys.argv[6]!='-' else None
OUT=Path('/home/user/build')/pid; OUT.mkdir(parents=True,exist_ok=True)
clf=pickle.load(open('/home/user/rf/rf.pkl','rb'))
epsg=32600+int(tile[:2]); tr=Transformer.from_crs(4326,epsg,always_xy=True); inv=Transformer.from_crs(epsg,4326,always_xy=True)
def months_desc():
    return [f"{y}-{m:02d}" for y in (2026,2025,2024) for m in range(12,0,-1)]
# 1. contur
if given:
    g=json.load(open(given)); gs=[shape(f['geometry']) for f in g.get('features',[g])]
    u=unary_union([shapely.ops.transform(lambda x,y: tr.transform(x,y),s) for s in gs]); used=['contur existent']
else:
    cx,cy=tr.transform(lon,lat); bb=(cx-size/2,cy-size/2,cx+size/2,cy+size/2); n=int(size/10)
    votes=np.zeros((n,n));obs=np.zeros((n,n));used=[]
    for m in ['2026-09','2026-08','2026-07','2026-06','2026-10','2026-05','2026-04']:
        an,l=m.split('-')
        for pr in sorted(scenes(tile,int(an),int(l)),key=cc)[:3]:
            try: F,bad,r=stack(pr,bb,n,epsg)
            except Exception: continue
            if bad.mean()>0.05: continue
            c=clf.predict(F.reshape(-1,F.shape[2])).reshape(n,n)
            votes+=(c==0)&~bad; obs+=~bad; used.append(pr.rstrip('/').rsplit('/',1)[1]); break
        if len(used)>=3: break
    mask=(obs>0)&(votes/np.maximum(obs,1)>=0.5)
    mask=nd.binary_opening(mask,iterations=1); mask=nd.binary_closing(mask,iterations=2); mask=nd.binary_fill_holes(mask)
    lab,k=nd.label(mask); keep=np.zeros_like(mask)
    for i in range(1,k+1):
        comp=lab==i
        if comp.sum()<150: continue
        cy_,cx_=nd.center_of_mass(comp)
        if np.hypot(cy_-n/2,cx_-n/2)*10 < size*0.40: keep|=comp
    T=rasterio.transform.from_bounds(*bb,n,n)
    geoms=[shape(g) for g,v in features.shapes(keep.astype(np.uint8),mask=keep,transform=T)]
    u=unary_union(geoms).buffer(20).buffer(-20).simplify(8)
    u=unary_union([g for g in getattr(u,'geoms',[u]) if g.area>15000])
if u.is_empty: print(pid,'FARA CONTUR'); sys.exit(1)
# 2. decupaj
cropg=sys.argv[7] if len(sys.argv)>7 else None
b=unary_union([u]+[shapely.ops.transform(lambda x,y: tr.transform(x,y),shape(f['geometry'])) for f in json.load(open(cropg))['features']]).bounds if cropg else u.bounds; ccx,ccy=(b[0]+b[2])/2,(b[1]+b[3])/2
lat_m=max(b[2]-b[0],b[3]-b[1])+700; lat_m=max(1600,round(lat_m/20)*20); n=int(lat_m/10)
bb=(ccx-lat_m/2,ccy-lat_m/2,ccx+lat_m/2,ccy+lat_m/2)
T=rasterio.transform.from_bounds(*bb,n,n)
inside=features.rasterize([u],out_shape=(n,n),transform=T).astype(bool)
contur=[[[round((x-bb[0])/10,1),round((bb[3]-y)/10,1)] for x,y in p.exterior.coords] for p in getattr(u,'geoms',[u])]
# 3. lunar
rows=[]
def one(m):
    an,l=m.split('-')
    try: cand=sorted(scenes(tile,int(an),int(l)),key=cc)[:4]
    except Exception: return None
    best=None
    for pr in cand:
        try: F,bad,r=stack(pr,bb,n,epsg)
        except Exception: continue
        bi=bad[inside].mean()
        if best is None or bi<best[1]: best=(pr,bi,F,bad)
        if bi<0.01: break
    if not best or best[1]>0.05: return None
    pr,bi,F,bad=best
    c=clf.predict(F.reshape(-1,F.shape[2])).reshape(n,n); ok=inside&~bad
    with rasterio.open(f"{B}/{pr}TCI.tif") as s:
        rgb=s.read(window=from_bounds(*bb,transform=s.transform),boundless=True,fill_value=0,out_shape=(3,n,n))
    rgb=np.moveaxis(rgb,0,-1).astype(np.float32)
    v=np.clip(rgb*1.35,0,255)**0.92*(255/255**0.92)
    nume=pr.rstrip('/').rsplit('/',1)[1]; data=nume.split('_')[2]; d=f"{data[:4]}-{data[4:6]}-{data[6:]}"
    Image.fromarray(v.astype(np.uint8)).save(OUT/f"{d}.jpg",quality=86,optimize=True)
    return {"luna":m,"data":d,"id_imagine":nume,"fisier":f"{d}.jpg","inutilizabil":round(float(bad.mean()),3),
            "panou":float((c[ok]==0).mean()),"gol":float((c[ok]==1).mean())}
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(6) as ex: res=[x for x in ex.map(one,sorted(months_desc())) if x]
# 4. etape (fără întoarceri)
vara=lambda x:4<=int(x['luna'][5:])<=10
lv=[x for x in res if vara(x)]
P=np.median([x['panou'] for x in lv[-3:]]) if lv else 0
gata=next((i for i,x in enumerate(res) if vara(x) and x['panou']>=0.8*P and P>0.3),None)
pan=next((i for i,x in enumerate(res) if vara(x) and x['panou']>=0.15*P and P>0.3),None)
san=next((i for i,x in enumerate(res) if vara(x) and (x['gol']>=0.35 or x['panou']>=0.06)),None)
for i,x in enumerate(res):
    x['stadiu']=('gata' if gata is not None and i>=gata else 'panouri' if pan is not None and i>=pan else
                 'santier' if san is not None and i>=san else 'teren_gol')
w=shapely.ops.transform(lambda x,y: inv.transform(x,y),u)
json.dump({"type":"FeatureCollection","features":[{"type":"Feature","properties":{"parc_id":pid,"sursa":"modelul MWitness" if not given else "contur existent","scene":used,"suprafata_ha":round(u.area/1e4,1)},"geometry":mapping(w)}]},open(OUT/'contur.geojson','w'))
meta={"parc_id":pid,"tile":tile,"latura_m":lat_m,"px":n,"contur":contur,"tip":"model","bbox":bb,"epsg":epsg,
      "cadre":[{k:x[k] for k in ("luna","data","stadiu","id_imagine","fisier","inutilizabil")}|{"panou":round(x['panou'],3),"gol":round(x['gol'],3)} for x in res],
      "sursa":"Copernicus Sentinel-2 L2A (ESA), arhiva COG de pe AWS (Element 84)"}
json.dump(meta,open(OUT/'index.json','w'),ensure_ascii=False,indent=1)
print(pid,round(u.area/1e4,1),'ha',lat_m,'m',len(res),'luni',' '.join(f"{x['luna'][2:]}:{x['stadiu'][:2]}:{x['panou']:.2f}" for x in res))
