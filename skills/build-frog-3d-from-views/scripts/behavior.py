"""Joint constraints and continuous pose functions for the frog rig."""
from movement import *
from scipy.spatial.transform import Rotation as R
from scipy.interpolate import PchipInterpolator as pc, CubicSpline
from scipy.optimize import least_squares
def V(*args):return np.array(args,dtype='d')
def length(v):return np.linalg.norm(v)
def axis(v):return v/np.maximum(length(v),1.e-10)
def vec(x,y,z):return V(x,y,z)
def xyz(x=0,y=0,z=0):return R.from_euler('xyz',[x,y,z],degrees=True).as_matrix()
def rotate(v,ang):return R.from_rotvec(axis(v)*np.deg2rad(ang)).as_matrix()
def align(a,b):
    u=axis(a);v=axis(b);k=np.cross(u,v)
    return R.from_rotvec(axis(k)*np.arctan2(length(k),u@v)).as_matrix()
def sat(t):return max(0,min(1,t))
def ease(a,b,t):
    x=sat((t-a)/(b-a))
    return x*x*x*(10+x*(-15+6*x))
def hump(a,b,c,d,t):return ease(a,b,t)*(1-ease(c,d,t))
def sine(t):return sin(pi*sat(t))
def pair(p):return [p,p*S]
def lerp(a,b,w):return a+w*(b-a)
def seq(values):
    v=np.array(values,'d');return pc(v[:,0],v[:,1:],axis=0)
eye=EC.astype('d')
shoulder=V(130,415,152);el=V(222,464,103);hand=V(237,332,15)
hip=V(56,746,93);knee=V(253,607,75);heel=V(84,870,101);foot=V(266,680,14)
pel=V(0,672,142);jaw=V(0,344,220)
nt=10
tongue=26
fly=tongue+nt
wing=fly+1
tongpts=np.array([V(0,268-46*u,226+2*sin(pi*u)) for u in np.linspace(0,1,nt)])
pest=V(0,275,226)
bird=V(13,-300,179)
bind=np.vstack([bind,[pel,jaw],pair(el),pair(hand),pair(hip),pair(knee),pair(heel),pair(foot),tongpts,pest,pest,pest]).astype('d')
bind[4:6]=pair(shoulder)
names=list(names)
names[4:6]=['Humerus.L','Humerus.R']
names+=['Pelvis','Mandible']+[q+'.'+side for q in ['Radioulna','Palm','Femur','Tibiofibula','Tarsus','Hind foot'] for side in ['L','R']]
names+=['Tongue.%02d'%i for i in range(nt)]+['Prey','Flight.L','Flight.R']
N=len(names)
assert len(bind)==N
ident=np.eye(3)
# Convert the orientation of a bony segment to azimuth and depression.
def angles(d):return np.degrees([np.arctan2(d[0],-d[1]),np.arcsin(-d[2]/length(d))])
def segments(q):
    a,b=np.radians(q.reshape((-1,2))).T
    co=np.cos(b)
    return lens[:,None]*np.array([np.sin(a)*co,-np.cos(a)*co,-np.sin(b)]).T
legs=np.diff([hip,knee,heel,foot],axis=0)
lens=np.linalg.norm(legs,axis=1)
q0=np.ravel([angles(d) for d in legs])
def iklegs(H,D,q,level=1):
    # Minimum correction of the preferred fold, subject to a fixed sole and link lengths.
    def eq(x):
        a=segments(x);ds=H+a.sum(0)-D
        c=H+a[0];b=c+a[1]
        return np.r_[ds*.95,(x-q)*[.093,.12,.095,.093,.082,.11],min(0,c[2]-54)*.32,min(0,b[2]-75)*.32,min(0,c[0]-156)*.2,min(0,b[0]-57)*.20]
    return least_squares(eq,q,ftol=1e-5,xtol=1e-6,max_nfev=15).x
def elbow_location(h,w,pole):
    a=length(el-shoulder);b=length(hand-el)
    d=w-h;r=length(d);u=axis(d)
    l=(r*r+a*a-b*b)/max(2*r,.1)
    c=h+l*u;v=pole-c
    if r>a+b-.1:return h+d*(a/(a+b))
    return c+axis(v-u*(u@v))*sqrt(max(0,a*a-l*l))
def mid_rot(a,b,f):return R.from_rotvec(R.from_matrix(b@a.T).as_rotvec()*f).as_matrix()@a
def start():
    p=bind.copy();m=np.tile(ident,(N,1,1));s=np.ones((N,3))
    s[fly:]=.0002
    return p,m,s
def look(p,m,s,blink,seek=0,up=0):
    for j,si in enumerate([1,-1]):
        sign=V(si,1,1)
        ax=EB[0]*si*sign
        e=eye*sign
        p[6+j]=p[1]+m[1]@(e-bind[1]-blink*(EB[2]*sign*3.3+[0,0,2.5]))
        m[6+j]=m[1]@xyz(z=seek)@rotate(ax,-up-3.1*blink)
        for k,turn in enumerate([46.7,-67.2]):
            n=8+j*2+k
            p[n]=p[1]+m[1]@(e-bind[1]-blink*(EB[2]*sign*2.45+[0,0,1.55]))
            m[n]=m[1]@rotate(ax,blink*turn)
def face(p,m,s,gape=0,flip=0,at=bird):
    p[13]=p[1]+m[1]@(jaw-bind[1]);m[13]=m[1]@xyz(gape*28)
    if gape==0:
        p[tongue:fly]=p[1]+(tongpts-bind[1])@m[1].T;m[tongue:fly]=m[1];return
    # The free end unfurls from the lower lip. The tongue thickens as it retracts.
    floor=p[13]+m[13]@(V(0,175,249)-jaw)
    start=p[1]+m[1]@(tongpts[0]-bind[1])
    end=p[1]+m[1]@(tongpts[-1]-bind[1])
    a=lerp(start,floor,gape)
    b=lerp(lerp(end,floor+m[1]@V(0,-24,30),gape),at,flip)
    for k,t in enumerate(np.linspace(0,1,nt)):
        bend=m[1]@V(8*flip*gape,-2*gape,15*gape-24*flip)
        p[tongue+k]=a+(b-a)*t+bend*sin(pi*t)
        m[tongue+k]=align(V(0,-1,0),b-a+bend*pi*cos(pi*t))
        s[tongue+k]=1-gape*(1-flip)*.51
    return p[fly-1]
def transport(p,m,s,matrix,loc=V(0,0,0)):
    center=bind[2]
    for j in (1,2,12):
        p[j]=center+loc+matrix@(bind[j]-center);m[j]=matrix
def gular(p,m,s,g):
    p[3]=p[1]+m[1]@(bind[3]-bind[1]+V(0,-6.8*g,-17.2*g))
    m[3]=m[1];s[3]=[1+.071*g,1+.014*g,1+.059*g]
def limbs(p,m,s,j,w=hand,wr=ident,f=foot,fr=ident,angle=None,ik=1,pole=el,aim=None,extra=V(0,0,0)):
    # Work in the reflected, positive-lateral coordinate system of one leg.
    S=np.diag([(-1)**j,1,1])
    h=S@(p[2]+m[2]@((S@shoulder-bind[2])*s[2]))
    H=S@(p[12]+m[12]@(S@hip-pel))
    if length(w-h)>273:w=h+axis(w-h)*273
    e=elbow_location(h,w,pole) if aim is None else aim
    for n,o,v,r in [(4,h,shoulder,align(el-shoulder,e-h)),(14,e,el,align(hand-el,w-e)),(16,w,hand,wr)]:
        p[n+j]=S@o;m[n+j]=S@r@S
    if angle is None:angle=q0
    if ik>0:
        angle=lerp(angle,iklegs(H,f,angle),ik)
    d=segments(angle)
    T=H.copy()
    for i in range(3):
        n=18+2*i+j
        p[n]=S@T
        m[n]=S@align(legs[i],d[i])@S
        T+=d[i]
    p[24+j]=S@lerp(T,f,ik)
    m[24+j]=S@fr@S
    return e,H,H+d[0],H+d[0]+d[1],T
def still():
    pos,rot,scale=make_poses()
    for i in range(NKEY):
        p,m,s=start()
        p[:12]=pos[i];m[:12]=rot[i];s[:12]=scale[i]
        for j in (0,1):
            a=4+j
            old=V(223*(-1)**j,461,102)
            p[a]+=m[a]@(bind[a]-old)
            # match the same subtle pressure on each forearm
            p[14+j]=p[a]+m[a]@(bind[14+j]-bind[a]);m[14+j]=align(bind[16+j]-bind[14+j],bind[16+j]-p[14+j])
        face(p,m,s)
        yield p,m,s
def walk(t):
    p,m,s=start()
    q=6*(t-.20)/2.9
    v=sat(q/6)
    # Blend the velocity at both ends, then alternate the diagonal pairs.
    r=6*v
    def ramp(r):
        if r<.5:return r*r
        if r>5.5:return 5.5-(6-r)**2
        return r-.25
    dist=104
    travel=ramp(r)*dist
    p[0,1]-=travel
    g=hump(.0,.35,3.05,3.4,t)
    roll=sin(pi*(q+.15))*g;press=(.5-.5*cos(2*pi*q))*g
    transport(p,m,s,xyz(-1.5*g+1.25*press,-2.65*roll,-2.78*roll),V(-13*roll,0,21*g-9*press))
    m[12]=xyz(-.8*g,2.6*roll,4.4*roll)
    p[12]+=V(12*roll,0,-3*g)
    m[1]=xyz(-3.4*g+1.85*press,1.72*roll,-2.12*roll)
    p[1]+=V(-6*roll,-6*g,6*g-2*press)
    s[2,0]=1+.023*press
    gular(p,m,s,(.39+.27*sin(2*pi*q*.64))*g)
    look(p,m,s,hump(2.79,2.887,2.916,3.06,t),1.7*roll,.72*g)
    face(p,m,s)
    def step(ph):
        off=0;lift=0;tilt=0
        for k in range(ph,7,2):
            u=sat((q-k+.14)/(.525 if k==6 else .86))
            new=5.5 if k>=5 else k+1.14
            off=lerp(off,new,ease(.025,.99,u))
            if 0<u<1:
                lift=sin(pi*u)**1.6
                tilt=sin(2*pi*u)*sin(pi*u)
        return V(0,travel-off*dist,0),lift,tilt
    for j in (0,1):
        a,u,l=step(j)
        b,v,d=step(1-j)
        W=hand+a+V(21*u,0,53*u)
        F=foot+b+V(32*v,0,51*v)
        angles=q0+V(5*v+.093*b[1],-3*v,2.5*v,1.1*v,7*v+.064*b[1],-3*v)
        limbs(p,m,s,j,W,xyz(17*l,-3*u,7*u),F,xyz(12*d,-3*v,11*v),angles,1,el+V(21*u,.37*a[1],28*u))
    return p,m,s

# Ground reaction, push-off, flight, forelimb contact and recovery.
jumpLine=seq([
(0,0,0,0),(.16,-5,8,-2),(.375,-29,4,3),(.472,-34,4,3.5),
(.525,-12,13,-.25),(.59,102,64,-11),(.66,328,193,-20),(.71,543,318,-22),
(.764,787,437,-18),(.835,1108,491,-10),(.90,1403,446,1),(.962,1682,320,9),
(1.025,1937,105,12),(1.062,2025,35,9),(1.102,2070,10,1),(1.18,2100,2,2.5),
(1.27,2108,12,-2.2),(1.41,2100,1,.4),(1.66,2100,0,0),(2.,2100,0,0)])
jumpFold=seq([(0,*q0),(.49,*q0),(.56,63,8,-150,-1,44,15),
(.62,92,19,-151,6,65,19),(.672,125,25,-153,14,96,21),
(.72,147,21,-164,16,139,15),(.77,159,25,-174,21,162,21),
(.82,162,26,-173,21,164,22),(.875,151,21,-170,18,154,18),(.935,119,26,-150,11,111,26),
(.99,92,28,-149,6,89,22),(1.042,75,19,-151,2,62,19),
(1.095,60,8,-149,-2,48,17),(1.18,*q0),(2.,*q0)])
frontPath=seq([(0,*hand),(.52,*hand),(.596,226,402,19),(.64,222,424,83),(.71,228,362,245),
(.79,239,291,449),(.848,246,240,478),(.911,240,234,354),
(.98,224,263,149),(1.020,218,225,27),(1.045,225,255,15),(1.125,*hand),(2.,*hand)])
footMotion=seq([(0,0,0),(.60,0,0),(.68,0,0),(.734,66,12),(.785,132,24),(.83,140,23),(.90,110,21),(.977,57,12),(1.05,8,1),(1.093,0,0),(2.,0,0)])
def jump(t):
    p,m,s=start()
    d,h,pitch=jumpLine(t)
    p[0,1]-=d
    air=hump(.585,.753,.956,1.085,t)
    coil=hump(.145,.425,.502,.58,t)+.75*hump(1.005,1.092,1.168,1.335,t)
    transport(p,m,s,xyz(pitch),V(0,0,h))
    s[2]=[1+.059*coil-.035*air,1+.028*coil,1-.145*coil]
    p[2,2]-=18*coil
    p[1,2]-=18*coil
    m[1]=xyz(pitch-6.7*air-1.58*hump(1.15,1.385,1.465,1.76,t))
    gular(p,m,s,.36*hump(.0,.21,.24,.44,t)+.88*hump(1.24,1.52,1.56,1.97,t))
    look(p,m,s,hump(.99,1.066,1.129,1.295,t),0,2.4*hump(.003,.274,.657,.852,t))
    face(p,m,s)
    for j in (0,1):
        sgn=1-2*j
        local=t+.006*sgn*air
        q=jumpFold(local)
        # Until the kick is complete the pads stay planted. Set them down again after the wrists.
        pre=1-ease(.666,.758,t)
        post=ease(1.010,1.105,t)
        tip=foot+V(0,d if t<.90 else d-2100,0)
        W=frontPath(local)
        W=lerp(W,hand+V(0,d,0),1-ease(.548,.602,t))
        W=lerp(W,hand+V(0,d-2100,0),ease(1.013,1.045,t))
        e=el+V(10*air,44*air,0.89*h+42*air)
        u=hump(.605,.70,.945,1.02,t)
        yaw,tipPitch=footMotion(local)
        tipPitch*=ease(.696,.747,t)*(1-ease(.99,1.055,t))
        tip[2]+=hump(.661,.706,.712,.748,t)*7.4+hump(1.0,1.048,1.079,1.13,t)*7.1
        limbs(p,m,s,j,W,xyz((-13+22*hump(.59,.70,.75,.95,t))*u,-9*u,14*u),
           tip,xyz(tipPitch,0,yaw),q,pre+post,e)
    return p,m,s
flight=seq([(0,-123,-355,320),(.27,-85,-243,240),(.47,-51,-235,203),(.66,42,-304,244),
 (.81,72,-286,208),(1,13,-300,177),(1.155,*bird),(1.25,*bird),(3,*bird)])
def feed(t):
    p,m,s=start()
    def hold(a,b,c,d):return hump(a,b,c,d,t)
    follow=hold(.11,.51,.56,.836)
    watch=hold(.465,.847,.956,1.165)
    focus=hold(.095,.627,.999,1.19)
    lean=hold(.91,1.21,1.267,1.619)
    lunge=hold(1.032,1.203,1.265,1.511)
    gape=hold(1.045,1.198,1.308,1.496)
    flip=hold(1.133,1.2165,1.245,1.382)
    swallow=hold(1.405,1.61,1.704,2.025)
    suck=hold(1.92,2.094,2.162,2.39)
    m[2]=xyz(-2.24*focus+1.85*lean,0,-1.42*follow)
    p[2]+=V(-4*follow,-28*lean,9*focus+14*lean+8*swallow)
    s[2,1]=1+.051*lean
    p[1]+=V(-9*follow+5*watch,-11*focus-58*lean-22*lunge,17*focus-15*lunge+10*lean+17*swallow+4*suck)
    m[1]=xyz(-3.4*focus+6.2*watch-5.5*gape+3.*lunge-6.2*swallow+2.35*suck,2.15*follow-1.2*watch,-6.7*follow+4.8*watch+1.22*lean)
    gular(p,m,s,.57*hold(.0,.288,.361,.71)+.43*gape+1.58*swallow+.91*suck+.5*hold(2.42,2.69,2.76,3.))
    p[3]+=V(0,13*gape,-19*gape+3*swallow)
    look(p,m,s,hold(1.289,1.414,1.531,1.80)+.7*hold(1.966,2.095,2.125,2.316),-4.86*follow+3.7*watch,-3.1*watch+1.2*swallow)
    tip=face(p,m,s,gape,flip)
    for j in (0,1):limbs(p,m,s,j,pole=el+V(15*lean,-21*lean,6*lean))
    if .03<t<1.46:
        payload=flight(t)
        a=hold(.03,.166,1.34,1.46)
        if t>=1.21:
            payload=lerp(payload,tip+V(0,-9,6),ease(1.21,1.226,t))
        else:
            payload=payload+V(3*sin(47*t),3*cos(28*t),6*sin(38*t))*(1-ease(.75,1.133,t))
        rot=xyz(13*sin(26*t)+123*ease(1.25,1.39,t),18*cos(19*t),-59+58*sin(t*5))
        p[fly:]=payload
        s[fly:]=max(.0002,a)
        m[fly]=rot
        for j in (0,1):
            m[wing+j]=rot@xyz(y=(-1)**j*(43*sin(2*pi*t*21)-14)*(1-ease(1.21,1.29,t)))
    return p,m,s
clips=[('Idle',10.,30),('Walk',3.4,60),('Jump',2.,60),('Feed',3.,60)]

def create_actions(selected):
    """Sample only the requested procedural actions in memory."""
    tracks={}
    for (label,duration,fps),pose in zip(clips,(None,walk,jump,feed)):
        if label not in selected:
            continue
        t=np.arange(1+round(duration*fps),dtype='d')/fps
        frames=still() if pose is None else map(pose,t)
        p,m,s=map(np.array,zip(*frames))
        for k,channel in zip(('time','p','m','s'),(t,p,m,s)):
            tracks[label+'_'+k]=channel
    return tracks
