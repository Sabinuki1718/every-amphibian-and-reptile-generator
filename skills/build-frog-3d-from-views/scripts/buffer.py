import numpy as np
import json,struct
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
from meshmath import tangents,normalise
from shape import retarget,webs
import io
from PIL import Image
def materials():
    slots=[]
    for name,tex,rough in [('Iris.L',0,.105),('Iris.R',1,.105),('Skin',3,.645),
                           ('Lids',6,.193),('Mouth',7,.217),('Prey',7,.375)]:
        slots.append(dict(name=name,doubleSided=name in ('Mouth','Prey'),
            pbrMetallicRoughness=dict(baseColorTexture=dict(index=tex),metallicFactor=0,roughnessFactor=rough)))
    slots[2]['normalTexture']=dict(index=2)
    slots[2]['pbrMetallicRoughness']['metallicRoughnessTexture']=dict(index=4)
    slots[2]['extensions']=dict(KHR_materials_clearcoat=dict(clearcoatTexture=dict(index=5),
        clearcoatRoughnessTexture=dict(index=5),clearcoatNormalTexture=dict(index=2)))
    slots[3]['extensions']=dict(KHR_materials_clearcoat=dict(clearcoatRoughnessFactor=.097))
    return dict(materials=slots,extensionsUsed=['KHR_materials_clearcoat'],
        samplers=[dict(magFilter=9729,minFilter=9987)],
        textures=[dict(sampler=0,source=i) for i in range(8)])

def floor_offsets(src, body, bind):
    """Evaluate the skinned ground contact after morphing, in design coordinates."""
    from scipy.sparse import coo_matrix
    joints,weights=src['j2'],src['w2']
    points,slot=np.nonzero(weights)
    indices=joints[points,slot].astype(int)
    xyz=body[points]-bind[indices]
    coeff=np.column_stack((xyz,np.ones(len(points))))*weights[points,slot,None]
    projector=coo_matrix((coeff.ravel(),(np.repeat(points,4),
        (4*indices[:,None]+np.arange(4)).ravel())),shape=(len(body),4*len(bind))).tocsr()
    def correct(positions,rotations,scales):
        transform=np.concatenate((rotations[:,:,2,:]*scales,positions[:,:,2:3]),axis=2)
        track=transform.reshape(len(positions),-1).T
        bottom=np.zeros(len(positions))
        for start in range(0,len(body),8192):
            bottom=np.minimum(bottom,(projector[start:start+8192]@track).min(axis=0))
        # Preserve free flight and motion of the anchor, lifting the child controls only if needed.
        positions[:,1:,2]-=bottom[:,None]
    return correct

def encode(cfg,src,anim,bodies,bind,unit,textures):
    global meta,data
    meta=materials()
    data=bytearray()
    meta.update(asset={'version':'2.0','generator':'Anuran Studio'},scene=0,scenes=[{}],nodes=[],meshes=[],skins=[],bufferViews=[],accessors=[],buffers=[{}],images=[])
    C=np.array([0,510,0])
    B=np.array([[1,0,0],[0,0,1],[0,-1,0]])
    skin=meta['materials'][2];coat=skin['extensions']['KHR_materials_clearcoat']
    wet=cfg['wetness']
    coat['clearcoatFactor']=wet
    coat['clearcoatRoughnessFactor']=1.-.12*wet
    coat['clearcoatNormalTexture']['scale']=.43*cfg['relief']
    skin['normalTexture']['scale']=.74*cfg['relief']
    skin['pbrMetallicRoughness'].update(baseColorFactor=[1-.16*wet,1-.153*wet,1-.145*wet,1],roughnessFactor=min(1.,1.58-.935*wet))
    meta['materials'][3]['extensions']['KHR_materials_clearcoat']['clearcoatFactor']=.78*wet
    meta['materials'][3]['pbrMetallicRoughness']['roughnessFactor']=.46-.267*wet
    def image(name,arr):
        if isinstance(arr,bytes):raw=arr
        else:
            buf=io.BytesIO()
            Image.fromarray(arr).save(buf,format='PNG',compress_level=3)
            raw=buf.getvalue()
        meta['images'].append({'name':name,'mimeType':'image/png','bufferView':add_view(raw)})
    for name,tex in zip(['Iris_L','Iris_R','Skin_N','Mantle','Skin_R','Moisture','Lids','Oral'],textures):image(name,tex)
    def mesh(title,material,p,n,uv,f,ids,w):
        t=tangents(p,f,uv,n) if material==2 else np.column_stack([normalise(np.cross(n,np.eye(3)[abs(n).argmin(1)])),np.ones(len(n))])
        t[:,:3]=t[:,:3]@B.T
        pos=(p-C)*unit@B.T
        a={'POSITION':acc(pos,target=34962,bounds=True),'NORMAL':acc(n@B.T,target=34962),'TANGENT':acc(t,target=34962),'TEXCOORD_0':acc(uv,target=34962),'JOINTS_0':acc(ids,'u1',34962),'WEIGHTS_0':acc(w,target=34962)}
        idx=acc(f.ravel(),'u2' if len(pos)<65535 else 'u4',34963)
        meta['nodes'].append({'name':title,'mesh':len(meta['meshes']),'skin':0})
        meta['meshes'].append({'name':title,'primitives':[{'attributes':a,'material':material,'indices':idx}]})
    for i,title in enumerate(['Eye.L','Eye.R','Skin','Upper lid.L','Lower lid.L','Upper lid.R','Lower lid.R','Oral cavity','Prey']):
        if i==8 and 'Feed' not in cfg['actions']:continue
        mesh(title,[0,1,2,3,3,3,3,4,5][i],*bodies[i],*(src[k+str(i)] for k in ['uv','f','j','w']))
    if cfg['web']>.5:
        tex=np.zeros((128,128,3),'u1');t=np.linspace(0,1,128)[:,None,None]
        tex[:]=np.asarray(cfg['limb'])*(1.-t*.57)+np.asarray(cfg['pad'])*t*.57
        image('Webbing',tex)
        meta['textures'].append({'source':8,'sampler':0})
        meta['materials'].append({'name':'Webbing','doubleSided':True,'pbrMetallicRoughness':{'baseColorTexture':{'index':8},'roughnessFactor':.32,'metallicFactor':0}})
        mesh('Webbing',6,*webs(src,bind,cfg))
    count=len(meta['nodes']);names=src['bones'].tolist()
    bp=(bind-C)*unit@B.T
    inv=np.tile(np.eye(4),(len(names),1,1));inv[:,3,:3]=-bp
    skin={'name':'Frog','inverseBindMatrices':acc(inv),'skeleton':count,'joints':list(range(count,count+len(names)))}
    meta['skins']=[skin]
    meta['scenes'][0]={'name':cfg['label'],'nodes':list(range(count+1)),'extras':{'svl_mm':cfg['svl_mm'] or 32,'scale_estimated':not bool(cfg['svl_mm'])}}
    for j,name in enumerate(names):
        node={'name':name,'translation':bp[j].tolist()}
        if not j:node['children']=skin['joints'][1:]
        if j>=36:node['scale']=[.0002]*3
        meta['nodes'].append(node)
    if cfg['actions']:
        meta['animations']=[]
        correct=floor_offsets(src,bodies[2][0],bind)
    from scipy.spatial.transform import Rotation
    for label in cfg['actions']:
        time,p,m,s=retarget(label,src,anim,bind,cfg)
        correct(p,m,s)
        scale=s[:,:,[0,2,1]]
        offset=(p-C)*unit@B.T
        mat=B@m@B.T
        q=Rotation.from_matrix(mat.reshape((-1,3,3))).as_quat().reshape(len(time),len(names),4)
        for i in range(1,len(time)):q[i,(q[i-1]*q[i]).sum(1)<0]*=-1
        action={'name':label,'channels':[],'samplers':[]}
        ti=acc(time,bounds=True)
        for j in range(len(names)):
            for key,val in [('translation',offset[:,j]),('rotation',q[:,j]),('scale',scale[:,j])]:
                if key=='scale' and j not in (2,3) and j<26:continue
                if key=='rotation' and j==0:continue
                action['channels'].append({'sampler':len(action['samplers']),'target':{'node':count+j,'path':key}})
                action['samplers'].append({'input':ti,'output':acc(val),'interpolation':'LINEAR'})
        action['extras']={'distance_mm':float(offset[-1,0,2]*1000),'duration':float(time[-1])}
        meta['animations'].append(action)
    meta['buffers'][0]['byteLength']=len(data)
    head=json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    head+=b' '*((-len(head))%4)
    return struct.pack('<5I',0x46546C67,2,28+len(head)+len(data),len(head),0x4e4f534a)+head+struct.pack('<2I',len(data),0x004e4942)+data
