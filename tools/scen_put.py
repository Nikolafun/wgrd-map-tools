"""put(file.wscenario, scenario, zone lookup, area lookup, name): writes a built scenario into the toolkit's scenario file
and repairs the names that the toolkit writes wrong after a change of the map (else the game does not find scripts and videos)."""
import re,os,json,sqlite3,shutil,tempfile,functools
from fmt import U,N,ndf_edit,raw
def strings(b): return N(b).S+N(b).X
def fixer(reg):
    """The toolkit writes the id of the new map wherever the name of the old map stood, also inside names of scenarios. Names of
    the scenario get its own id back, the dialogue file is the one of the base scenario, everything else belongs to the map.
    A base such as _3x3_Chongju_Alt lies on the map _3x3_Chongju: the rest (_Alt) is no part of any name of the new map."""
    M=reg['target_path_token'].encode(); new=reg['new_id'].encode(); var,mp=reg['donor_variant'],reg['donor_map']; rest=var[len(mp):].encode() if var.lower().startswith(mp.lower()) else b''; don=var.encode()
    old=new.split(b'_',1)[0]+b'_'+M+rest+b'_copy'+re.search(r'_copy(\d+)$',reg['new_id'])[1].encode()
    def fix(x):
        x=x.replace(old,new)
        if rest: x=x.replace(M+rest,M)
        return re.sub(rb'^Patchable/Map/'+re.escape(M)+rb'(_Destruction)?/scripting/Dialog$',b'Patchable/Map/'+don+b'/scripting/Dialog',x).replace(M+b'_Destruction/CutSceneVideos',M+b'/CutSceneVideos')
    return fix
def on_copy(f): # SQLite wants to delete its journal, which is not allowed in every folder: work on a copy, then write the bytes back
    @functools.wraps(f)
    def g(path,*a,**k):
        d=tempfile.mkdtemp(); t=os.path.join(d,'s.db'); shutil.copyfile(path,t); r=f(t,*a,**k)
        if os.path.exists(path+'-journal'): raise ValueError('the scenario is open in the toolkit')
        with open(t,'rb') as i,open(path,'wb') as o: shutil.copyfileobj(i,o)
        shutil.rmtree(d); return r
    return g
@on_copy
def areas(path,scenario,cz,dz,log=print):
    '''only the areas and items, before the scenario is moved to the new map: the toolkit refuses zones that lie outside of it'''
    c=sqlite3.connect(path); con,des=scenario if isinstance(scenario,tuple) else (scenario,)*2; n=0
    for end,b in(('leveldesign.scenario',con),('_destruction/leveldesign.scenario',des),('commandzone/leveldesign.kdt',cz),('districtzone/leveldesign.kdt',dz)): n+=c.execute('update record set payload=? where vpath like ?',(b,'%'+end)).rowcount
    c.commit(); c.close(); log('areas written, files',n)
@on_copy
def put(path,scenario,cz,dz,name,log=print,donor=None):
    c=sqlite3.connect(path); reg=json.loads(c.execute('select registration from scenario').fetchone()[0])
    if not reg['target_wmap']: raise ValueError('the scenario is not attached to an imported map yet')
    if donor and reg['donor_variant'].lower()!=donor.lower(): raise ValueError('this scenario was cloned from %s, not from %s'%(reg['donor_variant'],donor))
    n=0
    con,des=scenario if isinstance(scenario,tuple) else (scenario,)*2 # conquest counts zones, destruction and economy give their income
    for end,b in(('leveldesign.scenario',con),('_destruction/leveldesign.scenario',des),('commandzone/leveldesign.kdt',cz),('districtzone/leveldesign.kdt',dz)): n+=c.execute('update record set payload=? where vpath like ?',(b,'%'+end)).rowcount
    log('files written',n); c.execute("update record set payload=? where kind='dic_text'",(name.encode(),)); reg['display_name']=name; c.execute('update scenario set name=?,registration=?',(name,json.dumps(reg,separators=(',',':')).encode())); fix=fixer(reg); left=set()
    for v,t,p in c.execute("select vpath,target,payload from record where vpath like '%.ndfbin'").fetchall():
        if not p: continue
        if raw(ndf_edit(p,lambda x:x))!=raw(p): raise ValueError('cannot rewrite '+v)
        q=ndf_edit(p,fix); a,b=N(p).S,N(q).S; d=[(x,y) for x,y in zip(a,b) if x!=y]
        for x,y in d: log('  ',v[-45:],x,'->',y)
        if d: c.execute('update record set payload=? where vpath=? and target=?',(q,v,t))
        left|={x for x in b if re.search(r'(?i)_map_[0-9a-f]{32}_copy|patchable/map|scenario/',x)}
    c.commit(); ok=c.execute('pragma integrity_check').fetchone()[0]; c.close(); log('names used now',sorted(left)); log('file',ok); return n
