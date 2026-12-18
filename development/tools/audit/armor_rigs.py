"""Run in background Blender after prepare_armor_refresh.py, before Toolkit import."""
from pathlib import Path
import bpy

ART=Path(__file__).resolve().parents[2]/'build/modeling/toolkit-workspace/imports/wz8'


def station(objects):
    # Compare the entire assembly relative to the mounting ring.
    base=objects['Tourelle_02'].matrix_world.inverted()
    result=[]
    for name in ('Tourelle_02_geometry','Axe_Canon_02','Canon_02_geometry','Fx_Tourelle2_Tir_01'):
        node=objects[name]
        mat=base@node.matrix_world
        result.extend(v for row in mat for v in row)
        if node.type=='MESH':
            result.extend(x for v in node.data.vertices for x in v.co)
    return result


def check_station_clearance(objects):
    from math import radians
    from mathutils import Matrix
    from mathutils.bvhtree import BVHTree

    def tree(name):
        obj=objects[name+'_geometry']
        return BVHTree.FromPolygons([obj.matrix_world@p.co for p in obj.data.vertices],
                                    [list(p.vertices) for p in obj.data.polygons])

    fixed=[tree(n) for n in ('Tourelle_01','TurretTrim','Basket')]
    ring=objects['Tourelle_02']
    original=ring.matrix_world.copy()
    assert objects['StationBase_geometry'].parent==objects['Tourelle_01']
    try:
        for yaw in range(0,360,10):
            ring.matrix_world=original@Matrix.Rotation(radians(yaw),4,'Z')
            bpy.context.view_layer.update()
            for name in ('Canon_02','Tourelle_02'):
                part=tree(name)
                assert not any(part.overlap(other) for other in fixed),(yaw,name)
    finally:
        ring.matrix_world=original
        bpy.context.view_layer.update()


ASSAULT=('Z96B','ZTL11','ZTD05')


def audit(key):
    bpy.ops.wm.open_mainfile(filepath=str(ART/(key+'.blend')),load_ui=False)
    objects=bpy.context.scene.objects
    meshes=[o for o in objects if o.type=='MESH']
    assert meshes and all(o.data.uv_layers.active for o in meshes)
    materials={o.active_material for o in meshes}
    mat,=materials
    assert mat.name.startswith('RD_Private_'+key)
    img,=[n.image for n in mat.node_tree.nodes if n.type=='TEX_IMAGE']
    assert not img.packed_file and Path(bpy.path.abspath(img.filepath)).resolve()==ART/(key+'_paint.png')
    assert not any('pilot' in o.name.lower() for o in objects)
    print(key,tuple(img.size),len(meshes),'parts')
    if key.startswith(('GJ','WZ')):
        assert not any(o.animation_data for o in objects)
        return
    z=min((o.matrix_world@v.co).z for o in meshes for v in o.data.vertices)
    print('ground',key,z)
    assert abs(z-.01)<.001
    if key in ('Z100','Z100FS','Q15','Z99A','Z99B'):
        assert objects['Bow_geometry'].parent.parent==objects['Chassis']
    if key=='Q15':
        assert objects['Coax_geometry'].parent==objects['Canon_01']
        assert objects['Canon_02_geometry'].parent==objects['Canon_02']
        assert objects['Tourelle_02'].matrix_world.translation.z>objects['Tourelle_01'].matrix_world.translation.z+1.8
    if key in ('Q15','Z99A','Z99B','Z100','Z100FS')+ASSAULT:
        gun=objects['Canon_01_geometry']
        muzzle=objects['Fx_Tourelle1_Tir_01'].matrix_world.translation
        assert abs(max((gun.matrix_world@v.co).x for v in gun.data.vertices)-muzzle.x)<.01
    if key in ('Q15','Z99A','Z99B'):
        assert all('Roue_'+s+str(n) in objects for s in 'GD' for n in range(1,7))
    if key in ASSAULT:
        assert tuple(img.size)==(4096,4096)
        for side in 'GD':
            count=4 if key=='ZTL11' else 6
            for n in range(1,count+1):
                wheel=objects[f'Roue_{side}{n}']
                assert wheel.parent.name==f'Roue_Elev_{side}{n}' and wheel.parent.parent==objects['Chassis']
        assert objects['Tourelle_02'].parent==objects['Tourelle_01']
        for n in (1,2):
            gun=objects[f'Canon_0{n}_geometry']
            assert gun.parent.parent.parent==objects[f'Tourelle_0{n}']
            muzzle=objects[f'Fx_Tourelle{n}_Tir_01'].matrix_world.translation
            assert abs(max((gun.matrix_world@v.co).x for v in gun.data.vertices)-muzzle.x)<.01
    if key=='Z99B':
        check_station_clearance(objects)
    if key in ('Z100FS','Z99A','Z99B'):
        return station(objects)


parts={k:audit(k) for k in ('Z100FS','Z99A','Z99B','Q15','ZBD04A','Z100','GJ11AT','GJ11LB','WZ8')+ASSAULT}
assert len(parts['Z99A'])!=len(parts['Z99B'])
assert max(abs(a-b) for a,b in zip(parts['Z100FS'],parts['Z99B'],strict=True))<1e-4
print('PASS: SCV and 99B share station geometry and firing point, all twelve textures are external')
