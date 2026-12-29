"""Generate tangent relief and pigment on individual cylindrical UV charts."""
import numpy as np
from scipy.ndimage import map_coordinates,gaussian_filter,distance_transform_edt
from PIL import Image
from eye_projection import eye_weights
from geometry import *
def arraycoord(x,y,z):return np.stack(np.broadcast_arrays(x,y,z),-1)
def sample(a,x,y):
    q=np.broadcast_arrays(y,x)
    return np.stack([map_coordinates(a[...,k],q,order=1,mode='nearest') for k in range(3)],-1)
def colors(cfg):
    return {k:np.array(x,dtype='f') for k,x in cfg['pigment'].items()}
def photo(path,size,mask=None,exclude_eyes=None):
    with Image.open(path) as im:
        a=np.asarray(im.convert('RGB'),dtype='f')
        alpha=np.asarray(im.getchannel('A')) if 'A' in im.getbands() else None
    if mask is not None:
        with Image.open(mask) as mat:
            if mat.size!=(a.shape[1],a.shape[0]):raise ValueError('Photo and mask dimensions differ')
            valid=np.asarray(mat.convert('L'))>127
    elif alpha is not None and alpha.min()<127:valid=alpha>127
    else:valid=(a.min(2)<222)&(np.ptp(a,axis=2)>9)
    # Fill before filtering. Neither the iris nor its feather can donate pigment.
    donors=valid
    if exclude_eyes:
        weights=eye_weights(valid.shape,exclude_eyes)
        if alpha is not None:valid=valid & (alpha>127)
        donors=valid & (weights==255)
    if np.sum(donors)<30:raise ValueError('No usable pigment in '+str(path))
    filled=a[tuple(distance_transform_edt(~donors,return_indices=True,return_distances=False))]
    if exclude_eyes:
        edge=valid & (weights>0) & (weights<255)
        t=weights[edge,None]/255.
        filled[edge]+=t*(a[edge]-filled[edge])
    a=filled
    a=gaussian_filter(a,[1.91*a.shape[1]/size,1.91*a.shape[1]/size,0])
    return lambda x,y:sample(a,x*a.shape[1]/size,y*a.shape[1]/size)
def reference(cfg,folder):
    ref={}
    exclusions=cfg.get('exclude_eyes',{})
    if not isinstance(exclusions,dict):
        raise ValueError('Key exclude_eyes by source view')
    for key,eyes in exclusions.items():
        if not cfg.get('views',{}).get(key) or not isinstance(eyes,list):
            raise ValueError('Expected a list of ellipses for an active view: '+key)
    for key,path in cfg.get('views',{}).items():
        if not path:continue
        mask=cfg.get('masks',{}).get(key)
        ref[key]=photo(folder/path,1024 if key in ('front','rear') else 1344,
                       folder/mask if mask else None,exclusions.get(key))
    return ref
def pigment(s,angle,p,cfg,photos):
    h=p[...,2];x=abs(p[...,1]);c=np.cos(angle);a=abs(angle)
    pal=colors(cfg)
    # Project along local coordinates before the tail is curved or the body moves.
    xs=interp(s,[(70,53),(155,136),(206,192),(240,232),(313,301),(390,395),(440,442),(525,543),(570,575),(1299,1291)])
    lookup=cfg.get('projection',{})
    def warp(key,t):
        return interp(t,lookup[key]) if key in lookup else t
    if 'side' in photos:
        side=photos['side'](warp('lateral_x',s),warp('lateral_y',540-h))
        # Keep the legacy side-view patch only for designs without measured eyes.
        if not cfg.get('exclude_eyes',{}).get('side'):
            de=np.hypot(s-cfg['eye'][0],h-cfg['eye'][2])
            replacement=photos['side'](warp('lateral_x',184+3*np.sin(h*.1)),warp('lateral_y',260+2*np.cos(s*.1)))
            side=mix(side,replacement,(1-smooth(17,24,de))*(s<186))
        dt=np.hypot(s-cfg['ear'][0],h-cfg['ear'][2])
        side=mix(side,photos['side'](warp('lateral_x',230+np.sin(h)*2),warp('lateral_y',294+np.sin(s)*3)),1-smooth(8,12,dt))
    else:
        bands=np.sin(s*.076+2.7*np.cos(a*3))+.32*np.sin(s*.175+np.sin(6*a))+.22*np.sin(h)
        if cfg.get('pattern')=='longitudinal':
            bands=np.cos(a*9+.13*np.sin(s*.031))
        elif cfg.get('pattern')=='plain':
            bands=np.zeros_like(bands)
        side=mix(pal['base'],pal['stripe'],smooth(.47,1.03,bands))
        dots=np.sin(s*.187+.17*np.sin(h))*np.sin(h*.20)
        side=mix(side,pal['spot'],smooth(.78,.98,dots)*smooth(-.9,-.22,c)*cfg.get('speckling',1))
    if 'top' in photos:
        top=photos['top'](warp('dorsal_x',xs),warp('dorsal_y',378+p[...,1]*(1.0-.10*bell((s-170)/60))))
        top=mix(top,side,smooth(.63,.93,a)*bell((s-155)/25))
        col=mix(top,side,smooth(.38,1.21,a))
    else:col=side
    belly=pal['belly']+arraycoord(3*np.cos(s*.05),3*np.cos(s*.053),8*np.sin(s*.03))
    if 'front' in photos:
        throat=photos['front'](512+np.clip(p[...,1]*1.71,-98,98),np.clip(305+(s-75)*1.27,308,512))
        belly=mix(belly,throat,.58*(1-smooth(216,272,s)))
    col=mix(col,belly,smooth(1.85,2.64,a)*(.97-.71*smooth(540,666,s)))
    if 'rear' in photos:
        band=photos['rear'](512+np.clip(p[...,1]*.62,-20,20),np.clip(476+.62*(s-570),479,932))
        col=mix(col,band,.19*smooth(580,709,s)*smooth(2,2.7,a))
    if 'side' in photos or 'top' in photos:
        col*=np.asarray([1.01,1.035,1.00])
        col=mix(col,pal['base'],.09*(1-smooth(1.5,2.12,a))*(1-smooth(490,620,s)))
    if not cfg.get('tree_markings',True):
        return col*cfg.get('tint',[1,1,1])
    # A line of pale flank markings, and a dark patch on the neck.
    ar=1.12+.07*np.sin(.064*s)
    spots=np.sin(s*.129+.46*np.sin(s*.29))+.25*np.cos(s*.49)
    col=mix(col,pal['spot'],.59*bell((a-ar)/.103)*smooth(.15,.86,spots)*smooth(235,277,s)*(1-smooth(435,505,s)))
    col=mix(col,pal['stripe']*.46,.94*bell((s-261-4*np.sin(5*a))/6.4)*bell((a-1.21)/.37))
    phase=np.interp(s,[560,582,618,665,710,759,807,862,915,962,1016,1068,1118,1161,1200,1240,1299],np.arange(17)*np.pi)
    ring=smooth(-.26,.24,np.cos(phase+.17*np.sin(angle*4)))
    col=mix(col,mix(np.array([181,183,119]),np.array([84,63,42]),ring),.32*smooth(575,722,s))
    col+=arraycoord(8,9,-8)*smooth(.21,.71,c)[...,None]
    lateral=smooth(.48,.8,a)*smooth(1.99,1.57,a)
    specks=smooth(.66,.87,np.cos(.174*s+1.7*np.cos(a*7))*np.sin(a*14+.177*s))
    col=mix(col,pal['spot']*1.09,specks*lateral*smooth(162,230,s)*smooth(545,492,s)*.85)
    col=(col-125)*1.12+125
    if cfg.get('scaly_ear',False):
        ea=cfg['ear']
        dist=np.hypot(s-ea[0],h-ea[2])
        col=mix(col,np.array([141,119,78])*(.96+.22*bell((dist-9)/2.3))[...,None],.83*(1-smooth(7.5,11.3,dist)))
    return col*cfg.get('tint',[1,1,1])
class Atlas:
    def __init__(self,cfg,factor,folder):
        self.factor=factor;self.cfg=cfg
        self.ref=reference(cfg,folder)
        self.color=np.full((round(4096*factor),round(6144*factor),3),[114,115,57],'u1')
        self.normal=np.full_like(self.color,[128,128,255])
        self.rough=np.full_like(self.color,[255,126,0])
        self.rng=np.random.default_rng(8485)
    def uv(self,rect,u,v):
        x,y,w,h=rect
        return np.stack(np.broadcast_arrays((x+w*u)/6144,(y+h*v)/4096),axis=-1)
    def chart(self,rect,axis,radius,painter,detail=1.,roughness=0.,jitter=.17):
        x,y,w,h=np.rint(np.array(rect)*self.factor).astype(int)
        rand=self.rng
        u=np.linspace(0,1,w)
        ax=axis(u);rad=radius(u)
        if self.cfg.get('plate_relief',0)>0:
            for start in range(0,h,96):
                end=min(h,start+96)
                ang=np.linspace(-pi,pi,h)[start:end,None]
                p=painter(u[None,:],ang)
                grain=rand.normal(0,1,(end-start,w))
                pore=gaussian_filter(grain,1.28)*3.13
                warm=gaussian_filter(grain,3.09)*7.9
                col=(p-110)*1.039+111+grain[...,None]*4.72+pore[...,None]*4.15+warm[...,None]*np.array([3.9,2.3,1.22])
                col+=np.maximum(0,grain-1.65)[...,None]*17.
                self.color[y+start:y+end,x:x+w]=np.clip(col,4,255)
                self.rough[y+start:y+end,x:x+w,1]=np.clip(255*(self.cfg['mattness']+roughness)+grain*5+pore*9+warm*6,62,238)
                self.normal[y+start:y+end,x:x+w,:2]=np.clip(128+rand.normal(0,5.0,(end-start,w,2))+np.stack(np.gradient(pore),axis=-1)*9.0,95,161)
            if rect[1]==12:self.body_height=np.full((h,w),.142*self.cfg.get('scale_relief',1.),'f')
            for layer in (self.color,self.normal,self.rough):
                b=max(1,int(round(self.factor*5)))
                layer[y-b:y+h+b,x-b:x+w+b]=np.pad(layer[y:y+h,x:x+w],((b,b),(b,b),(0,0)),mode='edge')
            return
        raise ValueError('Use plate_relief above zero for physical scale geometry')
    def swatch(self,k,fn):
        rect=(16+k%8*760,3654+k//8*194,735,172)
        x,y,w,h=np.rint(np.array(rect)*self.factor).astype(int)
        s,t=grid(h,w)
        self.color[y:y+h,x:x+w]=np.clip(fn(t,s),0,255)
        for layer in (self.color,self.normal,self.rough):
            b=max(1,int(4*self.factor))
            layer[y-b:y+h+b,x-b:x+w+b]=np.pad(layer[y:y+h,x:x+w],((b,b),(b,b),(0,0)),mode='edge')
        return rect
