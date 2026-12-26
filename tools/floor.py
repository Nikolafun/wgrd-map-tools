"""TStreamedMeshKdTree (occlusioninfo_*.kdt): every triangle, whatever the number of subtrees."""
import struct,zlib,numpy as np
from fmt import N
U=struct.unpack_from
def _blob(s,o,n): r,=U('<I',s,o); d=zlib.decompressobj().decompress(s[o+4:o+n]); assert len(d)==r,(len(d),r); return d
def _verts(b,lo,hi):
    n,mask=U('<IH',b,0); R=np.frombuffer(b[8:8+6*n],'<u2').reshape(-1,3).astype(int); c=b[8+6*n:]; O=np.zeros((n,3),int); p=0
    for i in range(n):
        if i<2: q=0
        elif c[p]==0: q=i-1; p+=1
        else: q=i-((c[p]&0x7f)<<8|c[p+1]); p+=2
        O[i]=(R[i]+(O[q] if i else 0))&mask
    return lo+(hi-lo)*O/32767
def _index(b,n): # move-to-front list of 8, written in half bytes
    M=list(range(8)); L=p=0; O=[]; nib=lambda q:(b[q>>1]>>(4*(q&1)))&15; by=lambda q:b[q>>1] if q&1==0 else (b[q>>1]&0xf0)|(b[(q>>1)+1]&15)
    for _ in range(n):
        c=nib(p); p+=1
        if c<8: v=M.pop(c)
        else:
            if c<15: v=L+(c&7)
            else:
                q=by(p); p+=2
                if q<=0x80: v=L+q-0x40
                else: v=L+(((q&0x7f)-0x40)<<8)+by(p); p+=2
            M.pop()
        M.insert(0,v); L=v; O.append(v)
    return O
def triangles(b):
    n=N(b[b.index(b'EUG0'):]); D=dict(n.O[0][1]); s=bytes.fromhex(D['Storage']); g=lambda k:D['OffsetOf'+k]; box=[np.array(U('<3f',bytes.fromhex(D.get('BoundingBox'+k,'00'*12)),0)) for k in('Min','Max')]
    R=[]
    for a,p in zip(np.frombuffer(s[g('VertexBufferIndexes'):g('IndexBuffer')],'<u4').tolist(),np.frombuffer(s[g('IndexBufferIndexes'):g('TriangleIndexLists')],'<u4').tolist()):
        V=_verts(_blob(s,a+4,U('<I',s,a)[0]),*box); p+=g('IndexBuffer'); c,z=U('<2I',s,p); R.append(V[np.array(_index(_blob(s,p+8,z),c)).reshape(-1,3)])
    t=np.concatenate(R)
    if len(R)>1: _,i=np.unique(np.sort(t.round(1).view([('',float)]*3).reshape(-1,3),axis=1),axis=0,return_index=True); t=t[np.sort(i)] # subtrees repeat what crosses their border
    if abs(len(t)-D['TriangleCount'])>D['TriangleCount']*.03: raise ValueError('floor: %d triangles of %d'%(len(t),D['TriangleCount']))
    return t
