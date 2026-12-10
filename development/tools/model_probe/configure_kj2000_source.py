"""Remove donor bomb/missile carriage before Toolkit's aircraft repack.

Run after importing the KJ-2000 FBX. Gameplay radar is added in awacs/build_data.
The native independent Landing Gear / InShowRoom graph is retained.
"""
import re
from pathlib import Path
from toolkit_client import ROOT,WORKSPACE
from strip_pilots import strip_pilots

path=WORKSPACE/'mods/ztz99a_chi/source/units/XJU9_KJ2000_CHI.unit.wsd'
text=path.read_text(encoding='utf8')
def end_block(start):
    opened=text.index('(',start);depth=0;quoted=False
    for i in range(opened,len(text)):
        c=text[i]
        if c=="'":quoted=not quoted
        if not quoted:
            if c=='(':depth+=1
            elif c==')':
                depth-=1
                if depth==0:return i+1
    raise ValueError('Unclosed WSD block')
# Drop the two non-gun turrets, while retaining the first native turret joint.
start=text.find('                @object_234 TTurretBombardierDescriptor (')
if start>=0:
    stop=end_block(text.index('                @object_236 TTurretUnitDescriptor (',start))
    prefix=text[:start].rstrip();assert prefix.endswith(',')
    text=prefix[:-1]+text[stop:]
start=text.find('    MissileCarriage = ')
if start>=0:text=text[:start]+text[end_block(start):]
assert 'LandingGearOutPhysicalPropertyName' in text and "'InShowRoom'" in text
text,pilots=strip_pilots(text)
# Launch the native jet effect at each of the four engine nozzle anchors.
if "'FX_Reacteur_04'" not in text:
    event=text.index("( [ 'reactor' ], ")+len("( [ 'reactor' ], ")
    stop=end_block(event)
    original=text[event:stop]
    assert 'TSequencingActionHappening' in original and "'FX_Reacteur'" in original
    highest=max(int(x) for x in re.findall(r'@object_(\d+)',text))
    highest+=1;composite=highest;events=[original]
    for engine in range(2,5):
        mapping={}
        def allocate(match):
            global highest
            old=match.group(1)
            if old not in mapping:
                highest+=1;mapping[old]=str(highest)
            return '@object_'+mapping[old]
        copy=re.sub(r'@object_(\d+)',allocate,original)
        copy=copy.replace("'FX_Reacteur'",f"'FX_Reacteur_{engine:02}'")
        events.append(copy)
    replacement=f'@object_{composite} TCompositeHappening ( SubHappenings : t11 = [ '+',\n'.join(events)+' ] )'
    text=text[:event]+replacement+text[stop:]
text=re.sub(r'(NbUniteInCompagnie(?:ToSpawn|Max) : t02 = )\d+',r'\g<1>1',text)
path.write_text(text,encoding='utf8')
snapshot=ROOT/'development/mod/model_sources/ztz99a_chi/source/units/XJU9_KJ2000_CHI.unit.wsd'
snapshot.write_text(text,encoding='utf8')
print(f'Saved KJ-2000 with native gear and four engine FX; removed carriage and {pilots} pilots')
