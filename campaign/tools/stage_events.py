"""Native Day 0 and phase two event graph, compiled for both shipped script tables."""
import struct
import zlib
from collections import defaultdict

import business as ub
import korea_events as ke
import korea_guide as kg
from day0_build import entry, symbol
from strait_stage import TEXT, ALERT, MAINLAND, OBJECTIVES
from day0_events import LINE, BUTTON

DC="leveldesignsolo_specific.dynamic_campaign."
DESC="leveldesign.descriptor."
COND="leveldesignsolo.condition."
SPAWN="leveldesign.descriptorDynamicCampaign.DescriptorDynamicCampaignSpawn"


class Ref(str):
    pass


PACT=Ref("_enum_for_game_play.Allegiance.Pacte")
NATO=Ref("_enum_for_game_play.Allegiance.Otan")
NULL=Ref("None")
# Penghu is part of the handover. Only this event explicitly sets it via
# script. Ordinary movement and capture do not call the script binding.
UNITY_SIGNAL="澎湖"
UNITY_NATIVE="Yeosu"
OWNED=Ref("_enum_for_game_play.StrategicMapOwnershipState.Owned")
VISIBLE=[Ref("_enum_for_game_play.TBattleGroupVisibilityLevel."+v) for v in ("Spotted","FullyRevealed")]


def text_id(key):
    return LINE if key=="open" else int(kg.token("UBM"+str(list(TEXT).index(key))),16)


def dictionary():
    rows={text_id(k).to_bytes(8,"little"):v for k,v in dict(open=ALERT,**TEXT).items()}
    rows[BUTTON.to_bytes(8,"little")]=("Acknowledge","收到")
    return rows


def sector_guids(scene,p):
    from scenario_io import Scenario
    db=Scenario(scene).ndf
    items=db.read(0)[0]["GameDesignItemList"]
    result={}
    for z,r in zip(p["zones"],items):
        fields=db.read(db.read(r["ref"])[0]["AddOn"]["ref"])[0]
        assert "SectorName" in fields
        result[z["name"]]=struct.unpack(">4i",bytes.fromhex(fields["GUID"]))
    assert len(set(result.values()))==len(p["zones"])
    return result


def op(code,n):
    return struct.pack("<BH",code,n)


def literal(x):
    if isinstance(x,str):
        s=x.encode("ascii")
        return b"s"+ub.integer(len(s))+s
    if isinstance(x,float):
        return struct.pack("<cd",b"g",x)
    if -(2**31)<=x<2**31:
        return struct.pack("<ci",b"i",x)
    digits=[]
    assert x>0
    while x:
        digits.append(x&32767)
        x>>=15
    return b"l"+ub.integer(len(digits))+struct.pack("<"+"H"*len(digits),*digits)


class Graph:
    def __init__(self,guids,briefings=None):
        self.briefings=briefings
        self.rows={}
        self.init=[Ref("IR_226"),Ref("IR_225")]
        self.tags={n:self.node("leveldesignsolo.ld_tags.CampDynSector",out="GR_"+str(i),
                   **dict(zip(("GUID1","GUID2","GUID3","GUID4"),v))) for i,(n,v) in enumerate(guids.items())}
        self.cache={}
        self.blue_offers=set()
        self.rules={}

    def node(self,cls,out=None,**fields):
        key=Ref(out or "IR_"+str(1000+len(self.rows)))
        assert key not in self.rows
        self.rows[key]=(Ref(cls),fields)
        if cls.startswith((DC+"Condition",COND)) or cls in (SPAWN,"leveldesign.variable.VariableInteger"):
            self.init.append(key)
        return key

    def test(self,kind,**fields):
        ident=(kind,repr(fields))
        if ident not in self.cache:
            self.cache[ident]=self.node((COND if kind in ("And","Or","None") else DC)+"Condition"+kind,**fields)
        return self.cache[ident]

    def control(self,z,side=PACT):
        return self.test("DynamicCampaignIsSectorControlledByAllegiance",Allegiance=side,
                         SectorId=0,Sectors=[self.tags[z]])

    def take(self,z):
        return self.node(DC+"DynamicCampaignChangeSectorControl",SectorId=0,Sectors=[self.tags[z]],
                         Ownership=OWNED,Allegiance=PACT)

    def inside(self,name,places):
        return self.test("IsPawnInSector",Pawn=name,Sectors=[self.tags[z] for z in places])

    def either(self,conditions):
        assert conditions
        return self.test("Or",SousConditions=conditions)

    def both(self,*conditions):
        return self.test("And",SousConditions=list(conditions))

    def no(self,*conditions):
        return self.test("None",SousConditions=list(conditions))

    def seq(self,*actions,out=None,kind="Sequential"):
        assert actions
        return self.node(DESC+"Descriptor"+kind,SubActions=list(actions),NbExecutions=1,out=out)

    def par(self,*actions):
        return self.seq(*actions,kind="Simultaneous")

    def wait(self,cond):
        return self.node(DESC+"DescriptorWaitCondition",Condition=cond)

    def after(self,n):
        return self.node(DC+"DescriptorWaitNbTurn",NbTurn=n)

    def pause(self,t):
        return self.node(DESC+"DescriptorWaitDuree",Duree=t)

    def branch(self,cond,yes,other=NULL):
        return self.node(DESC+"DescriptorIfThenElse",Condition=cond,EffetIfTrue=yes,EffetIfFalse=other)

    def flag(self):
        var=self.node("leveldesign.variable.VariableInteger",Value=0)
        query=self.node("leveldesign.condition.ConditionVariableInteger",Variable=var,
                        Operator=self.node("leveldesign.operator.OperatorIntegerCompare",OperatorType=0,Value=1,Variable=NULL))
        self.init.append(query)
        return query,self.node(DESC+"DescriptorModifieVariableInteger",Variable1=var,Variable2=NULL,
                               ModificationType=0,Value=1)

    def say(self,k,*,line=None,then=NULL):
        if self.briefings:
            return self.briefings.post(self,k,then)
        return self.post(text_id(k),then,opening=k=="open",line=line)

    def post(self,token,then,*,opening=False,line=None,button=BUTTON,speaker="",picture=""):
        line=line or self.node(DC+"DynamicCampaignDialogLine",Line=token,out="IR_2" if opening else None)
        return self.node(DC+"DynamicCampaignPostDialog",out="IR_227" if opening else None,
            DialogLines=[line],Allegiance=PACT,Action0=then,Action1=NULL,Button1Text=button,
            Button1Hint=1123058188016010542,Button2Hint=323247914315893017,Button2Text=1129702914232274289,
            GrandPortrait=speaker,GrandPortraitGauche=picture,PetitPortrait="")

    def label(self,z,title=""):
        return self.node(DC+"DynamicCampaignChangeSectorObjectiveLabel",Sector=self.tags[z],
                         NewPrimaryObjective=title,NewSecondaryObjective="")

    def offer(self,key,on=True,rule=None):
        node=self.node(DC+"DynamicCampaign"+("Unlock" if on else "Lock")+"PurchasableBattleGroup",
                         Allegiance=NATO if key in self.blue_offers else PACT,BattleGroupName=key)
        if rule:self.rules[node]=rule
        return node

    def pack(self,member):
        source=ub.launch_script(member,victory_events=True)
        raw=zlib.decompress(source[28:])
        main,values,names=ke.unpack(raw)[4:7]
        assert len(main)==646 and main[489:492]==op(101,names.index(b"leveldesign"))
        def table(items):
            return b"("+ub.integer(len(items))+b"".join(b"s"+ub.integer(len(x))+x for x in items)
        old=table(names)
        at=raw.index(old)
        idx={name.decode():i for i,name in enumerate(names)}
        assert len(idx)==len(names)
        def name(x):
            return idx.setdefault(x,len(idx))
        constants={}
        def encode(x):
            if isinstance(x,Ref):
                path=x.split(".")
                return op(101,name(path[0]))+b"".join(op(105,name(part)) for part in path[1:])
            if isinstance(x,list):
                return b"".join(encode(v) for v in x)+op(103,len(x))
            return op(100,len(values)+constants.setdefault(literal(x),len(constants)))
        code=bytearray(main[:156])
        code+=op(100,0)+op(100,1)+op(107,name("leveldesign.descriptorDynamicCampaign"))+op(90,name("leveldesign"))
        code+=main[156:489]
        for key,(cls,kw) in self.rows.items():
            code+=encode(cls)
            for k,v in kw.items():
                code+=encode(k)+encode(v)
            code+=op(131,256*len(kw))+op(90,name(key))
        code+=main[-13:]
        const_start=22+len(main)
        assert raw[const_start:const_start+5]==b"("+ub.integer(len(values))
        new=(raw[:9]+ub.integer(max(256,len(self.init)+80))+raw[13:18]+ub.integer(len(code))+code
             +b"("+ub.integer(len(values)+len(constants))+raw[const_start+5:at]+b"".join(constants)
             +table([k.encode() for k in idx])+raw[at+len(old):])
        result=source[:8]+struct.pack(">I",len(new))+source[12:28]+zlib.compress(new,9)
        check=ke.descriptors(result)
        assert check["IR_1"]["EndGameEnabled_VictoryEvent"]=="True"
        for key,(cls,fields) in self.rows.items():
            actual=check[key]
            assert actual["type"]==cls.split(".")[-1]
            assert all(actual[k]==v for k,v in fields.items()),key
        visited=set()
        def walk(v):
            if isinstance(v,list):
                for a in v:walk(a)
            elif isinstance(v,str) and v.startswith(("GR_","IR_","ER_")) and v not in visited:
                visited.add(v)
                for k,val in check[v].items():
                    if k not in ("PostInit","TagList"):walk(val)
        walk("ER_537")
        assert set(check)-visited<=set(self.tags.values()),set(check)-visited-set(self.tags.values())
        return result

    def launch(self,begin,parallel):
        self.seq(Ref("IR_223"),*begin,self.par(Ref("IR_445"),*parallel),out="IR_536")
        self.node("leveldesign.launcheffetmap.DescriptorLaunchEffetMap",out="ER_537",
            ActionKlassOverride="DynamicCampaign",AllianceTokenName1="",AllianceTokenName2="",
            AllianceTokenName3="",AllianceTokenName4="",CampList=self.init[:2],EffetMap=Ref("IR_536"),
            GameRules=Ref("IR_1"),ManualLoadingDone=Ref("True"),MapChapterPos=NULL,RelationsList=[],
            PostInit=self.init,TagList=list(self.tags.values()),OldTagList=[])


def endgame(graph, groups, mainland, escaped):
    """Take one verdict, after both sides have acted."""
    from strait_endings import COAST, FLEET, OUTER, RESULTS
    seq, wait, branch = graph.seq, graph.wait, graph.branch
    both, either, no, red = graph.both, graph.either, graph.no, graph.control
    def at_close(day, action):
        compare=graph.node("leveldesign.operator.OperatorIntegerCompare",OperatorType=0,Value=day,Variable=NULL)
        date=graph.test("DynamicCampaignCurrentTurn",Operator=compare)
        # The human plays Pacte first. The Otan end-turn is the final half of this date.
        end=graph.node(DC+"DescriptorWaitPlayerEndTurn",Allegiance=Ref(DC+"SpecialAllegiance.Otan"))
        return seq(wait(date),end,action)
    lost=either([graph.control(z,NATO) for z in COAST])
    taipei=red("台北")
    core=both(mainland,red("绿岛"),red("兰屿"))
    outer=both(*(red(z) for z in OUTER))
    carriers=[g for g in groups.values() if g.get("origin") in FLEET]
    expected=FLEET if "d0-US-CSG-N" in groups else FLEET-{"US-CSG-N"}
    assert {g["origin"] for g in carriers}==expected and len(carriers)==len(expected)
    afloat=either([graph.test("IsPawnOnMap",Pawn=entry(g)) for g in carriers])
    sweep=both(core,outer,no(afloat))
    missed,mark_missed=graph.flag()
    due,mark_due=graph.flag()
    defeat=either([lost,missed])
    # Choose the result before displaying the epilogue. Clicking acknowledge
    # runs the same native ending as the direct path, as in the retail campaign.
    line=None if graph.briefings else graph.node(DC+"DynamicCampaignDialogLine",Line=text_id("evacEnd"))
    endings={}
    for key in RESULTS:
        outcome=graph.node(DC+"DynamicCampaignSetVictoryOrDefeatForGivenAllegiance",
            Allegiance=PACT,VictoryType=Ref("_enum_for_game_play.TModernWarfareVictoryType."+key))
        extra=graph.say("evacEnd",line=line,then=outcome)
        if graph.briefings:
            report=graph.briefings.verdict(key)
            extra=graph.say(report,then=extra)
            outcome=graph.say(report,then=outcome)
        endings[key]=branch(escaped,extra,outcome)
    tree=branch(defeat,endings["TotalDefeat"],
          branch(no(taipei),endings["MajorDefeat"],
          branch(no(core),endings["Draw"],
          branch(no(outer),endings["MinorVictory"],
          branch(afloat,endings["MajorVictory"],endings["TotalVictory"])))))
    return [at_close(14,branch(no(taipei),mark_missed)),at_close(21,mark_due),
            seq(wait(either([defeat,sweep,due])),tree,out="IR_UBVerdict")]


def compose(p,guids,briefings=None):
    graph=Graph(guids,briefings)
    seq,par,wait,branch=graph.seq,graph.par,graph.wait,graph.branch
    either,both,no,control,inside=graph.either,graph.both,graph.no,graph.control,graph.inside
    say,offer,after=graph.say,graph.offer,graph.after
    zones={z["id"]:z["name"] for z in p["zones"]}
    groups={g["id"]:g for g in p["groups"]}
    waves=defaultdict(list)
    available=defaultdict(list)
    for g in groups.values():
        waves[g.get("wave")].append(g)
    for o in p["shop"]:
        g=groups[o["group"]]
        trigger="open" if o["state"]=="open" else g.get("carrier") or g["wave"]
        available[trigger].append(entry(g))
        if g['side']=='blue':graph.blue_offers.add(entry(g))
    def open_all(key):
        return par(*(offer(name) for name in available[key]))
    def day(n):
        compare=graph.node("leveldesign.operator.OperatorIntegerCompare",OperatorType=0,Value=n,Variable=NULL)
        return graph.test("DynamicCampaignCurrentTurn",Operator=compare)
    def spawn(g,where=None):
        return graph.node(SPAWN,Allegiance=PACT if g["side"]=="red" else NATO,
                          PawnName=entry(g),SectorName=graph.tags[where or zones[g["zone"]]])
    def wave(key):
        return par(*(spawn(g) for g in waves[key]))
    def present(key):
        return graph.test("IsPawnOnMap",Pawn=key)
    def dead(key):
        return graph.test("IsPawnDestroyed",Pawn=key)
    def visit(gs,places,ships=False):
        names=[]
        for g in gs:
            names.append(symbol(g))
            if ships and g["transport"]["mode"]=="sea":names.append(symbol(g)+"_Ship")
            if ships and g.get("day0Airlift"):names.append(symbol(g)+"_Air")
            if ships and g.get("rapidAir"):names.append(symbol(g)+"_Rapid")
        return either([inside(n,places) for n in names])
    from strait_endings import TARGETS
    start=[open_all("open"),graph.label("金门","UB_KP"),graph.label("澎湖","UB_KP"),
           graph.label("台北","UB_TPE"),say("open")]
    # E068 uses the opening ownership, excluding neutral land and every sea zone.
    first_land=either([control(z["name"]) for z in p["zones"]
                       if z["side"]=="blue" and z["terrain"]=="land"])
    taipei=control("台北")
    all_red=both(*(control(n) for n in MAINLAND))
    capital_taken,remember_capital=graph.flag()
    triggers=[seq(wait(taipei),remember_capital,graph.label("台北"),
                  *(graph.label(z,"UB_D21") for z in TARGETS),say("expand"))]
    for island in ("金门","澎湖"):
        triggers.append(seq(wait(control(island)),graph.label(island)))
    for key in available:
        if key in groups:
            triggers.append(seq(wait(present(entry(groups[key]))),open_all(key)))
    closed,close=graph.flag()
    extended=p.get("fixedNodes")==2
    triggers.append(seq(wait(control("日本方向")),close,*([open_all("northernAir")] if extended else [])))
    red=[g for g in groups.values() if g["side"]=="red"]
    ground=("ground","amphibious","swim","airborne","helicopter")
    us=[g for g in groups.values() if g["nation"]=="US" and g["category"] in ground]
    tw=[g for g in groups.values() if g["nation"]=="TW"]
    exposed=[g for g in us if g["arrival"]=="start" and zones[g["zone"]] in MAINLAND
             and g["defaultVisibilityLevel"]!=2]
    # Only new information. The two already-revealed US units do not count.
    sightings=[graph.test("BGVisibilityStatus",Pawn=symbol(g),LookingAllegiance=PACT,VisibilityLevel=v)
               for g in exposed for v in VISIBLE]
    spotted,record=graph.flag()
    triggers.append(seq(wait(either(sightings)),record,out="IR_UBSightings"))
    # Start each date wait on Day 0. A sighting or capture may happen before
    # the date and disappear again, or happen after the exact day has passed.
    triggers.append(seq(wait(day(1)),wait(spotted),open_all("south"),say("south"),out="IR_UBSouth"))
    first_taken,remember_land=graph.flag()
    triggers.append(seq(wait(first_land),remember_land,out="IR_UBFirstLand"))
    sunk,record=graph.flag()
    unity,mark_unity=graph.flag()
    finished,mark_finished=graph.flag()
    triggers.append(seq(wait(either([dead(entry(g)) for g in tw if g["category"]=="fleet"])),
                        branch(no(unity),record)))
    red_on_land=visit([g for g in red if g["category"] in ground],MAINLAND)
    hold=either([control(z) for z in MAINLAND])
    captured,record=graph.flag()
    triggers.append(seq(wait(hold),record))
    near=[zones[r["b"] if zones[r["a"]]=="台北" else r["a"]] for r in p["links"]
          if r["ground"] and "台北" in (zones[r["a"]],zones[r["b"]])]
    assert set(near)=={"淡水河口","基隆","新北东","新北西"}
    # The event can occur in the same simulation step as the landing.
    landed,record=graph.flag()
    triggers.append(seq(wait(either([red_on_land,hold])),record))
    phase=[
        seq(wait(sunk),seq(wave("airborne"),open_all("airborneCab")) if extended else wave("airborne")),
        seq(wait(landed),say("landing"),after(1),
            branch(no(closed,control("日本方向")),wave("japan"))),
        seq(wait(captured),after(2),par(wave("assault"),wave("mountain"),
                                        *([wave("assaultConvoy")] if extended else []))),
    ]
    # The two rescue plans are mutually exclusive. Test the eastern veto first.
    escaped,mark_escape=graph.flag()
    arrived=either([inside(entry(waves["escape"][0]),["冲绳"]),inside(entry(waves["detour"][0]),["关岛"])])
    triggers.extend(endgame(graph,groups,all_red,either([escaped,arrived])))
    north=both(visit(red,["TAIWAN NORTH"],True),visit(red,["TAIWAN NORTH 2"],True))
    def departure(route):
        if not briefings:
            return say(route)
        # Only the optional sentence depends on the US presence. Never gate the rescue.
        others=[g for g in groups.values() if g["nation"]=="US" and g.get("wave") not in ("escape","detour")]
        return branch(no(visit(others,["台北"],True)),say("flightHint"),say("flight"))
    # The capital winning a tie cancels evacuation even before mobilization.
    eligible=either([control(z) for z in near])
    departure_choice=branch(control("TAIWAN EAST"),departure("stay"),
        branch(north,seq(wave("detour"),departure("detour")),seq(wave("escape"),departure("flight"))))
    triggers.append(seq(wait(either([taipei,capital_taken,eligible])),
                        branch(no(taipei,capital_taken),departure_choice),out="IR_UBEvacDecision"))
    phase.append(seq(wait(arrived),mark_escape,wait(escaped),say("escaped")))
    # The capital's own defenders stand down before the later island-wide event.
    marines=visit([g for g in us if g["origin"].startswith(("US-MD1-","US-MD3-"))],["台北"])
    surround=both(*(control(n) for n in near),no(marines,taipei))
    local=[name for g in tw for name in ([symbol(g),symbol(g)+"_Ship"]
           if g["transport"]["mode"]=="sea" else [symbol(g)])]
    disband=[branch(inside(name,["台北"]),
                    graph.node(DC+"DynamicCampaignDeleteBattleGroup",TagBattleGroup=name)) for name in local]
    empty=no(*(inside(name,["台北"]) for name in local))
    us_present=visit(us,MAINLAND)
    reserves=[symbol(g) for g in waves["mobilizeTW"]]
    demobilize=par(*(branch(present(n),graph.node(DC+"DynamicCampaignDeleteBattleGroup",
                                                   TagBattleGroup=n)) for n in reserves))
    # Queue native team changes, allow the simulation to process them, then
    # verify original IDs and release airfield protection. No respawns.
    change=seq(mark_unity,wait(unity),demobilize,wait(no(*(present(n) for n in reserves))),
               graph.take(UNITY_SIGNAL),graph.pause(1.),graph.take(UNITY_SIGNAL),
               par(*(graph.take(z) for z in MAINLAND+["金门","兰屿","绿岛"])),
               say("unity"),mark_finished,out="IR_UBUnity")
    # Require a completed peaceful transfer. The first of US arrival and
    # island completion closes the window. A tie gives priority to completion.
    follow=seq(wait(either([us_present,all_red])),
               branch(both(us_present,no(all_red)),change))
    peace=say("peace")
    possible=branch(no(us_present,all_red),par(peace,follow),peace)
    # Race only the waits. A change of control during the peaceful action
    # must not fire the combat branch as well.
    phase.append(seq(wait(either([taipei,surround])),
                     branch(both(surround,no(taipei)),
                         seq(par(*disband),wait(empty),graph.take("台北"),wait(taipei),possible),
                         say("armed"))))
    # Original and rapid transport descriptors share one effective shop slot.
    # Remember purchases even if the unit subsequently changed forms or died.
    switch=[]
    for g in red:
        if not g.get("rapidAir"): continue
        bought,remember=graph.flag()
        seen=either([present(entry(g)),present(symbol(g)),present(symbol(g)+"_Ship"),dead(entry(g))])
        triggers.append(seq(wait(seen),remember))
        switch.append(seq(offer(entry(g),False),branch(no(bought,seen),offer(symbol(g)+"_Rapid"))))
    mobilizing,mark_mobilizing=graph.flag()
    mass=[]
    for g in waves["mass"]:
        if mass:mass.append(graph.pause(.5))
        earlier=groups.get("d0-"+g["origin"])
        action=spawn(g)
        if earlier and earlier!=g:
            # Never duplicate a ship already purchased or destroyed.
            old=entry(earlier)
            alternate=groups.get(earlier["id"]+"-ALT")
            ids=[old]+([entry(alternate)] if alternate else [])
            action=seq(*(offer(k,False,"mass") for k in ids),
                       branch(no(*(test(k) for k in ids for test in (present,dead))),action))
        mass.append(action)
    phase.append(seq(wait(taipei),wave("marines"),par(*switch),say("md1"),
                     after(1),mark_mobilizing,open_all("north"),say("mobilize"),seq(*mass)))
    phase.append(seq(wait(both(all_red,either([no(unity),finished]))),say("final"),
                     seq(*(spawn(g) for g in waves["final"]))))
    if p.get("fixedNodes"):
        from strait_revision import DAYS, PAC, JP, GUAM
        def at(key,where=None):
            # The ship must exist before AutoAssignmentOnSpawn on its aircraft.
            ordered=sorted(waves[key],key=lambda g:bool(g.get("carrier")))
            return seq(*(spawn(g,where) for g in ordered))
        def divert(key,home):
            return branch(control(home),at(key,GUAM),at(key))
        for turn in (2,5):
            keys=[k for k,v in DAYS.items() if v==turn]
            triggers.append(seq(wait(day(turn)),par(*(open_all(k) for k in keys)),say("day"+str(turn))))
        # Keep the day6 localization slot stable for existing saves.
        triggers.append(seq(wait(day(DAYS["naval6"])),open_all("naval6")))
        escort_ready=[]
        if extended:
            deadline=day(DAYS["mechanized7"])
            if "d0-US-CSG-N" in groups:
                # Each one-shot sequence owns its deadline and completion flag.
                # Never infer a second spawn from a sunk or absent carrier.
                for route,gate in (("northEscort",landed),("america",captured)):
                    ready,mark_ready=graph.flag()
                    triggers.append(seq(wait(either([gate,deadline])),at(route),mark_ready,
                                        out="IR_UBEscort_"+route))
                    escort_ready.append(ready)
            guards=[wait(both(*escort_ready))] if escort_ready else []
            triggers.append(seq(wait(deadline),*guards,open_all("mechanized7")))
            phase.append(seq(wait(either([control(z) for z in near])),wave("taipeiSupport")))
        # Separate mutually exclusive routes. The opening cavalry and two
        # Hualien counters never respawn, even if already destroyed.
        south=[wait(escort_ready[-1])] if escort_ready else []
        phase.append(seq(wait(captured),*south,branch(control("花莲"),wave("strykerAlt"),wave("stryker"))))
        if not escort_ready:
            phase.append(seq(wait(either([control(z) for z in near])),divert("america",PAC)))
        phase.append(seq(wait(taipei),after(1),divert("wasp",JP)))
        def armor(where):
            return branch(no(control("基隆")),at("armorK",where),
                          branch(no(control("花莲")),at("armorH",where),at("armorO",where)))
        triggers.append(seq(wait(day(10)),branch(control(PAC),armor(GUAM),armor(PAC)),say("armor")))
        phase.append(seq(wait(both(all_red,present(entry(groups["d0-US-CVN79"])))),open_all("fleet")))

        # Two UB-specific movement predicates replace the pawn x sector matrix.
        # Destruction still uses the game's native, independently saved flags.
        from air_contact import aircraft, MARKERS
        def contact(prefix):
            planes=aircraft(red,prefix)
            return either([dead(n) for n in planes]+[inside(planes[0],MARKERS)])
        bomber,stealth=contact("H-6"),contact("J-20")
        loss=either([dead(entry(g)) for g in groups.values() if g["nation"]=="US" and g.get("strategicHull")])
        # Stock is shared by switching offers only while neither form has
        # appeared. A recovered home airfield restores the original menu.
        by_group={o["group"]:o for o in p["shop"]}
        for backup in waves["fallback"]:
            base=groups[backup["fallbackFor"]]
            home=either([control(zones[i]) for i in by_group[base["id"]]["zones"]])
            a,b=entry(base),entry(backup)
            stop=[present(a),dead(a),present(b),dead(b)]
            if base["category"]=="fleet":stop.append(mobilizing)
            loop=seq(wait(no(home)),branch(no(*stop),seq(offer(a,False,"fallback"),offer(b,rule="fallback"))),
                     wait(home),branch(no(*stop),seq(offer(b,False,"recover"),offer(a,rule="recover"))))
            graph.rows[loop][1]["NbExecutions"]=-1
            triggers.append(seq(wait(loss),loop) if base.get("wave")=="trials" else loop)
        triggers.append(seq(wait(bomber),open_all("bomber"),say("bomber")))
        # One shared first-event latch for FW1 and FW15, with loss winning a tie.
        def flight(k,sector):
            g=groups["d0-US-"+k]
            return branch(no(present(entry(g)),dead(entry(g))),spawn(g,sector))
        def scramble(k):
            return branch(control("冲绳"),flight(k,"夏威夷"),flight(k,"冲绳"))
        triggers.append(seq(wait(either([loss,stealth])),
            branch(loss,par(scramble("FW1"),scramble("FW15")),
                   par(flight("FW1","夏威夷"),flight("FW15","夏威夷")))))
        fourth=entry(groups["d0-US-EFS4"])
        triggers.append(seq(wait(stealth),open_all("stealth"),offer(fourth,False),
                            flight("EFS4","夏威夷"),say("stealth")))
        triggers.append(seq(wait(loss),open_all("trials"),scramble("FW3"),say("loss")))
    triggers.extend(phase)
    # E068. Native IsSectorControlledByAllegiance tests full ownership of
    # the sector and its subdivisions, independent of pawn presence. Test
    # once per home, never wait for a skipped sector to change hands again.
    homes=defaultdict(list)
    for g in waves["mobilizeTW"]:
        homes[zones[g["zone"]]].append(g)
    muster=par(*(branch(no(control(z)),par(*(spawn(g) for g in local)))
                 for z,local in homes.items()))
    # Let a handover starting on the same tick set its latch first. Give
    # spawned pawns a tick to register before checking for a real muster.
    announce=branch(both(no(unity),either([present(n) for n in reserves])),say("phase"))
    triggers.append(seq(wait(day(2)),wait(first_taken),graph.pause(.5),
                        branch(no(unity),seq(muster,graph.pause(.5),announce)),
                        out="IR_UBMobilization"))
    graph.launch(start,triggers)
    return graph
