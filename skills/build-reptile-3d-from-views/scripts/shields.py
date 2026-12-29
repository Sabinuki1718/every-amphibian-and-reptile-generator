"""Broad belly, shell and back shields on differentiable, bound charts."""
import numpy as np
from geometry import unit, single, grid, pi
from geometry import lattice
from scales import arraycoord as xyz

def patches(m,group,boxes,surface,uvmap,binding,shape):
    """Each (u0,u1,v0,v1,rise) spans one closed shield. u is axial, v angular."""
    if not boxes:return
    a,b,c,d,height=np.asarray(boxes,float).T[:,:,None]
    if np.any(b<=a) or np.any(d<=c):raise ValueError('Order the edges of each shield')
    count=len(a)
    # Tessellate both surfaces so a long plate follows the dome, even at its margins.
    n={'ventral':11,'shell':21,'crest':9}[shape]
    side=n*n
    xx,yy=grid(n,n)
    x=xx.ravel()*2-1;y=yy.ravel()*2-1
    u=x*(.998-.039*abs(y)**12)
    v=y*(.998-.039*abs(x)**12)
    edge=(1.-.81*abs(x)**8)*(1.-.81*abs(y)**8)
    if shape=='ventral':
        u+=.085*v*v
        raised=.18+(.72+.16*x)*edge
    elif shape=='crest':
        raised=.095+edge*(.22+.78*np.exp(-7*y*y)+.12*x)
    else:
        raised=.18+edge*(.79-.22*(x*x+y*y))
    h=np.r_[raised,np.full_like(x,-.34)]
    U=(b+a)/2+(b-a)*.5*np.r_[u,.978*u][None,:]
    V=(d+c)/2+(d-c)*.5*np.r_[v,.978*v][None,:]
    P=surface(U,V)
    D1=surface(U+.0001,V)-surface(U-.0001,V)
    D2=surface(U,V+.0001)-surface(U,V-.0001)
    N=unit(np.cross(D1,D2))
    P+=N*(h[None,:]*height*m.cfg['plate_relief'])[...,None]
    P[...,2]=np.maximum(P[...,2],.035)
    top=lattice(n,n)
    ids=np.arange(side).reshape(n,n)
    border=np.r_[ids[:-1,0],ids[-1,:-1],ids[:0:-1,-1],ids[0,:0:-1]]
    after=np.roll(border,-1)
    tri=np.concatenate((top,top[:,::-1]+side,
        np.stack([after,border,border+side],1),np.stack([border+side,after+side,after],1)))
    pt=P[:,tri]
    f=unit(np.cross(pt[:,:,1]-pt[:,:,0],pt[:,:,2]-pt[:,:,0]))
    no=np.zeros_like(P)
    for j in range(3):
        for k,vi in enumerate(tri[:,j]):no[:,vi]+=f[:,k]
    no=unit(no)
    ids,wt=binding(U,V)
    ids=np.broadcast_to(ids,(*U.shape,4));wt=np.broadcast_to(wt,ids.shape)
    indices=(tri[None,:,:]+(2*side)*np.arange(count)[:,None,None]).reshape(-1,3)
    label='Scales • '+group
    flat=lambda q:q.reshape((2*side)*count,-1)
    mesh=flat(P),flat(no),flat(uvmap(U,V)),indices,flat(ids),flat(wt)
    m.meshes.setdefault((label,0),[]).append(mesh)
    shade=np.r_[.7+.29*edge,.36+0*x]
    m.platecolor[label].append(np.tile((shade*255).astype('u1'),count))
    m.count[label]+=count

def shields(m,b,atlas):
    c=m.cfg
    if c['form']=='snake' and c.get('ventral'):
        start,end,pitch,theta=c['ventral']
        rows=np.linspace(start,end,max(2,1+round((end-start)/pitch)))
        boxes=[(lo-.05*pitch,hi+.05*pitch,pi-theta,pi+theta,.105*pitch) for lo,hi in zip(rows,rows[1:])]
        def under(s,t):
            # Mirror just the narrow ventral chart around its seam.
            return b.uv(s,pi-abs(t-pi))
        patches(m,'Ventral shields',boxes,b.surface,under,b.bind,'ventral')
    if c['form']=='crocodilian' and c.get('armor'):
        start,end,pitch,theta,cols,rise=c['armor']
        rows=np.linspace(start,end,max(2,1+round((end-start)/pitch)))
        boxes=[]
        for u,v in zip(rows,rows[1:]):
            n=max(1,round(cols*min(1.,b.pro(u)[0]/48.)))
            angles=np.linspace(-theta,theta,n+1)
            for l,r in zip(angles,angles[1:]):
                boxes.append((u,v,l,r,rise*(1-.22*abs(l+r))*min(1,b.pro(u)[0]/12)))
        patches(m,'Dorsal shields',boxes,b.surface,b.uv,b.bind,'crest')
    if c['form']=='turtle':
        shell(m,b,atlas)

def shell(m,b,atlas):
    spec=m.cfg['shell']
    x=spec['center'];a=spec['length']*.5;w=spec['width']*.5
    z=spec['rim'];rise=spec['rise'];depth=spec['depth']
    def dome(u,t):
        lateral=w*np.cos(u)*np.sin(t)*(1+.065*np.sin(u))
        q=np.cos(u)*np.cos(t)
        return xyz(x+a*np.sin(u),lateral,z+np.where(q>0,rise*q,depth*q))
    rect=(4920,3088,1180,530)
    col=np.array(spec['color']);border=np.array(spec['border'])
    def shellcolor(u,t):
        # If the top view is calibrated its coordinates follow the shell surface.
        h=(u-.5)*pi
        grain=.8+.17*np.cos(12*h+3*np.cos(t*4))+.08*np.cos(39*h+8*np.cos(t*5))
        top=border+(col-border)*grain[...,None]
        lower=top*.47+np.array(m.cfg['pigment']['belly'])*.56
        base=np.where((np.cos(t)>0)[...,None],top,lower)
        p=dome(h,t)
        return b.project(base,p[...,0],t,np.sin(t),.5+.5*np.cos(t))
    atlas.chart(rect,lambda u:u*24,lambda u:u*0+5,shellcolor)
    def uv(u,t):return atlas.uv(rect,u/pi+.5,t/(2*pi)+.5)
    s,t=grid(122,173);s=(s-.5)*pi;t=(t-.5)*pi*2
    fixed=single(b.rigid)
    m.add('Shell',0,dome(s,t),fixed,uv(s,t))
    if spec['type']=='smooth':return
    def series(label,count,arcs,h):
        boxes=[]
        rows=np.linspace(-pi/2+.034,pi/2-.034,count+1)
        for l,r in arcs:
            for u,v in zip(rows,rows[1:]):
                boxes.append((u,v,l,r,h))
        patches(m,label,boxes,dome,uv,lambda u,v:fixed,'shell')
    series('Vertebral scutes',spec['vertebral'],[(-.365,.365)],6.0)
    series('Costal scutes',spec['costal'],[(-1.29,-.365),(.365,1.29)],5.2)
    series('Marginal scutes',spec['marginal'],[(-1.81,-1.29),(1.29,1.81)],4.)
    series('Plastral scutes',spec['plastral'],[(-pi,-1.81),(1.81,pi)],2.9)

