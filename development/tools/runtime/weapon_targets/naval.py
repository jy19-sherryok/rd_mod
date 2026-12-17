"""Private Sovremenniy + Ka-27 pair. The retail deck stream serializes cargo first."""
from airborne_ew.build_data import token
from awacs.build_data import body
from special_category.build import export_units
from weapon_targets.aps import APSEditor

CATEGORY = ['rd_heli_deck']


DECK = (-6400., 0., 2040.)


def deck_socket(spk, verify=False):
    """Center the third damage-FX locator. Bone count and all skinned matrices stay intact."""
    import struct
    table, size, count, base = struct.unpack_from('<4I', spk, 176)
    assert size == 8*count
    out = bytearray(spk)
    for suffix in (b'\\sovremenny.', b'_mid\\sovremenny_mid.'):
        entry = spk.lower().index(suffix+b'ase2ndfbin')
        index, = struct.unpack_from('<H', spk, entry-2)
        assert index < count
        offset, length = struct.unpack_from('<II', spk, table+index*8)
        start = base+offset
        _, bones, matrices, parents, _, names = struct.unpack_from('<6I', spk, start)
        sizes = struct.unpack_from(f'<{bones}H', spk, start+36)
        assert names+sum(sizes) <= length and parents-matrices == bones*144
        labels = [spk[start+names+sum(sizes[:i]):start+names+sum(sizes[:i+1])] for i in range(bones)]
        i = labels.index(b'fx_stress_03')
        assert struct.unpack_from('<i', spk, start+parents+i*4)[0] == 0
        root = struct.unpack_from('<12f', spk, start+matrices+2*bones*48)[3::4]
        for bank in range(3):
            pos = start+matrices+(bank*bones+i)*48
            for axis, value in enumerate(DECK):
                def transform(v):
                    return (-v, v-root[axis], v)[bank]
                original = (-5961.65,1091.13,2039.02)[axis]
                address = pos+12+axis*16
                actual, = struct.unpack_from('<f', spk, address)
                assert abs(actual-transform(value if verify else original)) < .1
                struct.pack_into('<f', out, address, transform(value))
    return bytes(out)


def preview_route(option, hull):
    # The arrival arrow follows the outer descriptor before the simulation
    # swaps the purchase pair. Keep its card art but route it as the ship.
    for key in ('Flags','Position','MouvementHandler'):
        option[key]=hull[key]
    option.pop('HeliApparence',None)


def verify_route(d, rec):
    def modules(key):
        return dict(d.read(rec[key])['Modules'])
    option,ship,heli=map(modules,('option','ship','heli'))
    for key in ('Flags','Position','MouvementHandler'):
        assert option[key]==ship[key] and option[key]!=heli[key]
    assert 'HeliApparence' not in option and 'HeliApparence' in heli


def build(packed, report, cfg, labels):
    e = APSEditor(packed)
    d, ref = e.db, e.ref
    prefix = 'naval/ka27/v1/'

    def copy(src, key, **changes):
        i = e.clone(src, prefix+key)
        e.patch(i, **changes)
        return ref(i)

    def selector(src, key, **changes):
        return ref(e.selector(src, prefix+key, **changes)[0])

    def modules(i):
        return dict(d.read(i)['Modules'])

    def appearance(parked):
        key = 'parked' if parked else 'flight'
        changes = dict(SubDepictions=[])  # Pilot and Pilot2 only
        if parked:
            changes.update(Operators=[ref(58991)], SubDepictionGenerators=[])
        template = copy(56062, key+'/template', **changes)
        depiction = copy(44294, key+'/depiction', DepictionTemplate=template)
        return copy(31397, key+'/appearance', Depiction=depiction, PickableObject=not parked)

    ship, heli = cfg['ship'], cfg['heli']
    assert modules(heli)['ApparenceModel'] == ref(31397)
    deployed = []
    for donor, source in ((ship,'Sovremenny_Deck'), (heli,'Ka_27PLP_Deck')):
        carrier = donor == ship
        m = modules(donor)
        company = d.read(body(d, m['CompanyUnit']))['CompanyDescriptor']['ref']
        cm = modules(company)
        if carrier:
            # The showroom uses a normal unit (not a spawn/ghost).
            # Both operational hulls must keep their own empty deck.
            co_id = company
            show = copy(89825, 'show', DepictionAlternatives=[
                ref(75480), ref(75481), ref(75482), ref(100742)], Operators=[ref(58991)])
            part = copy(74519, 'part', Anchor='Fx_Stress_03', Depiction=show)
            hull = copy(55506, 'hull', SubDepictions=[part])
            view = copy(43615, 'view', DepictionTemplate=hull)
            ship_art = copy(30714, 'ship-art', Depiction=view)
            m['Transporter'] = selector(30472, 'carrier', Categories=CATEGORY)
            cm = dict(UnitListCompany=cm.pop('UnitListCompany'),
                      TransporterCompany=selector(74033, 'deck', LoadRadius=11440.), **cm)
            cm['Label'] = selector(cm['Label']['ref'], 'label', IsTransporter=True)
            orders = dict(CanLoadUnit=True, CanUnloadFromTransport=True)
        else:
            m['Transportable'] = copy(22559, 'cargo', Categories=CATEGORY,
                                      TransportListAvailableForSpawn=[],
                                      TransportedTexture=ref(100284))
            m['ApparenceModel'] = appearance(False)
            cm['UnitListCompany'] = copy(74508, 'single', NbUniteInCompagnieMax=1)
            orders = dict(CanLoadIntoTransport=True, CanMerge=False)
        cm['ModernWarfareOrderable'] = selector(cm['ModernWarfareOrderable']['ref'], source+'/orders', **orders)
        co = copy(company, source+'/company', Modules=list(cm.items()),
                  ClassNameForDebug='Company_RD_SPECIAL_'+source,
                  _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+source)
        m['CompanyUnit'] = selector(m['CompanyUnit']['ref'], source+'/member', CompanyDescriptor=co)
        unit = copy(donor, source+'/unit', Modules=list(m.items()),
                    ClassNameForDebug='Unit_RD_SPECIAL_'+source,
                    _ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+source)
        deployed.append(dict(source=source, unit=unit['ref'], company=co['ref']))
    # A naval unit may also be bought without its escort. Offer the option
    # on the existing hull instead of fabricating a second standalone hull.
    source = 'Ka_27PLP_Option'
    name = token(prefix+source)
    labels[name] = 'Ka-27PL-P [DECK]'.encode('utf-16le')
    side = modules(heli)
    preview_route(side,modules(ship))
    # The cursor label uses the outer transport's company even before
    # deploy() swaps the pair. Keep the Ka-27 menu name and card artwork.
    menu_modules = modules(56061)
    menu_modules['Label'] = modules(co_id)['Label']
    menu_co = copy(56061,'option-company',Modules=list(menu_modules.items()),
                   ClassNameForDebug='Company_RD_SPECIAL_'+source,
                   _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+source)
    side['CompanyUnit'] = selector(31396,'option-member',CompanyDescriptor=menu_co)
    side['Transporter'] = selector(30472,'choice',Categories=['rd_deck_option'])
    # The ship provides the only showroom model for the pair.
    side['ApparenceModel'] = copy(34313,'no-duplicate',Selection=[ref(34410)],Default=m['ApparenceModel'])
    option = copy(heli,'option',Modules=list(side.items()),NameInMenuToken=name.hex(),
                  ClassNameForDebug='Unit_RD_SPECIAL_'+source,
                  _ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+source,
                  ShowInMenu=[False,True,True,True,True],
                  TextureTransportForInterface=d.read(heli)['TextureForInterface'],
                  UnitMovingType=9,MaxDeployableAmount=d.read(ship)['MaxDeployableAmount'])
    main = modules(ship)
    main['Transportable'] = copy(22559,'choice-list',Categories=['rd_deck_option'],
                                 TransportListAvailableForSpawn=[option],TransportedTexture=ref(100284))
    bare = 'Sovremenny_Bare'
    bare_co = copy(co_id, 'bare-company', ClassNameForDebug='Company_RD_SPECIAL_'+bare,
                   _ShortDatabaseName='Descriptor_Company_RD_SPECIAL_'+bare)
    bare_modules = modules(ship)
    bare_modules['CompanyUnit'] = selector(bare_modules['CompanyUnit']['ref'], 'bare-member',
                                           CompanyDescriptor=bare_co)
    solo = copy(ship, 'bare', ClassNameForDebug='Unit_RD_SPECIAL_'+bare,
                _ShortDatabaseName='Descriptor_Unit_RD_SPECIAL_'+bare, Modules=list(bare_modules.items()))
    deployed.append(dict(source=bare, unit=solo['ref'], company=bare_co['ref']))
    main['ApparenceModel'] = ship_art
    e.patch(ship,Modules=list(main.items()),TextureTransportForInterface=d.read(ship)['TextureForInterface'])
    cards = [dict(source=source,unit=option['ref'],company=menu_co['ref'],serializer_id=cfg['option_id'])]
    parked = copy(94363, 'marker', WorldIndex=0, ClassNameForDebug='Marker_RD_Ka27',
                  _ShortDatabaseName='Descriptor_Marker_RD_Ka27', Modules=[
                      ('TypeUnit', copy(43025, 'kind', GenerateName=False)),
                      ('Position', copy(34636, 'pos', InGeoDb=False, AddToHexagonMap=False,
                                        PorteurMustBeVisible=False, ClampInWorld=False,
                                        GfxDescriptorPorteur=ref(18537))),
                      ('LinkTeam', ref(20864)), ('ApparenceModel', appearance(True))])
    serial, catalog = (report['c625'][k] for k in ('serializer','catalog'))
    ids = d.read(serial)['PactUnitIds']
    assert cfg['option_id'] not in dict(ids) and dict(ids)[453] == ref(ship)
    e.patch(serial, PactUnitIds=ids+[[c['serializer_id'],ref(c['unit'])] for c in cards])
    e.patch(catalog, PlayableUnits=d.read(catalog)['PlayableUnits']+[ref(c['unit']) for c in cards])
    report['naval'] = dict(cards=cards, main=ship, solo=solo['ref'], option=option['ref'], ship=deployed[0]['unit'],
                           heli=deployed[1]['unit'], parked=parked['ref'])
    packed, after = e.finish()
    return export_units(packed, deployed+cards), after


def verify(d, rec):
    verify_route(d,rec)
    def module(i, k):
        return d.read(body(d, dict(d.read(i)['Modules'])[k]))
    ship, heli = rec['ship'], rec['heli']
    assert dict(d.read(rec['solo'])['Modules'])['ApparenceModel'] == {'ref':30714}
    assert dict(d.read(ship)['Modules'])['ApparenceModel'] == {'ref':30714}
    ship_art = module(rec['main'], 'ApparenceModel')['Depiction']['ref']
    hull = d.read(d.read(ship_art)['DepictionTemplate']['ref'])
    part, = hull['SubDepictions']
    show = d.read(d.read(part['ref'])['Depiction']['ref'])
    assert show['Selector'] == {'ref':94256} and not show.get('SubDepictions')
    assert show['DepictionAlternatives'] == [{'ref':i} for i in (75480,75481,75482,100742)]
    cargo = module(heli, 'Transportable')
    assert cargo['Categories'] == module(ship, 'Transporter')['Categories'] == CATEGORY
    assert not cargo.get('TransportListAvailableForSpawn')
    assert module(rec['main'],'Transportable')['TransportListAvailableForSpawn'] == [{'ref':rec['option']}]
    assert cargo['SuppressDamageRatioIfTransporterKilled'] == .75
    assert 'Supply' not in dict(d.read(ship)['Modules'])
    for unit, order in ((ship,'CanUnloadFromTransport'),(heli,'CanLoadIntoTransport')):
        co = module(unit,'CompanyUnit')['CompanyDescriptor']['ref']
        assert module(co,'ModernWarfareOrderable')[order]
        assert module(co,'UnitListCompany')['NbUniteInCompagnieMax'] == 1
    assert d.read(rec['option'])['MaxDeployableAmount'] == d.read(ship)['MaxDeployableAmount']
    def label(unit):
        return module(module(unit,'CompanyUnit')['CompanyDescriptor']['ref'],'Label')
    assert label(rec['option']) == label(rec['main'])
    assert label(heli) == module(56061,'Label')
    assert label(heli)['CompanyName'] != label(rec['option'])['CompanyName']
    assert module(rec['main'],'Transportable')['TransportedTexture'] == label(heli)['RTSTexture']
    assert d.read(rec['option'])['NameInMenuToken'] != d.read(ship)['NameInMenuToken']
    assert set(dict(d.read(rec['parked'])['Modules'])) == {'Position','LinkTeam','TypeUnit','ApparenceModel'}
    for i in (heli,rec['parked']):
        a = module(i,'ApparenceModel')
        template = d.read(d.read(a['Depiction']['ref'])['DepictionTemplate']['ref'])
        assert not template.get('SubDepictions')
        assert bool(template.get('SubDepictionGenerators')) == (i == heli)
        assert template['DepictionAlternatives'] == d.read(56062)['DepictionAlternatives']
