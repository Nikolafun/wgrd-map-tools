"""scen_sort.py FOLDER KEY=SCENARIO ...  : the game lists added maps in the order of their scenario names. This gives a scenario a name
of the same length with a sort letter: LMLX__3x3_Muju_copy1 -> LMLX_1_3x3... Close the scenario in the toolkit first."""
import re,sys,os,sqlite3,shutil,json
from fmt import ndf_edit,raw,N
def rename(path,key,log=print):
    f=os.path.basename(path)[:-len('.wscenario')]; assert re.match(r'[A-Z]{4}_',f) and len(key)==1; new='LMLX_'+key+f[6:]
    if new==f: return path
    A=[(f.encode(),new.encode()),(f.lower().encode(),new.lower().encode())]
    def rb(b):
        for a,z in A: b=b.replace(a,z)
        return b
    rs=lambda s:rb(s.encode()).decode(); t='/tmp/sort.db'; shutil.copyfile(path,t); c=sqlite3.connect(t); n=0
    sid,mid,nm,reg=c.execute('select scenario_id,map_id,name,registration from scenario').fetchone(); r2=rb(reg); json.loads(r2); c.execute('update scenario set scenario_id=?,registration=?',(rs(sid),r2))
    for i,v,t2,k,p in c.execute('select rowid,vpath,target,kind,payload from record').fetchall():
        q=p
        if v.endswith('.ndfbin') and p:
            if raw(ndf_edit(p,lambda x:x))!=raw(p): raise ValueError('cannot rewrite '+v)
            q=ndf_edit(p,rb); n+=N(q).S!=N(p).S
        c.execute('update record set vpath=?,target=?,payload=? where rowid=?',(rs(v),rs(t2),q,i))
    for i,v in c.execute('select rowid,vpath from dependency').fetchall(): c.execute('update dependency set vpath=? where rowid=?',(rs(v),i))
    c.commit(); left=[v for v, in c.execute('select vpath from record') if f.lower() in v.lower()]; assert not left and c.execute('pragma integrity_check').fetchone()[0]=='ok'; c.close()
    z=os.path.join(os.path.dirname(path),new+'.wscenario'); assert not os.path.exists(z); shutil.copyfile(t,z); log(f,'->',new,'| files with changed names',n,'| id',sid,'->',rs(sid)); return z
if __name__=='__main__':
    for a in sys.argv[2:]: k,s=a.split('=',1); rename(os.path.join(sys.argv[1],s+'.wscenario'),k)
