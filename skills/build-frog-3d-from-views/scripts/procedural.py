"""Assemble and skin the freshly generated surface, eyes, oral cavity and optional prey."""
import math
from behavior import *
from scipy.ndimage import gaussian_filter
from meshmath import normalise
from surface import geometry, normals

def compact(w):
    ids=np.argsort(-w,axis=1)[:,:4].copy()
    r=np.take_along_axis(w,ids,axis=1).astype('f')
    r[r<1.e-5]=0.
    ids[r==0]=0
    assert np.all(r.sum(axis=1)>.6)
    r/=r.sum(1)[:,None]
    r[:,0]=1-r[:,1:].sum(axis=1)
    return ids.astype('u1'),r
def bodyweights(p,attr,below):
    x,y,z=p.T;X=abs(x)
    W=np.zeros((len(p),26),'f')
    arm=attr[:,1]+attr[:,6]
    H=attr[:,0]
    head=smooth(474,333,y)*smooth(185,128,X)*smooth(54,144,z)
    head=np.maximum(head,smooth(440,328,y)*smooth(220,150,X)*smooth(88,130,z))
    head=np.maximum(head,smooth(159,121,X)*smooth(411,330,y)*smooth(60,112,z))
    throat=smooth(184,252,y)*smooth(426,344,y)*smooth(224,162,z)*smooth(126,65,X)
    chin=smooth(339,298,y)*smooth(-83,-14,z-lip(y,X))*below
    head=np.maximum(head,chin)
    head=np.maximum(head,throat)
    tail=smooth(490,690,y)
    W[:,12]=H*(1.-head)*tail
    W[:,2]=H*(1.-head)*(1-tail)
    W[:,13]=H*head*chin
    W[:,1]=H*head*(1.-chin)*(1.-throat)
    W[:,3]=H*head*(1.-chin)*throat
    u=np.arange(len(p))
    side=(x<0).astype(int)
    # smooth bends across the elbow and carpus; keep all fingertip pads rigid while planted
    d=smooth(194,242,X+(.59*(114-z)))
    k=smooth(381,328,y)*smooth(55,23,z)
    k=np.maximum(k,smooth(23,7,z)*smooth(393,367,y))
    k=np.maximum(k,attr[:,6])
    k=np.maximum(k,smooth(19,12,z))
    d=np.maximum(d,k)
    W[u,4+side]=arm*(1.-d)
    W[u,14+side]=arm*(d-k)
    W[u,16+side]=arm*k
    # femoral bases are buried in a soft pelvic cuff
    l=smooth(37,115,X)
    W[:,12]+=attr[:,2]*(1-l)
    W[u,18+side]=attr[:,2]*l
    W[u,20+side]=attr[:,3]
    digits=attr[:,5]
    h=np.maximum(smooth(785,672,y)*smooth(78,27,z),smooth(22,10,z))
    W[u,22+side]=attr[:,4]*(1.-h)
    W[u,24+side]=digits+attr[:,4]*h
    return W
def make_skin(src,size):
    p,n,f,uv,A=geometry(size)
    # Degenerate UV seams require separate tangent frames.
    uv[:,:,1]=1.-uv[:,:,1]
    a=np.column_stack((f.ravel(),uv.reshape(-1,2).view('i'))).astype('i')
    ids,idx=np.unique(a.view(np.dtype('V12')).ravel(),return_index=True,return_inverse=True)[1:]
    s=f.ravel()[ids]
    p,n,f,uv,A=p[s],n[s],idx.reshape(-1,3).astype('i'),uv.reshape(-1,2)[ids],A[s]
    y=p[:,1];X=abs(p[:,0])
    margin=p[:,2]-lip(y,X)-5.2*gauss((y-139)/30)
    mask=(margin[f].min(1)<0)&(margin[f].max(1)>=0)&(y[f].min(1)<346)
    attrs=np.column_stack([p,n,uv,A])
    extra=[];tris=[];pairs=[];low=[]
    # Split both vermilion edges geometrically so that the mouth has an articulated internal surface.
    for tri in f[mask]:
        edges=[]
        for i,j in zip(tri,np.roll(tri,-1)):
            if (margin[i]<0)!=(margin[j]<0):
                z=margin[i]/(margin[i]-margin[j])
                point=attrs[i]+z*(attrs[j]-attrs[i])
                edges.append(point)
        assert len(edges)==2
        pairs.append(edges)
        for side in (False,True):
            loop=[];cnt=0
            for i,j in zip(tri,np.roll(tri,-1)):
                if (margin[i]<0)==side:loop.append(i)
                if (margin[i]<0)!=(margin[j]<0):
                    loop.append(len(attrs)+len(extra));extra.append(edges[cnt]);low.append(side);cnt+=1
            for b in range(1,len(loop)-1):tris.append([loop[0],loop[b],loop[b+1]])
    f=np.vstack((f[~mask],tris)).astype('i')
    att=np.vstack((attrs,extra)).astype('f')
    p,n,uv,A=att[:,:3],normalise(att[:,3:6]),att[:,6:8],att[:,8:]
    below=np.r_[margin<0,low]
    ids,w=compact(bodyweights(p,A,below))
    print('Skin',len(p),len(f),'lip segments',len(pairs),flush=True)
    oc=A[:,7].copy()
    oc*=1-.56*smooth(560,695,p[:,1])
    src['ao']=np.clip(255*oc,0,255).astype('u1')
    src['skin']=np.rint(A[:,:7].clip(0,1)*255).astype('u1')
    src['glands']=A[:,8:11]
    return (p,n,uv,f,ids,w),np.array(pairs)

class Forms:
    def __init__(self):
        self.arr=[];self.tri=[];self.n=0
    def add(self,p,uv,indices,rev=False,norm=None,wrap=False):
        # p is an array of sections and samples
        h,b,_=p.shape
        i=np.arange(h*b).reshape(h,b)[:-1,:-1].ravel()
        f=np.vstack((np.stack((i,i+1,i+b),1),np.stack((i+1,i+b+1,i+b),1)))
        if rev:f=f[:,::-1]
        if norm is None:
            v,u=np.gradient(p,axis=(0,1))
            if wrap:u[:,0]=u[:,-1]=p[:,1]-p[:,-2]
            norm=normalise(np.cross(u,v))*(-1 if rev else 1)
        self.tri.append(f+self.n)
        if isinstance(indices,(int,np.integer)):
            ids=np.zeros((h*b,4),'u1');ids[:,0]=indices
            w=np.zeros((h*b,4),'f');w[:,0]=1.
        else:ids,w=indices
        self.arr.append((p.reshape(-1,3),norm.reshape(-1,3),np.broadcast_to(uv,(h,b,2)).reshape(-1,2),ids,w))
        self.n+=h*b
    def done(self):
        p,n,uv,ids,w=[np.vstack(q) for q in zip(*self.arr)]
        f=np.vstack(self.tri)
        bad=np.linalg.norm(n,axis=1)<.1
        n[bad]=[0,0,1]
        return p,normalise(n),uv,f,ids,w
    def ellipsoid(self,o,axis,r,mat,k,count=16,rows=10):
        a,v=np.meshgrid(np.linspace(0,2*pi,count+1),np.linspace(.001,pi-.001,rows+1))
        q=np.stack([np.cos(a)*np.sin(v),np.sin(a)*np.sin(v),np.cos(v)],2)
        self.add(o+(q*r)@axis.T,mat,k,True,normalise(q/r)@axis.T)
    def rod(self,a,b,diam,col,k):
        w=axis(b-a);u=axis(np.cross(w,np.eye(3)[abs(w).argmin()]));v=np.cross(w,u)
        c=np.column_stack((u,v,w))
        self.ellipsoid(.5*(a+b),c,V(diam,diam,length(b-a)*.56),col,k,8,4)
def make_mouth(edges):
    g=Forms()
    for upper in (True,False):
        for edge in edges:
            a=edge[:,:3]
            r=np.linspace(0,1,10)[:,None,None]
            c=a+(jaw-a)*r
            c[:,:,2]+=np.sin(pi*r[:,:,0])*(17 if upper else -7)*smooth(339,266,a[:,1])
            # radial fluting within the palate
            c[:,:,2]+=np.sin(c[:,:,0]*.29+r[:,:,0]*5)*np.sin(pi*r[:,:,0])**2*.8
            c[-1]=lerp(c[-1],a,.00007)
            W=bodyweights(a,edge[:,8:],np.full(2,not upper))
            base=np.zeros(26);base[1 if upper else 13]=1
            rg=smooth(0,.18,r)
            weights=W[None,:,:]*(1.-rg)+base*rg
            uv=np.stack([c[:,:,0]/300+.5,.015+.412*np.maximum(np.broadcast_to(r[:,:,0],c[:,:,0].shape),.76*smooth(182,332,c[:,:,1]))],2)
            rev=np.cross((c[0,1]-c[0,0]),(c[1,0]-c[0,0]))[2]>0
            if not upper:rev=not rev
            nn=np.zeros_like(c);nn[:,:,2]=(-1 if upper else 1);nn[:,:,1]=-.15-.22*r[:,:,0];nn[:,:,0]=-c[:,:,0]*.0027
            g.add(c,uv,compact(weights.reshape(-1,26)),rev,normalise(nn))
    g.ellipsoid(V(0,321,222),ident,V(122,37,46),[.53,.417],1,72,24)
    # A highly vascular, rounded, flared pad with a central sulcus.
    a,t=np.meshgrid(np.linspace(0,2*pi,55),np.linspace(0,1,111))
    q=t*(nt-1)
    k=np.minimum(q.astype(int),nt-2)
    v=q-k
    rad=(15+6.5*gauss((t-.038)/.14)+13.7*gauss((t-.897)/.118))*(.008+.992*np.sqrt(np.maximum(0,1.-np.clip((t-.917)/.083,0,1)**2)))
    rad*=1+.018*np.sin(8*a+5*t)+.008*np.sin(19*a+38*t)
    p=tongpts[k]+(tongpts[k+1]-tongpts[k])*v[:,:,None]
    p[:,:,0]+=rad*np.cos(a)
    p[:,:,2]+=.65*rad*np.sin(a)-3.2*gauss(np.cos(a)/.23)*gauss((t-.85)/.16)*np.sin(a)
    p[:,:,1]-=smooth(.91,1,t)*7
    uv=np.stack([.01+.98*a/(2*pi),.501+.378*t],axis=2)
    ids=np.stack([tongue+k,tongue+k+1,k*0,k*0],2).astype('u1').reshape(-1,4)
    w=np.stack([1-v,v,v*0,v*0],2).reshape(-1,4)
    ids[w<1.e-7]=0
    g.add(p,uv,(ids,w),False,wrap=True)
    return g.done()
def make_fly():
    h=Forms()
    body=(.064,.954);abd=(.18,.954);eye=(.31,.954);hair=(.445,.954);silver=(.555,.954);vein=(.69,.954);shine=(.82,.954)
    def sphere(center,r,col,k=fly,M=ident,seg=20):
        h.ellipsoid(pest+center,M,r,col,k,seg,14)
    def rod(a,b,r,col,k=fly):h.rod(pest+a,pest+b,r,col,k)
    sphere(V(0,20,0),V(12,19,11),abd,M=xyz(-14))
    sphere(V(0,0,2),V(14,15,14),body)
    sphere(V(0,-15,3),V(11,9,10),hair)
    for j,u in enumerate([1,-1]):
        for k in range(3):
            a=V(u*6,-8+k*9,-2);b=V(u*(22+k*3),-19+k*19,-7)
            c=V(u*(22+k*6),-25+k*24,-22)
            rod(a,b,1.89,body);rod(b,c,1.3,hair);rod(c,c+V(u*4,-6+6*k,-3),1.05,hair)
            sphere(V(7*u,16+k*5,6-k*.9),V(1.9,1.6,1.7),vein,seg=9)
        sphere(V(7*u,-15,5),V(6.8,7.87,8.67),eye)
        sphere(V(8*u,-21,10),V(1.64,1,1.95),shine,seg=8)
        rod(V(4*u,-21,2),V(8*u,-32,6),.93,hair)
        wingAxis=xyz(12,0,-47*u)
        a=V(7*u,0,8);center=a+wingAxis@V(0,28,0)
        sphere(center,V(11.6,31,.87),silver,wing+j,wingAxis,28)
        for d in [-1,0,1]:
            pts=[center+wingAxis@V(d*9.8*sin(pi*t),-30+60*t,.68) for t in np.linspace(0,1,8)]
            for b,c in zip(pts,pts[1:]):rod(b,c,.52,vein,wing+j)
    return h.done()
def mucosa():
    rng=np.random.default_rng(48)
    y,x=np.mgrid[0:768,0:768].astype('f')/767
    noise=rng.standard_normal(x.shape)
    cell=gaussian_filter(noise,1.7)*5
    r=np.clip(y/.46,0,1)
    pix=(1-r[:,:,None])**1.15*V(99,35,37)+V(31,7,12)
    pix+=(4*noise+4*cell+np.sin(82*x+19*y)*4)[:,:,None]
    t=np.maximum((y-.5)/.38,0)
    q=np.sin(2*pi*x)
    glow=13*gauss((t-.87)/.2)+8*q+5.5*np.sin(52*x+8*y)*np.sin(t*3.14)
    color=V(171,69,78)+(noise*4.4+7*cell+glow+11*np.maximum(0,cell-.8))[:,:,None]
    pix[y>.48]=color[y>.48]
    pal=np.array([[39,37,32],[50,61,56],[131,47,28],[21,15,12],[159,173,165],[69,70,58],[223,224,199],[211,212,207]])
    pix[y>.90]=pal[np.minimum(7,(x[y>.90]*8).astype(int))]
    return pix.clip(0,255).astype('u1')

def rigid(p,n,uv,f,joint):
    ids=np.zeros((len(p),4),'u1')
    ids[:,0]=joint
    weights=np.zeros_like(ids,dtype='f')
    weights[:,0]=1
    return p,n,uv,f,ids,weights

def cornea(sign,joint):
    seg,rows=144,80
    # true spherical cornea, flattened posterior pole
    a,b=np.meshgrid(np.arange(seg)*2*math.pi/seg,np.arange(1,rows)*math.pi/rows)
    u=np.cos(a)*np.sin(b)*47.15;v=np.sin(a)*np.sin(b)*47.15;q=np.cos(b)*47.15-17
    q+=1.37*np.exp(-((u/24)**2+(v/23)**2))*(q>0)
    pp=np.column_stack((u.ravel(),v.ravel(),q.ravel()))
    pp=np.vstack(([0.,0.,31.52],pp,[0.,0.,-64.15]))
    verts=(EYE+pp@EB)*np.array([sign,1,1])
    i=np.arange(seg);j=(i+1)%seg
    idx=np.arange(seg*(rows-2));k=idx+1-seg*(((idx+1)%seg)==0)
    tri=np.vstack([np.stack([i*0,i+1,j+1],1),np.stack([idx+1,idx+1+seg,k+1],1),np.stack([k+1,idx+1+seg,k+1+seg],1),np.stack([i*0+len(pp)-1,j+len(pp)-seg-1,i+len(pp)-seg-1],1)])
    if sign<0:tri=tri[:,::-1]
    uv=pp[:,:2]/98+.5
    uv[:,1]=1.-uv[:,1]
    return rigid(verts,normals(verts,tri),uv,tri,joint)

def eyelids():
    for j,s in enumerate((1,-1)):
        ref=np.array([s,1,1],'f')
        for k,d in enumerate((1,-1)):
            l=8+2*j+k
            # arc of constant radius tracks the surface of the eye
            u,t=np.meshgrid(np.linspace(-1,1,73),np.linspace(0,1,48))
            a=1.10*u
            v=np.radians(d*(54.6+(66 if k==0 else 77)*t)+1.6*np.cos(u*pi*.82))
            r=(49.38 if k==0 else 48.21)+.48*gauss((t-.042)/.024)-.35*gauss((t-.124)/.03)
            r+=.037*np.sin(41*u+t*15)*np.sin(80*t+u*5)-1.1*gauss(t/.022)
            r-=smooth(.89,1,t)*8.9
            loc=np.stack([r*np.sin(a),r*np.cos(a)*np.sin(v),r*np.cos(a)*np.cos(v)],2)@EB
            p=(loc+EC)*ref
            # local derivative normals and tangent
            h,g=np.gradient(loc,axis=(1,0))
            n=np.cross(h,g)*d
            n=n/np.linalg.norm(n,axis=2)[:,:,None]*ref
            uv=np.stack([.5+.486*u,.5*k+.004+.488*t],2)
            i=np.arange(t.size).reshape(t.shape)[:-1,:-1].ravel()
            f=np.vstack([np.stack([i,i+1,i+73],1),np.stack([i+1,i+74,i+73],1)])
            if d*s<0:f=f[:,::-1]
            yield rigid(p.reshape(-1,3),n.reshape(-1,3),uv.reshape(-1,2),f,l)

def generate(cfg):
    src={'bind':bind,'bones':np.asarray(names)}
    skin,edges=make_skin(src,cfg['texture'])
    parts=[cornea(1,6),cornea(-1,7),skin,*eyelids(),make_mouth(edges),make_fly()]
    for i,mesh in enumerate(parts):
        for key,a in zip(('p','n','uv','f','j','w'),mesh):
            src[key+str(i)]=np.asarray(a,dtype={'f':'i','j':'u1'}.get(key,'f'))
    return src,create_actions(cfg['actions'])
