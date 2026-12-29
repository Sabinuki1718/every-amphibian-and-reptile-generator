"""Repaint existing UV slots or package aligned siblings. Intended only for this kit's GLBs."""
import argparse
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image
from package_glb import VAR, PTR, ACTIONS, load, view, save, tint_slot


def slots(material):
    p = material['pbrMetallicRoughness']
    for obj, key in ((p, 'baseColorTexture'), (p, 'metallicRoughnessTexture'),
                     (material, 'normalTexture')):
        if key in obj:
            yield obj[key]


def validate(g, combined=False):
    """Reject incompatible layouts instead of dropping channels, surfaces or mappings."""
    if len(g['scenes']) != 1 or len(g['skins']) != 1 or len(g['skins'][0]['joints']) > 58:
        raise ValueError('Expected one scene and one rig with at most 58 joints')
    allowed = {PTR, VAR} if combined else {PTR}
    if (set(g.get('extensionsUsed', ())) | set(g.get('extensions', {}))) - allowed:
        raise ValueError('Unsupported extension or already combined file. Use separate original exports.')
    form = g['scenes'][0]['extras']['form']
    if any(a['name'] not in ACTIONS[form] for a in g.get('animations', [])):
        raise ValueError('Unknown action. Extend the player and ACTIONS first.')
    for mesh in g['meshes']:
        if any('targets' in p for p in mesh['primitives']):
            raise ValueError('Shape keys need a dedicated player')
        if len(mesh['primitives']) != 1:
            raise ValueError('Expected a single primitive for each mesh in this kit')
    for m in g['materials']:
        if any(k in m for k in ('extensions', 'occlusionTexture', 'emissiveTexture')):
            raise ValueError('Unsupported additional texture or material extension')
        for slot in slots(m):
            if not 0 <= slot['index'] < len(g['textures']):
                raise ValueError('Invalid texture slot')
    for t in g['textures']:
        if not 0 <= t['source'] < len(g['images']):
            raise ValueError('Invalid image slot')
    for im in g['images']:
        if 'bufferView' not in im or im['mimeType'] not in ('image/jpeg', 'image/png'):
            raise ValueError('Use embedded PNG or JPEG textures')
    if any(a.get('byteOffset', 0) or 'sparse' in a or 'byteStride' in g['bufferViews'][a['bufferView']]
           for a in g['accessors']):
        raise ValueError('Use the original tightly packed accessors')
    for clip in g.get('animations', []):
        if any(s['input'] != clip['samplers'][0]['input'] or s.get('interpolation','LINEAR')!='LINEAR'
               for s in clip['samplers']):
            raise ValueError('Use one linear timeline for each action')
        for c in clip['channels']:
            if c['target']['path'] not in ('translation','rotation','scale','pointer'):
                raise ValueError('Only joint TRS and material tint channels are supported')
            if c['target']['path'] == 'pointer':
                index = tint_slot(c['target'])
                if index >= len(g['materials']) or PTR not in g.get('extensionsUsed', []):
                    raise ValueError('Invalid animated material')


def structure(g, raw):
    # Compare the actual data, not only accessor numbers, time counts or bounding boxes.
    result = {k: g.get(k) for k in ('nodes', 'meshes', 'skins', 'accessors', 'animations', 'samplers',
                                     'textures', 'extensionsUsed', 'extensionsRequired')}
    result['dimensions and rig'] = {k: v for k,v in g['scenes'][0]['extras'].items()
                                    if k in ('form','species','svl_mm','tail_mm','individual_scales','focus')}
    result['material layout'] = [(m.get('name'), list(slots_layout(m))) for m in g['materials']]
    result['image layout'] = [im['bufferView'] for im in g['images']]
    result['accessor bytes'] = [sha256(view(g,raw,a['bufferView'])).digest() for a in g['accessors']]
    return result


def slots_layout(m):
    p = m['pbrMetallicRoughness']
    return ('baseColorTexture' in p, 'metallicRoughnessTexture' in p, 'normalTexture' in m)


def metadata_image(raw):
    with Image.open(BytesIO(raw)) as im:
        if im.format not in ('PNG','JPEG'):
            raise ValueError('Use PNG or JPEG')
        result = im.size, Image.MIME[im.format]
        im.verify()
    return result


def repaint(args):
    g, buf = load(args.base)
    validate(g)
    original = structure(g,buf)
    changes = {}
    for name, source in args.image:
        matches = [im for im in g['images'] if im.get('name') == name]
        if len(matches) != 1:
            raise ValueError(f'Expected one image named {name!r}, found {len(matches)}')
        img = matches[0]
        i = img['bufferView']
        if i in changes:
            raise ValueError('Duplicate map name')
        data = Path(source).read_bytes()
        size, mime = metadata_image(data)
        if size != metadata_image(view(g,buf,i))[0]:
            raise ValueError(f'Keep the dimensions and UV layout of {name}')
        img['mimeType'] = mime
        changes[i] = data
    if args.skin or args.scatter is not None:
        if args.skin and not (0 <= args.skin[0] <= 1 and 0 <= args.skin[1] <= 2):
            raise ValueError('Use roughness in [0,1] and normal strength in [0,2]')
        if args.scatter is not None and not 0 <= args.scatter <= 1:
            raise ValueError('Use scattering in [0,1]')
        # Include the same skin on a moving throat, not a separate horn or shell atlas.
        skin = g['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
        for m in g['materials']:
            p = m['pbrMetallicRoughness']
            if 'normalTexture' in m and p.get('baseColorTexture',{}).get('index') == skin:
                if args.skin:
                    p['roughnessFactor'],m['normalTexture']['scale'] = args.skin
                if args.scatter is not None:
                    m.setdefault('extras',{})['scattering'] = args.scatter
    elif not changes:
        raise ValueError('Specify --image, --skin or --scatter')
    g['scenes'][0]['name'] = args.label
    g['scenes'][0]['extras'].pop('morph',None)
    out = bytearray()
    for i,v in enumerate(g['bufferViews']):
        data = changes[i] if i in changes else view(g,buf,i)
        v.update(byteOffset=len(out),byteLength=len(data))
        out.extend(data)
        out.extend(bytes(-len(out)%4))
    if structure(g,out) != original:
        raise ValueError('A buffer other than a texture was modified')
    save(args.output,g,out)


def pack(args):
    labels = [name.strip() for name,_ in args.variant]
    if len(labels) < 2 or not all(labels) or len(set(labels)) != len(labels):
        raise ValueError('Use at least two unique, non-empty names')
    g, raw = load(args.variant[0][1])
    validate(g)
    # Freeze the reference before appending images, material slots or variant channels.
    reference = deepcopy(structure(g,raw))
    buf = bytearray(raw)
    image_cache = {(im['mimeType'],sha256(view(g,raw,im['bufferView'])).digest()):i
                   for i,im in enumerate(g['images'])}
    count = len(g['materials'])
    table = [list(range(count))]
    used = {m['primitives'][0]['material'] for m in g['meshes']}
    palettes = [[g['materials'][i] for i in sorted(used)]]
    for label, (_, path) in zip(labels[1:],args.variant[1:]):
        alt, binary = load(path)
        validate(alt)
        for key, value in structure(alt,binary).items():
            if reference[key] != value:
                raise ValueError(f'{label}: {key} differs from the base. Repaint the original UV layout.')
        indices = []
        for t in alt['textures']:
            im = alt['images'][t['source']]
            payload = view(alt,binary,im['bufferView'])
            key = im['mimeType'],sha256(payload).digest()
            if key not in image_cache:
                metadata_image(payload)
                image_cache[key] = len(g['images'])
                g['images'].append(dict(im,bufferView=len(g['bufferViews'])))
                g['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(payload)))
                buf.extend(payload)
                buf.extend(bytes(-len(buf)%4))
            texture = dict(t,source=image_cache[key])
            if texture not in g['textures']:
                g['textures'].append(texture)
            indices.append(g['textures'].index(texture))
        mapping = list(range(count))
        palette = []
        for i in sorted(used):
            m = deepcopy(alt['materials'][i])
            for slot in slots(m):
                slot['index'] = indices[slot['index']]
            palette.append(dict(m))
            if m != g['materials'][i]:
                mapping[i] = len(g['materials'])
                m['name'] = m.get('name','Material') + ' • ' + label
                g['materials'].append(m)
        if palette in palettes:
            raise ValueError(f'{label}: no different material on any visible part')
        palettes.append(palette)
        table.append(mapping)
        print(label, 'matches geometry, rig and motion;', sum(i!=j for i,j in enumerate(mapping)), 'materials added')
    g.setdefault('extensionsUsed',[]).append(VAR)
    g.setdefault('extensions',{})[VAR] = {'variants':[{'name':n} for n in labels]}
    scene = g['scenes'][0]
    if args.label:
        scene['name'] = args.label
    scene['extras'].pop('morph',None)
    scene['extras']['morphs'] = labels
    for mesh in g['meshes']:
        p = mesh['primitives'][0]
        i = p['material']
        groups = {}
        for j,row in enumerate(table):
            groups.setdefault(row[i],[]).append(j)
        if len(groups)>1:
            p.setdefault('extensions',{})[VAR] = {
                'mappings':[dict(material=mat,variants=members) for mat,members in groups.items()]}
    for clip in g.get('animations',[]):
        for channel in list(clip['channels']):
            if channel['target']['path'] != 'pointer':
                continue
            base = tint_slot(channel['target'])
            for slot in sorted({row[base] for row in table} - {base}):
                extra = deepcopy(channel)
                extra['target']['extensions'][PTR]['pointer'] = f'/materials/{slot}/pbrMetallicRoughness/baseColorFactor'
                clip['channels'].append(extra)
    validate(g,combined=True)
    save(args.output,g,buf)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command',required=True)
    p = commands.add_parser('repaint',help='Replace complete UV images with matching dimensions')
    p.add_argument('base',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--label',required=True)
    p.add_argument('--image',action='append',nargs=2,metavar=('MAP_NAME','FILE'),default=[])
    p.add_argument('--skin',nargs=2,type=float,metavar=('ROUGHNESS','NORMAL_SCALE'))
    p.add_argument('--scatter',type=float,help='Skin scattering hint in [0,1] for the included renderers')
    q = commands.add_parser('pack',help='Combine two or more single-colour GLBs in order')
    q.add_argument('output',type=Path)
    q.add_argument('--variant',action='append',nargs=2,metavar=('LABEL','GLB_OR_FOLDER'),required=True)
    q.add_argument('--label',help='Override scene name')
    args = parser.parse_args()
    if any((args.output/f).exists() for f in ('reptile.glb','viewer.html')):
        parser.error('Select a fresh output directory to keep approved files intact')
    try:
        (repaint if args.command == 'repaint' else pack)(args)
    except (ValueError, OSError, KeyError, IndexError) as e:
        parser.error(str(e))


if __name__ == '__main__':
    main()
