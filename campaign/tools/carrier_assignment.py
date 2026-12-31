"""Compile manual Reassign permissions without changing spawn/producer links."""
import re


HULLS = {
    "CN-CV0": "Liaoning", "CN-CV1": "Shandong", "CN-CV2": "Fujian",
    "CN-CV3": "Type004", "CN-LHD75": "Type075", "CN-LHD76": "Type076",
}
PATTERN = re.compile(r"(?<![\w-])(J-15[A-Z0-9]*|J-35|KJ-600|GJ-11|GJ-2|J-50)(?![\w-])")


def permission(group, suffix, kind):
    if suffix or group["nation"] != "CHI":
        return "None"
    if kind == "fleet" and group.get("strategicHull"):
        return HULLS.get(group["origin"], "None")
    if kind != "air" or not group.get("carrier"):
        return "None"
    permissions = set()
    for row in group["units"]:
        if not row["count"]:
            continue
        match = PATTERN.search(row["unit"])
        if not match:
            return "None"
        model = match[1]
        permissions.add("Fifteen" if model.startswith("J-15") else
                        "Catapult" if model in ("J-35", "KJ-600") else
                        "Drone" if model in ("GJ-11", "GJ-2") else "Fifty")
    # Never extend the permissions of an unknown or mixed air group.
    return permissions.pop() if len(permissions) == 1 else "None"


def metadata(forms):
    yield "static constexpr ub::rebase::Role rebaseRoles[]={"
    for group, suffix, kind in forms:
        yield "ub::rebase::Role::" + permission(group, suffix, kind) + ","
    yield "};"
