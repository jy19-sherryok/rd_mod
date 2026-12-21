"""Cache public model references locally, keeping URLs and captions for view checks."""
from strait_sources import OUT
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote
import re, io, requests, json
from bs4 import BeautifulSoup
from PIL import Image
PAGES=dict(
TWHEAVY='Republic_of_China_Military_Police',TWLIGHT='Republic_of_China_Army',
MAR='Marine_Corps_Combat_Utility_Uniform',HEAVY='Improved_Outer_Tactical_Vest',LIGHT='Army_Combat_Uniform',SOF='75th_Ranger_Regiment',
HIM='M142_HIMARS',NAS='NASAMS',CG='Ticonderoga-class_cruiser',DDG='Arleigh_Burke-class_destroyer',DDG3='USS_Jack_H._Lucas',
LCS='Independence-class_littoral_combat_ship',ZUM='Zumwalt-class_destroyer',SAN='San_Antonio-class_amphibious_transport_dock',
F22='Lockheed_Martin_F-22_Raptor',F35='Lockheed_Martin_F-35_Lightning_II',F35B='Lockheed_Martin_F-35B_Lightning_II',
V22='Bell_Boeing_V-22_Osprey',C130='Lockheed_C-130_Hercules',C130J='Lockheed_Martin_C-130J_Super_Hercules',C17='Boeing_C-17_Globemaster_III',B1='Rockwell_B-1_Lancer',B2='Northrop_B-2_Spirit',B52='Boeing_B-52_Stratofortress',KC135='Boeing_KC-135_Stratotanker',RC135='Boeing_RC-135',P8='Boeing_P-8_Poseidon',E2D='Northrop_Grumman_E-2_Hawkeye',MQ1='General_Atomics_MQ-1C_Gray_Eagle',MQ9='General_Atomics_MQ-9_Reaper',RQ4='Northrop_Grumman_RQ-4_Global_Hawk',MQ4='Northrop_Grumman_MQ-4C_Triton',SCAN='Boeing_Insitu_ScanEagle',JLTV='Oshkosh_L-ATV',MTVR='Medium_Tactical_Vehicle_Replacement',THAAD='Terminal_High_Altitude_Area_Defense',G550='Gulfstream_G550',LCAC='Landing_Craft_Air_Cushion',SB='AeroVironment_Switchblade',PUMA='AeroVironment_RQ-20_Puma',STRY='Stryker',ACV='Amphibious_Combat_Vehicle',CM32='CM-32_Armoured_Vehicle',SAM='Sky_Bow',MND='Republic_of_China_Armed_Forces',TWO='Republic_of_China_Marine_Corps',P3='Lockheed_P-3_Orion',IDF='AIDC_F-CK-1_Ching-kuo',EA37='L3Harris_EA-37B_Compass_Call',SEA='Sea_Hunter',AM='Armored_Multi-Purpose_Vehicle',M978='Heavy_Expanded_Mobility_Tactical_Truck',MKV='Mark_VI_patrol_boat',LAV='LAV-25',M60='CM-11_Brave_Tiger',TWship='Tuo_Chiang-class_corvette',TWboat='Kuang_Hua_VI-class_missile_boat',TWland='Yushan-class_landing_platform_dock',TWsupply='Panshih-class_fast_combat_support_ship',TWh='Hsiung_Feng_III',TWaa='Sky_Sword_II',TWml='Thunderbolt-2000',PAT='MIM-104_Patriot',CGK='Kidd-class_destroyer',NSC='Legend-class_cutter',AT='MIM-72_Chaparral',LHR='Long-Range_Hypersonic_Weapon',MR='Typhon_missile_system',NM='Navy_Marine_Expeditionary_Ship_Interdiction_System',MAD='Marine_Air_Defense_Integrated_System',CEN='Counter_rocket,_artillery,_and_mortar',IFPC='Indirect_Fire_Protection_Capability',F15='Boeing_F-15EX_Eagle_II',F16='General_Dynamics_F-16_Fighting_Falcon',EA18='Boeing_EA-18G_Growler',UH1='Bell_UH-1Y_Venom',AH1='Bell_AH-1Z_Viper',H53='Sikorsky_CH-53K_King_Stallion',AC130='Lockheed_AC-130')
def req(url):
    r=requests.get(url,headers={'User-Agent':'ModelResearch/1.0 (local rendering reference; low volume)'},timeout=12)
    r.raise_for_status()
    return r.content
def page(k):
    root=OUT/'refs'/k
    root.mkdir(parents=True,exist_ok=True)
    p=root/'sources.json'
    if p.exists() and json.loads(p.read_bytes()):return
    url='https://en.wikipedia.org/wiki/'+PAGES[k]
    data=[]
    try:
        soup=BeautifulSoup(req(url),'lxml')
        matches=[]
        for img in soup.select('img[src]'):
            href=img['src']
            if href.startswith('//'):href='https:'+href
            page_src=href
            href=href.split('?')[0].replace('thumb.wikimedia.org','upload.wikimedia.org')
            if not href.startswith('https://upload.wikimedia.org/wikipedia/') or 'commons/' not in href:continue
            if not re.search(r'\.(jpe?g|png)$',href,re.I):continue
            caption=img.find_parent('figure')
            caption=caption.get_text(' ',strip=True)[:250] if caption else img.get('alt','')
            desc=unquote(href.rsplit('/',1)[-1])
            if re.search('logo|coat_of|flag_of|ribbon|patch|insignia|icon|escutcheon|roundel|_map|symbol|wikimedia|\\.svg|seal_of|_emblem|commons-|ambox',desc,re.I):continue
            if int(img.get('width',0) or 0)<85:continue
            matches.append((href,desc,caption,page_src))
        matches.sort(key=lambda r:not re.search('view|3side|drawing|silhouette|ortho|3[-_ ]way|_line|schem|3[-_ ]v|profile',r[1],re.I))
        for href,desc,caption,page_src in matches[:12]:
            if len(data)>=7:break
            target=re.sub(r'/thumb/(.+)/[^/]+$',r'/\1',href)
            for h in dict.fromkeys([re.sub(r'/\d+px-',r'/960px-',href),page_src,target,href]):
                try:
                    raw=req(h)
                    with Image.open(io.BytesIO(raw)) as im:
                        if im.width<185:continue
                        ext='jpg' if im.format=='JPEG' else 'png'
                    name=f'{len(data):02}.{ext}';(root/name).write_bytes(raw)
                    data.append(dict(path=name,url=h,page=url,caption=caption or desc))
                    break
                except Exception:pass
    except Exception as ex:print(k,ex,flush=True)
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(k,len(data),flush=True)
if __name__=='__main__':
    import sys
    with ThreadPoolExecutor(4) as workers:list(workers.map(page,sys.argv[1:] or PAGES))
