"""Apply the opening readiness rules to campaign instances, never to reusable templates."""


def opening_strength(p):
    for g in p["groups"]:
        if g.get("wave")=="mobilizeTW":
            g.update(cohesion=1,maxCohesion=1)
            continue
        if g["arrival"] != "start":
            continue
        if g["nation"]=="TW" and g["role"]=="守备" and g["name"].endswith("旅"):
            # The existing 11 infantry brigades have a cap of four. Never stack deductions.
            g["maxCohesion"] = 2
        g["cohesion"] = g["maxCohesion"]


if __name__=="__main__":
    import json
    from campaign_editor import SAVE, atomic, revision, save
    import business as ub
    from strait_timeline import timeline
    rev=revision(SAVE)
    raw=SAVE.read_bytes()
    p=json.loads(raw)
    assert p["fixedNodes"]==2
    timeline(p)
    opening_strength(p)
    atomic(ub.WORK/("before-readiness-"+rev+".json"),raw)
    print(save(SAVE,p,rev))
