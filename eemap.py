#!/usr/bin/env python3
"""European Escalation maps for Wargame: Red Dragon.

  eemap.py maps                                     the EE maps that can be converted, with size and scenarios
  eemap.py donors ZONES STARTS                      Red Dragon scenarios with that number of zones and starting points
  eemap.py convert MAP                              step 1: EE map -> AirLand map in the import folder
                                                    (then: toolkit, Map, Import map, AirLand Battle)
  eemap.py finish FILE.wmap                         step 2: light, models, water, bridges and routes of the imported map
  eemap.py scenario MAP EE_SCENARIO DONOR FILE.wscenario "NAME"
                                                    step 3: the EE scenario into a toolkit scenario that was cloned
                                                    from DONOR and retargeted to the imported map
  eemap.py alb MAPFILE SCENARIO DONOR FILE.wscenario "NAME"
                                                    the same for an AirLand Battle map (the toolkit imports those itself)
                                                    NAME - writes only the zones: do that first when the toolkit says that
                                                    the sectors exceed the bounds of the map, then retarget, then again
  eemap.py plan MAP EE_SCENARIO DONOR PICTURE.png   the same as step 3, but only a picture of the result
  eemap.py ground FILE.wmap                         step 3b: the detailed ground reaches as far as on the maps of Red Dragon
  eemap.py picture FILE.wmap FILE.wscenario         step 4: zones, points and arrows on the picture in the battle menu
  eemap.py check FILE.wmap                          what a finished map must have

Close the map and the scenario in the toolkit before steps 2 and 3. Every step can be repeated. See README.md."""
import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'tools'))
import re,glob,struct,settings
def ee(): from eefs import EE; return EE(settings.ee(),settings.work('ee.idx'))
def rd_files(want): # newest version of files of the installed game
    from fmt import walk
    R={}
    for p in sorted(glob.glob(os.path.join(settings.rd(),'Data','**','*.dat'),recursive=True)):
        try: d,o=walk(p)
        except Exception: continue
        for k,(a,n) in o.items():
            if n and want(k): R[k]=bytes(d[a:a+n])
    return R
def shape(b): # zones with a command point, starting points
    from scen import Items,ndf_of,zones_of,Point
    I=Items(ndf_of(b)); c=I.of('CommandPoints'); return sum(any(g.contains(Point(*q['xy'])) for q in c) for _,_,g in zones_of(b)),len(I.of('StartingPoint'))
def maps():
    e=ee(); S=e.find(r'map\\scenario\\.*\\leveldesign\.scenario$')
    for n in sorted({k.split('|')[0] for k in e.ix if k.startswith('w_') and '|' in k}):
        q=[k for k in e.ix if k.startswith(n+'|') and k.endswith('output\\mapinfo.win')]
        if q: x,y=struct.unpack_from('<2f',e.raw(q[0]),40); print('%-28s %d x %d'%(n[2:-4],round(x/655360),round(y/655360)))
    print()
    for k in S:
        try: z,s=shape(e.raw(k))
        except Exception: continue
        if z and s: print('%-48s zones %2d  starting points %d'%(k.split('\\')[-2],z,s))
def donors(z,s):
    for k,b in sorted(rd_files(lambda k:k.endswith('\\leveldesign.scenario') and 'destruction' not in k and 'campdyn' not in k).items()):
        try:
            if shape(b)==(int(z),int(s)): print(k.split('\\')[-2])
        except Exception: pass
def second(D,get,donor): # the destruction version of the base scenario when it has the same zones, else its conquest version
    a=get('leveldesign.scenario'); b=D.get('map\\scenario\\%s_destruction\\leveldesign.scenario'%donor.lower()); return b if b and shape(b)==shape(a) else a
def alb(datei,scenario,donor,file,title):
    '''an AirLand Battle scenario into a scenario that was cloned from DONOR (or DONOR@CLONED: the areas are built after DONOR, the file was cloned from another one - the toolkit clones each scenario only once); DATEI: name of the AirLand map file'''
    import alb as A; from scen_put import put,areas; donor,_,base=donor.partition('@'); new,K,Q,_=A.build(datei,scenario,donor,rd_files,shape,second); areas(file,new,K,Q) if title=='-' else put(file,new,K,Q,title,donor=base or donor)
def albplan(datei,scenario,donor,picture):
    import alb as A; new,K,Q,put=A.build(datei,scenario,donor,rd_files,shape,second); print(len(new[0]))
def build(name,scenario,donor):
    import numpy as np,layout; from world import Map,objects; from smooth import smooth,PAD; from scen import World,CONQUEST,build as make,lookup,check,height_error
    e=ee(); b=e.raw(next(iter(e.find(r'map\\scenario\\'+re.escape(scenario.lower())+r'\\leveldesign\.scenario$')),None) or sys.exit('no EE scenario '+scenario)); P='map\\scenario\\%s\\'%donor.lower(); D=rd_files(lambda k:k.startswith((P,P[:-1]+'_destruction\\'))); get=lambda x:D.get(P+x) or sys.exit('no Red Dragon scenario '+donor)
    M=Map(e,'w_%s_v11'%name.lower()); B=layout.blocks(M); o,_=objects(e.raw('w_%s_v11|output\\save.boobspc'%name.lower()),PAD.search)
    G=smooth([(p,h) for p,h,_ in B],[(n,x,y) for n,L in o.items() for x,y in L],[t for *_,t in B]); W=World(M.H,M.SX,M.zones,np.concatenate([h for _,h in G])); d=height_error(W,b)
    if d>40: sys.exit('ground heights are off by %d: this map has another height scale'%d)
    new,cz,dz,put=make(get('leveldesign.scenario'),b,W,G,name,value=CONQUEST); K=lookup(get('commandzone\\leveldesign.kdt'),cz); Q=lookup(get('districtzone\\leveldesign.kdt'),dz); new2=make(second(D,get,donor),b,W,G,name,lambda *a:0)[0]; r=check(new,K,Q)+check(new2,K,Q); print('ground height error',round(d),'| zones and areas found by the lookup',r)
    if any(a!=n for a,n in r): sys.exit('the lookup files do not match the areas')
    return M,G,(new,new2),K,Q,put
def scenario(name,sc,donor,file,title):
    from scen_put import put,areas
    _,_,new,K,Q,_=build(name,sc,donor); areas(file,new,K,Q) if title=='-' else put(file,new,K,Q,title,donor=donor)
def plan(name,sc,donor,picture):
    import layout; from scen import zones_of
    M,G,new,_,_,put=build(name,sc,donor); S={'CommandPoints':'zone','StartingPoint':'start','StartingFOB':'','StartingCommandUnit':'','ReinforcementLocation':'arrow','AerialCorridor':'air'}
    layout.preview(M,[(p,h,0) for p,h in G],picture,[g.exterior.coords for _,_,g in zones_of(new[0])],[(S[k],p[0],p[1],r) for k,_,p,r,_ in put if S[k]]); print(picture)
def main():
    a=sys.argv[1:]; N={'maps':0,'donors':2,'convert':1,'finish':1,'finishalb':1,'scenario':5,'alb':5,'albplan':4,'plan':4,'picture':2,'ground':1,'check':1}
    if not a or N.get(a[0])!=len(a)-1: return print(__doc__)
    c,a=a[0],a[1:]
    if c=='convert': import convert; convert.run(a[0],True)
    elif c=='finish': import finish; finish.run(a[0],True)
    elif c=='finishalb': import finish; finish.run(a[0],True,alb=True)
    elif c=='picture': import preview; preview.run(*a)
    elif c=='ground': import ground; ground.run(*a)
    elif c=='check': from nav_fix import WMap,report; report(WMap(a[0]))
    else: globals()[c](*a)
if __name__=='__main__': main()
