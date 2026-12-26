"""The near ground (fields with grass and furrows) as far as on the maps of Red Dragon.
A map from European Escalation has one level of ground pictures more than a map of Red Dragon (tiles of 81920 instead of 163840 units). The game shows
the finest level up to 1.3 times its size, so the detailed ground ended at half the usual distance, with a hard edge in the middle of the usual view.
The sizes are not in the file of the pictures but in mapterrain.ndfbin of the map: TransitionProportion says how much nearer the next level starts.
1 instead of 0.5 between the last two levels of the near ground gives the distance of Red Dragon."""
import struct,zlib
from wmap import WMap
U=struct.unpack_from
def patch(b):
    if b[:4]!=b'EUG0' or U('<I',b,12)[0]!=0x80: raise ValueError('mapterrain: unknown packing')
    h,=U('<Q',b,24); n,=U('<I',b,h); r=bytearray(zlib.decompress(b[h+4:]))
    if len(r)!=n: raise ValueError('mapterrain: length')
    foot=U('<Q',b,16)[0]-h; T={bytes(r[foot+8+24*i:foot+12+24*i]):U('<QQ',r,foot+16+24*i) for i in range(U('<I',r,foot+4)[0])}; P=[]; o,l=T[b'PROP']; o-=h; e=o+l
    while o<e: k,=U('<I',r,o); P.append(bytes(r[o+4:o+4+k])); o+=8+k
    f=lambda name,v:struct.pack('<IIf',P.index(name),5,v); o,l=T[b'OBJE']; o-=h; body=bytes(r[o:o+l])
    if body.count(f(b'PriorityInViewZone',19.0))!=1: raise ValueError('mapterrain: the second level of the near ground was not found')
    at=body.index(f(b'PriorityInViewZone',19.0)); a=body.rfind(b'\xab\xab\xab\xab',0,at); z=body.index(b'\xab\xab\xab\xab',at); part=body[a:z]
    if part.count(f(b'TransitionProportion',1.0))==1: return None # done before
    if part.count(f(b'TransitionProportion',.5))!=1: raise ValueError('mapterrain: other numbers than expected')
    struct.pack_into('<f',r,o+a+part.index(f(b'TransitionProportion',.5))+8,1.0); return b[:h+4]+zlib.compress(bytes(r),9)
def levels(w): return U('<I',w.get('highdef.tmst_pc'),0x1c)[0]
def run(path):
    w=WMap(path); n=levels(w)
    if n!=3: print('near ground: %d levels, nothing to do'%n); return
    R=w.resources('/mapterrain.ndfbin'); assert len(R)==1; b=patch(w.res(R[0]))
    if b is None: print('near ground: done before'); return
    w.put_res(R[0],b); w.save(); print('near ground: as far as on a map of Red Dragon'); print('damaged files:',w.check())
