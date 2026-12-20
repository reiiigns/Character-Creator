"""Blender worker for one rigged, textured character in metre units."""
from collections import Counter
from pathlib import Path
import json
import re
import subprocess
import sys

import bpy
import numpy as np

scene = bpy.context.scene
stage, python, stem = sys.argv[-3:]
stage = Path(stage)
settings = {}
mesh_obj, = [o for o in scene.objects if o.type == 'MESH' and o.find_armature()]
arm = mesh_obj.find_armature()
mesh = mesh_obj.data
uv_layer = mesh.uv_layers.active
if not uv_layer or mesh.uv_layers[0] != uv_layer:
    raise ValueError('The character needs its game UVs active in the first UV set.')
if not mesh.shape_keys or len(mesh.shape_keys.key_blocks) < 2:
    raise ValueError('Author at least one facial shape key before the facial review build.')


def texture_nodes(material):
    """Match the baked Blender glTF PBR setup by socket, independent of image name."""
    shader, = [node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED']

    def upstream(node, socket):
        link, = node.inputs[socket].links
        return link.from_node

    normal_map = upstream(shader, 'Normal')
    roughness = upstream(shader, 'Roughness')
    metallic = upstream(shader, 'Metallic')
    if normal_map.type != 'NORMAL_MAP' or roughness != metallic or roughness.type != 'SEPARATE_COLOR':
        raise ValueError('Expected the shared roughness/metallic texture and a tangent-space normal map.')
    mapped = {'base': upstream(shader, 'Base Color'),
              'mr': upstream(roughness, 'Color'), 'normal': upstream(normal_map, 'Color')}
    if any(node.type != 'TEX_IMAGE' or not node.image for node in mapped.values()):
        raise ValueError('Base, metallic-roughness and normal maps must be embedded image textures.')
    return mapped


def flat_properties(material):
    """Represent simple opaque oral materials in shared PBR swatches."""
    shader, = [node for node in material.node_tree.nodes if node.type == 'BSDF_PRINCIPLED']
    if any(socket.is_linked for socket in shader.inputs):
        raise ValueError(f'{material.name} has a textured input. Bake that surface into the character atlas first.')
    if shader.inputs['Alpha'].default_value != 1 or shader.inputs['Emission Strength'].default_value:
        raise ValueError(f'{material.name} needs a dedicated bake for transparency or emission.')
    return dict(name=material.name, base=list(shader.inputs['Base Color'].default_value[:3]),
                roughness=shader.inputs['Roughness'].default_value, metallic=shader.inputs['Metallic'].default_value)


def fit_polygon_to_swatch(poly, rect):
    """Per-face planar coordinates with real UV area. All faces in a flat region may overlap."""
    normal = poly.normal
    if normal.length < 1e-8:
        raise ValueError(f'Degenerate face {poly.index} in facial insert.')
    axis_x = normal.orthogonal().normalized()
    axis_y = normal.cross(axis_x)
    uv = np.array([(mesh.vertices[i].co.dot(axis_x), mesh.vertices[i].co.dot(axis_y)) for i in poly.vertices])
    center = (uv.max(0) + uv.min(0)) / 2
    x, y, radius = rect
    uv = (uv - center) * (radius / np.ptp(uv, axis=0).max()) + [x, y]
    for loop, (u, v) in zip(poly.loop_indices, uv):
        uv_layer.uv[loop].vector = (u / 2048, 1 - v / 2048)


def pack_materials():
    textures = texture_nodes(mesh.materials[0])
    for role, node in textures.items():
        if tuple(node.image.size) != (2048, 2048) or not node.image.packed_file:
            raise ValueError(f'Expected a packed 2048 square texture for {role}.')
        (stage / f'input-{role}.png').write_bytes(node.image.packed_file.data)
    extras = [flat_properties(m) for m in list(mesh.materials)[1:]]
    if not extras:
        return []
    uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
    uv_layer.uv.foreach_get('vector', uv)
    uv = uv.reshape(-1, 2)
    uv[:, 1] = 1 - uv[:, 1]
    mesh.calc_loop_triangles()
    base_triangles = np.array([tuple(t.loops) for t in mesh.loop_triangles if t.material_index == 0])
    np.save(stage / 'occupied.npy', uv[base_triangles])
    (stage / 'swatches.json').write_text(json.dumps(extras), encoding='utf-8')
    subprocess.run([python, str(Path(__file__).with_name('pack_maps.py')), str(stage)], check=True)
    patches = json.loads((stage / 'patches.json').read_text(encoding='utf-8'))
    for poly in mesh.polygons:
        if poly.material_index:
            fit_polygon_to_swatch(poly, patches[poly.material_index - 1])
            poly.material_index = 0
    for i in reversed(range(1, len(mesh.materials))):
        mesh.materials.pop(index=i)
    for role, node in textures.items():
        colorspace = node.image.colorspace_settings.name
        image = bpy.data.images.load(str(stage / f'{role}.png'), check_existing=False)
        image.colorspace_settings.name = colorspace
        image.pack()
        image.filepath_raw = '//' + role + '.png'
        node.image = image
    mesh.update()
    return patches


def restore_timing():
    """Correct the original 24 fps clips after the mouth build switched the scene to 30 fps."""
    frame_rates = set()
    body_actions = set()
    for action in bpy.data.actions:
        match = re.fullmatch(r'TS_.+_([0-9.]+)s', action.name)
        if match:
            frame_rates.add(round((action.frame_range[1] - action.frame_range[0]) / float(match[1]), 4))
            body_actions.add(action.name)
    if len(frame_rates) > 1:
        raise ValueError('Conflicting action frame rates. Resolve clip timing before export.')
    fps = scene.render.fps / scene.render.fps_base
    if not frame_rates or abs(next(iter(frame_rates)) - fps) < 1e-3:
        return
    rate = next(iter(frame_rates))
    if rate != 24 or fps != 30 or set(a.name for a in bpy.data.actions) - body_actions != {'Jaw Articulation Preview'}:
        raise ValueError('Clip durations diverge from the scene rate. Check the action timing before export.')
    # Restore the imported body cadence, preserving the seconds of the authored preview.
    jaw = bpy.data.actions['Jaw Articulation Preview']
    for layer in jaw.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        for point in (key.co, key.handle_left, key.handle_right):
                            point.x = (point.x - 1) * rate / fps
                    curve.update()
    scene.render.fps = 24
    settings['timing_fix'] = 'Restored 24 fps body timing and kept the two-second jaw preview.'


settings['atlas_patches_px'] = pack_materials()
restore_timing()
counts = Counter(len(poly.vertices) for poly in mesh.polygons)
settings['editable_faces'] = dict(triangles=counts[3], quads=counts[4],
                                  ngons=sum(n for size,n in counts.items() if size > 4))
settings['shape_keys'] = [key.name for key in list(mesh.shape_keys.key_blocks)[1:]]
settings['bones'] = len(arm.data.bones)
settings['weighted_bones'] = len({mesh_obj.vertex_groups[g.group].name for v in mesh.vertices
                                  for g in v.groups if g.weight > 0 and mesh_obj.vertex_groups[g.group].name in arm.data.bones})
settings['fps'] = scene.render.fps / scene.render.fps_base
scene.frame_set(0)
arm.data.pose_position = 'POSE'
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
for obj in (mesh_obj,arm):
    obj.select_set(True)
bpy.context.view_layer.objects.active = mesh_obj
bpy.context.preferences.filepaths.save_version = 0
asset = stage / (stem + '.glb')
if 'FINISHED' not in bpy.ops.export_scene.gltf(
        filepath=str(asset), export_format='GLB', use_selection=True, export_skins=True,
        export_morph=True, export_animations=True, export_animation_mode='ACTIONS',
        export_anim_single_armature=True, export_force_sampling=True,
        export_rest_position_armature=True, export_frame_range=False, export_yup=True):
    raise RuntimeError('Blender export failed.')
arm.data.pose_position = 'REST'
bpy.ops.wm.save_as_mainfile(filepath=str(stage / (stem + '.blend')))
(stage / 'source.json').write_text(json.dumps(settings, indent=2),encoding='utf-8')
