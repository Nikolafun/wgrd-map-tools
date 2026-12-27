"""Floors of an imported map as in vanilla: the object floor holds bridge decks only, water is one flat level.
With the water level at -1, and the river inside the object floor, units drive below the bridges."""
import struct,numpy as np
import os,settings
from fmt import N,full,ndf_edit,kdt,walk
from floor import triangles
U=struct.unpack_from
def game_frame():
    '''the object floor of a map of the installed game: only its outer frame is used'''
    d,o=walk(os.path.join(settings.rd(),'Maps','WarGame','PC','_3x3_Chongju_v11.dat')); a,n=next(v for k,v in o.items() if k.endswith('occlusioninfo_objectsonly.kdt')); return bytes(d[a:a+n])
def empty(frame):
    '''no bridges: tiny pieces deep under the ground (a floor without any triangle cannot be written)'''
    g=np.stack(np.meshgrid(np.arange(8)*4000.+4000,np.arange(8)*4000.+4000),-1).reshape(-1,2); return kdt(frame,g[:,None]+np.array([[0,0],[900.,0],[0,900.]]),np.full((64,3),-20000.)+np.arange(64)[:,None]*10)[0]
def sink(b,by=80000.):
    '''the same floor far under the ground; keeps its structure, for the toolkit's import'''
    j=b.index(b'EUG0'); D=dict(N(b[j:]).O[0][1]); b=bytearray(b); s=bytes.fromhex(D['Storage']); at=b.index(s[:4096]); q=at+D['OffsetOfMainNode']
    for k in('BoundingBoxMin','BoundingBoxMax'): x=bytes.fromhex(D[k]); assert b.count(x)==1; p=b.index(x)+8; struct.pack_into('<f',b,p,U('<f',b,p)[0]-by)
    for i in range(6):
        if U('<I',b,q+8*i)[0] in(2,0x20000002): struct.pack_into('<f',b,q+8*i+4,U('<f',b,q+8*i+4)[0]-by)
    return bytes(b)
def decks_only(b,frame,water):
    t=triangles(b); k=t[:,:,2].min(1)>water+50
    if not k.any(): return empty(frame)
    new,_=kdt(frame,t[k][:,:,:2],t[k][:,:,2]); q=triangles(new)
    if len(q)!=k.sum() or np.abs(np.sort(q.reshape(-1,3),0)-np.sort(t[k].reshape(-1,3),0)).max()>90: raise ValueError('deck floor does not read back')
    return new
def vanilla_water(b,water,log=print):
    """mapconstante.ndfbin: water level in every floor, the flat water floors back in their places"""
    n=N(b); F=n.O; D=[dict(o) for _,o in F]; ix=lambda s:int(s[1:]); flat=lambda i:F[i][0]=='TWorldFloorFlat'
    lay=[i for i,(c,_) in enumerate(F) if c=='TMultiLayeredWorldFloor']; un=[i for i,(c,_) in enumerate(F) if c=='TWorldFloorUnion']; dep=[i for i,(c,_) in enumerate(F) if c=='TGroundDepthMapInfoManager']
    if not(len(lay)==len(un)==len(dep)==1): raise ValueError('unknown floor layout')
    P={}; r=n.r; p,z=n.T[b'OBJE']; e=p+z; base=p; k=0; places=[]
    while p<e:
        p+=4; q={}
        while U('<I',r,p)[0]!=0xABABABAB: nm=n.P[U('<I',r,p)[0]]; s=p+4; _,p=n.val(s); q[nm]=(s-base,p-base)
        p+=4; places.append(q)
    huge=lambda i:abs(U('<f',bytes.fromhex(D[i]['Min']),0)[0]) # endless plane, or one of the size of the map from (0,0)
    fl=[i for i in range(len(F)) if flat(i) and 'OutMapWorldFloor' not in D[i]]; endless=[i for i in fl if huge(i)>1e6]; mapsize=sorted(i for i in fl if huge(i)<1)
    if len(endless)!=1 or len(mapsize)!=2: raise ValueError('flat water floors: %s %s'%(endless,mapsize))
    ch={}; cls=n.C.index('TWorldFloorFlat'); ref=lambda i:struct.pack('<4I',9,0xBBBBBBBB,i,cls)
    for i in range(len(F)):
        if F[i][0]=='TWorldFloorStreamedMeshKdTree': ch[places[i]['WaterHeight']]=struct.pack('<If',5,water)
    ch[places[lay[0]]['LayerWater']]=ref(endless[0]); ch[places[dep[0]]['WorldFloorWater']]=ref(mapsize[1]); W=[ix(x) for x in D[un[0]]['WorldFloors']]
    if len(W)!=3: raise ValueError('floor union')
    a,z_=places[un[0]]['WorldFloors']; raw=r[base+a:base+z_]; assert len(raw)==8+3*16; ch[(a,z_)]=raw[:8+32]+ref(mapsize[0])
    def obj(c):
        c=bytearray(c)
        for (a,z_),v in ch.items(): assert z_-a==len(v),(z_-a,len(v)); c[a:z_]=v
        return bytes(c)
    out=ndf_edit(b,obj=obj); A,B=full(N(b)),full(N(out)); d=[(i,A[i][0],k,x,y) for i in range(len(A)) for (k,x),(_,y) in zip(A[i][1],B[i][1]) if x!=y]
    for q in d: log('  ',*q)
    return out
def run(w,frame,log=print):
    b=w.get('occlusioninfo_objectsonly.kdt'); t=triangles(b); R=w.resources('mapconstante.ndfbin'); assert len(R)==1,len(R); m=w.res(R[0]); g=water=[dict(o)['WaterHeight'] for c_,o in N(m).O if c_=='TLevelBuildGeoDatabase'][0]; wet=(t[:,:,2].max(1)<water+50).sum()
    if t[:,:,2].max()<-15000: log('no bridges'); w.put('occlusioninfo_objectsonly.kdt',empty(frame))
    elif wet>50:
        x=decks_only(b,frame,water); log('water level',water,'river triangles taken out of the deck floor',int(wet)); w.put('occlusioninfo_objectsonly.kdt',x)
    else: log('deck floor is clean')
    w.put_res(R[0],vanilla_water(m,g,log)); return w
