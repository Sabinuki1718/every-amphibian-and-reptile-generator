"""Retarget a folded anuran body. Units are sculpt coordinates before final SVL calibration."""
from meshmath import *
from scipy.spatial import cKDTree

def normal_map(p,f):
    # Weld UV duplicates for normals but do not weld the independently rigged limbs.
    _,inverse=np.unique(np.round(p,4),axis=0,return_inverse=True)
    inverse=inverse.ravel()
    ff=inverse[f]
    v=np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])
    out=np.zeros((inverse.max()+1,3),'f')
    for k in range(3):np.add.at(out,ff[:,k],v)
    return normalise(out[inverse])
def morph(cfg,src):
    k=cfg['leg'];hw=cfg['head'];bw=cfg['body'];h=cfg['height'];sn=cfg['snout']
    ee=cfg['eye'];pad=cfg['disc'];bulk=cfg['muscle']
    b=src['bind'];B=b.copy()
    def torso(p):
        x,y,z=p.T
        face=smooth(456,318,y)
        scale=1+(hw-1)*face+(bw-1)*(1-face)
        q=p.astype('d').copy()
        q[:,0]*=scale
        q[:,1]+=(sn-1)*np.minimum(0,y-344)
        q[:,2]+=smooth(30,127,z)*123*(k-1)+(h-1)*(z-50).clip(0)*(1-.7*face)
        return q
    def limb(points,side,hind):
        pivot=b[18 if hind else 4]*np.column_stack([side,np.ones_like(side),np.zeros_like(side)])
        shift=np.column_stack([pivot[:,0]*((bw-1) if hind else ((hw+bw)*.5-1)),np.zeros(len(points)),np.zeros(len(points))])
        return pivot+shift+(points-pivot)*k
    B[1:4]=torso(b[1:4]);B[12:14]=torso(b[12:14]);B[6:12]=torso(b[6:12])
    for j in (4,5,*range(14,26)):
        B[j]=limb(b[j:j+1],np.array([1 if j%2==0 else -1]),j>=18)[0]
    B[26:]=torso(b[26:])
    def transform(i):
        p=src['p'+str(i)];n=src['n'+str(i)]
        x,y,z=p.T;X=abs(x)
        side=np.where(x<0,-1.,1.)
        if i in [0,1,3,4,5,6]:
            j=int(src['j'+str(i)][0,0])
            return (B[j]+ee*(p-b[j])).astype('f'),n
        if i==8:return (p-b[36]+B[36]).astype('f'),n
        q=torso(p)
        if i==7:
            tongue=src['j7'][:,0]>=26
            q[tongue]=p[tongue]+(B[26]-b[26])
            B[26:36]=b[26:36]+B[26]-b[26]
        if i==2:
            mask=src['skin'].astype('f')/255
            part=mask.argmax(1)
            mask/=mask.sum(1,keepdims=True).clip(.1)
            body,arm,thigh,shin,ank,toe,hand=mask.T
            a=arm+hand;d=thigh+shin+ank+toe
            q=q*body[:,None]+limb(p,side,False)*a[:,None]+limb(p,np.tanh(x/41),True)*d[:,None]
            # Preserve volume, disc profile and eye/lid registration.
            protrusion=(bulk-1)*k*(20*arm+38*thigh+33*shin+21*ank)*smooth(12,47,z)
            tips=np.array([path[-1] for path in fingers+toes],dtype='f')
            dist,ix=cKDTree(tips[:,:2]).query(np.column_stack((X,y)))
            center=tips[ix,:2].copy();center[:,0]*=side
            q[:,:2]+=(p[:,:2]-center)*((pad-1)*k*(toe+hand)*smooth(30,13,dist))[:,None]
            eye=np.where((x>=0)[:,None],b[6],b[7])
            orb=np.where((x>=0)[:,None],B[6],B[7])
            zone=smooth(89,53,np.linalg.norm(p-eye,axis=1))[:,None]
            q=q*(1-zone)+(orb+ee*(p-eye))*zone
            dorsal=body*smooth(176,296,z)*smooth(335,414,y)
            parotoid=cfg['gland']*28*gauss((X-107)/34)*gauss((y-399)/44)*gauss((z-272)/54)*body
            ridge=cfg['ridge']*12*gauss((X-80+.00054*(y-490)**2)/10)*dorsal*smooth(760,620,y)
            crown=cfg['brow']*44*gauss((X-76)/21)*gauss((y-282)/19)*smooth(338,361,z)
            wart=src['glands'][:,0].astype('f')*5.5*(cfg['relief']-1)*smooth(40,185,z)*smooth(292,386,y)
            q+=n*(protrusion+parotoid+ridge+crown+wart)[:,None]
            q[:,2]=np.maximum(q[:,2],0)
        q=q.astype('f')
        new=normal_map(q,src['f'+str(i)]) if i==2 else n
        bad=np.sum(new*new,axis=1)<.5
        new[bad]=n[bad]
        return q,new
    bodies=[transform(i) for i in range(9)]
    # One unit is set from the deformed snout and vent, excluding the feet.
    body=src['skin'][:,0]>160
    length=np.ptp(bodies[2][0][body,1])
    unit=.001*(cfg.get('svl_mm') or 32.)/length
    return bodies,B,unit
def retarget(label,src,anim,B,cfg):
    tm,p,m,s=[anim[label+'_'+key].astype('d') for key in ['time','p','m','s']]
    b=src['bind'];k=cfg['leg']
    P=B[None,:,:]+(p-b)*k
    M=m[:,1]
    def mul(A,x):return np.einsum('nij,nj->ni',A,np.broadcast_to(x,(len(tm),3)))
    # Child controls are expressed in head space before conversion back to root space.
    for j in [3,6,7,8,9,10,11,13,*range(26,len(b))]:
        delta=p[:,j]-p[:,1]-mul(M,b[j]-b[1])
        fac=cfg['eye'] if 6<=j<12 else 1.
        P[:,j]=P[:,1]+mul(M,B[j]-B[1])+fac*delta
    if label=='Feed':
        capture=(tm>=1.215)&(tm<1.46)
        P[capture,36:]=P[capture,35:36]+(p[capture,36:]-p[capture,35:36])
    return tm,P,m,s
def webs(src,B,cfg):
    # Extra membrane for a broader foot. Join to the existing toe shafts.
    v=[];f=[];uv=[];ids=[]
    for j,s in enumerate([1,-1]):
        q=24+j;center=src['bind'][q]
        for r,(a,b) in enumerate(zip(toes,toes[1:])):
            count=20
            u,t=np.meshgrid(np.linspace(.01,.99,11),np.linspace(0,1,count))
            l=np.linspace(0,1,5)
            t=.23+(cfg['web']-.23)*t*(1.-.15*np.sin(u*pi))
            A,D=[np.stack([np.interp(t,l,ray) for ray in np.asarray(path).T],-1) for path in (a,b)]
            xyz=A+(D-A)*u[:,:,None]
            xyz[:,:,0]*=s;xyz[:,:,1]+=4*s
            xyz[:,:,2]+=2*np.sin(pi*u)
            xyz=(xyz-center)*cfg['leg']+B[q]
            i=np.arange(t.size).reshape(t.shape)[:-1,:-1].ravel()+len(v)
            tri=np.vstack([np.stack([i,i+1,i+11],1),np.stack([i+1,i+12,i+11],1)])
            if s>0:tri=tri[:,::-1]
            f.extend(tri);v.extend(xyz.reshape(-1,3))
            uv.extend(np.stack((u,t),2).reshape(-1,2));ids.extend([[q,0,0,0]]*t.size)
    v=np.asarray(v,'f');f=np.asarray(f,'i')
    return v,normal_map(v,f),np.asarray(uv,'f'),f,np.asarray(ids,'u1'),np.tile([1.,0,0,0],(len(v),1))
