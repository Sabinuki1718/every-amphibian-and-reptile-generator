"""Offline checks for this skill's GLB and its single-file player."""
from pathlib import Path
import base64,io,json,struct,sys
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.spatial.transform import Rotation
def check(folder):
    raw=(folder/'frog.glb').read_bytes()
    sig,version,length,n,tag=struct.unpack_from('<5I',raw)
    assert (sig,version,length,tag)==(0x46546c67,2,len(raw),0x4e4f534a)
    meta=json.loads(raw[20:20+n]);blob=memoryview(raw)[n+28:]
    assert len(blob)==meta['buffers'][0]['byteLength']
    def sub(i):
        x=meta['bufferViews'][i];a=x.get('byteOffset',0)
        return blob[a:a+x['byteLength']]
    def read(i):
        d=meta['accessors'][i]
        a=np.frombuffer(sub(d['bufferView']),dtype={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[d['componentType']]).reshape(d['count'],-1)
        assert np.isfinite(a).all()
        return a
    for img in meta['images']:
        with Image.open(io.BytesIO(sub(img['bufferView']))) as im:im.verify()
    skin=meta['skins'][0];bones=skin['joints'];count=len(bones)
    assert count==39
    for ob in meta['meshes']:
        q=ob['primitives'][0]
        a={k:read(i) for k,i in q['attributes'].items()}
        p=a['POSITION'];assert len(p)>read(q['indices']).max()
        assert all(len(x)==len(p) for x in a.values())
        assert np.max(abs(np.linalg.norm(a['NORMAL'],axis=1)-1))<1e-3
        w,j=a['WEIGHTS_0'],a['JOINTS_0']
        assert w.min()>=0 and j.max()<count and np.max(abs(w.sum(1)-1))<1.e-5
        if ob['name']=='Skin':
            row,col=np.nonzero(w)
            v=np.column_stack((p,np.ones(len(p)))).astype('f')
            matrix=coo_matrix(((v[row]*w[row,col,None]).ravel(),(np.repeat(row,4),(4*j[row,col,None]+np.arange(4)).ravel())),shape=(len(v),4*count)).tocsr()
    bind=read(skin['inverseBindMatrices']).reshape(-1,4,4)
    for clip in meta.get('animations',[]):
        channels=clip['channels']
        time=read(clip['samplers'][0]['input']).ravel()
        assert time[0]==0 and np.all(np.diff(time)>0)
        pose=np.zeros((len(time),count,3))
        rot=np.tile([0.,0.,0.,1.],(len(time),count,1))
        scale=np.ones_like(pose)
        for ch in channels:
            idx=bones.index(ch['target']['node']);k=ch['target']['path']
            q=read(clip['samplers'][ch['sampler']]['output'])
            if k=='rotation':assert np.max(abs(np.linalg.norm(q,axis=1)-1))<1e-5
            {'translation':pose,'rotation':rot,'scale':scale}[k][:,idx]=q
        r=Rotation.from_quat(rot.reshape(-1,4)).as_matrix().reshape(len(time),count,3,3)
        y=r[:,:,1,:]*scale
        y0=pose[:,:,1]+(y*bind[:,3,:3]).sum(axis=-1)
        row=np.concatenate([y,y0[:,:,None]],axis=2).reshape(len(time),-1).T.astype('f')
        heights=np.full(len(time),np.inf)
        for i in range(0,matrix.shape[0],12000):heights=np.minimum(heights,(matrix[i:i+12000]@row).min(axis=0))
        print(clip['name'],round(float(time[-1]),3),'s | min height mm',round(1000*min(heights),4),'| max clearance mm',round(1000*max(heights),3))
        if heights.min() < -meta['scenes'][0]['extras']['svl_mm']*.000002:print('Review floor contacts around frame',heights.argmin())
        if clip['name']=='Jump':assert heights.max()>0
    assert base64.b64encode(raw) in (folder/'viewer.html').read_bytes()
    print('Checked',len(meta['meshes']),'meshes,',count,'bones and embedded GLB')
if __name__=='__main__':check(Path(sys.argv[1]))
