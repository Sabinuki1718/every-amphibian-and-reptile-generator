"""Build a local frog asset from a measured design and optionally registered reference views."""
from pathlib import Path
import argparse,base64,json,html,re
import shape,skin,eyes,buffer
import procedural
templates=Path(__file__).resolve().parent.parent/'templates'
defaults=dict(scientific='',svl_mm=None,texture=2048,seed=29,body=1.,head=1.,height=1.,eye=1.,snout=1.,leg=1.,muscle=1.,disc=1.,web=0.,ridge=0.,gland=0.,brow=0.,
    marking='mottle',amount=.47,mottle=.6,stripe=-1,bands=.47,wetness=.85,relief=1.,pupil='horizontal',iris=[209,163,94],
    pad=[174,138,113],limb=None,fleck=[226,208,165],stripe_color=[212,194,125],views=[],actions=[])
def load(path):
    cf=json.loads(path.read_text(encoding='utf-8-sig'),parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    req={'label','back','belly','mark'}
    if req-cf.keys():raise ValueError('Missing: '+str(req-cf.keys()))
    extra=set(cf)-set(defaults)-req
    if extra:raise ValueError('Unknown fields: '+str(extra))
    c=defaults|cf
    if c['limb'] is None:c['limb']=c['back']
    for k in ['back','belly','mark','fleck','limb','pad','iris','stripe_color']:
        if len(c[k])!=3 or not all(isinstance(i,(float,int)) and 0<=i<=255 for i in c[k]):raise ValueError(k+' requires three RGB values in 0..255')
    if not isinstance(c['label'],str) or not c['label'].strip() or not isinstance(c['scientific'],str):raise ValueError('Set the name from the reference')
    if c['texture'] not in (512,1024,2048,4096):raise ValueError('texture = 512, 1024, 2048 or 4096')
    if c['marking'] not in ['plain','mottle','reticulate','bands','speckle']:raise ValueError('Unknown marking')
    if c['pupil'] not in ['round','slit','horizontal','vertical']:raise ValueError('Unknown pupil')
    for k in ['amount','mottle','bands','wetness','web']:
        if not 0<=c[k]<=1:raise ValueError(k+' must be in 0..1')
    for k in ['body','head','height','muscle','leg','disc','eye','snout']:
        if not .2<=c[k]<=2.5:raise ValueError('Unsafe deformation for '+k)
    for k in ['relief','ridge','brow','gland']:
        if not 0<=c[k]<=2.5:raise ValueError(k+' must be in 0..2.5')
    if c['svl_mm'] is not None and not 0<c['svl_mm']<5000:raise ValueError('Check SVL in millimeters')
    if len(set(c['actions']))!=len(c['actions']) or set(c['actions'])-{'Idle','Walk','Jump','Feed'}:raise ValueError('Select each action once')
    return c
def viewer(raw,c,ao,unit):
    v=(templates/'viewer.html').read_text(encoding='utf-8')
    scale=.032/(690*unit)
    fields={'LABEL':html.escape(c['label']),'LATIN':html.escape(c['scientific']),'DATA':base64.b64encode(raw).decode('ascii'),
      'AO':base64.b64encode(ao.tobytes()).decode('ascii'),'UNIT':'%.9f'%scale,
      'FIT':'%.6f'%max(1,c['leg'],.83*c['body'],.72*c['head'],.91*c['height'],.84*c['snout'])}
    return re.sub(r'@([A-Z]+)@',lambda m:fields[m[1]],v)
def build(path,target):
    c=load(path)
    target.mkdir(parents=True,exist_ok=True)
    if any((target/n).exists() for n in ('frog.glb','viewer.html')):raise FileExistsError('Choose an unused build folder')
    src,anim=procedural.generate(c)
    bodies,bind,unit=shape.morph(c,src)
    print('Baking',c['texture'],len(c['views']),'registered views',flush=True)
    images=[eyes.eyes(101,c),eyes.eyes(102,c),*skin.bake(src,c,path.parent),eyes.lids(c),procedural.mucosa()]
    raw=buffer.encode(c,src,anim,bodies,bind,unit,images)
    page=viewer(raw,c,src['ao'],unit)
    (target/'frog.glb').write_bytes(raw)
    (target/'viewer.html').write_text(page,encoding='utf-8')
    print('Built',c['label'],len(raw),'bytes',c['actions'],'SVL mm',c['svl_mm'] or '32 (display scale only)')
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('design',type=Path)
    ap.add_argument('output',type=Path)
    args=ap.parse_args()
    build(args.design,args.output)
