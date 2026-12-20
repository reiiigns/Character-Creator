"""Matched Cycles validation renders from two independently reopened Blender files."""
import bpy,sys
from mathutils import Vector
from math import sin,cos
from pathlib import Path
out=Path(sys.argv[-2]);tag=sys.argv[-1];scene=bpy.context.scene
obj=next(o for o in scene.objects if o.type=='MESH' and o.find_armature())
assert len(obj.data.shape_keys.key_blocks)==25
assert all(n.image.packed_file for n in obj.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE')
cam=scene.camera
scene.render.resolution_x=scene.render.resolution_y=512;scene.cycles.samples=10
for t,angle,scale,name in [(70,-.35,.325,'wink'),(94,.42,.315,'round'),(0,.12,1.82,'body')]:
    scene.frame_set(t)
    center=Vector((-.004,-.045,.86 if name=='body' else 1.519))
    cam.location=center+Vector((sin(angle),-cos(angle),0))*2.4
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=scale
    if name=='body':
        for o in scene.objects:
            if o.type=='LIGHT':
                o.location=Vector((o.location.x*3.5,o.location.y*3,1.25))
                o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
                o.data.energy*=10;o.data.size*=3
    scene.render.filepath=str(out/f'{tag}-{name}.png')
    bpy.ops.render.render(write_still=True)
