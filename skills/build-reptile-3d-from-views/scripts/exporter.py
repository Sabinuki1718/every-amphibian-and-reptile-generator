import numpy as np
from package_glb import save
def add_view(b,target=None):
    d={'buffer':0,'byteOffset':len(data),'byteLength':len(b)}
    if target:d['target']=target
    data.extend(b);data.extend(b'\x00'*((-len(data))%4))
    meta['bufferViews'].append(d)
    return len(meta['bufferViews'])-1
def acc(x,dtype='f',target=None,bounds=False,mat=False):
    a=np.ascontiguousarray(x,dtype=dtype)
    n=a.size//len(a)
    # all data in bufferViews are aligned on four-byte offsets
    index=add_view(a.tobytes(),target)
    typ={1:'SCALAR',2:'VEC2',3:'VEC3',4:'VEC4',16:'MAT4'}[n]
    ac={'bufferView':index,'componentType':{'f':5126,'u2':5123,'u1':5121,'u4':5125}[dtype],'type':typ,'count':len(a)}
    if bounds:
        ac['min']=a.reshape(len(a),-1).min(axis=0).tolist();ac['max']=a.reshape(len(a),-1).max(axis=0).tolist()
    meta['accessors'].append(ac);return len(meta['accessors'])-1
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

from detail import iris
from PIL import Image
from scipy.spatial.transform import Rotation
import io
B=np.array([[0,1.,0],[0,0,1],[-1,0,0]])
C=np.array([350.,0,0])
def deliver(folder,m,b,a,legs):
    global data,meta
    cfg=m.cfg
    data=bytearray()
    gain=cfg['svl_mm']/500000.
    meta=dict(asset={'version':'2.0','generator':'Reptile studio'},scene=0,scenes=[{}],nodes=[],meshes=[],skins=[],bufferViews=[],accessors=[],buffers=[{}],images=[],materials=[],textures=[],samplers=[{'magFilter':9729,'minFilter':9987,'wrapS':33071,'wrapT':33071}])
    for j,(name,arr) in enumerate([('Scale pigmentation',a.color),('Scale relief',a.normal),('Roughness',a.rough),('Iris',iris(cfg))]):
        raw=io.BytesIO()
        if j==1 and not hasattr(m,'count'):Image.fromarray(arr).save(raw,format='PNG',compress_level=3)
        else:Image.fromarray(arr).save(raw,format='JPEG',quality=[96,85,83,96][j],subsampling=0)
        meta['images'].append({'name':name,'mimeType':'image/png' if j==1 and not hasattr(m,'count') else 'image/jpeg','bufferView':add_view(raw.getvalue())})
        meta['textures'].append({'sampler':0,'source':j})
    def mat(name,rgba,r,tex=None):
        p={'baseColorFactor':[ *[(k/255)**2.2 for k in rgba],1],'metallicFactor':0.,'roughnessFactor':r}
        obj={'name':name,'pbrMetallicRoughness':p,'doubleSided':True}
        if tex is not None:p['baseColorTexture']={'index':tex}
        if tex==0:
            p['metallicRoughnessTexture']={'index':2}
            obj['normalTexture']={'index':1,'scale':.96}
        return obj
    meta['materials']=[mat('Scales',(255,255,255),1,0),mat('Eyes',(255,255,255),.113,3),mat('Nares',(45,27,13),.55),
        mat('Oral mucosa',(123,56,55),.38),mat('Tongue',(191,102,87),.27),mat('Carapace',(47,28,21),.30),mat('Antenna',(67,38,20),.38),mat('Thorax',(123,53,20),.37)]
    if cfg.get('actions'):
        if cfg['form']=='lizard':from action import make_actions
        else:from forms import make_actions
        actions=make_actions(m,b,legs)
    else:actions={}
    for name,mt,p,n,uv,f,ids,w in m.join():
        n=normalise(n@B.T)
        pos=(p-C)*gain@B.T
        f=f[:,::-1]
        t=tangents(pos,f,uv,n)
        attr={'POSITION':acc(pos,target=34962,bounds=True),'NORMAL':acc(n,target=34962),'TANGENT':acc(t,target=34962),'TEXCOORD_0':acc(uv,target=34962),'JOINTS_0':acc(ids,'u1',34962),'WEIGHTS_0':acc(w,target=34962)}
        if mt==0 and hasattr(m,'platecolor'):
            if name in m.platecolor:shade=np.concatenate(m.platecolor[name])
            else:shade=np.full(len(pos),177 if name in ['Integument','Fore.L','Fore.R','Hind.L','Hind.R','Orbit.L','Orbit.R'] or name.endswith(' digits') else 255,'u1')
            assert len(shade)==len(pos)
            co=np.full((len(pos),4),255,'u1');co[:,:3]=shade[:,None]
            attr['COLOR_0']=acc(co,'u1',34962)
            meta['accessors'][attr['COLOR_0']]['normalized']=True
        idx=acc(f.ravel(),'u2' if len(pos)<65535 else 'u4',34963)
        meta['nodes'].append({'name':name,'mesh':len(meta['meshes']),'skin':0})
        meta['meshes'].append({'name':name,'primitives':[{'attributes':attr,'material':mt,'indices':idx}]})
    count=len(meta['nodes'])
    bp=(np.array(m.bind)-C)*gain@B.T
    inv=np.tile(np.eye(4),(len(bp),1,1));inv[:,3,:3]=-bp
    skin={'name':cfg['form'].title()+' rig','inverseBindMatrices':acc(inv),'skeleton':count,'joints':list(range(count,count+len(bp)))}
    meta['skins']=[skin]
    meta['scenes'][0]={'name':cfg['label'],'nodes':list(range(count+1)),'extras':{'svl_mm':cfg['svl_mm'],'tail_mm':cfg['svl_mm']*cfg['ratio'],'scale_estimated':bool(cfg.get('scale_estimated',True)),'species':cfg['scientific'],'form':cfg['form'],'focus':cfg['focus'],'reel':cfg.get('reel','auto')}}
    if hasattr(m,'count'):
        meta['scenes'][0]['extras']['individual_scales']=dict(m.count)
        print('Scale count',sum(m.count.values()),dict(m.count))
    if not hasattr(m,'count') or not sum(m.count.values()):
        raise ValueError('No 3D scales. Check scale spacing and profile.')
    if len(m.bones)>58:
        raise ValueError('Reduce joint count to 58 for the portable WebGL viewer')
    for j,name in enumerate(m.bones):
        node={'name':name,'translation':bp[j].tolist()}
        if not j:node['children']=skin['joints'][1:]
        if name.startswith('Ant.'):node['scale']=[.0001]*3
        meta['nodes'].append(node)
    if actions:meta['animations']=[]
    for label,(times,p,matrix,sc) in actions.items():
        scales=sc[:,:,[1,2,0]]
        offset=(p-C)*gain@B.T;offset[:,0]=p[:,0]*gain@B.T
        mat=B@matrix@B.T
        q=Rotation.from_matrix(mat.reshape((-1,3,3))).as_quat().reshape(len(times),len(bp),4)
        for vi in range(1,len(q)):q[vi,(q[vi-1]*q[vi]).sum(1)<0]*=-1
        act={'name':label,'channels':[],'samplers':[]}
        ti=acc(times,bounds=True)
        for j in range(len(bp)):
            for key,val in [('translation',offset[:,j]),('rotation',q[:,j]),('scale',scales[:,j])]:
                if key=='scale' and np.max(np.abs(val-1))<1e-7:continue
                if key=='rotation' and j==0:continue
                act['channels'].append({'sampler':len(act['samplers']),'target':{'node':count+j,'path':key}})
                act['samplers'].append({'input':ti,'output':acc(val),'interpolation':'LINEAR'})
        act['extras']={'distance_mm':float(offset[-1,0,2]*1000),'duration':float(times[-1])}
        meta['animations'].append(act)
    if cfg.get('shell',{}).get('type')=='smooth':
        meta['scenes'][0]['extras']['inspect']='甲羅'
    save(folder,meta,data)
