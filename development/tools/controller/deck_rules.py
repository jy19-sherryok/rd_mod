"""Data-only rules for the nine-slot armored deck variant."""

ARMORED = '5c76718b57360e00'
NAVAL = 12


def armored_deck_patches(database, options):
    slots = options['slots_per_category']
    cost = options['card_cost']
    minimum = options['minimum_activation_points']
    if slots != 9 or cost != 1 or minimum < 9 * slots:
        raise ValueError('Expected nine categories, nine slots each and one point per card')
    managers = [i for i in range(len(database.o))
                if database.cls(i) == 'TShowRoomDeckRuleManager']
    if len(managers) != 1:
        raise ValueError('Expected one deck rule manager')
    manager = database.read(managers[0])
    modifiers = dict(manager['ModifiersForUnitType'])
    armor_id = modifiers[ARMORED]['ref']
    armor = database.read(armor_id)
    base_costs = dict(manager['DefaultCostMatrix'])
    base_slots = dict(manager['DefaultSlotMatrix'])
    if len(base_slots) != 9 or base_slots.keys() != base_costs.keys():
        raise ValueError('Unexpected deck category set')
    # Native BEABD0..BEABEA clamps land costs to >=1 and naval costs to >=0
    # after applying modifiers. Land discounts flatten every slot to one;
    # naval slots start at zero and therefore need a +1 modifier instead.
    discounts = []
    for category, costs in base_costs.items():
        if len(costs) != slots:
            raise ValueError('Unexpected cost matrix width')
        if category == NAVAL:
            if len(set(costs)) != 1:
                raise ValueError('Cannot flatten nonuniform naval costs with one modifier')
            delta = cost - costs[0]
        else:
            delta = cost - max(costs)
        if any(max(0 if category == NAVAL else 1, c + delta) != cost for c in costs):
            raise ValueError('Card cost does not flatten to one')
        discounts.append([category, delta])
    fields = {
        'ActivationCost': discounts,
        'SlotsAvailable': [[category, slots - count] for category, count in base_slots.items()],
        'ActivationPoints': max(armor.get('ActivationPoints', 0),
                                minimum - manager['DefaultActivationPoints']),
    }
    return [{'object': armor_id, 'fields': {
        name: {'before': armor.get(name), 'after': value}
        for name, value in fields.items()}}]
