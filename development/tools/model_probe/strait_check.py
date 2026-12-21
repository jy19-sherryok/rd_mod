"""Generate local, model-by-model inspection records from the final packed archives."""
import csv
import json
from pathlib import Path

from batch46_packed import audit_lods
from strait_mesh import OUT, SIZES, names
from weapon_targets import riflemen, strait, wz8
from weapon_targets.build_data import STAGE, Edat

UNIFORM = dict(TARM='TWHEAVY', TLIT='TWLIGHT', UARM='HEAVY', ULIT='LIGHT', UMAR='MAR', USOF='SOF')


def record(path):
    return json.loads(path.read_bytes())


def views(path):
    check = record(path)
    assert len(check['views']) == 12, path
    assert sum(v[2] for v in check['views']) > 0, path
    return check


def audit(pack_path):
    """Run with RD_CHI_BATCH=ustw and the model_probe, audit, runtime and tools paths."""
    lods = OUT/'final_lods.json'
    audit_lods(pack_path, names(SIZES), dest=lods, cache=OUT)
    packed = record(lods)
    assets = Edat(pack_path)
    riflemen.verify_skeletons(assets.get(r'pc\mesh\pack\gfxdescriptor\skeleton_all.spk'))
    riflemen.verify_meshes(assets.get(r'pc\mesh\pack\gfxdescriptor\mesh_all.spk'), wz8.check_airframe_buffer)
    with (OUT/'inspection.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['部件','来源','参考图数','源面数','成品面数','包围盒 XYZ','单位','近共面像素峰值',
                    '平行近面像素峰值','退化候选数','有向体积','源与成品视角数','回读','待实测'])
        for key in strait.KEYS:
            folder = OUT/key
            suit = key in strait.SUITS
            src = UNIFORM[key[2:-1]] if suit else record(folder/'rig.json')['source']
            refs = record(OUT/'refs'/src/'sources.json')
            assert refs and all((OUT/'refs'/src/r['path']).is_file() for r in refs), src
            raw = views(OUT/'in'/src/'source.json')
            assembled = views(folder/'check.json')
            if suit:
                check = assembled
                status = '三级骨架、41 骨矩阵和边界'
                todo = '手持物、帽沿、肩部和蹲卧动作'
            else:
                check = views(folder/'saved.json')
                assert len(packed[key]['lods']) == 3
                status = '三级索引、尺寸、材质缓冲和挂点'
                todo = '旋转闪烁、背面透空、活动关节及发射位置'
                if key.startswith('LG'):
                    todo = '机腹遮挡、轮胎接地及飞行隐藏'
                if key == 'LGBUP8':
                    todo += '，开口网格的有向体积为负，需从轮舱内复查'
            w.writerow([key,src,len(refs),raw['faces'],check['faces'],
                        ' × '.join(f'{n:.3f}' for n in check['size']), '骨架单位' if suit else '米',
                        *[max(v[i] for v in check['views']) for i in (3,4)],
                        check['degenerate'],round(check['volume'],5),'12 + 12',status,todo])
    print('PASS', len(strait.KEYS), 'local model records', OUT/'inspection.csv')


if __name__ == '__main__':
    audit(STAGE/'c625/130278/131544/ZZ_1.dat')
