"""What stands on an EE map: buildings, roads, water, ground heights. Read from the EE files, by the names EE gave them."""
import re,collections
from fmt import *
HOUSE=re.compile(r'^(maison|garage|grange|hangar|batiment|depot|raffin|central|serre|immeuble|eglise|usine|ferme_[a-z]*habit|chateau|gare|caserne|silo|mairie|ecole|magasin|supermarche|barre|tour_|entrepot|bureau|villa|chalet|maisonferme)')
NOT=re.compile(r'muret|gravats|debris|marquage|parking|barriere|piquet|poteau|_dest')
def lname(b):
    h=U('<21I',b,0); return [b[h[19]+64*i+3:h[19]+64*i+3+b[h[19]+64*i+2]].decode('latin1').lower() for i in range(h[20]//64)]
def cells(b):
    h=U('<21I',b,0); g=lambda a,n:[U('<6f7I',b,q) for q in range(a,a+n,52)]; return g(h[11],h[12]),g(h[13],h[14])
def recs(b,c):
    n,a,la,o2,l2,o3,l3=c[6:]
    if not l3: return []
    s=sorted(set(U('<%dH'%(l3//2),b,o3)))+[l2//4]; return [b[o2+4*x:o2+4*y] for x,y in zip(s,s[1:])]
def dec(r):
    v,=U('<I',r,0); o=4+(48 if v&2 else 0); t=v>>4&7; q=r[o:]; f={0:'<3f',1:'<4e',2:'<6e',3:'<8e',4:'<6f',5:'<12e'}.get(t)
    try: T=U(f,q,0) if f else ()
    except struct.error: T=()
    return v&1,v>>1&1,v>>13&0x7fff,t,T
def mat(t,T):
    if not T: return np.eye(3)
    if t==0: return np.array([[1,0,T[0]],[0,1,T[1]],[0,0,1.]])
    if t in(1,2,4): c,s=T[0],T[1]; return np.array([[c,s,T[2]],[-s,c,T[3]],[0,0,1.]])
    if t==3: return np.array([[T[0],T[1],T[4]],[T[2],T[3],T[5]],[0,0,1.]])
    return np.array([[T[0],T[1],T[3]],[T[4],T[5],T[7]],[0,0,1.]])
def objects(b,keep): # name -> places; keep(name) picks the wanted ones
    nm=lname(b); F,S=cells(b); want=[bool(keep(x)) for x in nm]; memo={}; out=collections.defaultdict(list); used=set()
    def rl(k):
        if k not in memo:
            R=[]
            for r in recs(b,S[k]):
                sub,b1,i,t,T=dec(r)
                if sub:
                    if i<len(S) and rl(i): R.append((1,i,mat(t,T)))
                elif not b1 and i<len(nm):
                    used.add(i)
                    if want[i]: R.append((0,i,mat(t,T)))
            memo[k]=R
        return memo[k]
    def go(R,M):
        for sub,i,m in R:
            Q=M@m
            if sub: go(rl(i),Q)
            else: out[nm[i]].append((float(Q[0,2]),float(Q[1,2])))
    for c in F:
        M=np.array([[1,0,c[0]],[0,1,c[1]],[0,0,1.]])
        for r in recs(b,c):
            sub,b1,i,t,T=dec(r)
            if sub:
                if rl(i): go([(1,i,mat(t,T))],M)
            elif not b1 and i<len(nm):
                used.add(i)
                if want[i]: go([(0,i,mat(t,T))],M)
    return out,{nm[i] for i in used}
def size(b): F,_=cells(b); a=np.array([c[:6] for c in F]); return a
def stickers(b): # ground pictures: (texture names, points, triangles)
    v=U('<I',b,8)[0]; h=U('<49I' if v==5 else '<55I',b,0); m=N(b[h[19]:h[19]+h[20]]); O=m.O; f=lambda x:int(str(x).strip('#')) if '#' in str(x) else None; VL=O[0][1][0][1]; R=[]
    for i in range(h[33]):
        a,bb,y,z,mt=U('<4HI',b,h[31]+12*i); mi=bb
        if mi>=len(VL): continue
        tx=[re.split(r'[\\/]',str(x[1][0] if isinstance(x[1],(list,tuple)) else x[1]))[-1] for x in dict(O[f(VL[mi])][1]).get('Textures',[])]
        s,l,c,fl=U('<4I',b,h[34]+16*y); o,sz,nv,t=U('<4I',b,h[39]+16*z)
        if not nv: continue
        r=b[h[37]+s:h[37]+s+l]; 
        try: x=np.frombuffer(r if l==2*c else zlib.decompress(r[4:]),'<u2')
        except zlib.error: continue
        if fl&0xc0000000: x=np.cumsum(x.astype('<i2').astype(int))&65535
        w=b[h[42]+o:h[42]+o+sz]
        if len(w)%nv: 
            try: w=zlib.decompress(w[4:])
            except zlib.error: continue
        p=np.frombuffer(w,np.uint8).reshape(nv,-1)[:,:12].copy().view('<f4'); x=x[:len(x)//3*3].reshape(-1,3).astype(int)
        if len(x) and x.max()<nv: R.append((tx,p.astype(float),x))
    return R
def heights(b): f,w,h,M=lev(b); return np.frombuffer(raw_(M[-1]),'<u2').reshape(h,w)
class Map:
    def __init__(s,ee,name): # ee: eefs.EE, name such as w_o1m4_borna_v11
        s.name=name; s.ee=ee; g=lambda rx:ee.raw([k for k in ee.ix if k.startswith(name+'|') and re.search(rx,k)][0]); L=g(r'\\save\.boobspc$'); a=size(L); s.S=float(a[:,3].max()-0) ; s.box=a
        s.obj,s.used=objects(L,lambda n:HOUSE.search(n) and not NOT.search(n)); s.names=lname(L); s.st=stickers(g(r'staticstickers_v02\.spkpc$')); s.H=heights(g(r'heightfieldhighdef')); s.zones=g(r'zones\.mesh$')
        P=np.concatenate([p[::7] for t,p,x in s.st]); n=s.H.shape; k=(P[:,0]>0)&(P[:,1]>0); s.ext=P.max(0); s.P=P[k]
