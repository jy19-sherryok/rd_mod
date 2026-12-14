"""Private visual overrides applied after existing Chinese card registration."""
import json

from awacs.build_data import body
from fpv.build_data import ROOT, Edat, MEMBER
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import WORK, DIST, appearance, mesh

RECIPE=ROOT/'development/mod/chi_models.json'
MODELS={k:int(i) for i,row in json.loads(RECIPE.read_bytes()).items() for k in row['models']}
AIR={k for k,v in MODELS.items() if v in (1,2)}
LIVERIES=json.loads((ROOT/'development/mod/shared_liveries.json').read_bytes())['units']


def files():
    result=[RECIPE]
    for name in ['prepare_chi_models.py','segment_chi.py']:
        result.append(ROOT/'development/tools/model_probe'/name)
    for key in MODELS:
        base=WORK/'imports'/('chi-jets/'+key if key in AIR else 'c625/c625' if key=='C625E'
                             else 'chi-ground/'+key+'/cargo')
        atlas=WORK/'imports/shared/CHI'/(LIVERIES[key]['scheme']+'.png')
        result.extend([base.with_suffix('.fbx'),atlas,cache(key),
                       DIST.parent/f'source/units/XJU9_{key}_CHI.unit.wsd'])
    return result


def cache(key):
    return DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx'


def model(spec):
    return spec.get('appearance') or spec.get('vehicle') or spec.get('truck') or spec.get('rotary') or (
        'C625E' if spec['donor']==134901 else None)


def apply(packed,result,specs):
    # Never patch an appearance shared with a sibling, TEST, or the base game.
    compiled=APSEditor(Edat(DIST/'131544/NDF_Win.dat').get(MEMBER)).db
    sources={compiled.read(i).get('ClassNameForDebug'):i for i in range(len(compiled.o))
             if compiled.cls(i)=='TUniteAuSolDescriptor'}
    def template(key):
        src=compiled.read(sources['Unit_XJU9_'+key+'_CHI'])
        art=compiled.read(appearance(compiled,dict(src['Modules'])['ApparenceModel']))
        assert all(compiled.read(p['ref']).get('IdName')=='Landing Gear' for p in art.get('SubDepictions',[]))
        return art

    e=APSEditor(packed)
    d,ref=e.db,e.ref
    for card in result['cards']:
        spec=specs[card['id']]
        key=model(spec)
        if key not in MODELS:
            continue
        card.update(appearance=key,scheme=LIVERIES[key]['scheme'],model_source=MODELS[key])
        if 'appearance' not in spec and key!='DF17':
            continue
        prefix='chi2030/paint/'+key+'/'
        def own(i,part,**kwargs):
            return ref(e.patch(e.clone(i,prefix+part),**kwargs))
        mods=dict(d.read(card['unit'])['Modules'])
        app=body(d,mods['ApparenceModel'])
        dep=d.read(app)['Depiction']['ref']
        tid=appearance(d,mods['ApparenceModel'])
        base=d.read(tid)
        assert not base.get('SubDepictions')
        views=[]
        meshes={}
        for old,new in zip(base['DepictionAlternatives'],template(key)['DepictionAlternatives'],strict=True):
            before,after=d.read(old['ref']),compiled.read(new['ref'])
            path=compiled.read(after['MeshDescriptor']['ref'])['FileName']
            assert before['SelectorId']==after['SelectorId'] and 'XJU9_'+key+'_CHI' in path
            if path not in meshes:
                meshes[path]=own(before['MeshDescriptor']['ref'],path,FileName=path)
            views.append(own(old['ref'],before['SelectorId'],MeshDescriptor=meshes[path]))
        assert len(meshes)==3 and len(views)==6
        high=next(iter(meshes.values()))
        fields={'DepictionAlternatives':views}
        if key=='C625AB':
            old=mods['MissileCarriage']
            prior=d.read(body(d,old))['Connoisseur']
            gen,=base['SubDepictionGenerators']
            assert d.read(gen['ref'])['MissileCarriageConnoisseur']==prior
            con=own(prior['ref'],'inventory',MeshDescriptor=high)
            mods['MissileCarriage']=ref(e.selector(old['ref'],prefix+'rack',Connoisseur=con)[0])
            mods['TurretSkeleton']=own(mods['TurretSkeleton']['ref'],'skeleton',MeshDescriptor=high)
            fields['SubDepictionGenerators']=[own(gen['ref'],'generator',MissileCarriageConnoisseur=con)]
        elif key=='DF17':
            # The previous closed-box art had no carriage. Use the native
            # selector's visible/none pair and a private, one-slot inventory.
            assert 'MissileCarriage' not in mods and not base.get('SubDepictionGenerators')
            assert card['stocks'][0]==spec['slots'][0]['stock']==1
            con=d.read(52199)
            info,=con['WeaponInfos']
            station=own(info['ref'],'slot',WeaponIndex=1,Count=1)
            private=own(52199,'inventory',MeshDescriptor=high,WeaponInfos=[station])
            mods['MissileCarriage']=ref(e.selector(26883,prefix+'rack',Connoisseur=private)[0])
            gen=d.read(68147)
            src=gen['Missiles'][0]['ref']
            visual=d.read(src)['Depiction']['ref']
            show,hide=d.read(visual)['DepictionAlternatives']
            path=compiled.read(mesh(compiled,template('DF17LOAD'))['ref'])['FileName']
            assert 'XJU9_DF17LOAD_CHI' in path
            payload=own(d.read(show['ref'])['MeshDescriptor']['ref'],'load',FileName=path)
            visible=own(show['ref'],'visible',MeshDescriptor=payload)
            prop=own(d.read(visual)['Selector']['ref'],'property',PhysicalProperty='tourelle1_missile_1')
            choice=own(visual,'choice',DepictionAlternatives=[visible,hide],Selector=prop)
            item=own(src,'item',WeaponIndex=1,MissileIndex=1,Depiction=choice)
            fields['SubDepictionGenerators']=[own(68147,'generator',Missiles=[item],MissileCarriageConnoisseur=private)]
        art=own(tid,'template',**fields)
        carrier=own(dep,'depiction',DepictionTemplate=art)
        mods['ApparenceModel']=own(app,'app',Depiction=carrier)
        e.patch(card['unit'],Modules=list(mods.items()))
    return e.finish()


def verify(d,cards,specs):
    from weapon_targets.china import check_carriage
    used=set()
    groups={}
    for c in cards:
        spec=specs[c['id']]
        key=model(spec)
        if key not in MODELS:continue
        used.add(key)
        assert c['appearance']==key and c['model_source']==MODELS[key]
        group=groups.setdefault(MODELS[key],set())
        assert c['scheme'] not in group
        group.add(c['scheme'])
        mods=dict(d.read(c['unit'])['Modules'])
        art=d.read(appearance(d,mods['ApparenceModel']))
        assert not art.get('SubDepictions')
        names=[d.read(d.read(v['ref'])['MeshDescriptor']['ref'])['FileName'] for v in art['DepictionAlternatives']]
        assert len(names)==6 and len(set(names))==3 and names[:3]==names[3:]
        assert all('XJU9_'+key+'_CHI' in n for n in names)
        data=cache(key).read_bytes()
        scheme=LIVERIES[key]['scheme']
        assert c['scheme']==scheme and (WORK/'imports/shared/CHI'/(scheme+'.png')).read_bytes() in data
        if key in ('DF17','C625E','C625AB'):
            check_carriage(d,mods,art,data)
            gen,=art['SubDepictionGenerators']
            rows=[d.read(r['ref']) for r in d.read(gen['ref'])['Missiles']]
            idx,count=(1,1) if key=='DF17' else (2,8)
            assert len(rows)==count
            manager=d.read(body(d,mods['WeaponManager']))
            turret,=[d.read(t['ref']) for t in manager['TurretDescriptorList'] if d.read(t['ref'])['TagIndex']==idx]
            mount,=turret['MountedWeaponDescriptorList']
            mount=d.read(mount['ref'])
            slot=mount.get('SalvoStockIndex',0)
            assert manager['Salves'][slot]*d.read(mount['Ammunition']['ref'])['AffichageMunitionParSalve']==count
            for n,row in enumerate(rows,1):
                assert (row['WeaponIndex'],row['MissileIndex'])==(idx,n)
                choice=d.read(row['Depiction']['ref'])
                show,hide=choice['DepictionAlternatives']
                assert d.read(hide['ref'])=={'SelectorId':'none'}
                name=d.read(d.read(show['ref'])['MeshDescriptor']['ref'])['FileName']
                assert ('XJU9_DF17LOAD_CHI' in name if idx==1 else name.endswith('/OSA.Ase2NdfBin'))
            if idx==2:
                assert d.read(body(d,mods['TurretSkeleton']))['MeshDescriptor']==mesh(d,art)
        else:
            assert not art.get('SubDepictionGenerators')
    assert used==set(MODELS)-{'DF17LOAD'}
    print('PASS: CHI models, six views, per-loadout paint, 1 + 8 + 8 native store selectors')
