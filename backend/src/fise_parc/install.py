import json,shutil,csv
from pathlib import Path
from PIL import Image,ImageStat
from shapely.geometry import shape,Polygon
from shapely.ops import unary_union
from pyproj import Transformer
R=Path('/home/user/solar-tracker');CACHE=R/'backend/date_brute/cache/imagini';CONT=R/'backend/date_brute/contururi'
CONT.mkdir(parents=True,exist_ok=True)
M='modelul MWitness (Random Forest pe pixeli Sentinel-2), verificat pe imagine'
MAN='trasat manual pe imaginea Sentinel-2'
GT='trasat manual (setul de validare)'
def gj(path):
    g=json.load(open(path));fs=g.get('features',[g]);return unary_union([shape(f['geometry']) for f in fs])
def cand(p,keep):
    return unary_union([shape(f['geometry']) for f in json.load(open(f'/home/user/cand/{p}.geojson'))['features'] if f['properties']['i'] in keep])
def gr4north():
    t=Transformer.from_crs(4326,32635,always_xy=True);inv=Transformer.from_crs(32635,4326,always_xy=True)
    cx,cy=t.transform(25.9736,44.0915);x0,y1=cx-1750,cy+1750
    return Polygon([inv.transform(x0+x*5,y1-y*5) for x,y in [(200,215),(535,205),(535,322),(200,318)]])
F='/home/user/final'
def stages(gol=None,san=None,pan=None,gata=None):
    def f(l):
        if gata and l>=gata: return 'gata'
        if pan and l>=pan: return 'panouri'
        if san and l>=san: return 'santier'
        return 'teren_gol'
    return f
TOT=stages(gata='2000-01')
gtst=lambda pid:{c['luna']:c['stadiu'] for c in json.load(open(R/f'backend/web/app/json/imagini/{pid}.json'))['cadre']}
PAGES={
 'AB-001':dict(b='AB-001',c=gj(f'{F}/AB-001.geojson'),src=M,gt='AB-001'),
 'AG-001':dict(b='AG-001',c=gj(f'{F}/AG-001.geojson'),src=M,st=TOT),
 'BH-001':dict(b='BH-001',c=gj(f'{F}/BH-001.geojson'),src=M,st=TOT),
 'BV-001':dict(b='BV-001',c=gj(f'{F}/BV-001.geojson'),src=M,st=TOT),
 'BZ-001':dict(b='BZ-X',c=gj(f'{F}/BZ-001.geojson'),src=M,st=stages(san='2025-03',pan='2025-06',gata='2025-09'),vec=[('Stâlpu 2',gj(R/'validare/proiecte_cartate/BZ-002.geojson'))]),
 'BZ-002':dict(b='BZ-X',c=gj(R/'validare/proiecte_cartate/BZ-002.geojson'),src=GT,gt='BZ-002',vec=[('Stâlpu 1',gj(f'{F}/BZ-001.geojson'))]),
 'DB-003':dict(b='DB-003',c=gj(f'{F}/DB-003.geojson'),src=MAN+' (modelul nu are încă ce să vadă: terenul abia e pregătit)',st=stages(san='2026-06')),
 'GR-001':dict(b='GR-001',c=gj(f'{F}/GR-001.geojson'),src=MAN+' (modelul a prins doar o parte din parc)',st=stages(san='2024-07',pan='2025-01',gata='2025-07')),
 'GR-002':dict(b='GR-002',c=gj(f'{F}/GR-002.geojson'),src=M,st=stages(san='2024-06',pan='2025-03',gata='2025-07')),
 'GR-004':dict(b='GR-004',c=cand('GR-004',[0,4]),src=M,st=TOT,vec=[('parc vecin, construit 2024–2026',gr4north())]),
 'MS-001':dict(b='MS-X',c=gj(f'{F}/MS-X.geojson'),src=M+'; Glodeni I și II sunt lipite, conturul le cuprinde pe amândouă, iar etapele sunt pentru tot ansamblul',st=stages(san='2024-01',pan='2025-01',gata='2025-07')),
 'MS-002':dict(b='MS-X',c=gj(f'{F}/MS-X.geojson'),src=M+'; Glodeni I și II sunt lipite, conturul le cuprinde pe amândouă, iar etapele sunt pentru tot ansamblul',st=stages(san='2024-01',pan='2025-01',gata='2025-07')),
 'OT-001':dict(b='OT-001',c=gj(f'{F}/OT-001.geojson'),src=M,st=stages(san='2024-07',pan='2025-03',gata='2025-10')),
 'PH-001':dict(b='PH-001',c=gj(f'{F}/PH-001.geojson'),src=M,st=stages(san='2024-09',pan='2024-11',gata='2026-01')),
 'SJ-001':dict(b='SJ-001',c=gj(f'{F}/SJ-001.geojson'),src=M,st=stages(san='2024-03',pan='2025-06',gata='2026-05')),
 'SM-001':dict(b='SM-001',c=gj(f'{F}/SM-001.geojson'),src=M,st=stages(san='2024-01',pan='2024-10',gata='2025-08')),
}
out={}
for pid,cfg in PAGES.items():
    B=Path('/home/user/build')/cfg['b'];d=json.load(open(B/'index.json'))
    tr=Transformer.from_crs(4326,d['epsg'],always_xy=True);bb=d['bbox'];s=d['px']/d['latura_m']
    pix=lambda g:[[[round((x-bb[0])*s,1),round((bb[3]-y)*s,1)] for x,y in (tr.transform(lo,la) for lo,la in p.exterior.coords)] for p in getattr(g,'geoms',[g])]
    D=CACHE/pid
    if D.exists(): shutil.rmtree(D)
    D.mkdir(parents=True)
    cadre=[];gt=gtst(cfg['gt']) if 'gt' in cfg else None
    for c in d['cadre']:
        im=Image.open(B/c['fisier']).convert('RGB');m=ImageStat.Stat(im).mean
        if min(m)>235 or max(m)<12 or c['data'] in ('2026-11-01','2026-12-01') and pid in ('SM-001','SJ-001'): continue   # cadru gol / alb / cu nori
        if gt is not None:
            if c['luna'] not in gt: continue
            st=gt[c['luna']]
        else: st=cfg['st'](c['luna'])
        shutil.copy(B/c['fisier'],D/c['fisier'])
        cadre.append({k:c[k] for k in ('luna','data','id_imagine','fisier','inutilizabil')}|{'stadiu':st})
    meta={'parc_id':pid,'tile':d['tile'],'latura_m':d['latura_m'],'px':d['px'],'bbox':[round(v,1) for v in bb],'contur':pix(cfg['c']),
          'contur_sursa':cfg['src'],'tip':'adevar' if gt is not None else 'model','cadre':cadre,'sursa':d['sursa']}
    if cfg.get('vec'):
        meta['vecini']=[{'nume':n,'contur':pix(g),'eticheta':[round(v,1) for v in ((lambda q:((tr.transform(q.x,q.y)[0]-bb[0])*s,(bb[3]-tr.transform(q.x,q.y)[1])*s))(g.representative_point()))]} for n,g in cfg['vec']]
    json.dump(meta,open(D/'index.json','w'),ensure_ascii=False)
    json.dump({"type":"FeatureCollection","features":[{"type":"Feature","properties":{"parc_id":pid,"sursa":cfg['src']},"geometry":json.loads(json.dumps(cfg['c'].__geo_interface__))}]},open(CONT/f'{pid}.geojson','w'),ensure_ascii=False)
    print(pid,len(cadre),cadre[0]['luna'],cadre[-1]['luna'],cadre[-1]['stadiu'])
