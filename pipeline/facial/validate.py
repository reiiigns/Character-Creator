"""Inspect the saved master, the exported GLB skin, packed maps and sampled face motion."""
import bpy,struct,json,sys,numpy as np
from pathlib import Path
from mathutils import Vector
from math import sin,cos
folder=Path(__file__).resolve().parent
review=Path(sys.argv[sys.argv.index('--')+1]) if '--' in sys.argv else folder/'review'
scene=bpy.context.scene
obj=next(o for o in scene.objects if o.type=='MESH' and o.find_armature())
images=[n.image for n in obj.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE']
print('PACKED',[(im.name,tuple(im.size),bool(im.packed_file)) for im in images])
assert len(images)==3 and all(im.packed_file and tuple(im.size)==(2048,2048) for im in images)
assert [a.name for a in obj.data.shape_keys.animation_data.nla_tracks]==['Jaw Articulation Preview']
K=obj.data.shape_keys.key_blocks
data=(review/'Character-Face-Study.glb').read_bytes()
n=int.from_bytes(data[12:16],'little')
doc=json.loads(data[20:20+n]);binchunk=memoryview(data)[28+n:]
def read(id):
    a=doc['accessors'][id];v=doc['bufferViews'][a['bufferView']]
    assert a['componentType']==5126
    return np.frombuffer(binchunk,dtype='<f',offset=v.get('byteOffset',0)+a.get('byteOffset',0),count=a['count'])
assert len(doc['meshes'])==len(doc['materials'])==len(doc['skins'])==1 and len(doc['skins'][0]['joints'])==52
assert len(doc['meshes'][0]['primitives'])==1
primitive=doc['meshes'][0]['primitives'][0]
assert 20760<=doc['accessors'][primitive['indices']]['count']//3<=26994
names=doc['meshes'][0]['extras']['targetNames']
assert len(names)==len(primitive['targets'])==24
actions={a['name']:a for a in doc['animations']}
for clip,duration in [('TS_idle_2.5s',2.5),('TS_walk_2.5s',2.5),('TS_ual1_idle_talking_loop_3.0s',3),('Jaw Articulation Preview',2),('Face Articulation',6)]:
    assert abs(read(actions[clip]['samplers'][0]['input'])[-1]-duration)<.001
sampler=actions['Face Articulation']['samplers'][0]
times=read(sampler['input']);values=read(sampler['output']).reshape(-1,len(names))
print('RANGE',float(values.min()),float(values.max()),'ACTIVE',sum(values.max(axis=0)>.1))
assert (values.max(axis=0)>.1).all() and values.min()>-.001 and values.max()<1.001
errors=[]
for t,v in zip(times,values):
    scene.frame_set(round(float(t)*24));bpy.context.view_layer.update()
    errors.append(float(np.abs(np.array([K[name].value for name in names])-v).max()))
print('SAMPLING',len(errors),max(errors))
assert max(errors)<.001
for i in [21,70,94,109,130]:
    scene.frame_set(i)
    cam=scene.camera
    center=Vector((-.004,-.045,1.519));angle={21:-.68,70:0,94:.3,109:-.18,130:.1}[i]
    cam.location=center+Vector((sin(angle),-cos(angle),0))*1.3
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=.325
    scene.render.resolution_x=scene.render.resolution_y=480
    scene.render.filepath=str(review/f'pose-{i}.png')
    bpy.ops.render.render(write_still=True)
print('VERIFIED')
