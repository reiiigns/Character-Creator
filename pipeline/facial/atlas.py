"""Allocate the ocular UV islands in unused texels of the generated character's own material."""
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image
folder=Path(sys.argv[1])
data=np.load(folder/'mask.npz')
maps={n:np.array(Image.open(folder/('input-'+n+'.png')).convert('RGBA')) for n in ('base','normal','mr')}
mask=np.zeros((2048,2048),np.uint8)
for tri in np.floor(data['uv']*2048).astype(np.int32):
    cv2.fillConvexPoly(mask,tri,1)
mask[:8,:]=mask[-8:,:]=mask[:,:8]=mask[:,-8:]=1
patches=[]
def patch(limit):
    d=cv2.distanceTransform(1-mask,cv2.DIST_C,3)
    v,u=map(int,np.unravel_index(d.argmax(),d.shape)); r=min(limit,int(d[v,u])-10)
    assert r>25
    print('Eye UV island',u,v,r)
    patches.append((u,v,r))
    sl=np.s_[v-r:v+r,u-r:u+r]
    mask[sl]=1
    maps["base"][sl][:,:,3]=255
    maps['normal'][sl]=(128,128,255,255)
    maps['mr'][sl]=(255,167,0,255)
    y,x=np.mgrid[-r:r,-r:r]
    return sl,(x+.5)/r,(y+.5)/r
def mix(a,b,f):
    f=np.clip(f,0,1)[...,None]
    return (1-f)*a+f*b
sl,x,y=patch(192)
rho=np.hypot(x,y)/.49;t=np.arctan2(y,x)
noise=np.random.default_rng(37).normal(size=t.shape)
lines=(np.sin(t*51+rho*4)+.8*np.sin(t*71-rho*2)+.6*np.cos(t*132+rho*6)+noise*.3)*7
iris=np.array((60,74,70))+(lines-22*y+10*np.cos((rho-.55)*9))[...,None]
iris=mix(iris,(123,90,56),.72*np.exp(-((rho-.49)/.13)**2))
iris=mix(iris,(24,25,31),(rho-.81)*8)
iris=mix(iris,(11,9,16),(.52-rho)*19)
sclera=np.array((184,171,161))-np.clip(rho-1.2,0,1)[...,None]*(30,42,44)
eye=mix(iris,sclera,(rho-.99)*20)
for a,b,r,light in [(-.165,-.175,.045,.27),(-.077,-.111,.032,.16)]:
    eye=mix(eye,(255,255,250),light*np.clip((r-np.hypot(x-a,y-b))/.018+.6,0,1))
maps['base'][sl][:,:,:3]=np.uint8(np.clip(eye,0,255))
maps['mr'][sl]=(255,62,0,255)
# Bands use constant v per lid ring, circumferential u. The outermost edge borrows socket skin colors.
for side in ['R','L']:
    sl,x,y=patch(142)
    t=(x/.88+1)*np.pi;f=np.clip((y/.88+1)*.5,0,1)
    upper=np.clip(np.sin(t)*6+.5,0,1)
    angle,coord=data[side+'a'],data[side+'uv']
    pix=np.clip(np.int32(coord*2048),1,2046)
    samples=maps['base'][pix[:,1],pix[:,0],:3].astype(float)
    samples=.6*samples+.2*(np.roll(samples,1,axis=0)+np.roll(samples,-1,axis=0))
    edge=np.stack([np.interp(t,angle,p,period=2*np.pi) for p in samples.T],axis=2)
    swatches=[
        ((89,52,49),(96,57,52)),
        ((29,18,23),(68,41,39)),
        ((48,27,31),(108,65,61)),
        ((99,68,63),(137,94,87)),
        ((99,70,63),(112,77,72)),
        ((53,32,33),(93,60,60)),
        ((110,75,67),(126,82,78)),
        ((138,91,82),(143,94,83))]
    colors=[mix(b,a,upper) for a,b in swatches]+[edge]
    colors[-2]=mix(colors[-2],edge,np.full_like(t,.52))
    result=colors[0]
    for j,c in enumerate(colors[1:]):
        result=mix(result,c,f*8-j)
    result+=np.random.default_rng(1).normal(0,1.7,size=f.shape)[...,None]
    maps['base'][sl][:,:,:3]=np.uint8(np.clip(result,0,255))
for n,p in maps.items(): Image.fromarray(p).save(folder/(n+'.png'),compress_level=2)
np.save(folder/'patches.npy',patches)
