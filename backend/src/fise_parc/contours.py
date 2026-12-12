import json
from shapely.geometry import shape,mapping,Polygon
from shapely.ops import unary_union,transform
from pyproj import Transformer
O='/home/user/final'
def cand(p,keep):
    fs=json.load(open(f'/home/user/cand/{p}.geojson'))['features']
    return unary_union([shape(f['geometry']) for f in fs if f['properties']['i'] in keep])
def save(p,g,src):
    json.dump({"type":"FeatureCollection","features":[{"type":"Feature","properties":{"parc_id":p,"sursa":src},"geometry":mapping(g)}]},open(f'{O}/{p}.geojson','w'))
M='modelul MWitness (Random Forest pe pixeli Sentinel-2), verificat pe imagine'
for p,k in {'AB-001':[0,3,4],'AG-001':[0,1],'BH-001':[0,1,2],'BV-001':[0,1],'GR-002':[0],'MS-X':[2,3,4,5,6],'OT-001':[0],'PH-001':[0,1],'SJ-001':[3,5,6,7],'SM-001':[0]}.items():
    save(p,cand(p,k),M)
def manual(p,lat,lon,size,tile,pts,mpp):
    ep=32600+int(tile[:2]);t=Transformer.from_crs(4326,ep,always_xy=True);inv=Transformer.from_crs(ep,4326,always_xy=True)
    cx,cy=t.transform(lon,lat);x0,y1=cx-size/2,cy+size/2
    g=Polygon([inv.transform(x0+x*mpp,y1-y*mpp) for x,y in pts]);return g
MAN='trasat manual pe imaginea Sentinel-2 (modelul a prins doar o parte din parc)'
save('GR-001',manual('GR-001',44.2255,25.89382,4200,'35TMJ',[(155,295),(225,262),(330,258),(430,262),(530,290),(525,330),(490,370),(470,420),(420,445),(320,430),(255,410),(255,355),(155,355)],6),MAN)
save('GR-004',manual('GR-004',44.0915,25.9736,3500,'35TMJ',[(200,215),(535,205),(535,330),(520,345),(520,450),(330,450),(310,420),(160,405),(160,320),(200,300)],5),MAN)
g=json.load(open('/home/user/build/DB-003-manual.geojson'));gg=shape(g['features'][0]['geometry'] if 'features' in g else g['geometry'])
save('DB-003',gg,'trasat manual pe imaginea Sentinel-2')
# BZ: componenta mare din prima rulare (pixeli) minus Stâlpu 2 = Stâlpu 1
d=json.load(open('/home/user/build/BZ-X/index.json'));b=d['bbox'];s=d['latura_m']/d['px'];inv=Transformer.from_crs(d['epsg'],4326,always_xy=True)
big=Polygon([inv.transform(b[0]+x*s,b[3]-y*s) for x,y in d['contur'][2]])
bz2=unary_union([shape(f['geometry']) for f in json.load(open('validare/proiecte_cartate/BZ-002.geojson'))['features']])
tr=Transformer.from_crs(4326,d['epsg'],always_xy=True)
bigm=transform(tr.transform,big);bz2m=transform(tr.transform,bz2)
bz1m=bigm.difference(bz2m.buffer(30));bz1m=max(getattr(bz1m,'geoms',[bz1m]),key=lambda g:g.area)
bz1=transform(inv.transform,bz1m)
print('BZ-001 ha',round(bz1m.area/1e4,1),'BZ-002 ha',round(bz2m.area/1e4,1))
save('BZ-001',bz1,M)
save('BZ-X',unary_union([bz1,bz2]),M)
for p in ['GR-001','GR-004','AG-001','SJ-001','MS-X']:
    g=shape(json.load(open(f'{O}/{p}.geojson'))['features'][0]['geometry']);print(p,round(transform(Transformer.from_crs(4326,3844,always_xy=True).transform,g).area/1e4,1))
