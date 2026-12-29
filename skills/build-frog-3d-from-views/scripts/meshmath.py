import numpy as np
from math import pi
def smooth(a,b,z):
    t=np.clip((z-a)/(b-a),0,1)
    return t*t*(3-2*t)
def gauss(x):
    return np.exp(-x*x)
fingers=[
[(252,336,14),(228,351,11),(207,362,10),(189,365,8),(174,374,7)],
[(245,323,13),(222,314,11),(202,302,9),(190,293,8),(178,285,7)],
[(249,320,14),(240,290,11),(231,258,10),(228,238,9),(220,208,7)],
[(265,325,14),(270,292,11),(279,267,10),(287,255,8),(297,236,7)]]
toes=[
[(250,695,14),(230,690,11),(207,682,9),(186,676,8),(164,669,7)],
[(255,691,14),(232,663,13),(215,634,11),(204,612,9),(184,567,7)],
[(262,686,15),(255,654,12),(256,613,10),(250,580,9),(253,532,7)],
[(277,682,13),(296,641,12),(308,596,10),(318,549,10),(330,497,7)],
[(278,691,14),(306,672,11),(323,649,9),(338,630,8),(366,605,7)]]

def normalise(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1.e-15)
def tangents(p,f,uv,n):
    e1=p[f[:,1]]-p[f[:,0]];e2=p[f[:,2]]-p[f[:,0]]
    A=uv[f[:,1]]-uv[f[:,0]];D=uv[f[:,2]]-uv[f[:,0]]
    sign=np.where(A[:,0]*D[:,1]-A[:,1]*D[:,0]<0,-1,1)
    U=normalise(e1*D[:,1:2]-e2*A[:,1:2])*sign[:,None]
    V=normalise(e2*A[:,0:1]-e1*D[:,0:1])*sign[:,None]
    def accum(arr):
        k=np.zeros_like(p)
        for j in range(3):np.add.at(k,f[:,j],arr)
        return k
    t=accum(U);t-=n*(t*n).sum(1)[:,None]
    k=np.sum(t*t,axis=1)<1.e-8
    t[k]=np.cross(n[k],np.eye(3)[abs(n[k]).argmin(1)])
    t=normalise(t)
    w=np.sign((np.cross(n,t)*accum(V)).sum(1))
    w[w==0]=1
    return np.column_stack((t,w))

def raster(uv,S):
    uv=uv*S-.5
    start=np.floor(uv.min(1)).astype('i').clip(0,S-1)
    end=np.ceil(uv.max(1)).astype('i').clip(0,S-1)
    size=end-start+1
    span=size[:,0]*size[:,1]
    bounds=np.r_[0,np.searchsorted(np.cumsum(span),np.arange(850000,span.sum(),850000)),len(span)]
    for l,r in zip(bounds,bounds[1:]):
        ids=np.repeat(np.arange(l,r,dtype='i'),span[l:r])
        offset=np.arange(len(ids),dtype='i')-np.repeat(np.cumsum(span[l:r],dtype='i')-span[l:r],span[l:r])
        x=start[ids,0]+offset%size[ids,0];y=start[ids,1]+offset//size[ids,0]
        rel=np.stack([x,y],1).astype('f')-uv[ids,0]
        A=uv[l:r,1]-uv[l:r,0];B=uv[l:r,2]-uv[l:r,0]
        det=A[:,0]*B[:,1]-A[:,1]*B[:,0]
        D=np.where(abs(det[ids-l])<1.e-13,1.e-13,det[ids-l])
        u=(rel[:,0]*B[ids-l,1]-rel[:,1]*B[ids-l,0])/D
        v=(A[ids-l,0]*rel[:,1]-A[ids-l,1]*rel[:,0])/D
        valid=(u>=-1.e-6)&(v>=-1.e-6)&(u+v<=1.000001)
        u,v=u[valid],v[valid]
        yield ids[valid],y[valid]*S+x[valid],np.stack([1-u-v,u,v],1)
