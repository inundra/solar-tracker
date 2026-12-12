import sys,json,glob,collections,pickle
sys.path.insert(0,'/home/user/scripts'); from rfcommon import *
from pyproj import Transformer
from sklearn.ensemble import RandomForestClassifier
CL=["panel","bare","vegetation","other"]
X=[];Y=[];S=[]
for f in sorted(glob.glob('/home/user/solar-tracker/pipeline/labels/*.geojson')):
    site=Path(f).stem
    if site=='osm_parks': continue
    feats=json.load(open(f))['features']
    by=collections.defaultdict(list)
    for x in feats: by[x['properties']['image_id']].append(x)
    for iid,pts in by.items():
        date=iid[:8]; tile=iid.rsplit('_T',1)[1]; epsg=32600+int(tile[:2])
        cand=[p for p in scenes(tile,int(date[:4]),int(date[4:6])) if f"_{tile}_{date}_" in p]
        if not cand: print('no scene',site,iid); continue
        tr=Transformer.from_crs(4326,epsg,always_xy=True)
        xy=[tr.transform(*p['geometry']['coordinates']) for p in pts]
        xs,ys=zip(*xy); bb=(min(xs)-50,min(ys)-50,max(xs)+50,max(ys)+50)
        w=max(bb[2]-bb[0],bb[3]-bb[1]); bb=(bb[0],bb[1],bb[0]+w,bb[1]+w); n=int(w/10)
        try: F,bad,_=stack(cand[0],bb,n,epsg)
        except Exception as e: print('err',site,iid,e); continue
        for (x,y),p in zip(xy,pts):
            c=int((x-bb[0])/10); r=int((bb[3]-y)/10)
            if 0<=r<n and 0<=c<n and not bad[r,c]:
                X.append(F[r,c]);Y.append(CL.index(p['properties']['class']));S.append(site)
    print(site,len(X),flush=True)
X=np.array(X);Y=np.array(Y);S=np.array(S)
# leave-one-park-out accuracy on the panel class (parks that have panel labels)
for s in sorted(set(S)):
    m=S==s
    if m.sum()==0: continue
    clf=RandomForestClassifier(200,random_state=42,n_jobs=-1).fit(X[~m],Y[~m]); pr=clf.predict(X[m])
    ip=Y[m]==0
    print(s,'acc',round((pr==Y[m]).mean(),3),'panel recall',round((pr[ip]==0).mean(),3) if ip.any() else '-', 'panel precision', round((Y[m][pr==0]==0).mean(),3) if (pr==0).any() else '-')
clf=RandomForestClassifier(200,random_state=42,n_jobs=-1).fit(X,Y)
pickle.dump(clf,open('/home/user/rf/rf.pkl','wb')); print('n',len(Y),collections.Counter(Y.tolist()))
