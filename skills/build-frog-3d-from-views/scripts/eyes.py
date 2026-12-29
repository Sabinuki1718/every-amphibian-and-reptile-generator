from meshmath import *
from PIL import Image
from scipy.ndimage import map_coordinates
def eyes(seed,cfg):
    rng=np.random.default_rng(seed)
    S=min(1024,cfg["texture"])
    x,y=np.meshgrid(np.linspace(-49,49,S,dtype='f'),np.linspace(49,-49,S,dtype='f'))
    def noise(a,b,r,t=None):
        if not t:t=r
        return map_coordinates(rng.standard_normal((155,155),dtype='f'),[a/r,b/t],order=1,mode='grid-wrap')*1.53
    def tint(c,col,m):
        return c+(np.asarray(col,'f')-c)*m[:,:,None]
    a=np.arctan2(y,x)
    r=np.hypot(x,y)
    m=noise(x,y,1.87)
    b=noise(x,y,.61)
    g=noise(x,y,.24)
    k=noise(x,y,.13)
    o=noise(x,y,3.6)
    s=noise(a,r,.017,3.7)
    s*=smooth(3.14,3.025,np.abs(a))
    v=(y-1.1)/(15.1+.42*gauss(x/9))
    h=(x+.9)/(23.65-2.05*np.tanh(-v))
    pupil=(np.abs(v)**1.84+np.abs(h)**2.21)**(1/2.1)
    mode=cfg['pupil']
    if mode=='vertical':pupil=np.hypot(x/9.4,y/26)
    if mode=='round':pupil=r/19
    if mode=='slit':pupil=np.hypot(x/26,y/7.2)
    C=np.zeros((S,S,3),'f')
    C[:]=[130,93,57]
    ch=smooth(-4,17,y+.7*m-.11*x)
    C=tint(C,[249,196,117],ch)
    C=tint(C,[41,26,16],.92*gauss((y+2)/7.6))
    C=tint(C,[53,39,35],smooth(0,-17,y)*.72)
    C+=((.64+.41*ch)*(10*m+4.2*o+14*s+16*b+13*g+8*k))[:,:,None]
    dots=g*.53+b*.7+m*.30+o*.28+k*.39
    C=tint(C,[37,22,15],.95*smooth(.24,1.29,dots+.24*s))
    C=tint(C,[255,226,160],smooth(-1.04,-1.86,dots+g*.31)*.86)
    C=tint(C,[255,241,193],smooth(1.15,1.96,g-k*.73+.36*m)*.48)
    C=tint(C,[241,173,88],.55*gauss((pupil-1.018)/.036))
    # olive peripheral ring, umber limbus
    C=tint(C,[21,14,12],smooth(32.7,35,r+.27*m+.19*g+.12*s))
    edge=gauss((r-37.1+.09*b)/.99)*smooth(-14,8,x)
    C=tint(C,[148,135,87],edge*.89)
    C=tint(C,[25,18,16],smooth(37.8,39,r))
    tone=np.array(cfg['iris'],'f')
    C=C*.17+.83*(C.mean(2)[:,:,None]/156)*tone
    C=tint(C,[3,4,7],smooth(1.008,.994,pupil+.0026*g))
    return np.clip(C,0,255).astype("u1")

def lids(cfg):
    rng=np.random.default_rng(470)
    X,Y=np.meshgrid(np.linspace(-46,46,768,dtype='f'),np.linspace(0,128,1024,dtype='f'))
    def grain(r):
        return map_coordinates(rng.standard_normal((120,120),dtype='f'),[Y/r,X/(r*1.23)],mode='grid-wrap',order=1)*1.48
    a,b,c,d,w=(grain(r) for r in (11,4.35,1.61,.69,.23))
    lower=Y>=64
    edge=Y%64
    end=np.clip((1-edge/54),0,1)
    C=np.where(lower[:,:,None],np.array([101,78,63]),np.array([71,48,40])).astype('f')
    C+=(6*a+5*b+7*c+8*d+7*w)[:,:,None]
    C+=np.array([82,71,48])*(smooth(1.2,2.12,.57*b+.55*c+.87*d+.26*w)*.8)[:,:,None]
    C+=np.array([21,14,6])*(gauss((edge-3.7-.24*b)/1.2))[:,:,None]
    C*=1-(.37*gauss(edge/1.8)+.21*gauss((edge-7-.43*b)/1.42))[:,:,None]
    return np.clip(C*(np.array(cfg["back"])/[78,57,49]),4,232).astype("u1")
