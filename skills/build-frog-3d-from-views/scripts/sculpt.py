"""Construct a signed distance field for the trunk, articulated folds and digits."""
from anatomy import *
from skimage.measure import marching_cubes

def log(*args):
    print(*args,flush=True)

def sculpt(H):
    X,Y,Z=[np.arange(a,b,H,dtype=f32) for a,b in [(0,400),(110,940),(-16,414)]]
    shape=len(X),len(Y),len(Z)
    F=np.full(shape,25,f32)
    K=np.zeros(shape,'u1')
    def part(a,b,pad=0):
        sl=tuple(slice(int(max(0,np.searchsorted(c,m-pad)-1)),int(np.searchsorted(c,n+pad)+1)) for c,m,n in zip([X,Y,Z],a,b))
        return sl,X[sl[0]][:,None,None],Y[sl[1]][None,:,None],Z[sl[2]][None,None,:]
    def mix(a,b,k):
        m=np.maximum(k-np.abs(a-b),0)
        return np.minimum(a,b)-m*m*(.25/k)
    def put(sl,d,k=5,index=0,cut=False):
        q=F[sl]
        if cut:
            q[:]=-mix(-q,d,k)
        else:
            if index: K[sl][d<q]=index
            q[:]=mix(q,d,k)
    def ball(c,r,k=5,index=0,mat=None,cut=False):
        r=np.asarray(r)
        sl,x,y,z=part(c,c,max(r)+k+5)
        if mat is None:u,v,w=x-c[0],y-c[1],z-c[2]
        else:u,v,w=local(c,mat,x,y,z)
        l=np.sqrt((u/r[0])**2+(v/r[1])**2+(w/r[2])**2)
        put(sl,(l-1)*np.cbrt(r.prod()),k,index,cut)
    def stroke(data,k=5,index=0,cut=False,zscale=1):
        data=np.array(data,dtype=f32)
        if data.shape[1]==4:data=np.column_stack((data,data[:,3]*zscale))
        # Cubic centre line with elliptical sections
        s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(data[:,:3],axis=0),axis=1))]
        steps=np.ceil(np.diff(s)/9).astype(int)
        ss=np.concatenate([np.linspace(l,r,n,endpoint=False,dtype=f32) for l,r,n in zip(s,s[1:],steps)]+[s[-1:]])
        P=np.stack(curve(np.column_stack((s,data)),ss),axis=1)
        sl,*_=part(P[:,:3].min(axis=0),P[:,:3].max(axis=0),P[:,3:].max()+min(12,k)+6)
        Q=np.full(F[sl].shape,25,f32)
        for c,b in zip(P,P[1:]):
            sub,x,y,z=part(np.minimum(c,b),np.maximum(c,b),max(*c[3:],*b[3:])+min(12,k)+4)
            Xd=x-c[0];Yd=y-c[1];Zd=z-c[2]
            ax,ay,az,dr,dh=b-c
            e=(c[3]+b[3])/(c[4]+b[4])
            l=ax*ax+ay*ay+(az*e)**2
            d=Xd*ax+Yd*ay+Zd*(az*e*e)
            t=np.clip((d+dr*c[3]*.84)/max(1,l-dr*dr*.84),0,1)
            # exact closest approach to a line, followed by radius interpolation
            t0=np.clip(d/l,0,1)
            t=t0*.35+t*.65
            r=c[3]+t*dr
            dist=np.sqrt((Xd-ax*t)**2+(Yd-ay*t)**2+((Zd-az*t)*r/(c[4]+dh*t))**2)-r
            sel=tuple(slice(a.start-u.start,a.stop-u.start) for a,u in zip(sub,sl))
            np.minimum(Q[sel],dist,out=Q[sel])
        put(sl,Q,k,index,cut)
    log('voxels',shape)
    for j in range(125,835,55):
        sl,x,y,z=part((0,j,0),(182,j+55,375))
        r,top,mid,bt,p=wp(y)
        # planes of the face and subtle bilateral relief
        top=top+gauss((y-259)/82)*(11*gauss((x-69)/25)-4*gauss(x/26))
        top=top+(4*gauss((x-10)/13)-2*gauss(x/6))*gauss((y-518)/156)
        top=top+(10*gauss((x-58)/23)-3*gauss(x/24))*gauss((y-625)/77)
        top=top+9*gauss((x-39)/20)*gauss((y-704)/52)
        top=top+7*gauss(x/12)*gauss((y-748)/64)-12*gauss((y-450)/125)-19*gauss((y-555)/121)-4*gauss((x-24)/11)*gauss((y-715)/74)
        bt=bt-4*gauss((x-45)/21)*gauss((y-284)/68)+5*gauss(x/18)*gauss((y-397)/66)
        ht=np.maximum(1,np.where(z>=mid,top-mid,mid-bt))
        R=np.maximum(r,1)
        rad=((x/R)**p+(np.abs(z-mid)/ht)**p)**(1/p)
        D=(rad-1)*np.minimum(R,ht)
        # upper and lower lips, jaw edge and gular folds
        m=z-lip(y,x)
        fade=smooth(366,342,y)
        D+=fade*(8.3*gauss(m/2.7)-1.9*gauss((m-8)/6.8)-1.8*gauss((m+8)/6)+1.25*gauss((m+17)/4))
        D+=gauss((y-328)/69)*(1.45*gauss((z-bt-6-(x/15)**2)/3.5)-1.8*gauss((z-bt-11-(x/15)**2)/5.5))
        D+=smooth(175,132,z)*(2.15*gauss((y-391+.0019*x*x)/5.1)-1.8*gauss((y-384+.0019*x*x)/6.5))
        D=np.where(y<134,np.sqrt((y-134)**2+x*x+(z-266)**2),D)
        D=np.where(y>824,np.sqrt((y-824)**2+x*x+(z-102)**2),D)
        F[sl]=np.minimum(25,D)
    log('torso')
    # Brow and transition to cheek
    ball((76,275,304),(51,57,60),22)
    ball((72,287,332),(42,53,36),11)
    stroke([(32,172,288,9),(52,193,298,12),(68,220,315,15),(79,245,334,19),(87,266,343,21),(87,296,337,20),(88,320,315,11)],13)
    ball((97,312,243),(36,45,31),14)
    ball((118,351,226),(20,38,28),10)
    def face():
        # raised circumtympanic fold
        stroke(fold,7)
        sl,x,y,z=part(EAR,EAR,43)
        u,v,q=local(EAR,TB,x,y,z)
        a=np.sqrt(u*u+v*v*1.05)
        d=F[sl]
        mask=smooth(32,20,a)*smooth(-19,-5,q)
        plane=1.8+4.1*gauss((a-23)/2.2)-1.7*gauss((a-19)/1.7)+1.2*gauss((a-3)/8)
        d[:]=(q-plane)*mask+d*(1-mask)
        sl,x,y,z=part(EYE,EYE,84)
        u,v,q=local(EYE,EB,x,y,z)
        a=np.sqrt(u*u+v*v)
        k=smooth(-23,27,v)
        # rolling upper eyelid
        ridge=np.sqrt((a-(42+2.6*k))**2+(q-(6.2+2.5*k))**2)-(4.8+3.6*k)
        muscle=np.sqrt((a-34.5)**2+((q+4)*.84)**2)-(12+3.8*k)
        put(sl,muscle,12)
        put(sl,ridge,4.6)
        socket=np.sqrt(a*a+(q+17)**2)-46.7
        cutter=-mix(38.35-a+.085*(q-10),q-5.5,1.6)
        put(sl,cutter,2.9,cut=True)
        # projecting narium
        ball(NAR,(12.4,13.9,9.8),9,mat=NB)
        sl,x,y,z=part(NAR,NAR,23)
        u,v,q=local(NAR,NB,x,y,z)
        a=np.sqrt((u*1.2)**2+v*v)
        put(sl,np.sqrt((a-6.7)**2+(q-6.5)**2)-2.95,2.1)
        put(sl,np.sqrt((u*1.2)**2+v*v+((q-8)*.49)**2)-6.15,1.5,cut=True)
    face()
    log('face')
    # Limbs and rolled folds
    stroke(arm,11,1)
    stroke(fore,8.5,1)
    stroke([(174,422,139,8),(200,437,119,7),(216,452,110,5)],6,1)
    stroke(thigh,14,2)
    stroke(calf,3.4,3)
    stroke(tars,4.5,4)
    log('legs')
    def rays(coords,b):
        if b==6:ball((252,326,13),(29,34,13),6,b)
        else:ball((267,680,13),(38,37,13),6,b)
        for j,l in enumerate(coords):
            p=np.array(l,dtype=f32)
            t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
            spans=np.array(curve(np.column_stack((t,p)),[0,.21*t[-1],t[1],(t[1]+t[2])*.5,t[2],(t[2]+t[3])*.5,t[3],t[-1]-13,t[-1]]),dtype=f32).T
            r=np.array([12,10,10,8.6,9.1,7.,8.,6.1,6.9],dtype=f32)
            if b==5:r*=.91
            v=(p[-1]-p[-2]);w=frame(v*[1,1,0])
            rad=(14 if b==6 else 11.6)*[.85,.9,1,.97,.95][j]
            spans[-1]-=v/np.linalg.norm(v)*4
            stroke(np.column_stack((spans,r,r*.9)),4.9,b)
            ball(p[-1]+[0,0,.4],(rad,7.75,rad*1.03),3.1,b,mat=w)
            # ventral articulation pads
            for t0 in p[1:-1]:
                ball((t0[0],t0[1],5.6),(6.2,6.5,5.6),2.4,b)
            sl,x,y,z=part(p[-1],p[-1],18)
            u,v,q=local(p[-1],w,x,y,z)
            g=F[sl]
            g+=1.7*gauss((v+1.8)/1.25)*smooth(-rad,-1,q)
        # webbing, a thin continuous surface with a concave edge
        for j,(a,bp) in enumerate(zip(coords,coords[1:])):
            p0=np.array(a,dtype=f32);p1=np.array(bp,dtype=f32)
            sl,x,y,z=part(np.minimum(p0.min(0),p1.min(0)),np.maximum(p0.max(0),p1.max(0)),11)
            q=np.full(F[sl].shape,25,f32)
            l0,l1=(.69,.565) if b==5 else (.33,.29)
            if b==5 and j==3:l0,l1=.50,.7
            for w in np.linspace(0,1,20,dtype=f32):
                t=(l0*(1-w)+l1*w)*(1-.27*np.sin(w*pi))
                a0=np.stack(curve(np.column_stack((np.linspace(0,1,5),p0)),np.linspace(0,t,4)),axis=1)
                a1=np.stack(curve(np.column_stack((np.linspace(0,1,5),p1)),np.linspace(0,t,4)),axis=1)
                loc=a0*(1-w)+a1*w
                for a,c in zip(loc,loc[1:]):
                    ax,ay,az=c-a
                    r=np.clip(((x-a[0])*ax+(y-a[1])*ay)/(ax*ax+ay*ay),0,1)
                    xy=((x-a[0])-r*ax)**2+((y-a[1])-r*ay)**2
                    h=3.3 if b==5 else 5.
                    d=np.sqrt(xy+((z-a[2]+2)-r*az)**2)-h
                    np.minimum(q,d,out=q)
            put(sl,q,5.5,b)
    rays(fingers,6)
    rays(toes,5)
    # contact on the substrate
    F[:,:,:26]=-mix(-F[:,:,:26],Z[None,None,:26]-.1,2.1)
    log('digits')
    sl,x,y,z=part((16,559,-5),(340,919,175))
    u=F[sl].copy()
    for _ in range(5):
        for j in range(3):
            u[:]=.5*u+.25*(np.roll(u,1,j)+np.roll(u,-1,j))
    F[sl]+= (u-F[sl])*smooth(34,60,x)*smooth(573,601,y)*smooth(169,144,z)*smooth(331,312,x)*smooth(906,882,y)*smooth(4,24,z)
    # smooth contact between calf muscles
    F=np.clip(F,-4*H,4*H)

    volume = np.concatenate((F[:0:-1], F),axis=0)
    P,T,_,_ = marching_cubes(volume, level=0, allow_degenerate=False)
    P[:,0] -= len(X)-1
    P *= H
    P += np.array([0,Y[0],Z[0]],dtype=f32)
    # Check winding by signed volume
    if np.einsum('ij,ij->',P[T[:,0]],np.cross(P[T[:,1]],P[T[:,2]]))<0:T=T[:,::-1].copy()

    I=np.rint((np.column_stack((abs(P[:,0]),P[:,1:]))-[0,Y[0],Z[0]])/H).astype(int)
    return P,T,K[tuple(I.T)]
