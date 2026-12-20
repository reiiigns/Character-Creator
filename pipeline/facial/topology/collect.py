"""Collect immutable geometric and rig data from the face master. Run in Blender."""
import bpy,numpy as np
from pathlib import Path
o=next(o for o in bpy.context.scene.objects if o.type=='MESH' and o.find_armature())
m=o.data
def fetch(group,attr,dim,dtype=np.float32):
    arr=np.empty((len(group),dim),dtype=dtype)
    group.foreach_get(attr,arr.ravel());return arr
p=fetch(m.vertices,'co',3)
keys=np.stack([fetch(k.data,'co',3) for k in m.shape_keys.key_blocks])
w=np.zeros((len(p),len(o.vertex_groups)),'f4')
for i,v in enumerate(m.vertices):
    for g in v.groups:w[i,g.group]=g.weight
faces=fetch(m.loops,'vertex_index',1,np.int32).flatten()
count=np.array([len(f.vertices) for f in m.polygons])
starts=np.cumsum(np.r_[0,count[:-1]])
uv=fetch(m.uv_layers.active.uv,'vector',2);norm=fetch(m.corner_normals,'vector',3)
import sys
out=Path(sys.argv[-1]).resolve()
np.savez(out/'motion.npz',p=p,keys=keys,weights=w,faces=faces,count=count,starts=starts,uv=uv,norm=norm)
print('master',p.shape,keys.shape,w.shape,count.shape)


scene=bpy.context.scene
obj=o
arm=obj.find_armature();arm.data.pose_position='POSE'
for track in list(arm.animation_data.nla_tracks):arm.animation_data.nla_tracks.remove(track)
arr=[]
for a in bpy.data.actions:
    if not a.name.startswith('TS_'):continue
    arm.animation_data.action=a;arm.animation_data.action_slot=a.slots[0]
    for frame in range(round(a.frame_range[0]),round(a.frame_range[1])+1):
        scene.frame_set(frame);bpy.context.view_layer.update()
        ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        p=np.empty((len(ev.data.vertices),3),'f4');ev.data.vertices.foreach_get('co',p.reshape(-1))
        arr.append(p)
assert len(arr)==195
np.save(out/'positions.npy',np.asarray(arr))
print('motion',len(arr))
