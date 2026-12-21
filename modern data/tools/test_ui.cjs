/* 在内存中运行实际前端函数，覆盖派生标签与compare差异筛选。 */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const elements=new Map();
const element=id=>{if(!elements.has(id))elements.set(id,{checked:false,innerHTML:'',textContent:'',value:'',classList:{toggle(){}},addEventListener(){}});return elements.get(id);};
const context={document:{querySelector:element,querySelectorAll:()=>[],addEventListener(){}},window:{addEventListener(){}},structuredClone,console};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(root,'brainstorm/web/ratings.js'),'utf8'),context);
vm.runInContext(fs.readFileSync(path.join(root,'brainstorm/web/app.js'),'utf8').replace(/start\(\);\s*$/,''),context);
context.fixture=JSON.parse(fs.readFileSync(path.join(root,'data/brainstorm_2030.json'),'utf8'));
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
 renderCompare();compareLoads[compareIds[0]]=1;renderCompare();
`,context);
assert(element('#compareBody').innerHTML.includes('直攻反坦克'));
vm.runInContext(`
 meta={unit:Object.keys(doc.units[0].fields).map(key=>({key,label:key}))};
 doc.units.forEach(syncUnit);
 for(const side of ['CHI','US','TW']){
  country=side;category='ALL';$('#search').value='';renderList();
  const expected=side==='TW'?77:154;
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
console.log('PASS: 侦察图标动态阈值、烟雾库存标签、电子战车辆分类、战役编号搜索、跨国compare、只看差异与替代挂载切换');
