"""Drives over every bridge by the rule of the game: at a gate the higher of ground and deck is taken, elsewhere the level is kept."""
from zones import *; from floor import triangles
def _ray(t,p):
    a=t[:,:,:2]-p; c=lambda i,j:a[:,i,0]*a[:,j,1]-a[:,i,1]*a[:,j,0]; u,v,w=c(1,2),c(2,0),c(0,1); s=u+v+w; k=((u>=0)&(v>=0)&(w>=0)|(u<=0)&(v<=0)&(w<=0))&(abs(s)>1); z=(u*t[:,0,2]+v*t[:,1,2]+w*t[:,2,2])[k]/s[k]; return z.max() if k.any() else -1e9
def drive(z,ground,deck,B,strict=True,steps=240):
    X=z.V[z.T[:,:3]].astype(float); g=X[(z.T[:,3]==82)&((z.turn()<0)|(not strict))]; R=[]
    for c,u,L,w in B:
        ok=[]
        for d in(1,-1):
            lv=0; low=0; jump=0; last=None
            for s in np.linspace(-.75,.75,steps):
                p=c+u*d*L*s; G,D=_ray(ground,p),_ray(deck,p); k=len(g) and _ray(np.concatenate([g,np.ones((len(g),3,1))],2),p)>0
                if k: lv=int(D>G)
                h=D if lv and D>-1e8 else G
                if abs(s)<.4 and D>-1e8 and h<D-150: low+=1
                if last is not None: jump=max(jump,abs(h-last))
                last=h
            ok.append((low,round(jump),lv))
        R.append(ok)
    return R
