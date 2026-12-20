"""Compare exported primitives by ordered triangle corners and all facial and skeletal actions."""
import numpy as np,sys,json
from pathlib import Path
root=Path(__file__).parent
from PIL import Image
out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root/'candidate'
sys.path.insert(0,str(root.parents[1]))
from build import read,accessor,image,check_motion_reference
base=Path(sys.argv[2]).resolve(strict=True);candidate=out/'Character-Partial-Quads.glb'
def vector(doc,b,i):
    a=doc['accessors'][i]
    if 'sparse' not in a:return accessor(doc,b,i)
    assert a['type']=='VEC3' and a['componentType']==5126 and 'bufferView' not in a
    s=a['sparse'];n=s['count']
    def read_offset(k,dtype,count):
        part=s[k];view=doc['bufferViews'][part['bufferView']]
        return np.frombuffer(b,dtype=dtype,count=count,offset=part.get('byteOffset',0)+view.get('byteOffset',0))
    out=np.zeros((a['count'],3),'f4')
    ids=read_offset('indices',{5121:'u1',5123:'<u2',5125:'<u4'}[s['indices']['componentType']],n)
    out[ids]=read_offset('values','<f4',3*n).reshape(-1,3)
    return out
def load(path):
    doc,b=read(path);mesh,=doc['meshes'];prim,=mesh['primitives']
    idx=accessor(doc,b,prim['indices']).reshape(-1,3).astype(int)
    attr={name:accessor(doc,b,value) for name,value in prim['attributes'].items()}
    names=mesh['extras']['targetNames']
    for n,t in zip(names,prim['targets']):
        for key,val in t.items():
            attr[key+'_'+n]=vector(doc,b,val)
    print('primitive',len(idx),len(attr['POSITION']),len(names))
    corners=np.ascontiguousarray(np.c_[attr['POSITION'],attr['TEXCOORD_0']].astype(np.float32))
    corners[corners==0]=0
    tags=corners.view('S20').flatten()
    def order(tri):
        i=min(range(3),key=lambda j:tags[tri[j]])
        return tuple(tri[i:])+tuple(tri[:i])
    indices=np.array(sorted(map(order,idx),key=lambda tri:tuple(tags[list(tri)]))).ravel()
    return doc,b,idx,{k:a[indices].astype('f8') for k,a in attr.items()}
d0,b0,i0,a0=load(base);d1,b1,i1,a1=load(candidate)
assert d0['meshes'][0]['extras']==d1['meshes'][0]['extras'] and len(d1['meshes'][0]['extras']['targetNames'])==24
assert d0['skins']==d1['skins'] and len(d1['skins'][0]['joints'])==52 and len(i0)==len(i1)==26878
assert np.array_equal(accessor(d0,b0,d0['skins'][0]['inverseBindMatrices']),accessor(d1,b1,d1['skins'][0]['inverseBindMatrices']))
diff={}
for k,x in a0.items():
    y=a1[k];key=k.split('_')[0] if k.startswith(('POSITION_','NORMAL_')) else k
    largest=float(np.max(np.abs(x-y)))
    if key not in diff or largest>diff[key]['maximum']:diff[key]=dict(maximum=largest,attribute=k)
print(diff)
motion=check_motion_reference(base,d1,b1)
assert d0['materials']==d1['materials'] and all(np.array_equal(np.asarray(image(d0,b0,j)),np.asarray(image(d1,b1,j))) for j in range(3))
assert all(v['max_channel_delta']==0 for v in motion.values()) and len(motion)==5
assert all(np.array_equal(a0[k],a1[k]) for k in a0 if not k.startswith('NORMAL'))
angles=np.degrees(2*np.arcsin(np.linalg.norm(a0['NORMAL']-a1['NORMAL'],axis=1)*.5))
assert angles.max()<.5
morph=max(float(np.max(np.abs(x-a1[k]))) for k,x in a0.items() if k.startswith('NORMAL_'))
assert morph<.001
views={}
for name in ('wink','round','body'):
    a,b=[np.asarray(Image.open(out/f'{t}-{name}.png').convert('RGB'),float) for t in ('original','paired')]
    delta=np.abs(a-b)
    views[name]=dict(mae_rgb_255=round(float(delta.mean()),6),p99=float(np.quantile(delta,.99)),maximum=float(delta.max()))
    assert delta.mean()<.1 and np.quantile(delta,.99)<=1
audit=dict(scope='Editable triangle-pairing study. The underlying flow and texture seams remain. This is not a production retopology.',
           **json.loads((out/'counts.json').read_text()),triangles_runtime=len(i1),
           same_triangle_corner_positions=True,same_uv=True,same_joint_indices_and_weights=True,same_morph_positions=24,
           unchanged_material_and_three_maps=True,animation=motion,normal_difference_deg_max=float(angles.max()),
           normal_difference_deg_p99=float(np.quantile(angles,.99)),max_morph_normal_component_drift=morph,render_comparisons=views)
(out/'preservation.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
print('Verified corner data, controls, actions, maps and render comparisons',views)
