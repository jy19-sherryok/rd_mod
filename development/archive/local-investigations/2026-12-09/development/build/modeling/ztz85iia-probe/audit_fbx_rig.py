import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from io_scene_fbx import parse_fbx


output, *inputs = sys.argv[sys.argv.index('--') + 1:]
report = {}
transform_properties = {
    b'Lcl Translation', b'Lcl Rotation', b'Lcl Scaling', b'RotationOrder',
    b'PreRotation', b'PostRotation', b'GeometricTranslation', b'GeometricRotation',
    b'GeometricScaling', b'RotationPivot', b'ScalingPivot',
}

for filename in inputs:
    root, version = parse_fbx.parse(filename)
    objects = next(el for el in root.elems if el.id == b'Objects')
    by_id = {el.props[0]: el for el in objects.elems if el.props}
    connections = next(el for el in root.elems if el.id == b'Connections')
    parents = defaultdict(list)
    children = defaultdict(list)
    for link in connections.elems:
        if link.props[0] == b'OO':
            _, child, parent = link.props
            parents[child].append(parent)
            children[parent].append(child)

    def name(uid):
        return by_id[uid].props[1].split(b'\0\1')[0].decode() if uid in by_id else str(uid)

    models = {}
    for uid, obj in by_id.items():
        if obj.id != b'Model':
            continue
        properties = next((el for el in obj.elems if el.id == b'Properties70'), None)
        transforms = ({p.props[0].decode(): p.props[4:] for p in properties.elems
                       if p.props[0] in transform_properties} if properties else {})
        models[name(uid)] = dict(type=obj.props[2].decode(), parents=[name(p) for p in parents[uid]], transforms=transforms)

    skins = defaultdict(list)
    for uid, obj in by_id.items():
        if obj.id != b'Deformer' or obj.props[2] != b'Cluster':
            continue
        weights = next((len(el.props[0]) for el in obj.elems if el.id == b'Weights'), 0)
        link = next((list(el.props[0]) for el in obj.elems if el.id == b'TransformLink'), [])
        bones = [name(c) for c in children[uid] if by_id[c].id == b'Model']
        for skin in parents[uid]:
            for geometry in parents[skin]:
                for mesh in parents[geometry]:
                    skins[name(mesh)].append(dict(bones=bones, weights=weights, link=link))

    globals_element = next(el for el in root.elems if el.id == b'GlobalSettings')
    settings = {p.props[0].decode(): p.props[4:] for p in globals_element.elems[0].elems
                if re.search(b'Axis|UnitScale', p.props[0])}
    report[Path(filename).name] = dict(version=version, settings=settings, models=models, skins=skins)

Path(output).write_text(json.dumps(report, indent=2), encoding='utf-8')
