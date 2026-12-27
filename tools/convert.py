"""run(EE map, e.g. e3_demo, write)
EE map -> an AirLand map file in the import folder. The toolkit then imports it from there."""
import sys,os,re,zlib,hashlib,struct,shutil,pickle,time
from ee2alb import convert,pack,mesh_drop
import numpy as np
from fmt import N,ndf_edit,walk,kdt
from floor import triangles
from floor_fix import sink
from eefs import EE
from wmap import mapinfo
import settings
PC='Maps/wargame/PC/'
SLOT={(3,3):'Carte_multi_Couloir_03_v11.dat',(4,4):'Z_04_Dalarna_v11.dat'} # an AirLand map of the same size
def materials(b): # the texture folder of the EE bridges and lods
    U=struct.unpack_from; h=list(U('<55I',b,0)); o,end=h[19],h[22]; m=ndf_edit(b[o:o+h[20]],strs=lambda x:x.replace(b'GenTexGroup\\Assets\\3D\\Decors\\Allemagne',b'PC\\TextureGroup\\Assets\\3D\\Decors\\Elbe')); pad=-(o+len(m))%4; d=o+len(m)+pad-end; h[20]=len(m); h[3]+=d
    for i in(9,10,22,25,28,31,34,37,39,42,44,47,49,52): h[i]+=d
    return struct.pack('<55I',*h)+b[220:o]+m+bytes(pad)+b[end:]
def mats(b): h=struct.unpack_from('<55I',b,0); return b[h[19]:h[19]+h[20]]
def to_point(b): # all corners of the mesh in one point under the ground: nothing to see
    U=struct.unpack_from; b=bytearray(b); h=U('<55I',b,0); own=hashlib.md5(b[32:]).digest()==b[16:32]
    for i in range(h[33]):
        z=U('<4HI',b,h[31]+12*i)[3]; q=h[39]+16*z; o,sz,nv,_=U('<4I',b,q); p=h[42]+o; w=bytes(b[p:p+sz]); packed=sz%nv!=0 or w[4:5]==b'\x78'; v=bytearray(zlib.decompress(w[4:]) if packed else w); st=len(v)//nv
        for k in range(nv): struct.pack_into('<3f',v,k*st,1000.,1000.,-20000.)
        c=w[:4]+zlib.compress(bytes(v),9) if packed else bytes(v); assert len(c)<=sz; b[p:p+sz]=c+bytes(sz-len(c)); struct.pack_into('<I',b,q+4,len(c))
    if own: b[16:32]=hashlib.md5(b[32:]).digest()
    return bytes(b)
def small_mesh(log): # AirLand always wants this file: take the smallest one it has (one tiny piece)
    d,o=walk(os.path.join(settings.alb(),PC,'Carte_multi_Couloir_09_v11.dat')); a,n=o['output\\staticmeshes_v04.spkpc']; log('corn field sheets left out'); return to_point(bytes(d[a:a+n]))
def check_names(b): # the toolkit wants the list of object names whole and in order
    h=struct.unpack_from('<21I',b,0); R=[b[h[19]+64*i:h[19]+64*i+64] for i in range(h[20]//64)]; n=[r[3:3+r[2]].decode('latin1').lower() for r in R]
    if h[20]%64 or n!=sorted(n) or len(set(n))!=len(n) or any(r[3+r[2]]!=0 or not x.isprintable() for r,x in zip(R,n)): raise ValueError('the list of object names is damaged')
def run(name,write=False,log=print):
    e=EE(settings.ee(),settings.work('ee.idx')); pre='w_%s_v11|'%name.lower(); F={k[len(pre):]:e.raw(k) for k in e.ix if k.startswith(pre)}
    if not F: raise SystemExit('no such map; there are: '+' '.join(sorted({k.split('|')[0][2:-4] for k in e.ix if k.startswith('w_') and '|' in k})))
    x,y=struct.unpack_from('<2f',F['output\\mapinfo.win'],40); size=(round(x/655360),round(y/655360)); log(name,'tiles',size,'files',len(F))
    if size not in SLOT: raise SystemExit('no AirLand slot of size %s yet'%(size,))
    N_=convert(F); check_names(N_['output\\save.boobspc'])
    for k in list(N_):
        if k.endswith(('.fpkpc','_camera.kdt','_camera.kdt.sourcefileid')): del N_[k]
    K='output\\staticstickers_v02.spkpc'; N_[K],c=mesh_drop(N_[K],{b'TextureImposteurSurface',b'TexImposteurTile'}); K='output\\staticmeshes_v04.spkpc'
    if K in N_:
        kinds=[dict(q).get('MaterialType') for c,q in N(mats(N_[K])).O if c=='TMeshMaterial']; far=kinds.count('ImposteurSurface') # sheets over the corn fields, for far away; later games have no such thing
        if far and far<len(kinds): raise SystemExit('corn field sheets and other meshes in one file: not solved yet')
        N_[K]=small_mesh(log) if far else materials(N_[K])
    K='output\\occlusioninfo_objectsonly.kdt'
    if K not in N_: # a map without bridges: not those of the AirLand file, but one tiny piece deep under the ground
        d,o=walk(os.path.join(settings.alb(),PC,SLOT[size])); q,n=o[K]; old=bytes(d[q:q+n]); N_[K]=sink(bytes(d[q:q+n])); t=triangles(N_[K]); log('no bridges: the deck floor lies under the ground',t[:,:,2].min(),t[:,:,2].max())
        if t[:,:,2].max()>-15000: raise ValueError('deck floor')
    T=os.path.join(settings.alb(),PC,SLOT[size]); O=settings.work('conv_%s.dat'%name); left,miss=pack(T,O,N_); log('from the AirLand file:',[k.split('\\')[-1] for k in left]); log('not in the AirLand file:',[k.split('\\')[-1] for k in miss])
    if write: shutil.copyfile(O,os.path.join(settings.import_folder(),PC,SLOT[size])); log('placed as',SLOT[size],os.path.getsize(O))
    return O
