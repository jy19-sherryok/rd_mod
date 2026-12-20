"""Private, tag-selected recolours of retail shot, muzzle and flight events."""
from collections import defaultdict

from awacs.build_data import body
from weapon_targets.aps import APSEditor
from weapon_targets.artillery_fx import BASE, expose
from weapon_targets.c625 import appearance
from weapon_targets.link_atgm_fx import RGB
from weapon_targets.shot_fx import paths

BANK = r'pc\ndf\patchable\vfx_bank.ndfbin'
FLASH = ('$', 'VFX_Bank', 'BANK_MuzzleFlash')
BLUE_FLASH = FLASH[:-1]+('RD_LinkMuzzleFlash',)
KEY = 'weapon-targets/link-colour/'
OBSERVER = ('ScannerConfiguration', 'Scanner', 'Visibility')


def observer_modules(db, tags):
    donor, = (a['entity'] for a in tags['ammo'] if a.get('name') == 'LINK')
    modules = dict(db.read(donor)['Modules'])
    return {key: modules[key] for key in OBSERVER}


def selected(tags):
    return {r['id'] for r in tags['ammo'] if 'DATALINK' in r['tags']
            and {'BOMB','SHELL','DIRECT','MISSILE'}.intersection(r['tags'])
            and 'ROCKET' not in r['tags']}


def copy(editor,i,**changes):
    key=KEY+str(len(editor.objects))
    return editor.ref(editor.patch(editor.clone(i,key),**changes))


def recolour(editor, source, path, blue, rgb, flash=None):
    """Copy only ancestors of changed RGB inputs. Keep the native event timeline."""
    cache={}
    db=editor.db

    def visit(v):
        if isinstance(v,list):
            return [visit(x) for x in v]
        if not isinstance(v,dict) or 'ref' not in v:
            return v
        i=v['ref']
        if i in cache:
            return cache[i]
        cache[i]=v
        fields=db.read(i)
        name=fields.get('_ShortDatabaseName','').lower()
        if any(s in name for s in ('impact','smoke','dust','douille','debris')):
            return v
        changes={}
        if fields.get('Field')=={'import':rgb}:
            for prop in ('InitFunction','EvolveFunction'):
                if prop in fields:
                    changes[prop]=blue
        elif flash and fields.get('Action')=={'import':flash[0]}:
            changes['Action']={'import':flash[1]}
        else:
            for k,value in fields.items():
                if k in ('OnDeathHandler','OnCollisionHandler','SoundDesc','SoundDescLR'):
                    continue
                if k=='NamedParams':
                    new=[[n,blue if n in ('BANK_StartColorRGB','BANK_EndColorRGB','BANK_color')
                          else val] for n,val in value]
                else:
                    new=visit(value)
                if new!=value:
                    changes[k]=new
        if changes:
            if i==source:
                changes['_ShortDatabaseName']=path[-1]
            cache[i]=copy(editor,i,**changes)
        return cache[i]

    root=visit(editor.ref(source))['ref']
    if root!=source and root not in editor.topo:
        editor.topo.append(root)
    return root


def mount_events(db,linked):
    """Map the real effect tag, including continuous cannon fire (tir_c)."""
    for uid in range(len(db.o)):
        if db.cls(uid)!='TUniteAuSolDescriptor':
            continue
        mods=dict(db.read(uid)['Modules'])
        if not {'ApparenceModel','WeaponManager'}<=mods.keys():
            continue
        manager=db.read(body(db,mods['WeaponManager']))
        bindings=defaultdict(set)
        for turret in manager.get('TurretDescriptorList',[]):
            for weapon in db.read(turret['ref']).get('MountedWeaponDescriptorList',[]):
                w=db.read(weapon['ref'])
                bindings[w.get('EffectTag')].add(w['Ammunition']['ref'])
        for tag,aids in bindings.items():
            if aids & linked:
                if not aids<=linked:
                    raise ValueError(f'Mixed LINK and retail event on {uid}: {tag}')
                yield uid,tag,aids


def build(packed,effects,bank,report,tags):
    e,f,b=map(APSEditor,(packed,effects,bank))
    db=e.db
    linked=selected(tags)
    imports={i:p for p,i in paths(packed,'IMPR').items()}
    roots=paths(effects,'EXPR')
    params=paths(effects,'IMPR')
    flash=(params[FLASH],len(params))
    bank_root=paths(bank,'EXPR')[FLASH]
    new_flash=recolour(b,bank_root,BLUE_FLASH,copy(b,914,Value=RGB),25)
    assert new_flash!=bank_root
    blue=copy(f,1043,Value=RGB)
    exports={}
    events=[]
    cache={}

    def rewrite(value):
        if isinstance(value,list):
            return [rewrite(v) for v in value]
        if not isinstance(value,dict) or 'ref' not in value:
            return value
        i=value['ref']
        if i in cache:
            return cache[i]
        fields=db.read(i)
        changes={}
        for key in ('SubHappenings','ActionDescriptor','EffetToLaunch'):
            if key in fields and (new:=rewrite(fields[key]))!=fields[key]:
                changes[key]=new
        imp=fields.get('Action',{}).get('import')
        if imp in imports and imports[imp] in roots and not imports[imp][-1].startswith('RD_GJ11_'):
            path=imports[imp]
            if imp not in exports:
                dest=BASE+('RD_Link_'+path[-1],)
                root=recolour(f,roots[path],dest,blue,13,flash)
                if root!=roots[path]:
                    exports[imp]=(dest,len(imports)+len(exports),root)
            if imp in exports:
                changes['Action']={'import':exports[imp][1]}
        cache[i]=copy(e,i,**changes) if changes else value
        return cache[i]

    def repaint(uid,bindings=None):
        mods=dict(db.read(uid)['Modules'])
        module=mods['ApparenceModel']['ref']
        app=body(db,mods['ApparenceModel'])
        carrier=db.read(app)['Depiction']['ref']
        template=db.read(carrier)['DepictionTemplate']['ref']
        # Two target profiles may share a projectile. Never mutate cached source events.
        actions=[[key,dict(event)] for key,event in db.read(template).get('Actions',[])]
        changed=[]
        for key,event in actions:
            if bindings is None:
                if key[0] not in ('fx_propulsion_on','fx_propulsion_off','fx_fire'):
                    continue
            elif len(key)<2 or key[0] not in bindings or key[1] not in ('tir','tir_c'):
                continue
            new=rewrite(event)
            if new!=event:
                changed.append([key,event['ref'],new['ref']])
                event.update(new)
        if not changed:
            return None
        view=copy(e,template,Actions=actions)
        dep=copy(e,carrier,DepictionTemplate=view)
        private=copy(e,app,Depiction=dep)
        if module!=app:
            private=copy(e,module,Default=private)
        mods['ApparenceModel']=private
        events.append(dict(source=uid,template=template,changes=changed))
        return list(mods.items())

    mounts=defaultdict(set)
    for uid,tag,aids in mount_events(db,linked):
        mounts[uid].add(tag)
    for uid,bound in mounts.items():
        if modules:=repaint(uid,bound):
            e.patch(uid,Modules=modules)
            events[-1]['owner']=uid

    by_id={a['ammo']:a for a in report['ammunition']}
    bombs=set(report['bomb_fx'].get('blue',{}).get('ammo',[]))
    assert bombs<=linked
    observers=observer_modules(db,tags)
    guided={p['ammo'] for p in report['china']['link_air'] if not p['bomb']}
    splits={}
    for aid in sorted(linked-bombs):
        if aid not in by_id:
            continue
        row=by_id[aid]
        mid=row['missile']
        if 'ApparenceModel' not in dict(db.read(mid)['Modules']):
            continue  # Invisible shot proxy. Its firing event owns the tracer.
        if not (modules:=repaint(mid)):
            continue
        # A shared projectile needs its own GUID. Private ones retain their
        # existing runtime identity, including the custom ATGM sockets.
        if row['native_missile'] is None or any(r['missile']==mid and r['ammo']!=aid for r in by_id.values()):
            # Only the private flight body can acquire an observer. Keep the
            # retail shared body and existing per-round optics (SCV) intact.
            if aid in guided and observers.keys().isdisjoint(dict(modules)):
                modules.extend(observers.items())
            name='Projectile_RD_Link_'+str(aid)
            own=copy(e,mid,Modules=modules,ClassNameForDebug=name,_ShortDatabaseName='Descriptor_'+name)
            if row['native_missile'] is not None:
                e.patch(aid,MissileDescriptor=own)
            if mid in report['fixed_wing']:
                report['fixed_wing'].append(own['ref'])
            row['missile']=own['ref']
            splits[str(aid)]=mid
        else:
            e.patch(mid,Modules=modules)
        events[-1]['owner']=row['missile']

    packed,after=e.finish()
    effects=expose(f.finish()[0],'IMPR',flash[1],BLUE_FLASH)
    bank=expose(b.finish()[0],'EXPR',new_flash,BLUE_FLASH)
    for path,imp,root in exports.values():
        packed=expose(packed,'IMPR',imp,path)
        effects=expose(effects,'EXPR',root,path)
    report['link_fx']=dict(ammo=sorted(linked),events=events,splits=splits,
                           exports=[imports[i][-1] for i in exports])
    return packed,after,effects,bank


def compare(db,old,new,allowed,seen):
    """Count approved leaf changes and reject all other event/particle changes."""
    if old==new:
        return 0
    if isinstance(old,list):
        return sum(compare(db,x,y,allowed,seen) for x,y in zip(old,new,strict=True))
    assert isinstance(old,dict) and old.keys()==new.keys(),(old,new)
    if 'ref' in old:
        a,b=old['ref'],new['ref']
        if (a,b) in seen:
            return 0
        seen.add((a,b))
        assert db.cls(a)==db.cls(b)
        return compare(db,db.read(a),db.read(b),allowed,seen)
    if 'import' in old:
        assert allowed[old['import']]==new['import']
        return 1
    count=0
    for k,v in old.items():
        if v==new[k]:
            continue
        if k in ('InitFunction','EvolveFunction'):
            assert old['Field'] in ({'import':13},{'import':25})
            assert db.read(new[k]['ref'])=={'Value':RGB}
            count+=1
        elif k=='NamedParams':
            for (a,x),(b,y) in zip(v,new[k],strict=True):
                assert a==b
                if x!=y:
                    assert a in ('BANK_StartColorRGB','BANK_EndColorRGB','BANK_color')
                    assert db.read(y['ref'])=={'Value':RGB}
                    count+=1
        else:
            count+=compare(db,v,new[k],allowed,seen)
    return count


def verify(packed,effects,original,bank,report):
    data=report['link_fx']
    linked=selected(report['ammo_tags'])
    assert sorted(linked)==data['ammo']
    db,f,b=(APSEditor(x).db for x in (packed,effects,bank))
    old=APSEditor(original).db
    assert all(o==b.o[i] for i,o in enumerate(old.o))
    assert paths(bank,'IMPR')==paths(original,'IMPR')
    roots=paths(bank,'EXPR')
    flash=roots.pop(BLUE_FLASH)
    assert roots==paths(original,'EXPR') and flash in APSEditor(bank).topo
    assert compare(b,dict(b.read(roots[FLASH]),_ShortDatabaseName=BLUE_FLASH[-1]),b.read(flash),{},set())==1
    params=paths(effects,'IMPR')
    imports=paths(packed,'IMPR')
    roots=paths(effects,'EXPR')
    topo=APSEditor(effects).topo
    mapping={}
    counts={}
    for name in data['exports']:
        src,dst=BASE+(name,),BASE+('RD_Link_'+name,)
        mapping[imports[src]]=imports[dst]
        assert roots[dst] in topo
        counts[name]=compare(f,dict(f.read(roots[src]),_ShortDatabaseName=dst[-1]),f.read(roots[dst]),
                             {params[FLASH]:params[BLUE_FLASH]},set())
        assert counts[name]>0
    assert {'FX_Tir_Bushmaster','TIR_Missile','PropulsionOn_Missile_Selector',
            'PropulsionOff_Missile_Selector'}<=counts.keys()
    rows={r['ammo']:r['missile'] for r in report['ammunition']}
    observers=observer_modules(db,report['ammo_tags'])
    guided={p['ammo'] for p in report['china']['link_air'] if not p['bomb']}
    for aid,source in data['splits'].items():
        aid=int(aid)
        assert aid in linked and rows[aid]!=source
        if 'MissileDescriptor' in db.read(aid):
            assert db.read(aid)['MissileDescriptor']=={'ref':rows[aid]}
        assert not any(m==rows[aid] and a not in linked for a,m in rows.items())
        original=dict(db.read(source)['Modules'])
        mods=dict(db.read(rows[aid])['Modules'])
        if aid in guided and observers.keys().isdisjoint(original):
            assert list(rows.values()).count(rows[aid])==1
            original.update(observers)
        assert mods==dict(original,ApparenceModel=mods['ApparenceModel'])
    owners=set()
    for record in data['events']:
        owner=record['owner']
        owners.add(owner)
        from copy import deepcopy
        template=deepcopy(db.read(record['template']))
        actual=db.read(appearance(db,dict(db.read(owner)['Modules'])['ApparenceModel']))
        for key,start,end in record['changes']:
            action,=[pair for pair in template['Actions'] if pair[0]==key]
            assert action[1]=={'ref':start}
            action[1]={'ref':end}
            assert compare(db,{'ref':start},{'ref':end},mapping,set())>0
        assert template==actual
    assert report['c625']['unit'] in owners
    owners.update(int(i) for i in report['bomb_fx'].get('blue',{}).get('owners',{}))
    assert not owners.intersection(r['missile'] for r in report['ammunition'] if r['ammo'] not in linked)
    assert all(rows[r['id']] in owners for r in report['ammo_tags']['ammo']
               if r['id'] in linked and 'MISSILE' in r['tags'])
    print('PASS: LINK-only native event colour changes',counts)
