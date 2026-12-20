"""Find pairs of source triangles whose shared diagonal can be removed without changing deformation or UVs."""
import numpy as np
from pathlib import Path
from collections import defaultdict,Counter
from scipy.optimize import milp,Bounds,LinearConstraint
from scipy.sparse import coo_array
import sys,json
root=Path(sys.argv[1]).resolve()
D=np.load(root/'motion.npz')
p,keys,weights,f,counts,starts,uv,norm=[D[s] for s in ['p','keys','weights','faces','count','starts','uv','norm']]
def groups(*args):
    arr=np.ascontiguousarray(np.concatenate(args,axis=1))
    _,idx,ii=np.unique(arr.view(np.dtype((np.void,arr.dtype.itemsize*arr.shape[1]))),return_index=True,return_inverse=True)
    return idx[ii.flatten()]
unique=groups(p);motion=groups(keys.transpose(1,0,2).reshape(len(p),-1),weights)
print('weld',len(p),'position',len(np.unique(unique)),'motion',len(np.unique(motion)))
# Vertices sharing exact attributes may be UV split. Only consider manifold, consistently wound edges.
all_edges=defaultdict(list)
mf=motion[f]
for i,(n,st) in enumerate(zip(counts,starts)):
    for j in range(n):
        a=st+j;b=st+(j+1)%n
        all_edges[tuple(sorted((mf[a],mf[b])))].append((i,a,b,st+(j+2)%n))
print('incidence',Counter(len(v) for v in all_edges.values()))
edge=[]
for e,v in all_edges.items():
    if len(v)!=2:continue
    (i,a,b,c),(j,d,h,k)=v
    if counts[i]!=3 or counts[j]!=3 or mf[a]!=mf[h] or mf[b]!=mf[d]:continue
    if len(set(mf[[a,b,c,k]]))<4:continue
    edge.append((i,j,a,b,c,d,h,k))
i,j,a,b,c,d,h,k=np.asarray(edge).T
fids=np.array([i,j]).T
ring=np.array([a,k,b,c]).T
X=p[mf[ring]].astype(float)
def mag(x):return np.linalg.norm(x,axis=-1)
def unit(x):return x/np.maximum(mag(x)[...,None],1e-14)
def dot(a,b):return (a*b).sum(axis=-1)
def theta(a,b):return np.degrees(np.arccos(np.clip(dot(unit(a),unit(b)),-1.,1.)))
n1=np.cross(X[:,1]-X[:,0],X[:,2]-X[:,0]);n2=np.cross(X[:,2]-X[:,0],X[:,3]-X[:,0])
dihedral=theta(n1,n2)
def metrics(X):
    F=np.roll(X,-1,axis=1)-X
    G=np.roll(X,1,axis=1)-X
    normals=np.cross(F,G)
    normal=normals.sum(axis=1)
    convex=(dot(normals,normal[:,None,:])>0).all(axis=1)
    four=theta(F,G);aspect=mag(F).max(axis=1)/np.maximum(mag(F).min(axis=1),1e-14)
    return convex,four.min(axis=1),four.max(axis=1),aspect
convex,amin,amax,aspect=metrics(X)
uv_err=np.maximum(mag(uv[a]-uv[h]),mag(uv[b]-uv[d]))
norm_err=np.maximum(theta(norm[a].astype(float),norm[h].astype(float)),theta(norm[b].astype(float),norm[d].astype(float)))
quality=np.square(dihedral/28)+np.square((90-amin)/58)+np.square((amax-90)/58)+np.log(aspect)**2
safe=(uv_err<=1e-7)&(norm_err<.1)&convex

from scipy.sparse import coo_matrix
def solve(mask):
    idx=np.flatnonzero(mask);n=len(idx)
    A=coo_matrix((np.ones(n*2),(fids[idx].flatten(),np.repeat(np.arange(n),2))),shape=(len(counts),n)).tocsc()
    cost=np.minimum(quality[idx],100)*1e-3-1.
    result=milp(c=cost,integrality=np.ones(n),bounds=Bounds(0.,1.),constraints=LinearConstraint(A,0.,1.),options={'time_limit':30})
    assert result.success,result
    return idx[result.x>.5]
M=motion[f]
adj=defaultdict(list);neighbor=defaultdict(set)
for face,(st,n) in enumerate(zip(starts,counts)):
    for j in range(n):
        a,b=st+j,st+(j+1)%n
        adj[tuple(sorted((M[a],M[b])))].append((face,f[a],f[b]))
        neighbor[M[a]].add(M[b]);neighbor[M[b]].add(M[a])
# Avoid changing connectivity on preexisting branching edges, including coincident shell intersections.
branch=np.unique([x for e,v in adj.items() if len(v)>2 for x in e])
quads=M[np.repeat(counts==4,counts)]
facial=np.flatnonzero((np.abs(keys[1:]-keys[0])>0).any(axis=(0,2)))
# Guard two full rings to protect normals, including the still vertices influenced by a moving neighbor.
surround=set(motion[facial])
for _ in range(2):surround.update(set().union(*(neighbor[k] for k in surround)))
protected=np.unique(np.r_[branch,quads,list(surround)])
exception=~np.isin(M[ring],protected).any(axis=1)
print('protected',len(protected),'vertices including faces',len(facial),'problem',len(branch),'residual candidates',np.sum(exception&safe))

np.save(root/'protect.npy',protected)
candidate=safe&~np.isin(motion[f[ring]],protected).any(axis=1)&(dihedral<35)&(amin>30)&(amax<150)&(aspect<4)
poses=np.load(root/'positions.npy',mmap_mode='r')
idx=np.flatnonzero(candidate)
corners=motion[f[ring[idx]]]
survive=np.ones(len(idx),bool);worst=np.zeros(len(idx))
for P in poses:
    X=P[corners].astype(float)
    n1=np.cross(X[:,1]-X[:,0],X[:,2]-X[:,0]);n2=np.cross(X[:,2]-X[:,0],X[:,3]-X[:,0])
    d=theta(n1,n2)
    cv,x,y,r=metrics(X)
    survive&=cv&(d<45)&(x>24)&(y<156)&(r<5)
    worst=np.maximum(worst,d)
candidate[idx[~survive]]=False
print('motion failures',sum(~survive),'of',len(survive))
choose=solve(candidate)
print('chosen',len(choose),'total quads',len(choose)+sum(counts==4),'worst sampled fold',worst[np.isin(idx,choose)].max())
np.save(root/'accepted.npy',choose)

np.savez(root/'candidates.npz',motion=motion,ring=ring,fids=fids)
audit=dict(source_quads=int(sum(counts==4)),newly_paired_quads=len(choose),
    total_quads=int(sum(counts==4)+len(choose)),triangles_in_master=int(sum(counts==3)-2*len(choose)),
    body_frames=len(poses),rejected_motion_candidates=int(sum(~survive)),
    inherited_nonmanifold_motion_signature_edges=sum(len(v)>2 for v in adj.values()))
(root/'counts.json').write_text(json.dumps(audit,indent=2))
