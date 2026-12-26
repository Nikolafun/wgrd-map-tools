# block polygon -> 'AREA' body in the game's format + garrison points
import numpy as np,struct,mapbox_earcut as me,uuid
from shapely.geometry import Polygon,Point,box
from scipy.spatial import cKDTree
def tri(p):
    V=[];T=[];n=0
    for q in ([p] if p.geom_type=='Polygon' else [g for g in getattr(p,'geoms',[]) if g.geom_type=='Polygon']):
        c=np.array(q.exterior.coords)[:-1]; t=me.triangulate_float64(c,np.array([len(c)],np.uint32)).reshape(-1,3).astype(int)
        a=c[t]; s=np.cross(np.c_[a[:,1]-a[:,0],np.zeros(len(a))],np.c_[a[:,2]-a[:,0],np.zeros(len(a))])[:,2]; t[s>0]=t[s>0][:,[0,2,1]]; t=t[np.abs(s)>1]
        V.append(c); T.append(t+n); n+=len(c)
    return np.concatenate(V),np.concatenate(T)
def cw(c): 
    x,y=c[:,0],c[:,1]; return c if (x*np.roll(y,-1)-np.roll(x,-1)*y).sum()<0 else c[::-1]
def inset(c,d=4096.):  # keeps vertex count: mitred offset, limited so that it never crosses itself
    n=len(c); P=Polygon(c); out=[]
    e=np.roll(c,-1,0)-c; e/=np.hypot(*e.T)[:,None]; nr=np.c_[e[:,1],-e[:,0]]      # inward for clockwise
    for i in range(n):
        m=nr[i-1]+nr[i]; l=np.hypot(*m); m=m/l; k=min(d/max(m@nr[i],.45),d*1.8)
        while k>300:
            q=c[i]+m*k
            if P.contains(Point(*q)) and P.exterior.distance(Point(*q))>k*.38: break
            k*=.85
        out.append(c[i]+m*k)
    return np.array(out)
def body(poly,gz):
    c=cw(np.asarray(poly,float)); p=Polygon(c); x0,y0,x1,y1=p.bounds; cy=(y0+y1)/2; cen=((x0+x1)/2,cy)
    A=tri(p.intersection(box(x0-9,y0-9,x1+9,cy))); B=tri(p.intersection(box(x0-9,cy,x1+9,y1+9)))
    I=inset(c); I=np.r_[I,I[:1]]; O=np.r_[c,c[:1]]; m=len(O)
    V=np.r_[A[0],B[0],I,O]; na,nb=len(A[0]),len(B[0]); k=na+nb; T=[*A[1],*(B[1]+na)]; ta,tb=len(A[1]),len(B[1]); w=[]
    for i in range(m-1): w+=[(k+i,k+m+i+1,k+i+1),(k+i,k+m+i,k+m+i+1)]
    w+=[(k+m-1,k,k+m),(k+m-1,k+m,k+2*m-1)]; T=np.array([*T,*w],'<u4')
    z=np.array([gz(*v) for v in V]); al=np.r_[np.ones(k+m),np.zeros(m)]; D=np.c_[V,z,np.full(len(V),z.min()),al].astype('<f4')
    b=b'AREA'+struct.pack('<3f',*cen,gz(*cen))+b'AREA'+struct.pack('<I',2)+struct.pack('<8I',0,ta,0,na,ta,tb,na,nb)+b'AREA'+struct.pack('<4I',ta+tb,2*m,k,2*m)+b'AREA'+struct.pack('<2I',k,m)+b'AREA'+struct.pack('<2I',len(V),len(T))+D.tobytes()+b'AREA'+T.tobytes()
    return cen,b
def points(poly,houses,rng):
    p=Polygon(poly); s=p.buffer(-700); P=[]
    def ok(q,d): return s.contains(Point(*q)) and all((q[0]-a)**2+(q[1]-b)**2>d*d for a,b in P)
    for h in rng.permutation(houses):
        q=h+rng.uniform(-350,350,2)
        if ok(q,2000): P.append(tuple(q))
    want=max(6,int(p.area/38e6)); x0,y0,x1,y1=p.bounds
    for _ in range(4000):
        if len(P)>=want: break
        q=(rng.uniform(x0,x1),rng.uniform(y0,y1))
        if ok(q,2200): P.append(q)
    return P
