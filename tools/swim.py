"""Swimming routes: the land network plus circles over the river."""
from gra import *; import cv2
from zones import Zones
def raster(z,codes,R,S):
    m=np.zeros((R,R),np.uint8); X=z.V[z.T[:,:3]].astype(float)
    for t in X[np.isin(z.T[:,3],codes)]: cv2.fillPoly(m,[np.round(t*R/S*16).astype(int)],255,shift=4)
    return m
def swim(g,z,S=1966080.,R=4096,rmax=40000.,rmin=900.,under=None):
    # marks of a circle: +4 water, +12 water below a bridge (slower for swimmers), +1 on a bridge deck
    f=R/S; x,fl,links,B,ro,rfl,rl=parts(g); land=np.zeros((R,R),np.uint8)
    for a,b,r in x[(fl&1)==0]:
        if r<1e5: cv2.circle(land,(int(a*f*16),int(b*f*16)),int(r*f*16),255,-1,shift=4)
    w=raster(z,(22,54),R,S); w=cv2.morphologyEx(w,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); shore=cv2.dilate(w,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(9,9))); free=((land|w)>0)|((shore>0)&(land>0))
    free=free.astype(np.uint8); free=cv2.morphologyEx(free,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); dt=cv2.distanceTransform(np.pad(free,1,mode='edge'),cv2.DIST_L2,5)[1:-1,1:-1]/f
    left=w>0
    ys,xs=np.nonzero(left); o=np.argsort(-dt[ys,xs],kind='stable'); new=[]; L=left.copy()
    for y,x_ in zip(ys[o],xs[o]):
        if not L[y,x_]: continue
        r=min(dt[y,x_],rmax)
        if r<rmin: break
        new.append(((x_+.5)/f,(y+.5)/f,r)); m=L.astype(np.uint8); q=int(r*f*1.0)+1; y0,y1,x0,x1=max(0,y-q),min(R,y+q+1),max(0,x_-q),min(R,x_+q+1); Y,X=np.ogrid[y0:y1,x0:x1]; L[y0:y1,x0:x1]&=(X-x_)**2+(Y-y)**2>(r*f)**2
    new=np.array(new); n=len(x); al=np.vstack([x,new]); key=np.concatenate([np.arange(n,dtype=float),[ (np.nonzero((x[:,2]<r)&(fl&1==0))[0][:1].tolist() or [n])[0]-.5 for r in new[:,2]]]); o=np.argsort(key,kind='stable'); pos=np.empty(len(al),int); pos[o]=np.arange(len(al))
    K=[[int(pos[j]) for j in l] for l in links]+[[] for _ in new]; F=np.concatenate([fl,np.where(under(new) if under is not None else np.zeros(len(new),bool),28,20)]); 
    from scipy.spatial import cKDTree
    k0=np.nonzero(al[:,2]<1e5)[0]; T=cKDTree(al[k0,:2]); R_=al[k0,2].max(); add=0
    for a in range(n,len(al)):
        for q in T.query_ball_point(al[a,:2],al[a,2]+R_):
            b=int(k0[q])
            if b==a or (b>=n and b<a) or F[b]&1: continue
            d=np.hypot(*(al[a,:2]-al[b,:2])); s=al[a,2]+al[b,2]
            if d>=s: continue
            h=(d*d+al[a,2]**2-al[b,2]**2)/(2*d); c=np.sqrt(max(al[a,2]**2-h*h,0)) if d>abs(al[a,2]-al[b,2]) else min(al[a,2],al[b,2])
            if c<250: continue
            K[a].append(int(pos[b])); K[b].append(int(pos[a])); add+=1
    B2=B+[[] for _ in new]
    return write(g,al[o],F[o].astype('<u4'),[sorted(K[i]) for i in o],[B2[i] for i in o],ro,rfl,rl),len(new),add,(L.sum()/max(1,left.sum()))
