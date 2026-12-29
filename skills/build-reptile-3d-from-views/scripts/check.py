"""Offline checks for this skill's GLB and its single-file player."""
import sys
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(errors='backslashreplace')
from pathlib import Path
import base64,io
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.spatial.transform import Rotation
from package_glb import VAR, load, view, tint_slot
from variants import validate


def check_materials(meta):
    validate(meta, combined=True)
    variants = meta.get('extensions',{}).get(VAR,{}).get('variants',[])
    labels = [v['name'].strip() for v in variants]
    if VAR in meta.get('extensionsUsed',[]) or labels:
        assert VAR in meta['extensionsUsed'] and len(labels) >= 2
        assert len(set(labels)) == len(labels) and all(labels)
    sets = []
    changed = set()
    for mesh in meta['meshes']:
        p = mesh['primitives'][0]
        mid = p['material']
        assert 0 <= mid < len(meta['materials'])
        rows = p.get('extensions',{}).get(VAR,{}).get('mappings',[])
        if not rows:continue
        members = {}
        for row in rows:
            target = row['material']
            assert 0 <= target < len(meta['materials']) and row['variants']
            for i in row['variants']:
                assert i not in members and 0 <= i < len(labels)
                members[i] = target
                if target != mid:changed.add(i)
        assert len(members)==len(labels) and members[0]==mid
        sets.append(set(members.values()))
    assert changed == set(range(1,len(labels))), 'Missing material variant'
    for clip in meta.get('animations',[]):
        tints = {}
        for ch in clip['channels']:
            if ch['target']['path'] != 'pointer':continue
            slot = tint_slot(ch['target'])
            assert slot not in tints
            tints[slot] = ch['sampler']
        for family in sets:
            if family.intersection(tints):
                assert family <= tints.keys() and len({tints[m] for m in family})==1, 'Missing or divergent tint'
    if labels:print('Colours',labels,'| mapped parts',len(sets))


def embedded(path, glb):
    """Check the actual blob without allocating another complete HTML and Base64 copy."""
    marker=b'<script id="blob" type="application/octet-stream">'
    with path.open('rb') as stream:
        prefix=stream.read(1024*1024)
        offset=prefix.find(marker)
        assert offset>=0, 'Missing embedded model'
        stream.seek(offset+len(marker))
        while chunk:=glb.read(3*1024*1024):
            data=base64.b64encode(chunk)
            assert stream.read(len(data))==data, 'Viewer and GLB differ'
        assert stream.read(9)==b'</script>'


def check(folder):
    if not __debug__:raise RuntimeError('Run without -O')
    meta,blob=load(folder/'reptile.glb')
    check_materials(meta)
    def sub(i):return view(meta,blob,i)
    def read(i):
        d=meta['accessors'][i]
        a=np.frombuffer(sub(d['bufferView']),dtype={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'}[d['componentType']]).reshape(d['count'],-1)
        assert np.isfinite(a).all()
        return a
    for img in meta['images']:
        with Image.open(io.BytesIO(sub(img['bufferView']))) as im:im.verify()
    skin=meta['skins'][0];bones=skin['joints'];count=len(bones)
    extras=meta['scenes'][0]['extras']
    expected=extras['individual_scales'].copy()
    assert expected and all(k>0 for k in expected.values())
    print('Form',extras['form'],'| Individual scales and shields',sum(expected.values()))
    chunks=[];parts=[];triangles=0;rest_floor=np.inf
    for ob in meta['meshes']:
        q=ob['primitives'][0]
        a={k:read(i) for k,i in q['attributes'].items()}
        p=a['POSITION'];assert len(p)>read(q['indices']).max()
        assert all(len(x)==len(p) for x in a.values())
        bad=np.sum(abs(np.linalg.norm(a['NORMAL'],axis=1)-1)>1e-3)
        assert not bad,(ob['name'],'invalid normals',bad)
        w,j=a['WEIGHTS_0'],a['JOINTS_0']
        assert w.min()>=0 and j.max()<count and np.max(abs(w.sum(1)-1))<1.e-5
        indices=read(q['indices']).ravel()
        triangles+=indices.size//3
        if ob['name'] in expected:
            num=expected.pop(ob['name'])
            size=len(p)//num
            cells=p.reshape(num,size,3)
            upper,lower=(0,-1) if size==38 else (size//4,size//4+size//2)
            assert (np.linalg.norm(cells[:,upper]-cells[:,lower],axis=1)>1e-10).all(),ob['name']
            tri=indices.astype(int).reshape(num,2*size-4,3)-size*np.arange(num)[:,None,None]
            assert tri.min()==0 and tri.max()==size-1,ob['name']
            for f in np.unique(tri.reshape(num,-1),axis=0):
                f=f.reshape(-1,3)
                edges=np.stack([f,np.roll(f,-1,axis=1)],-1).reshape(-1,2)
                assert np.all(np.unique(np.sort(edges,axis=1),return_counts=True,axis=0)[1]==2)
                assert np.unique(edges,axis=0).shape==edges.shape
            print(ob['name'],num,'closed')
        if not ob['name'].startswith('Ant.'):
            rest_floor=min(rest_floor,float(p[:,1].min()))
            row,col=np.nonzero(w)
            v=np.column_stack((p,np.ones(len(p)))).astype('f')
            matrix=coo_matrix(((v[row]*w[row,col,None]).ravel(),(np.repeat(row,4),(4*j[row,col,None].astype(int)+np.arange(4)).ravel())),shape=(len(v),4*count)).tocsr()
            parts.append((ob['name'],len(p)))
            chunks.append(matrix)
    assert not expected,expected
    from scipy.sparse import vstack
    matrix=vstack(chunks);print(triangles,'triangles')
    print('Bind pose minimum height mm',round(rest_floor*1000,5))
    if rest_floor < -1.e-6:print('Review floor contacts in rest pose')
    bind=read(skin['inverseBindMatrices']).reshape(-1,4,4)
    names=[a['name'] for a in meta.get('animations',[])]
    assert len(names)==len(set(names)), 'Duplicate clip'
    for clip in meta.get('animations',[]):
        channels=clip['channels']
        time=read(clip['samplers'][0]['input']).ravel()
        assert len(time)>=2 and time[0]==0 and np.all(np.diff(time)>0)
        pose=np.zeros((len(time),count,3))
        rot=np.tile([0.,0.,0.,1.],(len(time),count,1))
        scale=np.ones_like(pose)
        for ch in channels:
            sampler=clip['samplers'][ch['sampler']]
            if ch['target']['path']=='pointer':
                factor=read(sampler['output'])
                assert factor.shape==(len(time),4) and factor.min()>=0 and factor.max()<=1
                continue
            idx=bones.index(ch['target']['node']);k=ch['target']['path']
            q=read(clip['samplers'][ch['sampler']]['output'])
            assert q.shape==(len(time),4 if k=='rotation' else 3)
            if k=='rotation':assert np.max(abs(np.linalg.norm(q,axis=1)-1))<1e-5
            {'translation':pose,'rotation':rot,'scale':scale}[k][:,idx]=q
        r=Rotation.from_quat(rot.reshape(-1,4)).as_matrix().reshape(len(time),count,3,3)
        if '--record' in sys.argv:
            R=r*scale[:,:,None,:]
            off=pose+(R*bind[None,:,None,3,:3]).sum(axis=-1)
            proj=np.tile(np.eye(4),(len(time),count,1,1))
            proj[:,:,:3,:3]=R;proj[:,:,:3,3]=off;proj[:,0,2,3]=0
            np.savez(folder/(clip['name']+'.npz'),pose=proj.transpose(0,1,3,2).astype('f'),root=pose[:,0,:])
        y=r[:,:,1,:]*scale
        y0=pose[:,:,1]+(y*bind[:,3,:3]).sum(axis=-1)
        row=np.concatenate([y,y0[:,:,None]],axis=2).reshape(len(time),-1).T.astype('f')
        heights=np.full(len(time),np.inf)
        for i in range(0,matrix.shape[0],12000):heights=np.minimum(heights,(matrix[i:i+12000]@row).min(axis=0))
        print(clip['name'],round(float(time[-1]),3),'s | min height mm',round(1000*min(heights),4),'| max clearance mm',round(1000*max(heights),3))
        if heights.min() < -meta['scenes'][0]['extras']['svl_mm']*.000002:print('Review floor contacts around frame',heights.argmin())
        if clip['name']=='Jump':assert heights.max()>0
        if heights.min()<-1.e-6:
            loc=0
            for name,num in parts:
                Y=matrix[loc:loc+num]@row[:,heights.argmin()]
                if Y.min()<-1.e-6:print(name,'min',round(Y.min()*1000,4))
                loc+=num
    with (folder/'reptile.glb').open('rb') as glb:embedded(folder/'viewer.html',glb)
    print('Checked',len(meta['meshes']),'meshes,',count,'bones and embedded GLB')
if __name__=='__main__':check(Path(sys.argv[1]))
