"""Pack flat facial insert colors in unused space on the same three 2K maps."""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

stage = Path(sys.argv[1])
triangles = np.load(stage / 'occupied.npy')
if np.min(triangles) < 0 or np.max(triangles) > 1:
    raise ValueError('Wrapping UVs require a dedicated atlas bake.')
swatches = json.loads((stage / 'swatches.json').read_text(encoding='utf-8'))
maps = {key: Image.open(stage / f'input-{key}.png').convert('RGBA') for key in ('base','normal','mr')}
mask = np.zeros((2048, 2048), dtype=np.uint8)
for triangle in np.floor(triangles * 2048).astype(np.int32):
    cv2.fillConvexPoly(mask, triangle, 1)
mask[:16,:] = mask[-16:,:] = 1
mask[:,:16] = mask[:,-16:] = 1
patches = []
for swatch in swatches:
    distance = cv2.distanceTransform(1-mask, cv2.DIST_C, 3)
    y, x = map(int, np.unravel_index(distance.argmax(),distance.shape))
    radius = min(48,int(distance[y,x]) - 16)
    if radius < 24:
        raise ValueError('No unused swatch with a 16 px guard band. Repack the source UVs.')
    rect = (x-radius, y-radius, x+radius, y+radius)
    linear = np.array(swatch['base'])
    srgb = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)
    color = tuple(int(round(255*c)) for c in np.clip(srgb,0,1))
    maps['base'].paste((*color,255),rect)
    maps['normal'].paste((128,128,255,255),rect)
    maps['mr'].paste((255, round(255*swatch['roughness']),round(255*swatch['metallic']),255),rect)
    mask[y-radius:y+radius,x-radius:x+radius] = 1
    patches.append([x,y,radius])
for name,texture in maps.items():
    texture.save(stage / f'{name}.png')
(stage / 'patches.json').write_text(json.dumps(patches),encoding='utf-8')
