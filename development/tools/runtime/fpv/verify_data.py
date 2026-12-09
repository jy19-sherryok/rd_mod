"""Semantic readback of the FPV candidate, against the exact input archive."""
import json
import hashlib
from pathlib import Path
import struct
from build_data import Editor, Edat, MEMBER, ROOT, LIE_REN, DONOR, TOKEN, dictionary
from deck_rules import armored_deck_patches


def main():
    folder = ROOT/'development/build/fpv/data'
    report = json.loads((folder/'report.json').read_text(encoding='utf8'))
    source = Path(report['source_path'])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == report['source_sha256']
    original = Edat(source)
    candidate = Edat(folder/'NDF_Win.dat')
    before = Editor(original.get(MEMBER)).db
    after = Editor(candidate.get(MEMBER)).db
    alias = lambda key: report['aliases']['rd_mod/fpv/v1/'+key]
    row = lambda key: after.read(alias(key))
    allowed = {LIE_REN, 115032}
    if report.get('armored_deck'):
        for patch in armored_deck_patches(before, report['armored_deck']):
            allowed.add(patch['object'])
            for field, spec in patch['fields'].items():
                assert after.read(patch['object'])[field] == spec['after']
    assert all(after.o[i] == before.o[i] for i in range(len(before.o)) if i not in allowed)
    assert after.read(115032)['PathDrawerBank'] == before.read(115032)['PathDrawerBank'] + [['rd_fpv_link',{'ref':alias('link-path')}]]
    assert row('link-gfx')['Width'] == 125 and not row('link-gfx')['UseCurvature']
    assert row('link-gfx')['ArrowWidth'] == 0 and row('link-gfx')['ArrowLength'] == 0
    assert row('link-path')['WaitingDuration'] == -2
    assert after.read(DONOR) == before.read(DONOR)
    hunter = dict(after.read(LIE_REN)['Modules'])
    wm = after.read(after.read(hunter['WeaponManager']['ref'])['Default']['ref'])
    assert wm['Salves'][:3] == [20,6,2]
    main, aux = [after.read(t['ref']) for t in wm['TurretDescriptorList']]
    assert main == before.read(48595)
    assert aux['MountedWeaponDescriptorList'] == [{'ref':61515},{'ref':alias('inventory-mount')}]
    assert row('inventory-ammo')['InterdireTirReflexe']
    assert row('inventory-ammo')['PorteeMaximale'] == 0
    assert row('inventory-ammo')['SupplyCost'] > 0, 'Native stock cost must never be zero'
    assert row('hit-rule')['HitProbability'] == 0.5
    unit = row('unit')
    assert unit['UnitMovingType'] == 6 and unit['Factory'] == 11
    assert unit['ProductionTime'] == 0, 'Do not inherit the Kiowa reinforcement delay'
    assert unit['ShowInMenu'] == [False]*5 and unit['MaxDeployableAmount'] == [0]*5
    testing = report.get('profile', 'normal') == 'test'
    health = 10 if testing else 1
    assert row('Damage/body')['MaxDamages'] == health and row('Damage/body')['MaxHPForHUD'] == health
    speed, optics = (300,220) if testing else (200,170)
    assert row('MouvementHandler/body')['Maxspeed']/52 == speed
    assert unit['VitesseCombat']/52 == speed
    donor_move=before.read(before.read(dict(before.read(DONOR)['Modules'])['MouvementHandler']['ref'])['Default']['ref'])
    for field in ('MaxAcceleration','MaxDeceleration','CyclicManoeuvrability',
                  'TorqueManoeuvrability','GFactorLimit'):
        assert abs(row('MouvementHandler/body')[field]-donor_move[field]*5)<.001, field
    for field in ('LateralSpeed','UpwardSpeed'):
        assert row('MouvementHandler/body')[field]==donor_move[field], field
    assert abs(row('MouvementHandler/body')['TempsDemiTour']-donor_move['TempsDemiTour']/5)<.001
    assert row('MouvementHandler/body')['MaxInclination']==donor_move['MaxInclination']
    assert abs(row('Position/body')['LowAltitudeFlyingAltitude']-80*520/7)<.001
    assert row('Position/body')['NearGroundFlyingAltitude']==row('Position/body')['LowAltitudeFlyingAltitude']
    assert row('Fuel/body')['FuelMoveDuration']*speed/3600 == 100
    assert row('ScannerConfiguration/body')['OpticalStrength'] == optics
    assert row('ScannerConfiguration/body')['SpecializedOpticalStrengths'] == [[6,float(optics)]]
    assert row('ScannerConfiguration/body')['OpticalStrengthAltitude'] == 170
    assert not any(row('orders/body')[k] for k in ('CanLand','CanGoUp','CanGoDown','CanMerge','CanSplitCompany','CanFollowFormation','CanSpread'))
    assert row('orders/body')['CanMove'] and row('orders/body')['CanAttack'] and row('orders/body')['CanMoveAndAttack']
    assert row('company-list')['NbUniteInCompagnieMax'] == 1
    assert 'GroupableUnit' in dict(row('company')['Modules'])  # Internal state; group orders disabled below.
    assert row('company-label/body')['CompanyName'] == TOKEN.hex()
    apache_label = dict(before.read(55738)['Modules'])['Label']['ref']
    apache_label = before.read(before.read(apache_label)['Default']['ref'])
    for key in ('RTSTexture','NATOTexture','NATOTextureName'):
        assert row('company-label/body')[key] == apache_label[key]
    assert row('TypeUnit/body')['NameInMenuToken'] == TOKEN.hex()
    assert row('TypeUnit/body')['TypeUnitValue'] == 27
    for name in ('CompanyUnit','TypeUnit','Selection'):
        assert row(name+'/selector')['Selection'] == []
    assert not row('company-list')['CanBeSupplied']
    assert row('he')['Arme'] == 3 and row('he')['PhysicalDamages'] == 5
    assert row('heat')['Arme'] == 44 and row('heat')['PhysicalDamages'] == 1
    assert not row('heat')['EfficaciteSelonPortee']
    for kind in ('heat','he'):
        assert row(kind+'/mount')['SalvoStockIndex'] == 0
        assert row(kind+'/mount')['TirEnMouvement']
        assert row(kind)['TempsDeVisee']==0
        assert row(kind)['NoiseDissimulationMalus'] == 0
        assert row(kind)['SupplyCost'] > 0
        assert abs(row(kind)['PorteeMaximale'] - 750.0*520/7) < 0.01
        assert row(kind)['PorteeMaximaleTBA'] == row(kind)['PorteeMaximale']
        assert row(kind)['PorteeMinimaleTBA'] == 0
        expected_radius = before.read(88704)['RadiusSplashPhysicalDamages'] if kind == 'he' else 520/7
        assert abs(row(kind)['RadiusSplashPhysicalDamages'] - expected_radius) < 0.01
        assert row(kind)['SuppressDamages'] == 121
    assert row('weapon-manager/body')['Salves'][0] == 1
    assert row('hit-rule')['HitProbabilityWhileMoving']==row('hit-rule')['HitProbability']==.5
    assert abs(row('collision-turret')['AngleRotationMax']-3.141592653589793)<.0001
    assert abs(row('collision-turret')['AngleRotationMinPitch']+1.5707963267948966)<.0001
    assert abs(row('collision-turret')['AngleRotationMaxPitch']-1.5707963267948966)<.0001
    assert after.cls(alias('collision-turret'))=='TTurretTwoAxisDescriptor'
    assert row('collision-turret')['AngleRotationBasePitch']==0
    assert abs(row('collision-turret')['VitesseRotation']-31.41592653589793)<.0001
    assert row('death-no-damage')['PhysicalDamages'] == 0
    assert row('death-no-damage')['SuppressDamages'] == 0
    assert row('death-no-damage')['FireTriggeringProbability'] == 0
    visuals=report.get('visual_model')
    if visuals:
        assert row('hellfire-depiction')['DepictionAlternatives'] == [{'ref':alias('quad-depiction')}]
        assert row('quad-depiction')['MeshDescriptor'] == {'ref':alias('quad-mesh')}
        assert row('quad-mesh')['FileName'] == visuals['model_resource']
        assert row('hellfire-depiction')['Operators'] == [{'ref':alias('quad-rotor-operator')}]
        assert row('quad-rotor-operator')['RotorPack'] == {'ref':alias('quad-rotor-pack')}
        assert row('quad-rotor-pack')['ListeRotor'] == [{'ref':alias(f'quad-rotor/{i}')} for i in range(1,5)]
        for i,direction in enumerate((-1,1,1,-1),1):
            rotor=row(f'quad-rotor/{i}')
            assert rotor['NbBlade']==3 and rotor['BladesBoneName']==f'FPV_Rotor_{i}'
            assert rotor['RotorBoneName']==f'FPV_Motor_{i}'
            assert rotor['RotationSpeed']==direction*visuals['rotation_speed']
            assert rotor['RotationAxis']==[0,0,1] and not rotor['BlurActionId']
        assert dict(unit['Modules'])['HeliApparence']=={'ref':30805}
    else:
        assert row('hellfire-depiction')['DepictionAlternatives'] == before.read(111735)['DepictionAlternatives']
    assert not row('hellfire-depiction')['Actions']
    for uid in (LIE_REN, alias('unit'), alias('company')):
        spans = {}; after.decode(uid, spans)
        assert struct.unpack_from('<I', after.o[uid], spans['Modules'][0])[0] == 17
    unit_guid, company_guid = row('unit')['DescriptorId'], row('company')['DescriptorId']
    assert unit_guid != company_guid
    o = Editor(candidate.get(MEMBER))
    assert alias('unit') in o.topo and alias('company') in o.topo
    assert all(candidate.get(n) == original.get(n) for n in original.entries if n != MEMBER)
    loc_before = Edat(Path(report['localisation_source_path']))
    loc_after = Edat(folder/'ZZ_Win.dat')
    for name in loc_before.entries:
        if name.endswith(r'\localisation\unites.dic'):
            old, new = dictionary(loc_before.get(name)), dictionary(loc_after.get(name))
            assert new[TOKEN] == 'FPV'.encode('utf-16le')
            assert all(new[k] == v for k,v in old.items() if k != bytes.fromhex('0000000000000080'))
        else:
            assert loc_after.get(name) == loc_before.get(name)
    print('FPV data readback passed: hunter isolation, native module wire types, helicopter orders, model, optics, fuel and ammo')


if __name__ == '__main__':
    main()
