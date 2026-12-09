import hashlib, json, os, shutil, sys
from pathlib import Path
ROOT = Path(r"D:\codex\rd_mod")
os.environ["WGRD_GAME_DIR"] = str(ROOT / "development/build/source-game")
sys.path[:0] = [str(ROOT/"development/tools/controller"), str(ROOT/"development/tools/audit")]
from formats import Edat, unpack_ndf
from reader import DB
from scenario import edit_objects

game = Path(r"D:\SteamLibrary\steamapps\common\Wargame Red Dragon")
pack = game / "mods/ztz85iia_model_probe/131544/NDF_Win.dat"
backup_dir = ROOT / "development/build/modeling/m1-injection/packs-0.4.0"
backup_dir.mkdir(parents=True, exist_ok=True)
backup = backup_dir / "NDF_Win.dat"
if not backup.exists():
    shutil.copy2(pack, backup)
    print("backup:", backup, backup.stat().st_size)
member_name = r"pc\ndf\patchable\gfx\everything.ndfbin"
ed = Edat(pack)
member = ed.get(member_name)
raw, parts = unpack_ndf(member)
db = DB({n: bytes(raw[o:o+s]) for n, (o, s) in parts.items()})
before = db.read(54394)["MountedWeaponDescriptorList"]
salves = db.read(42405)["Salves"]
print("pack objects:", len(db.o), "mounts:", [m["ref"] for m in before], "salves:", salves[:5])
recipe = {"clones": [], "objects": [
    {"unit_id": 20067, "object": 54394, "fields": {"MountedWeaponDescriptorList": {
        "before": before,
        "after": [m for m in before if m["ref"] != 126031]}}},
    {"unit_id": 20067, "object": 42405, "fields": {"Salves": {
        "before": salves,
        "after": [(-1 if i == 3 else v) for i, v in enumerate(salves)]}}},
], "action_refs": []}
log = []
new_member = edit_objects(member, recipe, log)
tmp = pack.with_name("NDF_Win.dat.new")
ed.write(tmp, {member_name: new_member})
check = Edat(tmp)
raw2, parts2 = unpack_ndf(check.get(member_name))
db2 = DB({n: bytes(raw2[o:o+s]) for n, (o, s) in parts2.items()})
print("patched objects:", len(db2.o), "mounts:", [m["ref"] for m in db2.read(54394)["MountedWeaponDescriptorList"]], "salves:", db2.read(42405)["Salves"][:5])
assert [m["ref"] for m in db2.read(54394)["MountedWeaponDescriptorList"]] == [72208, 72209, 126028]
assert db2.read(42405)["Salves"][3] == -1
assert db2.read(20066)["Modules"] == db.read(20066)["Modules"], "appearance bind changed"
assert db2.read(126258)["Depiction"] == db.read(126258)["Depiction"]
os.replace(tmp, pack)
print("written:", pack, hashlib.sha256(pack.read_bytes()).hexdigest())
