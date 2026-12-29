from geometry import *
from scales import *
class Body:
    def __init__(self,cfg):
        self.cfg=cfg
        a=np.array(cfg['profile'])
        self.pro=PchipInterpolator(a[:,0],a[:,1:])
        self.factor=500*cfg['ratio']/729
        s=np.linspace(570,1299,1501);t=(s-570)/729
        turn=cfg['tail_sweep']*(.18*np.sin(2.88*pi*t)-.73*smooth(0,.37,t)+1.12*smooth(.48,.94,t))
        d=(s[1]-s[0])*self.factor
        self.road=PchipInterpolator(s,np.stack([570+(np.cos(turn).cumsum()-1)*d,np.sin(turn).cumsum()*d,turn],1))
        self.jaw= PchipInterpolator([70,80,104,141,178,208,217,246,270],[292,288,278,264,249,236,232,212,187])
    def shape(self,s,v):
        r,T,B=np.moveaxis(self.pro(np.clip(s,70,1299)),-1,0)
        S=abs(v);c=np.cos(v);b=np.sin(v)
        jaw=smooth(273,194,s)
        J=(T+B)*.5*(1-jaw)+self.jaw(np.clip(s,70,270))*jaw
        # Broader cheeks, shallow snout, an angular orbital ridge and the fold at the throat.
        e=np.maximum(0,c);l=np.maximum(0,-c)
        h=J+(T-J)*e**(1+.38*jaw)-(J-B)*l**(1+.23*jaw)
        mid=smooth(102,150,s)*smooth(240,210,s)
        x=b*r*(1+.094*mid*e+.03*mid*l)
        swell=bell((s-157)/24)
        x+=np.sign(b)*(5.5*swell*bell((S-.897)/.41)+2.08*bell((s-189)/29)*bell((S-1.37)/.26))
        h+=swell*(-2.2*bell(S/.36)+5.25*bell((S-.55)/.25))
        h+=2.5*bell((s-125)/36)*bell((S-.63)/.15)
        # Temporal ridges behind the eye, cheek and dorsal folds.
        x+=np.sign(b)*(1.28*bell((S-.85-.003*(s-195))/.066)*bell((s-195)/30)+1.18*bell((S-1.34)/.071)*bell((s-197)/40))
        h-=4.2*bell((s-211)/40)*bell((pi-S)/.23)
        h+=1.36*np.sin(.54*s-2.5*S)*bell((s-254)/23)*smooth(1.6,2.7,S)
        x+=np.sign(b)*2*np.sin(.35*s-1.6*S)*bell((s-239-8*S)/25)*bell((S-1.35)/.54)
        x+=np.sign(b)*1.1*bell((S-1.55+.07*np.sin(s*.045))/.055)*bell((s-412)/110)
        h+=1.32*bell(S/.2)*smooth(197,253,s)*smooth(610,505,s)
        mouth=smooth(219,204,s)
        d=S-pi*.5
        x+=np.sign(b)*np.minimum(1,r/12)*mouth*(1.1*bell((d-.181)/.095)+1.23*bell((d+.18)/.125)-1.63*bell(d/.050))
        h-=np.sign(d)*mouth*(.105*bell(d/.04)+.45*bell((abs(d)-.105)/.078))
        return arraycoord(s,x,h)
    def bend(self,p):
        s,x,h=p.transpose(tuple([p.ndim-1]+list(range(p.ndim-1))))
        a,b,yaw=np.moveaxis(self.road(np.clip(s,570,1299)),-1,0)
        q=1-smooth(570,1010,s)
        floor=27*smooth(570,995,s)+9*smooth(920,1280,s)
        # The tail rests near the substrate without tapering to a flat tip.
        return arraycoord(np.where(s<570,s,a)-x*np.sin(yaw),b+x*np.cos(yaw),h-floor)
    def center(self,s):
        r,T,B=np.moveaxis(self.pro(np.clip(s,70,1299)),-1,0)
        return self.bend(arraycoord(s,0,.5*(T+B)))
    def setup(self,m):
        self.m=m
        q=m.joint
        q('Root',[350,0,0])
        self.stations=np.array([172,228,262,309,363,420,474,529,570,*np.linspace(603,1299,20)])
        self.axis=[q('Head' if i==0 else 'Spine.%02d'%i if s<570 else 'Tail.%02d'%(i-8),self.center(s)) for i,s in enumerate(self.stations)]
        self.mand=q('Jaw',[211,0,239])
        self.gular=q('Throat',[226,0,185])
        self.seg=[self.mand,self.gular]
        self.lids={}
        for side in [-1,1]:
            self.lids[side]=[q('Lid.'+n+('.L' if side>0 else '.R'),np.array(self.cfg['eye'])*[1,side,1]) for n in ('Upper','Lower')]
    def weight(self,s,a):
        s,a=np.broadcast_arrays(s,a)
        ids,w=along(s,np.r_[204,self.stations[1:]],self.axis)
        u=smooth(155,207,s)*smooth(244,205,s)
        f=smooth(214,196,s)*(abs(a)>pi/2)
        f*=1-.48*u
        g=smooth(143,208,s)*smooth(300,236,s)*smooth(1.71,2.76,abs(a))*(1-f)
        w*=np.maximum(0,1-f-g)[...,None]
        ids[...,2:]=self.seg
        w[...,2]=f;w[...,3]=g
        return ids,w
    def skin(self,atlas):
        rect=(12,12,6120,2200)
        U=[0,.255,.59,.817,1];S=[70,226,570,847,1299]
        s=PchipInterpolator(U,S)
        scale=self.cfg['scale_spacing']
        d=np.linspace(0,1,1400);u=s(d)
        step=interp(u,[(70,3.8),(120,5.2),(155,5.3),(260,4.2),(480,5.55),(600,7.22),(720,8.9),(910,7.4),(1150,5.2),(1299,3.5)])*scale
        arc=np.cumsum(np.gradient(u)*np.where(u<570,1.13,self.factor)/step);arc-=arc[0]
        r,T,B=self.pro(u).T
        rad=np.minimum(19,np.maximum(1,(r*.54+(T-B)*.23)/step))
        # Avoid pinching the chart at the nose and tip.
        rad=np.maximum(rad,interp(u,[(70,5),(196,9),(485,10),(566,6),(892,3),(1280,1)]))
        def paint(t,a):
            v=s(t)
            p=self.shape(v,a)
            col=pigment(v,a,p,self.cfg,atlas.ref)
            line=smooth(216,198,v)*bell((abs(a)-pi*.5)/.030)
            col=mix(col,np.array([54,36,18]),line*.96)
            return col
        atlas.chart(rect,lambda t:np.interp(t,d,arc),lambda t:np.interp(t,d,rad),paint,.78)
        slist=np.r_[70+45*np.linspace(0,1,82,endpoint=False)**1.6,np.linspace(115,222,136,endpoint=False),np.linspace(222,570,221,endpoint=False),np.linspace(570,1299,315)]
        theta=np.linspace(-pi,pi,185)
        theta=np.sort(np.concatenate([theta]+[q*pi/2+np.array([-.007,.007]) for q in (-1,1)]))
        theta=theta[abs(abs(theta)-pi/2)>1.e-6]
        v,a=np.meshgrid(slist,theta,indexing='ij')
        p=self.bend(self.shape(v,a))
        # Cross-section on the body side of each lip is left open to the oral lining.
        f=lattice(*v.shape);i=f.min(1)//v.shape[1];j=(f%v.shape[1]).min(1)
        valid=~((slist[i]<211)&((abs(theta[j])-pi/2)*(abs(theta[j+1])-pi/2)<0))
        uv=atlas.uv(rect,np.interp(v,u,d),(a+pi)/(2*pi))
        n=normals(p)
        du=map_coordinates(atlas.body_height,[(a+pi)/(2*pi)*(atlas.body_height.shape[0]-1),np.interp(v,u,d)*(atlas.body_height.shape[1]-1)],order=1)
        mask=smooth(75,102,v)*smooth(1299,1275,v)*smooth(0,.16,abs(abs(a)-pi/2)+smooth(215,233,v))
        p+=n*((du-.142*self.cfg.get('scale_relief',1.))*1.51*mask)[...,None]
        n=normals(p)
        for j in np.where(abs(abs(theta)-pi/2)<.02)[0]:
            q=np.sign(abs(theta[j])-pi/2)
            n[:,j]=unit(mix(n[:,j],arraycoord(0,np.sign(theta[j])*.42,q),smooth(218,190,slist)*.76))
        self.m.add('Integument',0,p,self.weight(v,a),uv,faces=f[valid],normal=n,stations=slist)
        self.mouth(slist[slist<=212],atlas)
    def mouth(self,slist,atlas):
        s=slist[:,None];t=np.linspace(-1,1,55)[None,:]
        for side in (1,-1):
            a=pi/2-side*.007
            edge=self.shape(s,a)
            p=arraycoord(edge[...,0]+0*t,edge[...,1]*t,edge[...,2]+(side*7.6-.2)*(1-t*t)*smooth(70,130,s)*smooth(222,188,s))
            wt=self.weight(s,t*0+a)
            self.m.add('Palate' if side>0 else 'Mandible lining',3,p,wt,closed=False,flip=side==1)
        self.m.bead('Tongue',4,[157,0,250],[55,21,6],single(self.mand),axes=np.array([[.932,0,-.363],[0,1,0],[.363,0,.932]]))
        self.m.bead('Oral valve',3,[207,0,234],[12,51,12],single(self.axis[0]))
