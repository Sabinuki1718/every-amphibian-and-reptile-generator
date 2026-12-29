"""Simplify, parameterize, and displace the generated anatomy."""
import xatlas, fast_simplification as fs
from scipy.ndimage import map_coordinates, maximum_filter
from sculpt import log
import scipy.sparse as sp
from scipy.spatial import cKDTree
from anatomy import *
def normals(p,f):
    a,b,c=p[f].transpose(1,0,2)
    n=np.cross(b-a,c-a)
    v=np.zeros_like(p)
    for q in range(3):np.add.at(v,f[:,q],n)
    return v/np.maximum(1.e-12,np.linalg.norm(v,axis=1)[:,None])
def adj(p,f):
    a=sp.csr_matrix((np.ones(f.size,np.float32),(f.ravel(),np.roll(f,-1,axis=1).ravel())),shape=(len(p),len(p)))
    if (a!=a.T).nnz:log('Unmatched edges:',(a!=a.T).nnz)
    return sp.diags(1/np.maximum(np.asarray(a.sum(axis=1)).ravel(),1.))@a
def smoothvec(arr,A,alpha=.55,n=1):
    for _ in range(n):arr=arr+alpha*(A@arr-arr)
    return arr
def clean(p,f,d):
    A=adj(p,f)
    n,s=sp.csgraph.connected_components(A,directed=False)
    m=np.bincount(s)
    log('pieces',n,np.sort(m)[-10:],'genus', (2-len(p)+len(f)/2)/2)
    if n>1:
        k=s==m.argmax()
        f=(np.cumsum(k)-1)[f[k[f[:,0]]]]
        p,f,d=p[k],f.astype('i'),d[k]
        A=adj(p,f)
    return p,f,d,A
def unwrap(raw, budget, size):
    p,f,d,A=clean(*raw)
    # Smooth at constant volume over feature areas
    p=smoothvec(p,A,.49,3)
    for _ in range(3):
        p=smoothvec(smoothvec(p,A,.53),A,-.445)
    p0=p.copy()
    if len(f)>budget:
        p,f=fs.simplify(p,f,target_count=budget,agg=6)
        f=f.astype('i')
        d=d[cKDTree(p0).query(p,workers=1)[1]]
        p,f,d,A=clean(p.astype('f'),f,d)
        p=smoothvec(smoothvec(p,A,.43),A,-.21)
    log('UV input',len(f))
    atlas=xatlas.Atlas()
    atlas.add_mesh(p,f.astype('u4'))
    c=xatlas.ChartOptions();c.max_iterations=1;c.max_cost=2.15;c.normal_deviation_weight=2.25;c.fix_winding=True
    pack=xatlas.PackOptions()
    pack.padding=max(3,size//440);pack.resolution=max(1024,size);pack.bilinear=True
    atlas.generate(c,pack)
    vm,fi,uv=atlas[0]
    log(atlas.width,atlas.height,atlas.chart_count,'uv use',atlas.utilization)
    uv=uv[fi]
    f2=vm[fi].astype('i')
    log('UV check',np.max(abs(f-f2)))
    return p,f2,uv,d

rng=np.random.default_rng(629)
grids=[rng.standard_normal((74,74,74),dtype='f') for _ in range(4)]
def noise(pos,r,seed=0,order=1):
    return map_coordinates(grids[seed%4],pos.T/r+(seed//4)*21.76,order=order,mode='grid-wrap',prefilter=False)*(1.845 if order==1 else 2.873)
def micro(pos,r,seed=0):return noise(pos,r,seed)
def shade(p,n,A):
    # directional visibility with a small bias for pore-scale relief
    count=48
    occ=np.zeros(len(p),'f');wt=occ.copy()
    for j in range(count):
        z=(j+.5)/count*2-1; r=sqrt(1-z*z)
        m=frame([cos(j*2.39996)*r,sin(j*2.39996)*r,z])
        u,v,h=np.einsum('xy,ny->xn',m,p-C0, dtype='f',casting='unsafe')/2.2
        u=(u+290).astype('i');v=(v+290).astype('i')
        b=np.full((580,580),-1000,'f')
        np.maximum.at(b,(u,v),h)
        b=maximum_filter(b,3)
        dot=np.maximum(np.einsum('ij,j->i',n,m[2]),0)
        occ+=dot*smooth(1.45,5.7,(b[u,v]-h)*dot)
        wt+=dot
    return smoothvec(occ/(wt+1.e-7),A,.42,3)
C0=np.array([0,515,160],'f')
def geometry(size):
    from sculpt import sculpt
    rng=np.random.default_rng(731)
    draft=size<=1024
    p,f,uv,d=unwrap(sculpt(2.85 if draft else 2.05), 68000 if draft else 168000, size)
    A=adj(p,f)
    # Even out the sampling on broad areas without altering chart boundaries
    for threshold in ([10.] if draft else [7.5]):
        dirs=np.stack([f,np.roll(f,-1,axis=1)],2);ff=dirs.reshape(-1,2)
        edge=np.sort(ff,axis=1)
        ll=np.linalg.norm(p[edge[:,0]]-p[edge[:,1]],axis=1)
        choose=(ll.reshape(-1,3)>threshold)
        if not np.any(choose): break
        keys=edge[:,0].astype('int64')*len(p)+edge[:,1]
        key,inv=np.unique(keys[choose.ravel()],return_inverse=True)
        ab=np.stack([key//len(p),key%len(p)],1)
        tags=np.zeros_like(f)
        tags[choose]=inv.ravel()+len(p)
        p=np.vstack([p,p[ab].mean(axis=1)])
        d=np.r_[d,d[ab[:,0]]]
        sq=choose.sum(axis=1)
        tri=[f[sq==0]];maps=[uv[sq==0]]
        for count,config in [(1,[(0,3,2),(3,1,2)]),(2,[(0,3,2),(3,4,2),(3,1,4)]),(3,[(0,3,5),(1,4,3),(2,5,4),(3,4,5)])]:
            sel=sq==count
            if count==1:offs=choose[sel].argmax(axis=1)
            elif count==2:offs=choose[sel].argmin(axis=1)+1
            else:offs=np.zeros(sel.sum(),int)
            order=(np.arange(3)+offs[:,None])%3
            span=np.arange(len(order))[:,None]
            vv=np.column_stack((f[sel][span,order],tags[sel][span,order]))
            uv0=uv[sel][span,order]
            mm=np.concatenate([uv0,(uv0+np.roll(uv0,-1,1))*.5],axis=1)
            for pol in config:
                tri.append(vv[:,pol]);maps.append(mm[:,pol])
        f=np.concatenate(tri);uv=np.concatenate(maps)
    log('refined',len(f))
    A=adj(p,f)
    # relax newly created points mostly along the normal
    for _ in range(2):
        n=normals(p,f);vec=A@p-p
        p+=.42*((vec*n).sum(1)[:,None]*n)
    n=normals(p,f)
    # soft anatomical masks
    W=smoothvec(np.eye(7,dtype='f')[d],A,.75,20)
    x,y,z=np.abs(p[:,0]),p[:,1],p[:,2];sx=p[:,0]
    head_zone=gauss((y-252)/93)*smooth(185,254,z)
    lim=1-smooth(205,158,y)*.94
    u,v,q=local(EYE,EB,x,y,z)
    iris=smooth(63,37,np.hypot(u,v))*smooth(-24,7,q)
    tight=1-smooth(56,39,np.hypot(u,v))*smooth(-26,6,q)
    tight*=1-.83*gauss((y-170)/16)*gauss((x-39)/14)
    u,v,q=local(EAR,TB,x,y,z)
    drum=smooth(30,21,np.hypot(u,v))*smooth(-20,-4,q)
    dorsal=smooth(320,397,y)*smooth(822,710,y)*smooth(122,246,z)*W[:,0]
    skin=smooth(187,282,z)*smooth(147,215,y)*W[:,0]
    limbs=W[:,2]+W[:,3]+W[:,4]
    # fluid contour and glandular tubercles
    rough=(.46+.54*limbs+.75*skin+1.25*dorsal)*(1-.8*drum)*(1-.72*head_zone)*(1-.88*iris)
    D=rough*(.86*noise(p,30,0,3)+.42*noise(p,13,5,3)+.20*noise(p,6,3,3)+.08*noise(p,3.4,7,3))
    # crest and pelvic bones
    D+=dorsal*((4.8*gauss((x-50-.086*(y-648))/20)-2.5*gauss((x-23)/11))*gauss((y-621)/70)+3*gauss((x-89)/16)*gauss((y-460)/80))
    D+=dorsal*gauss((x-30)/10)*gauss((y-721)/33)*4
    # skin crease lines at folds
    D-=W[:,0]*smooth(187,116,z)*(1.55*gauss((y-396+.0015*x*x+noise(p,17,10))/4.6)+1.72*gauss((y-375+.0015*x*x)/5.8))
    D-=W[:,1]*smooth(123,153,x)*2.5*gauss((z-107-.31*(213-x)+.2*(y-455))/5)*gauss((y-458)/20)
    D-=W[:,1]*2.4*gauss((y-354-.40*(x-245)-.25*(z-20))/3.6)*smooth(20,37,z)
    D+=W[:,3]*1.95*gauss((x+.9*(y-749)-223)/10)*smooth(94,132,z)
    D+=W[:,2]*1.8*gauss((x+1.13*(y-628)-202)/13)*smooth(79,130,z)
    # fingertips have pads and shallow subarticular details
    pads=np.zeros(len(p),'f')
    for j,l in enumerate(fingers+toes):
        a,b,c=l[-1]
        rad=13.3 if j<4 else 11.25
        dist=np.hypot(x-a,y-b)
        pads=np.maximum(pads,smooth(1.27,.61,dist/rad)*smooth(22,14,z))
        D+=((1.2*gauss((dist-rad*.63)/1.47)-1.7*gauss(dist/(rad*.49)))*smooth(5,1,z))
    tub=np.zeros((len(p),2),'f')
    tree=cKDTree(p)
    def spot(i,r,h,k):
        ix=np.array(tree.query_ball_point(p[i],r*1.8))
        dd=np.linalg.norm(p[ix]-p[i],axis=1)/r
        w=np.exp(-dd*dd*1.67)
        t=h*(w-.083*gauss((dd-1.04)/.2))
        D[ix]+=t
        tub[ix,0]=np.maximum(tub[ix,0],w)
        tub[ix,1]+=k*w
    ids=np.flatnonzero((d==0)&(z>158)&(n[:,2]>.28))
    selector=cKDTree(p[ids,:2])
    for s in [-1,1]:
        for a,b,r in [(63,311,7),(20,351,4),(67,343,6),(72,384,9),(44,393,7),(96,394,8),(41,417,5),(102,426,6),(21,451,10),(88,463,9),(110,491,8),(71,478,6),(46,507,7),(27,548,6),(103,537,5),(36,570,8),(91,594,8),(104,617,7),(62,633,11),(40,685,7),(62,675,5),(20,729,6),(36,740,7)]:
            a0,b0=np.array([s*a,b])+rng.normal(size=2)*3.1
            i=ids[selector.query([a0,b0])[1]]
            spot(i,r*1.17,r*rng.uniform(.50,.88),rng.choice([-1,-.7,-.55,-.3,.7]))
    for mask,count,r0,r1 in [
       ((d==0)&(z>143)&(y>319),345,2.8,7.6),
       ((d==0)&(z>175)&(y<319)&(iris<.2),90,2.4,4.7),
       ((d==0)&(y>410)&(z<135),210,3.,6.),
       ((d>=1)&(d<=4)&(z>29),560,2.6,6.5)]:
        for i in rng.choice(np.flatnonzero(mask),min(count,np.count_nonzero(mask)),replace=False):
            r=rng.uniform(r0,r1)
            spot(i,r*1.08,r*rng.uniform(.27,.65)*rough[i]**.55,rng.choice([-1,-.28,-.06,.2,.7]))
    D=D*tight*(1-.85*drum)*(1-.82*gauss((x-130)/25)*gauss((y-379)/54))*(1-.5*smooth(0.12,.36,1-W.max(1)))
    D=smoothvec(D,A,.26,1)
    D=9.8*np.tanh(D/9.8)
    p0=p.copy()
    p+=n*D[:,None]
    # organic variation in posture, keep eye sockets and cranial plane stable
    p[:,0]+=np.where(sx>0,-17.,-14.)*np.sign(sx)*smooth(130,52,z)*(W[:,1]+W[:,6])
    p[:,1]+=smooth(217,29,z)*(W[:,5]+W[:,6]+W[:,1]+W[:,4])*np.sin(.027*sx+.008*y)*6
    p[:,1]+=np.tanh(sx/87)*smooth(608,831,y)*4.2
    p[:,0]+=smooth(352,650,y)*3.4*np.sin(.018*y)
    p[:,2]+=np.sin(.014*sx)*smooth(326,478,y)*smooth(20,150,z)*2
    p=smoothvec(smoothvec(p,A,.43),A,-.24)
    p[:,2]-=16*gauss((y-748)/89)*smooth(138,52,x)*smooth(105,22,z)
    p[:,2]=np.maximum(0.,p[:,2]-.2)
    # gentle arc on the lip at the anterior midline
    p[:,2]+=5.2*gauss((y-139)/30)*gauss((z-246)/39)
    p[:,1]+=3.6*gauss((z-lip(y,x)-5.2)/2.75)*gauss(x/23)*gauss((y-140)/17)
    # relax the minute socket and contact creases under the skin
    vec=p0*0
    for _ in range(2):
        vec=A@p-p
        p+=.21*vec*smooth(.8,3.35,np.linalg.norm(vec,axis=1))[:,None]
    n=normals(p,f)
    log('displacements',D.min(),D.max())
    ao=shade(p,n,A)
    return p,n,f,uv,np.column_stack((W,ao,tub,pads))
