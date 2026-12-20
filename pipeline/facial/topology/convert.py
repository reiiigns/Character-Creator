"""Make an editable, motion-equivalent Blender copy with guarded triangle pairs."""
import bpy,sys,numpy as np,json
from collections import Counter,defaultdict
from pathlib import Path
root=Path(sys.argv[-1]).resolve()
scene=bpy.context.scene
obj=next(o for o in scene.objects if o.type=='MESH' and o.find_armature());arm=obj.find_armature()
old=obj.data
names=[g.name for g in obj.vertex_groups]
D=np.load(root/'motion.npz');C=np.load(root/'candidates.npz')
p,keys,weights,f,counts,starts,uv,norm=[D[s] for s in ['p','keys','weights','faces','count','starts','uv','norm']]
motion=C['motion']
chosen=np.load(root/'accepted.npy')
ring=C['ring'][chosen];pairs=C['fids'][chosen]
protect=np.load(root/'protect.npy')
# Keep the original lip/eye islands, skinning records and high-incidence source junctions exactly as authored.
vm=np.where(np.isin(motion,protect),np.arange(len(p)),motion)
assert len(np.unique(pairs))==2*len(pairs) and not np.isin(motion[f[ring]],protect).any()
remaining=[np.arange(s,s+n) for i,(s,n) in enumerate(zip(starts,counts))]
active=np.ones(len(counts),bool);active[pairs.flatten()]=False
remaining=[l for i,l in enumerate(remaining) if active[i]]
allloops=remaining+list(ring)
loops=np.concatenate(allloops)
used=np.unique(vm[f[loops]])
remap=np.full(len(p),-1);remap[used]=np.arange(len(used))
triangles=[remap[vm[f[l]]].tolist() for l in allloops]
assert all(len(set(face))==len(face) for face in triangles)
mesh=bpy.data.meshes.new('Editable paired surface | protected orbital and lip geometry')
mesh.from_pydata(p[used].tolist(),[],triangles);mesh.update()
assert not mesh.validate(verbose=True)
mesh.materials.append(old.materials[0])
mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
layer=mesh.uv_layers.new(name=old.uv_layers.active.name)
layer.uv.foreach_set('vector',uv[loops].ravel())
mesh.normals_split_custom_set(norm[loops].tolist())
# Verify Blender triangulates every quad down its original diagonal.
def trace(m,loop_id):
    m.calc_loop_triangles()
    return Counter(tuple(sorted(loop_id[list(t.loops)])) for t in m.loop_triangles)
origin=trace(old,vm[f]);dest=trace(mesh,vm[f[loops]])
print('new triangulation changes',sum((origin-dest).values()))
assert origin==dest
before=old.shape_keys.animation_data
oldaction=before.action
jaw=bpy.data.actions['Jaw Articulation Preview']
keynames=[k.name for k in old.shape_keys.key_blocks]
kinds=Counter(len(face) for face in triangles)
obj.data=mesh
for g in names:obj.vertex_groups.new(name=g)
groups=defaultdict(list)
for vi,g in np.argwhere(weights[used]>0):
    groups[g,float(weights[used[vi],g])].append(int(vi))
for (j,w),ids in groups.items():obj.vertex_groups[j].add(ids,w,'REPLACE')
for ni,kname in enumerate(keynames):
    key=obj.shape_key_add(name=kname,from_mix=False)
    key.data.foreach_set('co',keys[ni,used].ravel())
anim=mesh.shape_keys.animation_data_create()
anim.action=oldaction;anim.action_slot=oldaction.slots[0]
track=anim.nla_tracks.new();track.name=jaw.name;track.mute=True
track.strips.new(jaw.name,0,jaw)
bpy.context.view_layer.update()
print('counts',kinds,'vertex',len(used))
scene.frame_set(0)
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);arm.select_set(True)
bpy.context.view_layer.objects.active=obj
arm.data.pose_position='POSE';bpy.context.view_layer.update()
out=root/'candidate';out.mkdir(exist_ok=True)
stem='Character-Partial-Quads'
info=json.loads((root/'counts.json').read_text())
assert kinds[3]==info['triangles_in_master'] and kinds[4]==info['total_quads']
(out/'counts.json').write_text(json.dumps(info,indent=2))

result=bpy.ops.export_scene.gltf(filepath=str(out/(stem+'.glb')),export_format='GLB',use_selection=True,export_skins=True,
    export_morph=True,export_animations=True,export_animation_mode='ACTIONS',export_anim_single_armature=True,export_force_sampling=True,
    export_rest_position_armature=True,export_frame_range=False,export_yup=True)
assert 'FINISHED' in result
arm.data.pose_position='REST';scene.frame_set(0)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/(stem+'.blend')))
print('DONE')
