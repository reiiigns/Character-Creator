"""One local Blender build, atlas consolidation and round-trip character checks."""
import argparse
import json
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

from glb_io import accessor, image, read

ROOT = Path(__file__).resolve().parent


def verify(condition, message):
    if not condition:
        raise ValueError(message)


def body_channels(document, binary, clip):
    result = {}
    for channel in clip['channels']:
        target = channel['target']
        name = document['nodes'][target['node']]['name']
        sampler = clip['samplers'][channel['sampler']]
        result[name,target['path']] = (accessor(document,binary,sampler['input']),
                                       accessor(document,binary,sampler['output']))
    return result


def check_motion_reference(reference, document, binary):
    original, payload = read(reference)
    deviations = {}
    current = {clip['name']:clip for clip in document['animations']}
    for clip in original['animations']:
        name = clip['name']
        verify(name in current,f'Lost reference clip {name}.')
        expected = body_channels(original,payload,clip)
        output = body_channels(document,binary,current[name])
        verify(expected.keys()==output.keys(),f'Channel mismatch for {name}.')
        largest = 0
        for key,(times,values) in expected.items():
            new_times,new_values = output[key]
            verify(times.shape == new_times.shape and np.allclose(times,new_times,atol=1e-5),
                   f'Timing drift for {key} in {name}.')
            verify(values.shape==new_values.shape,f'Key count changed for {key} in {name}.')
            if key[1]=='rotation':
                # Unit quaternions q and -q represent the same rotation.
                signs = np.where((values*new_values).sum(axis=1,keepdims=True)<0,-1,1)
                new_values = new_values * signs
            largest = max(largest,float(np.max(abs(new_values-values))))
            verify(np.isfinite(new_values).all() and largest<1e-4,f'Pose drift for {key} in {name}.')
        deviations[name] = dict(channels=len(output),max_channel_delta=round(largest,8))
    return deviations


def check_deformation(motion):
    verify(motion['finger_bones']==30, 'Expected ten three-joint finger chains.')
    verify(abs(motion['rest_floor_mm'])<=2,'Check the height or origin. The boots float or penetrate in rest pose.')
    for name,stats in motion['samples'].items():
        if name.startswith(('TS_idle_', 'TS_walk_', 'TS_ual1_idle_talking_loop_')):
            verify(max(map(abs,stats['lowest_boot_range_mm']))<=12,f'Ground contact regression in {name}.')
        verify(stats['max_hand_p99'] is not None and stats['max_hand_p99'] < 1.4,f'Inspect finger deformation in {name}.')


def check_maps(stage, data, binary, patches):
    material, = data['materials']
    pbr = material['pbrMetallicRoughness']
    refs = dict(base=pbr['baseColorTexture'],mr=pbr['metallicRoughnessTexture'],normal=material['normalTexture'])
    outside = np.ones((2048,2048),bool)
    for x,y,radius in patches:
        outside[y-radius:y+radius,x-radius:x+radius] = False
    for role,slot in refs.items():
        tex = data['textures'][slot['index']]['source']
        exported = np.asarray(image(data,binary,tex).convert('RGBA'))
        verify(exported.shape==(2048,2048,4),f'Unexpected size for {role} map.')
        original = np.asarray(Image.open(stage / f'input-{role}.png').convert('RGBA'))
        changed = (exported!=original).any(axis=2)
        verify(not (changed & outside).any(), f'{role} texels changed outside the reserved regions.')
        if patches:
            intended = np.asarray(Image.open(stage / f'{role}.png').convert('RGBA'))
            verify(np.array_equal(exported,intended),f'Swatch mismatch in {role}.')
    return dict(maps=list(refs),size_px=2048,changed_texels_outside_patches=0)


def validate(stage, stem, baseline):
    source = json.loads((stage/'source.json').read_text())
    motion = json.loads((stage/'motions.json').read_text())
    doc,binary = read(stage / (stem+'.glb'))
    mesh, = doc['meshes']
    primitive, = mesh['primitives']
    skin, = doc['skins']
    triangles = doc['accessors'][primitive['indices']]['count']//3
    verify(primitive.get('mode',4)==4 and 20760<=triangles<=26994, f'Outside budget at {triangles:,} triangles.')
    verify(len(skin['joints'])==source['weighted_bones']==52, 'Expected 52 weighted joints.')
    check_deformation(motion)
    clips = {}
    for action in doc['animations']:
        name = action.get('name','')
        verify(name and name not in clips, 'Missing or duplicate animation name.')
        samples = [accessor(doc,binary,s['input']).ravel() for s in action['samplers']]
        clips[name] = round(max(float(t[-1]) for t in samples),4)
    targets = mesh.get('extras',{}).get('targetNames',[])
    verify(targets==source['shape_keys'] and len(primitive['targets'])==len(targets),'Morph targets lost on export.')
    maps = check_maps(stage,doc,binary,source['atlas_patches_px'])
    blockers = []
    faces = source['editable_faces']
    if faces['triangles'] or faces['ngons'] or not 10380<=faces['quads']<=13497:
        blockers.append('Rebuild editable quad topology around the lips, eyelids and joints before the final UV and skin pass.')
    if len(set(targets))!=24:
        blockers.append('The facial set is incomplete. Inspect gaze, lid closure, brows, expressions and speech.')
    if not any('gaze' in key.lower() or 'look' in key.lower() for key in targets):
        blockers.append('No gaze controls identified. Fit eyeballs and eyelids before finalizing speech controls.')
    if not any('jaw' in key.lower() for key in targets):
        blockers.append('No jaw control identified. Verify the lip seam opens over a mouth interior.')
    return dict(status='REVIEW ONLY',asset=stem,triangles=triangles,remaining_triangle_budget=26994-triangles,
                meshes=1,materials=1,primitives=1,textures=maps,animations_s=clips,
                motion_reference=check_motion_reference(baseline,doc,binary) if baseline else None,
                source=source,motion=motion,open_items=blockers,
                visual_review='Compare silhouette and neutral likeness, gaze, full blink, closed lips and speech from front and three-quarter views. Inspect hands and foot contact in motion.')


def hashes(folder,stem):
    return {file.name:hashlib.sha256(file.read_bytes()).hexdigest()
            for file in [folder/(stem+'.blend'),folder/(stem+'.glb')] if file.is_file()}


def publish(stage, output, stem, source):
    # Same-volume staging supports atomic replacement of each file. Protect edited
    # assets and roll back the set on a sharing violation, such as an open .blend.
    import msvcrt
    lock = output/('.'+stem+'.lock')
    with open(lock, 'a+b', opener=lambda path, flags: os.open(path,flags|os.O_TEMPORARY)) as guard:
        msvcrt.locking(guard.fileno(), msvcrt.LK_NBLCK, 1)
        previous = output/(stem+'.json')
        existing = hashes(output,stem)
        if previous.exists() or existing:
            prior = json.loads(previous.read_text(encoding='utf-8')) if previous.exists() else {}
            verify(prior.get('input')==str(source) and prior.get('files')==existing,
                   'Existing review files changed or belong to another source. Choose another --output folder.')
        backups = stage/'backup'
        backups.mkdir()
        changed = []
        try:
            for suffix in ('.blend','.glb','.json'):
                path = output/(stem+suffix)
                if path.exists():
                    path.replace(backups/path.name)
                changed.append(path)
                (stage/path.name).replace(path)
        except OSError:
            for path in reversed(changed):
                if (backups/path.name).exists():
                    (backups/path.name).replace(path)
                else:
                    path.unlink(missing_ok=True)
            raise


def build():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--baseline',type=Path,help='Approved GLB supplying body animation values and times for comparison.')
    parser.add_argument('--blender',type=Path,default=Path('C:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
    parser.add_argument('--output',type=Path,default=ROOT/'review')
    options=parser.parse_args()
    source = options.source.resolve(strict=True)
    output = options.output.resolve()
    verify(source.suffix.lower()=='.blend', 'Choose an editable, packed .blend source.')
    verify(source.parent!=output,'Select an output folder separate from the editable source.')
    output.mkdir(parents=True,exist_ok=True)
    stem = source.stem
    command = [str(options.blender),'--background','--factory-startup','--disable-autoexec']
    with tempfile.TemporaryDirectory(prefix='.build-',dir=output) as temp:
        stage = Path(temp)
        subprocess.run([*command,str(source),'--python-exit-code','1','--python',str(ROOT/'export_character.py'),
                        '--',str(stage),sys.executable,stem],check=True)
        subprocess.run([*command,str(stage/(stem+'.blend')),'--python-exit-code','1','--python',str(ROOT/'measure_export.py'),
                        '--',str(stage/(stem+'.glb'))],check=True)
        report = validate(stage,stem,options.baseline)
        report['input']=str(source)
        report['files'] = hashes(stage,stem)
        (stage/(stem+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
        publish(stage,output,stem,source)
    print(f"Review build saved in {output}")
    for item in report['open_items']:
        print(' -',item)


if __name__=='__main__':
    build()
