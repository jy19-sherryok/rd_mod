"""Independent UB amphibious and dual transport pawns. No writes to the Korean pawn definitions."""
import struct
import uuid

import taipei as tp
from business import integer

KEY = "UB_SwimAssault"
HEX = "GameData:/Assets/3D/Units/ZZ_XJU9_HEXBASE_CHI/ZZ_XJU9_HEXBASE_CHI.Ase2NdfBin"
CONTROLLERS = (
    "Flags", "StrategicTeam", "DynamicCampaignPawnModule", "DynamicCampaignUnitPosition",
    "Position", "ApparenceModel", "BattleSpottedGroupApparence", "BattleGroup",
    "BattleGroupUnitList", "BattleGroupBattle", "DynamicCampaignGridPlacementModule",
    "BattleGroupMouvementHandler", "BattleGroupMimeticMouvementHandler", "BattleGroupOrderable",
    "StateEngine", "BattleGroupVision", "Halo", "DynamicCampaignPawnCapture",
    "DynamicCampaignProducerModule", "DynamicCampaignRefitModule", "IAStratModule",
    "DynamicCampaignTransformableModule", "Selection", "TypeUnit",
    "DynamicCampaignAppointment", "TransformToCadavre",
)


def key_for(g):
    return KEY if g["id"] == "trialSwim" else KEY + "_" + uuid.uuid5(uuid.NAMESPACE_URL, g["id"]).hex


def identity(key, mode, form):
    # One family per deployment. The adapter changes only byte 5 to find its own aircraft.
    prefix = b"UBM1" + (b"D" if mode == "dual" else b"S") + {"":b"B", "air":b"A", "sea":b"N"}[form]
    return prefix + uuid.uuid5(uuid.NAMESPACE_URL, "rdmod/" + key).bytes_le[6:]


def compile_swimmer(b, g, token, deck, model, country="CHI"):
    key = key_for(g)
    g = dict(g)
    for k, value in dict(maxAP=3, maxHealth=3, maxMorale=8, maxCohesion=4, visionRange=1,
                         defaultVisibilityLevel=1, minUnitPoints=1, canSurviveWithoutUC=True).items():
        if g.get(k) is None:
            g[k] = value
    for k in ("health", "ap", "morale", "cohesion"):
        if g.get(k) is None:
            g[k] = g["max" + ("AP" if k == "ap" else k.title())]

    def ref(i):
        return b.ref(i, b.classes[struct.unpack_from("<I", b.objects[i])[0]])

    def module(cls, controller, **values):
        return b.add(cls, dict(ControllerName=b.string(controller), **values))

    # Orders and movement are local. Selection, grid placement, strategic
    # team, combat animations and mimetic controllers use the campaign ABI.
    mode = g['transport']['mode']
    forms = {'none': (), 'sea': ('sea',), 'air': ('air',), 'dual': ('sea','air')}[mode]
    facility = {'none': 0, 'sea': 1, 'air': 2, 'dual': 1}[mode]
    handles = []
    for _ in range(1 + len(forms)):
        idx = len(b.objects)
        handles.append(idx)
        b.objects.append(b'')
        b.topos.append(idx)
    for loaded, idx in enumerate(handles):
        form = forms[loaded-1] if loaded else ''
        aircraft = form == 'air'
        types = ([3] if aircraft else [2]) if loaded else {"swim":[1, 2], "helicopter":[3]}.get(g["category"], [1])
        args = dict(MovementSpeed=(5, 60. if aircraft else 30.), MovePointsPerTurn=(3, 100),
                    MovementType=(17, [(3, i) for i in types]))
        if not aircraft:
            args['MovementBlocker'] = (3, 2 if loaded else 1)
        modules = dict(Flags=2, StrategicTeam=3, DynamicCampaignUnitPosition=5, Position=6,
                       ApparenceModel=(4250 if aircraft else 1884) if loaded else model,
                       BattleSpottedGroupApparence=2024, DynamicCampaignGridPlacementModule=2026,
                       BattleGroupMimeticMouvementHandler=132, StateEngine=2027, Halo=2028,
                       DynamicCampaignProducerModule=1892, DynamicCampaignRefitModule=58,
                       IAStratModule=17, Selection=59, DynamicCampaignAppointment=20, TransformToCadavre=2031)
        modules['TypeUnit'] = tp.copy(b, 2030, MotherCountry=tp.string(b, tp.type_country(country)))
        insignia = {}
        if country == "TW":
            flag = tp.copy(b, 25, FileName=tp.string(b, tp.FLAGS["Normal"], 28))
            insignia["TextureEscutcheon"] = tp.ref(b, flag)
        modules['BattleGroup'] = tp.copy(b, 2025, MotherCountry=tp.string(b, tp.display_country(country)), **insignia,
            **{k: integer(29) + token for k in ('BattleGroupName', 'BattleGroupShortName', 'TitleHint')})
        modules['BattleGroupUnitList'] = module('TBattleGroupUnitListWargameModuleDescriptor',
                                               'BattleGroupUnitListController', Deck=(9, deck) if isinstance(deck, dict) else ref(deck))
        modules['DynamicCampaignPawnModule'] = module('TDynamicCampaignPawnModuleDescriptor',
            'DynamicCampaignPawnController', InitialHealthPoints=(3,g['health']), MaxHealthPoints=(3,g['maxHealth']),
            InitialActionPoints=(3,g['ap']), MaxActionPoints=(3,g['maxAP']))
        modules['BattleGroupMouvementHandler'] = module('TMouvementHandlerDynamicCampaignUnitDescriptor',
                                                      'BattleGroupMouvementHandlerController', **args)
        modules['BattleGroupVision'] = module('TBattleGroupVisionModuleDescriptor', 'BattleGroupVisionController',
            VisionRange=(2,g['visionRange']), DefaultVisibilityLevel=(2,g['defaultVisibilityLevel']))
        modules['BattleGroupBattle'] = module('TBattleGroupBattleModuleDescriptor','BattleGroupBattleController',
            BaseCohesion=(3,g['cohesion']),CohesionMax=(3,g['maxCohesion']),MoralInitial=(2,g['morale']),
            MoralMinFromWhichNoRetreat=(2,1),MinimalUnitPointsForDestruction=(3,g['minUnitPoints']),
            EngageBattle=(0,True),AvoidBattleAvailable=(0,True),RetreatBattleAvailable=(0,True),
            CanSurviveWithoutUC=(0,g['canSurviveWithoutUC']),FightingType=(2,2),
            MoralMax=(2,g['maxMorale']),CanConflict=(0,True))
        modules['BattleGroupOrderable'] = module('TBattleGroupOrderableModuleDescriptor','BattleGroupOrderableController',
            CanTakeCityOwnership=(0,not loaded),CanTakeLinkOwnership=(0,not loaded),IsTakeCityAuto=(0,not loaded),
            CanMove=(0,True),APCostMove=(3,g['moveCost'] if g['moveCost'] is not None else 2),
            CanRestOrSupply=(0,True),APCostRestOrSupply=(3,g['restCost'] if g['restCost'] is not None else 2),
            CanRefit=(0,True),APCostRefit=(3,2),RegenHealthGain=(2,3),APCostRegen=(3,1),
            CanTransformOrders=(0,bool(facility)),CanCapture=(0,not loaded),IsCaptureAuto=(0,not loaded),
            APCostBattleAttack=(3,1),APCostStratBattleAttack=(3,1),APCostStratBattleDefend=(3,1))
        modules['DynamicCampaignPawnCapture'] = module('TDynamicCampaignPawnCaptureModuleDescriptor_MW',
            'DynamicCampaignPawnCaptureController',CanCapturePawn=(0,not loaded),CanForbidToCapturePawn=(0,not loaded))
        if facility:
            args = dict(TransformationType=(3,2 if aircraft else 1)) if loaded else dict(TransformerNeeded=(3,facility))
            if aircraft:
                args['TakeAlamoAfterTransformation'] = (0,True)
            modules['DynamicCampaignTransformableModule'] = module('TDynamicCampaignTransformableModuleDescriptor_MW',
                'DynamicCampaignTransformableController',TransformationResult=b.ref(handles[0 if loaded else 1],'TModularUnitDescriptor'),
                PreservePA=(0,True),**args)
        name = key + ('_' + form if loaded else '')
        # The game initializes controllers in list order. Grid placement, state
        # and producers need the pawn and its battle controllers to exist first.
        order = [k for k in CONTROLLERS if facility or k != "DynamicCampaignTransformableModule"]
        assert set(order) == modules.keys()
        b.add("TModularUnitDescriptor",dict(DescriptorId=(26,identity(key, mode, form)),
            Modules=(17,[(34,[b.string(k),ref(modules[k])]) for k in order]),
            WorldIndex=(3,5),_ShortDatabaseName=b.string(name),ClassNameForDebug=b.string('Pawn_'+name)))
        data=b.objects.pop()
        b.objects[idx]=data
    return dict(zip([key] + [key+'_'+f for f in forms], handles))
