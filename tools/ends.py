"""Bridge ends of the route network, by the rule every vanilla map keeps:
- the change between ground and deck lies inside a gate (zone 82), never beside it;
- a road point inside a gate or on a deck belongs to a deck circle.
A waypoint takes its level from its circle: with a ground circle in the gate, vehicles on fast move are sent below the bridge."""
import numpy as np,shapely
from shapely.geometry import Polygon,Point; from shapely.ops import unary_union
from gra import GRA,parts,write
BIG=20000.
def area_of(z,c): return unary_union([Polygon(t).buffer(30) for t in z.V[z.T[z.T[:,3]==c,:3]].astype(float)])
def state(b,z):
    """(changes between levels, of them outside a gate, ground road points inside gate or deck)"""
    x,fl,K,B,ro,rfl,rl=parts(GRA(b)); on=(fl&1)>0; g=area_of(z,82); R=g.union(area_of(z,86)); e=[(a,c) for a in np.nonzero(on)[0] for c in K[a] if not on[c]]
    q=np.array([(x[a,:2]+x[c,:2])/2 for a,c in e]).reshape(-1,2); own=np.full(len(ro),-1)
    for k,l in enumerate(B): own[l]=k
    i=shapely.contains_xy(R,ro[:,0],ro[:,1]) if len(ro) else np.zeros(0,bool); return len(e),int((~shapely.contains_xy(g,q[:,0],q[:,1])).sum()) if len(q) else 0,int((i&(own>=0)&~on[own]).sum())
def fill(x,fl,K,B,D,log): # AirLand Battle left parts of some bridges without circles: a row of deck circles closes every gap
    new=0
    for c,u,L,W in D:
        v=np.array([-u[1],u[0]]); q=x[:,:2]-c; s=q@u; k=np.nonzero((abs(s)<L/2)&(abs(q@v)<W/2)&(x[:,2]<BIG))[0]
        if not len(k): continue
        o=k[np.argsort(s[k])]; r=1800.; S=[(None,-L/2+900.-r,r)]+[(int(i),float(s[i]),float(x[i,2])) for i in o]+[(None,L/2-900.+r,r)]
        for (a,p,ra),(b,q_,rb) in zip(S,S[1:]):
            if q_-p<=ra+rb-250: continue
            m=int(np.ceil((q_-p-ra-rb+500)/(2*r-500)));  last=a
            for h in range(1,m+1):
                t=p+ra-r+(q_-rb+r-p-ra+r)*h/(m+1); n=len(x); x=np.vstack([x,[*(c+u*t),r]]); fl=np.append(fl,fl[a if a is not None else b]|1); K.append(set()); B.append([])
                if last is not None: K[last].add(n); K[n].add(last)
                last=n; new+=1
            if b is not None and last is not None: K[last].add(b); K[b].add(last)
    if new: log('deck circles put into gaps',new)
    return x,fl,K,B
def fix(b,z,log=print,closed=None,D=()): # closed: land outside of the battlefield, D: the decks
    G=GRA(b); x,fl,K,B,ro,rfl,rl=parts(G); n0=len(x); fl=fl.copy(); x,fl,K,B=fill(x,fl,[set(l) for l in K],[list(l) for l in B],D,log); g=area_of(z,82); R=g.union(area_of(z,86)); n=len(x); B=[list(l) for l in B]; K=[set(l) for l in K]
    inside=lambda A,p:shapely.contains_xy(A,p[:,0],p[:,1]); small=x[:,2]<BIG; k=inside(R,x)&small; mark=int((k&((fl&1)==0)).sum()); fl[k]|=1; on=(fl&1)>0
    # road points in the gates go to deck circles
    own=np.full(len(ro),-1)
    for c,l in enumerate(B): own[l]=c
    F=np.nonzero(on)[0]; moved=extra=0; add=[] # new circles: x,y,r,flags,links
    for j in np.nonzero(inside(R,ro)&(own>=0))[0]:
        if on[own[j]]: continue
        d=np.hypot(*(x[F,:2]-ro[j,:2]).T)-x[F,2]; c=F[d.argmin()]
        if d.min()>0: # none reaches it: a new deck circle between the point and the deck
            v=x[c,:2]-ro[j,:2]; l=np.hypot(*v); r=1800.; a=min(1200.,l/2); m=max(1,int(np.ceil((l-a-x[c,2]-r+250)/(2*r-250)))+1) if l-a>r+x[c,2]-250 else 1
            if m>3: raise ValueError('no deck circle near a road point in a gate: %d'%d.min())
            for h in range(m,0,-1): # from the deck to the point
                p=ro[j,:2]+v/l*(a+(l-a)*(h-1)/m)
                if not R.contains(Point(*p)): raise ValueError('a new deck circle would lie outside of the deck')
                x=np.vstack([x,[*p,r]]); fl=np.append(fl,fl[c]); K.append({c}); K[c].add(n); B.append([]); c=n; n+=1; F=np.append(F,c); on=np.append(on,True); extra+=1
        B[own[j]].remove(j); B[c].append(j); moved+=1
    # a ground circle on top of the deck circle, in the gate
    twin={}; cut=0
    for a in F:
        for c in [c for c in K[a] if not on[c]]:
            if g.contains(Point(*(x[a,:2]+x[c,:2])/2)): continue
            K[a].discard(c); K[c].discard(a); cut+=1
            if not g.contains(Point(*x[a,:2])): continue
            if a not in twin: twin[a]=n+len(add); add.append((x[a,0],x[a,1],x[a,2],int(fl[a])&~1)); K.append({a}); B.append([]); K[a].add(twin[a])
            K[twin[a]].add(c); K[c].add(twin[a])
    # every end needs a way on and off
    al=np.vstack([x]+[np.array(add)[:,:3]]) if add else x; f2=np.concatenate([fl,np.array([q[3] for q in add],fl.dtype)]) if add else fl; on2=(f2&1)>0; ends=list(getattr(g,'geoms',[g])); lost=[]
    for q in ends:
        if not any(on2[a] and q.contains(Point(*al[a,:2])) and any(not on2[c] for c in K[a]) or on2[a] and any(not on2[c] and q.contains(Point(*(al[a,:2]+al[c,:2])/2)) for c in K[a]) for a in np.nonzero(on2&(np.hypot(*(al[:,:2]-np.array(q.centroid.coords[0])).T)<9000))[0]): lost.append(q)
    idle=0
    for q in lost: # no change left at this gate: join the nearest deck circle and a ground circle through a new pair
        m=np.array(q.centroid.coords[0]); d=np.hypot(*(al[:,:2]-m).T)-al[:,2]; a=min(np.nonzero(on2)[0],key=lambda i:d[i]); c=min(np.nonzero(~on2&(al[:,2]<1e5))[0],key=lambda i:d[i]); 
        if d[a]>1800 or d[c]>1800:
            if (closed is not None and closed.distance(Point(*m))<6000) or min(d[a],d[c])>9000: idle+=1; continue # a bridge outside of the battlefield: nobody drives there
            raise ValueError('gate without routes at %s, nearest deck %d and ground %d'%(m.round(),d[a],d[c]))
        i=len(al); al=np.vstack([al,[*m,1800.]]); f2=np.append(f2,f2[c]); on2=np.append(on2,False); K.append({a,c}); B.append([]); K[a].add(i); K[c].add(i)
    # order: by size among the ground circles
    N=len(al); base=np.arange(n0,dtype=float); x0,f0=x[:n0],fl[:n0]; key=np.concatenate([base,[(np.nonzero((x0[:,2]<al[i,2])&(f0&1==0))[0][:1].tolist() or [n0])[0]-.5 for i in range(n0,N)]]); o=np.argsort(key,kind='stable'); pos=np.empty(N,int); pos[o]=np.arange(N)
    log('bridge ends: circles raised to the deck',mark,'| road points moved',moved,'| deck circles added',extra,'| changes beside a gate cut',cut,'| ground circles added in gates',N-n0-extra,'| gates repaired',len(lost)-idle,'| bridge ends without routes',idle)
    return write(G,al[o],f2[o].astype('<u4'),[sorted(int(pos[c]) for c in K[i]) for i in o],[sorted(B[i]) for i in o],ro,rfl,rl)
