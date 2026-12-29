"""Project only the registered skin regions. UV data, normal and moisture maps never use photographed highlights as relief."""
from meshmath import *
from PIL import Image,ImageOps
from eye_projection import eye_weights
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import map_coordinates,distance_transform_edt,maximum_filter,binary_erosion
def mix(a,b,f):return a+(b-a)*f[:,None]
def color(c):return np.asarray(c,'f')
class Source:
    def __init__(self,ref,parent):
        self.id=ref['view']
        self.dims,self.direction={
          'top':([0,1],[0,0,1]),'belly':([0,1],[0,0,-1]),
          'side+':([1,2],[1,0,0]),'side-':([1,2],[-1,0,0]),
          'front':([0,2],[0,-1,0]),'rear':([0,2],[0,1,0])}[self.id]
        with Image.open(parent/ref['image']) as im:
            self.rgba=np.asarray(ImageOps.exif_transpose(im).convert('RGBA'))
        if ref.get('mask') or 'exclude_eyes' in ref:
            self.rgba=self.rgba.copy()
            alpha=self.rgba[:,:,3]
            if ref.get('mask'):
                with Image.open(parent/ref['mask']) as im:
                    mask=np.asarray(ImageOps.exif_transpose(im).convert('L'))
                    if mask.shape!=alpha.shape:raise ValueError('Mask must match the oriented photo')
                    np.minimum(alpha,mask,out=alpha)
            if 'exclude_eyes' in ref:
                weights=eye_weights(alpha.shape,ref['exclude_eyes'])
                np.minimum(alpha,weights,out=alpha)
        anchors=color(ref['anchors'])
        if anchors.ndim!=2 or anchors.shape[1]!=4 or len(anchors)<3:raise ValueError('anchors are [model_u,model_v,image_x,image_y] triples or larger sets')
        self.warp=LinearNDInterpolator(anchors[:,:2],anchors[:,2:],fill_value=-1)
        self.alpha=float(ref.get('strength',.78));self.cut=float(ref.get('white',236))
        self.parts=ref.get('regions',['body'])
        self.used=0
    def add(self,p,n,parts,acc):
        coord=self.warp(p[:,self.dims]).astype('f')
        ok=(coord[:,0]>0)&(coord[:,0]<self.rgba.shape[1]-1)&(coord[:,1]>0)&(coord[:,1]<self.rgba.shape[0]-1)
        ids=np.flatnonzero(ok)
        if not len(ids):return
        tex=np.stack([map_coordinates(self.rgba[:,:,k],coord[ids,::-1].T,order=1,output='f') for k in range(4)],1)
        weight=smooth(.09,.85,np.einsum('ij,j->i',n[ids],color(self.direction)))**1.25
        weight*=np.clip(sum((parts[k][ids] for k in self.parts)),0,1)
        weight*=tex[:,3]/255*smooth(self.cut,self.cut-22,tex[:,:3].min(1))*self.alpha
        acc[ids,:3]+=tex[:,:3]*weight[:,None];acc[ids,3]+=weight
        self.used+=int(np.sum(weight>.02))
def pigment(p,n,an,c,refs,grid):
    x,y,z=p.T;X=abs(x)
    def noise(k,r):
        return map_coordinates(grid[k%4],p.T/r+12*k,mode='grid-wrap',order=1,prefilter=False)*1.8
    a,b,d,e,h,j,g=(noise(i,r) for i,r in enumerate([52.,23.,11.,5.,2.4,1.2,.64]))
    body,arm,thigh,calf,tars,toe,hand,wart,contrast,pads=an.T
    parts={'body':body,'fore':arm,'hind':thigh+calf+tars,'pads':toe+hand}
    leg=arm+thigh+calf+tars
    lip=245+3.4*np.sin((y-134)/230*3.85)-22*((y-134)/230)**2+1.25*np.sin((y-134)/230*9.5)-1.15*gauss(X/17)
    noiseField=.39*a+.51*b+.22*d+.12*e
    pattern=c['marking']
    if pattern=='speckle':noiseField=d*.79+e*.3+h*.22
    if pattern=='bands':noiseField=.85*np.cos(.055*y+.012*X+.55*b)+.26*d+.11*h
    if pattern=='reticulate':noiseField=1.-2.8*abs(noiseField)
    if pattern=='plain':noiseField=noiseField*0-1.
    field=smooth(.31,.75,noiseField)*c['amount']
    ground=color(c['back']);mark=color(c['mark'])
    C=mix(ground,mark,field)
    chin=smooth(343,443,y)
    line=(lip-19)*(1.-chin)+(78+.11*X+36*gauss((y-720)/80))*chin
    underside=smooth(18,-16,z-line+4*b+3*d+1.5*e)
    C=mix(C,color(c['belly']),underside)
    C=mix(C,color(c['stripe_color']),smooth(11,5,abs(X-c['stripe']+.95*e))*smooth(222,325,y)*smooth(175,292,z)*(1. if c['stripe']>=0 else 0.))
    band=.5+.5*np.cos(.072*(y-X*.69+5*d+e*2))
    bar=mix(color(c['limb']),mark,np.maximum(.75*field,band*c['bands'])*.92)
    C=mix(C,bar,leg.clip(0,1))
    C=mix(C,color(c['pad']),((toe+hand)*(.62+.31*pads+.084*a)).clip(0,1))
    if refs:
        acc=np.zeros((len(p),4),'f')
        for r in refs:r.add(p,n,parts,acc)
        C=mix(C,acc[:,:3]/acc[:,3,None].clip(.00001),acc[:,3].clip(0,1))
    seam=(z-lip-5*gauss((y-139)/30))
    C*=1.-(.71*gauss(seam/1.8)*smooth(359,335,y)*body)[:,None]
    # naris, tympanum and granular pigmentation
    nost=gauss((X-39)/7)*gauss((y-169)/8)*gauss((z-290)/10)
    drum=gauss((np.hypot(y-350,z-254)-19)/2)*smooth(113,126,X)
    C*=1.-(.84*nost+.26*drum)[:,None]
    freck=smooth(1.28,2.,h+.35*j+.3*e)
    C=mix(C,color(c['fleck']),(.52*freck+.37*np.maximum(contrast,0)).clip(0,1)*c['mottle'])
    C*=1-(.15*wart+.16*np.maximum(-contrast,0))[:,None]
    C+=(4.7*a+3.7*e+3.7*h+3*j+3*g)[:,None]
    lift=(.124*e+.095*h+.095*j+.049*g+.81*wart+.19*freck)*(1-.45*pads)
    low=smooth(.37,-.7,n[:,2])
    rough=.284+.02*b+.021*e-.026*h+.021*g+.082*low
    wet=(.86+.07*smooth(151,275,z)+.08*a+.05*d-.31*low).clip(.25,1.)
    blur=(.1+.066*low-.018*b-.013*e).clip(.05,.245)
    return C.clip(5,251),lift,np.stack([np.ones_like(rough),rough.clip(.165,.48),np.zeros_like(rough),wet,blur,np.zeros_like(wet)],1)
def bake(src,cfg,parent):
    refs=[Source(x,parent) for x in cfg['views']]
    p,n,uv,f=src['p2'],src['n2'],src['uv2'],src['f2']
    S=cfg['texture']
    A=np.column_stack((src['skin'].astype('f')/255,src['glands'].astype('f')))
    attr=np.column_stack((p,n,A))
    img=np.zeros((S*S,9),'u1');relief=np.zeros(S*S,'f')
    rng=np.random.default_rng(cfg['seed'])
    grid=rng.standard_normal((4,63,63,63),dtype='f')
    # Map in canonical coordinates so the pattern follows the surface even when its shape is changed.
    for t,index,bary in raster(uv[f],S):
        if not len(t):continue
        q=np.einsum('ij,ijk->ik',bary,attr[f[t]],dtype='f',casting='unsafe')
        values= pigment(q[:,:3],q[:,3:6],q[:,6:],cfg,refs,grid)
        img[index,:3]=values[0];img[index,3:]=values[2]*255;relief[index]=values[1]
    for ref in refs:
        print('Projected',ref.id,ref.used,'texels')
        if not ref.used:raise ValueError('No valid projection for '+ref.id+'. Check view, anchors and mask.')
    pix=img.reshape(S,S,9);z=relief.reshape(S,S)
    mask=pix[:,:,3]>0
    core=binary_erosion(mask)
    scale=S/4096
    ny,nx=np.gradient(z)
    tangent=normalise(np.stack([-nx*scale,ny*scale,np.ones_like(z)],axis=2))
    norm=np.clip(128+127*tangent,0,255).astype('u1')
    def pad(a,m):
        e=maximum_filter(m,max(5,int(S/220)))&~m
        by,bx=distance_transform_edt(~m,return_indices=True,return_distances=False)
        a[e]=a[by[e],bx[e]]
    pad(pix,mask);pad(norm,core)
    return norm,pix[:,:,:3],pix[:,:,3:6],pix[:,:,6:9]
