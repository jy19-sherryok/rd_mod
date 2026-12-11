"""Global projectile ranges from retail AA ranges, preserving native DEF."""
from weapon_targets.classification import Kind, classify_in_db

CANNONS = {'74ae2fe5ecf21e00', '74ae2f656aea1b00', '74ae2fe56e620000',
           '5d38350000000000', 'b31e95bb89010000', 'f46ca274ae2f0000'}
ROTARY = 'ececc6b919010000'


def projectile_range(a, kind):
    previous=a.get('PorteeMaximaleProjectile',0.)
    if previous>0: return previous,'native-DEF'
    maximum=max(a.get('PorteeMaximaleTBA',0.),a.get('PorteeMaximaleHA',0.))
    # Native rotary TypeArme includes miniguns: cannon damage Arme=3 excludes
    # those MG records. This is a field decision, never a translated name test.
    cannon=a.get('ProjectileType',0)==0 and (a.get('TypeArme') in CANNONS or
            (a.get('TypeArme')==ROTARY and a.get('Arme',0)==3))
    full=kind in (Kind.RADAR_AA,Kind.IR_AA) or cannon
    return maximum*(1. if full else .5),'full-AA' if full else 'half-AA'


def recipe(e):
    d=e.db;rows=[]
    for i in range(len(d.o)):
        if d.cls(i)!='TAmmunition': continue
        a=d.read(i);maximum,rule=projectile_range(a,classify_in_db(d,a))
        previous=a.get('PorteeMaximaleProjectile',0.)
        if maximum!=previous:e.patch(i,PorteeMaximaleProjectile=maximum)
        if maximum>0:rows.append(dict(ammo=i,rule=rule,range=maximum,changed=maximum!=previous))
    return rows
