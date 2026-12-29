"""Skin microgeometry. Each imbricate plate is a closed island on the bound skin.
Layout uses local arclength on each ring and the axial geodesics of its chart.
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
from geometry import unit,norm,pi,bell,smooth
from collections import defaultdict

# Radial fan, with 3 concentric rings. The outer band turns into the buried skirt.
def topology(n):
    i=np.arange(n);j=(i+1)%n
    f=[np.stack([i*0,i+1,j+1],1)]
    for t in (1,n+1):
        f.extend([np.stack([i+t,i+t+n,j+t+n],1),np.stack([i+t,j+t+n,j+t],1)])
    f.append(np.stack([i*0+3*n+1,j+2*n+1,i+2*n+1],1))
    return np.concatenate(f)

def rings(p,s):
    arc=np.concatenate([np.zeros((len(p),1)),np.cumsum(norm(np.diff(p,axis=1))[...,0],axis=1)],axis=1)
    circumference=arc[:,-1]
    lateral=arc/np.maximum(1e-7,circumference[:,None])
    # Proper cylindrical chart at the very ends, too.
    lateral[circumference<1e-3]=np.linspace(0,1,arc.shape[1])
    lateral=gaussian_filter1d(lateral,.71,axis=0)
    axial=np.median(norm(np.diff(p,axis=0))[...,0],axis=1)
    axial=np.r_[0,gaussian_filter1d(np.maximum(.001,axial),1.05).cumsum()]
    d=np.r_[0,np.cumsum(np.diff(axial)*2/(s[:-1]+s[1:]))]
    # Inverse charts make a nearly constant width even across the jaw corners.
    samples=np.linspace(0,1,321)
    arcmap=np.array([np.interp(samples,ss,np.arange(len(ss))) for ss in lateral])
    return d,circumference,arcmap

def seed_rows(ax,circ,spacing,kind,rng):
    rows=[];prev=0
    step={'skin':.86,'arm':.872,'toe':.906,'lid':.868}[kind]
    num=np.interp(np.arange(.46,ax[-1],step),ax,circ/spacing)
    for k,ct in enumerate(num):
        # Hold the number of scales on adjacent rings to form light diagonal files.
        v=max(5,round(ct));count=prev if prev and abs(prev-ct)<1.08 else v
        prev=count
        a=.46+step*k
        phi=(np.arange(count)+.5*(k%2))/count
        jitter=.153 if kind=='skin' else .092
        w=2*pi*phi
        row=a+.155*np.sin(3*w+.142*k)+.067*np.sin(7*w-.288*k)+rng.uniform(-jitter,jitter,count)
        col=phi+(.29*np.sin(3*w+.131*k)+.107*np.sin(w*7-.065*k)+rng.uniform(-jitter,jitter,count))/count
        rows.append(np.stack([row,col%1],-1))
    return np.concatenate(rows)

def outlines(cells,ax,den,rng,n):
    # Clip rays to geodesic bisectors. Use the local metric and close across the belly seam.
    a,v=cells.T
    rad=np.interp(a,ax,den)/(2*pi)
    cloud=np.stack([a,rad*np.cos(v*2*pi),rad*np.sin(v*2*pi)],1)
    nn=cKDTree(cloud).query(cloud,k=min(17,len(cloud)),workers=4)[1][:,1:]
    dx=a[nn]-a[:,None];dy=((v[nn]-v[:,None]+.5)%1.-.5)*pi*(rad[:,None]+rad[nn])
    theta=np.arange(n)*2*pi/n+rng.uniform(-.066,.066,(len(cells),1))
    X=np.cos(theta);Y=np.sin(theta)
    d2=np.maximum(1.e-5,dx*dx+dy*dy)
    proj=(dx[:,:,None]*X[:,None,:]+dy[:,:,None]*Y[:,None,:])/d2[:,:,None]
    length=np.clip(.5/np.maximum(.1,proj.max(1)),.297,.713)
    return X,Y,length

def skin_weights(ids,wt,indices,weights,nbones):
    ids=ids.reshape(-1,4);wt=wt.reshape(-1,4)
    valid=np.unique(ids[wt>1e-8])
    if len(valid)==1:
        a=np.zeros((len(indices),4),dtype='uint8');w=np.zeros(a.shape,'f')
        a[:,0]=valid[0];w[:,0]=1
        return a,w
    q=np.zeros((len(indices),nbones),dtype='f')
    for j in range(4):
        idx=indices[:,j];c=weights[:,j]
        for k in range(4):
            q[np.arange(len(idx)),ids[idx,k]]+=wt[idx,k]*c
    if nbones<4:q=np.pad(q,((0,0),(0,4-nbones)))
    i=np.argpartition(q,-4,axis=1)[:,-4:]
    i[i>=nbones]=0
    w=np.take_along_axis(q,i,axis=1)
    return i.astype('uint8'),(w/w.sum(1)[:,None]).astype('f')

def field(m,label,p,normal,uv,bindings,flip,s=None):
    if label=='Integument':kind='skin'
    elif label.startswith('Orbit.'):kind='lid'
    elif label.endswith(' digits'):kind='toe'
    elif label in ['Fore.L','Fore.R','Hind.R','Hind.L']:kind='arm'
    else:return
    if not hasattr(m,'count'):
        m.count=defaultdict(int);m.platecolor=defaultdict(list);m.prng=np.random.default_rng(15351)
    rng=m.prng
    h,w=p.shape[:2];sgn=(-1 if flip else 1)
    if kind=='skin':
        spacing=np.interp(s,[70,84,122,169,209,240,280,360,450,550,680,780,935,1130,1260,1299],
                                [3.4,4.4,5.7,5.6,5.0,4.6,5.35,6.0,6.25,6.7,7.87,8.,7.46,5.5,3.92,2.86])
        name='Mantle'
    else:
        f=np.linspace(0,1,h)
        if kind=='arm':spacing=np.interp(f,[0,.17,.53,.82,1],[4.26,5.38,4.95,4.29,3.7])
        elif kind=='toe':spacing=np.interp(f,[0,.37,.84,1],[3.51,3.08,2.74,2.41])
        else:spacing=2.94+1.45*f
        name=label
    alternate=m.cfg['form']!='lizard'
    if kind=='skin' and 'scale_profile' in m.cfg:
        spacing=np.interp(s,*np.array(m.cfg['scale_profile']).T)
    spacing*=m.cfg['scale_spacing']*m.cfg.get('region_spacing',{}).get(kind,1)
    if spacing.min() <= 0:raise ValueError('Spacing must be positive')
    ax,circ,arcmap=rings(p,spacing)
    if ax[-1]<1.:return
    if np.sum(np.diff(ax)*circ[1:]/spacing[1:]) > 85000:raise ValueError('Very high scale count. Increase scale_spacing or subdivide the chart.')
    cells=seed_rows(ax,circ,spacing,kind,rng)
    n=12
    X,Y,rad=outlines(cells,ax,circ/spacing,rng,n)
    a,v=cells.T
    row=np.interp(a,ax,np.arange(h))
    ri=np.clip(np.rint(row).astype(int),0,h-1)
    fi=row/(h-1)
    ok=(a>.19)&(a<ax[-1]-.18)
    ok &= circ[ri]>spacing[ri]*3.75
    if kind=='lid':ok&=(fi>.083)&(fi<.77)
    if kind=='arm':ok&=(fi>.031)&(fi<.977)
    if kind=='toe':ok&=(fi>.03)&(fi<.954)
    if kind=='skin':
        if alternate:ok&=(s[ri]>s[0]+1.)&(s[ri]<s[-1]-1.)
        else:ok&=(s[ri]>73.)&(s[ri]<1293)
    tri=topology(n)
    if flip:tri=tri[:,::-1]
    size=3*n+2
    ids,wt=bindings
    ids=np.broadcast_to(ids,(h,w,4))
    wt=np.broadcast_to(wt,(h,w,4))
    # The surface at each new vertex and its skin weights are interpolated together.
    def lookup(r,c):
        y=np.minimum(r,h-1.0001).clip(0)
        iy=y.astype(int);fy=y-iy
        cx=(c%1)*320;ix=np.minimum(cx.astype(int),319);fx=cx-ix
        x=(arcmap[iy,ix]*(1-fx)+arcmap[iy,ix+1]*fx)*(1-fy)+(arcmap[iy+1,ix]*(1-fx)+arcmap[iy+1,ix+1]*fx)*fy
        j=np.minimum(x.astype(int),w-2)
        return iy,fy,j,x-j
    subset=np.flatnonzero(ok)
    for start in range(0,len(subset),950):
        group=subset[start:start+950]
        lat=row[group];u=a[group];vv=v[group]
        y1,dy,x1,dx=lookup(lat,vv)
        angle=(x1+dx)/(w-1)*2*pi-pi
        absang=abs(angle)
        step=np.interp(u,ax,spacing)
        width=np.interp(u,ax,circ)
        XX=X[group];YY=Y[group];radius=rad[group]
        var=rng.normal(0,1,len(group)).clip(-1.9,1.9)
        if kind=='skin':
            t=np.interp(u,ax,s)
            # Crown, cheek and throat are flatter. The dorsal rows have a trailing keel.
            dorsal=1-smooth(.92,2.46,absang)
            body=smooth(172,285,t)
            keel=(.07+1.04*body)*dorsal+.08*body
            keel+=.14*bell((t-206)/50)
            keel*=1+.16*np.cos(t*.29+5*angle)
            shingle=(.14+.86*body)*(.7+.3*dorsal)
            strength=(.178+.026*body-.050*smooth(2.08,2.93,absang))
            strength+=.029*bell((t-180)/82)
            strength*=1-.54*smooth(1240,1299,t)
            strength*=.82+.18*smooth(74,109,t)
            strength*=1-.18*bell((t-156)/30)
            if m.cfg.get('scaly_ear',False):
                near=p[y1,x1];ea=m.cfg['ear']
                dist=np.hypot(t-ea[0],near[:,2]-ea[2])
                strength*=.53+.47*smooth(8.,12.,dist)
                strength*=1.+.45*bell((dist-10.)/2.)
            if alternate:
                body=smooth(m.cfg['skull_end']-10,m.cfg['skull_end']+10,t)
                keel=body*dorsal*m.cfg.get('keel',.6)
                shingle=(.2+.8*body)*m.cfg.get('overlap',.7)
                strength=.12+.038*dorsal
            else:
                keel*=m.cfg.get('keel',1.)
                shingle*=m.cfg.get('overlap',1.)
            labial=(t<220)
            root='Scales • head, trunk and tail'
        else:
            shingle=np.full(len(group),dict(lid=.08,toe=.46,arm=.66)[kind])
            keel=shingle*.61
            strength=np.full(len(group),dict(lid=.134,toe=.124,arm=.157)[kind])
            root='Scales • '+label
        gain=strength*step*(1.+.155*var)*m.cfg['plate_relief']*m.cfg.get('region_height',{}).get(kind,1)
        lobe=np.maximum(XX,0)**3
        # Softly projected free edge, broad base, shallow overlap at the sides.
        vx=radius*XX*(1.044+.283*lobe*shingle[:,None])+.054*shingle[:,None]
        vy=radius*YY*(1.035-.021*XX*shingle[:,None])
        bias=rng.uniform(-.103,.103,len(group))
        vy+=vx*bias[:,None]
        q=np.maximum(0.,1-abs(YY)*1.86)
        e=shingle[:,None];k=keel[:,None]
        # Crown, two flanks, marginal bevel and the underside are separate sections.
        zero=np.zeros((len(group),1))
        x=np.concatenate([zero-.022,vx*.61,vx,vx*.965,zero],1)
        y=np.concatenate([zero,vy*.58,vy,vy*.965,zero],1)
        raised=1.+keel*.391
        inner=.729+.123*e*XX+.642*k*q*(.74+.37*XX)
        rim=.307+.208*e*XX+.327*k*q*lobe
        z=np.concatenate([raised[:,None],inner,rim,np.zeros_like(vx)-.145,zero-.39],1)
        dr=np.clip(np.interp(u[:,None]+x,ax,np.arange(h)),0,h-1.0001)
        vq=vv[:,None]+y*(step/width)[:,None]
        ir,fr,jc,fc=lookup(dr,vq)
        if kind=='skin' and not alternate:
            # A scale may touch one lip, but must never bridge the opening jaw.
            limit=labial[:,None]
            lip=np.sign(angle)[:,None]
            top=(absang[:,None]<pi/2)
            inside=(jc+fc)/(w-1)*2*pi-pi
            sign=np.where(top,-1.,1.)
            gap=(abs(inside)-pi/2)*sign
            # Preserve the mouth seam at every vertex, including the underside of a scale.
            mapped=.021+np.logaddexp(0.,(gap-.021)*119.)/119.
            theta=np.where(limit & (abs(inside-lip*pi/2)<.7),(pi/2+mapped*sign)*lip,inside)
            j=(theta+pi)/(2*pi)*(w-1);jc=np.minimum(j.astype(int),w-2);fc=j-jc
        j0=(ir*w+jc).ravel()
        ip=np.stack([j0,j0+1,j0+w,j0+w+1],1)
        bary=np.stack([(1-fr)*(1-fc),(1-fr)*fc,fr*(1-fc),fr*fc],-1).reshape(-1,4)
        def get(a):
            return np.sum(a.reshape(-1,a.shape[-1])[ip]*bary[...,None],axis=1).reshape(len(group),size,-1)
        base=get(p);ns=unit(get(normal))
        gain*=smooth(.22,1.4,base[:,0,2])
        # In a low ventral row a coarse scale can reach the floor even if its
        # centre is clear. Reduce relief as one island, never flatten its bottom.
        if kind=='skin':
            down=np.maximum(0.,-ns[:,:,2]*z)
            available=np.maximum(0.,base[:,:,2]-.005)
            max_gain=np.min(np.where(down>1.e-10,available/np.maximum(down,1.e-10),np.inf),axis=1)
            gain=np.minimum(gain,max_gain)
        offset=z*gain[:,None]
        points=base+ns*offset[...,None]
        if kind in ('arm','toe'):points[:,:,2]=np.maximum(points[:,:,2],.305+points[:,:,2]*.014)
        # Keep the UV chart on the same side of the midline along the belly.
        st=get(uv)
        t0=st[:,0:1,:]
        if kind=='skin':
            fade=smooth(.025,.095,np.minimum(vv,1.-vv))
        else:fade=smooth(.046,.14,np.minimum(vv,1.-vv))
        st=t0+(st-t0)*(.74*fade[:,None,None])
        st[:,:,1]=np.where(abs(st[:,:,1]-t0[:,:,1])>.19*(uv[:,:,1].max()-uv[:,:,1].min()),t0[:,:,1],st[:,:,1])
        triad=points[:,tri]
        area=np.cross(triad[:,:,1]-triad[:,:,0],triad[:,:,2]-triad[:,:,0])
        fn=unit(area)
        no=np.zeros_like(points)
        for m0 in range(3):
            for fi0,vi in enumerate(tri[:,m0]):no[:,vi]+=fn[:,fi0]
        no=unit(no)
        no[:,0]=unit(.57*ns[:,0]+.43*no[:,0])
        no[:,1:n+1]=unit(.91*no[:,1:n+1]+.09*ns[:,1:n+1])
        no[:,n+1:2*n+1]=unit(.946*no[:,n+1:2*n+1]+.054*ns[:,n+1:2*n+1])
        no[:,-1]=-ns[:,-1]
        no=np.where(norm(no)>.2,no,ns)
        # Reject plates in collapsed chart zones, or hidden below the sole.
        # Assembly.join removes zero-area pole faces on open charts. Omit any
        # collapsed island as a whole here so a closed scale cannot lose one face.
        good=(gain>.03)&(norm(area).min(axis=(1,2))>1.e-9)
        if kind=='skin' and alternate:
            from forms import scale_mask
            good&=scale_mask(m.cfg,base[:,0],t,absang,step)
        if kind=='skin' and not alternate:
            center=base[:,0]
            eye=m.cfg['eye']
            good&=~((np.hypot(center[:,0]-eye[0],center[:,2]-eye[2])<m.cfg['eye_radius']*1.34)&(abs(center[:,1])>eye[1]-14))
            good&=~((absang<.105)&(t>204)&(t<507)&(m.cfg['crest']>0)&(abs(center[:,1])<1.5))
            good&=~((abs(absang-pi/2)<.019)&labial)
            ear=m.cfg['ear']
            if m.cfg.get('ear_visible',True) and not m.cfg.get('scaly_ear',False):
                good&=~((np.hypot(center[:,0]-ear[0],center[:,2]-ear[2]-1.45)<10.45)&(abs(center[:,1])>ear[1]-11))
            good&=~((abs(center[:,0]-92)<3.8)&(abs(absang-.9)<.142))
        if not np.any(good):continue
        colcenter=(.917+.105*rng.normal(0,1,len(group))).clip(.62,1.)
        occl=np.concatenate([zero+1.,.99+XX*.018*e,.71+XX*.107*e,zero+np.full_like(YY,.26),zero+.45],1)
        tint=np.uint8(np.clip((colcenter[:,None]*occl)[good].ravel()*255,0,255))
        k=int(good.sum())
        ix,wx=skin_weights(ids,wt,ip,bary,len(m.bones))
        clean=lambda x:x.reshape(len(group),size,-1)[good].reshape(k*size,-1)
        faces=(tri[None,:,:]+np.arange(k)[:,None,None]*size).reshape(-1,3)
        m.meshes.setdefault((root,0),[]).append((clean(points),clean(no),clean(st),faces,clean(ix),clean(wx)))
        m.platecolor[root].append(tint)
        m.count[root]+=k
