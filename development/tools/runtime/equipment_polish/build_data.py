"""Build equipment presentation/tuning above engineer, without installing."""
import hashlib,io,json,shutil,struct,sys,urllib.request,zlib
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor,digest,token
from fpv.build_data import ROOT,Edat,MEMBER,extend_dictionary,unpack_ndf,pack_ndf,replace_sections
from fpv.deploy import ACTIVE
from awacs.build_data import body
from scenario import portrait
STAGE=ROOT/'development/build/equipment-polish'
CONFIG=ROOT/'development/mod/equipment_polish.json'
ART=r'pc\texture\pack\commoninterface.ppk'
ART_REL='116084/130278/ZZ_4.dat'

def draw_badge(picture,badge):
    color={'EW':(128,60,170),'FIRE':(190,65,35),'LINK':(30,130,150),'AEW':(35,110,165),'ILLUM':(165,45,45)}.get(badge,(90,100,110))
    draw=ImageDraw.Draw(picture);font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',10)
    box=draw.textbbox((0,0),badge,font=font);w=box[2]+8
    draw.rectangle((0,70,w,83),fill=color);draw.text((4,70),badge,font=font,fill='white')

def texture_entry(path):
    return path.replace('GameData:/','pc/texture/').replace('/','\\').lower().removesuffix('.png')+'.tgv'

def decode(raw):
    w,h=struct.unpack_from('<II',raw,8);off,size=struct.unpack_from('<II',raw,48)
    chunk=raw[off:off+size];pixels=zlib.decompressobj().decompress(chunk[8:]) if chunk[:4]==b'ZIPO' else chunk
    head=bytearray(128);head[:4]=b'DDS ';struct.pack_into('<7I',head,4,124,0x81007,h,w,len(pixels),0,0)
    struct.pack_into('<II4s',head,76,32,4,b'DXT1');struct.pack_into('<I',head,108,0x1000)
    return Image.open(io.BytesIO(bytes(head)+pixels)).convert('RGB')

def private_module(e,mods,key,uid,**fields):
    old=mods[key]['ref'];tag=f'equipment/{uid}/{key}'
    if e.db.cls(old)=='TModuleSelector':
        oid=e.selector(old,tag,**fields)[0]
        if key=='TypeUnit':
            selection=[]
            for idx,r in enumerate(e.db.read(old).get('Selection',[])):
                filt=e.db.read(r['ref'])
                if 'Descriptor' in filt:
                    descriptor=filt['Descriptor']['ref'];assert e.db.cls(descriptor)=='TTypeUnitModuleDescriptor'
                    copy=e.clone(descriptor,tag+f'/context-{idx}');e.patch(copy,**fields)
                    fr=e.clone(r['ref'],tag+f'/filter-{idx}');e.patch(fr,Descriptor=e.ref(copy));r=e.ref(fr)
                selection.append(r)
            e.patch(oid,Selection=selection)
    else:oid=e.clone(old,tag);e.patch(oid,**fields)
    mods[key]=e.ref(oid)

def tune_gun(e,mods,spec):
    d=e.db;uid=spec['id'];g=spec['gun'];old=d.read(body(d,mods['WeaponManager']));turrets=[];labels={};edited=0
    t=token(f'equipment/{uid}/gun');labels[t]=g['name'].encode('utf-16le')
    for tr in old['TurretDescriptorList']:
        mounts=[];changed=False
        for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
            m=d.read(mr['ref']);a=d.read(m['Ammunition']['ref'])
            if a.get('PorteeMaximale',0)>150000 and a.get('Arme',0) in (3,21,27):
                ammo=e.clone(m['Ammunition']['ref'],f'equipment/{uid}/gun-{edited}')
                hr=e.clone(a['HitRollRule']['ref'],f'equipment/{uid}/hit-{edited}')
                e.patch(hr,HitProbability=g['accuracy'],HitProbabilityWhileMoving=0.6)
                fields=dict(Name=t.hex(),HitRollRule=e.ref(hr),PorteeMaximale=g['range']*520/7,
                    PorteeMaximaleBateaux=g['range']*520/7,TempsEntreDeuxTirs=g['reload'],TempsEntreDeuxSalves=g['reload'],
                    NbTirParSalves=g['rounds'],AffichageMunitionParSalve=g['rounds'])
                if a['Arme']!=3:fields['Arme']=g['ap']+4
                e.patch(ammo,**fields);copy=e.clone(mr['ref'],f'equipment/{uid}/mount-{edited}');e.patch(copy,Ammunition=e.ref(ammo))
                mounts.append(e.ref(copy));changed=True;edited+=1
            else:mounts.append(mr)
        if changed:
            copy=e.clone(tr['ref'],f'equipment/{uid}/turret-{len(turrets)}');e.patch(copy,MountedWeaponDescriptorList=mounts);turrets.append(e.ref(copy))
        else:turrets.append(tr)
    assert edited==2
    private_module(e,mods,'WeaponManager',uid,TurretDescriptorList=turrets)
    return labels

def tune_missiles(e,spec):
    """Keep registered ammo identities, update their native aura tiers too."""
    d=e.db;labels={};touched=set()
    awacs=json.loads((STAGE.parent/'awacs/data/report.json').read_text())
    ew=json.loads((STAGE.parent/'airborne-ew/report.json').read_text())
    for missile in spec['missiles']:
        aid=missile['ammo'];ammo=d.read(aid);name=token(f'equipment/{spec["id"]}/{missile["name"]}')
        labels[name]=missile['name'].encode('utf-16le')
        hit=e.clone(ammo['HitRollRule']['ref'],f'equipment/{spec["id"]}/missile-hit-{aid}')
        hr={k:missile['accuracy'] for k in ('HitProbability','HitProbabilityWhileMoving') if k in d.read(ammo['HitRollRule']['ref'])}
        e.patch(hit,**hr)
        fields={'Name':name.hex(),'HitRollRule':e.ref(hit),'PorteeMaximaleHA':missile['range_air']*520/7}
        if 'range_helo' in missile:fields['PorteeMaximaleTBA']=missile['range_helo']*520/7
        e.patch(aid,**fields);touched.add(aid)
        pairs=[(idx,pair) for idx,pair in enumerate(awacs['ammo_pairs']) if pair['source']==aid]
        if not pairs:
            assert ammo.get('Guidance')!=1;continue
        assert len(pairs)==1;index,pair=pairs[0]
        variants={pair['enhanced']:0.0}
        for tier in ew['tiers']:variants[tier['ammunition'][index]]=tier['coefficient']
        for target,coefficient in variants.items():
            scale=1/(1+coefficient);extra={'Name':name.hex()}
            for k,v in fields.items():
                if k.startswith('PorteeMaximale'):extra[k]=v*(1+.25*scale)
            rule=d.read(target)['HitRollRule']['ref']
            assert rule!=ammo['HitRollRule']['ref']
            e.patch(rule,**{k:v+(min(.9,v*1.5)-v)*scale for k,v in hr.items()})
            e.patch(target,**extra);touched.update((target,rule))
    return labels,sorted(touched)

def main():
    STAGE.mkdir(parents=True,exist_ok=True);state=STAGE/'deployment.json'
    assert not state.exists() or json.loads(state.read_text())['status']!='installed','Restore equipment-polish before build'
    lower=json.loads((STAGE.parent/'engineer/deployment.json').read_text());assert lower['status']=='installed'
    for p,r in lower['files'].items():assert digest(Path(p))==r['installed'],p
    c=json.loads(CONFIG.read_text());source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat')
    a=Edat(source);e=AircraftEditor(a.get(MEMBER));d=e.db;labels={};rows=[]
    outer=Edat(ACTIVE/ART_REL);inner_path=STAGE/'commoninterface.ppk';inner_path.write_bytes(outer.get(ART));shutil.copy2(inner_path,STAGE/'source-art.ppk');inner=Edat(inner_path)
    original=Edat(ROOT/'development/build/source-game/Data/WarGame/PC'/ART_REL)
    original_path=STAGE/'original.ppk';original_path.write_bytes(original.get(ART));retail=Edat(original_path)
    photos=STAGE/'photos';photos.mkdir(exist_ok=True)
    for name,meta in c['photos'].items():
        dest=photos/(name+'.jpg')
        if not dest.exists():dest.write_bytes(urllib.request.urlopen(urllib.request.Request(meta['url'],headers={'User-Agent':'RDMod/1.0 private game card audit'}),timeout=45).read())
        Image.open(dest).verify()
    china=d.read(20807)['TextureMotherCountryForInterface'];edits={};missile_edits=[]
    for spec in sorted(c['units'],key=lambda s:str(s['id'])):
        uid=spec['id'];u=d.read(uid);mods=dict(u['Modules']);fields={'ProductionPrice':[spec['price']]*5,'TextureMotherCountryForInterface':china}
        t=token(f'equipment/{uid}/name');labels[t]=spec['name'].encode('utf-16le');fields['NameInMenuToken']=t.hex()
        private_module(e,mods,'TypeUnit',uid,NameInMenuToken=t.hex(),MotherCountry='CHI')
        if spec.get('operational'):
            fields['IsPrototype']=False
            prototype='23b8605ed9380000'
            fields['UnitTypeTokens']=[x for x in u.get('UnitTypeTokens',[]) if x!=prototype]
            default=e.changes[mods['TypeUnit']['ref']]['Default']['ref'];typ=d.read(body(d,dict(u['Modules'])['TypeUnit']))
            e.patch(default,Filters=[[key,[x for x in values if x!=prototype]] for key,values in typ['Filters']])
        # Company labels are a separate localization consumer.
        link=body(d,mods['CompanyUnit']);cid=d.read(link)['CompanyDescriptor']['ref'];cm=[]
        users=[]
        for other in range(len(d.o)):
            if d.cls(other)!='TUniteAuSolDescriptor':continue
            om=dict(d.read(other).get('Modules',[]))
            if 'CompanyUnit' in om and d.read(body(d,om['CompanyUnit'])).get('CompanyDescriptor')==e.ref(cid):users.append(other)
        assert users==[uid],('Shared company',uid,users)
        for key,r in d.read(cid)['Modules']:
            bid=body(d,r)
            if 'CompanyName' in d.read(bid):
                if d.cls(r['ref'])=='TModuleSelector':r=e.ref(e.selector(r['ref'],f'equipment/{uid}/company-name',CompanyName=t.hex())[0])
                else:copy=e.clone(bid,f'equipment/{uid}/company-name');e.patch(copy,CompanyName=t.hex());r=e.ref(copy)
            cm.append([key,r])
        # Preserve the company GUID and its saved-profile export path too.
        e.patch(cid,Modules=cm)
        if 'year' in spec:fields['ProductionYear']=spec['year']
        if 'ecm' in spec:fields['HitRollECMModifier']=-spec['ecm']/100
        if 'speed' in spec:
            mf={'Maxspeed':spec['speed']*52}
            if 'road_speed' in spec:mf['SpeedBonusOnRoad']=spec['road_speed']/spec['speed']-1
            private_module(e,mods,'MouvementHandler',uid,**mf)
            # Aircraft VitesseCombat is a donor bookkeeping value; the native
            # flight physics uses Maxspeed. Ground combat speed must track it.
            if u['UnitMovingType']!=6:fields['VitesseCombat']=mf['Maxspeed']
        if 'endurance_seconds' in spec:
            fuel={'FuelMoveDuration':float(spec['endurance_seconds'])}
            if 'fuel_litres' in spec:fuel['FuelCapacity']=float(spec['fuel_litres'])
            private_module(e,mods,'Fuel',uid,**fuel)
        if 'stealth' in spec:private_module(e,mods,'Visibility',uid,UnitStealthBonus=spec['stealth'])
        if 'air_optics' in spec:
            scan=d.read(body(d,mods['ScannerConfiguration']))
            private_module(e,mods,'ScannerConfiguration',uid,OpticalStrengthAltitude=float(spec['air_optics']),
                SpecializedOpticalStrengths=[[k,float(spec['sea_optics']) if k==6 else v] for k,v in scan['SpecializedOpticalStrengths']])
        if 'armor' in spec:
            damage=d.read(body(d,mods['Damage']));common=d.read(damage['CommonDamageDescriptor']['ref']);armor=d.read(common['BlindageProperties']['ref'])
            tiers={d.read(i)['BaseBlindage']:i for i in range(len(d.o)) if d.cls(i)=='TArmorDescriptor' and 'BaseBlindage' in d.read(i)}
            copy=e.clone(common['BlindageProperties']['ref'],f'equipment/{uid}/armor');e.patch(copy,**{k:e.ref(tiers[v+4]) for k,v in zip(('ArmorDescriptorFront','ArmorDescriptorSides','ArmorDescriptorRear','ArmorDescriptorTop'),spec['armor'],strict=True)})
            cd=e.clone(damage['CommonDamageDescriptor']['ref'],f'equipment/{uid}/common-damage');e.patch(cd,BlindageProperties=e.ref(copy))
            private_module(e,mods,'Damage',uid,CommonDamageDescriptor=e.ref(cd))
        if 'gun' in spec:labels.update(tune_gun(e,mods,spec))
        if 'missiles' in spec:
            texts,changed=tune_missiles(e,spec);labels.update(texts);missile_edits+=changed
        if 'stocks' in spec:
            stocks=[-1]*len(d.read(body(d,mods['WeaponManager']))['Salves']);main=[False]*4
            for slot,stock in spec['stocks'].items():stocks[int(slot)]=stock;main[int(slot)]=True
            private_module(e,mods,'WeaponManager',uid,Salves=stocks,SalvoIsMainSalvo=main)
        old_entry=texture_entry(d.read(u['TextureForInterface']['ref'])['FileName'])
        picture=decode(inner.get(old_entry))
        if 'portrait_donor' in spec:
            donor=d.read(spec['portrait_donor']);picture=decode(retail.get(texture_entry(d.read(donor['TextureForInterface']['ref'])['FileName'])))
        if 'photo' in spec:
            name=spec['photo'];path=photos/(name+'.jpg') if name in c['photos'] else STAGE.parent/'modeling/refinement/photos'/(name+'.jpg')
            picture=Image.open(path).convert('RGB')
            if name in c['photos']:picture=picture.crop(c['photos'][name]['crop'])
        picture=ImageOps.fit(picture,(164,84),method=Image.Resampling.LANCZOS)
        if spec.get('badge'):
            draw_badge(picture,spec['badge'])
        path=STAGE/f'{uid}-art.png';picture.save(path)
        # New indexed resources, including for existing photographic cards:
        # never overwrite the donor's shared card (notably the M8/Type 15).
        stem=f'zzzz_rd_equipment_{uid}';new_path=f'GameData:/Assets/2D/Interface/Common/UnitsIcons/PACT/{stem}.png';entry=texture_entry(new_path)
        encoded=portrait(inner.get(old_entry),path,STAGE/f'{uid}-card.png')
        template=max(n for n in inner.entries if n.rsplit('\\',1)[0]==entry.rsplit('\\',1)[0]);inner.add_sibling(inner_path,template,entry,encoded);inner=Edat(inner_path)
        icon=e.clone(u['TextureForInterface']['ref'],f'equipment/{uid}/portrait');e.patch(icon,FileName=new_path);fields['TextureForInterface']=e.ref(icon)
        e.patch(uid,Modules=list(mods.items()),**fields)
        rows.append({'unit':uid,'before_name_token':u['NameInMenuToken'],'before_price':u['ProductionPrice'],'name':spec['name'],'price':spec['price'],'portrait':entry,'portrait_sha256':hashlib.sha256(encoded).hexdigest()})
    # Plain SPECIAL copies and engineer transports keep their donor values,
    # portraits and labels; normalize only the unused context price slots.
    price_only=[127513,127517,127521,127525,127529,127533,133489,133493,133497]
    for uid in price_only:
        u=d.read(uid);e.patch(uid,ProductionPrice=[u['ProductionPrice'][0]]*5)
    # An earlier photo pass overwrote the shared M8 icon. Restore the retail
    # texture now that Type 15 has a private photograph.
    m8=texture_entry(d.read(d.read(126643)['TextureForInterface']['ref'])['FileName']);assert 'm8_buford' in m8
    edits[m8]=retail.get(m8);inner.write(STAGE/'updated.ppk',edits);outer.write(STAGE/'ZZ_4.dat',{ART:(STAGE/'updated.ppk').read_bytes()})
    packed,after=e.finish();objects=list(after.o);independent=[s['id'] for s in c['units'] if s.get('independent')]
    # Optional upgrade chains group cards before nation filtering. Foreign
    # predecessors hide otherwise-Chinese copies; retain identity, drop link.
    for uid in independent:
        spans={};after.decode(uid,spans)
        if 'UpgradeRequire' in spans:
            start,end=spans['UpgradeRequire'];objects[uid]=objects[uid][:start-4]+objects[uid][end:]
    raw,sections=unpack_ndf(packed);packed=pack_ndf(replace_sections(raw,sections,{'OBJE':b''.join(x+b'\xab'*4 for x in objects)}))
    a.write(STAGE/'NDF_Win.dat',{MEMBER:packed})
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat');loc.write(STAGE/'ZZ_Win.dat',{n:extend_dictionary(loc.get(n),labels,{}) for n in loc.entries if n.endswith(r'\localisation\unites.dic')})
    r={'source_sha256':digest(source),'ndf_sha256':digest(STAGE/'NDF_Win.dat'),'art_source_sha256':digest(ACTIVE/ART_REL),'art_sha256':digest(STAGE/'ZZ_4.dat'),'units':rows,'price_only':price_only,'missile_edits':missile_edits,'patched_objects':sorted(e.changes),'new_objects':len(e.objects)-len(d.o),'restored_donor_texture':m8,'photos':c['photos']}
    (STAGE/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps({'units':len(rows),'new_objects':r['new_objects'],'ndf_sha256':r['ndf_sha256']},indent=2))
if __name__=='__main__':main()
