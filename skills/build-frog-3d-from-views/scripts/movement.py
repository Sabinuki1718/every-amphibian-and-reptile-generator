"""Breathing, gaze, and blinking on the axial skeleton."""
from anatomy import *
C0=np.array((0,510,0),'f')
B=np.array([[1,0,0],[0,0,1],[0,-1,0]],'f')
FPS=30
DURATION=10
NKEY=FPS*DURATION+1
T=np.arange(NKEY,dtype='f')/FPS
names=['Anchor','Skull','Spine','Gular floor','Elbow.L','Elbow.R','Eye.L','Eye.R','Upper lid.L','Lower lid.L','Upper lid.R','Lower lid.R']
EC=EYE-17*EB[2]
S=np.array([-1,1,1],'f')
bind=np.array([C0,[0,390,202],[0,509,143],[0,319,164],[223,461,102],[-223,461,102],EC,EC*S,EC,EC,EC*S,EC*S],'f')
def make_poses():
    from scipy.spatial.transform import Rotation as R
    def ease(a,b):
        t=np.clip((T-a)/(b-a),0,1)
        return t*t*t*(10+t*(-15+t*6))
    def held(a,b,c,d):return ease(a,b)*(1-ease(c,d))
    def breath(l):
        return sum(held(t0,t1,t2,t3)*q for t0,t1,t2,t3,q in l)
    # Short buccal pumps, separated by longer and deeper costal movements
    gl=breath([(.01,.32,.385,.69,.82),(.71,1.01,1.08,1.39,.69),(1.40,1.85,1.99,2.36,1.00),
               (2.78,3.06,3.11,3.38,.61),(3.42,3.74,3.78,4.1,.70),(4.37,4.81,4.90,5.29,.91),
               (5.31,5.56,5.66,5.98,.68),(6.03,6.31,6.4,6.67,.71),(6.89,7.26,7.36,7.76,1.),
               (8.14,8.46,8.54,8.79,.7),(8.80,9.12,9.17,9.49,.65),(9.49,9.7,9.74,10,.50)])
    chest=breath([(0,.84,1.07,1.98,.92),(2.13,2.85,3.04,3.99,.77),
                  (4.13,5.08,5.34,6.41,1.),(6.52,7.2,7.49,8.24,.74),(8.40,9.03,9.2,10,.71)])
    intent=held(1.41,1.94,3.35,4.28)
    scan=held(1.48,2.05,2.93,4.06)+.12*held(1.54,1.85,1.89,2.11)
    away=held(5.76,6.28,7.45,8.47)
    watch=held(5.97,6.62,7.58,8.86)
    lower=held(4.27,4.73,5.19,5.91)
    blinkA=held(1.010,1.124,1.181,1.383)
    blinkB=held(6.710,6.834,6.907,7.120)
    blink=blinkA+blinkB
    lean=scan-away*.79
    lift=intent+.62*watch-.27*lower
    pitch=-4.55*intent+.68*held(2.26,2.71,3.1,3.73)-2.84*watch+1.6*lower+.61*blink-.54*chest
    yaw=6.15*scan-5.9*away+1.1*held(2.28,2.66,3.19,3.83)
    roll=-2.06*scan+1.44*away+.38*chest
    positions=np.broadcast_to(bind,(NKEY,len(names),3)).astype('f').copy()
    rotations=np.broadcast_to(np.eye(3),(NKEY,len(names),3,3)).astype('f').copy()
    scale=np.ones((NKEY,len(names),3),'f')
    rot=lambda x,y,z:R.from_euler('xyz',np.column_stack((x,y,z)),degrees=True).as_matrix()
    def times(m,p):return np.einsum('nij,nj->ni',m,np.broadcast_to(p,(NKEY,3)))
    M=rot(pitch,roll,yaw)
    rotations[:,1]=M
    positions[:,1]+=np.column_stack((7.2*lean,-4.6*lift-1.8*chest,11.2*lift+4.55*chest-1.4*gl-2.35*blink))
    M2=rot(-1.9*lift-.76*chest,-.86*lean,2.18*lean)
    rotations[:,2]=M2
    positions[:,2]+=np.column_stack((3.15*lean,-2.4*lift,4.14*lift+2.05*chest))
    scale[:,2,0]=1+.056*chest
    scale[:,2,1]=1-.009*chest
    scale[:,2,2]=1+.031*chest
    positions[:,3]=positions[:,1]+times(M,bind[3]-bind[1]+np.column_stack((gl*0,-6.8*gl,-17.2*gl-.92*chest)))
    rotations[:,3]=M
    scale[:,3,0]=1+.071*gl
    scale[:,3,1]=1+.014*gl
    scale[:,3,2]=1+.059*gl
    for j,s in enumerate([1,-1]):
        positions[:,4+j]+=np.column_stack((1.8*lean-s*3.9*lift,-3.3*lift-s*3.1*lean,5.1*lift+1.64*chest+s*1.27*lean))
        rotations[:,4+j]=rot(2.5*lift,-s*2.7*lift,1.4*lean)
        reflect=np.array([s,1,1])
        axis=EB[0]*reflect*s
        a=EC*reflect
        b=blink if s==1 else held(1.021,1.132,1.192,1.395)+held(6.715,6.839,6.919,7.128)
        # Small saccades lead the change in head attitude
        look=3.5*held(.58,.72,1.73,2.22)-3.8*held(3.09,3.22,3.57,4.21)-4.3*held(5.44,5.61,6.35,6.64)+2.6*held(8.14,8.3,8.45,8.99)
        lookV=1.0*held(.51,.66,1.69,2.07)-1.8*held(3.02,3.22,3.78,4.02)+1.27*held(5.5,5.63,6.08,6.46)
        eyeR=R.from_rotvec(np.outer(np.radians(-lookV-3.1*b),axis)).as_matrix()
        axisz=np.array([0,0,1])
        eyeR=R.from_rotvec(np.outer(np.radians(look),axisz)).as_matrix()@eyeR
        positions[:,6+j]=positions[:,1]+times(M,a-bind[1]-np.outer(b,EB[2]*reflect*3.3+[0,0,2.5]))
        rotations[:,6+j]=M@eyeR
        for k,turn in enumerate((46.7,-67.2)):
            l=8+2*j+k
            positions[:,l]=positions[:,1]+times(M,a-bind[1]-np.outer(b,EB[2]*reflect*2.45+[0,0,1.55]))
            rotations[:,l]=M@R.from_rotvec(np.outer(np.radians(b*turn),axis)).as_matrix()
    for data in (positions,rotations,scale):
        assert np.allclose(data[0],data[-1])
    return positions,rotations,scale
