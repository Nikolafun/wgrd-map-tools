"""An imported map (.wmap of the toolkit): open, replace files inside, save with every size and checksum right.
Refuses to write when anything does not add up."""
import sqlite3,json,hashlib,struct,os
from ee2alb import ents
U=struct.unpack_from; sha=lambda b:hashlib.sha256(b).hexdigest(); md=lambda b:hashlib.md5(b).digest()
class WMap:
    def __init__(s,path):
        s.path=path; c=sqlite3.connect('file:%s?mode=ro&immutable=1'%os.path.abspath(path).replace('?','%3f').replace('#','%23'),uri=True); s.body=bytes(c.execute('select body from portable_manifest').fetchone()[0]); s.m=json.loads(s.body); s.dat=bytes(c.execute('select bytes from pack').fetchone()[0]); s.new={}; s.blobs={}; s.c=c
        if sha(s.dat)!=s.m['mapBaseSha256'] or len(s.dat)!=s.m['mapBaseBytes']: raise ValueError('the map inside the wmap does not match its manifest')
        if c.execute('select count(*) from pack').fetchone()[0]!=1: raise ValueError('more than one pack')
        s.do,s.dl,s.fo,s.fl=U('<4I',s.dat,25); s.R=ents(s.dat,s.do,s.dl); s.E={k:U('<QQ',s.dat,r) for k,r in s.R.items()}
    def names(s): return list(s.R)
    def find(s,end): 
        k=[k for k in s.R if k.endswith(end)]
        if len(k)!=1: raise KeyError((end,k))
        return k[0]
    def get(s,end): k=s.find(end); a,n=s.E[k]; return s.new.get(k) or s.dat[s.fo+a:s.fo+a+n]
    def put(s,end,b): s.new[s.find(end)]=bytes(b)
    def resources(s,end): return [r for r in s.m['resources'] if r['vpath'].endswith(end)]
    def res(s,r): return s.blobs.get(r['vpath']) or bytes(s.c.execute('select bytes from portable_blob where sha256=?',(r['sha256'],)).fetchone()[0])
    def put_res(s,r,b): s.blobs[r['vpath']]=bytes(b)
    def build(s):
        h=bytearray(s.dat[:s.fo]); out=[]; at=0; T={}
        for k,(a,n) in sorted(s.E.items(),key=lambda t:t[1][0]):
            c=s.new.get(k) or s.dat[s.fo+a:s.fo+a+n]; r=s.R[k]
            if k not in s.new and md(c)!=h[r+16:r+32]: raise ValueError('checksum of '+k)
            struct.pack_into('<QQ',h,r,at,len(c)); h[r+16:r+32]=md(c); T[k]=(at,len(c)); z=-len(c)%8192; out+=[c,bytes(z)]; at+=len(c)+z
        z=s.dat[-8192:]
        if b'-PACK\0' in z[8000:] and not z[:8000].strip(b'\0') or b'WGRD-PACK' in z: out.append(z); at+=len(z) # the toolkit's own mark at the end
        struct.pack_into('<I',h,37,at); h[49:65]=md(bytes(h[s.do:s.do+s.dl])); return b''.join([bytes(h)]+out),T
    def save(s):
        d,T=s.build(); body=s.body; q=json.loads(body); same=not s.new
        if same and d!=s.dat: raise ValueError('rebuilding the pack without a change gives another file')
        def sub(a,b):
            nonlocal body
            if body.count(a)!=1: raise ValueError('manifest: %d times %r'%(body.count(a),a[:60]))
            body=body.replace(a,b)
        sub(('"mapBaseBytes":%d,"mapBaseSha256":"%s"'%(len(s.dat),s.m['mapBaseSha256'])).encode(),('"mapBaseBytes":%d,"mapBaseSha256":"%s"'%(len(d),sha(d))).encode())
        s.c.close(); c=sqlite3.connect(s.path); c.execute('pragma journal_mode=delete'); c.execute('pragma synchronous=full')
        try:
            c.execute('update pack set bytes=?,orig_len=?',(d,len(d)))
            for k,(a,n) in T.items():
                if c.execute('update entry set offset=?,size=? where vpath=?',(a,n,k)).rowcount!=1: raise ValueError('entry '+k)
            for r in s.m['resources']:
                x=s.blobs.get(r['vpath'])
                if x is None or sha(x)==r['sha256']: continue
                sub(('"bytes":%d,"sha256":"%s"'%(r['bytes'],r['sha256'])).encode(),('"bytes":%d,"sha256":"%s"'%(len(x),sha(x))).encode()); c.execute('insert or ignore into portable_blob values(?,?)',(sha(x),x)); c.execute('delete from portable_blob where sha256=?',(r['sha256'],))
            json.loads(body); c.execute('update portable_manifest set body=?,sha256=?',(body,sha(body))); c.commit()
        except: c.rollback(); raise
        finally: c.close()
        s.__init__(s.path); return s
    def check(s):
        bad=[k for k,(a,n) in s.E.items() if md(s.dat[s.fo+a:s.fo+a+n])!=s.dat[s.R[k]+16:s.R[k]+32]]
        for r in s.m['resources']:
            b=s.c.execute('select bytes from portable_blob where sha256=?',(r['sha256'],)).fetchone()
            if b is None or len(b[0])!=r['bytes'] or sha(b[0])!=r['sha256']: bad.append(r['vpath'])
        for k,a,n in s.c.execute('select vpath,offset,size from entry').fetchall():
            if s.E.get(k)!=(a,n): bad.append('entry '+k)
        return bad
def mapinfo(b):
    """mapinfo.win -> header, [(tag, id, data)]"""
    if b[:8]!=b'INFOI0\r\n': raise ValueError('mapinfo')
    v,n,l=U('<III',b,8); p=20; R=[]
    for _ in range(n): t=b[p:p+4]; i,z=U('<II',b,p+4); R.append((t,i,b[p+12:p+12+z])); assert b[p+12+z:p+16+z]==t; p+=16+z
    assert p==len(b) and l==len(b)-20,(p,len(b),l); return v,R
def mapinfo_write(v,R): B=b''.join(t+struct.pack('<II',i,len(d))+d+t for t,i,d in R); return b'INFOI0\r\n'+struct.pack('<III',v,len(R),len(B))+B
