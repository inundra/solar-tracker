"""candidate panel components from the RF (vote over 4 leaf-on 2026 scenes), wide search, for visual selection"""
import sys,json,pickle
sys.path.insert(0,'/home/user/scripts'); from rfcommon import *
from pyproj import Transformer
from scipy import ndimage as nd
from rasterio import features
from shapely.geometry import shape,mapping
from shapely.ops import unary_union
import shapely
from PIL import Image,ImageDraw
pid,lat,lon,size,tile=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),sys.argv[5]
clf=pickle.load(open('/home/user/rf/rf.pkl','rb'))
epsg=32600+int(tile[:2]); tr=Transformer.from_crs(4326,epsg,always_xy=True); inv=Transformer.from_crs(epsg,4326,always_xy=True)
cx,cy=tr.transform(lon,lat); bb=(cx-size/2,cy-size/2,cx+size/2,cy+size/2); n=int(size/10)
votes=np.zeros((n,n));obs=np.zeros((n,n));used=[];rgb=None
for m in ['2026-05','2026-06','2026-04','2026-07','2026-08','2026-09','2025-06','2025-07']:
    an,l=m.split('-')
    for pr in sorted(scenes(tile,int(an),int(l)),key=cc)[:3]:
        try: F,bad,r=stack(pr,bb,n,epsg)
        except Exception: continue
        if bad.mean()>0.05: continue
        c=clf.predict(F.reshape(-1,F.shape[2])).reshape(n,n)
        votes+=(c==0)&~bad; obs+=~bad; used.append(m)
        if rgb is None: rgb=np.dstack([F[...,2],F[...,1],F[...,0]])
        break
    if len(used)>=4: break
mask=(obs>0)&(votes/np.maximum(obs,1)>=0.5)
mask=nd.binary_opening(mask,iterations=1); mask=nd.binary_closing(mask,iterations=2); mask=nd.binary_fill_holes(mask)
T=rasterio.transform.from_bounds(*bb,n,n)
geoms=[shape(g) for g,v in features.shapes(mask.astype(np.uint8),mask=mask,transform=T)]
u=unary_union(geoms).buffer(20).buffer(-20).simplify(8)
parts=[g for g in getattr(u,'geoms',[u]) if g.area>15000]
fc={"type":"FeatureCollection","features":[]}
im=Image.fromarray((np.clip(rgb/0.25,0,1)**0.8*255).astype(np.uint8)).resize((900,900));s=900/n;dr=ImageDraw.Draw(im)
for i,g in enumerate(parts):
    fc["features"].append({"type":"Feature","properties":{"i":i,"ha":round(g.area/1e4,1)},"geometry":mapping(shapely.ops.transform(lambda x,y: inv.transform(x,y),g))})
    pts=[((x-bb[0])/10*s,(bb[3]-y)/10*s) for x,y in g.exterior.coords];dr.line(pts,fill=(0,255,255),width=2)
    p=g.representative_point();dr.text(((p.x-bb[0])/10*s,(bb[3]-p.y)/10*s),str(i),fill=(255,255,0))
dr.ellipse([450-6,450-6,456,456],outline=(255,0,0),width=2)
dr.text((4,4),f"{pid} {size}m {used}",fill=(255,255,255))
Path('/home/user/cand').mkdir(exist_ok=True)
json.dump(fc,open(f'/home/user/cand/{pid}.geojson','w'));im.save(f'/home/user/cand/{pid}.png')
print(pid,used,[(f["properties"]["i"],f["properties"]["ha"]) for f in fc["features"]])
