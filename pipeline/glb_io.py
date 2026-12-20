"""Read the embedded, uncompressed GLBs produced by this pipeline."""
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image


def read(path):
    raw = Path(path).read_bytes()
    if len(raw) < 20 or struct.unpack_from('<4sII', raw) != (b'glTF', 2, len(raw)):
        raise ValueError(f'Expected a complete GLB 2.0 file at {path}')
    document = binary = None
    offset = 12
    while offset + 8 <= len(raw):
        size, kind = struct.unpack_from('<II', raw, offset)
        start = offset + 8
        offset = start + size
        if offset > len(raw):
            raise ValueError('Truncated GLB chunk')
        if kind == 0x4E4F534A:
            document = json.loads(raw[start:offset])
        elif kind == 0x004E4942:
            binary = raw[start:offset]
    if not document or binary is None or offset != len(raw):
        raise ValueError('Expected an embedded JSON and binary GLB')
    if len(document.get('buffers', [])) != 1 or any('uri' in item for item in document['buffers'] + document.get('images', [])):
        raise ValueError('Export one embedded buffer and embedded images')
    return document, binary


def accessor(document, binary, index):
    entry = document['accessors'][index]
    if 'sparse' in entry:
        raise ValueError('Use the topology comparator for sparse morph accessors')
    view = document['bufferViews'][entry['bufferView']]
    dtype = np.dtype({5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[entry['componentType']])
    width = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[entry['type']]
    offset = view.get('byteOffset', 0) + entry.get('byteOffset', 0)
    values = np.ndarray((entry['count'], width), dtype=dtype, buffer=binary, offset=offset,
                        strides=(view.get('byteStride', width * dtype.itemsize), dtype.itemsize)).copy()
    if entry.get('normalized') and dtype.kind in 'iu':
        return np.maximum(values.astype(float) / np.iinfo(dtype).max, -1)
    return values


def image(document, binary, index):
    view = document['bufferViews'][document['images'][index]['bufferView']]
    start = view.get('byteOffset', 0)
    return Image.open(io.BytesIO(binary[start:start + view['byteLength']]))
