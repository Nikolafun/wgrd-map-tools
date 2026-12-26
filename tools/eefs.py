"""Wargame: European Escalation files, resolved over all patches (newest wins). Read only."""
import os,re,struct,mmap,pickle,sys
def walk1(path):
    f=open(path,'rb'); d=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
    if d[:4]!=b'edat': return d,{}
    do,dl,fo,fl=struct.unpack_from('<IIII',d,25); p=do; end=do+dl; dirs=[]; ends=[]; out={}
    while p+8<=end:
        g,sz=struct.unpack_from('<II',d,p); q=p+8; s=p
        if g==0:
            off,size=struct.unpack_from('<II',d,q); q+=9; e=d.find(b'\0',q); n=d[q:e]; q=e+1; q+=(q-s)&1; out[(b''.join(dirs)+n).decode('latin1')]=(fo+off,size); p=q
            while ends and p>=ends[-1]: ends.pop(); dirs.pop()
        else:
            ends.append(p+sz if sz else (ends[-1] if ends else end)); e=d.find(b'\0',q); n=d[q:e]; q=e+1; q+=(q-s)&1; dirs.append(n); p=q
    return d,out
def chain(root): # patch folders are <from>/<to>: the depth from the first release gives the age
    base=os.path.join(root,'Data','PC'); nx={a:[b for b in os.listdir(os.path.join(base,a)) if os.path.isdir(os.path.join(base,a,b))] for a in os.listdir(base) if os.path.isdir(os.path.join(base,a))}
    to={b for v in nx.values() for b in v}; D={a:0 for a in nx if a not in to}; w=list(D)
    while w:
        a=w.pop()
        for b in nx.get(a,[]):
            if D.get(b,-1)<D[a]+1: D[b]=D[a]+1; w.append(b)
    return D
class EE:
    def __init__(s,root,cache=None):
        s.root=root; s.open={}
        if cache and os.path.exists(cache): s.ix=pickle.load(open(cache,'rb')); return
        L=[]
        for a,_,F in os.walk(root):
            for f in F:
                if f.lower().endswith('.dat') and os.path.getsize(os.path.join(a,f))>64: L.append(os.path.relpath(os.path.join(a,f),root).replace(os.sep,'/'))
        s.ix={}; D=chain(root)
        def order(r):
            q=r.split('/')
            if q[0]=='Maps': return (-1,0,r)
            n=[x for x in q[2:-1]]; return (D.get(n[-1],-1) if n else -1,len(n),r)
        for r in sorted(L,key=order):
            try: _,o=walk1(os.path.join(root,r))
            except Exception as e: print('skip',r,e,file=sys.stderr); continue
            pre=r.split('/')[-1][:-4].lower()+'|' if r.startswith('Maps/') or re.search(r'/W_[^/]*$',r) else ''
            for k,(x,z) in o.items(): s.ix.setdefault(pre+k.lower(),[]).append((r,x,z))
        if cache: pickle.dump(s.ix,open(cache,'wb'),4)
    def raw(s,k,i=-1):
        r,x,z=s.ix[k.lower()][i]
        if r not in s.open: f=open(os.path.join(s.root,r),'rb'); s.open[r]=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
        return bytes(s.open[r][x:x+z])
    def find(s,rx): return [k for k in s.ix if re.search(rx,k)]
