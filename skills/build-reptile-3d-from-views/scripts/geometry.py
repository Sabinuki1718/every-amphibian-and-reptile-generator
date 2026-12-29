"""Surface lofts in snout-to-tip coordinates. X caudal, Y lateral, Z dorsal."""
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
from math import pi
norm=lambda x:np.linalg.norm(x,axis=-1,keepdims=True)
def unit(a):return a/np.maximum(1e-16,norm(a))
def smooth(l,h,x):
    t=np.clip((x-l)/(h-l),0,1)
    return t*t*(3-2*t)
def bell(x):return np.exp(-x*x)
def interp(x,xy):return np.interp(x,*np.asarray(xy).T)
def mix(a,b,t):return a+(b-a)*t[...,None]
def knots(a,b):return np.linspace(a,b,max(int(abs(a-b))+1,2))
def make_weights(*pairs):
    out=np.zeros(np.broadcast_arrays(*(p[1] for p in pairs))[0].shape+(4,))
    bones=np.zeros_like(out,dtype='uint8')
    for i,(j,w) in enumerate(pairs):
        out[...,i]=w;bones[...,i]=j
    return bones,(out/np.maximum(out.sum(-1,keepdims=True),1.e-12)).astype('f')
def single(id):return make_weights((id,1.))
def along(x,positions,ids):
    f=np.clip(np.interp(x,positions,np.arange(len(ids))),0,len(ids)-1)
    j=np.minimum(np.floor(f).astype(int),len(ids)-2)
    t=f-j
    return make_weights((np.asarray(ids)[j],1-t),(np.asarray(ids)[j+1],t))
def line(path,n):
    x=np.asarray(path,dtype='d')
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(x[:,:3],axis=0),axis=1))]
    v=np.linspace(0,d[-1],n)
    return CubicSpline(d,x[:,:3],bc_type='natural')(v),PchipInterpolator(d,x[:,3:])(v),v,d
def frame(c,ref=(0,0,1)):
    d=unit(np.gradient(c,axis=0));start=np.array(ref)
    if abs(np.dot(d[0],start))>.97:start=np.eye(3)[np.argmin(abs(d[0]))]
    y=unit(np.cross(start,d[0]));Y=[]
    for a in d:
        y=unit(y-a*np.dot(a,y));Y.append(y)
    Y=np.array(Y)
    return Y,unit(np.cross(d,Y))
def axis_sweep(path,n,m,ref=(0,0,1)):
    c,r,u,d=line(path,n)
    e,f=frame(c,ref)
    v=np.linspace(-pi,pi,m+1)[None,:,None]
    p=c[:,None,:]+(r[:,0:1]*e)[:,None,:]*np.sin(v)+(r[:,-1:]*f)[:,None,:]*np.cos(v)
    return p,u,d
def lattice(nx,ny):
    j=np.arange(nx*ny).reshape(nx,ny)[:-1,:-1].ravel()
    return np.stack([np.stack([j,j+ny,j+1],1),np.stack([j+1,j+ny,j+ny+1],1)],1).reshape(-1,3)
def normals(p,closed=True):
    t=np.gradient(p,axis=1)
    if closed:t[:,0]=t[:,-1]=(p[:,1]-p[:,-2])*.5
    n=unit(np.cross(np.gradient(p,axis=0),t))
    if closed:
        for i,j in [(0,1),(-1,-2)]:
            if np.ptp(p[i],axis=0).max()<1.e-5:
                n[i]=unit(n[j].mean(0))
    return n
def grid(nx,ny):
    return np.meshgrid(np.linspace(0,1,nx),np.linspace(0,1,ny),indexing='ij')
class Assembly:
    def __init__(self,cfg):
        self.cfg=cfg
        self.meshes={}
        self.bones=[]
        self.bind=[]
    def joint(self,label,origin):
        self.bones.append(label);self.bind.append(np.array(origin,dtype='d'))
        return len(self.bones)-1
    def add(self,label,mat,p,wt,uv=None,closed=True,flip=False,faces=None,normal=None,stations=None):
        p=np.asarray(p)
        nx,ny=p.shape[:2]
        n=normals(p,closed) if normal is None else normal
        f=lattice(nx,ny) if faces is None else faces
        if flip:n=-n;f=f[:,::-1]
        if uv is None:uv=np.stack(grid(nx,ny),axis=2)
        i,w=wt
        tile=lambda a:np.broadcast_to(a,(nx,ny,4)).reshape(-1,4)
        q=(p.reshape(-1,3),n.reshape(-1,3),uv.reshape(-1,2),f,tile(i),tile(w))
        self.meshes.setdefault((label,mat),[]).append(q)
        if mat==0 and self.cfg.get('plate_relief',0)>0:
            from plates import field
            field(self,label,p,n,uv,wt,flip,stations)
    def join(self):
        for key,parts in self.meshes.items():
            out=[];offset=0
            for p,n,uv,f,j,w in parts:
                out.append((p,n,uv,f+offset,j,w));offset+=len(p)
            p,n,uv,f,ids,w=(np.concatenate(q) for q in zip(*out))
            # Each chart has its own boundary vertices, including exact copies at the poles.
            f=f[norm(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]])).ravel()>1.e-9]
            assert np.all(np.isfinite(p)) and np.allclose(w.sum(1),1,atol=.0001)
            yield (*key,p,n,uv,f,ids,w)
    def bead(self,label,mat,center,r,wt,axes=np.eye(3),n=14,m=26,uv=None):
        a,t=grid(n,m+1);a=(a-.5)*pi;t=(t-.5)*2*pi
        p=np.stack([np.sin(a),np.cos(a)*np.sin(t),np.cos(a)*np.cos(t)],2)
        self.add(label,mat,(p*r)@axes+center,wt,uv,flip=np.linalg.det(axes)<0)

