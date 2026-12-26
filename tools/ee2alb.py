"""Wargame: European Escalation map pack -> AirLand Battle map pack. The formats are nearly the same; each part gets the newer packaging."""
import struct,hashlib,re,sys,os
from fmt import *
U=struct.unpack_from
def tgv(b,tile=False): # texture: version 1 -> 2, a checksum of 16 bytes before the table of the picture sizes
    o=4 if tile else 0; t=o+24; mips,L=U('<HH',b,t); q=t+4+((L+3)&~3); v,=U('<I',b,o); assert v==1,v; n=mips
    off=[x+16 for x in U('<%dI'%n,b,q)]; return b[:o]+struct.pack('<I',2)+b[o+4:q]+hashlib.md5(b[q:]).digest()+struct.pack('<%dI'%n,*off)+b[q+4*n:]
def tiles(pc,chunk): # terrain pictures: mark, tile, mark, tile, ... mark; the last tile (distant colours) is not in the table
    n=(len(pc)-0x50)//8; T=[U('<II',pc,0x4c+8*k) for k in range(n)]; # the first one is the picture of the distant colours
    tag=chunk[:4]; at={}; out=bytearray(tag)
    for k in sorted(range(n),key=lambda k:T[k][0]):
        o,s=T[k]; assert chunk[o-4:o]==tag; x=tgv(bytes(chunk[o:o+s])); x+=bytes(-len(x)%4); at[k]=(len(out),len(x)-(len(x)-16-s if len(x)-16-s<4 else 0)); out+=x+tag
    p=max(o+s for o,s in T); p+=-p%4; assert chunk[p:p+4]==tag; p+=4; rest=0
    while p<len(chunk):
        q=chunk.find(tag,p+64); q=len(chunk)-4 if q<0 else q; x=tgv(bytes(chunk[p:q])); x+=bytes(-len(x)%4); out+=x+tag; p=q+4; rest+=1
    pc=bytearray(pc)
    for k in range(n): struct.pack_into('<II',pc,0x4c+8*k,*at[k])
    struct.pack_into('<I',pc,0x20,len(out)); return bytes(pc),bytes(out)
def info(b): # roads and ways
    assert b[:8]==b'INFOIA\r\n'; p=48; S=[]
    while p<len(b): s,=U('<I',b,p); S.append(b[p+4:p+4+s]); p+=4+s
    w=lambda t,i,d:t+struct.pack('<II',i,len(d))+d+t
    B=w(b'BBOX',0,b[32:48])+w(b'R0AD',0,S[0])+w(b'PATH',0,S[1])+w(b'PATH',2,S[3])+w(b'PATH',3,S[3])+w(b'VISI',0,S[4])+w(b'TERR',0,S[5]); return b'INFOI0\r\n'+struct.pack('<III',1,7,len(B))+B
def mesh(b): # MESHPCPC 5 -> 7: two more empty tables in the head
    assert b[:8]==b'MESHPCPC' and U('<I',b,8)[0]==5; h=list(U('<49I',b,0)); assert h[13]==0xc4,hex(h[13]); n=24
    h[2]=7; h[3]+=n
    for i in(9,10,13,16,19,22,25,28,31,34,37,39,42,44,47): h[i]+=n
    return struct.pack('<55I',*h,h[44],0,0,h[44],0,0)+b[0xc4:]
def lbh(b): # objects: 3 -> 4, without the table of heights
    h=list(U('<21I',b,0)); assert h[0]==0x3048424c and h[1]==3; a,n=h[9],h[10]; out=bytearray(b[:a]+b[a+n:]); mv=lambda x:x-n if x>=a+n else x
    p=h[7]; h[1]=4; h[9]=h[10]=0
    for i in(5,7,11,13,15,17,19): h[i]=mv(h[i])
    struct.pack_into('<21I',out,0,*h)
    for q in range(p,p+h[8],24): struct.pack_into('<I',out,q,0)
    A,nA=h[13],h[14]; E_,nE=h[11],h[12]
    for base,size in((E_,nE),(A,nA)):
        for q in range(base,base+size,52):
            v=list(U('<7I',out,q+24))
            for i in(1,3,5): v[i]=mv(v[i])
            struct.pack_into('<7I',out,q+24,*v)
    return bytes(out)
def ents(d,do,dl): # EDAT v2: file name -> place of its record
    p=do;end=do+dl;pre=[];ends=[];R={}
    while p<end:
        g,sz=U('<II',d,p); q=p+8; s=p
        if g==0:
            r=q; q+=32; e=d.index(b'\0',q); n=d[q:e].decode('latin1'); R[''.join(pre)+n]=r; L=e+1-p; p+=L+(L&1)
            while ends and p>=ends[-1]: pre.pop(); ends.pop()
        else:
            e=d.index(b'\0',q); pre.append(d[q:e].decode('latin1')); ends.append(p+sz if sz else (ends[-1] if ends else end)); L=e+1-p; p+=L+(L&1)
    return R
def pack(template,out,new): # same list of files, other contents
    f=open(template,'rb'); hd=bytearray(f.read(8192)); do,dl,fo,fl=U('<IIII',hd,25)
    if do+dl>len(hd): f.seek(0); hd=bytearray(f.read(fo))
    R=ents(bytes(hd),do,dl); o=open(out,'wb'); o.write(bytes(fo)); at=0; miss=[k for k in new if k not in R]; used=[]
    for k,r in R.items():
        a,s=U('<QQ',hd,r)
        if k in new: c=new[k]; used.append(k)
        else: f.seek(fo+a); c=f.read(s)
        struct.pack_into('<QQ',hd,r,at,len(c)); hd[r+16:r+32]=hashlib.md5(c).digest(); o.write(c); z=-len(c)%8192; o.write(bytes(z)); at+=len(c)+z
    struct.pack_into('<I',hd,37,at); hd[49:65]=hashlib.md5(bytes(hd[do:do+dl])).digest(); o.seek(0); o.write(hd[:fo]); o.close(); return [k for k in R if k not in used],miss
def convert(F): # F: name -> bytes of the EE map (patched) ; result with the names of AirLand
    N={}
    for k,b in F.items():
        n=k.split('\\')[-1]
        if n.endswith('.tgv_pc'): N[k]=tgv(b)
        elif n.endswith('.boobspc'): N[k]=lbh(b)
        elif n.startswith('mapinfo.'): N[k]=info(b)
        elif n.endswith('.tmst_pc'): N[k],N[k.replace('.tmst_pc','.tmst_chunk_pc')]=tiles(b,F[k.replace('.tmst_pc','.tmst_chunk_pc')])
        elif n.endswith('.tmst_chunk_pc'): pass
        elif n.endswith('.spkpc'): N[k.replace('staticmeshes_v02','staticmeshes_v04')]=mesh(b)
        else: N[k]=b
    return N
def ndf_drop(b,keys): # takes entries with these keys out of all maps of a CNDF block
    foot,hs,tot=U('<QQQ',b,16); assert b[8:12]==b'CNDF' and U('<I',b,12)[0]==0; assert b[foot:foot+4]==b'TOC0'; n,=U('<I',b,foot+4)
    T=[[b[foot+8+24*i:foot+16+24*i],*U('<QQ',b,foot+16+24*i)] for i in range(n)]; D={t[0][:4]:(t[1],t[2]) for t in T}
    p,s=D[b'STRG']; e=p+s; S=[]
    while p<e: l,=U('<I',b,p); S.append(b[p+4:p+4+l]); p+=4+l
    dead={i for i,x in enumerate(S) if x in keys}; FIX={0:1,1:1,2:4,3:4,5:4,6:8,7:4,0xb:12,0xd:4,0x13:8,0x18:2,0x19:2,0x1a:16,0x1c:4,0x1d:8}; cnt=0
    def val(p): # -> new bytes, end
        t,=U('<I',b,p); q=p+4
        if t==9:
            k,=U('<I',b,q); L=12 if k==0xBBBBBBBB else 8; return b[p:q+L],q+L
        if t in(8,0x14): l,=U('<I',b,q); return b[p:q+4+l],q+4+l
        if t==0x11:
            c,=U('<I',b,q); q+=4; O=[]
            for _ in range(c): v,q=val(q); O.append(v)
            return struct.pack('<II',t,c)+b''.join(O),q
        if t==0x12:
            nonlocal cnt
            c,=U('<I',b,q); q+=4; O=[]
            for _ in range(c):
                kt=U('<II',b,q); k,q=val(q); v,q=val(q)
                if kt[0]==7 and kt[1] in dead: cnt+=1
                else: O.append(k+v)
            return struct.pack('<II',t,len(O))+b''.join(O),q
        if t==0x22: k,q=val(q); v,q=val(q); return struct.pack('<I',t)+k+v,q
        return b[p:q+FIX[t]],q+FIX[t]
    p,s=D[b'OBJE']; e=p+s; O=[]
    while p<e:
        O.append(b[p:p+4]); p+=4
        while U('<I',b,p)[0]!=0xABABABAB: O.append(b[p:p+4]); v,p=val(p+4); O.append(v)
        O.append(b[p:p+4]); p+=4
    new=b''.join(O); a,s=D[b'OBJE']; d=s-len(new); body=b[:a]+new+b[a+s:foot]; tab=b'TOC0'+struct.pack('<I',n)
    for t in T:
        o,z=t[1],t[2]
        if t[0][:4]==b'OBJE': z=len(new)
        elif o>a: o-=d
        tab+=t[0]+struct.pack('<QQ',o,z)
    r=bytearray(body+tab+b[foot+8+24*n:]); struct.pack_into('<QQQ',r,16,foot-d,hs,tot-d); return bytes(r),cnt
def mesh_drop(b,keys): # MESHPCPC 7: the same inside the materials
    h=list(U('<55I',b,0)); o,s=h[19],h[20]; m,c=ndf_drop(b[o:o+s],keys); end=h[22]; z=-(o+len(m))%4; d=end-(o+len(m)+z)
    h[20]=len(m); h[3]-=d
    for i in(9,10,22,25,28,31,34,37,39,42,44,47,49,52): h[i]-=d
    return struct.pack('<55I',*h)+b[220:o]+m+bytes(z)+b[end:],c
