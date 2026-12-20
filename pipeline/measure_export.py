"""Blender round-trip checks on exported, skinned motion. Never change the input files."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

asset = Path(sys.argv[-1])
scene = bpy.context.scene
mesh, = [o for o in scene.objects if o.type == 'MESH' and o.find_armature()]
images = [n.image for n in mesh.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE']
if len(images) != 3 or not all(i.packed_file and tuple(i.size) == (2048, 2048) for i in images):
    raise ValueError('The saved Blender file must reopen with all three 2K maps packed.')
if len(mesh.data.materials) != 1:
    raise ValueError('Blender material slots were not consolidated.')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(asset), disable_bone_shape=True)
scene = bpy.context.scene
mesh, = [o for o in scene.objects if o.type == 'MESH']
arm = mesh.find_armature()


def evaluated_positions():
    bpy.context.view_layer.update()
    obj = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    p = np.empty(len(obj.data.vertices)*3, dtype=np.float32)
    obj.data.vertices.foreach_get('co',p)
    world = np.asarray(obj.matrix_world)
    return p.reshape(-1,3) @ world[:3,:3].T + world[:3,3]


arm.data.pose_position = 'REST'
rest = evaluated_positions()
height = float(np.ptp(rest[:,2]))
boots = rest[:,2] < rest[:,2].min() + .075*height
edges = np.array([tuple(edge.vertices) for edge in mesh.data.edges])
length = np.linalg.norm(rest[edges[:,0]]-rest[edges[:,1]], axis=1)
# Select hand regions by wrist ancestry. This works for narrow A-poses as well as T-poses.
wrists = [bone for bone in arm.data.bones if len(bone.children)==5 and
          all(len(child.children_recursive)==2 for child in bone.children)]
hand_names = {joint.name for wrist in wrists for joint in [wrist,*wrist.children_recursive]}
hand_weight = np.array([sum(g.weight for g in v.groups if mesh.vertex_groups[g.group].name in hand_names)
                        for v in mesh.data.vertices])
use = (length>.001) & (hand_weight[edges].min(axis=1) > .5)
hand = edges[use]
metrics = {'height_m':round(height,5), 'rest_floor_mm':round(float(rest[:,2].min())*1000,3),
           'finger_bones':len(hand_names)-len(wrists), 'samples':{}}
arm.data.pose_position = 'POSE'
if arm.animation_data:
    for track in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(track)
    for action in bpy.data.actions:
        if not action.name.startswith('TS_'):
            continue
        arm.animation_data.action=action
        if action.slots:
            arm.animation_data.action_slot=action.slots[0]
        floor = []
        stretch = []
        for frame in range(round(action.frame_range[0]),round(action.frame_range[1])+1):
            scene.frame_set(frame)
            p = evaluated_positions()
            if not np.isfinite(p).all():
                raise ValueError(f'Invalid deformation in {action.name} at frame {frame}.')
            floor.append(float(p[boots,2].min())*1000)
            if len(hand):
                lengths = np.linalg.norm(p[hand[:,0]]-p[hand[:,1]],axis=1)
                stretch.append(float(np.quantile(lengths / length[use],.99)))
        metrics['samples'][action.name] = dict(frames=len(floor),
            lowest_boot_range_mm=[round(min(floor),2),round(max(floor),2)],
            max_hand_p99=round(max(stretch),4) if stretch else None)
(asset.parent/'motions.json').write_text(json.dumps(metrics,indent=2),encoding='utf-8')
