"""Render a 60 fps study reel or a framing sheet from the generated GLB animation tracks."""
import sys
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(errors='backslashreplace')
from pathlib import Path
import numpy as np, os, sys,re, base64, struct, json, io, time
from PIL import Image
import imageio_ffmpeg
from subprocess import Popen, PIPE
import subprocess
CREATE_NO_WINDOW=getattr(subprocess,'CREATE_NO_WINDOW',0)
from package_glb import select_variant, tint_slot
import moderngl as gl
ctx=gl.create_standalone_context(require=330)
out=Path(sys.argv[1]).resolve()
html=(out/'viewer.html').read_bytes()
raw=(out/'reptile.glb').read_bytes()
def shader(name):
    m=re.search(b'const '+name+b'=`([^`]+)`',html)
    return m[1].decode('utf8').replace('#version 300 es','#version 330').replace('precision highp float;','').replace('highp int','int')
pr=ctx.program(vertex_shader=shader(b'vert'),fragment_shader=shader(b'frag'))
ix=struct.unpack_from('<I',raw,12)[0]
g=json.loads(raw[20:20+ix]);data=memoryview(raw)[ix+28:]
select_variant(g,sys.argv[sys.argv.index('--variant')+1] if '--variant' in sys.argv else None)
def sub(i):
    v=g['bufferViews'][i];x=v['byteOffset'];return data[x:x+v['byteLength']]
def acc(i):return sub(g['accessors'][i]['bufferView'])
def texture(v):
    x=Image.open(io.BytesIO(v)).convert('RGBA')
    t=ctx.texture(x.size,4,x.tobytes());t.build_mipmaps(); t.repeat_x=t.repeat_y=False;t.anisotropy=8.
    return t
tex_cache={}
def image_for(slot):
    source=g['textures'][slot.get('index',0)]['source']
    if source not in tex_cache:
        tex_cache[source]=texture(sub(g['images'][source]['bufferView']))
    return tex_cache[source]
shadow=ctx.texture((1024,1024),4);shadow.build_mipmaps();shadow.repeat_x=False;shadow.repeat_y=False
cast=ctx.framebuffer([shadow],ctx.depth_renderbuffer((1024,1024)))

samples=[]
items=[]
for o in g['nodes']:
    if 'mesh' not in o:continue
    m=g['meshes'][o['mesh']]['primitives'][0];a=m['attributes']
    if not o['name'].startswith('Ant.'):
        n=g['accessors'][a['POSITION']]['count']
        stride=max(1,n//700)
        positions=np.frombuffer(acc(a['POSITION']),'<f4').reshape(-1,3)[::stride]
        indices=np.frombuffer(acc(a['JOINTS_0']),'u1').reshape(-1,4)[::stride]
        weights=np.frombuffer(acc(a['WEIGHTS_0']),'<f4').reshape(-1,4)[::stride]
        samples.append((positions,indices,weights))
    mid=m['material'];mat=g['materials'][mid]
    skin='normalTexture' in mat
    bb=[]
    for k,fmt,name in [('POSITION','3f','pos'),('NORMAL','3f','normal'),('TANGENT','4f','tangent'),('TEXCOORD_0','2f','tex'),('WEIGHTS_0','4f','weight')]:
        bb.append((ctx.buffer(acc(a[k])),fmt,name))
    bb.append((ctx.buffer(np.frombuffer(acc(a['JOINTS_0']),'u1').astype('f').tobytes()),'4f','joint'))
    shade=(255-np.frombuffer(acc(a['COLOR_0']),'u1')[::4]).tobytes() if 'COLOR_0' in a else bytes(g['accessors'][a['POSITION']]['count'])
    bb.append((ctx.buffer(shade),'1f1','ao'))
    array=ctx.vertex_array(pr,bb,ctx.buffer(acc(m['indices'])),index_element_size=4 if g['accessors'][m['indices']]['componentType']==5125 else 2)
    pbr=mat['pbrMetallicRoughness']
    eye='baseColorTexture' in pbr and not skin
    mode=0 if skin else 1 if eye else 4 if mid==4 or mat.get('name','').split(' • ')[0]=='Tongue' else 5 if mid>=5 else 3
    refs=(image_for(pbr.get('baseColorTexture',{})),image_for(pbr.get('metallicRoughnessTexture',{})),image_for(mat.get('normalTexture',{})))
    items.append((array,mode,refs,mid))
pr['coatWeight'].value=.125
pr['blend'].value=0.
for i,nm in enumerate(['base','rough','bump','baseB','roughB','bumpB']):
    pr[nm].value=i
    image_for({}).use(i)
bs=[]
for name,fmt,vals in [('pos','3f',[[-.078,-.00002,-.078],[.078,-.00002,-.078],[.078,-.00002,.078],[-.078,-.00002,.078]]),('tex','2f',[[0,0],[1,0],[1,1],[0,1]]),('normal','3f',[[0,1,0]]*4),('tangent','4f',[[1,0,0,1]]*4),('ao','1f',[0]*4),('joint','4f',[[0]*4]*4),('weight','4f',[[1,0,0,0]]*4)]:
    bs.append((ctx.buffer(np.array(vals,'f').tobytes()),fmt,name))
ground=ctx.vertex_array(pr,bs,ctx.buffer(np.array([0,2,1,0,3,2],'u2').tobytes()),index_element_size=2)
items.insert(0,(ground,2,(shadow,),None))
film='--sheet' not in sys.argv[2:]
W,H=(2016,1134) if film else (400,225)
target=ctx.simple_framebuffer((W,H),components=4,samples=4)
dest=ctx.simple_framebuffer((W,H),components=4)
ctx.enable(gl.CULL_FACE|gl.DEPTH_TEST|gl.BLEND)
ctx.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
bg=ctx.program(vertex_shader="""#version 330
out vec2 uv;void main(){
  vec2 p=vec2((gl_VertexID==1)?3.:-1.,(gl_VertexID==2)?3.:-1.);
  uv=p;gl_Position=vec4(p,.99,1.);
}""",fragment_shader="""#version 330
in vec2 uv;out vec4 f;
void main(){
  vec2 p=uv+vec2(.09,.26);
  float a=clamp(dot(p,p)*.36+.13+.14*uv.y,0.,1.);
  vec3 c=mix(vec3(.945,.936,.913),vec3(.741,.782,.779),a);
  f=vec4(c,1.);
}""")
sky=ctx.vertex_array(bg,[])
extra=g['scenes'][0]['extras']
names=[v['name'] for v in g.get('animations',[])]
if not names:raise SystemExit('No animation to record. Choose one in actions or use studio.py for stills.')
if any(not (out/(name+'.npz')).is_file() for name in names):
    raise SystemExit('Run check.py <folder> --record for this GLB before rendering.')
poses={k:np.load(out/(name+'.npz'),allow_pickle=False)['pose'] for k,name in enumerate(names)}
tints={}
for idx,clip in enumerate(g.get('animations',[])):
    tints[idx]={}
    for ch in clip['channels']:
        if ch['target']['path']=='pointer':
            out_idx=clip['samplers'][ch['sampler']]['output']
            tints[idx][tint_slot(ch['target'])]=np.frombuffer(acc(out_idx),'<f4').reshape(-1,4)[:,:3]
def frame(id,j,az=53,el=14,zoom=1.,delta=0.,home=5.85,lat=0.):
    frames=poses[id]
    sample=np.clip(j,0,len(frames)-1)
    k=int(sample);f=sample-k
    tint={mid:arr[k]*(1-f)+arr[min(k+1,len(arr)-1)]*f for mid,arr in tints[id].items()}
    rot=frames[k]*(1-f)+frames[min(k+1,len(frames)-1)]*f
    target.use();target.clear(.92,.92,.92,1.)
    sky.render(gl.TRIANGLES,vertices=3)
    a,b=np.radians((az,el))
    c,s=np.cos(a),np.sin(a);f,t=np.cos(b),np.sin(b)
    pr['rotation'].write(np.array([c,-s*t,s*f,0,f,t,-s,-c*t,c*f],'f').tobytes())
    pr['bones'].write(rot.astype('f').tobytes())
    k=W/(26.2)*zoom
    pr['scale'].value=2*k/W,2*k/H
    pr['y0'].value=home
    pr['pan'].value=0.,0.
    pr['elev'].value=b
    pr['focus'].value=lat,0.,delta
    pr['road'].value=0.
    cast.use();cast.clear(0.,0.,0.,0.)
    ctx.disable(gl.CULL_FACE|gl.BLEND)
    pr['mode'].value=6;pr['offset'].value=0.,0.,0.
    image_for({}).use(0)
    for obj,mode,refs,mid in items[1:]:
        obj.render(gl.TRIANGLES)
    target.use();ctx.enable(gl.CULL_FACE|gl.BLEND)
    shadow.build_mipmaps()
    for obj,mode,refs,mid in items:
        if mode==2 and el<=1:continue
        if mode!=2:ctx.disable(gl.CULL_FACE)
        if mode!=2:
            mat=g['materials'][mid]
            pbr=mat['pbrMetallicRoughness']
            pr['pigment'].value=tuple(tint.get(mid,pbr['baseColorFactor'][:3]))
            pr['roughFactors'].value=(pbr['roughnessFactor'],1.)
            pr['finish'].value=(mat.get('normalTexture',{}).get('scale',1.),1.,.7,.28)
            pr['scatter'].value=mat.get('extras',{}).get('scattering',0.)
        pr['mode'].value=mode
        for unit,tex in enumerate(refs):tex.use(unit)
        obj.render(gl.TRIANGLES)
        if mode!=2:ctx.enable(gl.CULL_FACE)
    ctx.copy_framebuffer(dest,target)
    return dest.read(components=3,alignment=1)
def ease(u):
    u=max(0,min(u,1))
    return u*u*(3-2*u)
def tree_reel(i):
    # Tune these angles, focal points and zooms for the new silhouette on the sheet.
    if i<150:
        r=ease(i/149.)
        return (0,i,77.-34*r,25.-5*r,3.18-.44*r,-.79+.68*r,6.21+.17*r,1.52)
    i-=150
    if i<144:
        r=ease(i/143.)
        return (0,i,32+22*r,11+5*r,.762,.8,5.5,-.3)
    if i<360:
        j=i-144
        r=ease(j/215.)
        return (1,j,56+21*r,23-9*r,.477,-13.5,1.3+2.3*r,-4.6)
    if i<468:
        j=i-360
        return (2,j,76,9,.475,-13.7,7.,-4.8)
    if i<648:
        j=i-468
        return (3,j,68,9,.75,1.55,5.7,-.3)
    if i<808:
        j=43+(i-648)*.4
        r=ease((j-60.5)/11.7)*(1-ease((j-78)/20))
        after=ease((j-78)/21)
        return (3,j,76,8,.926+.47*r+.42*after,7.7+1.0*r,6.34-2.85*r+3.71*after,-.2)
    j=i-808
    r=ease(j/175.)
    return (0,j+180,67-23*r,24-5*r,.457+.075*r,-13.4+.9*r,1.63-.48*r,-4.)
if extra.get('reel')=='tree' and names==['Idle','Walk','Jump','Feed'] and extra['form']=='lizard':
    reel=tree_reel
    length=1134
    sheet=[0,53,100,149,150,235,293,294,383,509,535,548,618,677,690,798,844,857,866,893,916,950,958,1133]
else:
    # Camera bounds across sampled poses, after removing root travel as the player does.
    pos,joints,weight=(np.concatenate(v) for v in zip(*samples))
    ph=np.column_stack((pos,np.ones(len(pos),'f')))
    lo,hi=[],[]
    for seq in poses.values():
        for pose in seq[::12]:
            mat=(pose[joints]*weight[:,:,None,None]).sum(1)
            a=np.einsum('ij,ijk->ik',ph,mat)[:,:3]*(20000./extra['svl_mm'])
            lo.append(a.min(0));hi.append(a.max(0))
    lower,upper=np.min(lo,0),np.max(hi,0)
    mid=(lower+upper)/2
    az,el=(77.,43.) if extra['form']=='snake' else (61.,22.)
    a,b=np.radians([az,el]);c,s=np.cos(a),np.sin(a);f,t=np.cos(b),np.sin(b)
    span=np.abs(np.array([[c,0,-s],[-s*t,f,-c*t],[s*f,t,c*f]]))@(upper-lower)
    width=max(span[0],span[1]*16/9)*1.09/(1-min(.7,span[2]/304))
    ends=np.cumsum([len(seq)-1 for seq in poses.values()])
    length=int(ends[-1])
    sheet=np.linspace(0,length-1,24).astype(int)
    def reel(i):
        index=np.searchsorted(ends,i,side='right')
        t=i-(ends[index-1] if index else 0)
        return (index,t,az,el,26.2/width,mid[2],mid[1],mid[0])
if film:
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
    destpath=out/'motion.mp4'
    args=[ffmpeg,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',str(W)+'x'+str(H),'-framerate','60','-i','-','-an','-vf','vflip,scale=1920:1080:flags=lanczos:out_color_matrix=bt709','-vcodec','libx264','-preset','fast','-threads','10','-crf','15','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(destpath)]
    proc=Popen(args,stdin=PIPE,creationflags=CREATE_NO_WINDOW)
    t0=time.time()
    try:
        for i in range(length):
            proc.stdin.write(frame(*reel(i)))
            if i%200==0: print(i,round(time.time()-t0,2),ctx.error,flush=True)
    finally:
        proc.stdin.close()
        ret=proc.wait()
        assert ret==0
else:
    im=Image.new('RGB',(W*4,H*6),'white')
    for k,i in enumerate(sheet):
        fr=Image.frombytes('RGB',(W,H),frame(*reel(i))).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        im.paste(fr,((k%4)*W,(k//4)*H))
    im.save(out/'sheet.png')
