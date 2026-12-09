"""Build the independent SPECIAL category and its cloned Chinese test units."""
import argparse
import json
from pathlib import Path
import sys
import struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fpv.build_data import Editor,Edat,MEMBER
from fpv.deploy import ACTIVE,GAME,ROOT
from deck_layout import digest
from reader import names

STAGE=ROOT/'development/build/special-category'
NDF=ACTIVE/'131544/NDF_Win.dat'
RECON,SPECIAL=10,14  # 14 is the existing, unused Defense factory enum.
DONORS=(18889,18739)  # CHI LIE REN and BJ212 ZC; originals remain in RECON.

def export_units(packed,units):
    """Saved profiles resolve object paths through EXPR, independently of deck IDs."""
    from fpv.build_data import unpack_ndf,pack_ndf,replace_sections
    raw,sections=unpack_ndf(packed)
    section=lambda key:bytes(raw[sections[key][0]:sum(sections[key])])
    tokens=names(section('TRAN'))
    tree=section('EXPR')
    def read(offset):
        token,oid,count=struct.unpack_from('<III',tree,offset)
        children=[read(offset+12+relative) for relative in struct.unpack_from('<'+'I'*count,tree,offset+12)]
        return [token,oid,children]
    root=read(0)
    def paths(node,prefix=()):
        path=prefix+(tokens[node[0]],)
        result={path:node[1]}
        for child in node[2]:result.update(paths(child,path))
        return result
    original_paths=paths(root)
    parent=root
    for name in ('GFX','Everything'):
        parent=next(child for child in parent[2] if tokens[child[0]]==name)
    for unit in units:
        for kind,oid in [('Unit',unit['unit']),('Company',unit['company'])]:
            name=f'Descriptor_{kind}_RD_SPECIAL_{unit["source"]}'
            assert name not in tokens
            parent[2].append([len(tokens),oid,[]])
            tokens.append(name)
    parent[2].sort(key=lambda node:tokens[node[0]])
    updated_paths=paths(root)
    assert all(updated_paths[path]==oid for path,oid in original_paths.items())
    assert len(updated_paths)==len(original_paths)+2*len(units)
    def encode(node):
        children=[encode(child) for child in node[2]]
        offsets=[];cursor=len(children)*4
        for child in children:offsets.append(cursor);cursor+=len(child)
        return struct.pack('<III',node[0],node[1],len(children))+struct.pack('<'+'I'*len(offsets),*offsets)+b''.join(children)
    tree=encode(root)
    assert paths(read(0))==updated_paths
    return pack_ndf(replace_sections(raw,sections,{
        'EXPR':tree,'TRAN':b''.join(struct.pack('<I',len(t.encode('latin1')))+t.encode('latin1') for t in tokens)}))

def recipe(e,unit_factory=SPECIAL):
    d=e.db
    manager=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckRuleManager')
    r=d.read(manager)
    for field in ('DefaultCostMatrix','DefaultSlotMatrix'):
        rows=r[field]
        assert SPECIAL not in dict(rows) and len(rows)==9
        e.patch(manager,**{field:rows+[[SPECIAL,dict(rows)[RECON]]]})
    for i in range(len(d.o)):
        if d.cls(i)!='TDeckRulesModifier':continue
        row=d.read(i)
        for field in ('Availability','ActivationCost','SlotsAvailable','ExperienceBonus'):
            rows=row.get(field,[])
            if RECON in dict(rows):
                assert SPECIAL not in dict(rows)
                e.patch(i,**{field:rows+[[SPECIAL,dict(rows)[RECON]]]})
    armor=dict(r['ModifiersForUnitType'])['5c76718b57360e00']['ref']
    e.patch(armor,ActivationPoints=max(d.read(armor).get('ActivationPoints',0),90-r['DefaultActivationPoints']))
    serializer=next(i for i in range(len(d.o)) if d.cls(i)=='TShowRoomDeckSerializer')
    ids=list(d.read(serializer)['PactUnitIds'])
    unused=iter(i for i in range(1,2048) if i not in dict(ids))
    units=[]
    hunter_transport=dict(d.read(DONORS[0])['Modules'])['Transportable']['ref']
    transports=[v['ref'] for v in d.read(hunter_transport)['TransportListAvailableForSpawn']]
    donors=list(DONORS)+transports
    for donor in (donors if unit_factory else ()):
        row=d.read(donor)
        assert row['MotherCountry']=='CHI'
        if donor in DONORS:assert row['Factory']==RECON
        key=f'special-category/unit-{donor}'
        unit=e.clone(donor,key)
        modules=dict(row['Modules'])
        company_source=d.read(d.read(modules['CompanyUnit']['ref'])['Default']['ref'])['CompanyDescriptor']['ref']
        company=e.clone(company_source,key+'/company')
        e.patch(company,ClassNameForDebug=f'Company_RD_SPECIAL_{donor}',
                _ShortDatabaseName=f'Descriptor_Company_RD_SPECIAL_{donor}')
        modules['CompanyUnit']=e.ref(e.selector(modules['CompanyUnit']['ref'],key+'/company-link',
                                        CompanyDescriptor=e.ref(company))[0])
        e.patch(unit,Factory=unit_factory,Modules=list(modules.items()),
                ClassNameForDebug=f'Unit_RD_SPECIAL_{donor}',
                _ShortDatabaseName=f'Descriptor_Unit_RD_SPECIAL_{donor}')
        identifier=next(unused)
        ids.append([identifier,e.ref(unit)])
        units.append({'source':donor,'unit':unit,'company':company,'serializer_id':identifier,
                      'name':row.get('AliasName',row['ClassNameForDebug'])})
    if units:
        copies={unit['source']:unit['unit'] for unit in units}
        transport_module=e.clone(hunter_transport,'special-category/hunter-transport-links')
        e.patch(transport_module,TransportListAvailableForSpawn=[e.ref(copies[source]) for source in transports])
        modules=dict(e.changes[copies[DONORS[0]]]['Modules'])
        modules['Transportable']=e.ref(transport_module)
        e.patch(copies[DONORS[0]],Modules=list(modules.items()))
        assert len(set(copies.values()))==len(donors)
        assert all(copies[source]!=source for source in donors)
        assert all(e.ref(source) not in e.changes[transport_module]['TransportListAvailableForSpawn']
                   for source in transports)
    e.patch(serializer,PactUnitIds=ids)
    catalog=next(i for i in range(len(d.o)) if d.cls(i)=='TAllUnits')
    playable=d.read(catalog)['PlayableUnits']
    assert all(e.ref(donor) in playable for donor in DONORS)
    if units:e.patch(catalog,PlayableUnits=playable+[e.ref(unit['unit']) for unit in units])
    return manager,serializer,units

def build(mode,unit_factory=SPECIAL):
    STAGE.mkdir(parents=True,exist_ok=True)
    candidates={}
    sources={}
    report={'mode':mode}
    if mode=='independent':
        archive=Edat(NDF)
        e=Editor(archive.get(MEMBER))
        manager,serializer,units=recipe(e,unit_factory)
        packed,after=e.finish()
        packed=export_units(packed,units)
        target=STAGE/'NDF_Win.dat'
        archive.write(target,{MEMBER:packed})
        readback=Edat(target)
        assert all(archive.get(n)==readback.get(n) for n in archive.entries if n!=MEMBER)
        assert readback.get(MEMBER)==packed
        for i in range(len(e.db.o)):
            if i not in e.changes:assert after.o[i]==e.db.o[i]
        assert len(after.read(manager)['DefaultSlotMatrix'])==10
        for unit in units:
            assert after.read(unit['unit'])['Factory']==unit_factory
            assert after.o[unit['source']]==e.db.o[unit['source']]
        for field in ('Nationalities','CountriesNATO','CountriesPACT','Coalitions','UnitTypes','Categories','OtanUnitIds'):
            assert after.read(serializer)[field]==e.db.read(serializer)[field]
        assert after.read(serializer)['PactUnitIds'][:len(e.db.read(serializer)['PactUnitIds'])]==e.db.read(serializer)['PactUnitIds']
        # Airport routing is unchanged, so the installed air/naval plugin remains compatible.
        routing=lambda db:sorted((db.read(i)['DescriptorId'],db.read(i)['Factory']) for i in range(len(db.o))
            if db.cls(i)=='TUniteAuSolDescriptor' and db.read(i).get('Factory') in (7,12))
        assert routing(after)==routing(e.db)
        candidates[NDF.relative_to(GAME).as_posix()]=str(target)
        sources[str(NDF)]=digest(NDF)
        plugin=ACTIVE/'special_category.wrgp.dll'
        candidate=STAGE/'runtime/special_category.wrgp.dll'
        assert candidate.is_file(),'Run build.cmd first'
        candidates[plugin.relative_to(GAME).as_posix()]=str(candidate)
        report.update(factory=unit_factory,units=units,modified_objects=sorted(e.changes),airport_routing_unchanged=True)
    report.update(source=sources,candidates={path:{'source':p,'sha256':digest(Path(p))} for path,p in candidates.items()})
    (STAGE/'candidate.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['independent'])
    parser.add_argument('--unit-factory',type=int,choices=[0,RECON,SPECIAL],default=SPECIAL,
                        help='Use RECON only for the clone-versus-category diagnostic control')
    args=parser.parse_args()
    build(args.mode,args.unit_factory)
