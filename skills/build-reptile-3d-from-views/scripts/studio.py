"""Run in Blender background mode, with -- <build folder> [--preview] [--frame N]."""
import sys
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(errors='backslashreplace')
from pathlib import Path
from mathutils import Vector
import argparse,bpy,json,sys,math,struct
from math import sin,cos,radians
p=argparse.ArgumentParser()
p.add_argument('folder',type=Path)
p.add_argument('--variant',help='Select one embedded material variant by its display name')
p.add_argument('--save',action='store_true')
p.add_argument('--shots',default='')
p.add_argument('--preview',action='store_true')
p.add_argument('--frame',type=int,default=1)
p.add_argument('--az',type=float,default=56.)
p.add_argument('--el',type=float,default=17.)
p.add_argument('--samples',type=int,default=12)
p.add_argument('--width',type=int,default=1440)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
folder=a.folder.resolve();model=folder/'reptile.glb'
with model.open('rb') as fl:
    fl.seek(12);n,tag=struct.unpack('<II',fl.read(8))
    g=json.loads(fl.read(n))
extras=g['scenes'][0]['extras']
L=extras['svl_mm']*.001
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;s.render.fps=60;s.render.fps_base=1.
s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
s.render.engine='CYCLES';s.cycles.samples=a.samples;s.cycles.use_denoising=True
s.render.resolution_x=a.width;s.render.resolution_y=round(a.width*2/3);s.render.resolution_percentage=100
s.render.film_transparent=False;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=1.43
s.world=bpy.data.worlds.new('Sky');s.world.use_nodes=True
w=s.world.node_tree.nodes.get('Background');w.inputs[0].default_value=(.884,.927,1,1);w.inputs[1].default_value=.265
env=s.world.node_tree
path=env.nodes.new('ShaderNodeLightPath');path.location=(-684,162)
tone=env.nodes.new('ShaderNodeMapRange');tone.location=(-398,170)
tone.inputs['To Min'].default_value=.124
tone.inputs['To Max'].default_value=.086
env.links.new(path.outputs['Is Glossy Ray'],tone.inputs[0])
env.links.new(tone.outputs[0],w.inputs[1])
# Bake just the chosen palette. Transfer material animation to the NLA timeline.
from tempfile import TemporaryDirectory
import shutil
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from package_glb import PTR,VAR,select_variant,tint_slot
select_variant(g,a.variant)
tints={}
active=set()
for mesh in g['meshes']:
    for prim in mesh['primitives']:
        active.add(prim['material'])
        prim.get('extensions',{}).pop(VAR,None)
        if prim.get('extensions')=={}:prim.pop('extensions')
material_props={g['materials'][i]['name']:g['materials'][i] for i in active}
def samples(stream,idx,fmt):
    attr=g['accessors'][idx]
    v=g['bufferViews'][attr['bufferView']]
    if attr['componentType']!=5126 or 'byteStride' in v:raise ValueError('Expected packed float keyframes')
    stream.seek(n+28+v.get('byteOffset',0)+attr.get('byteOffset',0))
    return list(struct.iter_unpack(fmt,stream.read(attr['count']*struct.calcsize(fmt))))
with model.open('rb') as stream:
    for clip in g.get('animations',[]):
        tracks=[]
        for ch in clip['channels']:
            if ch['target']['path']!='pointer':
                tracks.append(ch)
                continue
            mid=tint_slot(ch['target'])
            if mid not in active:continue
            mat=g['materials'][mid]
            sampler=clip['samplers'][ch['sampler']]
            times=samples(stream,sampler['input'],'<f')
            factors=samples(stream,sampler['output'],'<4f')
            if len(times)!=len(factors):raise ValueError('Mismatched tint track')
            tints.setdefault(clip['name'],[]).append((mat['name'],times,factors))
            mat['pbrMetallicRoughness']['baseColorFactor']=[1,1,1,1]
        used=sorted({c['sampler'] for c in tracks})
        clip['samplers']=[clip['samplers'][j] for j in used]
        for ch in tracks:ch['sampler']=used.index(ch['sampler'])
        clip['channels']=tracks
def import_model(path):
    bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True,merge_vertices=True,import_pack_images=True)
if {VAR,PTR}.intersection(g.get('extensionsUsed',[])):
    g.get('extensions',{}).pop(VAR,None)
    if g.get('extensions')=={}:g.pop('extensions')
    for key in ('extensionsUsed','extensionsRequired'):
        if key in g:
            g[key]=[e for e in g[key] if e not in (VAR,PTR)]
            if not g[key]:g.pop(key)
    header=json.dumps(g,ensure_ascii=False,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    with TemporaryDirectory(dir=folder) as tmp:
        selected=Path(tmp)/'selected.glb'
        with selected.open('wb') as out,model.open('rb') as stream:
            out.write(struct.pack('<5I',0x46546C67,2,model.stat().st_size+len(header)-n,len(header),0x4e4f534a))
            out.write(header)
            stream.seek(20+n)
            shutil.copyfileobj(stream,out)
        import_model(selected)
else:import_model(model)
rig=next(o for o in s.objects if o.type=='ARMATURE')
rig.data.display_type='STICK'
skin_tex=next((g['materials'][i]['pbrMetallicRoughness'].get('baseColorTexture') for i in sorted(active)
               if 'normalTexture' in g['materials'][i]),None)
for me in bpy.data.meshes:
    for m in me.materials:
        if m is None or not m.use_nodes:continue
        tree=m.node_tree
        pbs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        prop=material_props.get(m.name,{})
        if 'normalTexture' in prop and prop['pbrMetallicRoughness'].get('baseColorTexture')==skin_tex:
            scattering=prop.get('extras',{}).get('scattering',.016)
            pbs.inputs['Subsurface Weight'].default_value=scattering
            pbs.inputs['Subsurface Scale'].default_value=(.0058 if scattering>.1 else .0035)*L
            pbs.inputs['Coat IOR'].default_value=1.445
        tex=next((n for n in tree.nodes if n.type=='TEX_IMAGE' and n.image.colorspace_settings.name=='sRGB'),None)
        if tex:tree.nodes.active=tex
for im in bpy.data.images:
    if im.source=='FILE':
        if not im.packed_file:im.pack()
        im.filepath_raw='//textures/'+im.name+('.jpg' if im.file_format=='JPEG' else '.png')
def new(name,data=None):
    ob=bpy.data.objects.new(name,data);s.collection.objects.link(ob);ob.empty_display_size=.08*L;ob.hide_set(True)
    return ob
origin=new('Action origin');rig.parent=origin
follow=new('Lighting follow');camFollow=new('Camera follow')
s.frame_start=1;s.frame_end=1
s.sync_mode='FRAME_DROP'
# Ground and studio are native scene objects only.
floor=bpy.data.meshes.new('Surface')
floor.from_pydata([(x*L,y*L,-.00055*L) for x,y in [(-100,-100),(100,-100),(100,100),(-100,100)]],[],[(0,1,2,3)])
ground=new('Surface',floor)
mat=bpy.data.materials.new('Warm stone');mat.use_nodes=True
bs=mat.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.945,.924,.883,1);bs.inputs['Roughness'].default_value=.79
bs.inputs['Emission Color'].default_value=(.965,.946,.925,1)
bs.inputs['Emission Strength'].default_value=.006
floor.materials.append(mat)
if a.el<0:ground.hide_render=True
for name,loc,dims,energy,tone in [
 ('Catchlight',(1.325,-1.01,.857),(.455,.308),.49,(.89,.946,1)),
 ('Catchlight strip',(.563,-1.55,.654),(.115,.303),.10,(.90,.98,1)),
 ('Window',(-.91,-.21,1.75),(.9,.41),2.53,(1,.93,.84)),
 ('Fill',(1.07,0,1.13),(.54,.71),.56,(.88,.94,1)),
 ('Rim',(.27,1.54,1.19),(1.16,.195),4.0,(1,.98,.93)),
 ('Muzzle',(-.49,-1,.35),(.58,.3),.29,(1,.97,.89)),
 ('Reflection',(.31,-1.45,1.09),(.24,.76),3.58,(.89,.92,1)),
 ('Strip',(-1.4,1.56,1.01),(1.36,.14),1.22,(.95,.98,1))]:
    light=bpy.data.lights.new(name,'AREA');light.shape='RECTANGLE'
    light.energy=energy*L**2;light.color=tone;light.size,light.size_y=[x*L for x in dims]
    ob=new(name,light);ob.parent=follow;ob.location=Vector(loc)*L
    ob.rotation_euler=(Vector((0,-.1,.21))*L-ob.location).to_track_quat('-Z','Y').to_euler()
ca=bpy.data.cameras.new('Portrait');cam=new('Portrait',ca);cam.parent=camFollow;s.camera=cam
az,el=radians(a.az),radians(a.el);di=Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
cam.location=di*L*4.;cam.rotation_euler=(-di).to_track_quat('-Z','Y').to_euler()
ca.type='ORTHO';ca.clip_start=L*.001;ca.clip_end=120*L
s.frame_set(1)
import numpy as np
try:
    cp=bpy.context.preferences.addons['cycles'].preferences
    cp.compute_device_type='OPTIX';cp.get_devices()
    for d in cp.devices:d.use=d.type=='OPTIX'
    if any(d.use for d in cp.devices):s.cycles.device='GPU'
except Exception as err:print('Cycles CPU',err)
def picture(az,el,s0,s1,ratio=1.72):
    az,el=radians(az),radians(el);di=Vector((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    cam.location=di*L*7.;cam.rotation_euler=(-di).to_track_quat('-Z','Y').to_euler()
    rot=np.array(cam.rotation_euler.to_matrix())
    s.render.resolution_y=round(s.render.resolution_x/ratio)
    pts=[]
    bpy.context.view_layer.update()
    for ob in rig.children:
        if ob.type!='MESH' or ob.name.startswith('Ant'):continue
        me=ob.data
        p=np.zeros(len(me.vertices)*3,'f');me.vertices.foreach_get('co',p)
        M=np.array(ob.matrix_world)
        p=p.reshape(-1,3)@M[:3,:3].T+M[:3,3]
        mask=(p[:,1]>L*(s0-350)/500)&(p[:,1]<L*(s1-350)/500)
        if mask.any():pts.append(p[mask])
    if not pts:raise ValueError('No geometry in the shot range')
    r=np.concatenate(pts)@rot
    mi=r.min(0);ma=r.max(0);span=ma-mi;center=(ma+mi)*.5
    camFollow.location=Vector(rot@center)
    ca.ortho_scale=1.155*max(span[0],span[1]*ratio)
    ground.hide_render=el<0
    print('Framing',camFollow.location,ca.ortho_scale)
s.render.image_settings.file_format='PNG'
for shot in (x for x in a.shots.split(',') if x):
    name,angle,lift,lo,hi,ratio=shot.split(':')
    if not name.replace('_','').replace('-','').isalnum():raise ValueError('Invalid shot name')
    s.frame_set(a.frame)
    picture(*[float(v) for v in [angle,lift,lo,hi,ratio]])
    for tag in ('head','macro','clay'):
        if name.startswith(tag):
            x,y,z,span=extras['focus']['head' if tag=='head' else 'macro']
            camFollow.location=Vector((y,x-350,z))*L/500
            if extras['form']=='snake':
                bone=rig.pose.bones['Head' if tag=='head' else 'Spine.04']
                pivot=rig.matrix_world@bone.matrix@bone.bone.matrix_local.inverted()@rig.matrix_world.inverted()
                camFollow.location=pivot@camFollow.location
            ca.ortho_scale=span*L/500
    if name.startswith('clay'):

        clay=bpy.data.materials.new('Sculpting clay');clay.use_nodes=True
        mat=clay.node_tree.nodes.get('Principled BSDF')
        mat.inputs['Base Color'].default_value=(.4,.371,.32,1)
        mat.inputs['Roughness'].default_value=.38
        bpy.context.view_layer.material_override=clay
    s.frame_set(a.frame)
    s.render.filepath=str(folder/(name+'.png'));bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.material_override=None


if a.save:
    s.frame_set(1)
    picture(a.az,a.el,-300,3000,1.83)
    width=ca.ortho_scale
    center=camFollow.location.copy()
    s.name=g['scenes'][0]['name']
    if a.variant:rig['morph']=a.variant
    rig['scientific_name']=extras['species']
    rig['svl_mm']=extras['svl_mm']
    rig['tail_mm']=extras['tail_mm']
    rig['scale_count']=sum(extras.get('individual_scales',{}).values())
    if g.get('animations'):
        def loc(ob,t,v):
            ob.location=v
            ob.keyframe_insert(data_path='location',frame=t)
        ad=rig.animation_data
        labels={act['name']:act['extras'] for act in g['animations']}
        clips={key:bpy.data.actions[key] for key in labels}
        for act in clips.values():act.use_fake_user=True
        ad.action=None
        for track in list(ad.nla_tracks):ad.nla_tracks.remove(track)
        track=ad.nla_tracks.new();track.name='Behaviour'
        start=1;offset=0.
        modifiers={}
        for key in dict.fromkeys(['Idle','Walk','Slither','Jump','Feed',*labels]):
            if key not in labels:continue
            act=clips[key]
            strip=track.strips.new(key,start,act)
            strip.action_slot=act.slots[0]
            strip.extrapolation='NOTHING';strip.blend_type='REPLACE'
            loc(origin,start,(0,-offset,0))
            s.timeline_markers.new(key,frame=start)
            for name,times,values in tints.get(key,[]):
                nt=bpy.data.materials[name].node_tree
                if name not in modifiers:
                    surface=next(node for node in nt.nodes if node.type=='BSDF_PRINCIPLED')
                    dest=surface.inputs['Base Color']
                    mix=nt.nodes.new('ShaderNodeMixRGB')
                    mix.label='Dynamic pigment'
                    mix.location=(surface.location.x-250,surface.location.y+180)
                    mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1.
                    if dest.links:nt.links.new(dest.links[0].from_socket,mix.inputs[1])
                    else:mix.inputs[1].default_value=dest.default_value
                    nt.links.new(mix.outputs[0],dest)
                    modifiers[name]=mix.inputs[2]
                socket=modifiers[name]
                for (t,),color in zip(times,values):
                    socket.default_value=color
                    socket.keyframe_insert(data_path='default_value',frame=start+t*s.render.fps)
            offset+=labels[key]['distance_mm']*.001
            start=int(round(strip.frame_end))
        s.frame_end=start-1
        for fc in origin.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
        for strip in track.strips:
            for frame_i in range(round(strip.frame_start),round(strip.frame_end)):
                s.frame_set(frame_i)
                v=rig.matrix_world@rig.pose.bones['Root'].head
                t=(frame_i-strip.frame_start)/s.render.fps
                def ramp(a,b):
                    x=max(0,min(1,(t-a)/(b-a)))
                    return x*x*(3-2*x)
                air=ramp(.22,.49)*ramp(1.1,.695) if strip.action.name=='Jump' else 0.
                reach=ramp(.09,.88)*ramp(2.36,1.65) if strip.action.name=='Feed' else 0.
                loc(follow,frame_i,v)
                loc(camFollow,frame_i,v+center+Vector((0,-.036*reach,.115*air-.023*reach))*L)
                ca.ortho_scale=width*(1.+.173*air+.137*reach)
                ca.keyframe_insert(data_path='ortho_scale',frame=frame_i)
    s.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=rig
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.overlay.show_overlays=False;sp.clip_start=.001*L;sp.clip_end=120*L
            sp.shading.type='MATERIAL';sp.shading.use_scene_world=False;sp.shading.use_scene_lights=False
            sp.region_3d.view_distance=4*L;sp.region_3d.view_location=center
            sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_perspective='CAMERA'
    s.render.filepath='//frames/Reptile_'
    bpy.context.preferences.filepaths.save_version=0
    f=folder/'reptile.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(f),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(f))
    s=bpy.context.scene
    assert all(im.packed_file for im in bpy.data.images if im.source=='FILE')
    assert set(m.name for m in s.timeline_markers)=={clip['name'] for clip in g.get('animations',[])}
    for key,parts in tints.items():
        for name,times,values in parts:
            mid=min(range(len(values)),key=lambda i:sum(values[i][:3]))
            frame=s.timeline_markers[key].frame+times[mid][0]*s.render.fps
            s.frame_set(round(frame))
            node=next(x for x in bpy.data.materials[name].node_tree.nodes if x.label=='Dynamic pigment')
            assert max(abs(v-w) for v,w in zip(node.inputs[2].default_value,values[mid]))<.02, name
            print('Verified animated pigment',name)
    s.frame_set(1)
    print('Opened',s.name,len(s.objects),'objects',s.frame_end,'frames')
    if a.preview:
        s.frame_set(1)
        s.render.filepath=str(folder/'preview.png');bpy.ops.render.render(write_still=True)
