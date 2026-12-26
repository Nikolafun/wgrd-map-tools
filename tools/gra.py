"""Route network of a map (mapinfo.win, PATH): circles you may drive in, road points, links between them.
Sets: 1 swimming vehicles, 2 land vehicles, 3 infantry, 4 boats, 0 roads."""
import struct,numpy as np
U=struct.unpack_from
class GRA:
    def __init__(s,b):
        assert b[:4]==b'GRA3'; s.b=b; s.size,v=U('<fI',b,12); s.o=o=[x+4 for x in U('<5I',b,20)]; s.nn,s.nd=v&0xffff,v>>16; assert o[1]-o[0]==24*s.nn and o[4]==len(b),(o,s.nn,len(b))
        q=np.frombuffer(b,'<u4',6*s.nn,o[0]).reshape(-1,6); s.xyr=q[:,:3].copy().view('<f4').astype(float); s.lo=q[:,3].astype(int); s.hi=q[:,4].astype(int); s.fl=q[:,5].copy()
        s.A=np.frombuffer(b,'<u2',(o[2]-o[1])//2,o[1]).astype(int); s.B=np.frombuffer(b,'<u2',(o[3]-o[2])//2,o[2]).astype(int); s.C=b[o[3]:o[4]]; s.head=b[:52+4]
    def adj(s,k): return s.A[s.lo[k]:s.lo[k+1] if k+1<s.nn else len(s.A)]
def _tree(x):
    """search tree over the circles: split by centre, axis changes with the depth"""
    out=[]
    def go(ids,d):
        if len(ids)<=6:
            u=np.array([2*len(ids),*ids]+[0]*((len(ids)+1)%2),'<u2'); return u.tobytes()
        ax=d%2; o=ids[np.argsort(x[ids,ax],kind='stable')]; h=len(o)//2; a,b=o[:h],o[h:]; A,B=go(a,d+1),go(b,d+1); k=len(A)//4
        if k>=1<<15: raise ValueError('route tree too big')
        return struct.pack('<Iff',1|(2*k+1)<<16,(x[a,ax]+x[a,2]).max(),(x[b,ax]-x[b,2]).min())+A+B
    return go(np.arange(len(x)),0)
def write(g,xyr,fl,links,B,roads,rfl,rlinks):
    """circles (without the sentinel), their links and road members; road points and links between them, both counted from 0"""
    n,m=len(xyr),len(roads); nn=n+m+2
    if nn>=65535: raise ValueError('too many route points')
    A=[];lo=[];Bf=[];hi=[]; own=np.full(m,-1)
    for k in range(n): lo.append(len(A)); A+=links[k]; hi.append(len(Bf)); Bf+=[j+n+1 for j in B[k]]; own[list(B[k])]=k
    lo.append(len(A)); hi.append(len(Bf))
    for k in range(m): lo.append(len(A)); A+=[j+n+1 for j in rlinks[k]]; hi.append(own[k] if own[k]>=0 else 65535)
    lo.append(len(A)); hi.append(g.hi[-1]); q=np.zeros((nn,6),'<u4'); f=q[:,:3].view('<f4'); f[:n]=xyr; f[n]=f[-1]=(0,0,-1); f[n+1:-1]=roads; q[:,3]=lo; q[:,4]=hi; q[:n,5]=fl; q[n,5]=g.fl[g.nd-1]; q[n+1:-1,5]=rfl; q[-1,5]=g.fl[-1]
    pad=lambda a:np.array(a+[0]*(len(a)%2),'<u2').tobytes()
    N_,A_,B_,C_=q.tobytes(),pad(A),pad(Bf),_tree(np.asarray(xyr,float)); o=[52]
    for p in(N_,A_,B_,C_): o.append(o[-1]+len(p))
    h=bytearray(g.head); struct.pack_into('<I5I',h,16,nn|(n+1)<<16,*o); return bytes(h)+N_+A_+B_+C_
def parts(g):
    n=g.nd-1; m=g.nn-g.nd-1; e=np.append(g.hi[:g.nd],0); return g.xyr[:n],g.fl[:n],[g.adj(k).tolist() for k in range(n)],[(g.B[e[k]:e[k+1]]-g.nd).tolist() for k in range(n)],g.xyr[g.nd:-1],g.fl[g.nd:-1],[(g.adj(k)-g.nd).tolist() for k in range(g.nd,g.nd+m)]
