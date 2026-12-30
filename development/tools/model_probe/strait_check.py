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


def contact_check():
    """Measure three distinct contact patches, not just the lowest vertex."""
    import numpy as np
    with (OUT/'wheel_clearance.csv').open('w',encoding='utf-8-sig',newline='') as handle:
        writer=csv.writer(handle,lineterminator='\n')
        writer.writerow(['机体','阶段','机腹离地 m','低于轮底上方 10 cm 的纵距 m','横距 m','前轮偏差 m','左轮偏差 m','右轮偏差 m'])
        for name in sorted(strait.GEARS):
            for step in ('prepared','export','saved'):
                body,gear=(np.load(OUT/(p+name)/(step+'.npz'))['v'].reshape(-1,3) for p in ('BU','LGBU'))
                low=gear[:,2].min()
                mask=gear[:,2]<low+.1
                dx,dy,_=np.ptp(gear[mask],0)
                clearance=body[:,2].min()-low
                assert clearance>0,(name,step,clearance)
                gaps=[]
                if name in ('F35','F35C','C17','P8'):
                    x,y,z=gear.T
                    for patch in (abs(y)<.9,y<-.9,y>.9):
                        gaps.append(z[patch].min()-low)
                    assert max(gaps)<.105,(name,step,gaps)
                    if name.startswith('F35'):
                        assert dx>5.5 and 3.3<dy<4.25 and max(gaps)<.025,(name,step,dx,dy,gaps)
                writer.writerow([name,step,*[round(float(n),4) for n in [clearance,dx,dy,*gaps]]])


def card_check():
    from weapon_targets.build_data import APSEditor, MEMBER
    root = STAGE/'c625'
    texture = Edat(root/wz8.INTERFACE).get(r'pc\texture\pack\commoncomponents.ppk')
    # Check the embedded pack, not just the staging copy of each sprite.
    archive = root/'reserve-art.ppk'
    assert archive.read_bytes() == texture
    flags = Edat(archive)
    for directory, suffix in [('long', '.tgv'), ('normal', '_flag.tgv')]:
        base = 'pc\\texture\\assets\\2d\\interface\\common\\flags\\'+directory+'\\'
        host = 'norvege' if directory == 'long' else 'nor'
        assert flags.get(base+host+suffix) == flags.get(base+'roc'+suffix)
        assert flags.get(base+'sa'+suffix) != flags.get(base+'roc'+suffix)

    db = APSEditor(Edat(STAGE/'NDF_Win.dat').get(MEMBER)).db
    cards = record(STAGE/'report.json')['strait']['cards']
    from weapon_targets.china import dictionary
    from weapon_targets.weapon_art import BLUE_STORES
    from weapon_targets.weapon_icons import decode, filename, texture_entry
    from PIL import Image, ImageDraw
    artwork = Edat(root/'cards.ppk')
    from collections import defaultdict
    index = defaultdict(list)
    sprites = {}
    loc = Edat(STAGE/'ZZ_Win.dat')
    lang = dictionary(loc.get(r'pc\localisation\us\localisation\unites.dic'))
    first = {c['code']: c for c in cards if not c['index']}
    checked = 0
    thaad = []
    for card in cards:
        vehicles = [first[k] for k in card['rides']]
        order = [(db.read(v['unit']).get('UnitMovingType') == 6, v['price']) for v in vehicles]
        assert order == sorted(order), (card['code'], order)
        for slot in card['equipment']:
            ammo = db.read(slot['ammo'])
            ends = []
            for target in ('', 'HA', 'TBA', 'Bateaux'):
                lower = ammo.get('PorteeMinimale'+target, 0)
                upper = ammo.get('PorteeMaximale'+target, 0)
                assert 0 <= lower <= upper, (card['code'], slot['name'], target, lower, upper)
                ends.append(upper)
            assert any(ends), (card['code'], slot['name'])
            cap = ammo.get('PorteeMaximaleProjectile')
            assert not cap or cap >= max(ends), (card['code'], slot['name'], cap, ends)
            title = lang[bytes.fromhex(ammo['Name'])].decode('utf-16le')
            assert title == slot['name']
            sprite = BLUE_STORES[title]
            if sprite not in sprites:
                sprites[sprite] = decode(artwork.get(texture_entry(filename(sprite))))
            texture = db.read(ammo['InterfaceWeaponTexture']['ref'])['FileName']
            assert texture == filename(sprite), (card['code'], title, texture)
            description = lang[bytes.fromhex(ammo['Caliber'])].decode('utf-16le')
            index[title, description, sprite].append(card['name'])
            if slot['source'] == 85461:
                assert ammo.get('Guidance') != 1, card['code']
            if card['code'] == 'US192':
                thaad.append((slot['count'], ends))
            checked += 1
    assert thaad == [(8, [0, 520000, 0, 0])], thaad
    folder = OUT/'armory'
    folder.mkdir(exist_ok=True)
    sheet = Image.new("RGB", (6*148, 76*((len(sprites)+5)//6)+6), "#1c2b38")
    pen = ImageDraw.Draw(sheet)
    for j, key in enumerate(sorted(sprites)):
        x, y = 8 + j%6*148, 7 + j//6*76
        sheet.paste(sprites[key], (x, y))
        pen.text((x+2, y+52), key, fill="#eef5f7")
    sheet.save(folder/'weapons.png')
    with (folder/'weapons.csv').open('w', encoding='utf-8-sig', newline='') as out:
        w = csv.writer(out, lineterminator='\n')
        w.writerow(['武器', '游戏弹药说明', '剪影', '挂载次数', '兵牌'])
        for key, units in sorted(index.items()):
            w.writerow([*key, len(units), ' / '.join(units)])
    print('PASS', checked, 'weapon entries, THAAD and NOR normal/long flags',
          len(index), 'labels', len(sprites), 'sprites')


def audit(pack_path):
    """Run with RD_CHI_BATCH=ustw and the model_probe, audit, runtime and tools paths."""
    contact_check()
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
            photo = src if suit else record(folder/'rig.json').get('photo',src)
            refs = record(OUT/'refs'/photo/'sources.json')
            assert refs and all((OUT/'refs'/photo/r['path']).is_file() for r in refs), src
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
    card_check()
    audit(STAGE/'c625/130278/131544/ZZ_1.dat')
