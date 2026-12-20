"""Surgical orbital retopology of the generated head. Run in Blender against Character-Jaw-Base.blend."""
import bpy, os, numpy as np, json, sys, subprocess
from collections import defaultdict
from math import sin,cos,pi,sqrt,atan2,tau
from mathutils import Vector
from pathlib import Path
home=Path(__file__).resolve().parent
out, stage, python = sys.argv[sys.argv.index('--')+1:]
out, stage = Path(out), Path(stage)
out.mkdir(parents=True,exist_ok=True)
stage.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
obj=next(o for o in scene.objects if o.type=='MESH' and o.find_armature())
old=obj.data;arm=obj.find_armature()
names=[g.name for g in obj.vertex_groups]
assert len(names)==52 and len(old.materials)==1
head=names.index('bone_5')
mat=old.materials[0]
p=np.array([v.co[:] for v in old.vertices])
jaw=np.array([v.co[:] for v in old.shape_keys.key_blocks['Jaw Open'].data])-p
base,rep,idx=np.unique(np.round(p,6),axis=0,return_index=True,return_inverse=True)
idx=idx.ravel()
uv=np.empty(len(old.loops)*2,'f4');old.uv_layers.active.uv.foreach_get('vector',uv);uv=uv.reshape(-1,2)
norm=np.empty(len(old.loops)*3,'f4');old.corner_normals.foreach_get('vector',norm);norm=norm.reshape(-1,3)
faces=[tuple(f.vertices) for f in old.polygons]
cent=np.array([p[list(f)].mean(axis=0) for f in faces])
weld={}; removed=set()
cz=1.528
sockets={}
atlas={}
for side,sx in [('R',-.045),('L',.035)]:
    a,b,offset=(.0315,.024,-.003) if side=='R' else (.035,.029,.002)
    cut=np.flatnonzero((((cent[:,0]-sx-offset)/a)**2+((cent[:,2]-cz)/b)**2<1)&(cent[:,1]<-.016)&(cent[:,1]>-.086))
    removed.update(cut)
    edges=defaultdict(list)
    for fi in cut:
        face=faces[fi]
        for j,vi in enumerate(face):
            a,b=idx[vi],idx[face[(j+1)%len(face)]]
            edges[tuple(sorted((a,b)))].append((a,b,old.polygons[int(fi)].loop_start+j))
    graph={a:(b,loop) for key,edgeset in edges.items() if len(edgeset)==1 for a,b,loop in edgeset}
    assert len(graph)==sum(len(es)==1 for es in edges.values())
    def theta(v):
        x,y,z=base[v];return atan2((z-cz)/.025,(x-sx)/.031)
    v=min(graph,key=lambda k:abs(theta(k)))
    ring=[]
    for i in range(len(graph)):
        if v in ring:break
        ring.append(v);v=graph[v][0]
    assert v==ring[0]
    print('excluded',base[list(set(graph)-set(ring))])
    angles=np.unwrap([theta(v) for v in ring])
    assert angles[-1]>5.5
    outer=rep[ring]
    for i in np.nonzero(np.isin(idx,ring))[0]:weld[i]=rep[idx[i]]
    # Relax generated folds in depth only. Preserve the silhouette and all existing edge UVs.
    depth=p[outer,1]
    smooth_depth=.34*depth+.23*(np.roll(depth,1)+np.roll(depth,-1))+.1*(np.roll(depth,2)+np.roll(depth,-2))
    p[outer,1]=smooth_depth
    edge_uv=uv[[graph[i][1] for i in ring]].copy()
    edge_uv[:,1]=1-edge_uv[:,1]
    atlas[side+'uv']=edge_uv
    atlas[side+'a']=angles
    sockets[side]=(sx,outer,angles)
    print('SOCKET',side,len(cut),len(ring),'minAngleGap',np.diff(angles).min())
keep=[i for i in range(len(faces)) if i not in removed]
kept=[tuple(weld.get(v,v) for v in faces[i]) for i in keep]
loops=[list(old.polygons[i].loop_indices) for i in keep]
normals=norm[np.concatenate(loops)]
normals[np.isin(np.concatenate(kept),list(weld.values()))]=0
tex=[uv[q] for q in loops]
old.calc_loop_triangles()
occupied=uv[np.array([tri.loops[:] for tri in old.loop_triangles])].copy()
occupied[:,:,1]=1-occupied[:,:,1]
maps={n.image.name.split('.')[0]:n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'}
if '--reuse' not in sys.argv or not (stage/'patches.npy').exists():
    for key,node in maps.items():
        (stage/('input-'+key+'.png')).write_bytes(node.image.packed_file.data)
    np.savez(stage/'mask.npz',uv=occupied,**atlas)
    subprocess.run([python,str(home/'atlas.py'),str(stage)],check=True)
patches=np.load(stage/'patches.npy')
for key,node in maps.items():
    img=bpy.data.images.load(str(stage/(key+'.png')),check_existing=False)
    img.colorspace_settings.name=node.image.colorspace_settings.name
    node.image=img;img.name='Character-'+key+'.png';img.pack();img.filepath='//textures/'+img.name
def uvpatch(i,u,v):
    x,y,r=patches[i];return ((x+r*u)/2048,1-(y+r*v)/2048)
used=np.unique(np.concatenate(kept))
new_id=np.full(len(p),-1,dtype=int);new_id[used]=np.arange(len(used))
verts=p[used].tolist()
polys=[tuple(new_id[list(f)]) for f in kept]
weights=[[(g.group,g.weight) for g in old.vertices[int(j)].groups] for j in used]
orig_n=len(verts)
def point(pos):
    k=len(verts);verts.append(tuple(pos));weights.append([(head,1.)]);return k
def poly(ids,coords):
    polys.append(tuple(ids));tex.append(coords)
keys=defaultdict(dict)
keys['Jaw Open']={j:v for j,v in enumerate(jaw[used]) if np.linalg.norm(v)>1.e-7}
checks={}
N=36
cy=-.041
R=.023
def cap(x,z,allowance):
    return cy-sqrt(max(.000005,R**2-x*x-z*z))-allowance
def eye(sx,side):
    pivot=Vector((sx,cy,cz)); ids=[]
    def at(phi,t):
        v=Vector((R*sin(phi)*cos(t),-R*cos(phi),R*sin(phi)*sin(t)))
        k=point(pivot+v);ids.append(k)
        for name,axis,ang in [('Up',0,-.227),('Down',0,.227),('Left',2,.295),('Right',2,-.295)]:
            from mathutils import Matrix
            keys['Look '+name+'.'+side][k]=Matrix.Rotation(ang,3,'XYZ'[axis])@v-v
        return k
    def coord(phi,t):
        r=.49*sin(phi)/.365 if phi<=.365 else .49+.37*(phi-.365)/(pi-.365)
        return uvpatch(0,r*cos(t),-r*sin(t))
    meridians=28
    north=at(0,0);south=at(pi,0)
    ring=None
    for phi in [.105,.18,.27,.375,.49,.64,.83,1.03,1.27,1.57,2.09,2.62]:
        rr=[at(phi,i*tau/meridians) for i in range(meridians)]
        for i in range(meridians):
            j=(i+1)%meridians;a=tau*i/meridians;b=tau*(i+1)/meridians
            edge=(coord(phi,a),coord(phi,b))
            if ring is None:poly((north,rr[i],rr[j]),(coord(0,0),*edge))
            else:poly((ring[i],rr[i],rr[j],ring[j]),(coord(prev,a),*edge,coord(prev,b)))
        ring=rr;prev=phi
    for i in range(meridians):
        j=(i+1)%meridians;a=tau*i/meridians;b=tau*(i+1)/meridians
        poly((ring[i],south,ring[j]),(coord(prev,a),coord(pi,(a+b)*.5),coord(prev,b)))
def lid(side,sx,boundary,angles):
    side_sign=1 if sx>0 else -1
    island=2 if sx>0 else 1
    def st(u,r):return uvpatch(island,(2*u/N-1)*.88,(min(r,7+(r-7)*.5)/4-1)*.88)
    orb=[]
    for i in range(N):
        t=tau*i/N;c=cos(t);s=sin(t)
        upper=s>=0
        tilt=.00095*c*side_sign
        x=c*.0193; z=tilt+(.0041 if upper else .0076)*s
        closed=tilt-.003*(1-c*c)
        def shape(amount):
            zz=z+(closed-z)*amount
            out=[]
            # Inside margin, lash line, tarsal surface, upper fold, orbital transition.
            for j,(w,b,extra) in enumerate([(0,0,-.00038),(.0001,0,.0017),(.00055,.0015 if upper else .00075,.00215),(.001,.0045,.00220),(.0016,.0072,.00185),(.0023,.0095,.00105),(.0034,.0115,.0020),(.0056,.014,.0030)]):
                xx=x+c*w
                h=zz+s*b+(z-zz)*[0,0,.02,.14,.4,.65,.86,1][j]
                yy=cap(xx,h,extra)
                edge_y=np.interp(t,angles,(np.roll(p[boundary,1],1)+np.roll(p[boundary,1],-1)+p[boundary,1]*2)*.25,period=tau)
                orbit_y=edge_y-.001
                if j>=4:
                    w=[.1,.3,.58,.79][j-4]
                    yy=min(yy,yy*(1-w)+orbit_y*w)
                out.append(Vector((sx+xx,yy,cz+h)))
            rim=Vector([np.interp(t,angles,p[boundary,j],period=tau) for j in range(3)])
            transition=out[-1].lerp(rim,.46)
            transition.y=.6*transition.y+.4*(orbit_y-.0003)
            out.append(transition)
            return out
        open_pose=shape(0);blink_pose=shape(1)
        squint_pose=shape(.24 if upper else .68)
        ids=[]
        for j,(p0,p1,p2) in enumerate(zip(open_pose,blink_pose,squint_pose)):
            k=point(p0);ids.append(k)
            keys['Blink.'+side][k]=p1-p0
            keys['Squint.'+side][k]=p2-p0
        orb.append(ids)
    for i in range(N):
        k=(i+1)%N
        for j in range(8):
            poly((orb[i][j],orb[i][j+1],orb[k][j+1],orb[k][j]),(st(i,j),st(i,j+1),st(i+1,j+1),st(i+1,j)))
    # Stitch sorted canthus-to-brow rings to the irregular source perimeter.
    oo=new_id[boundary]; count=len(oo)
    A=angles*N/tau
    i=j=0
    def outer(j):return oo[j%count],st(A[j%count]+N*(j//count),9)
    def inner(i):return orb[i%N][8],st(i,8)
    while i<N or j<count:
        if i<N and (j>=count or i+1<=A[(j+1)%count]+N*((j+1)//count)):
            pair=(inner(i),outer(j),inner(i+1));i+=1
        else:
            pair=(inner(i),outer(j),outer(j+1));j+=1
        poly(*zip(*pair))
    for i in range(1,N//2):
        axis=sin(i*tau/N)
        for j in range(4,9):
            weight=[.018,.043,.083,.19,.39][j-4]*axis
            k=orb[i][j]
            keys['Brow Raise.'+side][k]=(side_sign*.0008*weight,-.0006*weight,.0065*weight)
            keys['Brow Lower.'+side][k]=(-side_sign*.0029*weight,-.001*weight,-.0049*weight)
    checks[side]=orb
for side,(sx,boundary,angles) in sockets.items():
    lid(side,sx,boundary,angles)
    eye(sx,side)
print('COUNT',len(verts),len(polys),sum(len(f)-2 for f in polys))


def smooth(t):
    a=min(1,max(0,t));return a*a*(3-2*a)
for i,(x,y,z) in enumerate(verts[:orig_n]):
    if y>-.025 or z<1.43: continue
    for side,(sx,_,_) in sockets.items():
        sign=1 if sx>0 else -1
        bw=smooth((.032-abs(x-sx))/.019)*smooth((.020-abs(z-1.563))/.016)*smooth((-.029-y)/.020)*smooth((z-1.543)/.014)
        if bw>0:
            keys['Brow Raise.'+side][i]=(sign*.0008*bw, -.0006*bw,.0065*bw)
            keys['Brow Lower.'+side][i]=(-sign*.0029*bw,-.001*bw,-.0049*bw)
        dx=x+.004;dz=z-1.469
        lip=smooth((-.041-y)/.011)*smooth((.020-abs(dz))/.014)*smooth((.041-abs(dx))/.021)
        corner=lip*smooth((sign*dx)/.018)
        if corner>0:
            keys['Smile.'+side][i]=(sign*.0036*corner,.0011*corner,.0051*corner)
            keys['Frown.'+side][i]=(-sign*.0006*corner,.0004*corner,-.0032*corner)
    if lip>0:
        keys['Lip Round'][i]=(-dx*.31*lip,-.0037*lip,.08*dz*lip)
        keys['Lip Spread'][i]=(.185*dx*lip,-.0005*lip,-.105*dz*lip)
        keys['Lip Purse'][i]=(-.105*dx*lip,-.0052*lip*(1-min(1,abs(dx)/.028)), -.2*dz*lip)
mesh=bpy.data.meshes.new('Character | orbital loops, articulated lips')
mesh.from_pydata(verts,[],polys);mesh.update()
assert not mesh.validate(verbose=True)
mesh.materials.append(mat)
layer=mesh.uv_layers.new(name=old.uv_layers.active.name)
mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
layer.uv.foreach_set('vector',np.concatenate(tex).astype(np.float32).ravel())
mesh.normals_split_custom_set(np.vstack((normals,np.zeros((len(mesh.loops)-len(normals),3)))).tolist())
obj.data=mesh
for name in names:obj.vertex_groups.new(name=name)
by_weight=defaultdict(list)
for i,groups in enumerate(weights):
    for j,w in groups:
        if w>0:by_weight[j,w].append(i)
for (j,w),indices in by_weight.items():obj.vertex_groups[j].add(indices,w,'REPLACE')
basis=obj.shape_key_add(name='Basis')
assert len(keys)==24
for name,delta in keys.items():
    k=obj.shape_key_add(name=name,from_mix=False)
    for i,v in delta.items():k.data[i].co=Vector(verts[i])+Vector(v)
K=mesh.shape_keys.key_blocks
obj.active_shape_key_index=2
scene.render.engine='CYCLES';scene.cycles.samples=9;scene.cycles.use_denoising=True
scene.render.resolution_x=560;scene.render.resolution_y=560;scene.render.resolution_percentage=100;scene.view_settings.view_transform='AgX'
scene.world=bpy.data.worlds.new('Review lighting');scene.world.use_nodes=True; bg=scene.world.node_tree.nodes['Background'];bg.inputs[0].default_value=(.1,.1,.13,1); bg.inputs[1].default_value=.6
center=Vector((-.004,-.045,1.519))
def aim(o):o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler()
for name,loc,energy,size in [('Key',(-.26,-.48,1.88),15,.44),('Fill',(.29,-.29,1.55),7,.40),('Catch',(-.14,-.37,1.64),.84,.061)]:
    ld=bpy.data.lights.new(name,'AREA');ld.energy=energy;ld.size=size;l=bpy.data.objects.new(name,ld);scene.collection.objects.link(l);l.location=loc;aim(l)
c=bpy.data.cameras.new('Review camera');c.type='ORTHO';c.ortho_scale=.335;cam=bpy.data.objects.new('Review camera',c);scene.collection.objects.link(cam);scene.camera=cam
for label,controls,angle in [('neutral',{},0),('closed',{'Blink.R':1,'Blink.L':1},0),('side',{'Jaw Open':.7,'Look Left.L':1,'Look Left.R':1},.56)]:
    for k in list(K)[1:]:k.value=controls.get(k.name,0)
    cam.location=center+Vector((sin(angle),-cos(angle),0))*1.3;aim(cam);bpy.context.view_layer.update();scene.render.filepath=str(out/f'{label}.png');bpy.ops.render.render(write_still=True)

sys.path.insert(0,str(home))
from animate import author
author(bpy,obj,arm,checks,keys,cam,center,out)
