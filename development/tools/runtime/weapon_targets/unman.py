"""UNMAN is an owner trait. Never mutate a mount or ammunition shared by other owners."""
from awacs.build_data import body
from weapon_targets.aps import APSEditor


def apply(packed,db,cards):
    tagged = [c for c in cards if 'UNMAN' in c['tags']]
    if not tagged:
        return packed,db
    e = APSEditor(packed)
    d = e.db
    for card in tagged:
        uid = card['unit']
        key = 'unman/'+card['id']
        mods = dict(d.read(uid)['Modules'])
        source = body(d,mods['Damage'])
        common = d.read(source)['CommonDamageDescriptor']['ref']
        # All four tiers use the calm modifiers, including mounted weapon rate,
        # dispersion and hit rolls. Preserve armor and physical damage effects.
        calm = d.read(59016)
        assert d.cls(59016)=='TSuppressDamagesEffects' and set(calm.values())=={1.}
        assert d.read(73883)==dict(ChanceReussite_Min=1.,BonusUniteCommandement=1.)
        private = e.clone(common,key+'/common')
        e.patch(private,SuppressDamagesEffects=[e.ref(59016)]*4,
                PaliersSuppressDamages=[0.,2.,3.,4.],TestMoralRollRule=e.ref(73883),
                StunDamagesToGetStunned=1e20,StunDamagesRegen=1e20)
        link = mods['Damage']['ref']
        fields = dict(CommonDamageDescriptor=e.ref(private))
        if d.cls(link)=='TModuleSelector':
            link,_ = e.selector(link,key+'/damage',**fields)
        else:
            link = e.patch(e.clone(link,key+'/damage'),**fields)
        mods['Damage'] = e.ref(link)
        e.patch(uid,Modules=list(mods.items()))
    return e.finish()
