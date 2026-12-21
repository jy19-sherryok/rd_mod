"""Export a reviewable campaign-to-tactical index. Never writes to the game."""
import csv,json
from weapon_targets.strait import ART,UNIFORM,DRAFT,ROOT,PAWNS,PLAN,cards,US_VISUAL,APSEditor
OUT=ROOT/'compaign/story'
CLOTHES={'TARM':'陆战队 90 + 白钢盔','TLIT':'轻步兵 90 + 军帽','UMAR':'海军陆战队','UARM':'陆军重装','USOF':'特战','ULIT':'侦察 / 轻装'}
def register():
    names={row['编号']:row['单位名称'] for row in csv.DictReader((OUT/'equipment.csv').open(encoding='utf-8-sig'))}
    draft=json.loads(DRAFT.read_bytes())
    roles={v['id']:v['name']for u in draft['units']for v in u['loadouts']}
    db=APSEditor((ROOT/'development/build/weapon-targets/before-smoke.ndfbin').read_bytes()).db
    with (OUT/'tactical_cards.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['单位编号','单位名称','组卡国别','组卡栏','游戏兵牌','任务','点数','组卡序号','模型来源','购买搭乘','弹药方案'])
        for idx,c in enumerate(cards(),1500):
            k=c['code']
            if k in UNIFORM:asset=CLOTHES[UNIFORM[k]]
            elif k in ART:asset=ART[k]
            elif k=='US181':asset='FPV FO'
            else:
                donor=US_VISUAL.get(k,c['donor'])
                asset='复用 '+str(donor)+' '+db.read(donor).get('AliasName',db.read(donor).get('ClassNameForDebug',''))
            w.writerow([k,names[k],c['nation'],c['branch'],c['name'],roles[c['id']],c['price'],idx,asset,
                        ' / '.join(c['rides']),' / '.join(dict.fromkeys(str(a[1])+'×'+a[4]for a in c['slots']))])
        for k in sorted(PAWNS):w.writerow([k,names[k],'US','仅战役','','','','','','',''])
if __name__=='__main__':register()
