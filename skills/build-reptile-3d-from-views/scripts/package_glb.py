"""I/O shared by make.py and variants.py. Supports this kit's embedded, aligned GLB layout."""
import base64
import json
import re
import struct
from html import escape
from pathlib import Path

VAR = 'KHR_materials_variants'
PTR = 'KHR_animation_pointer'
TINT = re.compile(r'/materials/(\d+)/pbrMetallicRoughness/baseColorFactor')
ACTIONS = {'lizard': ('Idle', 'Walk', 'Jump', 'Feed', 'Display'),
           'snake': ('Idle', 'Slither'), 'turtle': ('Idle', 'Walk', 'Withdraw'),
           'crocodilian': ('Idle', 'Walk')}


def load(path):
    path = Path(path)
    if path.is_dir():
        path = path / 'reptile.glb'
    data = path.read_bytes()
    magic, version, length, size, tag = struct.unpack_from('<5I', data)
    if (magic, version, length, tag) != (0x46546C67, 2, len(data), 0x4E4F534A):
        raise ValueError(f'Expected a GLB 2 file: {path}')
    meta = json.loads(data[20:20 + size])
    binary = memoryview(data)[28 + size:]
    if (struct.unpack_from('<II', data, 20 + size) != (len(binary), 0x004E4942)
            or meta['buffers'] != [{'byteLength': len(binary)}]):
        raise ValueError('Expected one embedded aligned BIN chunk')
    for v in meta['bufferViews']:
        offset = v.get('byteOffset', 0)
        if (v['buffer'] or offset < 0 or offset % 4 or v['byteLength'] <= 0
                or offset + v['byteLength'] > len(binary)):
            raise ValueError('Bad buffer view')
    return meta, binary


def view(meta, buf, i):
    v = meta['bufferViews'][i]
    start = v.get('byteOffset', 0)
    return memoryview(buf)[start:start + v['byteLength']]


def tint_slot(target):
    path = target['extensions'][PTR]['pointer']
    match = TINT.fullmatch(path)
    if not match:
        raise ValueError('Unsupported animation pointer: ' + path)
    return int(match[1])


def save(folder, meta, binary, inspect=None):
    """Write one consistent GLB and offline viewer. The caller selects a new destination."""
    scene = meta['scenes'][0]
    extra = scene['extras']
    form = extra['form']
    if inspect is None:
        inspect = extra.get('inspect') or ('甲板' if form == 'turtle' else '鱗')
    meta['buffers'][0]['byteLength'] = len(binary)
    header = json.dumps(meta, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    header += b' ' * (-len(header) % 4)
    prefix = (struct.pack('<5I', 0x46546C67, 2, 28 + len(header) + len(binary),
                          len(header), 0x4E4F534A) + header + struct.pack('<2I', len(binary), 0x004E4942))
    path = Path(__file__).resolve().parents[1] / 'templates' / 'viewer.html'
    template = path.read_text(encoding='utf-8-sig')
    if not extra['species'].strip():
        template = template.replace(' • @SCI@</title>', '</title>').replace('<i>@SCI@</i>', '')

    def focus(which):
        x, y, z, span = map(float, extra['focus'][which])
        return json.dumps([.04*y, .04*z, .04*(350-x), .04*span], allow_nan=False)

    values = dict(BONES=str(len(meta['skins'][0]['joints'])), GAIN=str(float(extra['svl_mm']) / 500),
                  HEAD=focus('head'), MACRO=focus('macro'), MOVE='Slither' if form == 'snake' else 'Walk',
                  MOTION='蛇行' if form == 'snake' else '歩行', INSPECT=escape(inspect),
                  SCI=escape(extra['species']), LABEL=escape(scene['name']))
    before, after = template.split('@DATA@')
    def fill(text):
        return re.sub(r'@([A-Z]+)@', lambda m: values[m[1]], text).encode('utf-8')

    before, after = fill(before), fill(after)
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / 'reptile.glb').open('wb') as glb:
        glb.write(prefix)
        glb.write(binary)
    with (folder / 'viewer.html').open('wb') as page, (folder / 'reptile.glb').open('rb') as glb:
        page.write(before)
        # Keep chunk sizes divisible by three to avoid padding inside a large data block.
        while block := glb.read(3 * 1024 * 1024):
            page.write(base64.b64encode(block))
        page.write(after)
    print(folder, len(prefix) + len(binary), 'bytes,', len(meta['meshes']), 'meshes,',
          len(meta['skins'][0]['joints']), 'bones,', [a['name'] for a in meta.get('animations', [])])

def select_variant(g, name=None):
    """Resolve one palette to ordinary glTF materials for fixed-colour renderers."""
    if name is None:
        return
    options = [v['name'] for v in g.get('extensions',{}).get(VAR,{}).get('variants',[])]
    if name not in options:
        raise ValueError(f'Unknown variant {name!r}, choose from {options}')
    chosen = options.index(name)
    for mesh in g['meshes']:
        for p in mesh['primitives']:
            for row in p.get('extensions',{}).get(VAR,{}).get('mappings',[]):
                if chosen in row['variants']:
                    p['material'] = row['material']
                    break
