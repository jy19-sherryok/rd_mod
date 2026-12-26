"""Chinese aircraft above the frozen TEST graph."""
from collections import Counter
import hashlib
import json
import math
import shutil
import struct

from airborne_ew.build_data import digest
from awacs.build_data import body
from fpv.build_data import ROOT, Edat, MEMBER
from fpv.deploy import ACTIVE
from weapon_targets.aps import APSEditor
from weapon_targets.c625 import BASE, DIST, WORK, baseline, appearance, mesh, retain_proxies
from weapon_targets.china import DRAFT, TEST, RETIRED, DISABLED, retired_ids, portraits, photo_path
from weapon_targets import link_atgm_fx, z20, road, armor, riflemen, chi46

from weapon_targets import flight as aviation
from weapon_targets import wujing

CONFIG = ROOT/'development/mod/weapon_targets.json'
ART = WORK/'imports/wz8'
SOURCE = ROOT/'model resources/CHI/WZ-8'
SKINS = {'WZ8':ART/'WZ8_paint.png','LGWZ8':ART/'LGWZ8_paint.png'}
SKINS.update({key:ART/(key+'_paint.png') for key in ('GJ11AT','GJ11LB','LGGJ11AT','LGGJ11LB','ZCM502','Y20','LGY20','LPD071','GATE071')})
CM_MESH = 'GameData:/Assets/3D/Units/ZZ_XJU9_ZCM502_CHI/ZZ_XJU9_ZCM502_CHI.Ase2NdfBin'
SKINS.update({key:ART/(key+'_paint.png') for key in z20.KEYS+road.KEYS+armor.KEYS+armor.REFRESH+aviation.KEYS})
SKINS.update({k:ART/(k+'_paint.png') for k in [*riflemen.MESHES,*riflemen.TRUCKS]})
SKINS['SRIOT']=ART/'SRIOT_paint.png'
SKINS.update({key:ART/(key+'_paint.png') for key in chi46.KEYS})
SKINS['APRON']=ART/'APRON_paint.png'
SKINS['ZCHUTE']=ART/'ZCHUTE_paint.png'
SKINS.update({k:ART/(k+'_paint.png') for k in ('YEMA726','ZUBR','LST072','BOW072','HEXBASE','B21','LGB21','F47','LGF47','MHX')})
from weapon_targets.strait import KEYS as STRAIT_MESHES
SKINS.update({key:ART/(key+'_paint.png') for key in STRAIT_MESHES})
AIR = r'\units\chi\avions\000000'
INTERFACE = '116084/130278/ZZ_4.dat'
ICONS = r'pc\texture\pack\commoninterface.ppk'


def plan():
    config = json.loads(CONFIG.read_bytes())
    draft = json.loads(DRAFT.read_bytes())
    units = {u['id']:u for u in draft['units']}
    spec = config['wz8']
    unit = units[spec['platform']]
    load, = unit['loadouts']
    assert unit['country']=='CHI' and unit['branch']=='AIR' and unit['recon']
    assert load['id']==spec['id'] and not load['slots'] and not load['magazines']
    assert unit['class']=='UAV_ISR' and not unit['active_smoke_count']
    row = dict(spec,name=unit['base_name'],domain=unit['domain'],branch=unit['branch'],
               fields=unit['fields'],role=unit['class'],slots=[],smoke=0)
    selected = [row]
    gj = units['CHI_036285714f']
    assert gj['country']=='CHI' and gj['branch']=='AIR' and gj['class']=='UCAV'
    abilities = [a for a in gj['abilities'] if a['enabled'] and a['mechanism_id']=='datalink']
    loads = {l['id']:l for l in gj['loadouts'] if l['id'].endswith('_link')}
    assert len(abilities)==1 and loads.keys()=={c['id'] for c in config['gj11']}
    weapons = {w['id']:w for w in draft['weapons']}
    for card in config['gj11']:
        load = loads[card['id']]
        mount, = load['slots']
        weapon = weapons[mount['weapon_id']]
        fields = {**weapon['fields'],**mount['overrides']}
        assert fields['datalink_enabled'] and fields['datalink_mode']==card['mode']
        assert card['mode'] in abilities[0]['overrides']['payload_modes']
        anchor,source,label = {'missile':(89986,89986,'CM-502KG'),
                               'guided_bomb':(91867,133466,'LGB')}[card['mode']]
        assert weapon['retail_ammo_id']==anchor and mount['fire_on_move']
        slot = dict(weapon=weapon['id'],group=mount['magazine'],anchor=anchor,source=source,
                    label=label,stock=load['magazines'][mount['magazine']],
                    link=True,draft_fields=fields)
        selected.append(dict(card,platform=gj['id'],fields=gj['fields'],domain=gj['domain'],
                             branch=gj['branch'],role=gj['class'],donor=127538,air='MISSION',
                             smoke=gj['active_smoke_count'],tags=['UNMAN','LINK'],slots=[slot]))
    from weapon_targets.type100 import plan as ground
    selected.extend(ground(units,weapons))
    selected.append(dict(config['y20'],domain='air',branch='AIRBORNE',role='TRANSPORT_PLANE',
                         tags=[],smoke=0,slots=[]))
    from weapon_targets.zbd04a import pair
    selected.extend(pair(units,weapons))
    z20.extend(selected,units,weapons,config['z20'],config['z8l'])
    road.extend(selected,units,weapons,config['road'])
    armor.extend(selected,units,weapons,config['armor'])
    aviation.extend(selected)
    from weapon_targets import cruise
    cruise.extend(selected, config['cruise'])
    riflemen.extend(selected,units,weapons)
    chi46.extend(selected,weapons)
    riflemen.organize(selected,config["squad_transports"])
    selected.append(wujing.squad(config["wujing"]))
    return {c['id']:c for c in selected},selected


def sources():
    files = [ROOT/'development/tools/model_probe/airfield.py',
             ROOT/'model resources/international-airport-fictional-civil-airport.zip']
    files.extend([chi46.MANIFEST,chi46.NEXT])
    from weapon_targets import strait
    files.append(strait.DRAFT)
    files.extend(ROOT/'development/build/ustw/cards'/(c['source']+'.png') for c in strait.cards())
    files.extend((ROOT/'development/tools/model_probe').glob('strait_*.py'))
    files.extend((ROOT/'development/tools/model_probe').glob('batch47_*.py'))
    files.extend((ROOT/'development/tools/model_probe').glob('batch48_*.py'))
    files.extend((ROOT/'development/tools/model_probe').glob('landing_*.py'))
    files.extend(next(SOURCE.parent.glob(pattern)) for pattern in
                 ('野马*stls.zip','*Shan.skp','zubr-class-hovercraft.zip'))
    import runpy
    art_sources = runpy.run_path(str(ROOT/'development/tools/model_probe/batch46_source.py'))
    files.extend(art_sources['source'](key) for key in art_sources['FILES'] if key!='Z19')
    files.extend(art_sources['source']('CJ100').parent.glob('*_baking.png'))
    files.extend((ROOT/'development/tools/model_probe').glob('batch46_*.py'))
    files += aviation.sources()+[DRAFT, SOURCE/'CN135_WZ-8.obj', SOURCE.parent/'GJ-11.3mf']
    files.append(SOURCE.parent/'运20.3mf')
    files.extend([SOURCE/'CN135_WZ-8wz-8_tex.png',SOURCE.parent/'ztq-15-armored-warfare.zip',
                  SOURCE.parent/'chinese-ztz-99a.zip',SOURCE.parent/'ztz96b.zip',
                  SOURCE.parent/'chinese-zlt-11.zip',SOURCE.parent/'odztd-05ag-aav-05.zip'])
    files.extend(ROOT/'development/tools/model_probe'/p for p in
                 ('assault_art.py','assault_rigs.py','ztz99.py','ztz99_art.py','armor_paint.py','prepare_armor_refresh.py','prepare_ztq15.py',
                  'ztq15_verified_pivots.json','armor_fit.py','armor_triangles.py','ztq_panels.py'))
    files.extend(ROOT/'development/tools/audit'/p for p in ('armor_rigs.py','armor_depth.py'))
    files.extend(next(SOURCE.parent.glob(f'CN{i:03}_*.glb')) for i in (3,8,13,34))
    files.extend((ROOT/'development/tools/model_probe').glob('squad_*.py'))
    infantry=SOURCE.parent/'soldier'
    files.extend([infantry/'riot shield 3d model.glb', wujing.ART/'shield.png'])
    files.extend(next((infantry/'Open3D').glob(f'01*/S{n:02}*.glb')) for n in {m[0] for m in riflemen.ROWS.values()})
    files.append(next((infantry/'Open3D').glob('02*/W08*.glb')))
    files.extend(next((infantry/'out source weapons').glob(pattern)) for pattern in
                 ('Suffuse*.zip','pf-89*.zip','qbu191*.zip','qbu202*.zip','qbz-191*.zip','qbz-192*.zip',
                  'qcq-171*.zip','qjz-89*.zip','qlz-87*.zip','QBZ95*.3mf','QJB201*.3mf'))
    files += [next(SOURCE.parent.glob('CN001_*.glb')), next(SOURCE.parent.glob('CN002_*.glb')), ROOT/'development/mod/chi_models.json']
    files += [ROOT/'development/tools/model_probe'/p for p in
              ('prepare_z20.py','z20_paint.py','road_art.py','prepare_road.py','segment_chi.py','prepare_rotary.py')]
    files.extend([SOURCE.parent/'071.zip',ROOT/'development/tools/model_probe/prepare_071.py',
                  ROOT/'development/tools/model_probe/export_071.py'])
    files.extend([SOURCE.parent.parent/'parachute.zip',ROOT/'development/tools/model_probe/prepare_parachute.py'])
    files.extend(photo_path(c['photo']) for c in plan()[1])
    files += [ROOT/'development/tools/model_probe'/p for p in
              ('campaign_air.py','prepare_wz8.py','prepare_showroom.py','prepare_wings.py','prepare_gj11.py','gj11_finish.py',
               'prepare_cm502_art.py','prepare_y20.py','y20_livery.py')]
    for key,texture in SKINS.items():
        files.extend([texture, ART/(key+'.fbx'), DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx',
                      DIST.parent/f'source/units/XJU9_{key}_CHI.unit.wsd'])
    from weapon_targets.type100 import STOCK, VEHICLES
    files += [STOCK/'131544/NDF_Win.dat',STOCK/INTERFACE,ROOT/'development/mod/china_cards.json',
              SOURCE.parent/'ztz-100.3mf',SOURCE.parent/'Type-100 SCV.3mf',next(SOURCE.parent.glob('CN093*glb'))]
    files.extend([ART/'ZFPV100_paint.png',ART/'ZFPV100.fbx',ART/'ZHJ10.fbx'])
    for key in VEHICLES:
        files.extend([WORK.parent/'type100'/(key+'.png'),WORK/'imports/chi-ground'/key/'cargo.fbx'])
    files.extend([SOURCE.parent/'ZBD-04A.SLDASM',WORK/'imports/chi-ground/ZBD04A/cargo.fbx',
                  WORK/'imports/shared/CHI/woodland_hd.png',ROOT/'development/mod/shared_liveries.json'])
    files.extend(ROOT/'development/tools/model_probe'/p for p in
                 ('collect_zbd04a.py','prepare_zbd04a.py','woodland_hd.py','shared_liveries.py'))
    for key in (*VEHICLES,'ZHJ10','ZFPV100','ZBD04A'):
        files.extend([DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx',
                      DIST.parent/f'source/units/XJU9_{key}_CHI.unit.wsd'])
    files += [ROOT/'development/tools/model_probe'/p for p in
              ('collect_type100.py','prepare_type100.py','prepare_hj10_art.py','prepare_scv_fpv.py','vehicle_art.py','prepare_carriers.py')]
    return files+[DIST/p for p in json.loads((DIST/'mod.json').read_bytes())['packs']]


def tune_loadout(e,src,path,slot,changes):
    f = slot['draft_fields']
    d=e.db
    projectile=src['MissileDescriptor']['ref']
    modules=dict(d.read(projectile)['Modules'])
    if f['datalink_mode']=='guided_bomb':
        # Keep the existing LINK behaviour but use the retail bomb depiction.
        # The shared LINK projectile also serves a different card. Leave it intact.
        generic=d.read(91867)['MissileDescriptor']['ref']
        modules['ApparenceModel']=dict(d.read(generic)['Modules'])['ApparenceModel']
        suffix='LGB'
    else:
        # A normal ATGM has no observer. Use the same three game modules
        # as the registered LINK owner, retaining the ATGM's own controller.
        link=dict(d.read(d.read(133466)['MissileDescriptor']['ref'])['Modules'])
        for name in ('ScannerConfiguration','Scanner','Visibility'):
            modules[name]=link[name]
        def copy(i,part,**fields):
            return e.ref(e.patch(e.clone(i,path+'art/'+part),**fields))
        app=body(d,modules['ApparenceModel'])
        carrier=d.read(app)['Depiction']['ref']
        template=d.read(carrier)['DepictionTemplate']['ref']
        alt,=d.read(template)['DepictionAlternatives']
        model=copy(d.read(alt['ref'])['MeshDescriptor']['ref'],'mesh',FileName=CM_MESH)
        view=copy(alt['ref'],'view',MeshDescriptor=model)
        tp=copy(template,'template',DepictionAlternatives=[view])
        dep=copy(carrier,'carrier',DepictionTemplate=tp)
        modules['ApparenceModel']=copy(app,'app',Depiction=dep)
        suffix='CM502KG'
    own=e.patch(e.clone(projectile,path+'projectile'),Modules=list(modules.items()),
                ClassNameForDebug='Projectile_RD_GJ11_'+suffix,
                _ShortDatabaseName='Descriptor_Projectile_RD_GJ11_'+suffix)
    changes['MissileDescriptor']=e.ref(own)
    rule = e.patch(e.clone(src['HitRollRule']['ref'],path+'accuracy'),
                   HitProbability=f['accuracy']/100.,HitProbabilityWhileMoving=f['moving_accuracy']/100.)
    assert slot['stock']%f['display_rounds']==0
    changes.update(Arme=f['arme_code'],PhysicalDamages=float(f['physical']),
                   SuppressDamages=float(f['suppression']),HitRollRule=e.ref(rule),
                   NbTirParSalves=f['shots_per_salvo'],AffichageMunitionParSalve=f['display_rounds'],
                   TempsEntreDeuxTirs=float(f['shot_interval_s']),TempsEntreDeuxSalves=float(f['salvo_interval_s']),
                   TempsDeVisee=float(f['aim_s']),SupplyCost=f['supply_cost'])
    for name,key in [('PorteeMinimale','ground_min_m'),('PorteeMaximale','ground_max_m'),
                     ('PorteeMinimaleBateaux','ship_min_m'),('PorteeMaximaleBateaux','ship_max_m'),
                     ('RadiusSplashPhysicalDamages','blast_radius_m'),
                     ('RadiusSplashSuppressDamages','suppression_radius_m'),('RayonPinned','pinned_radius_m')]:
        changes[name]=f[key]*520./7.


def configure(d,m,f,changes,optics,module,clone):
    changes.update(VitesseCombat=f['combat_speed']*52., IsPrototype=f['prototype'])
    optics.update(OpticalStrength=float(f['optics']), SpecializedOpticalStrengths=[[6,float(f['sea_optics'])]])
    ranges = [f[k+'_vision_m'] for k in ('ground','air','sea')]
    if any(v is None for v in ranges) or f['altitude_m'] is None:
        raise ValueError('Complete the aircraft vision ranges and altitude in Brainstorm')
    ground,air,sea = (v*520./7. for v in ranges)
    optics.update(PorteeVision=ground,SpecializedDetections=[[4,air],[6,sea]])
    protection={}
    if any(f['armor_'+side] for side in ('front','sides','rear','top')):
        common=d.read(body(d,m['Damage']))['CommonDamageDescriptor']['ref']
        armor=d.read(common)['BlindageProperties']['ref']
        tiers=(81311,81199,81198,81262)
        faces={'ArmorDescriptor'+side:{'ref':tiers[f['armor_'+side.lower()]]} for side in ('Front','Sides','Rear','Top')}
        protection['CommonDamageDescriptor']={'ref':clone(common,'air-health',BlindageProperties={'ref':clone(armor,'air-armor',**faces)})}
    m['Damage']=module(m['Damage']['ref'],'health',MaxDamages=float(f['hp']),MaxHPForHUD=f['hp'],**protection)
    assert f['size_modifier']==f['deploy_time_s']==0
    m['Fuel'] = module(m['Fuel']['ref'],'fuel',FuelCapacity=float(f['fuel']),FuelMoveDuration=float(f['endurance_s']))
    movement = m['MouvementHandler']['ref']
    physics = d.read(body(d,m['MouvementHandler']))['PhysicsConfiguration']['ref']
    private = clone(physics,'physics',AgilityRadiusInMeter=float(f['turn_radius_m']))
    m['MouvementHandler'] = module(movement,'flight',Maxspeed=f['speed']*52.,
        FlyingAltitude=f['altitude_m']*520./7.,PhysicsConfiguration={'ref':private})


def resources(root,d,cards,weapon_keys):
    from equipment_polish.build_data import texture_entry
    for key,tex in SKINS.items():
        master = (ART/(key+'.fbx')).read_bytes()
        assert tex.name.encode() in master and b'\x89PNG' not in master and b'coastal.png' not in master
        assert tex.read_bytes() in (DIST.parent/f'assets/meshes/xju9_{key.lower()}_chi.fbx').read_bytes()
    resources = baseline()['c625']['resources']
    for rel,row in resources.items():
        original = BASE/'c625'/rel
        assert digest(original)==row['sha256'] and digest(ACTIVE/rel)==row['source']
        out = root/rel
        out.parent.mkdir(parents=True,exist_ok=True)
        old = Edat(original)
        if rel==INTERFACE:
            path = root/'cards.ppk'
            path.write_bytes(old.get(ICONS))
            inner = Edat(path)
            images = portraits(root,inner.get(texture_entry(d.read(23749)['FileName'])),cards)
            folders = {dest.rpartition('\\')[0] for dest in images}
            folder, = folders
            sibling = max(k for k in inner.entries if k.rpartition('\\')[0]==folder)
            inner.add_siblings(path,sibling,images)
            check = Edat(path)
            assert all(check.get(k)==v for k,v in images.items())
            assert all(inner.get(k)==check.get(k) for k in inner.entries)
            from weapon_targets.type100 import STOCK
            retail=root/'retail.ppk'
            retail.write_bytes(Edat(STOCK/INTERFACE).get(ICONS))
            icons=[texture_entry(d.read(i)['FileName']) for i in (29410,30116,29439,29446)]
            images={k:Edat(retail).get(k) for k in icons}
            if any(check.get(k)!=v for k,v in images.items()):
                check.write(path,images)
            from weapon_targets.weapon_icons import pack
            pack(path,weapon_keys)
            from weapon_targets.strait import flag_pack
            flag, content = flag_pack(original,root)
            old.write(out,{ICONS:path.read_bytes(),flag:content})
        else:
            new = Edat(DIST/rel)
            assert old.entries.keys()<=new.entries.keys()
            changed = [k for k in new.entries if k not in old.entries or old.get(k)!=new.get(k)]
            preserve = {}
            if rel.endswith('ZZ_3b.dat'):
                # Toolkit sorts new aircraft before the existing J20/KJ palettes.
                prior = Counter(hashlib.sha256(old.get(k)).digest() for k in old.entries if AIR in k)
                current = Counter(hashlib.sha256(new.get(k)).digest() for k in new.entries if AIR in k)
                assert prior <= current
            for k in changed:
                if k not in old.entries or AIR in k or r'\units\chi\000000' in k:
                    if rel=='48574/ZZ_1.dat' and k.startswith(r'pc\texturegroup\assets\3d\units\chi\000000'):
                        # Each new tank adds three retail-style material groups.
                        group=k.rsplit('\\',1)[0]
                        names={'texobject_.ndfbin','tsccombdas_combineddastexture.ndfbin',
                               'tsccombds_combineddstexture.ndfbin'}
                        assert k.rsplit('\\',1)[1] in names
                        assert all(group+'\\'+name in new.entries for name in names)
                    else:
                        assert (AIR in k or r'\units\chi\000000' in k) and k.endswith(('.tgv','texobject_.ndfbin')),k
                elif k.endswith('mesh_all.ppk'):
                    preserve[k] = retain_proxies(old.get(k),new.get(k))
                elif k.endswith('.spk'):
                    if k.endswith(('skeleton_all.spk','skeleton_us.spk')):
                        preserve[k]=link_atgm_fx.align_socket(new.get(k))
                        if k.endswith('skeleton_all.spk'):
                            from weapon_targets.naval import deck_socket
                            from weapon_targets import cruise_fx
                            preserve[k]=cruise_fx.align(deck_socket(preserve[k]))
                        from weapon_targets import apron
                        preserve[k]=apron.skeletons(preserve[k], d)
                    data = new.get(k).lower()
                    assert all(('xju9_'+key.lower()+'_chi').encode() in data for key in SKINS)
                    del data
                else:
                    assert r'\units\us\helicos\0000000000000000000' in k and k.endswith('.tgv')
                    preserve[k] = old.get(k)
            if changed:
                new.write(out,preserve,share_textures=rel.endswith('ZZ_3b.dat'))
                check = Edat(out)
                assert all(check.get(k)==(preserve[k] if k in preserve else new.get(k)) for k in new.entries)
            else:
                shutil.copyfile(original,out)
        row['sha256'] = digest(out)
    return resources


def spawn_height(fields,flight):
    altitude=fields.get('spawn_altitude_m')
    if altitude is None:
        return flight['FlyingAltitude']
    if type(altitude) not in (float,int) or not 0 <= altitude <= 1_000_000:
        raise ValueError('Invalid spawn_altitude_m')
    return altitude*520./7.


def sync_position_altitude(editor,cards,specs):
    # Allocate after all loadouts. Never change a donor or a sibling card.
    d=editor.db
    for card in cards:
        if not specs[card['id']].get('air'):
            continue
        modules=dict(d.read(card['unit'])['Modules'])
        flight=d.read(body(d,modules['MouvementHandler']))
        height=spawn_height(specs[card['id']]['fields'],flight)
        position=d.read(body(d,modules['Position']))
        if math.isclose(position.get('LowAltitudeFlyingAltitude',0.),height,rel_tol=1e-7):
            continue
        pos,_=editor.selector(modules['Position']['ref'],card['id']+'/position',
                              LowAltitudeFlyingAltitude=height)
        modules['Position']=editor.ref(pos)
        editor.patch(card['unit'],Modules=list(modules.items()))


def check_airframe_buffer(spk, key, directory_offset=None):
    """Check the actual packed shell. FBX triangles alone miss split normals."""
    assert spk[:8]==b'MESHPCPC' and struct.unpack_from('<I',spk,8)==(7,)
    def row(table,index,fmt):
        start,size,count=struct.unpack_from('<III',spk,table)
        stride=struct.calcsize(fmt)
        assert index<count and size==count*stride
        return struct.unpack_from(fmt,spk,start+index*stride)
    name=b'zz_xju9_'+key+b'_chi.ase2ndfbin'
    offset=spk.index(name)-5 if directory_offset is None else directory_offset+36
    model,=struct.unpack_from('<H',spk,offset)
    first,count=row(112,model,'<HH')
    assert count
    for part in range(first,first+count):
        owner,_,_,vertex,_,_=row(124,part,'<6H')
        assert owner==model
        offset,size,vertices,_=row(156,vertex,'<4I')
        base,length=struct.unpack_from('<II',spk,168)
        assert offset+size<=length and spk[base+offset:base+offset+4]==b'VBUF'
        # Legacy UAV axles were previously checked only for contact height.
        # Their pre-scale buffers contain 43,465 / 43,519 vertices, including
        # hard wheel normals. Keep the smaller budget on every other asset.
        legacy_gear=key in (b'lgwz8',b'lggj11at',b'lggj11lb')
        if not (0<vertices<=(44000 if legacy_gear else 24000) and 0<size<=(204800 if legacy_gear else 262144)):
            raise ValueError(f'{key!r} invalid packed body: {vertices} vertices, {size} bytes')


def verify(d,report,stage,packed):
    from formats import dictionary
    from equipment_polish.build_data import texture_entry
    from weapon_targets.shot_fx import paths
    db = report['china']
    specs,selected = plan()
    from weapon_targets.china import loadout_rows
    assert db['loadout_rows']==loadout_rows(selected)
    selected=[c for c in selected if c.get('air') and not c.get('flight') and not c.get('asset46')]
    cards = [c for c in db['cards'] if specs[c['id']].get('air') and not specs[c['id']].get('flight') and not specs[c['id']].get('asset46')]
    assert json.loads((stage/'chi-plan.json').read_bytes())==specs
    assert [c['name'] for c in cards]==['WZ-8','GJ-11 ATGM','GJ-11 LGB','Y-20']
    from weapon_targets import strait
    blue_links=sum(a[3]['datalink_enabled'] for c in strait.cards() for a in c['slots'])
    assert len(db['link_air'])==5+blue_links+sum('LINK' in s['tags'] for s in specs.values() if s.get('flight') or s.get('asset47')=='MSAT')
    def guid(i):
        return '{{'+','.join(str(b) for b in bytes.fromhex(d.read(i)['DescriptorId']))+'}}'
    drones=[c for c in db['cards']+report['strait']['cards'] if 'UNMAN' in c['tags']]
    guids = ','.join('Guid'+guid(c['unit']) for c in drones)
    assert 'std::array<Guid,'+str(len(drones))+'> unman_units{{\n'+guids+'\n}};' in (stage/'weapon_targets_data.h').read_text()
    base = APSEditor(Edat(BASE/'NDF_Win.dat').get(MEMBER)).db
    serial,catalog = (report['c625'][k] for k in ('serializer','catalog'))
    from weapon_targets.bomb_fx import LINK
    from airborne_ew.build_data import token
    link=d.read(LINK)['MissileDescriptor']['ref']
    modules=dict(base.read(link)['Modules'])
    assert modules['ApparenceModel']=={'ref':report['bomb_fx']['blue']['owners'][str(link)]}
    modules['ApparenceModel']=dict(d.read(link)['Modules'])['ApparenceModel']
    assert d.read(link)==dict(base.read(link),Modules=[list(pair) for pair in modules.items()])
    uid,aid=(report['c625'][key] for key in ('unit','aa'))
    original=dict(base.read(uid)['Modules'])
    original['ApparenceModel']=dict(d.read(uid)['Modules'])['ApparenceModel']
    assert d.read(uid)==dict(base.read(uid),PositionInMenu=-1,**DISABLED,Modules=[list(pair) for pair in original.items()])
    assert d.read(aid)==dict(base.read(aid),MissileDescriptor=d.read(aid)['MissileDescriptor'],
                            PorteeMaximaleProjectile=1.5*base.read(aid)['PorteeMaximaleHA'])
    from weapon_targets.fpv_control import verify_ring
    from weapon_targets.china import private_menu_names
    private = private_menu_names(base,d,report)
    verify_ring(base,d,report['fpv_control'],private)
    from weapon_targets.type100 import RESTORE, verify as verify_ground
    verify_ground(d,report,stage,specs)
    changed=[*RESTORE,*RETIRED.values(),serial,catalog,link,uid,aid,report['naval']['main'],*report['fpv_control']['operators']]
    before=base.read(wujing.TABLE)
    after=d.read(wujing.TABLE)
    assert after==dict(before,Values=after['Values'])
    diffs=[(k,i,x,y) for (k,row),(key,new) in zip(before['Values'],after['Values'],strict=True)
           for i,(x,y) in enumerate(zip(row,new,strict=True)) if k!=key or x!=y]
    assert sorted(diffs)==[(0,1,0.,wujing.LIGHT),(1,1,0.,.5),(3,1,0.,1.),(4,1,0.,1.)]
    changed.append(wujing.TABLE)
    from weapon_targets import card_rows
    changed.extend(card_rows.verify(base,d,report))
    changed.extend(i for i in private if i not in changed)
    changed.extend(p['unit'] for p in report['full_salvo']['planes'] if p['unit']<len(base.o))
    from weapon_targets.gun_classes import reclassifications
    # Compare the asset snapshot with the final range plan, independently
    # checked against the unmodified DEF bindings in verify_data.
    retyped=reclassifications(base)
    ranges={x['ammo']:x['range'] for x in report['interceptors']}
    for gun in range(len(base.o)):
        if base.cls(gun)!='TAmmunition' or gun in RESTORE:continue
        original=base.read(gun)
        wanted=dict(original)
        if gun in retyped:wanted['TypeArme']=retyped[gun]
        radius=struct.unpack('<f',struct.pack('<f',ranges.get(gun,0.)))[0]
        if radius!=original.get('PorteeMaximaleProjectile',0.):wanted['PorteeMaximaleProjectile']=radius
        if not radius and 'PorteeMaximaleProjectile' not in d.read(gun):wanted.pop('PorteeMaximaleProjectile',None)
        if wanted==original:continue
        if gun==aid:wanted['MissileDescriptor']=d.read(aid)['MissileDescriptor']
        assert d.read(gun)==wanted,gun
        if gun not in changed:changed.append(gun)
    from special_category import airborne
    changed.extend(airborne.verify(base,d,db['cards']+report['strait']['cards']+report['airdrop']['cards']))
    tgs_names={}
    for pair,name in [(report['missile'],'HJ-9'),(report['missile']['hj8'],'HJ-8B')]:
        t=token('weapon-targets/tgs/'+name)
        tgs_names[t]=name
        for key in ('ammo','top_ammo'):
            aid=pair[key]
            assert d.read(aid)==dict(base.read(aid),Name=t.hex())
            changed.append(aid)
    assert [i for i,x in enumerate(base.o) if d.o[i]!=x]==sorted(set(changed))
    combined=db['cards']+report['naval']['cards']+report['airdrop']['cards']+report['landing']['cards']
    retired_slots=retired_ids(report)
    ids=[row for row in base.read(serial)['PactUnitIds'] if row[0] not in retired_slots]
    playable=[v for v in base.read(catalog)['PlayableUnits'] if v['ref'] not in retired_slots.values()]
    assert d.read(serial)['PactUnitIds']==ids+[[c['serializer_id'],{'ref':c['unit']}] for c in combined if not c.get('armory_only')]
    from weapon_targets.china import menu_order
    actual=d.read(catalog)['PlayableUnits']
    blue=report['strait']['cards']
    assert d.read(serial)['OtanUnitIds']==base.read(serial)['OtanUnitIds']+[[c['serializer_id'],{'ref':c['unit']}] for c in blue]
    assert actual==[{'ref':c['unit']} for c in blue]+menu_order(d,playable+[{'ref':c['unit']} for c in combined],report)
    assert all(d.read(c['unit'])['PositionInMenu']==-1 for c in combined if d.cls(c['unit'])!='TUniteDescriptor')
    assert all(d.read(c['unit']).get('AliasName')!='TE ZHAN' for c in combined)
    assert not set(retired_slots).intersection(dict(d.read(serial)['PactUnitIds']))
    for retired in RETIRED.values():
        if retired not in report['fpv_control']['operators']:  # verify_ring checks the private selector.
            assert d.read(retired)==dict(base.read(retired),**DISABLED)
    assets = Edat(stage/'c625/130278/131544/ZZ_1.dat')
    for path in assets.entries:
        if path.endswith(('skeleton_all.spk','skeleton_us.spk')):
            link_atgm_fx.align_socket(assets.get(path),True)
            if path.endswith('skeleton_all.spk'):
                from weapon_targets.naval import deck_socket
                deck_socket(assets.get(path),True)
                from weapon_targets import cruise_fx
                cruise_fx.align(assets.get(path),True)
                riflemen.verify_skeletons(assets.get(path))
    spk = assets.get(r'pc\mesh\pack\gfxdescriptor\mesh_all.spk')
    riflemen.verify_meshes(spk,check_airframe_buffer)
    z20.verify(d,db['cards'],specs,spk,stage,guid,report['strait'])
    marines=d.read(body(d,dict(d.read(18881)['Modules'])['GroupeCombat']))
    model=d.read(marines['GfxWeaponModels']['ref'])
    for key in ('GfxWeaponModel','GfxSecondaryWeaponModel'):
        template=d.read(d.read(model[key]['ref'])['DepictionTemplate']['ref'])
        assert '/Lu_Zhandui/' in d.read(mesh(d,template)['ref'])['FileName']
    squads={}
    for c in db['cards']:
        u=d.read(c['unit'])
        modules=dict(u['Modules'])
        if 'GroupeCombat' not in modules:
            continue
        group=d.read(body(d,modules['GroupeCombat']))
        behavior=group['BehaviourDescriptor']
        assert group==dict(marines,BehaviourDescriptor=behavior,GfxWeaponModels=group['GfxWeaponModels'])
        riflemen.verify(d,group,c,specs[c['id']],db['cards'])
        size=specs[c['id']]['fields']['squad_size']
        branch=riflemen.SQUAD_TABS.get(c['name'],'INF')
        assert specs[c['id']]['branch']==branch and u['Factory']==riflemen.FACTORIES[branch]
        assert size==d.read(body(d,modules['Damage']))['MaxDamages']
        assert d.read(behavior['ref'])==dict(d.read(marines['BehaviourDescriptor']['ref']),NbSoldatInGroupeCombat=size)
        squads[c['name']]=size
    assert len(squads)==22
    police, = [c for c in db['cards'] if c['id']==wujing.ID]
    wujing.verify(d,police)
    assert police['equipment'][-1]['ammo'] not in {a['ammo'] for a in report['interceptors']}
    road.verify(d,db,specs,spk,stage,guid)
    armor.verify(d,report,specs,spk)
    aviation.verify(d,report,specs,spk,stage)
    print('PASS: custom infantry meshes with LU ZHANDUI 90 animations',squads)
    recon=db['recon']
    scout=next(c for c in db['cards'] if c['unit']==recon['operator'])
    assert scout['serializer_id']==1012 and scout['stocks'][2]==3
    modules=dict(d.read(recon['unit'])['Modules'])
    assert not d.read(body(d,modules['WeaponManager']))['TurretDescriptorList']
    assert d.read(body(d,modules['Damage']))['MaxDamages']==1
    assert d.read(body(d,modules['ScannerConfiguration']))['OpticalStrength']==220
    line='Operator{'+','.join(guid(recon[k])[1:-1] for k in ('operator','unit','company'))+',2},'
    assert line in (stage/'fpv_variants_data.h').read_text()
    for key,length,span,clearance in [(b'wz8',13,4.5,.47),(b'gj11at',11.65,14,1.39),
                                      (b'gj11lb',11.65,14,1.39),(b'y20',47,45,4.41)]:
        scale=aviation.M*100
        def air_bounds(name):
            return struct.unpack_from('<6f',spk,spk.index(b'zz_xju9_'+name+b'_chi.ase2ndfbin')-33)
        hull=air_bounds(key)
        assert abs((hull[3]-hull[0])/scale-length)<.05 and abs((hull[4]-hull[1])/scale-span)<.05,(key,hull)
        assert abs(air_bounds(b'lg'+key)[2]/scale+clearance)<.02,key
        check_airframe_buffer(spk,key)
        check_airframe_buffer(spk,b'lg'+key)
    def bottom(name):
        return struct.unpack_from('<6f',spk,spk.index(name)-33)[2]
    assert math.isclose(bottom(b'zz_xju9_zcm502_chi.ase2ndfbin'),-35.921,abs_tol=.01)
    def extent(key):
        return struct.unpack_from('<6f',spk,spk.index(key+b'.ase2ndfbin')-33)
    lpd,door,donor=map(extent,(b'zz_xju9_lpd071_chi',b'zz_xju9_gate071_chi',b'sovremenny'))
    assert abs(lpd[3]-(door[0]-21128.4)-1.3*(donor[3]-donor[0]))<5
    # Retail SPK stores the common "gbu" / "1" prefixes once.
    gbu=spk.index(b'0.ase2ndfbin',spk.index(b'gbu\x00',spk.index(b'bombes\\')))
    assert math.isclose(struct.unpack_from('<6f',spk,gbu-32)[2],-60.559,abs_tol=.01)
    chi46.verify(d,report,specs,spk,check_airframe_buffer)
    del spk
    loc = Edat(stage/'ZZ_Win.dat')
    languages = [dictionary(loc.get(n)) for n in loc.entries if n.endswith(r'\localisation\unites.dic')]
    assert all(lang[t].decode('utf-16le')==name for lang in languages for t,name in tgs_names.items())
    assert languages and db['tests']=={str(i):d.read(i)['NameInMenuToken'] for i in TEST}
    icons = stage/'c625/cards.ppk'
    assert Edat(stage/'c625'/INTERFACE).get(ICONS)==icons.read_bytes()
    icons = Edat(icons)
    exports = paths(packed,'EXPR')
    for n,(card,spec) in enumerate(zip(cards,selected,strict=True)):
        uid = card['unit']
        u = d.read(uid)
        siblings=sorted(cards[1:3],key=lambda c:c['price'])
        assert u.get('UpgradeRequire')==({'ref':siblings[0]['unit']} if card==siblings[1] else None)
        y20 = spec['mesh']=='Y20'
        assert card['id']==spec['id'] and card['serializer_id']==(1014 if y20 else 1004+n) and card['tags']==spec['tags']
        assert ('UNMAN' in card['tags'])==(not y20) and card['name']==spec['name']
        assert 'Platform{'+guid(uid)[1:-1]+',1,false}' in (stage/'awacs_data.h').read_text()
        for kind in ('Unit','Company'):
            name = 'Descriptor_'+kind+'_RD_SPECIAL_'+card['source']
            assert exports[('$','GFX','Everything',name)]==card[kind.lower()]
        assert u['Factory']==(15 if y20 else 14) and u['MotherCountry']=='CHI'
        f = spec['fields']
        assert u['ProductionYear']==f['year'] and set(u['ProductionPrice'])=={spec['price']}
        assert u['MaxPacks']==f['packs'] and u['MaxDeployableAmount']==[f['available_'+k] for k in
               ('rookie','trained','hardened','veteran','elite')]
        m = dict(u['Modules'])
        def mod(k):
            return d.read(body(d,m[k]))
        assert 'MissileCarriage' not in m
        if spec['slots']:
            slot, = spec['slots']
            mount, = card['equipment']
            assert mount['stock']==slot['stock'] and mount['source']==slot['source']
            manager=mod('WeaponManager')
            assert manager['HasMainSalvo'] and manager['SalvoIsMainSalvo'][2]
            tr, = manager['TurretDescriptorList']
            mounted, = d.read(tr['ref'])['MountedWeaponDescriptorList']
            equipped=d.read(mounted['ref'])
            assert equipped['Ammunition']=={'ref':mount['ammo']} and equipped['SalvoStockIndex']==2
            ammo=d.read(mount['ammo'])
            draft=slot['draft_fields']
            for prop,key in [('TempsDeVisee','aim_s'),('TempsEntreDeuxTirs','shot_interval_s'),
                             ('TempsEntreDeuxSalves','salvo_interval_s')]:
                assert math.isclose(ammo.get(prop,0.),draft[key],abs_tol=1e-6)
            assert manager['Salves'][2]*ammo['AffichageMunitionParSalve']==slot['stock']
            assert ammo['PhysicalDamages']==draft['physical'] and ammo['Arme']==draft['arme_code']
            assert math.isclose(ammo['PorteeMaximale']*7/520,draft['ground_max_m'],rel_tol=1e-6)
            assert math.isclose(d.read(ammo['HitRollRule']['ref'])['HitProbability'],draft['accuracy']/100,rel_tol=1e-6)
            bomb=spec['mode']=='guided_bomb'
            assert {'ammo':mount['ammo'],'bomb':bomb} in db['link_air']
            assert 'Profile{'+guid(mount['ammo'])+',' in (stage/'datalink_data.h').read_text()
            projectile=d.read(ammo['MissileDescriptor']['ref'])
            art=d.read(appearance(d,dict(projectile['Modules'])['ApparenceModel']))
            expected='GameData:/Assets/3D/Units/Ammo/Bombes/GBU10.Ase2NdfBin' if bomb else CM_MESH
            assert d.read(mesh(d,art)['ref'])['FileName']==expected
            base_modules=dict(d.read(d.read(slot['source'])['MissileDescriptor']['ref'])['Modules'])
            link_modules=dict(d.read(link)['Modules'])
            for name in ('ScannerConfiguration','Scanner','Visibility'):
                base_modules[name]=link_modules[name]
            assert dict(projectile['Modules'])==dict(base_modules,ApparenceModel=dict(projectile['Modules'])['ApparenceModel'])
            if not bomb:
                donor=d.read(appearance(d,base_modules['ApparenceModel']))
                assert d.read(mesh(d,donor)['ref'])['FileName'].endswith('/Hellfire.Ase2NdfBin')
                assert mount['ammo']==report['atgm_fx']['ammo']
                assert art['Actions'][2][0]==donor['Actions'][2][0]==['fx_fire']
        else:
            # EW aircraft carry the stock jammer command even with no draft ammo.
            assert not card['equipment'] and db['evac_reserve']['units']==[
                c['unit'] for c in db['cards'] if specs[c['id']].get('air')
                and not specs[c['id']]['slots'] and c['role']!='EW_AIR']+[
                c['unit'] for c in blue if not c['equipment'] and 'AttacheAeroport' in dict(d.read(c['unit'])['Modules'])]
        assert u['NameInMenuToken']==mod('TypeUnit')['NameInMenuToken']==card['name_token']
        assert mod('CompanyUnit')['CompanyDescriptor']=={'ref':card['company']}
        assert math.isclose(u['HitRollECMModifier'],-f['ecm']/100,rel_tol=1e-6)
        assert mod('Visibility')['UnitStealthBonus']==f['stealth']
        assert mod('Fuel')['FuelCapacity']==f['fuel'] and mod('Fuel')['FuelMoveDuration']==f['endurance_s']
        flight = mod('MouvementHandler')
        assert flight['Maxspeed']==52*f['speed'] and u['VitesseCombat']==52*f['combat_speed']
        assert math.isclose(flight['FlyingAltitude']*7/520,f['altitude_m'],rel_tol=1e-6)
        donor = dict(d.read(card['donor'])['Modules'])
        position = donor['Position']
        height=spawn_height(f,flight)
        assert math.isclose(mod('Position').get('LowAltitudeFlyingAltitude',0.),height,rel_tol=1e-7)
        assert flight['MinimalAltitude']==d.read(body(d,donor['MouvementHandler']))['MinimalAltitude']
        if m['Position']!=position:
            selector=d.read(m['Position']['ref'])
            original=d.read(position['ref'])
            assert m['Position']!=position and selector['Default']!=original['Default']
            assert selector==dict(original,Default=selector['Default'])
            assert mod('Position')==dict(d.read(original['Default']['ref']),
                                         LowAltitudeFlyingAltitude=mod('Position')['LowAltitudeFlyingAltitude'])
        assert d.read(flight['PhysicsConfiguration']['ref'])['AgilityRadiusInMeter']==f['turn_radius_m']
        scan = mod('ScannerConfiguration')
        assert math.isclose(scan['PorteeVision']*7/520,f['ground_vision_m'],rel_tol=1e-6)
        for code,key in [(4,'air_vision_m'),(6,'sea_vision_m')]:
            assert math.isclose(dict(scan['SpecializedDetections'])[code]*7/520,f[key],rel_tol=1e-6)
        assert scan['OpticalStrength']==f['optics'] and scan['OpticalStrengthAltitude']==f['air_optics']
        assert dict(scan['SpecializedOpticalStrengths'])[6]==f['sea_optics']
        assert mod('Damage')['MaxDamages']==mod('Damage')['MaxHPForHUD']==f['hp']
        common = d.read(mod('Damage')['CommonDamageDescriptor']['ref'])
        if y20:
            assert mod('Damage')['CommonDamageDescriptor']==d.read(body(d,donor['Damage']))['CommonDamageDescriptor']
        else:
            assert common['SuppressDamagesEffects']==[{'ref':59016}]*4
            assert common['PaliersSuppressDamages']==[0.,2.,3.,4.] and common['StunDamagesToGetStunned']>1e19
            assert common['TestMoralRollRule']=={'ref':73883}
        for ref in d.read(common['BlindageProperties']['ref']).values():
            assert d.read(ref['ref'])['BaseBlindage']==3
        art = d.read(appearance(d,m['ApparenceModel']))
        assert not art.get('SubDepictionGenerators')
        assert all(d.cls(op['ref']) in ('TCosmeticSetToPoseOperatorDesc','TCosmeticMovementSoundOperatorDesc')
                   for op in art['Operators'])
        meshes = {d.read(d.read(a['ref'])['MeshDescriptor']['ref'])['FileName'] for a in art['DepictionAlternatives']}
        assert len(art['DepictionAlternatives'])==6 and len(meshes)==1
        assert meshes.pop().endswith('/ZZ_XJU9_'+spec['mesh']+'_CHI.Ase2NdfBin')
        assert not any(event[0].startswith('weapon_effet_') for event,_ in art['Actions'])
        donor_app=dict(d.read(card['donor'])['Modules'])['ApparenceModel']
        donor_actions=d.read(appearance(d,donor_app))['Actions']
        assert art['Actions']==[[event,action] for event,action in donor_actions
                                if not event[0].startswith('weapon_effet_')
                                and not ((spec['slots'] or y20) and event==['reactor'])]
        part,*displays = [d.read(p['ref']) for p in art['SubDepictions']]
        assert part['IdName']=='Landing Gear'
        gear = d.read(part['Depiction']['ref'])
        assert d.read(gear['Selector']['ref'])['PhysicalProperty']==flight['LandingGearOutPhysicalPropertyName']=='InShowRoom'
        show,hide = [d.read(v['ref']) for v in gear['DepictionAlternatives']]
        assert show['SelectorId']=='high' and hide=={'SelectorId':'none'}
        assert 'XJU9_LG'+spec['mesh']+'_CHI' in d.read(mesh(d,gear)['ref'])['FileName']
        assert [s['Anchor'] for s in displays]==(['AA_1_1','AA_1_2'] if spec['slots'] else [])
        for display in displays:
            template=d.read(display['Depiction']['ref'])
            assert set(template)=={'Selector','DepictionAlternatives'}
            assert template['Selector']==gear['Selector']
            present,absent=[d.read(v['ref']) for v in template['DepictionAlternatives']]
            assert present['SelectorId']=='high' and absent=={'SelectorId':'none'}
            assert d.read(present['MeshDescriptor']['ref'])['FileName']==expected
        for lang in languages:
            if spec['slots']:
                assert lang[bytes.fromhex(ammo['Name'])].decode('utf-16le')==slot['label']
            assert lang[bytes.fromhex(card['name_token'])].decode('utf-16le')==' '+card['name']
            assert all('TEST' in lang[bytes.fromhex(t)].decode('utf-16le').upper()
                       for t in [*db['tests'].values(),report['c625']['name_token']])
        icon = texture_entry(d.read(u['TextureForInterface']['ref'])['FileName'])
        assert hashlib.sha256(icons.get(icon)).hexdigest()==card['texture_sha256']
    tex = Edat(stage/'c625/130278/131544/ZZ_3b.dat')
    air = [k for k in tex.entries if AIR in k]
    # Gate and hull share exactly one atlas. Existing aircraft stay isolated.
    assert SKINS['LPD071'].read_bytes()==SKINS['GATE071'].read_bytes()
    ground=[k for k in tex.entries if r'\units\chi\000000' in k]
    copies=[3]*(len(SKINS)-len(road.KEYS+armor.KEYS+armor.REFRESH+riflemen.TRUCKS)+2)+[6]
    assert len(ground)==3*(9+len(road.KEYS+armor.KEYS+riflemen.TRUCKS))
    assert set(Counter(tex.entries[k][1] for k in ground).values())=={3}
    assert set(Counter(hashlib.sha256(tex.get(k)).digest() for k in ground).values())=={3}
    assert sorted(Counter(tex.entries[k][1] for k in air).values())==copies
    assert sorted(Counter(hashlib.sha256(tex.get(k)).digest() for k in air).values())==copies
    print('PASS: TEST graph + WZ-8, GJ-11 and Y-20, independent textures, showroom gear, UNMAN')
