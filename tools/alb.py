"""AirLand Battle maps: the toolkit imports the map itself, this brings its multiplayer scenario over.
Zones, points and building areas are AirLand's own (the format is the same); rules, AI and item list are those of a Red Dragon scenario."""
import os,glob,numpy as np,settings
from fmt import walk,lev,raw_
from world import heights
from scen import World,CONQUEST,build as make,lookup,check,height_error,U,areas
_I={}
TOP=564435. # AirLand's height scale
def files(want):
    R={}
    for p in sorted(glob.glob(os.path.join(settings.alb(),'Data','**','*.dat'),recursive=True)):
        try: d,o=walk(p)
        except Exception: continue
        for k,(a,n) in o.items():
            if n and want(k): R[k]=bytes(d[a:a+n])
    return R
def build(datei,scenario,donor,rd_files,shape,second,log=print):
    P='map\\scenario\\%s\\'%scenario.lower(); A=files(lambda k:k.startswith(P)); b=A[P+'leveldesign.scenario']; own=A[P+'districtzone\\leveldesign.kdt']
    Q='map\\scenario\\%s\\'%donor.lower(); D=rd_files(lambda k:k.startswith((Q,Q[:-1]+'_destruction\\'))); get=lambda x:D[Q+x]
    d,o=walk(os.path.join(settings.alb(),'Maps','wargame','PC',datei)); g=lambda e:next(bytes(d[a:a+n]) for k,(a,n) in o.items() if k.endswith(e))
    H=heights(g('heightfieldhighdef.tgv_pc')); S,Sy=U('<2f',g('mapinfo.win'),40)
    W=World(H,(S,Sy),g('zones.mesh'),[],TOP); e=height_error(W,b); log('map',S,Sy,'ground height error',round(e))
    if e>40: raise ValueError('ground heights are off by %d'%e)
    new,cz,_,put=make(get('leveldesign.scenario'),b,W,[],datei,log,value=CONQUEST,keep=True); K=lookup(get('commandzone\\leveldesign.kdt'),cz); new2=make(second(D,get,donor),b,W,[],datei,lambda *a:0,keep=True)[0]; r=check(new,K,own)+check(new2,K,own); log('zones and areas found by the lookup',r)
    if any(a!=n for a,n in (r[0],r[2])): raise ValueError('the lookup files do not match the zones')
    return (new,new2),K,own,put
