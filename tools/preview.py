"""The picture of a map in the battle menu, as on the maps of the game: zones with their points, starting zones in blue and
red, arrows of the reinforcements. Its ground is the map's own small picture (minimap)."""
import struct,zlib,io,sqlite3,numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from scen import Items,ndf_of,zones_of,Point
P_=struct.pack; W,H,K=504,344,4 # size in the game; drawn four times as large
def dds(raw,w,h): return b'DDS '+P_('<7I',124,0x1007,h,w,0,0,0)+bytes(44)+P_('<II4s5I',32,4,b'DXT1',0,0,0,0,0)+P_('<5I',0x1000,0,0,0,0)+raw
def read(t):
    w,h=struct.unpack_from('<2I',t,8); n=struct.unpack_from('<H',t,26)[0]
    if not t[28:28+n].startswith(b'DXT1'): raise ValueError('picture format %r'%t[28:28+n])
    raw=zlib.decompressobj().decompress(t[t.rindex(b'ZIPO',0,len(t) if t.count(b'ZIPO')==1 else None)+8:]); return Image.open(io.BytesIO(dds(raw[:w*h//2],w,h))).convert('RGB')
def dxt1(im):
    a=np.asarray(im.convert('RGB')).astype(np.float32); h,w,_=a.shape; q=a.reshape(h//4,4,w//4,4,3).transpose(0,2,1,3,4).reshape(-1,16,3); m=q.mean(1,keepdims=True); d=q-m; v=np.linalg.eigh(np.einsum('nki,nkj->nij',d,d))[1][:,:,2]; t=np.einsum('nki,ni->nk',d,v); best=None
    for s in(0,.06,.12):
        lo,hi=t.min(1),t.max(1); r=(hi-lo)*s; E=[]
        for z in(hi-r,lo+r): c=(m[:,0]+v*z[:,None]).clip(0,255); E.append((np.rint(c[:,0]*31/255).astype(np.int64)<<11)|(np.rint(c[:,1]*63/255).astype(np.int64)<<5)|np.rint(c[:,2]*31/255).astype(np.int64))
        A,B=np.maximum(*E),np.minimum(*E); f=lambda e:np.stack([(e>>11)*255/31,(e>>5&63)*255/63,(e&31)*255/31],1); a0,b0=f(A),f(B); P=np.stack([a0,b0,(2*a0+b0)/3,(a0+2*b0)/3],1); D=((q[:,:,None]-P[:,None])**2).sum(3); i=np.where((A==B)[:,None],0,D.argmin(2)); e=np.take_along_axis(D,i[:,:,None],2)[:,:,0].sum(1)
        if best is None: best=[e,A,B,i]
        else: k=e<best[0]; best=[np.where(k if x.ndim==1 else k[:,None],x,y) for x,y in zip((e,A,B,i),best)]
    _,A,B,i=best; o=np.empty(len(A),dtype='<u2,<u2,<u4'); o['f0'],o['f1'],o['f2']=A,B,(i<<(2*np.arange(16))).sum(1); return o.tobytes()
def write(im): # a texture as the game's own previews: DXT1, one size
    raw=dxt1(im); z=b'ZIPO'+P_('<I',len(raw))+zlib.compress(raw,9); t=P_('<6I2H4s',2,1,*im.size,*im.size,1,4,b'DXT1')+bytes(16)+P_('<2I',56,len(z))+z; return t+bytes(-len(t)%4)
def font(z):
    for n in('OpenSans-Bold.ttf','DejaVuSans-Bold.ttf','arialbd.ttf','LiberationSans-Bold.ttf'):
        try: return ImageFont.truetype(n,z)
        except OSError: pass
    return ImageFont.load_default(z)
def draw(ground,scenario,size):
    '''ground: picture of the whole map; scenario: bytes of the conquest version; size: side of the map in game units'''
    I=Items(ndf_of(scenario)); Z=zones_of(scenario); al=lambda x:x['ex'].get('AllianceNum') or 0; SP=I.of('StartingPoint'); arrows=[(x,k) for k in('ReinforcementLocation','AerialCorridor') for x in I.of(k)]
    pts=np.array([c for *_,g in Z for c in g.exterior.coords]+[x['xy'] for x,_ in arrows]); lo,hi=pts.min(0),pts.max(0); mid=(lo+hi)/2; h=max((hi-lo)[1],(hi-lo)[0]*H/W)*1.16; h=min(h,size); w=h*W/H; clip=lambda c,l:size/2 if l>=size else min(max(c,l/2),size-l/2); x0,y0=clip(mid[0],w)-w/2,clip(mid[1],h)-h/2; s=H*K/h; T=lambda p:((p[0]-x0)*s,(p[1]-y0)*s)
    g=ground.width/size; im=Image.new('RGB',(W*K,H*K)); a,b=max(x0,0),min(x0+w,size); part=ground.crop([round(v) for v in(a*g,y0*g,b*g,(y0+h)*g)]).resize((round((b-a)*s),H*K),Image.LANCZOS); part=Image.eval(part,lambda v:min(255,int(v*.8+10))); m=Image.new('L',part.size,0); ImageDraw.Draw(m).rectangle((5*K,5*K,part.width-5*K,part.height-5*K),fill=255); im.paste(part,(round((a-x0)*s),0),m.filter(ImageFilter.GaussianBlur(3*K)))
    top=Image.new('RGBA',im.size); d=ImageDraw.Draw(top); COL={None:((255,255,255),(225,225,235)),0:((0,125,255),(120,200,255)),1:((255,45,45),(255,60,60))}; L=[]
    for _,_,z in Z:
        side=next((al(x) for x in SP if z.contains(Point(*x['xy']))),None); c,line=COL[side]; q=[T(p) for p in z.exterior.coords]; lay=Image.new('RGBA',im.size); e=ImageDraw.Draw(lay); e.polygon(q,fill=(*(c if side is not None else (190,195,205)),70 if side is None else 60)); e.line(q,fill=(*line,235),width=round(1.2*K),joint='curve'); top.alpha_composite(lay)
        v=sum((x['ex'].get('Points') or 1) for x in I.of('CommandPoints') if z.contains(Point(*x['xy']))); cp=next((x['xy'] for x in I.of('CommandPoints') if z.contains(Point(*x['xy']))),None); r=z.representative_point().coords[0] if not z.contains(z.centroid) else z.centroid.coords[0]; L.append((T(r),str(v or 1),c))
    d=ImageDraw.Draw(top)
    for x,k in arrows: # the place of an item is the tip of its arrow
        t=np.array(T(x['xy'])); r=x['rot']; u=np.array([np.cos(r),np.sin(r)]); n=np.array([-u[1],u[0]]); l=(30 if k[0]=='R' else 42)*K; b=t-u*l; w1,w0=((2.6,.9) if k[0]=='R' else (1.1,.5)); f=(255,255,255,255) if k[0]=='R' else (*COL[al(min(SP,key=lambda q:np.hypot(*(q['xy']-x['xy']))))][1],230); d.polygon([tuple(p) for p in(b+n*w0*K,t+n*w1*K,t-n*w1*K,b-n*w0*K)],fill=f)
    F=font(29*K); sh=Image.new('RGBA',im.size); e=ImageDraw.Draw(sh); [e.text((p[0]+K,p[1]+K),v,font=F,fill=(0,0,0,255),anchor='mm',stroke_width=2*K,stroke_fill=(0,0,0,255)) for p,v,_ in L]; top.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2*K))); d=ImageDraw.Draw(top); [d.text(p,v,font=F,fill=(*c,255),anchor='mm') for p,v,c in L]
    im.paste(top,(0,0),top); return im.resize((W,H),Image.LANCZOS)
def run(file,scenario,log=print,picture=None):
    from wmap import WMap,mapinfo; from gra import GRA
    w=WMap(file); c=sqlite3.connect('file:%s?mode=ro&immutable=1'%scenario,uri=True); b,=c.execute("select payload from record where vpath like '%/leveldesign.scenario' and vpath not like '%destruction/%'").fetchone()
    size=float(GRA(next(d for t,i,d in mapinfo(w.get('mapinfo.win'))[1] if t==b'PATH' and i==2)).size); o,=w.resources('overview.tgv'); g=read(w.res(w.resources('minimap.tgv')[0])); im=draw(g,b,size); t=write(im); read(t)
    if picture: im.save(picture); return
    w.put_res(o,t); w.save(); log('menu picture written',len(t),'bytes, damaged files:',w.check())
