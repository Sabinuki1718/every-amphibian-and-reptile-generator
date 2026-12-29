"""Build a rigged, textured reptile and its offline viewer from a measured design."""
import sys
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(errors='backslashreplace')
import argparse, json
from pathlib import Path
import numpy as np
from geometry import Assembly
from scales import Atlas
from exporter import deliver

FORMS={'lizard':{'Idle','Walk','Jump','Feed'}, 'snake':{'Idle','Slither'},
       'turtle':{'Idle','Walk'}, 'crocodilian':{'Idle','Walk'}}
def check_config(cfg):
    form=cfg['form']
    if form not in FORMS:raise ValueError('Choose a supported form or add a new topology')
    cfg.setdefault('scientific','')
    cfg.setdefault('views',{})
    cfg.setdefault('actions',[])
    cfg.setdefault('plate_relief',1.)
    cfg.setdefault('tree_markings',False)
    if not cfg['label'].strip():raise ValueError('Name required')
    if cfg['views'].keys()-({'front','rear','top','side'} if form=='lizard' else {'top','side','belly'}):
        raise ValueError('Unsupported view. See references/build.md for projection axes')
    if not 0.1<=cfg['plate_relief']<=2. or not .35<=cfg['scale_spacing']<=4:
        raise ValueError('Check plate_relief (0.1 to 2) and scale_spacing (0.35 to 4)')
    if cfg['svl_mm']<=0 or cfg['ratio']<=0 or not .05<=cfg['mattness']<=1:raise ValueError('Check dimensions and roughness')
    if not all(0<=v<=255 for c in cfg['pigment'].values() for v in c):raise ValueError('Use RGB 0-255')
    actions=cfg['actions']
    if len(actions)!=len(set(actions)) or not set(actions)<=FORMS[form]:
        raise ValueError(f'{form} supports {sorted(FORMS[form])}, each at most once. Other movements require new clips.')
    if not 0<=cfg.get('toe_pad',0)<=1.5:raise ValueError('toe_pad should be 0 to 1.5')
    if cfg.get('pattern','bands') not in ('longitudinal','plain','bands','spots'):raise ValueError('Unknown pattern')
    if cfg.get('pattern')=='spots' and form=='lizard':raise ValueError('For lizard use plain with speckling')
    for k in ['head','macro']:
        if len(cfg['focus'][k])!=4 or cfg['focus'][k][-1]<=0:raise ValueError('Bad camera focus')
    s,w,h,z=np.array(cfg['profile'],float).T
    if not (np.all(np.diff(s)>0) and np.all(h>=z) and min(w)>=0 and w[0]==w[-1]==0 and h[0]==z[0] and h[-1]==z[-1]):
        raise ValueError('Check profile endpoints, order and radii')
    if form=='lizard':
        if s[0]!=70 or s[-1]!=1299:raise ValueError('Lizard profile covers stations 70 to 1299')
    else:
        if s[0]!=70 or abs(s[-1]-(570+500*cfg['ratio']))>.001:raise ValueError('Profile must cover 70..570 + 500 * ratio')
        if not 70<cfg['skull_end']<570:raise ValueError('Invalid skull span')
        if form=='snake' and (cfg.get('travel','links') not in ('links','arc') or not np.isfinite(cfg['waves']) or cfg['waves']<=0):
            raise ValueError('Use travel arc or links and a positive wave count')
        if form=='snake' and any(k in cfg for k in ('limbs','toes','leg_build')):raise ValueError('Snake uses an axial skeleton only')
        if form=='turtle' and cfg['shell']['type'] not in ('scutes','smooth'):raise ValueError('Use scutes or smooth shell type')
        for view in cfg['views']:
            if view not in cfg.get('projection',{}):raise ValueError('Add projection landmarks for '+view)
            a=np.array(cfg['projection'][view],float)
            if a.ndim!=2 or a.shape[1]!=5 or len(a)<2 or np.any(np.diff(a[:,0])<=0):raise ValueError('Invalid projection landmarks')
    if 'scale_profile' in cfg:
        d,v=np.array(cfg['scale_profile']).T
        if min(v)<=0 or np.any(np.diff(d)<=0):raise ValueError('Scale profile needs increasing stations and positive pitch')

def construct(cfg,source,quality):
    check_config(cfg)
    m=Assembly(cfg)
    atlas=Atlas(cfg,quality,source)
    if cfg['form']=='lizard':
        from body import Body
        from detail import head
        from limbs import limbs
        body=Body(cfg)
        body.setup(m)
        body.skin(atlas)
        head(m,body,atlas)
        legs=limbs(m,body,atlas)
    else:
        from forms import build
        body,legs=build(m,atlas)
    atlas.ref={}
    return m,body,atlas,legs

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('design',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--source',type=Path)
    p.add_argument('--quality',type=float,default=1.)
    a=p.parse_args()
    if not .18<=a.quality<=1.5:p.error('Texture quality must be between 0.18 and 1.5')
    cfg=json.loads(a.design.read_text(encoding='utf-8-sig'))
    m,b,atlas,legs=construct(cfg,a.source or a.design.parent,a.quality)
    a.output.mkdir(exist_ok=True,parents=True)
    deliver(a.output,m,b,atlas,legs)
