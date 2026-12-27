"""zones.mesh of a Red Dragon map: read, change, write with correct checksums.
Codes: 22 river (boats, swimmers) 38 under a bridge 54 deep water 82 bridge gate 86 bridge deck 90 bridge body 94 bridge rail"""
import struct,zlib,numpy as np
U=struct.unpack_from; P=struct.pack
class Zones:
    def __init__(s,b):
        b=bytes(b)
        if b[:4]!=b'ZONE' or U('<I',b,16)[0]!=3: raise ValueError('not a 3-section zones.mesh')
        if zlib.crc32(b[16:])!=U('<I',b,12)[0]: raise ValueError('zones.mesh: header checksum is wrong')
        o=U('<3I',b,20); s.head=b[:32]; s.s1=b[o[0]:o[1]]; q=o[1]+12; n,=U('<I',b,q); s.V=np.frombuffer(b,'<f4',2*n,q+20).reshape(-1,2).copy(); q=o[2]+12; m,=U('<I',b,q); s.T=np.frombuffer(b,'<u4',4*m,q+4).reshape(-1,4).copy(); s.bb=b[o[1]+16:o[1]+32]
        for i,x in enumerate(o):
            c,l=U('<2I',b,x+4)
            if zlib.crc32(b[x+12:x+12+l])!=c: raise ValueError('zones.mesh: section %d checksum is wrong'%(i+1))
    def add(s,tris,code):
        t=np.asarray(tris,'<f4').reshape(-1,3,2)
        if not len(t): return
        n=len(s.V); v,i=np.unique(t.reshape(-1,2),axis=0,return_inverse=True); a=np.empty((len(t),4),'<u4'); a[:,:3]=i.reshape(-1,3)+n; a[:,3]=code; s.V=np.vstack([s.V,v]); s.T=np.vstack([s.T,a])
    def turn(s):
        """twice the area with sign: the game only sees triangles where this is negative"""
        X=s.V[s.T[:,:3]].astype(float); return (X[:,1,0]-X[:,0,0])*(X[:,2,1]-X[:,0,1])-(X[:,2,0]-X[:,0,0])*(X[:,1,1]-X[:,0,1])
    def orient(s): # turn the wrong ones round
        k=s.turn()>0; s.T[k]=s.T[k][:,[0,2,1,3]]; return int(k.sum())
    def recode(s,a,b,but=None): k=s.T[:,3]==a; k&=~but if but is not None else True; s.T[k,3]=b; return int(k.sum())
    def outside(s,H,S,water): # S: the longer side of the map # EE closes the land outside of the battlefield with the codes of deep water: such triangles lie well above the water
        k=np.isin(s.T[:,3],(4,54)); t=s.V[s.T[:,:3]].astype(float); n=np.array(H.shape[::-1]); S=np.array(S*n/n.max(),float); w=np.array([[1,1,1],[4,1,1],[1,4,1],[1,1,4],[1,1,0],[0,1,1],[1,0,1]],float); w/=w.sum(1)[:,None]; q=np.clip((np.einsum('kj,ijd->ikd',w,t)/S*n).astype(int),0,n-1); k&=np.median(H[q[:,:,1],q[:,:,0]],1)>water+1500
        from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components as cc # steep river banks look the same but are small: only big pieces count
        i=np.nonzero(k)[0]; c=np.unique(np.round(t[i].reshape(-1,2)),axis=0,return_inverse=True)[1].ravel(); r=np.repeat(np.arange(len(i)),3); m=coo_matrix((np.ones(len(r)),(r,c+len(i))),shape=(len(i)+3*len(i),)*2); l=cc(m,directed=False)[1][:len(i)] if len(i) else i; k[i]=np.bincount(l,np.abs(s.turn()[i])/2,minlength=1)[l]>.01*S[0]*S[1] if len(i) else False; return k
    def bytes(s):
        if s.T[:,:3].max()>=len(s.V): raise ValueError('triangle without a corner')
        s.orient()
        sec=lambda i,d:b'SEC%d'%i+P('<II',zlib.crc32(d),len(d))+d
        b2=sec(2,P('<I',len(s.V))+s.bb+s.V.astype('<f4').tobytes()); b3=sec(3,P('<I',len(s.T))+s.T.astype('<u4').tobytes()); o=32,32+len(s.s1),32+len(s.s1)+len(b2); body=P('<4I',3,*o)+s.s1+b2+b3
        n=16+len(body); h=s.head[:6]+P('<I',n); return h+P('<HI',crc16(h)^0xad1,zlib.crc32(body))+body
def crc16(d):
    c=0
    for x in d:
        c^=x
        for _ in range(8): c=c>>1^0xa001 if c&1 else c>>1
    return c
# the marks of one vanilla bridge: x as a share of the deck length, y in map units
_L=34742.
_R={86:[[-.5,-3492],[.5,-3492],[.5,3492],[-.5,3492]]}
_G=[[-18816,-1953],[-18877,1972],[-10319,1890],[-10347,-2098]],[[9834,-2172],[9773,1738],[18726,1722],[18698,-2252]]
_S=[[15735,-1958],[14263,-3775],[-14649,-3545],[-16218,-2018]],[[14023,3647],[15750,1933],[-16204,1874],[-14731,3691]]
_B=([-16391,-1945],[-16408,-1498],[-10700,-1743],[-10669,1749],[-16401,1857],[-16431,2250],[-14271,3639],[-8218,3621],[-8037,-3641],[-14163,-3608]),([15515,-2327],[13779,-3718],[7727,-3700],[7546,3562],[13672,3529],[15477,1867],[15493,1420],[10118,1665],[10087,-1827],[15486,-1935])
def _ear(p):
    import mapbox_earcut as e
    p=np.asarray(p,float); return p[e.triangulate_float64(p,np.array([len(p)],'<u4')).reshape(-1,3)]
def marks(c,u,L,W):
    """c centre, u direction along the bridge, L deck zone length, W its width -> {code: triangles}"""
    u=np.asarray(u,float)/np.hypot(*u); v=np.array([-u[1],u[0]]); k=W/6985.
    put=lambda p,s:np.asarray(c)+np.outer(np.asarray(p,float)[:,0]*s,u)+np.outer(np.asarray(p,float)[:,1]*k,v)
    M=min(L,46000.)/_L; off=(L-M*_L)/2 # ends keep their size on a long bridge, only the rails stretch
    def ends(Q): return np.concatenate([_ear(put(q,M)+u*off*np.sign(np.mean(np.array(q)[:,0]))) for q in Q])
    rail=lambda q:put([[x+np.sign(x)*off/M,y] for x,y in q],M)
    return {86:_ear(put(_R[86],L)),82:ends(_G),94:np.concatenate([_ear(rail(q)) for q in _S]),90:ends(_B)}
def zone_size(L,W):
    """deck floor size -> size of vanilla's deck zone"""
    return (L+2300 if W<6800 else L+min(.085*L,3700.)),6985.
def add_bridges(z,floor,water):
    """marks for every deck in the object floor, and river below it; returns what was added"""
    from shapely.geometry import Polygon; from shapely.ops import unary_union
    if (z.T[:,3]==86).any(): raise ValueError('this map already has bridge marks')
    X=z.V[z.T[:,:3]].astype(float); mn,mx=X.min(1),X.max(1); wet=np.isin(z.T[:,3],(22,54)); out=[]
    for c,u,L,w in decks(floor,water):
        L2,W2=zone_size(L,w); v=np.array([-u[1],u[0]]); R=lambda l,h:Polygon([c+u*l/2*a+v*h/2*b for a,b in((-1,-1),(1,-1),(1,1),(-1,1))])
        big=R(L2*1.1,W2*5); x0,y0,x1,y1=big.bounds; k=(mn[:,0]<x1)&(mx[:,0]>x0)&(mn[:,1]<y1)&(mx[:,1]>y0)
        have=unary_union([p for p in(Polygon(t).buffer(1) for t in X[k]) if p.area>0]); hole=big.difference(have); deck=R(L2,W2); pick=lambda h:[g for g in getattr(h,'geoms',[h]) if g.geom_type=='Polygon' and g.area>1e5 and g.intersects(deck)]; H=pick(hole)
        if any(g.intersects(big.exterior) for g in H): # AirLand Battle: the roads are open on the banks as well, and the river has a gap below the bridge
            wide=big.buffer(4*W2); k=(mn[:,0]<wide.bounds[2])&(mx[:,0]>wide.bounds[0])&(mn[:,1]<wide.bounds[3])&(mx[:,1]>wide.bounds[1])&wet; W_=unary_union([Polygon(t).buffer(1) for t in X[k]]); d=W2*.6; H=pick(W_.buffer(d).buffer(-d).difference(W_).intersection(R(L2,W2*2)).buffer(-1).buffer(1))
        for code,t in marks(c,u,L2,W2).items(): z.add(t,code)
        ar=0
        for g in H:
            import mapbox_earcut as e
            r=[np.array(q.coords)[:-1] for q in(g.exterior,*g.interiors)]; p=np.concatenate(r); t=p[e.triangulate_float64(p,np.cumsum([len(q) for q in r]).astype('<u4')).reshape(-1,3)]
            for code in(22,38,54): z.add(t,code)
            ar+=g.area
        out.append(dict(centre=c.tolist(),length=L,width=w,hole=ar,touches_edge=any(g.intersection(big.exterior).length>W2 for g in H)))
    return out
def decks(tri,water):
    """object floor triangles above the water -> list of (centre, direction, length, width, zmax)"""
    import cv2; from shapely.geometry import Polygon; from shapely.ops import unary_union
    hi=tri[tri[:,:,2].min(1)>water+50]; U_=unary_union([q for q in(Polygon(t[:,:2]).buffer(300) for t in hi) if q.area>0]); R=[]
    for g in getattr(U_,'geoms',[U_]):
        (x,y),(a,b),r=cv2.minAreaRect(np.array(g.exterior.coords,'<f4')); r=np.radians(r)
        if a<b: a,b,r=b,a,r+np.pi/2
        R.append((np.array([x,y]),np.array([np.cos(r),np.sin(r)]),a-600,b-600))
    return R
