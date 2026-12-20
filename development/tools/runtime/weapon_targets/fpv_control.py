"""Private selection ring for the four squad-bound FPV cards."""
from weapon_targets.aps import APSEditor


def add_ring(packed,spec):
    editor=APSEditor(packed)
    db=editor.db
    def clone(i,**fields):
        return editor.ref(editor.patch(editor.clone(i,'fpv/control/'+str(i)),**fields))
    # Follow the retail selection property. Do not force this circle on for
    # every visible squad or replace the two existing infantry operators.
    drawer=clone(4,Color=[80,190,255,180],MinRadiusExpander=0.,MaxRadiusExpander=0.)
    ring=clone(81203,CircleDrawer=drawer,Property='haloSelect',DefaultRadius=spec['radius_m']*520./7)
    template=clone(59215,Operators=db.read(59215)['Operators']+[ring])
    carrier=clone(47435,DepictionTemplate=template)
    selector,_=editor.selector(20998,'fpv/control/halo',Depiction=carrier)
    for uid in spec['operators']:
        modules=dict(db.read(uid)['Modules'])
        assert modules['Halo']==editor.ref(20998)
        modules['Halo']=editor.ref(selector)
        editor.patch(uid,Modules=list(modules.items()))
    return editor.finish()


def verify_ring(old,db,spec,private_names):
    selectors=set()
    for uid in spec['operators']:
        modules=dict(old.read(uid)['Modules'])
        assert modules['Halo']=={'ref':20998}
        modules['Halo']=dict(db.read(uid)['Modules'])['Halo']
        selectors.add(modules['Halo']['ref'])
        expected=dict(old.read(uid),Modules=[list(pair) for pair in modules.items()])
        from weapon_targets.china import RETIRED, DISABLED
        if uid in RETIRED.values():
            expected.update(DISABLED)
        if uid in private_names:
            expected['NameInMenuToken']=private_names[uid]
        assert db.read(uid)==expected
    outer,=selectors
    for original,field in [(20998,'Default'),(34544,'Depiction'),(47435,'DepictionTemplate')]:
        row=db.read(outer)
        assert outer!=original and row==dict(old.read(original),**{field:row[field]})
        outer=row[field]['ref']
    view=db.read(outer)
    ring=view['Operators'][-1]
    assert view==dict(old.read(59215),Operators=old.read(59215)['Operators']+[ring])
    actual=db.read(ring['ref'])
    assert actual==dict(old.read(81203),CircleDrawer=actual['CircleDrawer'],Property='haloSelect',
                        DefaultRadius=spec['radius_m']*520./7)
    drawer=db.read(actual['CircleDrawer']['ref'])
    assert drawer['Color']==[80,190,255,180]
    assert drawer.get('MinRadiusExpander',0)==drawer.get('MaxRadiusExpander',0)==0
