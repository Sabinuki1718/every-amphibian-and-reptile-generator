"""Non-lizard starting forms. All dimensions use 500 design units per snout-vent span."""
import numpy as np
from geometry import (unit,pi,bell,smooth,mix,along,grid,normals,single,axis_sweep,
                      PchipInterpolator)
from scales import arraycoord as xyz,colors
from shields import shields
from limbs import limbs
from action import rot,line_up

def scale_mask(cfg,p,s,angle,step):
    eye=cfg['eye']
    ok=(np.linalg.norm(np.abs(p)-eye,axis=1)>cfg['eye_radius']*1.19)
    sn,an,r=cfg['nostril']
    ok&=~((abs(s-sn)<r*1.6)&(abs(angle-an)<.18))
    ok&=~((s<cfg['skull_end'])&(abs(angle-1.70)<.09))
    if cfg.get('ventral'):
        start,end,_,span=cfg['ventral']
        ok&=~((s>start)&(s<end)&(angle>pi-span))
    if cfg.get('armor'):
        start,end,_,span,_,_=cfg['armor']
        ok&=~((s>start)&(s<end)&(angle<span))
    if cfg['form']=='turtle':
        shell=cfg['shell']
        ok&=abs(s-shell['center'])>shell['length']*.43
    return ok

class Form:
    def __init__(self,m,atlas):
        self.cfg=c=m.cfg
        self.atlas=atlas
        self.form=c['form']
        self.snake=self.form=='snake'
        self.turtle=self.form=='turtle'
        profile=np.array(c['profile'],float)
        self.pro=PchipInterpolator(profile[:,0],profile[:,1:])
        self.end=profile[-1,0]
        self.skull=c['skull_end']
        self.rect=(12,12,6120,2200)
        self.stations=np.linspace(self.skull,self.end,47 if self.snake else 27)
        if self.turtle:
            # Rigid central joint for shell, shoulders and pelvis. Separate neck and tail.
            self.stations=np.r_[self.skull,np.linspace(self.skull+6,202,4),c['shell']['center'],np.linspace(548,self.end,8)]
        self.focus=np.argmin(abs(self.stations-c['focus']['macro'][0]))
        if self.turtle:self.focus=5
        m.joint('Root',[350,0,0])
        self.axis=[]
        for j,v in enumerate(self.stations):
            name='Head' if j==0 else ('Spine.04' if j==self.focus else f'Axis.{j:02d}')
            self.axis.append(m.joint(name,self.center(v)))
        self.rigid=self.axis[self.focus]
        if not self.snake:
            self.attachment=[self.rigid if self.turtle else self.axis[np.argmin(abs(self.stations-c['limbs'][part][0][0]))] for part in ('front','hind')]

    def center(self,s):
        _,top,bot=self.pro(s)
        return np.array([s,0.,(top+bot)/2])
    def bind(self,s,t):
        if self.turtle:
            s=np.interp(s,[70,self.skull,201,231,515,548,self.end],[70,self.skull,201,self.stations[5],self.stations[5],548,self.end])
        return along(s,self.stations,self.axis)
    def surface(self,s,t):
        w,top,base=np.moveaxis(self.pro(np.clip(s,70,self.end)),-1,0)
        co=np.cos(t)
        if self.snake:
            # A broader contact patch leaves room for transverse belly shields.
            co=np.where(co<0,co*(1+.44*(1-co*co)),co)
        if self.form=='crocodilian':
            f=smooth(self.skull+40,self.skull-5,s)
            co=co*(1+.34*f*(1-co*co))
        lip=smooth(self.skull,self.skull-8,s)*bell((abs(t)-1.70)/.048)
        return xyz(s,w*np.sin(t)*(1-.052*lip),.5*(base+top+(top-base)*co))

    def uv(self,s,t):
        return self.atlas.uv(self.rect,(s-70)/(self.end-70),t/(2*pi)+.5)
    def project(self,color,s,t,lateral,height):
        # Each landmark gives a centre and one edge in the source image.
        for key in ('side','top','belly'):
            if key not in self.atlas.ref:continue
            knots=np.array(self.cfg['projection'][key],float)
            x,y,ex,ey=(np.interp(s,knots[:,0],k) for k in knots.T[1:])
            v=2*height-1 if key=='side' else lateral
            sample=self.atlas.ref[key](x+(ex-x)*v,y+(ey-y)*v)
            co=np.cos(t)
            weight=(1-smooth(.39,.83,abs(co)) if key=='side' else smooth(.21,.77,co if key=='top' else -co))
            weight=weight*smooth(knots[0,0],knots[0,0]+3,s)*smooth(knots[-1,0],knots[-1,0]-3,s)
            color=mix(color,sample,.85*weight)
        return color

    def paint(self,u,t):
        c=self.cfg;pal=colors(c)
        s=70+u*(self.end-70)
        q=2*pi*s/c['period']
        a=abs(t);co=np.cos(t)
        kind=c['pattern']
        if kind=='bands':wave=np.cos(q+.63*np.cos(4*t)+.13*np.sin(3*q))
        elif kind=='longitudinal':wave=np.cos(9*t+.47*np.sin(q))
        elif kind=='spots':wave=np.cos(q+1.64*np.cos(3*t))*.58+.49*np.cos(t*5)
        else:wave=np.zeros_like(s+t)
        v=smooth(.29,.56,wave)*smooth(self.skull-17,self.skull+8,s)
        color=mix(pal['base'],pal['stripe'],v)
        line=bell((a-1.23-.1*np.cos(q))/.11)*smooth(self.skull+30,self.skull-12,s)
        color=mix(color,pal['stripe'],line*.65)
        color=mix(color,pal['spot'],bell((wave-.18)/.12)*.39*smooth(self.skull-7,self.skull+21,s))
        color=mix(color,pal['belly'],smooth(1.78,2.28,a))
        color=self.project(color,s,t,np.sin(t),.5+.5*co)
        return mix(color,pal['stripe']*.41,smooth(self.skull,self.skull-5,s)*bell((a-1.70)/.03))

    def skin(self,m):
        self.atlas.chart(self.rect,lambda u:u*72,lambda u:u*0+5,self.paint)
        s,t=grid(430,113)
        s=70+s*(self.end-70);t=(t-.5)*2*pi
        p=self.surface(s,t)
        m.add('Integument',0,p,self.bind(s,t),self.uv(s,t),stations=s[:,0])
        shields(m,self,self.atlas)

    def face(self,m):
        c=self.cfg
        r=c['eye_radius']
        tone=colors(c)
        rim=self.atlas.swatch(2,lambda u,t:mix(tone['spot'],tone['base'],.71+.18*np.cos(u*7+t*11)))
        fixed=single(self.axis[0])
        for sg,side in ((1,'.L'),(-1,'.R')):
            center=np.array(c['eye'])*[1,sg,1]
            d=unit(np.array([-.18,sg,.49 if self.form=='crocodilian' else .2]))
            u=unit(np.cross(d,[0,0,1]))
            v=np.cross(u,d)
            a,t=grid(34,65);ang=2*pi*t
            x=np.sin(ang);y=np.cos(ang)
            ray=x[...,None]*u+y[...,None]*v
            # Corneal cap with its own UVs, surrounded by a sculpted orbital ring.
            p=center+r*(ray*a[...,None]+d*(.84-.53*a*a)[...,None])
            m.add('Cornea'+side,1,p,fixed,np.stack((.5+.484*a*x,.5-.484*a*y),axis=-1))
            rr=.89+.83*a
            q=center+r*(ray*rr[...,None]+d*(.51+.13*bell((a-.14)/.13)-1.46*a*a)[...,None])
            m.add('Brow'+side,0,q,fixed,self.atlas.uv(rim,a,t))
            sn,an,rn=c['nostril']
            pos=self.surface(sn,sg*an)
            axis=unit(np.array([-.22,sg*np.sin(an),np.cos(an)]))
            ey=unit(np.cross(axis,[0,0,1]));ez=np.cross(axis,ey)
            m.bead('Nostril'+side,2,pos+.16*rn*axis,[rn,rn*.71,rn*.39],fixed,axes=np.array([ey,ez,axis]))
            U=np.linspace(70.38,self.skull-.5,85)
            seam=self.surface(U,sg*1.70)
            seam[:,1]*=1.047
            lead=r*.038+.043
            p,_,_=axis_sweep([[*point,lead] for point in seam],90,8)
            m.add('Lip seam'+side,2,p,fixed)

def build(m,atlas):
    b=Form(m,atlas)
    b.skin(m)
    b.face(m)
    legs=[] if b.snake else limbs(m,b,atlas)
    return b,legs

def snake_path(b,c):
    """Integrate one period at unit speed. Root travel and body phase use the same curve."""
    period=(b.end-b.skull)/c['waves']
    def turn(u):
        return c['undulation']*np.cos(2*pi*u)
    grid=np.linspace(0.,1.,4097)
    def integrate(values):
        return np.r_[0.,np.cumsum(.5*(values[1:]+values[:-1]))]*period/(len(grid)-1)
    x=integrate(np.cos(turn(grid)))
    y=integrate(np.sin(turn(grid)))
    y-=y.mean()
    stations=b.stations
    along=(stations-b.skull)/period
    start=.5*(b.end+b.skull-x[-1]*c['waves'])
    def sample(u,moving):
        phase=along-u if moving else along
        local=phase%1
        angle=turn(phase)
        pos=np.column_stack((np.interp(local,grid,x)+np.floor(phase)*x[-1]+start,np.interp(local,grid,y)))
        travel=x[-1]*u if moving else 0.
        pos[:,0]+=travel
        if not moving:
            # Keep the trunk planted while the head explores. Fade into the same seam pose.
            yaw=.16*np.sin(2*pi*u)+.052*np.sin(4*pi*u)
            glance=angle+yaw*smooth(.155,0.,along/c['waves'])
            def chords(a):
                mid=.5*(a[1:]+a[:-1])
                return np.diff(stations)[:,None]*np.column_stack((np.cos(mid),np.sin(mid)))
            pos[:-1]-=np.cumsum((chords(glance)-chords(angle))[::-1],axis=0)[::-1]
            angle=glance
        return pos,angle,travel
    return sample

def make_actions(m,b,legs):
    bind=np.array(m.bind)
    c=m.cfg
    trajectory=snake_path(b,c) if b.snake and c.get('travel')=='arc' else None
    def segment(key,duration):
        times=np.linspace(0,duration,round(duration*60)+1)
        positions=np.tile(bind,(len(times),1,1))
        rotations=np.tile(np.eye(3),(len(times),len(bind),1,1))
        scales=np.ones_like(positions)
        for i,t in enumerate(times):
            u=t/duration;phase=2*pi*u
            p=positions[i];mat=rotations[i]
            p[0]=0.
            if trajectory:
                body,angles,travel=trajectory(u,key=='Slither')
                p[0,0]=-travel
                p[b.axis,:2]=body
                for k,angle in zip(b.axis,angles):
                    mat[k]=rot([0,0,1],angle)
                frac=(b.stations-b.skull)/(b.end-b.skull)
                scales[i,b.axis,1]+=.016*np.sin(phase*2)*bell((frac-.39)/.23)
                continue
            if b.snake:
                # Travelling bend in the tangent angle. Integrate along fixed-length links.
                wave=c['waves']
                f=(b.stations-b.skull)/(b.end-b.skull)
                delta=phase if key=='Slither' else .08*np.sin(phase)
                angles=c['undulation']*np.cos(2*pi*wave*f-delta)
                angles*=.32+.68*smooth(0,.14,f)
                step=np.diff(b.stations)
                yaw=.5*(angles[1:]+angles[:-1])
                x=np.r_[0,(np.cos(yaw)*step).cumsum()]
                y=np.r_[0,(np.sin(yaw)*step).cumsum()]
                pivot=.5*(b.skull+b.end)
                for j,k in enumerate(b.axis):
                    p[k,:2]=[pivot+x[j]-.5*x[-1],y[j]-np.mean(y)]
                    mat[k]=rot([0,0,1],angles[j])
                    scales[i,k,1]+=.016*np.sin(phase*2)*bell((f[j]-.39)/.23)
                if key=='Slither':p[0,0]=-u*(b.end-b.skull)/wave*(1-.23*c['undulation']**2)
                continue
            # Head turns and tail follow-through. The shell and its plates stay rigid.
            walk=key=='Walk'
            gait=phase*2 if walk else phase
            for j,s in zip(b.axis,b.stations):
                pivot=225 if b.turtle else b.skull+51
                a=(.09 if walk else .18)*np.sin(gait)*smooth(pivot,b.skull,s)
                if s>=548:
                    pivot=548
                    a=(.063 if walk else .036)*np.sin(gait-2*(s-548)/(b.end-548))*smooth(548,b.end,s)
                hinge=np.array([pivot,0.,bind[j,2]])
                mat[j]=rot([0,0,1],a)
                p[j]=hinge+mat[j]@(bind[j]-hinge)
                if not b.turtle:
                    scales[i,j,1]+=.019*np.sin(phase*2)*bell((s-380)/93)
            if not walk:continue
            step=c['stride_length']
            p[0,0]=-2*u*step
            for sg,hind,ids,A,E,C,D in legs:
                upper,lower,foot=ids
                # A planted foot cancels the root translation between swing phases.
                early=(sg>0)==bool(hind)
                centers=(.25,1.25,2.25) if early else (.75,1.75)
                path=lift=0.
                for center in centers:
                    v=np.clip((u*2.5-center+.216)/.432,0.,1.)
                    lift+=np.sin(pi*v)**2
                    path+=(.5 if center in (.25,2.25) else 1.)*v*v*(3-2*v)
                dest=C+np.array([step*(2*u-path),sg*6*lift,15*lift])
                direction=unit(dest-A);pole=E-(A+C)/2
                side=unit(pole-direction*np.dot(pole,direction))
                dist=np.linalg.norm(dest-A)
                d=(np.dot(E-A,E-A)-np.dot(C-E,C-E)+dist*dist)/(2*dist)
                joint=A+d*direction+side*np.sqrt(max(1,np.dot(E-A,E-A)-d*d))
                mat[upper]=line_up(E-A,joint-A)
                mat[lower]=line_up(C-E,dest-joint)
                p[lower]=joint;p[foot]=dest
        return times,positions,rotations,scales
    return {k:segment(k,{'Idle':4.,'Slither':2.8,'Walk':4.4 if b.turtle else 3.2}[k]) for k in c['actions']}
