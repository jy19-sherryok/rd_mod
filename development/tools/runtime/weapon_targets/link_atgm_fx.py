"""Private colour and skeleton binding for the GJ-11 game depiction."""
import math
import struct
from weapon_targets.aps import APSEditor
from weapon_targets.artillery_fx import BASE, expose
from weapon_targets.c625 import appearance
from weapon_targets.shot_fx import paths

KEY = 'weapon-targets/gj11-atgm/'
ANCHOR = 'Fx_Reacteur'
RGB = [0.125, 0.5, 1.0]
EVENTS = [('fx_propulsion_on',5661,5675), ('fx_propulsion_off',5902,5908)]


def align_socket(spk, verify=False):
    """The private prop used the aircraft exporter with two elevated sockets."""
    assert spk[:8]==b'MESHPCPC'
    table,size,count,base=struct.unpack_from('<4I',spk,176)
    assert size==8*count
    out=bytearray(spk)
    for suffix in (b'\\zz_xju9_zcm502_chi.', b'_mid\\zz_xju9_zcm502_chi_mid.', b'zcm502_chi_low.'):
        # Toolkit moves the shared Z prefix into the directory tree when
        # additional Z-prefixed assets are present in the same LOD bucket.
        if suffix==b'zcm502_chi_low.' and suffix+b'ase2ndfbin' not in spk:
            # ZCHUTE shares both prefix characters in the compact trie.
            suffix=b'cm502_chi_low.' if b'cm502_chi_low.ase2ndfbin' in spk else b'm502_chi_low.'
        entry=spk.index(suffix+b'ase2ndfbin')
        index,=struct.unpack_from('<H',spk,entry-2)
        assert index<count
        offset,length=struct.unpack_from('<II',spk,table+index*8)
        start=base+offset
        _,bones,matrices,parents,_,names=struct.unpack_from('<6I',spk,start)
        sizes=struct.unpack_from(f'<{bones}H',spk,start+36)
        assert names+sum(sizes)<=length and parents-matrices==bones*3*48
        labels=[spk[start+names+sum(sizes[:i]):start+names+sum(sizes[:i+1])] for i in range(bones)]
        assert labels.count(ANCHOR.lower().encode())==1 and b'fx_fumee_missile' not in labels
        # Inverse bind, local and world transforms each contain one matrix
        # for each of the coincident, unused twin outlets. Touch no skin data.
        for bank in range(3):
            found=0
            for i in range(bones):
                pos=start+matrices+(bank*bones+i)*48
                x,y,z=struct.unpack_from('<12f',spk,pos)[3::4]
                if not (math.isclose(abs(x),165,abs_tol=.01) and abs(y)<.01):
                    continue
                assert abs(z)<.01 or (not verify and math.isclose(abs(z),61,abs_tol=.01))
                struct.pack_into('<f',out,pos+44,0.)
                found+=1
            assert found==2
    return bytes(out)


def build(packed,effects,report):
    e,f=APSEditor(packed),APSEditor(effects)
    db=e.db
    card,=[c for c in report['china']['cards'] if c.get('mesh')=='GJ11AT']
    mount,=card['equipment']
    mid=db.read(mount['ammo'])['MissileDescriptor']['ref']
    art=appearance(db,dict(db.read(mid)['Modules'])['ApparenceModel'])
    actions=db.read(art)['Actions']
    assert [k for k,_ in actions]==[['fx_propulsion_on'],['fx_propulsion_off'],['fx_fire']]
    imports=[]
    def copy(editor,i,**changes):
        return editor.ref(editor.patch(editor.clone(i,KEY+str(i)),**changes))
    # Reuse the retail particle tree. Only copy branches feeding RGB, never
    # the shared launch sound, sensors, smoke, renderers or timing functions.
    blue=copy(f,1043,Value=RGB)
    cache={866:copy(f,866,InitFunction=blue),5880:copy(f,5880,Param1=blue,Param2=blue)}
    def tint(value):
        if isinstance(value,list):
            return [tint(v) for v in value]
        if not isinstance(value,dict) or 'ref' not in value:
            return value
        i=value['ref']
        if i not in cache:
            fields=f.db.read(i)
            changes={k:new for k,v in fields.items() if (new:=tint(v))!=v}
            cache[i]=copy(f,i,**changes) if changes else value
        return cache[i]
    for n,(event,source,branch) in enumerate(EVENTS):
        path=BASE+('RD_GJ11_'+event,)
        imp=len(paths(packed,'IMPR'))+n
        old=actions[n][1]['ref']
        launch=db.read(old)['ActionDescriptor']['ref']
        call=db.read(launch)['EffetToLaunch']['ref']
        assert db.read(launch)['SousMobile']=='FX_Fumee_Missile'
        selector=f.db.read(source)['Actions'][0]['ref']
        variants=f.db.read(selector)['Actions']
        # Both donor events use the same fixed parPower=5.
        assert db.read(dict(db.read(call)['NamedParams'])['parPower']['ref'])['Value']==5.
        assert variants[-1]=={'ref':branch} and len(variants)==5
        parts=f.db.read(branch)['Actions']
        variants[-1]=copy(f,branch,Actions=[
            tint(x) if f.db.read(x['ref']).get('_ShortDatabaseName') in ('Flamme','Light','Trail') else x
            for x in parts])
        root=copy(f,source,_ShortDatabaseName=path[-1],Actions=[copy(f,selector,Actions=variants)])['ref']
        if root not in f.topo:
            f.topo.append(root)
        imports.append((path,imp,root))
        link=copy(e,launch,SousMobile=ANCHOR,EffetToLaunch=copy(e,call,Action={'import':imp}))
        actions[n][1]=copy(e,old,ActionDescriptor=link)
    e.patch(art,Actions=actions)
    packed,after=e.finish()
    effects=f.finish()[0]
    for path,imp,root in imports:
        packed=expose(packed,'IMPR',imp,path)
        effects=expose(effects,'EXPR',root,path)
    report['atgm_fx']=dict(ammo=mount['ammo'],rgb=RGB,anchor=ANCHOR)
    return packed,after,effects


def verify(db,packed,fx,effects,report):
    data=report['atgm_fx']
    def art(aid):
        mid=db.read(aid)['MissileDescriptor']['ref']
        return db.read(appearance(db,dict(db.read(mid)['Modules'])['ApparenceModel']))
    own,donor=art(data['ammo']),art(89986)
    assert data['rgb']==RGB and data['anchor']==ANCHOR
    mid=db.read(data['ammo'])['MissileDescriptor']['ref']
    record,=[x for x in report['link_fx']['events'] if x['owner']==mid]
    assert db.read(record['template'])['Actions'][2:]==donor['Actions'][2:]
    assert record['changes']==[[['fx_fire'],donor['Actions'][2][1]['ref'],own['Actions'][2][1]['ref']]]
    # Parallel walk checks that only the colour inputs changed.
    def compare(old,new):
        if old==new:
            return 0
        if isinstance(old,list):
            return sum(compare(a,b) for a,b in zip(old,new,strict=True))
        if 'ref' in old:
            a,b=old['ref'],new['ref']
            assert fx.cls(a)==fx.cls(b)
            if a in (21,1043):
                assert fx.read(b)['Value']==RGB
                return 1
            return compare(fx.read(a),fx.read(b))
        assert old.keys()==new.keys()
        return sum(compare(v,new[k]) for k,v in old.items())
    for n,(event,source,branch) in enumerate(EVENTS):
        path=BASE+('RD_GJ11_'+event,)
        key,action=own['Actions'][n]
        assert key==[event]
        launch=db.read(db.read(action['ref'])['ActionDescriptor']['ref'])
        call=db.read(launch['EffetToLaunch']['ref'])
        assert launch['SousMobile']==ANCHOR and call['Action']=={'import':paths(packed,'IMPR')[path]}
        root=paths(effects,'EXPR')[path]
        assert root in APSEditor(effects).topo
        assert compare(dict(fx.read(source),_ShortDatabaseName=path[-1]),fx.read(root))==(5 if n==0 else 3)
