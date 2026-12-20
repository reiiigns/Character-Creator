"""Author the validation action and export the motion study, leaving the original body actions intact."""
from collections import Counter
import json
from mathutils import Vector

def author(bpy,obj,arm,checks,keys,cam,center,out):
    scene=bpy.context.scene
    mesh=obj.data
    K=mesh.shape_keys.key_blocks
    assert scene.render.fps==24
    metrics={}
    for key,delta in keys.items():
        distances=[Vector(x).length*1000 for x in delta.values()]
        metrics[key]=dict(vertices_over_0_01_mm=sum(d>.01 for d in distances),maximum_mm=round(max(distances),4))
        assert max(distances)>.1
    gap={}
    for side,ids in checks.items():
        blink=K['Blink.'+side]
        N=len(ids)
        pairs=[(ids[j][k],ids[N-j][k]) for j in range(1,N//2) for k in [0,1]]
        gap[side]=max((blink.data[i].co-blink.data[j].co).length*1000 for i,j in pairs)
        assert gap[side]<.001
    oldjaw=bpy.data.actions.get('Jaw Articulation Preview')
    oldjaw.use_fake_user=True
    def cue(frame,values):
        for k in list(K)[1:]:
            k.value=values.get(k.name,values.get(k.name.split('.')[0],0.))
            k.keyframe_insert(data_path='value',frame=frame)
    # 6 seconds. Alternate relaxed gaze, blink, asymmetry and combined mouth shapes.
    beats=[
      (0,{}),(6,{}),(11,{'Look Right':.80,'Brow Raise.R':.43}),
      (18,{'Look Right':.84,'Brow Raise.R':.52}),
      (21,{'Blink':1,'Look Right':.43}),
      (22,{'Blink':1,'Look Left':.31}),
      (26,{'Look Left':.89,'Brow Raise.L':.50}),
      (33,{'Look Left':.92,'Brow Raise.L':.59,'Smile.R':.37}),
      (39,{'Look Up':.57,'Brow Raise':.70}),
      (46,{'Look Up':.49,'Brow Raise':.61}),
      (50,{'Look Down':.68,'Brow Lower':.52,'Frown':.47}),
      (55,{'Look Down':.64,'Brow Lower':.54,'Frown':.58}),
      (60,{'Squint':.57,'Brow Lower':.28,'Frown.L':.28}),
      (65,{'Smile':.49,'Squint':.22}),
      (70,{'Blink.L':1,'Smile.L':.82,'Smile.R':.57,'Brow Raise.R':.69}),
      (72,{'Blink.L':1,'Smile.L':.81,'Smile.R':.57,'Brow Raise.R':.63}),
      (76,{'Smile':.43}),(81,{}),
      (85,{'Lip Purse':.5}),
      (89,{'Lip Round':.79,'Jaw Open':.48,'Look Left':.17}),
      (94,{'Lip Round':.56,'Jaw Open':.67,'Look Left':.21,'Brow Raise':.34}),
      (98,{'Jaw Open':.22,'Lip Spread':.65,'Brow Raise':.23}),
      (102,{'Lip Purse':.75}),(106,{'Jaw Open':.44,'Lip Spread':.27,'Smile':.25}),
      (109,{'Jaw Open':.74,'Brow Raise':.47}),
      (113,{'Jaw Open':.32,'Smile':.54,'Brow Raise':.23}),
      (116,{'Blink':1,'Jaw Open':.15,'Smile':.34}),(117,{'Blink':1,'Smile':.24}),
      (121,{'Lip Round':.48,'Jaw Open':.32,'Look Right':.27}),
      (126,{'Lip Purse':.36,'Look Right':.33}),
      (130,{'Lip Spread':.26,'Smile':.72,'Squint':.26,'Look Right':.26}),
      (137,{'Smile':.4,'Squint':.15}),(144,{})]
    for t,values in beats:cue(t,values)
    anim=mesh.shape_keys.animation_data
    act=anim.action;act.name='Face Articulation'
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    for pt in c.keyframe_points:
                        pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
                    c.update()
    track=anim.nla_tracks.new();track.name='Jaw Articulation Preview';track.mute=True
    track.strips.new(oldjaw.name,0,oldjaw)
    scene.frame_start=0; scene.frame_end=144
    scene.frame_set(0)
    cam.location=center+Vector((0,-1.3,0))
    cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=.365
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True);arm.select_set(True)
    bpy.context.view_layer.objects.active=obj
    arm.data.pose_position='POSE';bpy.context.view_layer.update()
    obj['Review']='Editable eyelid rings and paired globe components. Blink and Squint share the same lid excursion. Use one at a time.'
    obj['Gaze']='Use one Look direction per axis. Left/right labels use character space. Do not sum opposing targets.'
    stem='Character-Face-Study'
    bpy.context.preferences.filepaths.save_version=0
    glb=out/(stem+'.glb')
    result=bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True, export_skins=True,export_morph=True,
        export_animations=True,export_animation_mode='ACTIONS',export_anim_single_armature=True,export_force_sampling=True,
        export_rest_position_armature=True,export_frame_range=False,export_yup=True)
    assert 'FINISHED' in result
    arm.data.pose_position='REST';scene.frame_set(0);bpy.context.view_layer.update()
    scene.render.filepath='//renders/Face-'
    scene.render.image_settings.file_format='PNG'
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(stem+'.blend')))
    counts=Counter(len(poly.vertices) for poly in mesh.polygons)
    stats={'mesh_vertices':len(mesh.vertices),'triangulated':sum((n-2)*num for n,num in counts.items()),'source_face_counts_by_sides':dict(counts),
        'eyelid_quads':sum(len(g)*(len(g[0])-1) for g in checks.values()),
        'blink_seam_max_gap_mm':gap,'controls':metrics,'fps':scene.render.fps,'bones':len(arm.data.bones),
        'facial_frames':len(beats),'review_action_seconds':6}
    (out/(stem+'.json')).write_text(json.dumps(stats,indent=2),encoding='utf-8')
    print('READY',stats['triangulated'],len(metrics),stats['eyelid_quads'],gap)
