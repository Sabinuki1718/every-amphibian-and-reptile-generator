from geometry import *
from scales import *
def limbs(m,b,atlas):
    cfg=m.cfg;pal=colors(cfg);legs=[]
    stripes=cfg.get('limb_markings',1.)
    toes=[ [(-29,-39),(-64,-20),(-76,19),(-52,54),(11,50)], [(-32,-29),(-62,-4),(-70,51),(-57,95),(40,39)] ]
    nail=atlas.swatch(5,lambda u,t:np.array([171,139,86])*(1-u[...,None])+pal['claw']*u[...,None]+arraycoord(9,8,6)*np.sin(t*23)[...,None])
    fm=[(8,3088,1180,530),(1235,3088,1180,530),(2465,3088,1180,530),(3694,3088,1180,530),(4920,3088,1180,530)]
    for digit,rect in enumerate(fm[:4]):
        def paint(u,t):
            c=pal['limb']*.85+arraycoord(5,5,5)*np.sin(33*u+digit+.2*np.cos(t))[...,None]
            c=mix(c,pal['stripe'],smooth(.55,.97,np.cos(u*32+digit+np.cos(t)))*.55)
            c=mix(c,pal['belly']*.84,smooth(1.55,2.25,abs(t)))
            return mix(c,pal['claw']*1.34,.8*smooth(.27,1,u))
        atlas.chart(rect,lambda u:u*(19+digit*1.5),lambda u:3.-1.12*u,paint,.72)
    for hind,part in enumerate(['front','hind']):
        R=np.array(cfg['limbs'][part],dtype='d')
        for sgn in [-1,1]:
            side=np.array([1,sgn,1])
            A,B,C,D=R*side
            name=('Hind' if hind else 'Fore')+('.L' if sgn>0 else '.R')
            roots=[m.joint(name+suffix,pt) for suffix,pt in zip(['.upper','.lower','.foot'],[A,B,C])]
            legs.append((sgn,hind,roots,A,B,C,D))
            def lerp(a,b,t):return a*(1-t)+b*t
            r=(1. if hind else .84)*cfg.get('leg_build',[1,1])[hind]
            # Plump upper limb, inside elbow valley, extensor bulge and carpal pad.
            pts=[(A-.22*(B-A),.1,.1),(A,20*r,22*r),(lerp(A,B,.26),24*r,25*r),(lerp(A,B,.57),23*r,24*r),
                 (lerp(A,B,.85),17.8*r,17.5*r),(lerp(B,.5*(A+C),.142),17.2*r,16.5*r),
                 (lerp(B,C,.18),16.4*r,16.6*r),(lerp(B,C,.4),18.6*r,18.7*r),(lerp(B,C,.72),14.7*r,14.6*r),
                 (C,11.2,11),(lerp(C,D,.64),13.7,9.3),(D,15,9.6),(D+[ -9,sgn*3.,0],11.9,6.5),(D+[-16,sgn*3,0],0,0)]
            path=[[*x,r,w] for x,r,w in pts]
            p,u,d=axis_sweep(path,167,58)
            p[...,2]=np.maximum(p[...,2],.32)
            frac=u/d[-1];iA,iB,iC=roots
            q=smooth(d[1]-5,d[2]+4,u);w=smooth(d[4]-2,d[6]+4,u);j=smooth(d[8],d[10],u)
            shoulder=b.attachment[hind] if hasattr(b,'attachment') else (b.axis[7] if hind else b.axis[1])
            weights=make_weights((shoulder,(1-q)[:,None]),(iA,(q-w)[:,None]),(iB,(w-j)[:,None]),(iC,j[:,None]))
            ix=2*hind+int(sgn>0)
            rect=(14+1530*ix,2236,1501,810)
            def paint(u,t):
                a=bell((u-.09)/.25)
                bands=np.sin(u*(32 if hind else 33)+.64*np.cos(t)+.48*np.cos(11*u)+.38*np.sin(5*t+2*ix))
                col=mix(pal['limb'],pal['stripe'],smooth(-.15,.76,bands)*(.81*stripes))
                col=mix(col,pal['base']*1.2,.19+.12*np.sin(4*t+u))
                col=mix(col,pal['spot'],.93*stripes*(.4+.6*a)*smooth(.69,.96,np.sin(68*u+.21*np.sin(5*t))*np.cos(5*t)))
                col=mix(col,pal['belly'],smooth(1.53,2.57,abs(t))*(1-.68*smooth(.69,.91,u)))
                if 'side' in atlas.ref and cfg['form']=='lizard':
                    q=u*d[-1]
                    a=np.interp(q,d,[k[0] for k in path]);h=np.interp(q,d,[k[2] for k in path])
                    proj=cfg.get('projection',{})
                    xs,ys=a+6*np.sin(t),540-h+4*np.cos(t)
                    if 'lateral_x' in proj:xs=interp(xs,proj['lateral_x'])
                    if 'lateral_y' in proj:ys=interp(ys,proj['lateral_y'])
                    src=atlas.ref['side'](xs,ys)
                    col=mix(col,src, .26*smooth(.15,.48,u)*smooth(2.3,1.1,abs(t)))
                return col*cfg.get('tint',[1,1,1])
            atlas.chart(rect,lambda t:t*d[-1]/(5.94*cfg['scale_spacing']),lambda t:np.interp(t*d[-1],d,[max(1.4,v[1]/5.13) for v in pts]),paint,.85)
            v=np.linspace(0,1,p.shape[1])[None,:]
            m.add(name,0,p,weights,atlas.uv(rect,frac[:,None],v))
            for j,(x,y) in enumerate(cfg.get('toes',toes)[hind]):
                delta=np.array([x,y*sgn,0.])
                base=D+.103*delta
                vec=unit(delta);perp=np.cross([0,0,1],vec)*sgn
                lt=float(norm(delta)[0]);end=D+delta
                curl=(j-2)*1.35*perp
                path=[]
                for t,r,h in [(0,6.45,9),(.09,6.9,8.4),(.27,5.3,6.4),(.4,5.28,6.5),(.54,4.11,5.0),(.66,4.78,5.63),(.76,3.77,5.4),(.875,4.08,8.1),(.97,3.6,10.4),(1.,3.12,10.7),(1.046,.15,10.13)]:
                    pos=lerp(base,end,t)+curl*np.sin(t*5)
                    pad=cfg.get('toe_pad',0.)*bell((t-.8)/.16)
                    path.append([pos[0],pos[1],h-pad*.9,r*(1.09+1.15*pad),r*(1.-.15*pad)])
                toe,dist,_=axis_sweep(path,40,18)
                toe[...,2]=np.maximum(toe[...,2]-.58,.12)
                a,v=grid(*toe.shape[:2]);uv=atlas.uv(fm[j%4],a,v)
                m.add(name+' digits',0,toe,single(iC),uv)
                claw=cfg.get('claw_length',1.)
                if claw<=0 or j>=cfg.get('claws',[99,99])[hind]:continue
                tip=np.array(path[-2][:3]);tip[2]-=.54
                toward=unit(vec+perp*.18*(2-j))
                nailpts=[]
                for t,z,r in [(-2,-.2,3.04),(1.8,.49,2.92),(5.2,.12,2.28),(8.52,-1.32,1.79),(10.85,-4.1,1.24),(11.85,-7.1,.79),(11.63,-10.05,0)]:
                    loc=tip+t*claw*toward+np.array([0.,0.,z])
                    nailpts.append([*loc,r*.63,.89*r])
                nailp,_,_=axis_sweep(nailpts,22,14)
                nailp[...,2]=np.maximum(nailp[...,2],.07)
                a,t=grid(*nailp.shape[:2])
                m.add('Unguals',0,nailp,single(iC),atlas.uv(nail,a,t))
    return legs
