"""Generate a metadata-only audit; never reads/writes an injector or game assets.

Sources are research candidates, not imported/validated assets.  Availability and
redistribution rights are deliberately separate columns.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'model_audit'
catalog = json.loads((ROOT / 'data/catalog_2030.json').read_text(encoding='utf-8'))
draft = json.loads((ROOT / 'data/brainstorm.json').read_text(encoding='utf-8'))
sf_search = json.loads((OUT / 'sketchfab_search.json').read_text(encoding='utf-8'))
sf = {m['uid']: m for q in sf_search['queries'] for m in q['results']}
DETAILS_PATH = OUT / 'sketchfab_selected_details.json'
details = json.loads(DETAILS_PATH.read_text(encoding='utf-8'))['models'] if DETAILS_PATH.exists() else {}
# Manual review of model descriptions, beyond filename matching. These pages
# explicitly say ripped/retexture/not my model, even when their CC field is BY.
RIPPED = set('0294037f390a4351926c11caf3e5c43e 246c635701c0421ca02e67202a6494e9 291dc8f07a494751b318e623b89cf538 3a9fc646cf0a4e56a574ee54c8f61686 43bd5fdaf0024d5488aeee311aca8eca 48bbc0e9092045c0a990ef7afdab4a49 4bc3c465047c4baf8fd8ffe0fb989af4 4ed5556d3ea64463b9a8b4483e9a6059 50e0f40db03444178598e336ae675fad 519df675d6c9482f8caae4b9ed6fa90a 7beac27df0af4a29808615c07b91d6b3 890ed895f92b4cf89d6b6c468c2ed704 96e1077637f545d8bed38bf3d45f1455 9c7f7525c254404b89abfe3dd4394bac 9e16d468f7fa416a8e44732a39aaefe7 a06d6113cfb44a0aa7b8f17106aca9c4 aa78a52f397642d19ad3a854200c9025 b0da178e50dc423983445841615d9e80 b36e44ca383e4ab296e28321167e5ba4 b62897b3360c4dcb8cb10bd07d2d7ac1 d1a986c5d7f34d9eb027e612502c4874 d40c0c219c1348ee9efbe9f93f822e41 d4b8bcdb83df4335883b238ea167ee4a e4f032a020654ec6b07acc61b63b85ae f2bf5c1e2e654ee6819b696b6095a552'.split())
CONFLICTING = set('3213a404e5cb4fb68f778b9acae5109c 508de5c48845456bb033fb267ebe1d1e 9cd6b00813c04401a5427ae71b7a0cdc'.split())
countries = {n: [u for u in catalog['units'] if u['country'] == n] for n in ('CHI', 'US')}
families = []
covered = set()

STATUS = {'local': '原版/项目已有机体', 'found': '找到公开模型来源',
          'edit': '同族/部件改造，非完整同型', 'lead': '只有待核实模型线索',
          'gap': '未找到完整模型或同族机体', 'undefined': '目标构型尚未确定'}
RIGHTS = {'base': '引用红龙原版资源；分发配方，不附原资产',
          'conditional': '许可文本支持非商业修改分发；须署名及遵守附带条件',
          'permission': '须另获转用/修改/分发许可',
          'provenance': '第三方游戏提取/权利链待核，不以上传者CC标记直接放行',
          'unknown': '许可或原始作者权利尚未核实', 'none': '没有已确认来源',
          'nd': '含禁止演绎条款；本项目需改网格/贴图时须另获许可'}

def source(url, title='', rights='unknown', note=''):
    return dict(url=url, title=title or url, rights=rights, note=note)

def sk(uid, rights=None, note=''):
    m = sf[uid]
    label = m.get('license', {}).get('label', '')
    if rights is None:
        if uid in RIPPED: rights = 'provenance'
        elif uid in CONFLICTING: rights = 'unknown'; note += ' 许可字段为BY-NC-SA，但描述另称personal use only，待澄清或替换来源。'
        elif 'NoDeriv' in label: rights = 'nd'
        elif label.startswith('CC ') or label == 'CC0': rights = 'conditional'
        else: rights = 'unknown'
    return dict(url='https://sketchfab.com/3d-models/' + uid, title=m['name'],
                rights=rights, license=label, downloadable=m['isDownloadable'], uid=uid,
                author=details.get(uid,{}).get('author',''),
                origin_flags=details.get(uid,{}).get('origin_flags',[]),note=note)

def ws(uid, title, rights='permission', note=''):
    return source('https://steamcommunity.com/sharedfiles/filedetails/?id=' + str(uid), title, rights, note)

WGRD = source('../development/baseline/131544/RedDragon_131544.sqlite', '红龙131544原版只读名录', 'base')
WARNO = source('https://store.steampowered.com/app/1611600/WARNO/', 'WARNO本体（本地base.zip核对）', 'permission', '拥有游戏不自动获得跨游戏分发权')
SPBASE = source('https://store.steampowered.com/app/1286220/Sea_Power__Naval_Combat_in_the_Missile_Age/', 'Sea Power本体（本地配置核对）', 'permission')
WT = source('https://legal.gaijin.net/termsofservice', 'War Thunder本体；Gaijin现行EULA附录2第3.2.1/3.2.2', 'permission', '用户允许尝试提取；不代表取得跨游戏修改与公开分发授权')
DOD = ws(3395350736, 'WARNO Death Or Dishonor', 'unknown', '新增单位清单为线索；逐项网格及许可待回读')
PLAN = ws(3775128499, 'Sea Power Modern PLAN Systems', 'permission', '原创建模；评论明确转发须许可，不能将免费订阅等同可移植分发')
PLAAF = ws(3812111085, 'Sea Power Modern PLAAF Systems', 'permission', '原创建模；未发现面向跨游戏再分发的开放许可')
USNAV = ws(3737267013, 'Sea Power US Naval Aviation', 'permission', '页面明禁未经许可的提取、转换、修改、跨游戏使用及转发')
USSHIP = ws(3390330875, 'Sea Power Euromod Modern US Navy', 'permission', '页面明禁未经许可的跨游戏使用与转发')
CH = source('https://www.currenthill.com/china', 'Currenthill中国免费DCS资产包', 'permission', '作者首页要求转发前获许可；编译EDM转换可行性未验证')
RF05 = ws(3012888731, 'Ravenfield TYPE-05 FAMILY', 'permission', '其他游戏免费工坊线索；未取得跨游戏分发许可，未下载')
RF03 = ws(2584533698, 'Ravenfield ZBD-03', 'permission', '模型署名rf_cleaner；须追溯原作者授权')
RFAMPV = ws(3738596198, 'Ravenfield LETMS AMPV Platform', 'permission', '模型署名Lingfeng；工坊免费不等于源网格再授权')
RFACV = ws(3799131763, 'Ravenfield LETMS ACV-30（含ACV-P）', 'permission', '模型署名Lingfeng')

def add(n, indices, family, status, sources=(), note=''):
    if isinstance(indices, int): indices = [indices]
    units = [countries[n][i] for i in indices]
    for u in units:
        assert u['id'] not in covered, u['name']
        covered.add(u['id'])
    sources = list(sources)
    rights = ('base' if any(s['rights'] == 'base' for s in sources) else
              'conditional' if any(s['rights'] == 'conditional' for s in sources) else
              'provenance' if any(s['rights'] == 'provenance' for s in sources) else
              'permission' if any(s['rights'] == 'permission' for s in sources) else
              'nd' if any(s['rights'] == 'nd' for s in sources) else
              'unknown' if any(s['rights']=='unknown' for s in sources) else 'none')
    families.append(dict(id=n + '_' + hashlib.sha1(family.encode()).hexdigest()[:10],
                         country=n, family=family, status=status, redistribution=rights,
                         cards=[dict(id=u['id'], name=u['name']) for u in units],
                         sources=sources, note=note))

# China. Indexes refer to the frozen roster checked below, not retail donor IDs.
add('CHI',0,'ZTZ-100','local',[source('https://makerworld.com/zh/models/1775345','已在项目内的ZTZ-100打印模型','permission','标准数字文件许可不自动允许改造后公开分发')])
add('CHI',[1,2,68],'ZTZ-99族','edit',[source('https://www.thingiverse.com/thing:4324227','Xdhsqj ZTZ99A','conditional','项目CREDITS记载CC BY 4.0')], '99A已有；99早期型及99B不能仅换名称，需核对车体/炮塔')
add('CHI',[3,4,5],'ZTZ-96族','edit',[sk('b0da178e50dc423983445841615d9e80')], '基础96模型，A/B附加装甲和动力舱需改')
add('CHI',6,'ZTQ-15','local',[sk('9c4cbc8f3c624625a1621032d7f58dc1','provenance')], '项目已有，但源为Armored Warfare提取，尚不能视作已清权')
add('CHI',7,'ZTL-11','found',[sk('48bbc0e9092045c0a990ef7afdab4a49')])
add('CHI',[8,11,70],'Type05两栖战车族','lead',[RF05], '包括ZTD-05、ZBD-05及改进型；Sketchfab OD改型是虚构近似，不能冒充完整真实型号')
add('CHI',[9,10],'ZBD-04族','edit',[DOD,sk('b36e44ca383e4ab296e28321167e5ba4')], 'ZBD97/04基础机体；04A底盘及装甲需单独核对')
add('CHI',12,'ZBD-03','lead',[RF03])
add('CHI',[13,72,74,117,118],'ZBL-09/ZSL-10族','edit',[sk('e34e35d2a8e64e619c73875f8027ebe8')], '09侦察、10运兵/指挥型需要改顶部装备')
add('CHI',14,'ZBD-86A','edit',[WGRD], '原版ZBD-86底盘；现代炮塔需改')
add('CHI',[15,16,80],'ZSL-92族','edit',[WGRD,sk('9c7f7525c254404b89abfe3dd4394bac')], 'WZ551同族；B型、火力支援型炮塔需配置/改造')
add('CHI',[17,125],'ZSD-89族','edit',[WGRD], '原版ZSD-90同族；补给顶舱及货物需改')
add('CHI',[18,19],'PLZ-05族','edit',[sk('3a9fc646cf0a4e56a574ee54c8f61686')], '05可用；05B新底盘和炮塔不是纯换皮')
add('CHI',20,'PLL-09','lead',[source('https://steamcommunity.com/sharedfiles/filedetails/?id=3572329978','Arma3 PLAAV及其换皮包线索','permission','换皮包的APL-SA不能替原模型授权')])
add('CHI',21,'PLZ-89','gap',[], '原版PLZ70/83并非同型；目前无完整免费同型')
add('CHI',22,'PLL-05','found',[sk('4bc3c465047c4baf8fd8ffe0fb989af4')])
add('CHI',23,'PLZ-07','found',[CH])
add('CHI',24,'PHL-16','found',[CH])
add('CHI',25,'PHL-03','found',[sk('b90e8fb666884982b95547beb39d77e9')])
add('CHI',26,'PHL-11','found',[CH])
add('CHI',[27,28],'HQ-9族','edit',[sk('246c635701c0421ca02e67202a6494e9')], 'B型弹筒、雷达/驾驶室细节需核对')
add('CHI',29,'S-400','edit',[WGRD], '原版S300PS仅为同族基础，发射车底盘/弹筒需改，不是完整S400')
add('CHI',30,'S-300PMU2','edit',[WGRD], '原版S300PS同族；PMU2牵引/轮式具体构型仍需定型')
add('CHI',[31,32,87],'HQ-16陆基族','gap',[source('https://www.henggetec.com/moxingku/578.html','HQ16商业模型（非免费）','none','落地页为线下购买；搜索页免费模型是筛选链接')], '舰载HQ16弹体不是完整地面发射车；A/B/FE去重为一族')
add('CHI',33,'HQ-12','gap',[source('https://www.cgtrader.com/3d-models/military/military-vehicle/pla-hq-12-hq12-ks-1-ks1-kaishan-1-surface-to-air-missile-system','HQ12商业模型','none')])
add('CHI',34,'HQ-6A','gap',[source('https://free3d.com/premium-3d-models/hq','HQ6/HQ64付费列表','none')])
add('CHI',[35,36],'HQ-17族','edit',[sk('50e0f40db03444178598e336ae675fad'),CH], '履带17有模型；轮式17A用CH完整包核对')
add('CHI',37,'HQ-7B','edit',[WGRD,sk('d9258ff0742d410c8e3968ddbe77907c')], '原版HQ7可作基础，B型底盘外观要调整')
add('CHI',38,'PGZ-09','found',[sk('890ed895f92b4cf89d6b6c468c2ed704'),CH])
add('CHI',39,'PGZ-04A','edit',[WGRD,sk('43bd5fdaf0024d5488aeee311aca8eca')], 'PGZ95同族，导弹与雷达细节需改')
add('CHI',[40,89],'Z-10族','edit',[sk('519df675d6c9482f8caae4b9ed6fa90a'),DOD], '改进型需按最终选定机体核对，常规型已有免费模型')
add('CHI',41,'Z-19','found',[sk('d1ff03f40a744cafa9eabf5daf97db86','provenance')])
add('CHI',[42,126,140],'Z-20族','edit',[PLAN,sk('0e20ef4f6ffa4d62bb9710fc4646774a')], 'OD免费版为改型；Z20F原型模型在PLAN包，转用待许可')
add('CHI',[43,44,127,141],'Z-8/Z-18族','edit',[SPBASE,sk('e4f032a020654ec6b07acc61b63b85ae')], 'Z8G、宽体Z8L、Z18F均需机身/起落架或任务设备修改，不能全部视作已有精确模型')
add('CHI',45,'Mi-171','edit',[WGRD], 'Mi8T基础机体，可改尾部/旋翼/舱门及任务附件')
add('CHI',[46,47],'J-20族','local',[sk('817bcfb55c3e4fcb864e4296e2e57a95')], '项目已有可回读模型；A型外形差异仍需选定')
add('CHI',48,'J-11B','edit',[WGRD,PLAAF,sk('f3b0a285198a4523b96b9ac372e18865')], '原版Su27SK可作机体基础')
add('CHI',49,'J-10C','found',[PLAAF])
add('CHI',50,'Su-35','found',[sk('3213a404e5cb4fb68f778b9acae5109c')])
add('CHI',[51,52],'J-16族','found',[PLAAF], 'J16D任务设备与J16不是单纯挂载区别，需两套外观')
add('CHI',[53,93,137],'J-15族','edit',[sk('f2bf5c1e2e654ee6819b696b6095a552'),PLAN], 'J15T/D任务设备和机翼细节需补；不得将Su30换皮当作已验证J15D')
add('CHI',[54,55],'H-6K/J','found',[PLAAF])
add('CHI',56,'GJ-11','gap',[], '飞翼近似体可自行制作；未找到可确认免费的完整同型源文件')
add('CHI',57,'WZ-8','gap',[source('https://www.turbosquid.com/3d-models/3d-model-of-chinese-high-speed-drone/1471613','WZ8付费模型','none')], 'Steam W/Z Expanded是驱逐舰扩展，与无人机无关')
add('CHI',58,'WZ-7','gap',[source('https://www.renderhub.com/finiask/xianglong-wz-7-soaring-dragon','WZ7付费模型','none')])
add('CHI',59,'JARI-USV','gap',[], '只查到商用仿真库/实体展示；未找到公开免费下载网格')
add('CHI',60,'Sharp Claw UGV','gap',[], '排除了同名游戏角色；未找到实际无人车免费网格')
for i in [61,62,63,64,65,66,67]:
    add('CHI',i,countries['CHI'][i]['name'],'found',[PLAN])
add('CHI',69,'100支援战车','lead',[ws(3656575893,'Ravenfield ZBD-100模型集合线索','permission')], 'ZBD100与100支援战车是否同构型需先确认；Minecraft方块模型未当作游戏网格')
add('CHI',71,'VN20','gap',[source('https://warthunder.com/en/news/10348-vn20-a-big-plus-en','WarThunder已预告VN20','none','这是未来更新预告；本地包名和本次公开数据名录未确认可取得网格')], '现有VT4/99A仅可供部件；预告并未作为已提取的模型计入')
add('CHI',[73,75,79,116,120],'猛士三代族','edit',[sk('cdd61bf53fbc4e368b4f9afdad0192b1')], '指挥、补给、反坦克、侦察任务附件需改')
add('CHI',76,'AFT-10','found',[sk('4e815bfeccd94587889be4ce292c3285','provenance')])
add('CHI',77,'AFT-09','edit',[WGRD], '原版WZ550/HJ9同族，检查发射箱')
add('CHI',78,'AFT-8','edit',[WGRD], '原版ZDF89同族，检查发射架与瞄具')
add('CHI',81,'PCL-181','found',[CH])
add('CHI',82,'PCL-161','gap',[], '火炮及卡车可作部件，但目前无完整同型免费来源')
add('CHI',83,'PCL-171','gap',[], '猛士机体可作部件；6x6炮车与炮架仍需重建')
add('CHI',84,'PPZ-10','gap',[], '不可用苏联2S9直接充当中国同型炮车')
add('CHI',85,'PCP-001','gap',[source('https://www.cgmodel.com/model/663100.html','PCP001付费模型','none')])
add('CHI',86,'PHZ-89','gap',[], '原版PHZ70是不同车体；可作火箭发射器部件供体')
add('CHI',88,'HQ-11','found',[sk('4ed5556d3ea64463b9a8b4483e9a6059')])
add('CHI',90,'Z-21','undefined',[sk('5aa5725c3241441abc8150e15c715545','nd')], '搜到的Brave Typhoon为虚构串列/推桨概念，与现实重型武直不同；不算找到真实同型')
add('CHI',[91,139],'J-35族','edit',[sk('37085f458d7943cd8314372af76e0f67'),DOD], '陆基与舰载型起落架/机翼等外形差异需核对')
add('CHI',92,'J-36','found',[sk('f1ec41428fd745dfab34531ef06274a3'),ws(3801549552,'SeaPower J36')], '公开影像重构，非生产型保证')
add('CHI',94,'GJ-2/Wing Loong II','edit',[source('https://sketchfab.com/3d-models/66de1923f02144d9abfdb2ea9db2b159','免费Wing Loong I机体','provenance','API确认可下载/CC BY；描述明示来自War Thunder')], '仅有翼龙I同族基础；II型机身比例、翼展/挂点需改，不称完整GJ2模型')
add('CHI',121,'EQ2102','lead',[source('https://www.3dwhere.com/models/6jz4n8o9aar67vcu','EQ2102免费底盘CAD','unknown','页面同时提示不能下载；且只有底盘，不能当成已解决整车')])
add('CHI',122,'FAW MV3','gap',[], '只找到实体模型或非3D游戏图片，未确认完整免费网格')
add('CHI',123,'SX2190','found',[sk('7beac27df0af4a29808615c07b91d6b3'),CH])
add('CHI',124,'SX2300','gap',[], 'SX2190不是同型8x8；增加车轴/改变驾驶室仍是新改造工作')
add('CHI',128,'J-XDS/J-50','found',[sk('6b0cb86c094048ea811ef0faf570b4b9')], '公开影像重构')
add('CHI',129,'DF17完整TEL','lead',[sk('fd705f99e66d4c3993dbbe7045671ac6'),source('https://forum.dcs.world/topic/344599-complete-modern-chinese-military-mod-collection/','DCS陆基导弹包DF17线索','permission')], 'SF只有弹体，整车仅有待核实DCS包线索，不能算已找到完整TEL')
add('CHI',130,'CJ1000完整TEL','found',[source('https://www.makeronline.com/zh/model/1%2F64%E5%A4%A7%E5%9B%BD%E9%87%8D%E5%99%A8%20%E9%95%BF%E5%89%91CJ-1000%E6%94%B9/339343.html','CJ1000免费打印套件','permission','标准许可对再分发有限制，未当作分发许可已解决')], '打印模型，需组合、减面、UV与贴图')
add('CHI',131,'CJ100完整TEL','gap',[], 'CJ10与CJ1000均不是CJ100同型；不能只换弹体当作已经有整车')
add('CHI',132,'625E','found',[CH,source('https://makerworld.com/en/models/1785111','625E免费打印模型','permission')])
add('CHI',[133,136,138,142],'Y8/Y9特种机族','found',[ws(3637954857,'SeaPower Y8/Y9 Special Mission Family'),PLAN], 'KJ500、Y9EW/ELINT、KQ200均有对应任务机模型清单，许可仍需落实')
add('CHI',134,'KJ3000','found',[source('https://militaryaiworks.com/download-hangar/files-by-newest/download/97-aircraft-models-fsx/3347-ai-xian-y-20a-b-and-kj-3000-package.html','Y20/KJ3000完整FSX免费包','permission','Freeware不等同允许跨游戏改作并分发')])
add('CHI',135,'KJ600','found',[ws(3413868677,'SeaPower Red Storm Arsenal')])
add('CHI',143,'BZK005','gap',[source('https://sketchfab.com/3d-models/8a4b2e9c0ea4403fbbfff145ba500e0d','BZK005仅展示页','none','未确认免费下载')])
add('CHI',144,'CH802','gap',[source('https://www.cgtrader.com/3d-models/aircraft/military-aircraft/ch-802-china-uav','CH802付费模型','none')])
add('CHI',145,'小型垂起固定翼无人机','undefined',[], '尚未选型号；通用自制机体可行，不能统计为某确定型号查无模型')
add('CHI',[146,147],'通用FPV','edit',[sk('df640a20c2af49a6af7c371b2d49d51f')], '光纤盘及弹头可自行补；中美可共用。未采用另一WarThunder提取版')
add('CHI',148,'CH901','gap',[source('https://3dexport.com/pl/3d-models/kamikadze','CH901付费模型列表','none')])
add('CHI',149,'未定型电子战车','undefined',[WGRD], '尚未选底盘；原版指挥/卡车可加自制天线，不是已确认同型模型')
add('CHI',150,'AG600','gap',[source('https://www.cgmodel.com/model/660633.html','AG600付费模型','none')])

# United States.
add('US',[0,1,2,3],'M1 Abrams传统炮塔族','edit',[WGRD,DOD], 'SEPv2/v3及SA附加装甲、CROWS需改；M1A2原版现有')
add('US',[4,5,6,7,8,72,83],'Bradley族','edit',[WGRD,DOD], 'A3/A4/A4E1、CFV/BFIST任务附件需分开；不宣称所有新炮塔现成')
add('US',[9,10,11,12,13,14,15,74,96],'Stryker族','edit',[sk('aa78a52f397642d19ad3a854200c9025'),DOD], 'Dragoon/MCWS、NBC、反无人机炮塔及迫击炮/指挥顶部需改')
add('US',16,'M113A3','local',[WGRD])
add('US',[17,82],'M1117/M1200族','edit',[sk('d40c0c219c1348ee9efbe9f93f822e41')], 'M1200完整免费模型；M1117炮塔需核对')
add('US',[18,81,85,91,95,142,147],'JLTV族','edit',[sk('429bf4a57386462db28781d910511e40')], '顶部武器、侦察传感器、迫击炮、指挥/补给构型需改')
add('US',19,'M-ATV','found',[sk('291dc8f07a494751b318e623b89cf538')])
add('US',[20,92],'M109A7族','found',[sk('733addfd5ec54a1f83a72b390f0f9be4')], 'Free Standard文本需下载时完整留档，原作者权利链待核')
add('US',21,'M109A6','local',[WGRD])
add('US',[22,23],'M270族','edit',[WGRD], 'A1/A2驾驶室/装甲细节需改')
add('US',24,'HIMARS','found',[sk('9335f45a54e74ffea9301acf17615630')])
add('US',[25,26,27],'Patriot族','edit',[WGRD], 'PAC3/MSE不同弹筒布局必须改，原版Patriot可作主机体')
add('US',28,'NASAMS','found',[sk('5fb34fab137c430988fd5642a3b87db3')])
add('US',29,'Avenger','local',[WGRD])
add('US',[30,97],'M-SHORAD/SgtStout','found',[sk('06785d815b194835a8b762ef8046b10e')], '不同增量任务构型仍需核对；Free Standard不是CC0')
add('US',31,'C-RAM','found',[sk('10ea7349c7574ca7a43991eece92c9a9')])
add('US',[32,33,98],'AH64族','edit',[WGRD], '原版AH64D可复用，E型任务设备细节要改')
add('US',34,'AH1Z','found',[sk('5dcf02be61c44d6badfca44f71765958'),USNAV])
add('US',[35,162],'AH6/MH6族','edit',[WGRD,sk('d7068144bfeb4d91bde5d30755657d97')], '任务挂架及外侧座椅需改')
add('US',[36,37,99,155,164,165],'陆军H60族','edit',[WGRD], 'UH60L/M、MH60M/DAP、HH60W鼻部及附件需改；原版MH60LDAP可供体')
add('US',38,'UH1Y','found',[sk('d4b8bcdb83df4335883b238ea167ee4a'),USNAV])
add('US',39,'UH72/EC145','edit',[sk('614e03667a344363a9d171e857d08083')], 'EC145可供体，军用天线及起落架配置需改')
add('US',[40,100,101,156],'H47族','edit',[WGRD], '原版CH47C供体，F/BlockII及MH47G不同整流罩、鼻部和加油管需改')
add('US',[41,157],'CH53K','found',[source('https://forum.dcs.world/topic/369770-3d-blender-file-ch-53k-king-stallion-model/','作者Hennie公开CH53K Blender文件','unknown','作者称从立方体起建；未明确授权条款'),source('https://cults3d.com/en/3d-model/game/usn-heavy-lift-helicopter','免费CH53K风格打印模型','unknown')], '精细度/轮廓及许可需核对；不能以旧CH53E直接冒充')
add('US',42,'F22','found',[sk('508de5c48845456bb033fb267ebe1d1e'),DOD])
add('US',[43,46,47],'F35族','edit',[sk('a06d6113cfb44a0aa7b8f17106aca9c4'),DOD,USNAV], 'A/B/C机身/机翼不同，基础机体并不自动覆盖三个完整型号')
add('US',[44,50,159],'F15E/EX/SE族','edit',[WARNO,WGRD,sk('9b9748ec450444a1862e38231a598896')], 'SE需倾斜垂尾、保形武器舱；EX任务设备不同')
add('US',45,'F16C','local',[WGRD])
add('US',[48,49],'SuperHornet/Growler族','edit',[WGRD,sk('91b3e21c4c044180bcd5055c343e3e60'),USNAV], 'Growler翼尖接收器和天线、吊舱需独立外观')
add('US',51,'A10C','edit',[WGRD], 'A10A机体供体，现代传感器与挂载要改')
add('US',52,'AC130J','edit',[WARNO,SPBASE,sk('361991c9874d4680931b3e0d23500e43')], 'H/U不是J，J型发动机/桨叶与任务设备需改')
add('US',53,'B21','found',[sk('fec5027bb7b54a6a9a59aef92f87898a')], '公开影像重构；并非B2换名')
add('US',54,'B2','found',[sk('9cd6b00813c04401a5427ae71b7a0cdc')])
add('US',55,'B1B','found',[sk('d32a5cbbd16f4521bdd37e8b4b1c79bc')])
add('US',56,'B52H','edit',[SPBASE,sk('38b0c64bd552431394efa8625d7f5144')], 'SeaPower本体G/D并非H，发动机等需改；SF基础B52型号需回读')
add('US',57,'MQ9','found',[sk('eff549610fee4f20904f7b388a3a0830')])
add('US',58,'MQ1C','found',[sk('2eb8f909fef54125b2cc20373cced26b')])
add('US',[59,177],'RQ4/MQ4C族','edit',[sk('9cd4a623a52b41c5b13475157c61b9e1')], 'Triton机翼/雷达与尾部附件需改')
add('US',60,'XQ58','found',[ws(3815658899,'SeaPower XQ58 Valkyrie')])
add('US',61,'SeaHunter','gap',[source('https://free3d.com/3d-model/sea-hunter-usv-948.html','SeaHunter付费模型','none')], 'SF The Sea Hunter是画作，与USV无关')
add('US',62,'RipsawM5','found',[sk('e530eddf0c354a189b9515825ed8a2de')])
add('US',[63,64],'ArleighBurke IIA/III','found',[sk('1c9229b49915454c8ff22605f8cc7b66'),sk('c577336de6264fa19912afb7ca0c6764'),USSHIP])
add('US',65,'Zumwalt','found',[sk('f521d9c702284768adeeddef199389a0'),USSHIP])
add('US',66,'Constellation','found',[sk('9c61d33c189c4cc9b5b2a9d6bc6389cc')])
add('US',67,'LCSFreedom','found',[USSHIP])
add('US',68,'LCSIndependence','found',[sk('7db04398d9524a36a6e08bead0050b76')])
add('US',69,'M1E3','undefined',[], '不能将AbramsX技术演示车当作M1E3选定量产构型；需先冻结目标外形')
add('US',70,'AbramsX','found',[sk('fdb2768681f4454d850f2a554e7cf249')], 'CC BY-NC支持非商业演绎分享，需署名和修改说明；高模需减面')
add('US',71,'Griffin120','found',[sk('c7c77d103b4c4a67ad5d012628e2efaf','provenance')])
add('US',73,'XM30选定构型','undefined',[sk('fbff860ea13a481898922fabbb298fa7','nd')], 'Powell是作者虚构方案，且BY-NC-ND；不算选定量产构型免费来源')
add('US',[75,89,143],'AMPV族','lead',[RFAMPV], '公开包含M1283；M1287/1286任务车上部仍需改，未找到开放源网格许可')
add('US',[76,86],'ACV族','lead',[RFACV])
add('US',77,'AAVP7A1','edit',[WGRD], '原版LVTP7A1同族供体')
add('US',78,'MaxxPro','found',[sk('96e1077637f545d8bed38bf3d45f1455')])
add('US',[79,80,84,87,88,141,146],'HMMWV现代族','edit',[WGRD], '原版M1025/M966/M998可供体，M1151/1152车体装甲和货厢需改')
add('US',90,'M1064A3','found',[sk('b62897b3360c4dcb8cb10bd07d2d7ac1'),WGRD], '原版M106A2同族但迫击炮口径/舱口要改')
add('US',93,'NMESIS','gap',[], 'JLTV仅可供底盘部件；ROGUE-Fires无人驾驶车身和NSM支架需重建')
add('US',94,'IFPC EnduringShield','gap',[], '通用集装箱/卡车不是完整16联装发射车模型')
add('US',[102,158,163],'V22族','edit',[sk('cf00a682505f479a903e9600cce051f7'),USNAV], 'MV22/CV22机鼻传感器/雷达/加油管等需改')
add('US',103,'F47概念','found',[ws(3565893493,'SeaPower 6th Generation Fighters')], '作者明示粗略拼模；只能算概念占位，不算精确机体')
add('US',104,'YFQ42A','gap',[source('https://www.turbosquid.com/3d-models/3d-model-general-atomics-fq42a-dark-merlin-cca-yfq42a-pbr-2614703','YFQ42A付费模型','none')])
add('US',105,'YFQ44A','lead',[ws(3804868806,'SeaPower Anduril FQ44 Fury')], '型号命中；仅确认公开mod页面，需核对是否为独立新网格以及授权')
add('US',106,'MarkVI','found',[source('https://cults3d.com/en/3d-model/game/32mm-scale-patrol-boat','MarkVI风格免费STL','unknown','作者明确可免费取得；并非1:1复制，许可需回读')])
add('US',107,'RiverineCommandBoat/CB90','edit',[sk('02235e2c848e43b788d175be435232cf')], '作者描述明确CB90；美军RCB任务配置需改')
add('US',108,'LCAC','local',[WARNO,sk('c22158e65f6f4cd99b16fd27653cf24f')], 'WARNO本地LCAC_US已核对；免费SF为草模，不能保证足够精度')
add('US',109,'LCU1700','lead',[ws(3846748131,'SeaPower LCU通用登陆艇'),WGRD], '原版LCU1610与1700并非相同船体；工坊是否1700新网格未确认')
add('US',144,'LAVC2','local',[WGRD])
add('US',148,'FMTV','found',[sk('47c27da17c2a4c3da668d9b0014e7af6')])
add('US',[149,150,151],'HEMTT/PLS族','edit',[WGRD,sk('d1a986c5d7f34d9eb027e612502c4874')], 'PLS并非直接HEMTT换数据；车轴/勾臂需改，M978油罐有完整模型')
add('US',152,'MTVR','found',[sk('9e16d468f7fa416a8e44732a39aaefe7')])
add('US',153,'M992A3','edit',[WARNO], '本地M992A2_supply_US已核对；A3行走部分与舱体差异需改')
add('US',154,'LVSR','gap',[source('https://sketchfab.com/3d-models/oshkosh-lvsr-military-recovery-heavy-truck-0f53c591ad2f4ab98be7a0bbee1eac24','LVSR仅展示页','none','未确认免费下载')], '不能将HEMTT不同底盘直接视为完整LVSR')
add('US',[160,161,185],'C130J特种/灭火族','edit',[SPBASE,source('https://sketchfab.com/3d-models/5acfb2eb4f204f51ab418856c116b68e','C130免费机体候选','unknown')], 'J型六叶桨、MC/HC传感器、加油管与MAFFS喷口需补；MAFFS主系统在机内')
add('US',166,'OA1K/AT802','edit',[source('https://www.rikoooo.com/downloads/viewdownload/51/942','AT802完整免费FSX包','permission')], '基础机体可得；装甲、双座轮廓、传感器、武器挂架需改')
add('US',167,'EA37B/G550','edit',[source('https://flyawaysimulation.com/downloads/files/6266/fsx-gulfstream-g550/','G550完整免费FSX模型','permission')], '基础机体可得，EA37B大型任务整流罩/天线需改；不能称整机已解决')
add('US',168,'RC135V/W','found',[ws(3808882954,'SeaPower RC135V/W RivetJoint')])
add('US',169,'E11A','found',[source('https://flightsim.to/addon/35553/bombardier-global-6000-e-11a','Global6000/E11A完整免费MSFS包','permission','作者有前次转换许可，但该许可不自动延伸到本项目')])
add('US',170,'E7A','found',[sk('4fe7519b19324d0bb4817dda7581afb2'),ws(3601611936,'SeaPower E7 Wedgetail')])
add('US',171,'E2D','found',[sk('0082cf8f15044cfd80ebd4e11b96789d'),USNAV])
add('US',172,'LRHW完整TEL','gap',[source('https://www.cgtrader.com/3d-models/military/rocketry/lrhw-missile-tel-unit-transport-mode','LRHW付费TEL','none')], 'HEMTT牵引车有基础，但双筒半挂发射平台需另造')
add('US',173,'MRC Typhon完整TEL','gap',[source('https://www.turbosquid.com/Search/3D-Models/typhon-missile','Typhon商业模型检索','none')], '不误计冷战海军Typhon SAM；MRC是不同陆基系统')
add('US',[174,175],'海军H60族','edit',[WGRD,USNAV,sk('bc3016ba639043b7b354544625c94348')], 'R/S任务整流罩、鼻部和起落架需区别')
add('US',176,'P8A','found',[sk('3fc134024b69403bb5df5ab3aff48919'),USNAV])
add('US',178,'RQ20Puma','gap',[source('https://www.turbosquid.com/3d-models/3d-model-puma-rq20a-drone/957727','RQ20A付费模型','none')])
add('US',179,'ScanEagle','gap',[source('https://ihsanullah.gumroad.com/l/asjAr','ScanEagle收费模型','none')])
add('US',[180,181],'通用FPV','edit',[sk('df640a20c2af49a6af7c371b2d49d51f')], '与中国共用，自制弹头/线轴。未采用WarThunder提取版')
add('US',182,'Switchblade300','found',[sk('bf562440e41147d6846625815e9ee829')])
add('US',183,'Switchblade600','found',[sk('5b109fd4df99487fa15d9e8ef00a0906')])
add('US',184,'TLSBCT','edit',[sk('aa78a52f397642d19ad3a854200c9025')], '只确认Stryker基础机体，电子战天线及高车顶需制作；尚未定选哪种底盘')

# Infantry use the game's soldiers and weapons at its existing visual scale.
# This says nothing about whether a modern QBZ191/Javelin prop has been authored.
for n in countries:
    rest = [(i,u) for i,u in enumerate(countries[n]) if u['id'] not in covered]
    infantry = [i for i,u in rest if u['class'].startswith('INF') or (u['class']=='COMMAND' and u['domain']=='infantry')]
    # Command squads have ground domain in the current schema.
    infantry += [i for i,u in rest if u['name'] in ('合成旅指挥组','营指挥组') and i not in infantry]
    if infantry: add(n,infantry,'步兵/工兵/指挥组/FPV操作组','local',[WGRD], '复用原版骨骼和人形；现代单兵道具精确外观不随此项自动通过')
    fob = [i for i,u in rest if 'FOB' in u['name']]
    if fob:add(n,fob,'FOB','local',[WGRD])
missing=[u['name'] for us in countries.values() for u in us if u['id'] not in covered]
assert not missing,missing
assert len(covered)==339, 'roster changed: redo index mappings'

# User subsequently opened War Thunder as an extraction candidate. Only inspect
# filename metadata. Do not turn configuration hits into successful extraction.
wt_inventory = json.loads((OUT/'warthunder_local_inventory.json').read_text(encoding='utf-8')) if (OUT/'warthunder_local_inventory.json').exists() else {'files':[]}
WT_MATCHES = {
 'ZTZ-99族':r'cn_ztz_99', 'ZTZ-96族':r'cn_ztz_96', 'ZTQ-15':r'cn_vt_5',
 'ZTL-11':r'cn_ztl_11', 'ZBD-04族':r'cn_zbd_04', 'ZSL-92族':r'cn_zsl_92',
 'PLZ-05族':r'cn_plz_05', 'HQ-17族':r'cn_hq_17', 'HQ-11':r'cn_hq_11',
 'PGZ-09':r'cn_pgz_09', 'PGZ-04A':r'cn_pgz_04a', '625E':r'cn_pgz_625_fb10',
 'AFT-09':r'cn_hj_9', 'GJ-2/Wing Loong II':r'cn_wing_loong',
 'Type 052D':r'cn_destroyer_type052d', 'Type 054A':r'cn_frigate_type054a',
 'M1 Abrams传统炮塔族':r'usa_m1a[12]', 'Bradley族':r'usa_m[23]a[234].*?(?:bradley)?\.grp',
}
for f in families:
    pattern=WT_MATCHES.get(f['family'])
    matches=[x for x in wt_inventory['files'] if pattern and re.search(pattern,x['path'],re.I)]
    if matches:
        f['warthunder_local_groups']=matches
        f['sources'].append(dict(WT))
        # Earlier selected source remains the preferred distribution route.
        # A paid-game candidate never overrides a compatible licence/base ref.

def family_summary(rows):
    return dict(families=len(rows),cards=sum(len(x['cards']) for x in rows),
                status_families=dict(Counter(x['status'] for x in rows)),
                status_cards=dict(Counter(s for x in rows for s in [x['status']]*len(x['cards']))),
                redistribution_families=dict(Counter(x['redistribution'] for x in rows)),
                redistribution_cards=dict(Counter(s for x in rows for s in [x['redistribution']]*len(x['cards']))))

result = dict(schema=1, checked_date='2026-12-11', scope='CHI_US_current_roster',
              distribution='public_noncommercial_mod', definitions=STATUS, rights_definitions=RIGHTS,
              methodology='Full body / recognisable same family counted; generic placeholders are not evidence. Local retail donor IDs are not model matches. No asset downloads, imports or in-game tests.',
              summary={n:family_summary([x for x in families if x['country']==n]) for n in countries},
              platforms=families)
(OUT/'platform_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result['summary'],ensure_ascii=False,indent=2))

# Payload definitions are not one mesh each. Ammunition damage variants,
# datalink clones and host-specific definitions share the same visual family.
weapon_ids = {s['weapon_id'] for u in draft['units'] if u['country'] in countries
              for l in u['loadouts'] for s in l['slots']}
payloads = {}
def payload_key(w):
    name = w['name']
    # Explicit visual targets, before generic role labels.
    checks = [
        ('CM-502KG','CM502KG'),('HJ-12','HJ12'),('AKD-10','AKD10'),
        ('HJ-10','HJ10'),('HJ-9','HJ9'),('Javelin','Javelin'),('AGM-179','JAGM'),
        ('AGM-114','Hellfire'),('TOW-2','TOW'),('PL-17','PL17'),('PL-15','PL15'),
        ('PL-10','PL10'),('AIM-260','AIM260'),('AIM-120','AMRAAM'),('AIM-9','Sidewinder'),
        ('AGM-88','HARM'),('YJ-91','YJ91'),('YJ-83K','YJ83'),('YJ-18/YJ-83','YJ18_83'),
        ('Harpoon','Harpoon'),('NSM','NSM'),('DF-17','DF17'),('CJ-1000','CJ1000'),
        ('LRHW','LRHW'),('CJ巡航弹 / CJ-100重型','CJ100'),
        ('Tomahawk/PrSM','Tomahawk_PrSM'),('CJ巡航弹','CJ10_20'),('常规巡航对地弹','CRUISE_UNSPECIFIED'),
        ('HQ-12','HQ12'),('HQ-6A','HQ6'),('HHQ-9B/16','HHQ9_16'),('HQ-16','HQ16'),
        ('HQ-9','HQ9'),('S-400','S400'),('S-300','S300'),('HQ-17','HQ17'),
        ('HQ-7','HQ7'),('HQ-11','HQ11'),('625E弹炮合一防空车 近程','FB10'),('PGZ-04A 近程','QW'),
        ('Patriot PAC-3','PAC3'),('MIM-104','PAC2'),('NASAMS','AMRAAM'),
        ('Stinger','Stinger'),('Avenger 近程','Stinger'),('Sgt Stout 近程','Stinger'),
        ('JLTV防空型 近程','Stinger'),('Stryker反无人机型 近程','Stinger'),
        ('M-SHORAD增量改进型 近程','Stinger'),('HN-6/FN-6','FN6'),
        ('IFPC Enduring Shield','AIM9X_IFPC'),('SM-2/6','SM2_6'),
        ('PGZ-09 近程','UNDEFINED_PGZ09'),('C-RAM 近程','UNDEFINED_CRAM'),
        ('FPV','FPV_PAYLOAD'),('巡飞反装甲载荷','LOITER_PAYLOAD'),
        ('灭火载荷','WATER'),('清障工具','ENGINEER'),('照明/压制弹','FLARE'),
        ('精确制导航弹','PGB'),('通用航弹','BOMB'),('反装甲集束航弹','CLUSTER_BOMB'),
        ('反装甲集束火箭','CLUSTER_ROCKET'),('烟弹','SMOKE'),('筛烟','SMOKE'),
        ('榴霰弹','CANISTER'),('空爆弹','AIRBURST'),('火箭弹','UNGUIDED_ROCKET'),
        ('迫击炮榴弹','MORTAR'),('自行炮榴弹','ARTILLERY'),('舰炮','NAVAL_GUN'),
        ('CIWS','CIWS'),('高炮','AUTOCANNON'),('机炮','AUTOCANNON'),
        ('步枪','SMALLARMS'),('机枪','SMALLARMS'),('M2 12.7mm','SMALLARMS'),
        ('M61A1','AUTOCANNON'),('榴弹发射器','GRENADE'),
        ('反坦克火箭','INF_ROCKET'),(' AP','GUN_AP'),(' HE','GUN_HE')]
    for token,key in checks:
        if token in name:return key
    if name.startswith('20/30mm'):return 'AUTOCANNON'
    if name.endswith('AP'):return 'GUN_AP'
    if name.endswith('HE'):return 'GUN_HE'
    raise AssertionError('unclassified weapon: '+name)

PAYLOAD_SOURCES = {
 'CM502KG': ('found', [WT,source('https://github.com/gszabi99/War-Thunder-Datamine/blob/master/aces.vromfs.bin_u/gamedata/weapons/rocketguns/cn_cm_502kg_he.blkx','WarThunder CM502KG公开资源定义','permission')], '加入WarThunder资源池后可列提取候选；尚未实际提取/转换，不能随免费Mod直接分发'),
 'HJ12': ('gap', [], '免费HJ10导弹集合不能算HJ12；单兵发射筒与弹体均待制作/授权'),
 'AKD10': ('found', [WT,source('https://github.com/gszabi99/War-Thunder-Datamine/blob/master/aces.vromfs.bin_u/gamedata/weapons/rocketguns/cn_akd_10.blkx','WarThunder AKD10资源定义','permission')], '已确认资源定义；独立网格的提取/转换尚未执行'),
 'HJ10': ('found', [sk('d203b678424a43568703bf85ba680f47')], '集合明确列有HJ10；BY-NC-SA需同许可分享改作部分'),
 'Javelin': ('found', [source('https://sketchfab.com/3d-models/39b071dbbcbc4a5e9ca1646527b940ef','GoldbergR Javelin弹体','conditional','API确认可下载，CC BY')], '弹体免费，不自动包含全部单兵瞄具/发射筒'),
 'JAGM': ('edit', [WGRD], 'Hellfire同族外形供体；需改导引头，未冒充精确JAGM'),
 'PL17': ('found', [sk('753a377c02fe403e9df3e03a80db514a')], '前瞻弹体公开外形重构'),
 'PL15': ('found', [sk('c8b62e216f524291bce050945fba4bc2')], ''),
 'PL10': ('found', [sk('6e443abd23724e8eb5e034a6eacdc6d0')], ''),
 'AIM260': ('found', [sk('383be01da9de44e2a910ae7091ce53df')], '概念外形，非真实生产外形保证'),
 'NSM': ('lead', [source('https://www.modelshipworld.com/topic/151-rcn-type-26-frigate-by-navyshooter-1144-3d-print-display-and-rc-version/','作者发布NSM免费STL的记录','unknown')], '存在免费打印线索，需落实源页面许可及完整弹体；不采用同名V1 NSM模糊搜索项'),
 'DF17': ('found', [sk('fd705f99e66d4c3993dbbe7045671ac6')], '仅弹体；不自动解决TEL'),
 'CJ1000': ('gap', [], 'TEL打印套件不等于已经有飞行中CJ1000导弹网格'),
 'CJ100': ('gap', [], 'CJ10模型不是DF/CJ100同型导弹'),
 'LRHW': ('gap', [], '目前无已确认免费AUR/C-HGB同型弹体；有牵引车不算弹体来源'),
 'Tomahawk_PrSM': ('edit', [SPBASE,source('https://sketchfab.com/3d-models/75065b2372e04c5a8c7266730c84e5be','PrSM免费低模','conditional','Sketchfab API确认可下载，CC BY')], 'Tomahawk与PrSM需拆为两种可见弹体；已找到各自来源，不把此复合名称当一种武器'),
 'CJ10_20': ('lead', [CH,PLAAF], '包说明有巡航武器；不同平台条目并未精确指定CJ10/CJ20具体弹体，需定型与回读'),
 'CRUISE_UNSPECIFIED': ('undefined', [], '通用巡航方案未选择具体弹体，不能据数据链标签推断模型'),
 'HQ12': ('gap', [], '未确认KS1/HQ12独立免费弹体；整车商用模型不算免费'),
 'HQ16': ('found', [PLAN], '舰载弹体可作为地面版几何供体，许可证仍需获得作者同意'),
 'HHQ9_16': ('found', [PLAN], '复合名称须拆清HHQ9和HHQ16，页面宣称包含原创建模弹药'),
 'HQ9': ('lead', [CH,PLAN], 'HQ9TEL模型不等于独立弹体；包内弹药列表/网格需回读'),
 'HQ11': ('lead', [sk('4ed5556d3ea64463b9a8b4483e9a6059')], '整车提取模型不自动证明含独立导弹，且有WarThunder权利链问题'),
 'FB10': ('lead', [CH], 'PGL625包弹药需核对独立FB10网格与许可'),
 'FN6': ('lead', [], '原版HN5/QW1仅作尺度参考；FN6发射筒/弹体独立网格未确认'),
 'QW': ('edit', [WGRD], '原版QW1/TY90外形尺度供体；需确定到底使用何型导弹'),
 'AIM9X_IFPC': ('edit', [WGRD], '弹体可由AIM9同族改，发射车单独统计'),
 'YJ91': ('edit', [WGRD], '原版Kh31同族；反辐射导引头细节需改'),
 'YJ83': ('found', [PLAN,PLAAF], '舰载/空射助推器不同，必须区别；需授权及回读'),
 'YJ18_83': ('found', [PLAN], '复合条目应明确选YJ18还是YJ83，两个弹体不能混称'),
 'SM2_6': ('edit', [SPBASE,USSHIP], 'SM2可得；SM6不同助推器及外形需核对，跨游戏转用须许可'),
 'UNDEFINED_PGZ09': ('undefined', [], 'PGZ09近程拦截弹为数值草案自动生成项，未指定实际发射器/导弹型号'),
 'UNDEFINED_CRAM': ('undefined', [], 'C-RAM近程拦截弹为草案自动生成项；不能据此虚构一枚真实导弹'),
}
INTEGRATED = {'GUN_AP','GUN_HE','AUTOCANNON','SMALLARMS','NAVAL_GUN','CIWS','GRENADE','INF_ROCKET',
              'MORTAR','ARTILLERY','UNGUIDED_ROCKET','CLUSTER_ROCKET','SMOKE','AIRBURST','CANISTER',
              'FLARE','WATER','ENGINEER','FPV_PAYLOAD','LOITER_PAYLOAD'}
for w in draft['weapons']:
    if w['id'] not in weapon_ids:continue
    key=payload_key(w)
    if key not in payloads:
        status,sources,note = PAYLOAD_SOURCES.get(key,('local',[WGRD], '原版同类可见弹体/效果供体，挂载与引信变化不另算独立模型'))
        if key in INTEGRATED:
            status='integrated';note='复用原版弹道、粒子或平台武器几何；不是每条数值定义都新增一个弹体网格。现代单兵道具精确外形另核。'
        payloads[key]=dict(family=key,status=status,sources=sources,note=note,weapons=[])
    payloads[key]['weapons'].append(dict(id=w['id'],name=w['name']))
assert sum(len(x['weapons']) for x in payloads.values())==215
payload_result=dict(checked_date='2026-12-11',definition_count=len(weapon_ids),visual_family_count=len(payloads),
                    status_families=dict(Counter(x['status'] for x in payloads.values())),
                    status_definitions=dict(Counter(s for x in payloads.values() for s in [x['status']]*len(x['weapons']))),
                    payloads=list(payloads.values()))
(OUT/'payload_audit.json').write_text(json.dumps(payload_result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Payloads:',json.dumps({k:v for k,v in payload_result.items() if k!='payloads'},ensure_ascii=False))

if __name__=='__main__':
    print('Missing complete model families:')
    for n in countries:
        print(n, ', '.join(x['family'] for x in families if x['country']==n and x['status']=='gap'))

def links(sources):
    return '<br>'.join('['+s['title'].replace('|','/')+']('+s['url']+')' for s in sources) or '—'

def write_report():
    qs=len(sf_search['queries'])
    ws_count=len(json.loads((OUT/'workshop_search.json').read_text(encoding='utf-8'))['queries'])
    lines=['# 中美装备、载荷模型来源核查', '', '核查日期：2026-12-11。分发目标：免费、非商业、公开分发的红龙Mod。', '',
        '本轮覆盖现有中国152张、美国187张，共339张兵牌；对应215条武器定义。按机体族归并为183个国家内模型需求组；215条武器定义归并为71个视觉/效果组，其中20组沿用炮弹、曳光、烟火等效果或平台内置武器，并不需要每条数据新增网格。步兵任务卡复用原版人形，不要求为每个班组制作一个新士兵。', '',
        '## 装备来源核查', '',
        '本轮暂未找到完整同型或可辨认同族机体来源的有31族，影响33张兵牌：中国22族/24张，美国9族/9张。另外10族/15张只有待核实线索，5族/5张尚未冻结目标构型。这里的“未找到”是本轮公开检索的结果，不是证明互联网上绝不存在。', '',
        '| 状态 | 中国：族/兵牌 | 美国：族/兵牌 | 合计：族/兵牌 |', '|---|---:|---:|---:|']
    for status in STATUS:
        counts=[(sum(f['country']==n and f['status']==status for f in families),sum(len(f['cards']) for f in families if f['country']==n and f['status']==status)) for n in countries]
        lines.append('|'+STATUS[status]+'|'+'|'.join(f'{a}/{b}' for a,b in counts)+f'|{sum(x[0] for x in counts)}/{sum(x[1] for x in counts)}|')
    lines += ['', '“同族/部件改造”已单列，不等于现成精确同型模型。比如F15SE垂尾/保形武器舱、EA37B任务整流罩、Z8L宽体机身、M992A3行走部分等仍有建模工作。新底盘配新炮塔的整车不能因为已有一辆相近坦克就自动标为已解决。', '',
              '### 暂未找到完整来源的31族', '', '| 国家 | 机体需求 | 影响兵牌 | 现有线索与排除原因 |', '|---|---|---:|---|']
    for f in families:
        if f['status']=='gap':
            lines.append('|'+('中国' if f['country']=='CHI' else '美国')+'|'+f['family']+'|'+str(len(f['cards']))+'|'+f['note']+' '+links(f['sources'])+'|')
    lines += ['', '### 只找到线索的10族', '', '| 国家 | 需求 | 待确认内容 | 来源 |', '|---|---|---|---|']
    for f in families:
        if f['status']=='lead':lines.append('|'+f['country']+'|'+f['family']+'|'+f['note']+'|'+links(f['sources'])+'|')
    lines += ['', '### 构型未定的5族', '', '| 国家 | 需求 | 原因 |', '|---|---|---|']
    for f in families:
        if f['status']=='undefined':lines.append('|'+f['country']+'|'+f['family']+'|'+f['note']+'|')
    lines += ['', '## 载荷来源核查', '',
        '加入War Thunder资源池后，CM502KG与AKD10有游戏资源定义可作为提取候选；尚未实际提取、转换或在红龙实战验证。其余仍缺已确认同型弹体来源的有5型：HJ12、HQ12/KS1、CJ100、CJ1000、LRHW/AUR。共影响6条武器定义（HJ12含数据链克隆）；载荷与平台分开计数，不把同一导弹的攻顶/数据链版本重复算模型。', '',
        '| 载荷视觉/效果组状态 | 组数 | 武器定义数 |', '|---|---:|---:|']
    for status,count in payload_result['status_families'].items():lines.append(f"|{status}|{count}|{payload_result['status_definitions'][status]}|")
    lines += ['', '5型弹体缺口是“要求同型可见网格”的结果，不阻止用现有弹体做内部数值验证。数值设计中Tomahawk/PrSM、YJ18/YJ83、HHQ9/16是复合方案名称，需在模型生产前拆清。PGZ09/C-RAM自动生成的“近程拦截弹”尚未选定真实发射器/弹种，不虚构一个现实模型去凑数。', '',
        '## 免费公开分发的版权核查', '',
        '在137族已有来源或可用同族改造方案中，67族（中国40、美国27；涉及103张兵牌）的分发权仍需处理。它们是模型存在但许可/权利链未解决的项目，不能加进31族“没有模型”的数字，也不能当作已经可以打包发布。剩余70族只是原版引用路线或许可文本兼容候选，不等于已完成全部资产清权、外观检查和游戏验证。', '',
        '| 可见来源已存在的项目 | 中国族数 | 美国族数 | 合计 |', '|---|---:|---:|---:|',
        '| 须另获许可、权利链待核、许可不清 |40|27|67|',
        '| 原版引用路线或许可文本兼容候选 |21|49|70|', '',
        '- CC0、CC BY、CC BY-NC：按许可文本可作为此免费分发目标的候选；BY/NC需保留作者、来源、许可链接、修改说明，NC还须保持非商业用途。',
        '- CC BY-SA / BY-NC-SA：改作部分应满足相同方式共享条款；不据此要求把不相关原版游戏素材改为CC许可。',
        '- 含ND：单纯换文件格式不必然构成演绎，但本项目通常需要减面、重做UV、改贴图、拆部件；这类改作公开分发不按普通开放许可直接通过。',
        '- Freeware、免费订阅、个人使用、Royalty-free都不自动等于允许修改后随Mod公开分发。Free Standard需按其完整文本和具体发布方式再核，不当作CC0。',
        '- 上传页即使标CC BY，描述承认来自商业游戏、不是本人模型、只做换皮的，仍记权利链待核；不把提取上传者视为当然拥有原模型再授权权利。', '',
        '依据：[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.zh-hans)、[CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/deed.zh-hans)、[CC ShareAlike兼容许可](https://creativecommons.org/compatible-licenses/)、[Sketchfab许可](https://sketchfab.com/licenses)。', '',
        '### 直接影响本项目的版权结论', '',
        '- Sea Power的[US Naval Aviation](https://steamcommunity.com/sharedfiles/filedetails/?id=3737267013)及[Modern US Navy](https://steamcommunity.com/sharedfiles/filedetails/?id=3390330875)页面明确要求在提取、转换、修改、跨游戏使用和转发前取得许可；免费Mod没有自动豁免。Modern PLAN的作者回复也明确将模型转发授权单独处理。',
        '- [Currenthill](https://www.currenthill.com/)免费DCS包解决了若干技术来源问题，但作者要求转发前获许可。因此PCL181、PHL11/16、PLZ07等可列资源候选，不能直接列为可随包发布。',
        '- [Gaijin现行条款](https://legal.gaijin.net/termsofservice)的EULA附录2第3.2.1和3.2.2分别限制向第三方分发游戏部分、修改/演绎/逆向。拥有War Thunder及免费分发意图不构成本项目的独立跨游戏授权。当前只做文件名与公开定义核对，没有执行提取。',
        '- AbramsX的[免费模型](https://sketchfab.com/3d-models/fdb2768681f4454d850f2a554e7cf249)字段为CC BY-NC，符合此用途的许可方向，需留署名/修改记录；项目既有ZTQ15等商业游戏提取件则仍待原权利人许可。已在本机导入不等于已取得公开分发许可。',
        '- XM30 Powell为虚构构型且含ND；不能同时视作真实选定量产型和可自由修改的模型。Z21 Brave Typhoon同样为虚构布局，与现实名称不能直接等同。', '',
        '## War Thunder补查', '',
        f'本地检查了{len(wt_inventory["files"])}个GRP文件名/大小，18个名录机体族命中相关包名。比如ZTZ96/99、ZBD04/04A、PGZ04A/09、HQ11/17、625、ZTL11、052D/054A及M1/M2/M3现代改型。命中包名只是资源存在性证据，不是已经成功解包/转换。公开datamine递归目录有截断，负面结论不单独依赖该目录；本地安装版本与网上最新/开发版本也不混称同一版本。', '',
        'VN20已有官方未来更新预告，但本轮本地包名和公开定义未确认可取得网格，暂保留来源缺口，并记录预告链接以便后续复核。', '',
        '## 检索口径与验证范围', '',
        f'- Sketchfab公开API：保存了{qs}条带downloadable=true的查询（多数每条前5项，补查部分前12项），人工排除同名无关项；另逐项回查80个选定模型的许可、作者、来源说明。它不是全站穷举。',
        f'- Steam公开工坊：{ws_count}条WARNO/SeaPower查询，配合具体条目和其他游戏候选页面核对。搜索结果不自动当作模型存在证据；只改数据、任务合集、换皮、虚构拼模分别记录。未订阅或下载工坊。',
        '- 补查Thingiverse、MakerWorld、Makeronline、Cults、CGTrader、TurboSquid、Free3D、CG模型网、DCS作者站及Flight Simulator免费机体包。实体打印成品、付费格式转换、只供展示、会员仿真库不算免费模型下载。',
        '- 本地只读核对红龙131544单位名录、WARNO base.zip外观定义与官方示例目录、SeaPower原版配置名、WarThunder GRP文件名。没有修改任何游戏/加载器，没有下载或保存第三方网格、贴图，没有注入或启动游戏。',
        '- 验证：339个兵牌ID全部覆盖且不重复；215个实际引用武器ID全部覆盖且不重复。游戏内显性数值及现有装备列表均未改动。本轮结果属于离线来源核查，不是提取成功或实战验证。', '',
        '## 完整机体对照', '', '| 国家 | 模型族 | 兵牌 | 来源状态 | 分发许可状态 | 来源 | 改造/核对内容 |', '|---|---|---|---|---|---|---|']
    for f in families:
        lines.append('|'+f['country']+'|'+f['family']+'|'+'、'.join(u['name'] for u in f['cards'])+'|'+STATUS[f['status']]+'|'+RIGHTS[f['redistribution']]+'|'+links(f['sources'])+'|'+f['note']+'|')
    lines += ['', '## 完整载荷对照', '', '| 视觉组 | 武器定义数 | 状态 | 对应载荷名称 | 来源 | 核对内容 |', '|---|---:|---|---|---|---|']
    for f in payloads.values():
        names=list(dict.fromkeys(w['name'] for w in f['weapons']))
        lines.append('|'+f['family']+'|'+str(len(f['weapons']))+'|'+f['status']+'|'+'、'.join(names)+'|'+links(f['sources'])+'|'+f['note']+'|')
    (ROOT/'MODEL_SOURCE_AUDIT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

write_report()
