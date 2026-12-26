"""Areas infantry can sit in, drawn like the ones of vanilla maps: few corners (about 7), long straight edges.
Small sites are rectangles along their paved ground; towns share straight edges, their rim is simple."""
import re,numpy as np,cv2
from scipy import ndimage as nd
from layout import poly,PX
from shapely.geometry import Polygon,Point,MultiPoint
from shapely.ops import unary_union
from shapely import STRtree,concave_hull
from scipy.spatial import cKDTree
PAD=re.compile(r'trottoir|goudron|cour_paves|marquage_sol|muret|parking|citerne|raffin|voiture|camion|generateur|dalle')
def big(g): return max(getattr(g,'geoms',[g]),key=lambda q:q.area)
def rnd(p,r,k=4): # round inner and outer corners
    a=p.buffer(r,quad_segs=k).buffer(-2*r,quad_segs=k).buffer(r,quad_segs=k); return big(a) if not a.is_empty and big(a).area>.6*p.area else p
def simple(s,h,rect,n=9):
    '''few corners, every house inside; a rectangle when that fits well enough'''
    s=Polygon(s.exterior); r=s.minimum_rotated_rectangle
    if s.area>rect*r.area: return r
    inn=lambda q:all(q.contains(Point(*x)) for x in h); best=s; t=300.
    while t<9000:
        q=s.simplify(t); q=q if q.is_valid else q.buffer(0)
        if q.geom_type!='Polygon' or q.is_empty: break
        k=0
        while not inn(q) and k<6: q=big(q.buffer(350,join_style='mitre')); k+=1
        if inn(q) and len(q.exterior.coords)<=len(best.exterior.coords): best=q
        if len(best.exterior.coords)<=n+1: break
        t*=1.25
    return best
def slim(p,n=34):
    p=Polygon(p.exterior); t=150.
    q=p.simplify(t)
    while len(q.exterior.coords)>n: t*=1.3; q=p.simplify(t)
    return q if q.is_valid else q.buffer(0)
def smooth(B,objs,town,say=print,R=2600.,reach=5200.,tol=9,room=5000.): # room: free ground around a single site, so that the wide white line lies outside of its houses
    P=[Polygon(p) for p,_ in B]; out=[None]*len(B); pad=np.array([(x,y) for n,x,y in objs if PAD.search(n)]); tr=STRtree([Point(*q) for q in pad]); kd=cKDTree(pad); dense=np.array([len(x)>=5 for x in kd.query_ball_point(pad,1500)]) # paved ground, not a lonely stone
    solo=[i for i in range(len(B)) if not town[i]]; lock=unary_union([P[i] for i in range(len(B)) if town[i]]) if any(town) else Polygon()
    for i in solo:
        h=np.asarray(B[i][1]); H=unary_union([Point(*q).buffer(R) for q in h]); near=P[i].buffer(7000).intersection(H.buffer(reach)); idx=[j for j in tr.query(near) if near.contains(Point(*pad[j])) and dense[j]]
        c=np.concatenate([h+np.array(d)*1500 for d in((-1,-1),(1,-1),(1,1),(-1,1))]+[pad[idx]]); m=len(idx)>60; s=concave_hull(MultiPoint(c),ratio=.45 if m else .8).buffer(700,join_style='mitre'); s=big(s.buffer(6000,join_style='mitre').buffer(-6000,join_style='mitre')); s=simple(s,h,.74).buffer(room-700,join_style='mitre')
        for j in range(len(B)):
            if j!=i: s=s.difference((out[j] if out[j] is not None else P[j]).buffer(60))
        out[i]=slim(big(s))
    # towns: connected groups of blocks
    left={i for i in range(len(B)) if town[i]}
    while left:
        g=[left.pop()]
        for a in g:
            for b in list(left):
                if P[a].distance(P[b])<400: left.discard(b); g.append(b)
        U=big(unary_union([P[a].buffer(30) for a in g]).buffer(-30)); S=big(U.buffer(16000).buffer(-16000)); hs=np.concatenate([np.asarray(B[a][1]) for a in g]); S=simple(S,hs,9,12)
        for a in solo: S=S.difference(out[a].buffer(60))
        S=big(S); x0,y0,x1,y1=S.union(U).bounds; x0,y0=int(x0/PX)-8,int(y0/PX)-8; W_,H_=int(x1/PX)-x0+16,int(y1/PX)-y0+16; ras=lambda q:cv2.fillPoly(np.zeros((H_,W_),np.uint8),[np.round(np.array(q.exterior.coords)/PX-[x0,y0]).astype(np.int32)],1); L=np.zeros((H_,W_),int)
        for k,a in enumerate(g): L[ras(P[a])>0]=k+1
        _,(ii,jj)=nd.distance_transform_edt(L==0,return_indices=True); L=np.where(ras(S)>0,L[ii,jj],0); q=poly([L==k+1 for k in range(len(g))],x0,y0,tol)
        if len(q)!=len(g): raise ValueError('a town block got lost')
        for a in g: # poly keeps the order only when nothing is dropped: match by overlap
            k=max(range(len(q)),key=lambda k:q[k].intersection(P[a]).area); out[a]=q[k]
    R_=[]; lost=0
    for i,(p,h) in enumerate(B):
        q=out[i].buffer(20); k=[x for x in h if q.contains(Point(*x))]; lost+=len(h)-len(k); R_.append((np.array(out[i].exterior.coords)[:-1],np.array(k).reshape(-1,2)))
    ov=sum(out[i].intersection(out[j]).area for i in range(len(B)) for j in range(i) if out[i].intersects(out[j]))
    say('areas',len(B),'single sites',len(solo),'houses lost',lost,'overlap m2',round(ov/1e4),'corners max',max(len(p) for p,_ in R_)); return R_
