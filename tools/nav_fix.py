"""River terrain, bridge marks and swimming routes of an imported EE map"""
import sys,time,copy
T0=time.time()
def say(*a): print('%5.1fs'%(time.time()-T0),*a,flush=True)
from wmap import *; from zones import *; from floor import triangles; from swim import swim; import ends
from gra import GRA,parts,write
from world import heights
from shapely.geometry import Polygon; from shapely.ops import unary_union
def level(w): # water level of the map, from its own settings
    from fmt import N
    if hasattr(w,'resources'): return float([dict(o)['WaterHeight'] for c_,o in N(w.res(w.resources('mapconstante.ndfbin')[0])).O if c_=='TLevelBuildGeoDatabase'][0])
    return -1e9
def deckfloor(w): return triangles(w.get('occlusioninfo_objectsonly.kdt')) if any(k.endswith('occlusioninfo_objectsonly.kdt') for k in w.E) else np.zeros((0,3,3)) # a map without bridges has no such file
def on_deck(x,D,grow=1.): # which circles have their centre on a bridge, and on which
    o=np.full(len(x),-1)
    for n,(c,u,L,W) in enumerate(D): v=np.array([-u[1],u[0]]); q=x[:,:2]-c; o[(abs(q@u)<L/2*grow)&(abs(q@v)<W/2*grow)]=n
    return o
def mark_decks(b,D,i,log): # bit 0 of a circle: the unit stands on the object floor, not on the ground
    g=GRA(b); x,fl,*r=parts(g); fl=fl.copy(); o=on_deck(x,D); k=(o>=0)&(x[:,2]<20000); n=int(((fl&1)==0)[k].sum()); fl[k]|=1; log('set',i,'circles on decks',int(k.sum()),'newly marked',n); return write(g,x,fl,*r)
def run(w,log=say,top=43000.):
    z=Zones(w.get('zones.mesh')); water=level(w); G_=heights(w.get('heightfieldhighdef.tgv_pc'))*top/65535; S_=float(GRA(next(d for t,i,d in mapinfo(w.get('mapinfo.win'))[1] if t==b'PATH' and i==2)).size); dry=z.outside(G_,S_,water); closed=unary_union([Polygon(t).buffer(5) for t in z.V[z.T[dry,:3]].astype(float)]) if dry.any() else None; n=z.recode(4,22,dry);
    if not np.isin(z.T[:,3],(4,22)).any() and top>1e5: # AirLand only has the code of deep water: Red Dragon wants the river code for swimmers as well
        k=(z.T[:,3]==54)&~dry; q=z.T[k].copy(); q[:,3]=22; z.T=np.vstack([z.T,q]); dry=np.r_[dry,np.zeros(len(q),bool)]; log('river code added to',int(k.sum()),'water triangles')
    log('closed land outside of the battlefield:',int(dry.sum()),'triangles |' ,'river triangles changed:',n,'| triangles turned the right way:',z.orient()); f=deckfloor(w)
    if (z.T[:,3]==86).any(): log('bridge marks are already there')
    elif not len(f): log('no bridges on this map')
    else:
        r=add_bridges(z,f,water); log('water level',water,'bridges marked:',len(r)); assert not any(q['touches_edge'] for q in r),'hole under a bridge is bigger than expected'
    w.put('zones.mesh',z.bytes()); v,S=mapinfo(w.get('mapinfo.win')); assert mapinfo_write(v,S)==w.get('mapinfo.win'); P={i:d for t,i,d in S if t==b'PATH'}; new={}
    D=decks(f,water) if (f[:,:,2]>water+50).any() else []
    for i in(2,3):
        new[i]=mark_decks(P[i],D,i,log)
        if (z.T[:,3]==82).any(): new[i]=ends.fix(new[i],z,log,closed,D if top>1e5 else ())
    if not np.isin(z.T[:,3],(22,54)).any(): new[1]=new[2]; log('no water on this map')
    else: g=GRA(new[2]); river=copy.copy(z); river.T=z.T[~z.outside(G_,S_,water)]; new[1],k,a,left=swim(g,river,float(g.size),under=lambda x:on_deck(x,D)>=0); log('swimming: circles',k,'links',a,'water left %.2f%%'%(100*left))
    w.put('mapinfo.win',mapinfo_write(v,[(t,i,new.get(i,d) if t==b'PATH' else d) for t,i,d in S]))
    return w
def report(w,log=say):
    """what a finished map must have"""
    import networkx as nx
    ob=triangles(w.get('occlusioninfo_objectsonly.kdt')) if any(k.endswith('occlusioninfo_objectsonly.kdt') for k in w.E) else np.zeros((0,3,3)); B=decks(ob,level(w)) if len(ob) else []; B=[q for q in B if q[2]<4e5]
    z=Zones(w.get('zones.mesh')); q=(z.T[:,3]==86).sum()//2; v,S=mapinfo(w.get('mapinfo.win')); log('bridge marks',q,'gates',int((z.T[:,3]==82).sum())//4,'| triangles the game would ignore',int((z.turn()>0).sum()),'| river triangles',int((z.T[:,3]==22).sum()),'| damaged files',w.check() or 'none')
    for t,i,d in S:
        if t!=b'PATH' or i not in(1,2,3): continue
        if (z.T[:,3]==82).any(): c,o,r=ends.state(d,z); log('  ground/deck changes',c,'beside a gate',o,'| ground road points in gates',r)
        g=GRA(d); D=g.nd-1; G=nx.Graph(); G.add_nodes_from(range(D)); [G.add_edge(k,int(j)) for k in range(D) for j in g.adj(k)]; a=[len(c) for c in nx.connected_components(G) if len(c)>9]; G.remove_nodes_from(np.nonzero(g.fl[:D]&1)[0].tolist()); b=[len(c) for c in nx.connected_components(G) if len(c)>9]; wm=int((g.fl[:D]&4>0).sum()); log('routes',{1:'swimmers',2:'vehicles',3:'infantry'}[i],'pieces',len(a),'| water circles',wm,'| without bridges',len(b),'| bridges without deck marks',[tuple(int(e*1600/g.size) for e in B[n][0]) for n in range(len(B)) if (lambda m:m.sum()==0 or (g.fl[:D][m]&1).mean()<.5)(on_deck(g.xyr[:D],B,.8)==n)] or 'none')
def bridges_work(w,log=say):
    from sim import drive
    f=triangles(w.get('occlusioninfo_objectsonly.kdt')); G=triangles(w.get('occlusioninfo_terrainonly.kdt')); wat=level(w)
    D=f[f[:,:,2].min(1)>wat+50]; B=decks(D,wat); r=drive(Zones(w.get('zones.mesh')),G,D,B); ok=[all(x[0]==0 and x[2]==0 for x in q) for q in r]; log('test drive: tanks stay on the deck on',sum(ok),'of',len(ok),'bridges'); return all(ok)
