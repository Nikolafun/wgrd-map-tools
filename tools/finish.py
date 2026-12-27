"""run(map.wmap, write): everything a freshly imported EE map needs, in the right order. Safe to run twice."""
import struct,zlib,hashlib,re,sys,numpy as np
from fmt import N,full,ndf_edit,lev,raw_
from wmap import WMap
U=struct.unpack_from
VOLD=b'TVertex__Position_3f__NormalIn01_4ubn__BlW_4ubn__BlIdx_4ub__TexCoord0_2wn__TexPackedAtlas0_4ubn'; VNEW=b'TVertex__Position_3f__NormalIn01_4ubn__TexCoord0_2wn__TexPackedAtlas0_4ubn__MatIdx_4ub'
LIGHT={b'LightingEnvironmentName':b'RD_morning_light',b'PostProcessName':b'RD_morning_PostProcess',b'WarRoomPostProcessName':b'RD_morning_PostProcess'}
def picture(b,fn): # new picture data in the same layout
    f,w,h,M=lev(b); 
    if len(M)!=1: raise ValueError('picture with %d sizes'%len(M))
    q=28+((U('<H',b,26)[0]+3)&~3)+16; off,s=U('<II',b,q); x=b[off:off+s]; r=fn(raw_(x)); z=x[:8]+zlib.compress(r,9) if x[:4]==b'ZIPO' else r; hd=bytearray(b[:off]); struct.pack_into('<I',hd,q+4,len(z)); y=bytes(hd)+z; y+=bytes(-len(y)%4)
    assert raw_(lev(y)[3][0])==r; return y
def bright(r): # DXT1, 1.9 times brighter
    a=np.frombuffer(r,'<u2').reshape(-1,4).copy(); c=a[:,:2].astype(np.int32); R,G,B=c>>11,(c>>5)&63,c&31; k=1.9; g=lambda v,t:np.clip(np.round(t*(1-(1-v/t)**k)),0,t).astype(np.int32)
    n=(g(R,31)<<11)|(g(G,63)<<5)|g(B,31); four=c[:,0]>c[:,1]; idx=a[:,2].astype(np.uint32)|(a[:,3].astype(np.uint32)<<16)
    s=four&(n[:,0]<n[:,1]); n[s]=n[s][:,::-1]; idx[s]^=0x55555555; e=four&(n[:,0]==n[:,1]); idx[e]=0; s=~four&(n[:,0]>n[:,1]); n[s]=n[s][:,::-1]; idx[s]^=0x55555555&~(idx[s]>>1)
    a[:,:2]=n; a[:,2]=idx&0xffff; a[:,3]=idx>>16; return a.astype('<u2').tobytes()
def ground(r): # alpha of the ground picture: EE keeps it darker
    a=np.frombuffer(r,np.uint8).reshape(-1,16).copy(); L=np.round(255*(np.arange(256)/255)**0.3).astype(np.int32); x=a[:,:2]; hi=x[:,0]>x[:,1]; n=L[x]; e=hi&(n[:,0]<=n[:,1]); n[e,0]=np.minimum(n[e,1]+1,255); e=hi&(n[:,0]<=n[:,1]); n[e,1]=n[e,0]-1; a[:,:2]=n.astype(np.uint8); return a.tobytes()
def alpha(b): r=np.frombuffer(raw_(lev(b)[3][-1]),np.uint8).reshape(-1,16)[:,:2]; return float(r.mean())
def own_light(b): # flag 8 of an object needs two more fields in this version
    b=bytearray(b); h=U('<21I',b,0); n=0
    for base,size in((h[11],h[12]),(h[13],h[14])):
        for q in range(base,base+size,52):
            c=U('<7I',b,q+24)
            for t in set(U('<%dH'%(c[6]//2),b,c[5])):
                p=c[3]+4*t; v,=U('<I',b,p)
                if v&8: struct.pack_into('<I',b,p,v&~8); n+=1
    return bytes(b),n
def tree(b): # names inside a mesh pack
    h=U('<55I',b,0); p=h[13]; end=p+h[14]; pre=[];ends=[]; q=p+10; R={}
    while q+8<=end:
        g,sz=U('<II',b,q); s=q; r=q+8
        if g==0:
            v=b[r:r+32]; r+=32; e=b.index(b'\0',r); R[(b''.join(pre)+b[r:e]).decode('latin1').lower()]=v; r=e+1; r+=(r-s)&1; q=r
            while ends and q>=ends[-1]: ends.pop(); pre.pop()
        else: e=b.index(b'\0',r); n=b[r:e]; ends.append(q+sz if sz else (ends[-1] if ends else end)); pre.append(n); r=e+1; r+=(r-s)&1; q=r
    return h,R
def models(scenery): # meshes used by buildings, meshes used by plants - from the map's own scenery list
    F=full(N(scenery)); H,O=set(),set()
    for i,(c,o) in enumerate(F):
        D=dict(o)
        if 'RegistrationName' not in D: continue
        L=str(D.get('Layer')).split('/')[-1]; C=str(D.get('Classement')); S=H if L=='Buildings' or C=='Modeles_Allemagne/Maisons' else O if 'egetation' in C or L[0]=='#' else None
        if S is None: continue
        st=[i]; seen=set()
        while st:
            j=st.pop()
            if j in seen: continue
            seen.add(j)
            for k,v in F[j][1]:
                if k=='ModelASE': S.add(str(v).split('/')[-1].lower())
                st+=[int(r) for r in re.findall(r'#(\d+)',str(v))]
    return H,O
def walls(b,H,O,log): # building materials: the combined texture is only the picture here, no shine
    h=list(U('<55I',b,0)); assert hashlib.md5(b[32:]).digest()==b[16:32]; o,s=h[19],h[20]; I=(9,10,22,25,28,31,34,37,39,42,44,47,49,52); nxt=min(h[i] for i in I if h[i]>o); old=b[o:o+s]; F0=full(N(old))
    if len(F0)<2 or 'CombinedDSTexture' not in str(F0): return b
    q=N(old)
    if 'diffuseTextureNoAlpha' not in q.S: return b
    _,R=tree(b); VL=F0[0][1][0][1]; ob=[int(str(x).strip('#')) if '#' in str(x) else None for x in VL]; A,P=set(),set()
    for n,v in R.items():
        k=n.split('\\')[-1]; m=U('<4H',v,24)[2]; st,cn=U('<2H',b,h[28]+4*m); M={U('<4H',b,h[31]+12*i)[1] for i in range(st,st+cn)}; (A if k in H else P if k in O else set()).update(M)
        if k in H and k in O: P.update(M)
    w={ob[i] for i in A-P if ob[i] is not None}; r0=q.r; base,_=q.T[b'OBJE']; a_=struct.pack('<II',7,q.S.index('CombinedDSTexture')); b_=struct.pack('<II',7,q.S.index('diffuseTextureNoAlpha')); cnt=[0]
    def obj(c):
        c=bytearray(c); p=0; k=0
        while p<len(c):
            s0=p; p+=4
            while U('<I',c,p)[0]!=0xABABABAB: _,e=q.val(base+p+4); p=e-base
            p+=4
            if k in w and a_ in c[s0:p]: c[s0:p]=c[s0:p].replace(a_,b_); cnt[0]+=1
            k+=1
        return bytes(c)
    new=ndf_edit(old,obj=obj)
    if not cnt[0]: return b
    log('building materials changed',cnt[0]); d=max(0,(len(new)-(nxt-o)+3)&~3); r=bytearray(b[:o]+new+bytes(nxt-o+d-len(new))+b[nxt:]); h[20]=len(new); h[3]+=d
    for i in I:
        if h[i]>=nxt: h[i]+=d
    struct.pack_into('<55I',r,0,*h); r[16:32]=hashlib.md5(bytes(r[32:])).digest(); return bytes(r)
def looks(w,log=print,alb=False):
    R=w.resources; sc,=R('/scenery.ndfbin'); s=w.res(sc); x=ndf_edit(s,lambda v:VNEW if v==VOLD else v,tabs=(b'STRG',b'TRAN'))
    if full(N(x))!=full(N(s)): w.put_res(sc,x); log('building mesh format set')
    gs,=R('/graphicsettings.ndfbin'); g=w.res(gs)
    def light(v):
        k=re.match(rb'\$/EugMap/[^/]+/Imported(\w+)$',v); return b'$/M3D/GraphicSettings/'+LIGHT[k[1]] if k and k[1] in LIGHT else v
    x=ndf_edit(g,light); first=full(N(x))!=full(N(g))
    if first: w.put_res(gs,x); log('light: Red Dragon morning')
    n=0
    for k in [k for k in w.names() if k.endswith('.boobspc')]:
        y,c=own_light(w.get(k)); n+=c
        if c: w.put(k,y)
    log('object light flags cleared',n)
    if alb: return w # its pictures, ground and building materials are right as they are
    if first: # pictures change every time, so only together with the first light change
        for r in w.m['resources']:
            if r['role']=='preview': w.put_res(r,picture(w.res(r),bright)); log('brighter',r['vpath'].split('/')[-1])
        d=w.get('div_map.tgv_pc'); y=picture(d,ground); log('ground picture',round(alpha(d)),'->',round(alpha(y))); w.put('div_map.tgv_pc',y)
    H,O=models(s)
    for r in w.m['resources']:
        if r['vpath'].endswith('.spk'):
            b=w.res(r); y=walls(b,H,O,log)
            if y!=b: w.put_res(r,y)
    return w
def run(path,write,log=print,alb=False):
    import nav_fix,floor_fix
    w=looks(WMap(path),log,alb)
    if write: w=w.save(); 
    if any(k.endswith('occlusioninfo_objectsonly.kdt') for k in w.names()): w=floor_fix.run(w,floor_fix.game_frame(),log); w=w.save() if write else w
    else: log('no bridges on this map')
    w=nav_fix.run(w,top=564435. if alb else 43000.)
    if write: w=w.save(); nav_fix.report(w); log('damaged files:',w.check() or 'none')
