"""Install the WARNO add-on into this project's portable Blender profile."""
import json
from pathlib import Path
import bpy

root = Path(__file__).resolve().parent
addon = root / 'warno-importer-1.7.0'
config = json.loads((addon / 'config.example.json').read_text(encoding='utf-8'))
config['warno_root'] = r'D:\SteamLibrary\steamapps\common\WARNO'
config['game_presets']['WARNO']['warno_root'] = config['warno_root']
config['game_presets']['WARGAME_RD']['warno_root'] = r'D:\SteamLibrary\steamapps\common\Wargame Red Dragon'
config['auto_install_tgv_deps'] = False
(addon / 'config.json').write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
config_root = Path(bpy.utils.user_resource('CONFIG', create=True))
(config_root / 'warno_importer_state.json').write_text(json.dumps({'project_root': str(addon)}), encoding='utf-8')
bpy.ops.preferences.addon_install(filepath=str(addon / 'warno_blender_addon.py'), overwrite=True)
bpy.ops.preferences.addon_enable(module='warno_blender_addon')
bpy.context.scene.warno_import.project_root = str(addon)
bpy.ops.wm.save_userpref()
assert 'warno_blender_addon' in bpy.context.preferences.addons
print('WARNO_ADDON_READY', bpy.app.version_string, str(config_root))
