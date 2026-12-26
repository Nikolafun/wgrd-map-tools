"""File formats of the Eugen engine that the converter needs: EDAT, CNDF, textures, scenarios, area lookup trees."""
import struct,zlib,re,mmap,hashlib,os
import numpy as np
U=struct.unpack_from
def walk(path):
    f=open(path,'rb'); d=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
    do,dl,fo,fl=struct.unpack_from('<IIII',d,25); p=do; end=do+dl; dirs=[]; ends=[]; out={}
    while p<end:
        g,sz=struct.unpack_from('<II',d,p); q=p+8
        if g==0:
            off,size=struct.unpack_from('<QQ',d,q); q+=32; e=d.find(b'\0',q); n=d[q:e].decode('latin1'); out[''.join(dirs)+n]=(fo+off,size); L=e+1-p; p+=L+(L&1)
            while ends and p>=ends[-1]: dirs.pop(); ends.pop()
        else:
            e=d.find(b'\0',q); n=d[q:e].decode('latin1'); L=e+1-p; dirs.append(n); ends.append(p+sz if sz else (ends[-1] if ends else end)); p+=L+(L&1)
    return d,out

def walk1(path):
    f=open(path,'rb'); d=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
    do,dl,fo,fl=struct.unpack_from('<IIII',d,25); p=do; end=do+dl; dirs=[]; ends=[]; out={}
    while p+8<=end:
        g,sz=struct.unpack_from('<II',d,p); q=p+8; s=p
        if g==0:
            off,size=struct.unpack_from('<II',d,q); q+=9; e=d.find(b'\0',q); n=d[q:e]; q=e+1; q+=(q-s)&1; out[(b''.join(dirs)+n).decode('latin1')]=(fo+off,size); p=q
            while ends and p>=ends[-1]: ends.pop(); dirs.pop()
        else:
            ends.append(p+sz if sz else (ends[-1] if ends else end)); e=d.find(b'\0',q); n=d[q:e]; q=e+1; q+=(q-s)&1; dirs.append(n); p=q
    return d,out

def raw(b):
    return b if U('<I',b,12)[0]==0 else b[:40]+zlib.decompressobj().decompress(b[44:])
class N:
    def __init__(s,b):
        r=s.r=raw(b); foot,hs,tot=U('<QQQ',b,16); 
        i=r.rindex(b'TOC0'); n,=U('<I',r,i+4); s.T={r[i+8+24*k:i+12+24*k]:U('<QQ',r,i+16+24*k) for k in range(n)}
        def st(t):
            p,z=s.T[t]; e=p+z; L=[]
            while p<e: l,=U('<I',r,p); L.append(r[p+4:p+4+l].decode('latin1')); p+=4+l; p+=4 if t==b'PROP' else 0
            return L
        s.S=st(b'STRG'); s.X=st(b'TRAN'); s.C=st(b'CLAS'); s.P=st(b'PROP'); s.O=[]; p,z=s.T[b'OBJE']; e=p+z
        while p<e:
            c,=U('<I',r,p); p+=4; o=[]
            while U('<I',r,p)[0]!=0xABABABAB: k,=U('<I',r,p); v,p=s.val(p+4); o.append((s.P[k],v))
            p+=4; s.O.append((s.C[c],o))
    def val(s,p):
        r=s.r; t,=U('<I',r,p); q=p+4
        if t==9:
            k,=U('<I',r,q)
            if k==0xBBBBBBBB: return '#%d'%U('<I',r,q+4)[0] if U('<I',r,q+4)[0]!=0xffffffff else None,q+12
            return '$'+s.X[U('<I',r,q+4)[0]],q+8
        if t==7: return s.S[U('<I',r,q)[0]],q+4
        if t==0x1c: return 'file:'+s.S[U('<I',r,q)[0]],q+4
        if t in(8,0x14): l,=U('<I',r,q); return (r[q+4:q+4+l].decode('utf-16le') if t==8 else r[q+4:q+4+l].hex()),q+4+l
        if t==0x11:
            c,=U('<I',r,q); q+=4; L=[]
            for _ in range(c): v,q=s.val(q); L.append(v)
            return L,q
        if t==0x12:
            c,=U('<I',r,q); q+=4; L=[]
            for _ in range(c): k,q=s.val(q); v,q=s.val(q); L.append((k,v))
            return L,q
        if t==0x22: k,q=s.val(q); v,q=s.val(q); return (k,v),q
        if t in(0,): return bool(r[q]),q+1
        if t==1: return r[q],q+1
        if t in(2,3): return U('<i',r,q)[0],q+4
        if t==5: return round(U('<f',r,q)[0],3),q+4
        z={6:8,0xb:12,0xc:16,0xe:8,0xf:16,0xa:16,0xd:4,0x13:8,0x18:2,0x19:2,0x1a:16,0x1d:8,0x21:8,0x1f:8,0x23:8,4:2,0x1b:4}[t]; return r[q:q+z].hex(),q+z
def imports(n):
    r=n.r; p,z=n.T[b'IMPR']; R={}
    def node(q,path):
        t,i,c=struct.unpack_from('<IiI',r,q); path=path+[n.X[t]]
        if i!=-1: R[i]='/'.join(path)
        for o in struct.unpack_from('<%dI'%c,r,q+12): node(q+12+o,path)
    if z: node(p,[])
    return R
def full(n):
    R=imports(n); f=lambda v: v if not isinstance(v,str) else ('@'+R[n.X.index(v[1:])] if v.startswith('$') and v[1:] in n.X and n.X.index(v[1:]) in R else v)
    w=lambda v:[w(x) for x in v] if isinstance(v,list) else tuple(w(x) for x in v) if isinstance(v,tuple) else f(v)
    return [(c,[(k,w(v)) for k,v in o]) for c,o in n.O]
def ndf_edit(b,strs=lambda x:x,obj=None,tabs=(b'STRG',)): # other strings, changed objects; keeps the packing of the block
    r=raw(b); z=U('<I',b,12)[0]; i=r.rindex(b'TOC0'); n,=U('<I',r,i+4); T=[(r[i+8+24*k:i+16+24*k],*U('<QQ',r,i+16+24*k)) for k in range(n)]
    order=sorted(T,key=lambda t:t[1]); out=bytearray(r[:order[0][1]]); at={}; last_=order[0][1]
    for t,a,s in order:
        out+=r[last_:a]; c=r[a:a+s]
        if t[:4] in tabs:
            p=0; O=b''
            while p<len(c): l,=U('<I',c,p); x=strs(c[p+4:p+4+l]); O+=struct.pack('<I',len(x))+x; p+=4+l
            c=O
        if t[:4]==b'OBJE' and obj: c=obj(c)
        at[t]=(len(out),len(c)); out+=c; last_=a+s
    out+=r[last_:i]; foot=len(out); out+=b'TOC0'+struct.pack('<I',n)+b''.join(t+struct.pack('<QQ',*at[t]) for t,a,s in T)+r[i+8+24*n:]
    struct.pack_into('<QQQ',out,16,foot,40,len(out))
    if z==0: return bytes(out)
    body=bytes(out[40:]); return bytes(out[:40])+struct.pack('<I',len(body))+zlib.compress(body,9)
def lev(x):
    v,=U('<I',x,0); m,L=U('<HH',x,24); fmt=x[28:28+L]; q=28+((L+3)&~3)+(16 if v==2 else 0); o=U('<%dI'%m,x,q); s=U('<%dI'%m,x,q+4*m); w,h=U('<II',x,8); return fmt,w,h,[x[a:a+b] for a,b in zip(o,s)]
def raw_(b): return zlib.decompressobj().decompress(b[8:]) if b[:4]==b"ZIPO" else b
def areas(b):
    q=40; n=U('<I',b,q+12)[0]; q+=16; L=[]
    for _ in range(n):
        c,=U('<I',b,q); q+=4; A=[]
        for _ in range(c):
            i,l=U('<2I',b,q+8); nm=b[q+16:q+16+l]; q+=16+((l+3)&~3); ctr=U('<3f',b,q+4); e=b.index(b'AREA\0\0\0\0AREAEND0',q); A.append((i,nm,ctr,b[q:e])); q=e+16
        L.append(A)
    return L,q

def geo(bd):
    q=16; ns,=U('<I',bd,q+4); p=q+8; subs=[U('<4I',bd,p+16*i) for i in range(ns)]; p+=16*ns; assert bd[p:p+4]==b'AREA'; br=U('<4I',bd,p+4); p+=20; ln=U('<2I',bd,p+4); p+=12; nv,nt=U('<2I',bd,p+4); p+=12
    V=np.frombuffer(bd[p:p+20*nv],'<f4').reshape(-1,5); p+=20*nv; assert bd[p:p+4]==b'AREA'; T=np.frombuffer(bd[p+4:p+4+12*nt],'<u4').reshape(-1,3); rest=bd[p+4+12*nt:]; return subs,br,ln,V,T,rest
# writes the lookup tree of areas: triangles (x,y) with the number of their area
P_=struct.pack
def comp(b): return zlib.compress(bytes(b),9)
def blob_(b): return P_('<I',len(b))+comp(b)
def enc_idx(I):
    M=list(range(8)); L=0; N_=[]
    def by(q):
        if len(N_)&1==0: N_.extend((q&15,q>>4))       # whole byte
        else: N_.extend((q>>4,q&15))                   # split over two bytes: high part first
    for v in I:
        if v in M: k_=M.index(v); M.pop(k_); N_.append(k_)
        else:
            d=v-L
            if 0<=d<7: N_.append(8+d)
            else:
                N_.append(15)
                if -64<=d<=64: by(d+64)
                else: assert -16000<d<16000; by(((d>>8)+64)|0x80); by(d&255)
            M.pop()
        M.insert(0,v); L=v
    if len(N_)&1: N_.append(0)
    return bytes(N_[i]|N_[i+1]<<4 for i in range(0,len(N_),2))+b'\0'
def build(tris,ids): # tris (n,3,2), ids (n) = height in 1000, or real heights (n,3)
    tris=np.asarray(tris,float); z=np.asarray(ids,float)*1000. if np.ndim(ids)==1 else np.asarray(ids,float); z=np.repeat(z,3).reshape(-1,3) if z.ndim==1 else z; lo=np.array([*tris.reshape(-1,2).min(0),0 if np.ndim(ids)==1 else z.min()-50]); hi=np.array([*tris.reshape(-1,2).max(0),max(1000.,z.max()) if np.ndim(ids)==1 else z.max()+50]); lo32=np.array(lo,'<f4'); hi32=np.array(hi,'<f4'); lo,hi=lo32.astype(float),hi32.astype(float)
    p=np.concatenate([tris,z.reshape(-1,3,1)],2).reshape(-1,3); q=np.clip(np.round((p-lo)/(hi-lo)*32767),0,32767).astype(int)
    u={}; I=[]
    for t in map(tuple,q): I.append(u.setdefault(t,len(u)))
    O=np.array(list(u)); n=len(O); R=O.copy(); R[1:]=O[1:]-O[:-1]; R&=0x7fff
    v1=P_('<IHH',n,0x7fff,0)+R.astype('<u2').tobytes()+bytes(n-2); v1+=b'\xff'*(8+12*n-len(v1)); v2=bytes.fromhex('f5fffd7f')*n
    V_=(lo+(hi-lo)*O/32767)[np.array(I).reshape(-1,3)][:,:,:2]; mn,mx=V_.min(1),V_.max(1); eps=(hi-lo)[:2]*2/32767
    T=bytearray(); Nn=bytearray(); ref=[0,0,0]; cnt=[0,0,0]
    def leaf(t):
        t=sorted(int(x) for x in t); k_=len(t)-1; Nn.extend(bytes([0x80|k_]) if k_<31 else bytes([0x9f,k_-0 if k_-0<256 else 1/0])); prev=None
        for x in t:
            if prev is None or not 0<=x-prev+64<128: T.extend((0x80000000|x).to_bytes(4,'big'))
            else: T.append(x-prev+64)
            prev=x
        cnt[0]+=1; cnt[1]+=len(t)
    def node(t,cl,ch,d,root=False):
        nonlocal ref
        best=None
        if (len(t)>5 and d<16) or root:
            for ax in(0,1):
                c=np.concatenate([mn[t,ax]-eps[ax]*1.5,mx[t,ax]+eps[ax]*1.5]); c=c[(c>cl[ax])&(c<ch[ax])]
                for s in (np.quantile(c,np.linspace(.05,.95,19)) if len(c) else []):
                    s16=int(np.clip(round((s-lo[ax])/(hi[ax]-lo[ax])*32767),1,32766)); s=lo[ax]+(hi[ax]-lo[ax])*s16/32767
                    if not cl[ax]<s<ch[ax]: continue
                    a=(mn[t,ax]<=s+eps[ax]).sum(); b=(mx[t,ax]>=s-eps[ax]).sum(); f=(s-cl[ax])/(ch[ax]-cl[ax]); w=a*f+b*(1-f)
                    if not a or not b: continue
                    if best is None or w<best[0]: best=(w,ax,s16,s,a,b)
        if best is None or (not root and best[0]>len(t)*.8 and len(t)<60): return leaf(t)
        _,ax,s16,s,_,_=best; d_=s16-ref[ax]; neg=d_<0; a_=abs(d_)
        if a_>65535: raise ValueError
        by=0x40|ax<<3|(2 if neg else 0)
        if a_<512: Nn.extend((by|a_>>8,a_&255))
        else: Nn.extend((by|4,a_>>8,a_&255))
        ref[ax]=s16; keep=list(ref); t=np.asarray(t); lo_t=t[mn[t,ax]<=s+eps[ax]]; hi_t=t[mx[t,ax]>=s-eps[ax]]
        c2=list(ch); c2[ax]=s; c3=list(cl); c3[ax]=s
        if root: root_.extend((ax,s))
        node(hi_t,c3,ch,d+1); ref=list(keep); node(lo_t,cl,c2,d+1) # the side above the split comes first
    root_=[]
    node(np.arange(len(tris)),lo[:2].tolist(),hi[:2].tolist(),0,True)
    A=bytearray()
    def pad():
        while len(A)&3: A.append(0)
    s1=blob_(v1); s2=blob_(v2); A+=P_('<I',len(s1))+s1+P_('<I',len(s2))+s2; pad(); D={}
    def tab(k_): D[k_]=len(A); A.extend(P_('<I',0))
    tab('VertexBufferIndexes'); D['IndexBuffer']=len(A); e=blob_(enc_idx(I)); A+=P_('<2I',len(I),len(e))+e; pad(); tab('IndexBufferIndexes')
    D['TriangleIndexLists']=len(A); e=blob_(T); A+=P_('<I',len(e))+e; pad(); tab('TriangleIndexBufferIndexes'); D['MainNode']=len(A); ax,s=root_
    for f,v in((1,hi[1]),(0x20000001,lo[1]),(0,hi[0]),(0x20000000,lo[0]),(2,hi[2]),(0x20000002,lo[2]),(0x50000000|ax,s)): A+=P_('<If',f,v)
    tab('CompressedSubtreeIndexBuffer'); D['CompressedSubtrees']=len(A); e=blob_(Nn); A+=P_('<I',len(e))+e
    return bytes(A),{**{'OffsetOf'+k_:v for k_,v in D.items()},'BoundingBoxMin':lo32.tobytes(),'BoundingBoxMax':hi32.tobytes(),'TriangleCount':len(tris)},cnt
def kdt(old,tris,ids): # old: a file of the game, the frame around the data is kept
    j=old.index(b'EUG0'); b=old[j:]; A,D,cnt=build(tris,ids); r=b; assert U('<I',b,12)[0]==0; i=r.rindex(b'TOC0'); nt,=U('<I',r,i+4); TT=[(r[i+8+24*k_:i+16+24*k_],*U('<QQ',r,i+16+24*k_)) for k_ in range(nt)]; n=N(b)
    a,s=n.T[b'OBJE']; o=bytearray(r[a:a+s]); out=bytearray(o[:4]); p=a+4
    while U('<I',r,p)[0]!=0xABABABAB:
        pr,=U('<I',r,p); nm=n.P[pr]; v,e=n.val(p+4); t=r[p:e]
        if nm=='Storage': assert U('<I',r,p+4)[0]==0x14; t=t[:8]+P_('<I',len(A))+A
        elif nm in D: t=t[:8]+(P_('<I',D[nm]) if isinstance(D[nm],int) else D[nm]); assert len(t)==e-p
        out+=t; p=e
    out+=r[p:p+4]; assert p+4==a+s,(p+4,a+s)
    body=bytearray(); at={}; last_=min(t[1] for t in TT); body+=r[:last_]
    for t,a_,s_ in sorted(TT,key=lambda t:t[1]): body+=r[last_:a_]; c_=bytes(out) if t[:4]==b'OBJE' else r[a_:a_+s_]; at[t]=(len(body),len(c_)); body+=c_; last_=a_+s_
    body+=r[last_:i]; foot=len(body); body+=b'TOC0'+P_('<I',nt)+b''.join(t+P_('<QQ',*at[t]) for t,_,_ in TT)+r[i+8+24*nt:]; struct.pack_into('<QQQ',body,16,foot,40,len(body)); return old[:j]+bytes(body),cnt
