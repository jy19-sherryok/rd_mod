"""Build a private YW-381 illumination loadout above firefighter; never install."""
import hashlib,json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from airborne_ew.build_data import AircraftEditor,digest
from fpv.build_data import ROOT,Edat,MEMBER,extend_dictionary
from fpv.deploy import ACTIVE
from awacs.build_data import body
from formats import unpack_ndf,pack_ndf,replace_sections

STAGE=ROOT/'development/build/illumination'
CONFIG=ROOT/'development/mod/illumination.json'
TOKEN=(int.from_bytes(hashlib.sha256(b'rd_mod/illumination/name').digest()[:8],'little')&((1<<60)-1)).to_bytes(8,'little')

def recipe(e,c):
    d=e.db;ref=e.ref;key='illumination/v1';uid=c['unit'];mods=dict(d.read(uid)['Modules'])
    wm=d.read(body(d,mods['WeaponManager']));turrets=[]
    ammo=e.clone(c['smoke_ammunition'],key+'/command-ammo')
    radius=c['radius_metres']*52
    cluster=d.read(c['cluster_donor'])
    e.patch(ammo,Name=TOKEN.hex(),TypeName=TOKEN.hex(),Arme=cluster['Arme'],
            IsSubAmmunition=True,PhysicalDamages=c['physical_damage'],SuppressDamages=c['suppression'],
            RadiusSplashPhysicalDamages=0.0,RadiusSplashSuppressDamages=radius,RayonPinned=0.0,
            FireTriggeringProbability=0.0,InterfaceWeaponTexture=cluster['InterfaceWeaponTexture'])
    # Keep the original smoke descriptor on the command round so retail
    # Smoke Pos still selects, aims, fires, consumes stock and resupplies it.
    # A second real NDF round performs the impact without creating smoke.
    impact=e.clone(c['smoke_ammunition'],key+'/impact-ammo')
    e.changes[impact]=dict(e.changes[ammo])
    e.changes[impact]['DescriptorId']=hashlib.sha256(b'rd_mod/illumination/impact').digest()[:16].hex()
    found=[]
    for tr in wm['TurretDescriptorList']:
        mounts=[];changed=False
        for mr in d.read(tr['ref'])['MountedWeaponDescriptorList']:
            row=d.read(mr['ref'])
            if row['Ammunition']['ref']==c['smoke_ammunition']:
                mount=e.clone(mr['ref'],key+'/mount');e.patch(mount,Ammunition=ref(ammo));mounts.append(ref(mount));changed=True;found.append(mount)
            else:mounts.append(mr)
        if changed:
            turret=e.clone(tr['ref'],key+'/turret');e.patch(turret,MountedWeaponDescriptorList=mounts);turrets.append(ref(turret))
        else:turrets.append(tr)
    assert len(found)==1
    mods['WeaponManager']=ref(e.selector(mods['WeaponManager']['ref'],key+'/weapon-manager',TurretDescriptorList=turrets)[0])
    e.patch(uid,Modules=list(mods.items()))
    # A minimal world-0 entity supplies HaloController without a model,
    # selection, company, scanner, damage module or terrain obstruction.
    # SmokeApparenceController evaluated the operator but did not display it.
    # The native halo controller publishes one circle, so use a full-width
    # disc rather than several operators which overwrite that circle.
    marker=e.clone(94363,key+'/marker')
    drawer=e.clone(4,key+'/translucent-fill');e.patch(drawer,Color=c['fill_color_bgra'],MinWidth=radius,MaxWidth=radius,MinRadiusExpander=0.0,MaxRadiusExpander=0.0)
    halo=e.clone(81203,key+'/continuous-halo');e.patch(halo,CircleDrawer=ref(drawer),Property='haloIllumination',DefaultRadius=radius)
    template=e.clone(59025,key+'/marker-template');e.patch(template,Operators=[ref(halo)])
    carrier=e.clone(47332,key+'/marker-carrier');e.patch(carrier,DepictionTemplate=ref(template))
    appearance=e.clone(34422,key+'/marker-appearance');e.patch(appearance,Depiction=ref(carrier))
    halo_module=e.clone(20871,key+'/halo-module');e.patch(halo_module,Selection=[],Default=ref(appearance))
    position=e.clone(34636,key+'/marker-position');e.patch(position,InGeoDb=False,AddToHexagonMap=False,PorteurMustBeVisible=False,Radius=radius)
    kind=e.clone(43025,key+'/marker-kind');e.patch(kind,GenerateName=False)
    e.patch(marker,WorldIndex=0,Modules=[('TypeUnit',ref(kind)),('Position',ref(position)),('LinkTeam',ref(20864)),('Halo',ref(halo_module))],ClassNameForDebug='Marker_RD_Illumination',_ShortDatabaseName='Descriptor_Marker_RD_Illumination')
    return {'unit':uid,'command_ammunition':ammo,'impact_ammunition':impact,'marker':marker,
            'circle':drawer,'halo':halo,'template':template,'radius_units':radius}

def main():
    STAGE.mkdir(parents=True,exist_ok=True)
    state=STAGE/'deployment.json';assert not state.exists() or json.loads(state.read_text())['status']!='installed'
    lower=json.loads((STAGE.parent/'firefighter/deployment.json').read_text());assert lower['status']=='installed'
    for p,v in lower['files'].items():assert digest(Path(p))==v['installed'],p
    source=ACTIVE/'131544/NDF_Win.dat';shutil.copy2(source,STAGE/'source-NDF_Win.dat');a=Edat(source);e=AircraftEditor(a.get(MEMBER));c=json.loads(CONFIG.read_text());r=recipe(e,c)
    packed,after=e.finish()
    # Remove optional references only after all offset-based edits finish.
    spans={};after.decode(r['impact_ammunition'],spans);objects=list(after.o)
    raw=objects[r['impact_ammunition']]
    for name in sorted(('SmokeDescriptor','FireDescriptor'),key=lambda k:spans[k][0],reverse=True):
        start,end=spans[name];raw=raw[:start-4]+raw[end:]
    objects[r['impact_ammunition']]=raw
    raw_ndf,sections=unpack_ndf(packed)
    packed=pack_ndf(replace_sections(raw_ndf,sections,{'OBJE':b''.join(x+b'\xab'*4 for x in objects)}))
    after=AircraftEditor(packed).db;a.write(STAGE/'NDF_Win.dat',{MEMBER:packed})
    changed=[i for i in range(len(e.db.o)) if e.db.o[i]!=after.o[i]];assert changed==[c['unit']],changed
    loc=Edat(ACTIVE/'130278/131544/ZZ_Win.dat');loc.write(STAGE/'ZZ_Win.dat',{n:extend_dictionary(loc.get(n),{TOKEN:c['name'].encode('utf-16le')},{}) for n in loc.entries if n.endswith(r'\localisation\unites.dic')})
    guid=lambda i:'{{'+','.join(str(x) for x in bytes.fromhex(after.read(i)['DescriptorId']))+'}}'
    lines=['#pragma once','#include <array>','#include <cstdint>','namespace rd::illumination::data {','using Guid=std::array<std::uint8_t,16>;']
    for name,i in [('unit',c['unit']),('command',r['command_ammunition']),('impact',r['impact_ammunition']),('marker',r['marker'])]:lines.append(f'inline const Guid {name}={guid(i)};')
    lines += [f'inline constexpr float radius={r["radius_units"]:.8f}f;',f'inline constexpr unsigned duration_ticks={round(c["duration_seconds"]*5)};',f'inline constexpr float stealth_factor={c["stealth_factor"]:.8f}f;',f'inline constexpr float extra_height={c["cluster_flash_local_height"]*(c["burst_height_multiplier"]-1):.8f}f;', 'inline bool halo_radius(float r){return r==radius;}','}']
    (STAGE/'illumination_data.h').write_text('\n'.join(lines)+'\n')
    for h in ('firefighter_data.h','air_ew_data.h','awacs_data.h'):shutil.copy2(STAGE.parent/'firefighter'/h,STAGE/h)
    r.update(source_sha256=digest(source),ndf_sha256=digest(STAGE/'NDF_Win.dat'),modified_original_objects=changed,original_objects=len(e.db.o))
    (STAGE/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
