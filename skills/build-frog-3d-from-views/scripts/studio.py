"""Run in Blender background mode, with -- <build folder> [--preview] [--frame N]."""
from pathlib import Path
from mathutils import Vector
import argparse,bpy,json,sys,math,struct
from math import sin,cos,radians
p=argparse.ArgumentParser()
p.add_argument('folder',type=Path)
p.add_argument('--preview',action='store_true')
p.add_argument('--frame',type=int,default=1)
p.add_argument('--az',type=float,default=56.)
p.add_argument('--el',type=float,default=17.)
p.add_argument('--samples',type=int,default=12)
p.add_argument('--width',type=int,default=1440)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
folder=a.folder.resolve();model=folder/'frog.glb'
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
s.view_settings.exposure=1.48
s.world=bpy.data.worlds.new('Sky');s.world.use_nodes=True
w=s.world.node_tree.nodes.get('Background');w.inputs[0].default_value=(.76,.86,1,1);w.inputs[1].default_value=.31
bpy.ops.import_scene.gltf(filepath=str(model),disable_bone_shape=True,merge_vertices=True,import_pack_images=True)
rig=next(o for o in s.objects if o.type=='ARMATURE')
rig.data.display_type='STICK'
for me in bpy.data.meshes:
    for m in me.materials:
        if m is None or not m.use_nodes:continue
        tree=m.node_tree
        pbs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        if m.name=='Skin':
            pbs.inputs['Subsurface Weight'].default_value=.068
            pbs.inputs['Subsurface Scale'].default_value=.0035*L
            pbs.inputs['Coat IOR'].default_value=1.445
        tex=next((n for n in tree.nodes if n.type=='TEX_IMAGE' and n.image.colorspace_settings.name=='sRGB'),None)
        if tex:tree.nodes.active=tex
for im in bpy.data.images:
    if im.source=='FILE':
        if not im.packed_file:im.pack()
        im.filepath_raw='//textures/'+im.name+'.png'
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
bs.inputs['Base Color'].default_value=(.83,.814,.79,1);bs.inputs['Roughness'].default_value=.79
floor.materials.append(mat)
if a.el<0:ground.hide_render=True
for name,loc,dims,energy,tone in [
 ('Window',(-.92,-.25,1.65),(1.03,.48),2.6,(1,.93,.84)),
 ('Fill',(1.07,0,1.13),(.58,.77),.91,(.88,.94,1)),
 ('Rim',(.27,1.8,1.1),(1.08,.22),2.22,(1,.98,.93)),
 ('Muzzle',(-.49,-1,.35),(.58,.3),.29,(1,.97,.89)),
 ('Reflection',(1.13,-.47,1.19),(.22,.78),1.1,(.89,.92,1)),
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
skin=next(o for o in rig.children if 'Skin' in o.name)
wide=max(1.45,1.21*max(skin.dimensions)/L)
if abs(a.el)>52:wide*=1.56
ca.ortho_scale=L*wide
center=Vector((0,0,.205*L));camFollow.location=center
def loc(ob,t,v):
    ob.location=v;ob.keyframe_insert(data_path='location',frame=t)
if g.get('animations'):
    ad=rig.animation_data
    labels={a['name']:a['extras'] for a in g['animations']}
    clips={name:bpy.data.actions[name] for name in labels}
    for act in clips.values():act.use_fake_user=True
    ad.action=None
    for track in list(ad.nla_tracks):ad.nla_tracks.remove(track)
    track=ad.nla_tracks.new();track.name='Sequence'
    start=1;offset=0.
    for key in ['Walk','Jump','Feed','Idle']:
        if key not in labels:continue
        act=clips[key]
        strip=track.strips.new(key,start,act)
        strip.action_slot=act.slots[0]
        strip.extrapolation='NOTHING';strip.blend_type='REPLACE'
        loc(origin,start+.001,(0,-offset,0))
        s.timeline_markers.new(key,frame=start)
        offset+=labels[key]['distance_mm']*.001
        start=int(round(strip.frame_end))
    s.frame_end=start-1
    for fc in origin.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
    for strip in track.strips:
        def ease(t,b,c):
            u=min(1,max(0,(t-b)/(c-b)));return u*u*(3-2*u)
        for frame in range(round(strip.frame_start),round(strip.frame_end)):
            s.frame_set(frame)
            v=rig.matrix_world@rig.pose.bones['Anchor'].head
            t=(frame-strip.frame_start)/s.render.fps
            air=ease(t,.04,.63)*(1-ease(t,1.18,1.92)) if strip.action.name=='Jump' else 0.
            feed=ease(t,0,.31)*(1-ease(t,1.65,2.58)) if strip.action.name=='Feed' else 0.
            loc(follow,frame,v)
            loc(camFollow,frame,v+center+Vector((0,.33*air-.38*feed,.395*air+.036*feed))*L)
            ca.ortho_scale=wide*L*(1.+1.17*air+.6*feed+.14*(strip.action.name=='Walk'))
            ca.keyframe_insert(data_path='ortho_scale',frame=frame)
else:s.frame_end=1
s.frame_set(1)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=rig
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.overlay.show_overlays=False;sp.clip_start=.001*L;sp.clip_end=120*L
        sp.shading.type='MATERIAL';sp.shading.use_scene_world=False;sp.shading.use_scene_lights=False
        sp.region_3d.view_distance=3*L;sp.region_3d.view_location=center
        sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion();sp.region_3d.view_perspective='CAMERA'
bpy.context.preferences.filepaths.save_version=0
s.render.filepath='//frames/frog_'
bl=folder/'frog.blend'
if bl.exists():raise FileExistsError(bl)
bpy.ops.wm.save_as_mainfile(filepath=str(bl),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(bl))
s=bpy.context.scene
assert all(im.packed_file and im.size[0] for im in bpy.data.images if im.source=='FILE')
assert len([o for o in s.objects if o.type=='ARMATURE'])==1
if a.preview:
    s.frame_set(a.frame)
    s.render.filepath=str(folder/'preview.png');s.render.image_settings.file_format='PNG'
    bpy.ops.render.render(write_still=True)
print('Reloaded',bl,'frames',s.frame_end,'bones',len(next(o for o in s.objects if o.type=='ARMATURE').data.bones))
