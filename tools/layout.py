"""Town blocks for any map: towns are cut along their roads, blocks meet in the middle of the road and take in the gardens, long blocks are halved."""
import cv2,shapely
from shapely.geometry import Polygon,Point,box,LineString
from shapely.ops import unary_union,split
from scipy import ndimage as nd
from world import *
PX=256.
MAIN=re.compile(r'^bitume_rte\.|^route_bitume\.|^autoroute',re.I); STREET=re.compile(r'^bitume_rte_1_voie|^bitume_rte_ville|^route_bitumeville',re.I); FIELD=re.compile(r'culture|laboure|rte|route|chemin|marquage|sousbois|foret|champ|sable|bord_|tranchee|vertanis',re.I)
el=lambda r:cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1)); K3=np.ones((3,3),np.uint8)
def raster(M,sel,edge=None):
    im=np.zeros((M.ny,M.nx),np.uint8)
    for tx,p,x in M.st:
        if not tx or not sel(tx[0]): continue
        q=np.round(p[:,:2]/PX*16).astype(np.int32)
        if edge: x=x[np.abs(p[x][:,:,:2]-p[x][:,[1,2,0],:2]).max((1,2))<edge]
        for t in q[x]: cv2.fillConvexPoly(im,t,255,cv2.LINE_8,4)
    return im
def prepare(M):
    M.SX,M.SY=[max(1,round(v/655360))*655360. for v in M.ext[:2]]; M.nx,M.ny=int(M.SX/PX),int(M.SY/PX)
    M.B=np.unique(np.array([v for L in M.obj.values() for v in L]).round(),axis=0); M.B=M.B[(M.B>0).all(1)&(M.B[:,0]<M.SX-1)&(M.B[:,1]<M.SY-1)]
    M.main=cv2.morphologyEx(raster(M,MAIN.search),cv2.MORPH_CLOSE,el(6)); M.street=raster(M,STREET.search); M.yard=raster(M,lambda t:not FIELD.search(t),9000)
def poly(mask,x0,y0,tol=14): # masks -> polygons with common edges
    P=[]
    for m in mask:
        R=[]
        for r in np.nonzero(m.any(1))[0]:
            d=np.diff(np.r_[0,m[r].astype(int),0]); R+=[box(a,r,b,r+1) for a,b in zip(np.where(d==1)[0],np.where(d==-1)[0])]
        P.append(unary_union(R))
    out=[]
    for p in shapely.coverage_simplify(P,tol):
        p=shapely.affinity.affine_transform(p,[PX,0,0,PX,x0*PX,y0*PX]); p=p.buffer(0); p=max(p.geoms,key=lambda q:q.area) if p.geom_type!='Polygon' else p; out.append(Polygon(p.exterior))
    return out
def parts(M,sl,T,h): # one town: label picture
    mr=M.main[sl]>0; a=cv2.bitwise_or(M.main[sl],cv2.dilate(M.street[sl],el(1))); a=cv2.copyMakeBorder(a,20,20,20,20,0); sr=cv2.morphologyEx(a,cv2.MORPH_CLOSE,el(9))[20:-20,20:-20]>0
    n,c=cv2.connectedComponents((T&~mr&~sr).astype(np.uint8),connectivity=4); ed=(cv2.erode(cv2.copyMakeBorder(T.astype(np.uint8),1,1,1,1,0),K3)[1:-1,1:-1]==0)&T
    ac=np.bincount(c.ravel(),minlength=n+1)*PX*PX; ec=np.bincount(c[ed],minlength=n+1); ns,sc=cv2.connectedComponents((T&~mr).astype(np.uint8),connectivity=4); core=[i for i in range(1,n) if ec[i]<60 and ac[i]>25e6]; side={i:sc[c==i][0] for i in core}
    for z in range(1,ns):
        inz=[i for i in core if side[i]==z]
        if inz: c[(sc==z)&~np.isin(c,inz)]=0
    g=c.copy(); rest=T&~mr&(c==0)
    while rest.any():
        q=np.where(rest,cv2.dilate(g.astype(np.float32),K3).astype(np.int32),0)
        if not (q>0).any(): break
        g=np.where(q>0,q,g); rest&=q==0
    def cnt(): return np.bincount(g.ravel(),minlength=n+1)*PX*PX,np.bincount(cv2.dilate(g.astype(np.float32),el(5)).astype(int)[h[:,1],h[:,0]],minlength=n+1)
    while True: # small ones join the neighbour across the street
        a,b=cnt(); a[0]=0; done=True
        for i in sorted([i for i in range(1,len(a)) if a[i]>0 and (a[i]<330e6 or b[i]<9)],key=lambda i:a[i]):
            m=(g==i).astype(np.uint8); nb=g[(cv2.dilate(m,K3)>0)&(m==0)]; nb=nb[nb>0]
            if len(nb): c_=np.bincount(nb); g[m>0]=(c_/(1+a[:len(c_)]/600e6)).argmax(); done=False; break
        if done: break
    a,b=cnt(); r=np.zeros_like(g); k=0
    for i in range(1,len(a)):
        if a[i]>=60e6 and b[i]>=3: k+=1; r[g==i]=k
    return r,k
def grow(M,sl,lab,k,h): # towns only: out to the gardens, in to the middle of the road
    hh=np.zeros(lab.shape,np.uint8); hh[h[:,1],h[:,0]]=255; near=cv2.dilate(hh,el(int(8000/PX)))>0; hl=(cv2.dilate(hh,el(int(6500/PX)))>0)|((M.yard[sl]>0)&near)|(lab>0)
    hl=cv2.morphologyEx(cv2.morphologyEx(hl.astype(np.uint8),cv2.MORPH_CLOSE,el(int(9000/PX))),cv2.MORPH_OPEN,el(9)); _,c=cv2.connectedComponents(hl); q=np.unique(c[(lab>0)&(hl>0)]); hl=np.isin(c,q[q>0])
    n,c=cv2.connectedComponents((hl&~(M.main[sl]>0)).astype(np.uint8),connectivity=4); o=np.zeros_like(lab)
    for z in range(1,n):
        m=c==z; L=np.where(m,lab,0)
        if (L>0).sum()<30: continue
        _,(i,j)=nd.distance_transform_edt(L==0,return_indices=True); o[m]=L[i,j][m]
    _,(i,j)=nd.distance_transform_edt(o==0,return_indices=True); f=(o==0)&hl; o[f]=o[i,j][f]; R=[]
    for z in range(1,k+1):
        n,c,s,_=cv2.connectedComponentsWithStats((o==z).astype(np.uint8),connectivity=4)
        if n>1: R.append(c==1+s[1:,4].argmax())
    return R
def halve(p,H,LONG=44000.): # a long block becomes two: cut across, where the fewest houses are in the way
    r=np.array(p.minimum_rotated_rectangle.exterior.coords)[:4]; e=[r[1]-r[0],r[2]-r[1]]; l=[np.hypot(*v) for v in e]; k=int(l[1]>l[0]); L,Wd=l[k],l[1-k]
    if not (L>LONG and (L/Wd>1.45 or p.area/(L*Wd)<.62) or L>62000 or L/Wd>2.3 and L>32000*LONG/44000): return [p]
    d=e[k]/L; n=np.array([-d[1],d[0]]); base=r[0]; best=None
    for f in np.linspace(.38,.62,25):
        c=base+d*L*f; g=min([abs((q-c)@d) for q in H] or [9e9]); A=cut(p,c,d,n)
        if len(A)<2: continue
        a=[x.area for x in A]; s=min(g,1800)/1800+min(a)/max(a)*1.5-abs(f-.5)
        if best is None or s>best[0]: best=(s,A)
    if best is None or min(x.area for x in best[1])<110e6: return [p]
    return [y for x in best[1] for y in halve(x,[q for q in H if x.contains(Point(*q))],LONG*1.35)]
def cut(p,c,d,n):
    B=3e6; h=lambda s:Polygon([c-n*B,c+n*B,c+n*B+d*B*s,c-n*B+d*B*s]); O=[]; rest=[]
    for s in(1,-1):
        q=p.intersection(h(s)); G=sorted([x for x in getattr(q,'geoms',[q]) if x.geom_type=='Polygon'],key=lambda x:-x.area)
        if G: O.append(G[0]); rest+=G[1:]
    for x in rest: # leftovers go to the part they touch most
        k=max(range(len(O)),key=lambda i:O[i].buffer(5).intersection(x).area) if O else 0; u=unary_union([O[k].buffer(1),x.buffer(1)]); O[k]=u if u.geom_type=='Polygon' else O[k]
    return [Polygon(x.exterior) for x in O]
def blocks(M,say=print):
    prepare(M); hs=np.zeros((M.ny,M.nx),np.uint8); bp=(M.B/PX).astype(int)
    for x,y in bp: cv2.circle(hs,(int(x),int(y)),1,255,-1)
    r1,r2=int(9000/PX),int(5200/PX); hull=cv2.erode(cv2.morphologyEx(cv2.dilate(hs,el(r1)),cv2.MORPH_CLOSE,el(12)),el(r1-r2)); n,tl,st,_=cv2.connectedComponentsWithStats(hull,connectivity=4); out=[]; tw=0; cutn=0
    for t in range(1,n):
        x0,y0,w,h=st[t][:4]; x0=max(0,x0-60);y0=max(0,y0-60); sl=np.s_[y0:min(M.ny,st[t][1]+h+60),x0:min(M.nx,st[t][0]+w+60)]; T=tl[sl]==t; hp=bp[tl[bp[:,1],bp[:,0]]==t]-[x0,y0]
        if len(hp)<5: continue
        lab,k=parts(M,sl,T,hp)
        if not k: continue
        town=k>=2 and len(hp)>=45
        if town: ms=grow(M,sl,lab,k,hp); P=poly(ms,x0,y0)
        else:
            ms=[]
            for z in range(1,k+1):
                m=cv2.morphologyEx(cv2.morphologyEx((lab==z).astype(np.uint8),cv2.MORPH_CLOSE,el(10)),cv2.MORPH_OPEN,el(7)); q,c,s,_=cv2.connectedComponentsWithStats(m,connectivity=4)
                if q>1: ms.append(c==1+s[1:,4].argmax())
            for i in range(len(ms)):
                for j in range(i): ms[i]=ms[i]&~ms[j]
            P=poly([m for m in ms if m.any()],x0,y0,8) if ms else []
        H=M.B[tl[bp[:,1],bp[:,0]]==t]; Q=[]
        for p in P:
            v=halve(p,[q for q in H if p.contains(Point(*q))]) if town else [p]; cutn+=len(v)-1; Q+=v
        tw+=town
        for p in Q:
            p=p.simplify(500); 
            if p.geom_type=='Polygon' and p.is_valid and p.area>5e7: out.append((np.array(p.exterior.coords)[:-1],np.array([q for q in M.B if p.contains(Point(*q))]).reshape(-1,2),bool(town)))
    say('houses',len(M.B),'towns',tw,'blocks',len(out),'long blocks cut',cutn,'houses inside',round(sum(len(h) for _,h,_ in out)/max(1,len(M.B)),2)); return out
def preview(M,B,file,zones=(),items=(),K=1600):
    f=K/M.SX; W_,H_=K,int(M.SY*f); im=np.zeros((H_,W_,3),np.uint8); im[:]=(60,85,70); b=M.zones; o=U('<I',b,28)[0]+16; T=np.frombuffer(b[o:o+(len(b)-o)//16*16],'<u4').reshape(-1,4); V=np.frombuffer(b[212:212+(o-212)//8*8],'<f4').reshape(-1,2)
    for c,col in((42,(40,60,40)),(54,(170,120,40)),(4,(170,120,40)),(22,(170,120,40))):
        for t in V[T[T[:,3]==c,:3]]: cv2.fillPoly(im,[np.round(t*f).astype(int)],col)
    for m,c in((M.street,(150,150,150)),(M.main,(235,235,235))): r=cv2.resize(m,(W_,H_),interpolation=cv2.INTER_AREA); im[r>40]=c
    for z in zones: cv2.polylines(im,[np.round(np.array(z)*f).astype(int)],True,(0,220,255),2,cv2.LINE_AA)
    for p,h,_ in B: cv2.polylines(im,[np.round(p*f).astype(int)],True,(200,100,255),2,cv2.LINE_AA)
    for lab,x,y,r in items:
        X,Y=int(x*f),int(y*f); cv2.circle(im,(X,Y),4,(0,0,255),-1); cv2.line(im,(X,Y),(int(X-22*np.cos(r)),int(Y-22*np.sin(r))),(0,0,255),2)
        cv2.putText(im,lab,(X+6,Y-4),0,.5,(0,0,0),3,cv2.LINE_AA); cv2.putText(im,lab,(X+6,Y-4),0,.5,(255,255,255),1,cv2.LINE_AA)
    cv2.imwrite(file,im)
def closeup(M,B,file,n=8,w=48000.,K=560): # the biggest towns
    c=[]; P=sorted([b for b in B if b[2]],key=lambda b:-len(b[1]))
    for p,h,_ in P:
        q=p.mean(0)
        if all(np.hypot(*(q-r))>60000 for r in c): c.append(q)
    t=[]; rng=np.random.default_rng(3)
    for q in c[:n]:
        x0,y0=q-w; im=np.zeros((K,K,3),np.uint8); im[:]=(35,45,40); f=K/(2*w); X=((np.arange(K)/f+x0)/PX).astype(int).clip(0,M.nx-1); Y=((np.arange(K)/f+y0)/PX).astype(int).clip(0,M.ny-1); im[M.street[np.ix_(Y,X)]>0]=(120,120,120); im[M.main[np.ix_(Y,X)]>0]=(230,230,230); ov=im.copy(); C=[tuple(int(v) for v in rng.integers(60,255,3)) for _ in B]
        for (p,h,_),k in zip(B,C): cv2.fillPoly(ov,[np.round((p-[x0,y0])*f).astype(int)],k)
        im=cv2.addWeighted(ov,.45,im,.55,0)
        for (p,h,_),k in zip(B,C): cv2.polylines(im,[np.round((p-[x0,y0])*f).astype(int)],True,k,3,cv2.LINE_AA)
        for a in (M.B-[x0,y0])*f: cv2.circle(im,(int(a[0]),int(a[1])),2,(60,60,255),-1)
        t.append(im)
    while len(t)%4: t.append(np.zeros((K,K,3),np.uint8))
    if t: cv2.imwrite(file,np.vstack([np.hstack(t[i:i+4]) for i in range(0,len(t),4)]))
