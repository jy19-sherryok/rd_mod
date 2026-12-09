"""Optional object/weapon and nested portrait resources for a release recipe."""
import hashlib
import io
import json
import struct
import zlib
from pathlib import Path

from PIL import Image, ImageOps
from formats import Edat, unpack_ndf, pack_ndf, replace_sections, u32
from reader import DB, db
from deck_rules import armored_deck_patches


def national_deck_patches(database, points):
    manager_ids = [i for i in range(len(database.o))
                   if database.cls(i) == 'TShowRoomDeckRuleManager']
    if len(manager_ids) != 1:
        raise ValueError('Expected one deck rule manager')
    manager = database.read(manager_ids[0])
    base = manager['DefaultActivationPoints']
    before, after = points['before'] - base, points['after'] - base
    patches = {}
    for _, country in manager['ModifiersForCountry']:
        oid = country['ref']
        if database.read(oid).get('ActivationPoints') != before:
            continue
        patches[oid] = {
            'object': oid,
            'fields': {'ActivationPoints': {'before': before, 'after': after}},
        }
    if not patches:
        raise ValueError('No national deck uses the requested starting point total')
    return list(patches.values())


def edit_objects(member, recipe, log):
    data, sections = unpack_ndf(member)
    checked = DB({n: bytes(data[o:o+s]) for n, (o, s) in sections.items()})
    objects = [bytearray(x) for x in checked.o]
    patches = list(recipe.get('objects', []))
    if 'national_deck_points' in recipe:
        patches.extend(national_deck_patches(checked, recipe['national_deck_points']))
    if 'armored_deck' in recipe:
        patches.extend(armored_deck_patches(checked, recipe['armored_deck']))
    aliases = {}
    expectations = []
    topo_o, topo_s = sections['TOPO']
    topo = bytearray(data[topo_o:topo_o+topo_s])
    for clone in recipe.get('clones', []):
        source = clone['source']
        dest = len(objects)
        raw = bytearray(objects[source])
        spans = {}
        checked.decode(source, spans)
        if 'DescriptorId' in spans:
            a, b = spans['DescriptorId']
            identity = hashlib.sha256(clone['key'].encode()).digest()[:16]
            if any(identity == bytes(x[a+4:b]) for x in objects if len(x) >= b):
                raise ValueError('Cloned descriptor identity collision')
            raw[a+4:b] = identity
        aliases[clone['key']] = dest
        objects.append(raw)
        if struct.pack('<I', source) in [topo[i:i+4] for i in range(0, len(topo), 4)]:
            topo.extend(struct.pack('<I', dest))
        log.append((clone['unit_id'], f'clone[{dest}]', '', '', source, clone['key']))
    def resolve(value):
        if isinstance(value,dict) and 'ref' in value:
            return {'ref':aliases.get(value['ref'],value['ref'])}
        if isinstance(value,list):return [resolve(v) for v in value]
        return value
    def encode(kind, value, template):
        head = struct.pack('<I',kind)
        if kind == 9:
            target = value['ref']
            return head + struct.pack('<III',0xbbbbbbbb,target,u32(objects[target],0))
        if kind in (26,29):return head + bytes.fromhex(value)
        if kind in (7, 28):return head + struct.pack('<I',checked.s.index(value))
        if kind == 34:
            left_kind = u32(template, 4)
            if left_kind not in (7, 28):
                raise ValueError('Unsupported pair key type')
            right_kind = u32(template, 12)
            return head + encode(left_kind, value[0], template[4:12]) + encode(right_kind, value[1], template[12:])
        if kind == 18:
            # Module maps use strings/references; deck modifiers use integer
            # category keys. Preserve the existing binary key and value types.
            if not value:
                return head + struct.pack('<I', 0)
            left_kind = u32(template, 8)
            if left_kind not in (2, 3, 7, 28):
                raise ValueError('Unsupported pair key type')
            right_kind = u32(template, 16)
            return head + struct.pack('<I', len(value)) + b''.join(
                encode(left_kind, k, template[8:16]) + encode(right_kind, v, template[16:])
                for k, v in value)
        if kind == 17:
            child_kind = u32(template,8)
            return head + struct.pack('<I',len(value)) + b''.join(encode(child_kind,v,template[8:]) for v in value)
        fmt = {0:'?',1:'B',2:'i',3:'I',4:'Q',5:'f',6:'d'}[kind]
        return head + struct.pack('<'+fmt,value)
    field_templates = {}
    def template_for(oid, field):
        key = checked.cls(oid), field
        if key not in field_templates:
            for other in range(len(checked.o)):
                if checked.cls(other) != key[0]:
                    continue
                spans = {}
                checked.decode(other, spans)
                if field in spans:
                    a, b = spans[field]
                    field_templates[key] = bytes(checked.o[other][a:b])
                    break
            else:
                raise ValueError(f'No existing typed template for {key}')
        return field_templates[key]
    for patch in patches:
        oid = patch['object']
        oid = aliases[oid] if isinstance(oid, str) else oid
        original_id = next((c['source'] for c in recipe.get('clones', [])
                            if aliases[c['key']] == oid), oid)
        spans = {}
        original = checked.decode(original_id, spans)
        for field, spec in sorted(patch['fields'].items(),key=lambda pair:spans.get(pair[0], (len(objects[oid]), 0))[0],reverse=True):
            before, after = spec['before'], spec['after']
            if original.get(field) != before:
                raise ValueError(f'Baseline mismatch {original_id}/{field}')
            raw = objects[oid]
            result = resolve(after)
            if field in spans:
                a, b = spans[field]
                kind = u32(raw, a)
                encoded = encode(kind,result,raw[a:b])
                raw[a:b] = encoded
            else:
                # Omitted properties use engine defaults (e.g. stock slot 0).
                # Add only a property already registered on this exact class,
                # deriving its binary type from another real object.
                template = template_for(original_id, field)
                kind = u32(template, 0)
                encoded = encode(kind, result, template)
                owner = checked.c.index(checked.cls(original_id))
                prop = checked.p.index((field, owner))
                raw.extend(struct.pack('<I', prop) + encoded)
            if kind in (5,6):result=struct.unpack_from('<'+{5:'f',6:'d'}[kind],encoded,4)[0]
            expectations.append((oid, field, result))
            log.append((patch.get('unit_id', ''), f'object[{oid}].{field}', '', '', before, result))
    for patch in recipe.get('action_refs', []):
        oid = patch['object']
        spans = {}
        checked.decode(oid, spans)
        a, b = spans[patch['field']]
        old, new = patch['before'], patch['after']
        new = aliases.get(new,new)
        old_ref = struct.pack('<IIII', 9, 0xbbbbbbbb, old, u32(objects[old], 0))
        new_ref = struct.pack('<IIII', 9, 0xbbbbbbbb, new, u32(objects[new], 0))
        field = bytes(objects[oid][a:b])
        if field.count(old_ref) != 1:
            raise ValueError('Ambiguous action replacement')
        objects[oid][a:b] = field.replace(old_ref, new_ref)
        log.append((patch['unit_id'], f'object[{oid}].{patch["field"]}', '', '', old, new))
    chnk_o, chnk_s = sections['CHNK']
    chnk = bytearray(data[chnk_o:chnk_o+chnk_s])
    struct.pack_into('<I', chnk, 4, len(objects))
    out = replace_sections(data, sections, {'OBJE': b''.join(bytes(x)+b'\xab'*4 for x in objects),
                                           'CHNK': chnk, 'TOPO': topo})
    packed = bytes(pack_ndf(out))
    unpacked, parts = unpack_ndf(packed)
    readback = DB({n: bytes(unpacked[o:o+s]) for n,(o,s) in parts.items()})
    for oid, field, expected in expectations:
        if readback.read(oid)[field] != expected:
            raise ValueError(f'Object readback failed {oid}/{field}')
    changed = set(aliases.values()) | {p['object'] for p in recipe.get('action_refs', [])}
    changed |= {aliases.get(p['object'], p['object']) for p in patches}
    if any(readback.o[i] != checked.o[i] for i in range(len(checked.o)) if i not in changed):
        raise ValueError('Unexpected object modified')
    for patch in recipe.get('action_refs', []):
        actions = readback.read(patch['object'])[patch['field']]
        expected = {'ref':aliases.get(patch['after'],patch['after'])}
        def contains(value):
            return value == expected or (isinstance(value,list) and any(contains(v) for v in value))
        if not contains(actions):raise ValueError('Missing replacement reference')
    return packed


def encode_bc1(image):
    """Encode opaque 4x4 blocks using a principal color axis and RGB565 endpoints."""
    out = bytearray()
    def rgb565(c):
        return (round(c[0]*31/255)<<11) | (round(c[1]*63/255)<<5) | round(c[2]*31/255)
    def expand(c):
        return ((c>>11)*255//31, ((c>>5)&63)*255//63, (c&31)*255//31)
    for y in range(0, image.height, 4):
        for x in range(0, image.width, 4):
            pixels = [image.getpixel((min(x+dx,image.width-1),min(y+dy,image.height-1)))
                      for dy in range(4) for dx in range(4)]
            mean = [sum(p[k] for p in pixels)/16 for k in range(3)]
            centered = [[p[k]-mean[k] for k in range(3)] for p in pixels]
            cov = [[sum(p[a]*p[b] for p in centered) for b in range(3)] for a in range(3)]
            axis = [1.,1.,1.]
            for _ in range(8):
                v = [sum(cov[a][b]*axis[b] for b in range(3)) for a in range(3)]
                norm = sum(c*c for c in v)**0.5
                if norm == 0: break
                axis = [c/norm for c in v]
            ranked = sorted(pixels,key=lambda p:sum(p[k]*axis[k] for k in range(3)))
            c0,c1 = sorted((rgb565(ranked[0]),rgb565(ranked[-1])),reverse=True)
            if c0 == c1:
                if c0 < 65535: c0 += 1
                else: c1 -= 1
            a,b = expand(c0),expand(c1)
            palette = [a,b,tuple((2*a[k]+b[k])//3 for k in range(3)),
                       tuple((a[k]+2*b[k])//3 for k in range(3))]
            indices = 0
            for i,pixel in enumerate(pixels):
                nearest = min(range(4),key=lambda j:sum((pixel[k]-palette[j][k])**2 for k in range(3)))
                indices |= nearest << (2*i)
            out.extend(struct.pack('<HHI',c0,c1,indices))
    return bytes(out)


def portrait(original, image_path, preview):
    # Keep the retail card's dimensions and BC1 pixel format, including ZIPO framing.
    if struct.unpack_from('<II', original) != (2, 1):
        raise ValueError('Unsupported portrait version')
    width, height, iw, ih, mips, fmt_len = struct.unpack_from('<IIIIHH', original, 8)
    if (width,height) != (iw,ih) or mips != 1 or original[28:28+fmt_len] != b'DXT1':
        raise ValueError('Unsupported portrait format')
    image = ImageOps.fit(Image.open(image_path).convert('RGB'), (width,height),
                         method=Image.Resampling.LANCZOS, centering=(0.5,0.56))
    image.save(preview)
    pixels = encode_bc1(image)
    expected = ((width+3)//4)*((height+3)//4)*8
    if len(pixels) != expected:
        raise ValueError('Portrait payload length')
    payload = b'ZIPO' + struct.pack('<I', len(pixels)) + zlib.compress(pixels, 9)
    head = bytearray(original[:56])
    head[32:48] = hashlib.md5(image_path.read_bytes()).digest()
    struct.pack_into('<II', head, 48, 56, len(payload))
    out = bytes(head) + payload + bytes(-len(payload)%4)
    if zlib.decompress(out[64:56+len(payload)]) != pixels:
        raise ValueError('Portrait compression readback')
    # Decode the generated BC1 once to catch a broken DDS encoder without launching the game.
    header = bytearray(128)
    header[:4] = b'DDS '
    struct.pack_into('<7I',header,4,124,0x81007,height,width,len(pixels),0,0)
    struct.pack_into('<II4s',header,76,32,4,b'DXT1')
    struct.pack_into('<I',header,108,0x1000)
    Image.open(io.BytesIO(bytes(header)+pixels)).save(preview.with_stem(preview.stem+'-bc1'))
    return out


def edit_portraits(recipe, dev, game, build, log):
    result = []
    for group in recipe.get('portraits', []):
        path = game / group['archive']
        outer = Edat(path)
        if hashlib.sha256(outer.data).hexdigest() != group['original_sha256']:
            raise ValueError('Unsupported portrait archive baseline')
        nested = build / 'commoninterface-original.ppk'
        nested.write_bytes(outer.get(group['member']))
        inner = Edat(nested)
        edits = {}
        for item in group['items']:
            image_path = dev / 'mod/assets' / item['image']
            key = item['texture']
            original = inner.get(key)
            edits[key] = portrait(original, image_path, build / (image_path.stem+'-card.png'))
            log.append((item['unit_id'], 'TextureForInterface', '', '',
                        hashlib.sha256(original).hexdigest(), hashlib.sha256(edits[key]).hexdigest()))
        target = build / 'commoninterface-mod.ppk'
        inner.write(target, edits)
        check = Edat(target)
        if any(check.get(n) != edits.get(n, inner.get(n)) for n in inner.entries):
            raise ValueError('Nested portrait archive readback')
        result.append((path, outer, {group['member']:target.read_bytes()}))
    return result
