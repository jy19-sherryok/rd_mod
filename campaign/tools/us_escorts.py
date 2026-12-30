"""Add the two US escort missions to an existing Unfinished Business plan."""
from copy import deepcopy


NORTH = {
    "US-CSG11": ("US-CSG-N", "罗纳德·里根号航母战斗群"),
    "US-CVW17-CAP": ("US-N-CAP", "里根号 制空中队"),
    "US-CVW17-STR": ("US-N-STR", "里根号 突击中队"),
    "US-CVW17-VAQ": ("US-N-VAQ", "里根号 电子攻击中队"),
    "US-CVW17-VAW": ("US-N-VAW", "里根号 预警机中队"),
    "US-CVW17-HSM": ("US-N-HSM", "里根号 海上打击中队"),
}


def apply(plan):
    """Run after the original US formations are built, before timeline()."""
    zones = {z["name"]: z["id"] for z in plan["zones"]}
    templates = {t["id"]: t for t in plan["formationTemplates"]}
    groups = {g["id"]: g for g in plan["groups"]}
    if "US-CVW-N" not in templates:
        wing = deepcopy(templates["US-CVW17"])
        wing.update(id="US-CVW-N", name="里根号舰载机联队")
        plan["formationTemplates"].append(wing)
    for donor, (key, name) in NORTH.items():
        hull = key == "US-CSG-N"
        if key not in templates:
            template = deepcopy(templates[donor])
            template.update(id=key, name=name)
            if hull:
                template["airWingId"] = "US-CVW-N"
            else:
                template["parentId"] = "US-CVW-N"
            plan["formationTemplates"].append(template)
        if "d0-" + key not in groups:
            group = deepcopy(groups["d0-" + donor])
            group.update(id="d0-" + key, origin=key, name=name, zone=zones["日本海"],
                         wave="northEscort", arrival="reserve", scriptOrder="")
            group.pop("extraProducer", None)
            if not hull:
                group["carrier"] = "d0-US-CSG-N"
            plan["groups"].append(group)
    for g in plan["groups"]:
        if g.get("wave") == "america":
            g["zone"] = zones["关岛方向"]
        elif g.get("wave") == "mountain" and g.get("embarked"):
            # Taitung's eastern link allows aircraft only.
            g["ai"]["targets"] = [dict(kind="zone", ref=zones[z]) for z in ("花莲", "台东")]
    return plan
