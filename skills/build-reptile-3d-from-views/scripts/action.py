import numpy as np
from geometry import *
from scipy.spatial.transform import Rotation
def rot(axis,angle):
    return Rotation.from_rotvec(np.array(axis)*angle).as_matrix()
def line_up(a,b):
    a=unit(a);b=unit(b);v=np.cross(a,b);c=np.dot(a,b)
    x,y,z=v;w=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    return np.eye(3)+w+w@w/max(1e-8,1+c)
def ant(m):
    j=m.joint('Ant.body',[0,0,0])
    def ball(x,r,mat=5):m.bead('Ant.'+str(mat),mat,x,r,single(j),n=12,m=20)
    ball([9,0,12],[6,5.6,5.2],7);ball([0,0,11],[6,3.7,4.9],7)
    ball([-6,0,11],[3,2.6,2.48]);ball([-16,0,12.8],[9.8,6.5,6.8])
    def wire(path,r,wt):
        pts=[[*p,r*(1-.68*i/(len(path)-1))] for i,p in enumerate(path)]
        xyz,u,d=axis_sweep(pts,13,8)
        xyz[...,2]=np.maximum(xyz[...,2],.1)
        m.add('Ant.appendages',6,xyz,wt)
    leg=[m.joint('Ant.tripod'+str(i),[0,0,0]) for i in range(2)]
    for y in [-1,1]:
        ball([10,4.8*y,13.1],[1.7,1.3,1.8])
        wire([[12,2*y,14],[15,4*y,17],[22,6*y,21],[27,10*y,19],[30,12*y,18]],.69,single(j))
        wire([[13,1*y,10],[16,3*y,9],[17,1.4*y,9]],1.2,single(j))
        for i in [-1,0,1]:
            wire([[3*i,y*2,11],[7*i,6*y,10],[10*i,10*y,13],[14*i,15*y,4],[16*i,17*y,.6],[19*i+1,19*y,.4]],1.12,single(leg[(int(y>0)+i)%2]))
    return [j,*leg]
def make_actions(m,b,legs):
    ids=ant(m) if 'Feed' in m.cfg['actions'] else []
    bind=np.array(m.bind)
    def clip(key,duration):
        n=int(duration*60)+1
        times=np.linspace(0,duration,n)
        trans=np.tile(bind,(n,1,1))
        mats=np.tile(np.eye(3),(n,len(bind),1,1));scales=np.ones(trans.shape)
        for i,t in enumerate(times):
            p,M,sz=trans[i],mats[i],scales[i]
            def ease(a,d):return smooth(a,d,t)
            def event(a,b,c,d):return ease(a,b)*ease(d,c)
            u=t/duration;cycle=u*2*pi
            rest=key=='Idle';walk=key=='Walk';jump=key=='Jump';feed=key=='Feed'
            move=0.;breath=np.sin(3*cycle)*.022*rest
            yaw=rest*(.29*event(.57,1.14,2.14,2.9)-.185*event(3.33,3.93,5.13,5.73))
            pitch=rest*(.072*event(.73,1.3,1.91,2.97)-.09*event(3.49,3.96,4.8,5.7))
            blink=rest*(event(1.88,1.973,2.018,2.12)+event(4.62,4.724,4.76,4.89))
            angle=0.;drop=0.;lift=0.;air=0.;spring=0.;stride=0.;rear=0.;look=0.;knee=0.;load=0.;land=0.
            if walk:
                stride=cycle*3
                move=u*3*119.
                breath=.008*np.sin(stride)
                pitch=.021*np.sin(2*stride)
                yaw=.085*np.sin(stride+.04)
                blink=event(2.78,2.854,2.89,2.967)
            if jump:
                # Short hop. Ground contact is held through compression, release and landing.
                load=event(.07,.32,.34,.5)
                land=event(.78,.92,.99,1.35)
                drop=24*load+18*land
                air=np.clip((t-.465)/.366,0,1)
                lift=4*air*(1-air)*126
                move=405*(.099*ease(.34,.465)+.807*air+.094*ease(.831,.945))
                pitch=.141*event(.145,.46,.53,.615)-.169*event(.561,.695,.736,.956)
                blink=event(.821,.914,.956,1.071)
                spring=event(.327,.515,.58,.843)
                rear=event(.45,.568,.625,.838)
            if feed:
                look=event(.09,.61,.87,1.163)
                yaw=-.13*event(.15,.54,.66,1.15)
                knee=event(.681,1.008,1.087,1.396)
                strike=event(1.018,1.204,1.311,1.631)
                recoil=event(1.454,1.746,1.87,2.246)
                pitch=-.134*look+.098*recoil
                angle=.28*event(.947,1.106,1.117,1.232)+.107*event(1.39,1.46,1.511,1.625)+.049*event(1.62,1.689,1.71,1.816)
                blink=event(1.132,1.205,1.244,1.341)+event(2.032,2.117,2.166,2.26)
                breath=.056*event(1.773,1.957,1.994,2.384)
            else:strike=0.
            if not m.cfg.get('blink',True):blink=0.
            p[0]=[-move,0,0]
            def axial(s,base):
                ph=(s-244)/290*pi
                front=smooth(504,221,s)
                wave=walk*np.sin(stride-ph)*13.6
                bend=walk*np.cos(stride-ph)*-.146
                tilt=(-.974*strike)*smooth(470,210,s)
                body=rot([0,0,1],bend)@rot([0,1,0],tilt)
                pt=np.array([315.,0,135])
                offset=[-15*strike*front,wave,(-drop-14*knee*front-46*strike*bell((s-365)/78)*smooth(240,290,s))+lift+walk*(2.8-2.8*np.cos(2*stride-ph))]
                return body@(base-pt)+pt+offset if strike else base+offset,body
            for j,s in zip(b.axis[:9],b.stations[:9]):
                p[j],M[j]=axial(s,bind[j])
                sz[j,1]+=breath*bell((s-370)/125)
                sz[j,2]+=breath*bell((s-342)/98)
            # Head, mandible, throat and lids are evaluated about independent pivots.
            pivot=np.array([209.,0,237])
            pos,R=axial(205,pivot)
            head=R@rot([0,0,1],yaw)@rot([0,1,0],pitch)
            def headpoint(x):return head@(x-pivot)+pos
            hi=b.axis[0];p[hi]=headpoint(bind[hi]);M[hi]=head
            p[b.mand]=headpoint(bind[b.mand]);M[b.mand]=head@rot([0,1,0],-angle)
            p[b.gular]=headpoint(bind[b.gular]+[-15*breath,0,-107*breath-7*angle])
            M[b.gular]=head
            for sign,pair in b.lids.items():
                for ix,j in enumerate(pair):
                    shift=[-2.56*blink,8.1*sign*blink,(-11.8 if not ix else 12.15)*blink]
                    p[j]=headpoint(bind[j]+shift);M[j]=head

            # Integrate the tail down its arc so its vertebrae keep their spacing.
            for k in range(9,len(b.axis)):
                j=b.axis[k];prev=b.axis[k-1]
                f=(k-8)/(len(b.axis)-9)
                wag=.143*rest*np.sin(cycle*2-5*f)*smooth(.1,.78,f)*np.sin(cycle/2)**2
                wag+=.17*walk*np.cos(stride-5*f)*(.81-.4*f)
                wag+=.165*feed*np.sin(cycle*1.52-f*3)*np.sin(cycle/2)**2
                wag+=.111*spring*np.sin(5*f)
                M[j]=rot([0,0,1],wag)
                delta=bind[j]-bind[prev]
                p[j]=p[prev]+.5*(M[prev]+M[j])@delta
                rise=lift*(1-.42*f)+spring*18*ease(.463,.575)*ease(.835,.724)*np.sin(f*6.1)
                p[j,2]=bind[j,2]+rise-drop*(1-smooth(0,.55,f))+walk*3.05*(1-np.cos(2*stride-3.13-f*3.2))*(1-f)
            # Diagonal pairs alternate. Maintain the planted wrist in world coordinates.
            for side,hind,joint,A,E,C,D in legs:
                upper,lower,foot=joint
                root=b.axis[7] if hind else b.axis[1]
                a=p[root]+M[root]@(A-bind[root])
                c=C.copy()
                swing=0.;reach=0.
                if walk:
                    early=(side>0)==bool(hind)
                    centers=[.25,1.25,2.25,3.25] if early else [.75,1.75,2.75]
                    path=0.
                    for center in centers:
                        f=np.clip((3.5*u-center+.207)/.414,0,1)
                        swing+=np.sin(pi*f)**2
                        path+=(.5 if center in [.25,3.25] else 1)*f*f*(3-2*f)
                    c+=np.array([move-119*path,side*11*swing,(25+5*hind)*swing])
                if jump:
                    k=rear if hind else spring
                    c[0]+=move-405*ease(.456,.842)
                    c[0]+= (86*event(.425,.533,.604,.77) if hind else -65*event(.5,.644,.71,.82))
                    c[1]+=side*14*k
                    c[2]+=lift*(.74 if hind else .9)+22*event(.471,.59,.708,.82)
                    if not hind:c[2]+=24*event(.336,.472,.508,.647)
                pole=E-(A+C)*.5
                delta=c-a;d=np.linalg.norm(delta);V=unit(delta)
                q=unit(pole-V*np.dot(pole,V))
                ru=np.linalg.norm(E-A);rl=np.linalg.norm(C-E)
                h=(ru**2-rl**2+d*d)/(2*d);k=np.sqrt(max(6,ru**2-h*h))
                e=a+h*V+q*k
                p[upper]=a;p[lower]=e;p[foot]=c
                M[upper]=line_up(E-A,e-a);M[lower]=line_up(C-E,c-e)
                M[foot]=rot([0,0,1],side*.067*swing)@rot([0,1,0],.093*swing-.155*spring*jump*(ease(.47,.538) if hind else 1)*ease(.815,.753))
            if ids:
                hide=.0001;R=np.eye(3)
                point=headpoint(np.array([123.,0,260.]))
                if feed:
                    bite=ease(1.166,1.208)
                    swallow=ease(1.257,1.53)
                    settle=ease(.746,1.123)
                    antpos=np.array([32+33*(1-settle),60*(1-settle)+9*np.sin(t*7)*(1-settle),0])
                    touch=headpoint(np.array([70+70*swallow,0,287-25*swallow]))
                    point=antpos*(1-bite)+bite*(touch-[0,0,12])
                    R=rot([0,0,1],-pi*.56+.23*np.sin(8*t))@rot([0,1,0],.28*swallow)
                    hide=.0001+.9999*ease(.01,.075)*ease(1.56,1.323)
                for v,j in enumerate(ids):
                    strideA=np.sin(47*t)*(1-ease(.77,1.17))*(1 if v==1 else -1) if v else 0.
                    p[j]=point+R@np.array([2.6*strideA,0,abs(strideA)*1.65])
                    M[j]=R;sz[j]=hide
        return times,trans,mats,scales
    durations={'Idle':6.4,'Walk':3.6,'Jump':1.8,'Feed':3.0}
    return {key:clip(key,durations[key]) for key in m.cfg['actions']}
