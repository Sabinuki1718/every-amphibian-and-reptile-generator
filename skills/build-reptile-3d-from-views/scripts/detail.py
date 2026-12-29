from geometry import *
from scales import *
def head(m,b,atlas):
    paint=colors(m.cfg)
    classic=m.cfg.get('tree_markings',True)
    def tone(a,b,base,k):
        v=np.sin(91*a+1.8*np.cos(b*2*pi*17))+np.sin(b*2*pi*22+5*a)
        return np.array(base)*(1+.067*v[...,None])*(.66+.34*smooth(.0,.25,a)[...,None])
    lid=(4920,3088,1180,530)
    def brow_pigment(u,a):
        olive=colors(m.cfg)['base']
        ring=mix(olive*1.33,olive*.81,smooth(.01,.52,u))+(13*np.sin(19*u+np.cos(a)))[...,None]
        ring+=arraycoord(22,18,0)*smooth(-.1,.85,np.cos(a))[...,None]
        return mix(ring,olive*1.04,smooth(.45,.91,u))
    atlas.chart(lid,lambda t: t*7.4,lambda t:3.14+2.8*t,brow_pigment,.87)
    ear=atlas.swatch(1,lambda t,a:tone(t,a,[151,138,84] if classic else paint['stripe'],1))
    brow=atlas.swatch(2,lambda t,a:tone(t,a,[177,178,56] if classic else paint['base']*1.16,1))
    rim=atlas.swatch(3,lambda t,a:tone(t,a,[182,159,85] if classic else paint['base'],1))
    spike=atlas.swatch(4,lambda t,a:(np.array([134,136,35]) if classic else paint['base'])+arraycoord(70,57,11)*t[...,None]+arraycoord(7,7,2)*np.sin(a[...,None]*2*pi*9))
    def disc(center,axis,profile,mat,name,wt,rect=None,blink=False,n=22,mcount=72):
        e=unit(np.array(axis))
        u=unit(np.cross(e,[0,0,1]))*sgn
        v=np.cross(u,e)*sgn
        c=np.asarray(center)
        d=np.array(profile)
        length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(d,axis=0),axis=1))]
        al,be=grid(n,mcount+1)
        rad,z=np.moveaxis(PchipInterpolator(length/length[-1],d)(al),-1,0)
        th=(be-.5)*2*pi;si=np.sin(th);co=np.cos(th)
        xp=rad*si;yp=rad*co
        if blink:
            xp*=1.027
            yp*=1-.085*np.abs(si)
            z+=.33*np.cos(14*th+.8*np.sin(3*th)+al*2)*smooth(.04,.51,al)
            z+=.18*np.sin(25*al)*np.sin(th*13)
            z+=2.2*smooth(.1,.85,co)*smooth(0,.8,al)
            # The two lid edges travel over the corneal cap from opposite directions.
            w=smooth(.53,0,al)*np.abs(co)
            ix=np.where(co>=0,b.lids[sgn][0],b.lids[sgn][1])
            wt=make_weights((b.axis[0],1-w),(ix,w))
        p=c+e*z[...,None]+u*xp[...,None]+v*yp[...,None]
        if blink:
            eye_s=p[...,0].clip(101,211)
            j=b.jaw(eye_s)
            T=b.pro(eye_s)[...,1]
            ang=np.arccos(np.clip((p[...,2]-j)/(T-j),-.17,1))
            shell=b.shape(eye_s,sgn*ang)
            shell[...,1]*=.958;shell[...,2]-=1.6
            p=mix(p,shell,smooth(.49,.92,al))
        uv=atlas.uv(rect,al,be) if rect else np.stack([.5+.494*si*rad/d[-1,0],.5-.494*co*rad/d[-1,0]],2)
        m.add(name,mat,p,wt,uv,flip=sgn<0)
    for sgn in [-1,1]:
        sign=[1,sgn,1]
        c=np.array(m.cfg['eye'])*sign
        r=m.cfg['eye_radius']
        axis=np.array([-.292,.945*sgn,.125])
        h=single(b.axis[0]);end='.L' if sgn>0 else '.R'
        disc(c,axis,[(0,11.6),(.25*r,11.3),(.54*r,10.1),(.8*r,7.9),(r,5.),(1.11*r,2.3)],1,'Cornea'+end,h,n=34,mcount=100)
        disc(c,axis,[(.87*r,6.5),(.98*r,6.9),(1.06*r,6.3),(1.18*r,5.9),(1.23*r,4.7),(1.31*r,5.7),(1.51*r,4.24),(1.73*r,1.3),(1.96*r,-3.4),(2.04*r,-6.9)],0,'Orbit'+end,h,lid,True,58,126)
        c=(np.array(m.cfg['ear'])+[0,3.58,1.45])*sign
        wt=along(c[0],b.stations,b.axis)
        if m.cfg.get('ear_visible',True) and not m.cfg.get('scaly_ear',False):disc(c,[.18,sgn,.04],[(0,.95),(3,1.09),(6,.78),(8,1.28),(9,1.55),(10,1.38),(12,-2.5),(14,-8)],0,'Tympanum'+end,wt,ear,False,23)
        # Nares at the transition from the dorsum to the lip.
        p=b.shape(np.array([92.]),np.array([.9*sgn]))[0]
        axis=[-.49,.74*sgn,.42]
        disc(p+unit(axis)*.46,axis,[(0,.23),(1.45,.56),(2.02,1.18)],2,'Nares'+end,h,n=9,mcount=36)
        disc(p,axis,[(1.88,1.75),(2.32,2.12),(2.92,1.8),(4.1,1.0),(5.63,-1.4)],0,'Nasal shields'+end,h,rim,False,16,44)
        for j in range(9):
            s=163+j*6.4
            ang=.64+.018*j
            p=b.shape(np.array([s]),np.array([sgn*ang]))[0]
            a,t=grid(10,21)
            m.bead('Superciliary scales',0,p,[5.2,2.51,2.03],along(s,b.stations,b.axis),n=10,m=20,uv=atlas.uv(brow,a,t))
    if m.cfg['crest']>0:
        i=0;s=193
        while s<753:
            height=interp(s,[(193,2),(209,5),(225,15),(242,17),(257,14),(276,9),(295,4.6),(326,4),(412,3.4),(520,2),(730,.72)])*m.cfg['crest']
            height*=1+.11*np.sin(i*7.29)
            base=b.bend(b.shape(np.array([s]),np.zeros(1)))[0]
            rad=2.67+.258*height
            t,v=grid(15,19)
            q=(v-.5)*2*pi
            width=np.maximum(0,1-t**1.47)**.75
            center=base+arraycoord(.76*height*t**1.38,0,(height+3)*t-3)
            p=center+arraycoord(rad*np.cos(q)*width,.57*rad*np.sin(q)*width*(1+.2*np.cos(3*q)),0)
            # Flaring root with a recurved point toward the tail.
            rect=spike
            m.add('Nuchal and dorsal crest',0,p,along(s,b.stations,b.axis),atlas.uv(rect,t,v),flip=True)
            s+=1.65*rad;i+=1
def iris(cfg,size=768):
    x=np.linspace(-1,1,size)
    a,b=np.meshgrid(x,x)
    d=np.hypot(a,b);t=np.arctan2(b,a)
    rng=np.random.default_rng(129)
    striped=0
    for i in [31,63,84,143,228,269]:
        striped+=np.cos(t*i+np.sin(d*12)*i*.017+rng.random()*6)/6
    grain=gaussian_filter(rng.normal(0,1,a.shape),1.27)
    pigment=colors(cfg)['iris']*(.92+.56*striped+grain*.55-.19*b)[...,None]
    pigment+=arraycoord(49,44,24)*bell((d-.53)/.032)[...,None]
    pigment=mix(pigment,arraycoord(29,24,14),smooth(.705,.815,d))
    pupil=np.hypot(a/max(.08,cfg.get('pupil_width',1.)),b/max(.08,cfg.get('pupil_height',1.)))
    pigment=mix(pigment,arraycoord(7,6,6),smooth(.487,.461,pupil+grain*.009))
    return np.uint8(np.clip(pigment,0,255))
