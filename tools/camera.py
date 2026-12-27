"""The camera at the start of a battle. Every starting point names a path (WarmupCamPath), and campath/campaths_leveldesign.ndfbin gives the
path a place and a direction. A cloned scenario keeps those of its base map, so the camera starts somewhere else. Vanilla: behind the
starting point, 500000 units for one and 700000 between two, 560000 above the ground, looking the way the starting point faces."""
import sqlite3,struct,numpy as np
from fmt import N,ndf_edit
from scen import Items,ndf_of
from scen_put import on_copy
def paths(scenario):
    I=Items(ndf_of(scenario)); R={}
    for x in I.of('StartingPoint'): R.setdefault(x['ex'].get('WarmupCamPath'),[]).append((*x['xy'],x['rot'],x['z'] if 'z' in x else None))
    c=np.array([x['xy'] for x in I.of('CommandPoints')],float).mean(0); out={}
    for n,L in R.items():
        if not n: continue
        p=np.array([q[:2] for q in L],float); m=p.mean(0); u=np.array([np.cos([q[2] for q in L]).sum(),np.sin([q[2] for q in L]).sum()])
        if len(L)>1 or np.hypot(*u)<.3: u=c-m
        u/=np.hypot(*u); z=max([q[3] for q in L if q[3] is not None] or [65000.]); back=500000. if len(L)==1 else 700000.
        out[n]=(np.r_[m-u*back,z+560000.],np.r_[u*.826,-.564])
    return out
def coords(b): # name -> (place, direction) as bytes
    F=N(b).O; g=lambda v:bytes.fromhex(dict(F[int(str(v[0])[1:])][1])['Coord']); return {dict(o)['Name']:(g(dict(o)['PositionKeyVector']),g(dict(o)['DirectionKeyVector'])) for c,o in F if c=='TCameraPath'}
@on_copy
def fix(path,log=print):
    c=sqlite3.connect(path); R=c.execute("select rowid,vpath,payload from record").fetchall()
    for i,v,b in R:
        if not v.endswith('campaths_leveldesign.ndfbin'): continue
        s=next(p for _,w,p in R if w==v.split('/campath/')[0]+'/leveldesign.scenario'); P=paths(s); old=coords(b); ch={}
        for n,(a,d) in old.items():
            if n in P: ch[a],ch[d]=(struct.pack('<3f',*q) for q in P[n])
        if set(P)-set(old): raise ValueError('camera paths %s are missing'%(set(P)-set(old)))
        def obj(o):
            for a,z in ch.items():
                if o.count(a)!=1: raise ValueError('camera value found %d times'%o.count(a))
            for a,z in ch.items(): o=o.replace(a,z)
            return o
        q=ndf_edit(b,obj=obj); t=coords(q); assert all(np.allclose(np.frombuffer(t[n][0],'<f4'),P[n][0]) for n in P); c.execute('update record set payload=? where rowid=?',(q,i))
        if 'destruction' not in v: log('camera',{n:[int(x/52) for x in P[n][0]] for n in P})
    c.commit(); c.close()
if __name__=='__main__':
    import sys; [fix(p) for p in sys.argv[1:]]
