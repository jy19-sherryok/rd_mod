/* 在内存中运行实际前端函数，覆盖派生标签与compare差异筛选。 */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const elements=new Map();
const element=id=>{if(!elements.has(id))elements.set(id,{checked:false,innerHTML:'',textContent:'',value:'',classList:{toggle(){}},addEventListener(){}});return elements.get(id);};
const context={document:{querySelector:element,querySelectorAll:()=>[],addEventListener(){}},window:{addEventListener(){}},structuredClone,console};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(root,'brainstorm/web/ratings.js'),'utf8'),context);
vm.runInContext(fs.readFileSync(path.join(root,'brainstorm/web/app.js'),'utf8').replace(/start\(\);\s*$/,''),context);
context.fixture=JSON.parse(fs.readFileSync(path.join(root,'data/brainstorm_0553.json'),'utf8'));
vm.runInContext('doc=fixture;maps();',context);
vm.runInContext(`
 for(const [key,v,expected] of [['optics',170,'Very Good'],['sea_optics',220,'Exceptional'],
  ['air_optics',150,'Good'],['air_optics',300,'Very Good'],['air_optics',900,'Exceptional'],
  ['stealth',1,'Poor'],['stealth',2.5,'Very Good'],['stealth',null,'N/A']]){
   if(ratings.grade(key,v)!==expected)throw Error('面板分级 '+key+' '+v);
 }
 const recon=doc.units.find(u=>u.id==='CHI_a9f3e16306');
 selected=recon.id;
 meta={unit:Object.keys(recon.fields).map(key=>({key,label:key}))};
 meta.unit.push({key:'spawn_altitude_m',label:'出生高度'});
 const testPlane=structuredClone(recon);
 delete testPlane.fields.spawn_altitude_m;
 if(!card(testPlane).includes('出生高度 · 随巡航'))throw Error('缺少出生高度');
 for(const [v,h] of [[undefined,700],[null,800],[0,0],[900,900],[null,800]]){
  testPlane.fields.altitude_m=v===undefined?700:800;
  testPlane.fields.spawn_altitude_m=v;
  if(unitField(testPlane,'spawn_altitude_m')!==h)throw Error('出生高度跟随或覆盖错误');
 }
 if(fixedWing({domain:'air',class:'FPV'})||fixedWing({domain:'land'}))throw Error('非固定翼');
 const view=card(recon);
 for(const key of ['altitude_m','spawn_altitude_m','ground_vision_m','air_vision_m','sea_vision_m']){
  if(!view.includes('data-key="'+key+'"'))throw Error('主资料卡缺字段 '+key);
 }
 if(!ratings.table(recon.fields).includes('固定翼敏捷'))throw Error('分级表');
`,context);
vm.runInContext(`
 const target=doc.units.find(u=>u.base_name==='TLS-BCT电子战车');
 target.fields.optics=170;syncUnit(target);if(!target.name.endsWith(' ⌖'))throw Error('170侦察阈值');
 target.fields.optics=120;syncUnit(target);if(target.name.endsWith(' ⌖'))throw Error('降低侦察值应移除图标');
 const smoke=target.abilities.find(a=>a.mechanism_id==='smoke_land');smoke.overrides.capacity=3;syncUnit(target);
 if(!target.tags.includes('主动烟雾 ×3')||target.active_smoke_count!==3)throw Error('烟雾数量未同步');
 if(target.branch!=='VHC'||!target.tags.includes('电子战'))throw Error('电战车辆分类');
 const payload=doc.units.find(u=>u.tags.includes('双向数据链'));
 if(!payload)throw Error('缺少数据链载荷');
 compareIds=[doc.units.find(u=>u.base_name==='M1A2').id,doc.units.find(u=>u.base_name==='T-90M').id];
 meta={unit:[{key:'hp',label:'生命'},{key:'armor_front',label:'正面装甲'}],weapon:[{key:'physical',label:'物理倍率'}]};
 renderCompare();
`,context);
const full=element('#compareBody').innerHTML;
assert(full.includes('M1A2')&&full.includes('T-90M')&&full.includes('正面装甲')&&full.includes('M256'));
assert(full.includes('data-compare-load=')&&full.includes('主动烟雾'));
element('#compareDifferences').checked=true;
vm.runInContext('renderCompare()',context);
const differences=element('#compareBody').innerHTML;
assert(!differences.includes('<th>生命</th>'));
assert(differences.includes('<th>正面装甲</th>'));
assert(differences.length<full.length);
vm.runInContext(`
 compareIds=[doc.units.find(u=>u.base_name==='F-16C Blk50').id];
 $('#compareDifferences').checked=false;
 renderCompare();compareLoads[compareIds[0]]=1;renderCompare();
`,context);
assert(element('#compareBody').innerHTML.includes('F-16C BLK 50 JDAM'));
assert(element('#compareBody').innerHTML.includes('GBU-12'));
vm.runInContext(`
 const library=weaponChoices();
 function findWeapon(name,type='',damage='',target=''){
   return library.filter(row=>weaponMatches(row,name.split(' ').map(weaponText),type,damage,target));
 }
 if(!findWeapon('aim－120d','空空导弹','HE','air').some(r=>r.w.id==='W_ST_AIM120D'))throw Error('型号搜索');
 if(findWeapon('AIM-120D','空空导弹','KE').length)throw Error('伤害筛选');
 if(findWeapon('缺少此武器').length)throw Error('空结果');
 if(!findWeapon('雄风三','反舰导弹','','ship').length)throw Error('反舰筛选');
 if(!findWeapon('M914','防空炮与近防炮').length)throw Error('机炮分类');
 const [borrow]=findWeapon('TW034 MK44','机炮与榴弹发射器','KE','ground');
 if(!borrow?.slot)throw Error('按装备编号和挂载别名搜索');
 const sample=structuredClone(doc.units.find(t=>t.campaign?.code==='US001').loadouts[0]);
 const prev=structuredClone(sample);
 useWeapon(sample,0,borrow);
 if(sample.slots[0].weapon_id!==borrow.w.id||sample.slots[0].display_name!==borrow.w.name||
    sample.slots[0].magazine!==sample.slots[1].magazine||sample.slots[0].overrides===borrow.slot.overrides||
    JSON.stringify(prev.magazines)!==JSON.stringify(sample.magazines))throw Error('共享弹仓或局部覆盖');
 useWeapon(sample,0,library[0]);
 if(sample.slots[0].display_name||Object.keys(sample.slots[0].overrides).length)throw Error('重新绑定保留了旧覆盖');
`,context);
vm.runInContext(`
 meta={unit:Object.keys(doc.units[0].fields).map(key=>({key,label:key}))};
 doc.units.forEach(syncUnit);
 for(const side of ['CHI','US','TW']){
  country=side;category='ALL';$('#search').value='';renderList();
  const expected=({TW:77,US:157,CHI:169})[side];
  if(($('#unitList').innerHTML.match(/data-unit=/g)||[]).length!==expected)throw Error('主表 '+side);
 }
 for(const [code,expect] of [['TW064','经国号'],['US-MLR12','NMESIS'],['AUX01','TYPE 071'],['H-6N','H-6N']]){
  country='';$('#search').value=code;renderList();
  if(!$('#unitList').innerHTML.includes(expect))throw Error('战役搜索 '+code);
 }
 for(const item of doc.units.filter(v=>v.campaign)){
  selected=item.id;loadoutIndex=0;
  if(!card(item).includes(item.campaign.code))throw Error('缺少编号 '+item.id);
 }
`,context);
vm.runInContext(`
 const close=(actual,expected)=>{if(!(Math.abs(actual-expected)<1e-8))throw Error(actual+' != '+expected);};
 close(factors([20,20],[18,20,0,0]).m,120/126);
 close(factors([10,20],[1,20,30,20,20]).m,120/142);
 const protectedUnit=factors([0],[20],true);
 close(protectedUnit.local,11/12);
 close(protectedUnit.vision,(11/12)**2);
 close(protectedUnit.link,(5/6)**2);
 close(protectedUnit.defence,47/48);
 close(protectedUnit.sead,23/24);
 close(factors([20],[],true).local,1.2);
 const unitByCode=code=>doc.units.find(u=>u.campaign?.code===code);
 const jet=unitByCode('CHI047'), nmesis=unitByCode('US094');
 const nsm=effective(nmesis.loadouts[0].slots[0]).fields;
 if(channel(nsm,nmesis)!=='none')throw Error('NSM 被动反舰弹');
 preview=true;
 close(previewRange(nsm,'ship',nmesis),nsm.ship_max_m);
 close(previewAccuracy(nsm,'accuracy',nmesis),nsm.accuracy);
 close(previewAccuracy({ew_role:'aam',accuracy:85},'accuracy',jet),90);
 close(previewAccuracy({ew_role:'aam',accuracy:95},'accuracy',jet),95);
 const pl15=jet.loadouts[0].slots.find(s=>s.full_salvo);
 const pl15Fields=effective(pl15).fields;
 const raptor=unitByCode('US043'),ztd=unitByCode('CHI009');
 const aim=raptor.loadouts[0].slots.find(s=>s.display_name.startsWith('AIM-120D'));
 const oldReference=reference;
 reference={damage_matrix:{'3:0':1,'3:1':1,'3:2':0.4,'3:3':0.3}};
 for(const slot of [aim,pl15]){
  const f=effective(slot).fields;
  close(f.physical,11);
  close(doc.weapons.find(w=>w.id===slot.weapon_id).fields.physical,11);
  const html=damagePreview(f);
  if(!html.includes('轻型<b>1 发')||!html.includes('中型<b>2 发')||!html.includes('重型<b>2 发')||!html.includes('六代/重轰<b>4 发'))throw Error('空战验算 '+html);
 }
 const topSam=doc.units.flatMap(u=>u.loadouts).flatMap(l=>l.slots).find(s=>s.display_name==='HQ-9B');
 const topHits=damagePreview(effective(topSam).fields);
 if(!topHits.includes('中型<b>1 发')||!topHits.includes('重型<b>2 发'))throw Error('顶级重防');
 reference=oldReference;
 if(!campaignInfo(ztd,ztd.loadouts[0]).includes('独立水速 45 km/h'))throw Error('水速');
 const launch=weaponEffects(pl15,pl15Fields,jet);
 const ordinary=weaponEffects({...pl15,full_salvo:false},pl15Fields,jet);
 if(!launch.includes('15,120')||!ordinary.includes('45,360')||ordinary.includes('Full Salvo'))throw Error('LINK 独立视野');
 preview=false;
 const heavy=structuredClone(unitByCode('US138'));
 close(protection(heavy).small,0.55);
 close(protection(heavy).hmg,0.75);
 const armor=heavy.abilities.find(a=>a.mechanism_id==='infantry_armor');
 armor.enabled=false;
 close(protection(heavy).small,1);
 close(protection(heavy).hmg,1);
 close(protection(unitByCode('CHI155')).small,0.1);
 close(protection(unitByCode('CHI155')).hmg,0.5);
`,context);
console.log('PASS: 分级、标签、搜索、Compare、挂载、预警与干扰叠加、圈内保护、NSM、命中上限、独立 LINK、步兵减伤');
