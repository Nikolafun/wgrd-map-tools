"""Scenario of an EE multiplayer map -> a Red Dragon scenario.
A vanilla RD scenario with the same number of zones and starting points is the base (its rules, AI and item list stay);
zones, places, points and building areas come from the EE scenario and the EE map.
EE alliance 1 -> RD 0, EE alliance 2 -> RD 1. y grows downwards; the position of an arrow is its tip, it points along Rotation."""
import struct,re,hashlib,uuid,numpy as np
from collections import defaultdict
from shapely.geometry import Polygon,Point
from fmt import U,N,areas,geo,kdt,ndf_edit
import area
P_=struct.pack
class Items:
    '''the game design items of a scenario: kind, name, place, rotation and extra values'''
    def __init__(s,ndf):
        n=s.n=N(ndf); s.L=[]
        for i,(c,o) in enumerate(n.O):
            o=dict(o)
            if 'Position' not in o or str(o.get('AddOn'))[0]!='#': continue
            j=int(o['AddOn'][1:]); a=dict(n.O[j][1]); p=U('<3f',bytes.fromhex(o['Position']),0); s.L.append(dict(i=i,j=j,kind=n.O[j][0].replace('TGameDesignAddOn_',''),name=a.get('Name'),xy=np.array(p[:2],float),z=p[2],rot=o.get('Rotation') or 0.,scale=U('<3f',bytes.fromhex(o['Scale']),0) if 'Scale' in o else None,ex=a))
    def of(s,k): return [x for x in s.L if x['kind']==k]
def zones_of(b):
    L,q=areas(b); R=[]
    for i,nm,ctr,bd in L[1]:
        sb,br,ln,V,T,r=geo(bd); R.append((i,nm,Polygon(V[ln[0]+ln[1]:ln[0]+2*ln[1],:2]).buffer(0)))
    return R
def ndf_of(b): L,q=areas(b); n,=U('<I',b,q); return b[q+4:q+4+n]
def rebuild(ndf,ch):
    '''ch: object number -> {property: bytes of the new value with its type}; missing properties are put after Position'''
    n=N(ndf); r=n.r; p,z=n.T[b'OBJE']; base=p; pr=n.P
    def obj(c):
        out=bytearray(); p=0; k=0
        while p<len(c):
            out+=c[p:p+4]; p+=4; w=dict(ch.get(k,{}))
            while U('<I',c,p)[0]!=0xABABABAB:
                nm=pr[U('<I',c,p)[0]]; _,e=n.val(base+p+4); e-=base; out+=c[p:p+4]+(w.pop(nm) if nm in w else c[p+4:e]); p=e
                if nm=='Position':
                    for q in ('Rotation',):
                        if q in w and not has(k,q): out+=P_('<I',pr.index(q))+w.pop(q)
            if w: raise ValueError('object %d has no %s'%(k,list(w)))
            out+=c[p:p+4]; p+=4; k+=1
        return bytes(out)
    has=lambda k,q:q in dict(n.O[k][1]); return ndf_edit(ndf,obj=obj)
def pair(D,E): # nearest in relative place
    f=lambda A:(np.array(A)-np.mean(A,0))/(np.ptp(np.array(A),0).max()+1); from scipy.optimize import linear_sum_assignment as l
    a,b=f(D),f(E); return l(((a[:,None]-b[None])**2).sum(2))[1]
def raw_areas(b): # the lists as bytes, each with its count
    p=28+12; assert b[p:p+4]==b'AREA'; _,n,k=U('<III',b,p+4); q=p+16; e=q+n-4; R=[]
    for _ in range(k):
        s0=q; c,=U('<I',b,q); q+=4
        for _ in range(c): q=b.index(b'AREAEND0',q)+8
        R.append(b[s0:q])
    if q!=e: raise ValueError('area lists end at %d, not %d'%(q,e))
    return R,e
class World:
    '''heights and places where a unit can stand'''
    def __init__(s,H,S,zmesh,houses,top=43000.):
        from zones import Zones; import cv2; from scipy import ndimage as nd
        s.H=H.astype(float)*top/65535; s.S=S; Sx,Sy=s.xy=S if isinstance(S,tuple) else (S,S); n=1600; k=n/max(Sx,Sy); nx,ny=round(Sx*k),round(Sy*k); s.k=k; z=Zones(zmesh) if not isinstance(zmesh,Zones) else zmesh; m=np.zeros((ny,nx),np.uint8)
        for t in z.V[z.T[np.isin(z.T[:,3],(4,22,38,42,54)),:3]]: cv2.fillPoly(m,[np.round(t*k).astype(int)],1)
        for x,y in houses: cv2.circle(m,(int(x*k),int(y*k)),3,1,-1)
        m=cv2.dilate(m,np.ones((5,5),np.uint8)); s.bad=m>0; _,s.ij=nd.distance_transform_edt(s.bad,return_indices=True)
    def z(s,x,y):
        h,w=s.H.shape; c=np.clip(x/s.xy[0]*w-.5,0,w-1.001); r=np.clip(y/s.xy[1]*h-.5,0,h-1.001); i,j=int(r),int(c); f,g=r-i,c-j; H=s.H; return float((H[i,j]*(1-g)+H[i,j+1]*g)*(1-f)+(H[i+1,j]*(1-g)+H[i+1,j+1]*g)*f)
    def ok(s,p): i,j=int(p[1]*s.k),int(p[0]*s.k); return 0<=i<s.bad.shape[0] and 0<=j<s.bad.shape[1] and not s.bad[i,j]
CONQUEST=lambda v:1 if (v or 1)<4 else 2 # EE only has income values (1 to 8); RD's conquest maps count 1 or 2 per zone
def build(donor,ee,W,blocks,seed,log=print,value=lambda v:v or 1,keep=False):
    '''donor, ee: bytes of the two .scenario files; blocks: [(outline, houses)]; returns the new file and the triangles of both lookup files'''
    Dz,Ez=zones_of(donor),zones_of(ee); D,E=Items(ndf_of(donor)),Items(ndf_of(ee)); ecp=E.of('CommandPoints'); ins=lambda p,Z:next((k for k,(i,n,g) in enumerate(Z) if g.contains(Point(*p))),None)
    Ez=[z for z in Ez if any(z[2].contains(Point(*c['xy'])) for c in ecp)]; dcp=D.of('CommandPoints'); log('zones',len(Dz),len(Ez),'| start points',len(D.of('StartingPoint')),len(E.of('StartingPoint')))
    if len(Dz)!=len(Ez) or len(dcp)!=len(Dz): raise ValueError('the base scenario needs %d zones'%len(Ez))
    al=lambda x,d:(x['ex'].get('AllianceNum') or 0)-d; dsp={a:[x for x in D.of('StartingPoint') if al(x,0)==a] for a in(0,1)}; esp={a:[x for x in E.of('StartingPoint') if al(x,1)==a] for a in(0,1)}
    zone={}; SP={}; used=set()
    for a in(0,1):
        d,e=dsp[a],esp[a]
        if len(d)!=len(e): raise ValueError('starting points: %d and %d'%(len(d),len(e)))
        for x,k in zip(d,pair([x['xy'] for x in d],[x['xy'] for x in e])):
            SP[x['name']]=e[k]; near=lambda p,Z:ins(p,Z) if ins(p,Z) is not None else min(range(len(Z)),key=lambda q:Z[q][2].distance(Point(*p))); zd,ze=near(x['xy'],Dz),near(e[k]['xy'],Ez); assert zd not in zone and ze not in used; zone[zd]=ze; used.add(ze)
    rd=[k for k in range(len(Dz)) if k not in zone]; re_=[k for k in range(len(Ez)) if k not in used]; c=lambda g:g.centroid.coords[0]
    for a,b in zip(rd,pair([c(Dz[k][2]) for k in rd],[c(Ez[k][2]) for k in re_])): zone[a]=re_[b]
    S=W.S; ch=defaultdict(dict); put=[]; f5=lambda v:P_('<If',5,v); taken=[]; mid=np.mean([x['xy'] for a in(0,1) for x in esp[a]],0)
    def place(x,p,rot=None):
        p=np.array(p,float); ch[x['i']]['Position']=P_('<I3f',0xb,*p,W.z(*p))
        if rot is not None: ch[x['i']]['Rotation']=f5(float(rot))
        put.append((x['kind'],x['name'],p,rot if rot is not None else x['rot'],x['scale']))
    def shape(k): return Ez[zone[k]][2]
    from scipy.optimize import linear_sum_assignment as lsa
    near=lsa(np.array([[z[2].distance(Point(*x['xy'])) for z in Dz] for x in dcp]))[1] # some maps have a command point just outside of its zone
    for x,k in zip(dcp,near.tolist()):
        g=shape(k); e=next(q for q in ecp if g.contains(Point(*q['xy']))); place(x,e['xy']); ch[x['j']]['Points']=P_('<Ii',x_type(D.n,x['j'],'Points'),value(e['ex'].get('Points')))
    own=lambda x:min((q for a in(0,1) for q in dsp[a]),key=lambda q:np.hypot(*(q['xy']-x['xy'])))
    for a in(0,1):
        for x in dsp[a]: e=SP[x['name']]; place(x,e['xy'],np.arctan2(*(mid-e['xy'])[::-1])); taken.append(e['xy'])
    for x in D.of('StartingFOB')+D.of('StartingCommandUnit'):
        e=SP[own(x)['name']]; g=next(z[2] for z in Ez if z[2].distance(Point(*e['xy']))==min(q[2].distance(Point(*e['xy'])) for q in Ez)).buffer(-9000); st=13000.; r=np.arange(-14,15)*st; C=np.array([(u,v) for u in r for v in r])+e['xy']; C=C[np.argsort(np.hypot(*(C-e['xy']).T))]
        p=next(p for p in C if g.contains(Point(*p)) and W.ok(p) and all(np.hypot(*(p-t))>st*1.35 for t in taken)); taken.append(p); place(x,p,np.arctan2(*(mid-p)[::-1]))
    erl=E.of('ReinforcementLocation'); arrows={}
    for x in D.of('ReinforcementLocation'):
        e=SP[own(x)['name']]; g=min(Ez,key=lambda z:z[2].distance(Point(*e['xy'])))[2]; free=[q for q in erl if q['name'] not in arrows]; q=min(free,key=lambda q:g.distance(Point(*q['xy']))*4+np.hypot(*(q['xy']-e['xy']))); arrows[q['name']]=1
        d=np.array([np.cos(q['rot']),np.sin(q['rot'])]); p=q['xy'].copy(); k=0
        while not g.buffer(-3000).contains(Point(*p)) and k<60: p+=d*2000; k+=1
        if k==60: # it points past its zone: put it on the nearest place inside
            from shapely.ops import nearest_points; p=np.array(nearest_points(g.buffer(-3000),Point(*q['xy']))[0].coords[0]); log('arrow moved into its zone',q['name'])
        place(x,p,q['rot']); x['_']=(p,d,g,q['rot'])
    ac=D.of('AerialCorridor'); cnt={0:0,1:0}
    for x in ac:
        a=al(own(x),0) ; w=[r for r in D.of('ReinforcementLocation') if al(own(r),0)==a and '_' in r]; r=w[cnt[a]%len(w)]; cnt[a]+=1; p,d,g,rot=r['_']; sd=np.array([-d[1],d[0]]); inward=np.sign((mid-p)@sd) or 1
        p=next(p+sd*s*inward*t+d*u for u in(4000,9000,15000,25000) for t in(45000,35000,28000,20000) for s in(1,-1) if g.buffer(-2000).contains(Point(*(p+sd*s*inward*t+d*u)))); place(x,p,rot)
    # areas
    rng=np.random.default_rng(7); body=b''; cz=[]; dz=[]; pts=[]; L,q=areas(donor)
    rec=lambda i,nm,bd:b'AREA'+P_('<III',2,i,len(nm))+nm+bytes(-len(nm)%4)+bd+b'AREA\0\0\0\0AREAEND0'
    for k,A in enumerate(L):
        if k==1:
            body+=P_('<I',len(A))
            for m,(i,nm,_,_) in enumerate(A): g=shape(m); g=Polygon(g.exterior).simplify(400); o=np.array(g.exterior.coords)[:-1]; body+=rec(i,nm,area.body(o,W.z)[1]); v,t=area.tri(g); cz.append((i,v[t]))
        elif k==2 and keep: # AirLand Battle has the same format: its building areas and places stay byte for byte
            c0,_=raw_areas(ee); body+=c0[2]
        elif k==2:
            body+=P_('<I',len(blocks))
            for i,(p,h) in enumerate(blocks): nm=('zone_'+str(uuid.uuid5(uuid.NAMESPACE_URL,seed+str(i)))).encode(); body+=rec(i,nm,area.body(p,W.z)[1]); pts+=area.points(p,h,rng); v,t=area.tri(Polygon(p)); dz.append((i,v[t]))
        else:
            if A: raise ValueError('area list %d of the base is not empty'%k)
            body+=P_('<I',0)
    blk=b'AREA'+P_('<III',0,len(body)+4,len(L))+body; ndf=rebuild(ndf_of(donor),ch)
    g=b''.join(P_('<2f2I',x,y,0,1) for x,y in pts); k=len(g)+12; g=P_('<I',k+12)+b'GDP0'+P_('<4I',0,k,0,len(pts))+g+bytes(4)
    if keep: x,q_=areas(ee); m,=U('<I',ee,q_); g=ee[q_+4+m:]
    r=P_('<III',4,3,len(blk))+blk+P_('<I',len(ndf))+ndf+g; new=donor[:10]+hashlib.md5(b'SCENARIO\r\n'+r).digest()+donor[26:28]+r # the game checks this sum
    log('areas',len(blocks),'garrison points',len(pts),'items',len(put)); return new,cz,dz,put
def height_error(W,ee): # EE items stand on the ground: the difference tells whether the height scale is right
    I=Items(ndf_of(ee)); d=[W.z(*x['xy'])-U('<3f',bytes.fromhex(dict(I.n.O[x['i']][1])['Position']),0)[2] for x in I.L]; return float(np.median(np.abs(d))) if d else 0.
def x_type(n,j,prop): # type number of an integer value
    r=n.r; p,z=n.T[b'OBJE']; k=0
    while True:
        p+=4
        while U('<I',r,p)[0]!=0xABABABAB:
            if k==j and n.P[U('<I',r,p)[0]]==prop: return U('<I',r,p+4)[0]
            _,p=n.val(p+4)
        p+=4; k+=1
def lookup(old,L): return kdt(old,np.concatenate([t for _,t in L]),np.concatenate([[i]*len(t) for i,t in L]))[0]
def check(b,cz_kdt,dz_kdt):
    from floor import triangles; assert hashlib.md5(b'SCENARIO\r\n'+b[28:]).digest()==b[10:26]; L,_=areas(b); R=[]
    for A,f in((L[1],cz_kdt),(L[2],dz_kdt)):
        t=triangles(f); ok=0
        for i,nm,ctr,bd in A:
            s,br,ln,V,T,r=geo(bd); P=V[T[:br[0]]][:,:,:2]; big=np.abs((P[:,1,0]-P[:,0,0])*(P[:,2,1]-P[:,0,1])-(P[:,2,0]-P[:,0,0])*(P[:,1,1]-P[:,0,1])).argmax(); q=P[big].mean(0); a=t[:,:,:2]; c=lambda u,v:(a[:,v,0]-a[:,u,0])*(q[1]-a[:,u,1])-(a[:,v,1]-a[:,u,1])*(q[0]-a[:,u,0]); m=np.array([c(0,1),c(1,2),c(2,0)]); h=(m>=-1e3).all(0)|(m<=1e3).all(0); ok+=bool(h.any()) and set(np.round(t[h][:,0,2]/1000).astype(int))=={i}
        R.append((ok,len(A)))
    return R
