"""In-memory four-channel SAM experiment. No archive, deployment or runtime edits."""
from collections import Counter
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from weapon_targets import fleet
from weapon_targets.aps import APSEditor
from weapon_targets.build_data import STAGE


def choose(order, flying=(), channels=4):
    """One simulation step, one ship. Input contains eligible targets in threat order."""
    active = Counter(flying)
    result = []
    for _ in range(channels):
        # Give each eligible target a first round before assigning a second.
        target = min((t for t in order if active[t] < 2), key=active.__getitem__,
                     default=None)
        if target is None:
            break
        result.append(target)
        active[target] += 1
    return result


def probe(data, report):
    e = APSEditor(data)
    d = e.db
    for uid, stock, total in ((139313, 2, 88), (151715, 3, 80)):
        prefix = f'probe/{uid}/'
        manager = fleet.wm(d, uid)
        banks = list(manager['Salves'])
        tr, mount, ammo = [row for row in fleet.mounts(d, uid)
                           if row[1].get('SalvoStockIndex') == stock][0]
        assert d.read(ammo)['IsFireAndForget']
        assert banks[stock] * d.read(ammo)['NbTirParSalves'] == total
        # Preserve the user-facing battery index, test four independent stocks
        # and timers. Use one-shot bursts so a salvo cannot bypass the cap.
        a = e.patch(e.clone(ammo, prefix+'round'), NbTirParSalves=1,
                    AffichageMunitionParSalve=1)
        turrets = [x for x in manager['TurretDescriptorList'] if x['ref'] != tr]
        original = d.read(tr)['MountedWeaponDescriptorList']
        source, = [x['ref'] for x in original if d.read(x['ref']) == mount]
        for j, slot in enumerate((stock, 20, 21, 22)):
            if j:
                assert banks[slot] == -1
            banks[slot] = total // 4
            m = e.patch(e.clone(source, prefix+f'mount{j}'), SalvoStockIndex=slot,
                        Ammunition=e.ref(a))
            items = [e.ref(m)]
            if j == 0:
                items.extend(x for x in original if x['ref'] != source)
            tag = len(manager['TurretDescriptorList'])+j if j else d.read(tr)['TagIndex']
            t = e.patch(e.clone(tr, prefix+f'turret{j}'), MountedWeaponDescriptorList=items,
                        TagIndex=tag, Tag=f'tourelle{tag}')
            turrets.append(e.ref(t))
        mods = dict(d.read(uid)['Modules'])
        mods['WeaponManager'] = e.ref(e.selector(mods['WeaponManager']['ref'],prefix+'manager',
                                                TurretDescriptorList=turrets,Salves=banks)[0])
        e.patch(uid, Modules=list(mods.items()))
    _, after = e.finish()
    for uid, idx, total in ((139313, 2, 88), (151715, 3, 80)):
        channels = [(t, m, a) for t, m, a in fleet.mounts(after, uid)
                    if m.get('SalvoStockIndex') in (idx,20,21,22)]
        assert len(channels) == len({after.read(t)['TagIndex'] for t,m,a in channels}) == 4
        stocks = fleet.wm(after, uid)['Salves']
        assert stocks[fleet.SLOT] == 8
        assert sum(stocks[m['SalvoStockIndex']] * after.read(a)['NbTirParSalves']
                   for t,m,a in channels) == total
        print(report['fleet']['spec']['loadouts'][str(uid)]['ship'], len(channels), total)


if __name__ == '__main__':
    for count, expected in enumerate(([], [0,0], [0,1,0,1], [0,1,2,0], [0,1,2,3], [0,1,2,3])):
        assert choose(range(count)) == expected
    assert choose([0,1,2], [0,0,1]) == [2,1,2]
    assert choose([0], [0,0]) == []
    probe((STAGE/'before-ew.ndfbin').read_bytes(),json.loads((STAGE/'report.json').read_bytes()))
    print('PASS data and allocation prototype only, no gameplay callbacks')
