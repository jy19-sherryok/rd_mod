'use strict';
const $=s=>document.querySelector(s);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const clone=o=>structuredClone(o);
const cats={ALL:'全部装备',TNK:'坦克',VHC:'车辆与无人',SUP:'支援',AA:'防空',HEL:'直升机',AIR:'空军',NAV:'海军',REC:'侦察',AIRBORNE:'空降',INF:'步兵',LOG:'后勤指挥'};
const nations={CHI:'中国',US:'美国',TW:'台军',URSS:'俄罗斯',EUR:'欧洲',JKR:'日韩',NK:'朝鲜'};
const countryCodes={CHI:'CN',US:'US',TW:'TW',URSS:'RU',EUR:'EU',JKR:'JK',NK:'NK'};
let compareIds=[],compareLoads={};
let doc,initial,meta,reference,revision,token,selected,category='ALL',country='',tab='card',dirty=false,loadoutIndex=0,editApply=null,preview=false;
let weaponMap,mechanismMap;
function maps(){weaponMap=Object.fromEntries(doc.weapons.map(w=>[w.id,w]));mechanismMap=Object.fromEntries(doc.mechanisms.map(m=>[m.id,m]));}
function groundSquads(u){
 return Number(u.domain==='ground'&&!u.fields.squad_size&&u.fields.transport_capacity>0);
}
function rides(u,l=u.loadouts[0]){
 if(l.live_rides)return l.live_rides.join(' / ');
 return (u.recommended_transports||[]).map(id=>doc.units.find(v=>v.id===id)?.base_name||id).join(' / ');
}
function squadInfo(u,l){
 if(groundSquads(u))return '<p>地面运兵 · 1 班 · 不限班组人数</p>';
 if(!u.fields.squad_size)return '';
 const counts=['rookie','trained','hardened','veteran','elite'].map((k,i)=>{
  const n=u.fields['available_'+k];
  return n?['新兵','受训','熟练','老练','精英'][i]+' '+n:'';
 }).filter(Boolean);
 const vehicles=rides(u,l);
 return '<p>每卡 · '+esc(counts.join(' / '))+(vehicles?'<br>'+(l.live_rides?'可购载具':'推荐搭配')+' · '+esc(vehicles):'')+'</p>';
}
function syncUnit(u){
 if(groundSquads(u))u.transport_squads=1;
 else delete u.transport_squads;
 u.base_name=(u.base_name||u.name).replace(/\s*⌖$/u,'');u.recon=u.fields.optics>=170;u.name=u.base_name+(u.recon?' ⌖':'');
 const tags=u.infantry_role?[u.infantry_role]:[];u.active_smoke_count=0;
 for(const a of u.abilities.filter(a=>a.enabled)){const p={...mechanismMap[a.mechanism_id]?.parameters,...a.overrides},id=a.mechanism_id;if(id.startsWith('smoke_')){u.active_smoke_count=p.capacity;tags.push(`主动烟雾 ×${p.capacity}`);}else{const label={air_ew:'电子战',ground_ew:'电子战',awacs:'预警',fpv:u.class.startsWith('INF')?(p.variant==='recon'?'侦察FPV':'打击FPV'):'FPV',engineer:'工兵',illumination:'闪光照明',firefighter:'灭火'}[id];if(label)tags.push(label);if(['awacs','air_ew'].includes(id))tags.push((id==='awacs'?'AEW ':'EW ')+fmt(p.strength_pct)+'%');if(id==='infantry_armor')tags.push('步兵防护 '+fmt(p.level));}}
 for(const l of u.loadouts)for(const s of l.slots){const f={...weaponMap[s.weapon_id]?.fields,...s.overrides};if(f.datalink_enabled)tags.push('双向数据链');if(f.attack_profile?.includes('top'))tags.push('攻顶');const effect={smoke:'烟幕弹',incendiary:'燃烧',thermobaric:'温压',canister:'榴霰',airburst:'空爆',cluster:'集束',sensor_fuzed:'末敏'}[f.effect_kind];if(effect)tags.push(effect);}
 if(u.loadouts[0].features)tags.push(...u.loadouts[0].features);
 if(u.fields.command)tags.push('指挥');
 if(u.loadouts.some(l=>l.parallel_fire))tags.push('二三号并用');
 if(u.loadouts.some(l=>l.slots.some(s=>s.full_salvo)))tags.push('Full Salvo');
 u.tags=[...new Set(tags)];

}
function chips(tags){return tags.map(t=>`<span class="chip">${esc(t)}</span>`).join('');}
function current(){return doc.units.find(u=>u.id===selected);}
function changed(){dirty=true;$('#dirty').textContent='有未保存修改';$('#dirty').className='changed';$('#save').disabled=false;}
function toast(text,error=false){const t=$('#toast');t.textContent=text;t.className=error?'error':'';t.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>t.hidden=true,6000);}
async function post(path,payload){const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Brainstorm-Token':token},body:JSON.stringify(payload)});const data=await response.json();if(!response.ok)throw Error(data.error||'请求失败');return data;}
function fmt(v){if(v===null||v===undefined)return 'N/A';if(typeof v==='boolean')return v?'是':'否';return typeof v==='number'?Number(v.toFixed(3)).toLocaleString('en-US'):v;}
const activeLoad=u=>u.loadouts[loadoutIndex]||u.loadouts[0];
const fieldsFor=(u,l)=>({...u.fields,...l?.variant_fields});
function setFields(u,l,values){
 for(const [key,val] of Object.entries(values)){
  if(l.variant_fields && Object.hasOwn(l.variant_fields,key))l.variant_fields[key]=val;
  else u.fields[key]=val;
 }
 u.prototype=u.fields.prototype;
}
const params=(u,id)=>{
 const local=u.abilities.find(a=>a.enabled&&a.mechanism_id===id);
 return local?{...mechanismMap[id].parameters,...local.overrides}:null;
};
const network={aew:20,jammers:[0,0,0,0],protected:false};
function factors(aew,jammers,protectedHere=false){
 const j=[...jammers].sort((a,b)=>b-a).slice(0,4).reduce((sum,x,i)=>sum+x/[1,3,6,10][i],0);
 const m=(100+Math.max(0,...aew))/(100+j);
 const local=protectedHere&&m<1?(1+m)/2:m;
 const cfg=mechanismMap.spectrum.parameters;
 return {j,m,local,vision:local**cfg.vision_exponent,link:m**cfg.vision_exponent,
    aam:local,asm:local,sead:1+(local-1)*cfg.sead_share,defence:1+(local-1)*cfg.defence_share,none:1};
}
function environment(u,load=activeLoad(u)){
 const onSurface=load.ew_kind==null?['ground','sea'].includes(u.domain):[0,2].includes(load.ew_kind);
 return factors([network.aew],network.jammers,network.protected&&onSurface);
}
function channel(f,u){
 if(f.ew_role&&f.ew_role!=='auto')return f.ew_role;
 if(f.guidance==='ANTI_RADIATION')return 'sead';
 if(f.radar_asm)return 'asm';
 if(f.radar&&(f.air_max_m||f.helo_max_m))return fixedWing(u)?'aam':'defence';
 return 'none';
}
function affected(f,k,u){
 return ({aam:['air','helo'],defence:['air','helo'],asm:['ship'],sead:['ground','ship'],none:[]})[channel(f,u)].includes(k);
}
function previewRange(f,k,u=current()){
 const original=f[k+'_max_m'];
 return preview&&affected(f,k,u)?original*environment(u)[channel(f,u)]:original;
}
function previewAccuracy(f,key,u=current()){
 const base=f[key];
 if(!preview||base==null)return base;
 return Math.min(Math.max(base,mechanismMap.spectrum.parameters.accuracy_cap_pct),base*environment(u)[channel(f,u)]);
}
function protection(u){
 if(!u.fields.squad_size)return null;
 const p=params(u,'infantry_armor');
 const level=p?.level??0;
 return {level,small:1-level*(1-(p?.shield_small_arms??1)),hmg:1-level*(1-(p?.shield_hmg??1))};
}
function armorLine(u,l){
 const p=protection(u);
 if(!p)return '';
 const group=({heavy:'重装',special:'特战',shield:'武警盾牌'})[l.protection];
 return '<div class="armor-line"><b>'+esc(group||'步兵')+' · 防护 '+fmt(p.level)+'</b><span>枪弹 ×'+fmt(p.small)+'</span><span>重机枪 ×'+fmt(p.hmg)+'</span><span>高爆与直接压制不变</span>'+
  (l.parallel_fire?'<span>二、三号武器可并用</span>':'')+'</div>';
}
function ewPanel(u,l){
 const sources=[['awacs','AEW'],['air_ew','EW'],['ground_ew','局部保护']].map(([id,name])=>{
  const p=params(u,id);
  if(!p)return '';
  return name+' '+(id==='ground_ew'?fmt(p.radius_m)+' m'+(p.local_multiplier?' ×'+fmt(p.local_multiplier):''):fmt(p.strength_pct)+'%');
 }).filter(Boolean);
 const scan=l.ew_scan??fixedWing(u);
 const armed=l.slots.some(s=>channel(effective(s).fields,u)!=='none');
 if(!sources.length&&!armed&&!scan)return '';
 const m=environment(u,l);
 const input=(key,value,label)=>`<input type="number" min="0" max="100" step="any" data-spectrum="${key}" aria-label="${label}" value="${value}">`;
 const surface=[0,2].includes(l.ew_kind) || (l.ew_kind==null&&['ground','sea'].includes(u.domain));
 const stats=['敌方合计 '+fmt(m.j)+'%','净系数 '+fmt(m.m),...(m.m!==m.local?['圈内 '+fmt(m.local)]:[]),...(scan?['对空海侦察 ×'+fmt(m.vision)]:[])];
 return `<section class="spectrum">
  <div class="spectrum-line"><label><input type="checkbox" id="awacsPreview" ${preview?'checked':''}> 电磁环境预览</label>
  <strong>${esc(sources.join(' · '))}</strong><small>仅影响预览，编辑时仍使用基础值</small></div>
  ${preview?`<div class="spectrum-line"><label>己方最强预警 % ${input('aew',network.aew,'己方最强预警')}</label>
   <span>敌方干扰 %</span>${network.jammers.map((v,i)=>input(i,v,'敌方干扰 '+(i+1))).join('')}
   ${surface?`<label><input id="localEW" type="checkbox" ${network.protected?'checked':''}> 在友方保护圈内</label>`:''}
   <button data-action="reset-ew">清零</button></div>
   <div class="spectrum-line"><strong>${stats.join(' · ')}</strong><small>干扰从强到弱计入 100%、1/3、1/6、1/10。地面视野不变。</small></div>`:''}
 </section>`;
}
function weaponEffects(slot,f,u){
 const role=channel(f,u);
 const lines=[];
 if(slot.sam_tier)lines.push(({top:'顶级重防',advanced:'先进重防',standard:'普通重防',medium:'现代中程防空'})[slot.sam_tier]||'防空');
 if(slot.sead_tier==='top')lines.push('顶级 SEAD');
 if(role!=='none'){
  const name={aam:'雷达空空',defence:'雷达防空',asm:'雷达反舰',sead:'反辐射'}[role];
  lines.push(name+(preview?' ×'+fmt(environment(u)[role]):''));
 }
 if(slot.arc_deg&&role==='sead')lines.push('离轴 ±'+fmt(mechanismMap.spectrum.parameters.modern_sead_half_angle_deg)+'°');
 if(f.datalink_enabled && slot.live_tags?.includes('OWN_VISION')){
  const v=slot.observer?.air_vision_m, strength=slot.observer?.air_optics;
  const ratio=preview?environment(u).link:1;
  lines.push('LINK 独立视野'+(v?' · 对空 '+fmt(v*ratio)+' m':'')+(strength?' · 强度 '+fmt(strength*ratio):''));
 }
 if(slot.full_salvo&&role==='aam'&&f.datalink_enabled){
  lines.push('Full Salvo 上限 '+fmt(previewRange(f,'air',u)*mechanismMap.spectrum.parameters.full_salvo_range)+' m');
 }
 return lines.length?'<div class="weapon-effects">'+lines.map(esc).join('<br>')+'</div>':'';
}
function unitValue(key,v){
 if(v==null)return 'N/A';
 const u=current();
 const scan=preview&&(activeLoad(u).ew_scan??fixedWing(u));
 if(scan&&['air_vision_m','sea_vision_m'].includes(key))return fmt(v)+' → '+fmt(v*environment(u).vision)+' <small>m</small>';
 if(['optics','air_optics','sea_optics','stealth'].includes(key)){
  const boost=scan&&['air_optics','sea_optics'].includes(key);
  const value=boost?v*environment(u).vision:v;
  return (boost?fmt(v)+' → ':'')+fmt(value)+' <small>'+ratings.grade(key,value)+'</small>';
 }
 if(key.endsWith('_vision_m')||key==='altitude_m'||key==='spawn_altitude_m'||key==='turn_radius_m')return fmt(v)+' <small>m</small>';
 if(key==='year')return esc(v);
 if(key==='size_modifier')return fmt(v)+' <small>'+ratings.size(v)+'</small>';
 return esc(fmt(v));
}
function showRatings(u){
 const f=u.fields;
 $('#gradeSummary').textContent=[['地','optics'],['空','air_optics'],['海','sea_optics'],['隐蔽','stealth']]
  .map(([label,key])=>label+' '+ratings.grade(key,f[key])).join('   /   ');
 $('#gradeTable').innerHTML=ratings.table(f);
}
function valueHTML(kind,key,value,extra=''){return `<span class="value ${value==null?'na':''}" tabindex="0" role="button" title="双击或Enter编辑" data-edit="${kind}" data-key="${esc(key)}" ${extra}>${kind==='unit'?unitValue(key,value):esc(fmt(value))}</span>`;}
function fixedWing(u){return u.domain==='air'&&!['FPV','LOITERING'].includes(u.class);}
function unitField(u,key,l=activeLoad(u)){
 const f=fieldsFor(u,l);
 if(key!=='spawn_altitude_m')return f[key];
 return fixedWing(u)?(f.spawn_altitude_m??f.altitude_m):null;
}
function unitStat(spec,u){
 const inherit=spec.key==='spawn_altitude_m'&&u.fields[spec.key]==null;
 const label=spec.key==='transport_capacity'&&groundSquads(u)?'标称载员':spec.label;
 return `<div class="stat"><label>${esc(label)}${inherit?' · 随巡航':''}</label>${valueHTML('unit',spec.key,unitField(u,spec.key))}</div>`;}
function setAlias(slot,name){
 const value=name.trim();
 if(value)slot.display_name=value;
 else delete slot.display_name;
}
function renameWeapon(slot){
 const base=weaponMap[slot.weapon_id];
 const inherited=doc.units.flatMap(u=>u.loadouts).flatMap(l=>l.slots)
  .filter(s=>s.weapon_id===base.id&&!s.display_name).length;
 openEditor('更改武器名称',[
  {key:'alias',label:'当前挂载名称',kind:'text',placeholder:base.name,wide:true},
  {key:'library',label:'共享武器库名称',kind:'text',required:true,wide:true}
 ],{alias:slot.display_name||'',library:base.name},v=>{
  if(!v.library.trim())throw Error('武器库名称不能为空');
  base.name=v.library.trim();
  setAlias(slot,v.alias);
 },'当前挂载名称留空时跟随武器库。修改共享名称会更新所有未单独命名的挂载（目前 '+inherited+' 处），保留已有别名。');
}

const strikeKeys={strike_hp:'health',strike_speed_kmh:'speed_kmh',optics:'optical_strength'};
const airframeKeys={speed_kmh:'speed',drone_hp:'hp',cruise_height_m:'altitude_m'};
function isVehicle(u){return u?.domain==='ground'&&!u.fields?.squad_size&&!u.class.startsWith('INF');}
function fpvValues(u,overrides={}){
 const defaults=mechanismMap.fpv.parameters;
 const aircraft=u?.class==='FPV';
 const sample=aircraft?u:doc.units.find(v=>v.class==='FPV'&&v.country===u?.country)||doc.units.find(v=>v.class==='FPV');
 const fields=sample?.fields||{};
 const strike={...defaults.strike_variant,...overrides.strike_variant};
 const values={...defaults,...overrides};
 for(const spec of meta.fpv){
  const k=spec.key,unitKey=airframeKeys[k]||k;
  if(strikeKeys[k]&&values.variant!=='recon')values[k]=strike[strikeKeys[k]];
  if((aircraft||values[k]==null)&&fields[unitKey]!=null)values[k]=fields[unitKey];
  // The SCV has a private CN093, unlike the standalone FPV cards.
  if(u?.id==='CHI_4663457c10'&&k.startsWith('armor_')&&overrides[k]==null)values[k]=2;
 }
 if(isVehicle(u))values.move_breaks_control=false;
 return values;
}
function fpvSpecs(u,overrides){
 return meta.fpv.filter(s=>(u?.class!=='FPV'||s.group!=='操控')&&(overrides.variant!=='recon'||s.group!=='打击型'))
  .map(s=>({...s,section:s.group,required:s.kind==='number',disabled:s.key==='move_breaks_control'&&isVehicle(u)}));
}
function fpvSummary(u,overrides){
 const p=fpvValues(u,overrides);
 let section='';
 const label=p.variant==='recon'?'侦察 FPV · 无打击载荷':p.variant==='strike'?'打击 FPV':'';
 return '<strong>'+label+'</strong><div class="param-list fpv-list">'+fpvSpecs(u,overrides).map(s=>{
  const heading=section!==s.section?'<h4>'+esc(s.section)+'</h4>':'';
  section=s.section;
  const v=p[s.key],grade=ratings.grade(s.key,v);
  const suffix=grade==='N/A'?'':' · '+grade;
  return heading+'<div><span>'+esc(s.label)+'</span><b>'+esc(fmt(v))+' '+esc(s.unit+suffix)+'</b></div>';
 }).join('')+'</div>';
}
function editFPV(u,ability){
 const m=mechanismMap.fpv,adding=u&&!ability,aircraft=u?.class==='FPV';
 const old=ability?.overrides||{};
 if(adding&&u.infantry_role==='侦察')Object.assign(old,{variant:'recon',carried:2,optics:220,he:0,heat_ap:0,accuracy_pct:0});
 if(adding&&u.infantry_role==='专业飞手')Object.assign(old,{variant:'strike',carried:12});
 const values=fpvValues(u,old),specs=fpvSpecs(u,old);
 const title=!u?'FPV 默认参数':adding?'添加 FPV':aircraft?'FPV 机体参数':'编辑 FPV';
 const note=old.variant==='recon'?'本班携带侦察 FPV，只有侦察能力。':!u?'修改默认值会影响尚未单独设置的单位。':aircraft?'机体数据与本单位主要字段同步。':'只修改本单位携带的 FPV。缺失的机体数据优先参考同国 FPV 草案。打击型的生命和速度可单独设置。'+(isVehicle(u)?'车辆移动时仍可控制。':'');
 openEditor(title,specs,values,v=>{
  if(v.airborne_per_operator>v.carried)throw Error('同时在空上限不能超过携带数量');
  const target=u?clone(old):m.parameters;
  for(const [k,value] of Object.entries(v)){
   const unitKey=airframeKeys[k]||k;
   if(u&&!adding&&value===values[k]&&!(k==='move_breaks_control'&&isVehicle(u)))continue;
   if(aircraft&&Object.hasOwn(u.fields,unitKey)){
    if(k==='speed_kmh'&&u.fields.combat_speed===u.fields.speed)u.fields.combat_speed=value;
    u.fields[unitKey]=value;
    continue;
   }
   if(strikeKeys[k]&&old.variant!=='recon'){
    (target.strike_variant??={})[strikeKeys[k]]=value;
   }else target[k]=value;
  }
  if(!u){showMechanisms();return;}
  target.actor_role=aircraft?'controlled_drone':'operator';
  if(aircraft)target.can_launch=false;
  if(adding)u.abilities.push({mechanism_id:'fpv',enabled:true,overrides:target,status:'draft_attachment'});
  else ability.overrides=target;
 },note);
}
function effective(slot){const w=weaponMap[slot.weapon_id];return {...w,name:slot.display_name||w.name,fields:{...w.fields,...slot.overrides}};}
function renderCategories(){$('#categories').innerHTML=Object.entries(cats).map(([k,v])=>`<button class="cat ${k===category?'active':''}" data-cat="${k}">${v}<b>${k}</b></button>`).join('');}
// A physical weapon can appear more than once in the damage table. Keep
// each original slot (and its overrides) addressable, even for a third round.
const modeSelection=new WeakMap();
function gunGroups(l){
 const pools=new Map();
 l.slots.forEach((s,i)=>{
  const k=JSON.stringify([s.turret??null,s.magazine]);
  if(!pools.has(k))pools.set(k,[]);
  pools.get(k).push(i);
 });
 const groups=[];
 for(const ids of pools.values()){
  const types=ids.map(i=>effective(l.slots[i]).fields.damage_type);
  if(types.includes('HE')&&types.some(t=>t==='KE'||t==='HEAT')&&types.every(t=>['KE','HEAT','HE'].includes(t)))
   groups.push(ids);
  else for(const i of ids)groups.push([i]);
 }
 return groups.sort((a,b)=>a[0]-b[0]);
}
function ammoLabel(s){
 const w=effective(s),f=w.fields;
 if(f.damage_type==='HE'){
  if(f.effect_kind==='canister'||/CAN$/.test(w.name))return '霰弹';
  if(/\bMP$/.test(w.name))return '多用途';
  return '高爆';
 }
 return ({KE:'穿甲',HEAT:'破甲'})[f.damage_type]||f.damage_type;
}
function noteBox(obj,index){
 const hull=index==null;
 return `<label class="comment-box ${hull?'chassis-note':''}"><span>${hull?'平台备注':'武器备注'}<small>${hull?'所有套装通用':'仅当前套装'}</small></span><textarea rows="2" maxlength="4000" data-comment="${hull?'unit':index}" placeholder="${hull?'写下调整意图，例如希望正面能承受两次命中…':'写下武器或弹种的修改建议…'}">${esc(obj.comment)}</textarea></label>`;
}
function weaponGroup(ids,load,u){
 const first=load.slots[ids[0]],index=ids.find(i=>load.slots[i]===modeSelection.get(first))??ids[0];
 const modes=ids.length>1?`<div class="rounds" role="group" aria-label="共用弹仓，切换弹种">${ids.map(i=>{
  const s=load.slots[i],w=effective(s),f=w.fields;
  return `<button data-action="round" data-slot="${i}" aria-pressed="${index===i}" title="${esc(w.name)}">${esc(ammoLabel(s))}<b>${esc(f.damage_type)} ${fmt((f.ap_rung??1)*f.physical)}</b></button>`;
 }).join('')}</div>`:'';
 return weaponCard(load.slots[index],index,load,u,modes,noteBox(first,ids[0]));
}
const hasNote=x=>!!x.comment?.trim();
const annotated=l=>l.slots.some(hasNote);
const hasFeedback=u=>hasNote(u)||u.loadouts.some(annotated);
function feedback(){
 return doc.units.filter(hasFeedback).map(u=>({
  id:u.id,code:u.campaign?.code,country:u.country,name:u.name,comment:u.comment||'',
  weapons:u.loadouts.filter(annotated).flatMap(l=>gunGroups(l).flatMap(ids=>{
   const comments=ids.map(i=>l.slots[i]).filter(hasNote);
   return comments.map(s=>({loadout:l.id,configuration:l.name,unit:l.unit,magazine:s.magazine,turret:s.turret,
    rounds:ids.map(i=>{const a=l.slots[i];return {slot:a.id,weapon_id:a.weapon_id,name:effective(a).name,
      damage:effective(a).fields.damage_type,ammo:a.live_ammo};}),comment:s.comment}));
  }))
 }));
}
function exportFeedback(){
 const units=feedback();
 if(!units.length)return toast('还没有填写备注');
 const data=JSON.stringify({version:doc.sync?.version,units},null,2);
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([data],{type:'application/json'}));
 a.download='Brainstorm-comments-0553.json';a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),3000);
 toast('已导出 '+units.length+' 个平台的全部备注，包含尚未保存的内容');
}
function renderList(){
 if(!doc)return;
 const search=$('#search').value.trim().toLocaleLowerCase();const all=$('#alternatives').checked,liveOnly=$('#liveOnly').checked;
 const list=doc.units.filter(u=>(!$("#notesOnly").checked||hasFeedback(u))&&(!liveOnly||u.status==='live_partial')&&(category==='ALL'||u.branch===category)&&(!country||u.country===country)&&(all||u.planning_roster)&&(!search||[u.name,u.comment,u.id,u.previous_name,u.class,...u.tags,rides(u),...Object.values(u.campaign||{}),...u.loadouts.flatMap(l=>[l.name,l.design_name,...(l.live_rides||[]),...l.slots.flatMap(s=>[s.display_name,s.comment])])].join(' ').toLocaleLowerCase().includes(search)));
 const extras=liveOnly||(country&&country!=='CHI')?[]:(doc.scenario_cards||[]).filter(v=>
  (category==='ALL'||category===v.branch)&&(!search||[v.code,v.name,v.role,v.parent,v.unit].join(' ').toLocaleLowerCase().includes(search)));
 const aux=extras.length?'<details class="campaign-extra" '+(search?'open':'')+'><summary>中国独立选项 · '+extras.length+'</summary>'+
  extras.map(v=>'<p>'+esc(v.code+' · '+v.role)+'<br>'+esc(v.name+' · '+v.price+' 分 · #'+v.unit)+'</p>').join('')+'</details>':'';
 $('#count').textContent=list.length+(extras.length?' + '+extras.length:'');
 $('#unitList').innerHTML=(list.map(u=>`<button class="unit-option ${selected===u.id?'active':''}" data-unit="${u.id}"><span class="country-label">${countryCodes[u.country]}</span><span><strong class="unit-name">${esc(u.name)}${hasFeedback(u)?' <b class="note-flag">备注</b>':''}${compareIds.includes(u.id)?' <b class="compare-pin">＋</b>':''}</strong><small class="unit-caption">${esc((u.campaign?.code?u.campaign.code+' · ':'')+u.branch+' / '+u.class)} ${u.prototype?'<b class="prototype">PROTOTYPE</b>':''}${u.planning_roster?'':' · 备选'}</small>${u.loadouts[0].unit?'<small class="live-name">'+esc(u.loadouts[0].name)+'</small>':''}<small class="list-tags">${esc(u.tags.join(' · '))}</small></span></button>`).join('')+aux)||'<div class="empty">没有匹配单位</div>';
 $('#totals').textContent=`${doc.units.length} 个条目 · ${doc.weapons.length} 条武器定义 · 实装价格只读`;
}
function silhouette(domain){return `<div class="silhouette" aria-hidden="true"><svg viewBox="0 0 180 85">${domain==='squad'?'<circle cx="87" cy="17" r="10"/><path d="M74 28h25l9 14 27-9 2 6-30 11-13-3 4 11 11 17h-13L84 57 75 75H62l13-25-13-9 3-10z"/><path d="M59 32l58 13-1 6-60-13zM75 13q10-17 23 0l4 4H75z"/>':domain==='air'?'<path d="M88 4h7l6 29 64 22v7l-65-9-1 20 17 7v4l-26-3-26 3v-4l17-7-1-20-65 9v-7l64-22z"/>':domain==='heli'?'<path d="M19 20h137v3H19zM86 23h5v13l33 8 35-2 12 6-50 7-16 12H55L37 57 8 53v-6l32 2 15-10 31-3zM56 71h61v4H56z"/>':domain==='sea'?'<path d="M10 54h157l-25 22H36zM52 38h74l11 16H39zM79 20h24v18H67V27h12zM88 8h4v18h-4z"/>':'<path d="M22 56h136l12 14-12 9H23L10 68zM35 38h94l18 18H22zM70 23h45l10 17H62zM107 27h65v6h-65z"/>'}</svg></div>`;}
function campaignInfo(u,load){
 const m=u.campaign;
 if(!m)return '';
 const head=[m.code,m.role,m.stage,m.formation,m.group].filter(Boolean).join(' · ');
 const records=load.unit?[]:[m.model,m.donor,m.work].filter(Boolean);
 if(u.status==='roster_only'&&!load.slots.length)records.push('名录初稿，数值和武器待配置');
 if(u.status==='live_partial'&&load.unit!=null){
  records.push('游戏 0.55.3',load.name,load.price+' 分','单位 '+load.unit);
  if(load.water_speed_kmh)records.push('独立水速 '+fmt(load.water_speed_kmh)+' km/h · 运行时扩展');
  const inventory=new Map();
  for(const item of load.equipment||[]){
   if(!inventory.has(item.pool))inventory.set(item.pool,[]);
   inventory.get(item.pool).push(item);
  }
  const stocks=[...inventory.values()].map(pool=>{
   const names=[...new Set(pool.map(item=>item.name))];
   const noun=names.length===1?names[0]:names[0].replace(/ (APFSDS|AP|HE)$/,'')+'（'+pool.length+' 弹种共用）';
   return noun+' ×'+pool[0].stock;
  });
  if(stocks.length)records.push('实装单仓库存 '+stocks.join('、'));
 }
 return '<p class="campaign-info">'+esc(head)+'<br>'+esc(records.join(' · '))+'</p>';
}
function card(u){
 const load=activeLoad(u);u={...u,fields:fieldsFor(u,load)};
 const fields=Object.fromEntries(meta.unit.map(f=>[f.key,f]));
 const groups=[
  ['防护与编成',['hp','armor_front','armor_sides','armor_rear','armor_top','ecm','stealth','size_class','size_modifier','training']],
  ['机动与续航',['speed','road_speed','combat_speed','fuel','endurance_s','autonomy_km','altitude_m',...(fixedWing(u)&&fields.spawn_altitude_m?['spawn_altitude_m']:[]),'agility','turn_radius_m','deploy_time_s']],
  ['侦察与保障',['optics','ground_vision_m','air_optics','air_vision_m','sea_optics','sea_vision_m','year','packs',u.fields.squad_size?'squad_size':'transport_capacity','supply_capacity']]
 ];

 return `<div class="sheet"><div class="sheet-head">${silhouette(u.fields.squad_size?'squad':u.domain)}<div class="unit-summary"><strong>${esc(u.name)}</strong><p>${esc((nations[u.country])+' / '+u.branch+' / '+u.class+' / '+u.domain)}${u.retail_unit_id?'<br>原版数值参考 '+esc(u.retail_name)+' #'+esc(u.retail_unit_id):''}</p>${campaignInfo(u,load)}${squadInfo(u,load)}<div class="chips"><span class="chip">${load.unit?'0.55.3 实装':u.planning_roster?'规划主表':'备选池'}</span>${u.prototype?'<span class="chip prototype">prototype</span>':''}${chips(u.tags)}</div></div><div class="sheet-actions"><button data-action="compare-unit">${compareIds.includes(u.id)?'移出对比':'加入对比'}</button><button data-action="unit-fields">全部平台字段</button></div></div>
 ${noteBox(u)}${armorLine(u,load)}${ewPanel(u,load)}
 <div class="stats-grid">${groups.map(([name,keys])=>`<section class="stats-group"><h3>${name}</h3>${keys.map(key=>unitStat(fields[key],u)).join('')}</section>`).join('')}</div>
 <div class="weapons-head"><h3>武器与载荷</h3><select id="loadoutSelect" aria-label="替代挂载套装">${u.loadouts.map((l,i)=>`<option value="${i}" ${i===loadoutIndex?'selected':''}>${annotated(l)?'● ':''}${esc(l.name)}${l.price!=null?' · '+l.price+' 分':''}</option>`).join('')}</select><button data-action="add-slot">添加武器</button><button data-action="copy-loadout">复制套装</button><span class="small-note">套装互斥 · 同弹仓库存共享</span></div>
 <div class="weapon-row">${load.slots.length?gunGroups(load).map(ids=>weaponGroup(ids,load,u)).join(''):'<div class="empty">此套装明确无攻击武器。<br>专用预警、侦察、运输或补给能力在“新机制挂接”页登记。</div>'}</div>
 </div>`;
}
function damagePreview(f){
 const matrix=reference?.damage_matrix;
 if(!matrix||f.armed===false)return '';
 const top=f.attack_profile?.includes('top')&&f.top_physical!=null;
 const air=f.air_max_m>0&&!f.ground_max_m&&f.damage_type==='HE';
 const armor=air?[0,1,2,3]
  :['HEAT','KE'].includes(f.damage_type)?f.ap_rung>=15?[20,22,24,25]:[1,3,5,8]:[];
 if(!armor.length)return '';
 function cells(values,multiplier,label){
  return '<div class="damage-grid">'+values.map(n=>{
   const v=matrix[f.arme_code+':'+n];
   return `<span>${label}${n}<b>${v==null?'—':fmt(v*multiplier)}</b></span>`;
  }).join('')+'</div>';
 }
 const hits=air&&f.arme_code===3?'<div class="damage-grid" title="击落满血目标所需命中，按血量 / 装甲计算。轻型 10 / 0，中型 12 / 1，重型 13 / 1，六代和重轰 15 / 2。">'+
  [['轻型',10,0],['中型',12,1],['重型',13,1],['六代/重轰',15,2]].map(([label,hp,n])=>{
   const damage=matrix['3:'+n]*f.physical;
   return `<span>${label}<b>${damage>0?Math.ceil(hp/damage-1e-8)+' 发':'—'}</b></span>`;
  }).join('')+'</div>':'';
 return '<div class="damage-readout" title="原版矩阵乘以伤害倍率，不计距离修正、拦截、暴击和溅射">单发命中伤害'+
  cells(armor,f.physical,'甲')+(top?cells([3,4,5,6],f.top_physical,'顶'):'')+hits+'</div>';
}
function weaponCard(slot,index,load,u,modes,comment){
 const w=effective(slot),f=w.fields;const fire=Object.entries({ground:'地',helo:'直升机',air:'固定翼',ship:'舰'}).filter(([k])=>f[k+'_max_m']>0).map(([k,label])=>`${label} ${fmt(previewRange(f,k,u))}m`).join(' · ');
 const shared=load.slots.filter(s=>s.magazine===slot.magazine).length>1;
 const ap=['KE','HEAT'].includes(f.damage_type)&&f.ap_rung!=null?f.ap_rung*f.physical:null;
 const damage=ap!=null?`${f.damage_type} ${fmt(ap)}${f.physical===1?'':' · 等级 '+fmt(f.ap_rung)+' × '+fmt(f.physical)}`:
  `${({SMALL_ARMS:'轻武器',HMG:'重机枪',HE:'HE'})[f.damage_type]||f.damage_type} ${fmt(f.physical)}`;
 const row=(label,key,value=f[key])=>`<div class="stat"><label>${label}</label>${valueHTML('weapon',key,value,`data-slot="${index}"`)}</div>`;
 const period=(f.shots_per_salvo-1)*f.shot_interval_s+f.salvo_interval_s;const rate=period>0?60*f.display_rounds/period:0;
 const acc=previewAccuracy(f,'accuracy',u);
 const moving=previewAccuracy(f,'moving_accuracy',u);
 return `<article class="weapon-card">${modes}<div class="weapon-meta">${esc(f.caliber||'武器载荷')} · ${esc(f.guidance)} · ${esc(({direct:'直击',blast:'高爆',smoke:'烟幕',incendiary:'燃烧',thermobaric:'温压',canister:'榴霰',airburst:'空爆',cluster:'集束',sensor_fuzed:'末敏',illumination:'照明',firefighter:'灭火'})[f.effect_kind]||'')}</div><h3><button class="weapon-title" data-action="rename-weapon" data-slot="${index}" title="更改武器名称">${esc(w.name)}<small>改名</small></button></h3>${comment}<div class="weapon-meta">${esc(fire||'无直接攻击通道')}<br>${f.radar?'[RADAR] ':''}${f.fire_and_forget?'[F&F] ':''}${f.indirect?'[间接] ':''}${f.attack_profile.includes('top')?'[攻顶] ':''}${f.datalink_enabled?'[双向数据链] ':''}</div>${weaponEffects(slot,f,u)}<div class="damage">${esc(damage)}</div>${damagePreview(f)}<div class="reload-stats">${row('瞄准时间 s','aim_s')}${row('每轮射击次数','shots_per_salvo')}${row('短装填 s · 轮内','shot_interval_s')}${row('长装填 s · 轮间','salvo_interval_s')}</div>${row('精准度 %','accuracy',acc)}${row('移动命中 %','moving_accuracy',moving)}<div class="stat"><label>${shared?'共享弹仓':'携带弹药'}</label>${valueHTML('stock',slot.magazine,load.magazines[slot.magazine])}</div><details class="advanced"><summary>高级参数与挂载</summary>${row('伤害半径 m','blast_radius_m')}${row('压制半径 m','suppression_radius_m')}${row('Pinned半径 m','pinned_radius_m')}${f.effect_radius_m>0?row('效果半径 m','effect_radius_m'):''}${f.effect_duration_s>0?row('持续时间 s','effect_duration_s'):''}${f.smoke_radius_m>0?row('烟幕半径 m','smoke_radius_m'):''}${f.fire_probability_pct>0&&f.fire_radius_m>0?row('火焰半径 m','fire_radius_m')+row('火焰持续 s','fire_duration_s'):''}${row('AP矩阵等级','ap_rung')}${row('基础物理/HE','physical')}<div class="stat"><label>折算显示射速 / 分</label><span class="value">${fmt(rate)}</span></div><div class="stat"><label>挂点成本</label>${valueHTML('hardpoint','hardpoint_cost',slot.hardpoint_cost,`data-slot="${index}"`)}</div><button data-action="weapon-fields" data-slot="${index}">编辑全部武器 / 弹药字段</button><button data-action="rebind" data-slot="${index}">重新绑定武器</button><button data-action="remove-slot" data-slot="${index}">${modes?'移除所选弹种':'移除本挂载'}</button><div class="weapon-meta">${slot.live_ammo?'实装弹药 #'+esc(slot.live_ammo):'原版来源 #'+esc(w.retail_ammo_id??'—')} · ${slot.fire_on_move?'可行进射击':'停车射击'}</div></details></article>`;
}
function abilityPage(u){return `<div class="toolbar"><select id="abilityAdd"><option value="">选择可挂接机制…</option>${doc.mechanisms.filter(m=>m.id!=='spectrum'&&!u.abilities.some(a=>a.mechanism_id===m.id)).map(m=>`<option value="${m.id}">${esc(m.name)}</option>`).join('')}</select><button data-action="add-ability">添加机制</button></div>${u.abilities.map((a,i)=>{const m=mechanismMap[a.mechanism_id],p={...m.parameters,...a.overrides};return `<section class="ability"><h3>${esc(m.name)}</h3><p>${esc(m.note||'')}</p><button data-action="toggle-ability" data-ability="${i}">${a.enabled?'已启用':'已停用'}</button><button data-action="edit-ability" data-ability="${i}">编辑本单位覆盖值</button><button data-action="remove-ability" data-ability="${i}">移除机制</button>${m.id==='fpv'?fpvSummary(u,a.overrides):paramsHTML(p)}</section>`;}).join('')||'<div class="empty">尚未挂接新机制</div>'}`;}
const paramLabels={
 strength_pct:'强度 %',stack_mode:'叠加规则',level:'防护等级',shield_small_arms:'盾牌承受枪弹倍率',shield_hmg:'盾牌承受重机枪倍率',
 vision_exponent:'对空海侦察指数',defence_share:'防空差值比例',sead_share:'反辐射差值比例',accuracy_cap_pct:'命中增益上限 %',
 full_salvo_range:'Full Salvo 射程倍率',modern_sead_half_angle_deg:'现代 SEAD 单侧离轴角 °',
 local_multiplier:'局部电战倍率',radius_m:'作用半径 m',blocks_radio_fpv:'阻断无线电 FPV',
 protects_against_sead:'反辐射保护',enemy_ring_requires_detection:'敌方发现后显示紫圈'
};
const paramMax={strength_pct:100,level:1,shield_small_arms:1,shield_hmg:1,vision_exponent:4,defence_share:1,sead_share:1,
 accuracy_cap_pct:100,full_salvo_range:10,modern_sead_half_angle_deg:180,local_multiplier:10};
function paramsHTML(p){return `<div class="param-list">${Object.entries(p).map(([k,v])=>`<div><span>${esc(paramLabels[k]||k)}</span><b>${esc(typeof v==='object'?JSON.stringify(v):fmt(v))}</b></div>`).join('')}</div>`;}
function sourcePage(u){const donor=reference.units[String(u.retail_unit_id)];return `<section class="source-card"><h3>原版参考：${esc(donor?.name||u.retail_name)} #${u.retail_unit_id}</h3><table class="comparison"><thead><tr><th>字段</th><th>原版</th><th>草案</th></tr></thead><tbody>${meta.unit.filter(s=>s.key!=='spawn_altitude_m'||fixedWing(u)).map(s=>`<tr><td>${esc(s.label+(s.unit?' · '+s.unit:''))}</td><td>${esc(fmt(donor?.fields[s.key]))}</td><td>${esc(fmt(unitField(u,s.key)))}</td></tr>`).join('')}</tbody></table></section><section class="source-card"><h3>可追溯草案</h3><pre>${esc(JSON.stringify(u,null,2))}</pre></section>`;}
function render(){const u=current();if(!u)return;maps();doc.units.forEach(syncUnit);$('#compareCount').textContent=compareIds.length;showRatings(u);$('#title').textContent=u.name;$('#breadcrumb').textContent=`${nations[u.country]} / ${cats[u.branch]||u.branch} / ${u.class}`;$('#content').innerHTML=tab==='card'?card(u):tab==='abilities'?abilityPage(u):sourcePage(u);renderList();}
function selectUnit(id){
 selected=id;
 const query=$('#search').value.trim().toLocaleLowerCase();
 const match=query?current().loadouts.findIndex(l=>[l.name,...l.slots.flatMap(s=>[s.comment,s.display_name])].join(' ').toLocaleLowerCase().includes(query)):-1;
 loadoutIndex=Math.max(0,match>=0?match:$('#notesOnly').checked?current().loadouts.findIndex(annotated):0);
 render();
}
function openEditor(title,specs,values,apply,note='空值为 N/A。'){
 $('#editTitle').textContent=title;$('#editNote').textContent=note;editApply=()=>{const result={};for(const spec of specs){const el=$(`#editForm [data-field="${spec.key}"]`);let val;if(spec.kind==='boolean')val=el.checked;else if(spec.kind==='json')val=JSON.parse(el.value);else if(spec.kind==='number')val=el.value.trim()===''?null:Number(el.value);else val=el.value;result[spec.key]=val;}apply(result);changed();render();};
 let section='';
 $('#editForm').innerHTML=specs.map(s=>{let v=values[s.key];const attr=`data-field="${s.key}" aria-label="${esc(s.label)}" ${s.required||['shots_per_salvo','shot_interval_s','salvo_interval_s'].includes(s.key)?'required':''} ${s.disabled?'disabled':''} placeholder="${esc(s.placeholder||'')}"`;let control=s.kind==='boolean'?`<input ${attr} type="checkbox" ${v?'checked':''}>`:s.kind==='select'?`<select ${attr}>${s.choices.map(c=>`<option ${c===v?'selected':''}>${esc(c)}</option>`).join('')}</select>`:s.kind==='json'?`<textarea ${attr}>${esc(JSON.stringify(v,null,2))}</textarea>`:`<input ${attr} type="${s.kind==='number'?'number':'text'}" ${s.kind==='number'?`step="${s.step??(s.key==='shots_per_salvo'?1:'any')}" min="${s.min??0}" max="${s.max??1000000000}"`:'maxlength="500"'} value="${v==null?'':esc(v)}">`;const heading=s.section&&s.section!==section?'<h3 class="form-section">'+esc(s.section)+'</h3>':'';
 section=s.section;
 return `${heading}<label class="form-field ${s.kind==='json'||s.wide?'wide':''}"><span>${esc(s.label)} <small>${esc(s.section?'':s.group||'')} ${esc(s.unit||'')}</small><span class="field-hint"></span></span>${control}</label>`;}).join('');
 $('#editForm').scrollTop=0;
 $('#editDialog').showModal();
 $('#editForm').querySelectorAll('input[type=number]').forEach(updateHint);
}
function updateHint(el){
 const k=el.dataset.field;
 if(!k)return;
 const label=el.closest('label')?.querySelector('.field-hint');
 if(!label)return;
 const v=el.value===''?null:Number(el.value);
 const grade=ratings.grade(k,v);
 label.textContent=grade!=='N/A'?grade:k==='endurance_s'&&v!=null?fmt(v/60)+' 分钟':'';
}
function paramSpecs(p){return Object.entries(p).map(([k,v])=>({key:k,label:paramLabels[k]||k,disabled:k==='stack_mode',required:k in paramMax,kind:typeof v==='number'?'number':typeof v==='boolean'?'boolean':typeof v==='object'?'json':'text',min:0,max:paramMax[k]??1000000000}));}
function inlineEdit(el){
 const u=current(),key=el.dataset.key,kind=el.dataset.edit;let spec,get,set;
 if(kind==='unit'){spec=meta.unit.find(s=>s.key===key);get=()=>unitField(u,key);set=v=>setFields(u,activeLoad(u),{[key]:v});}
 else if(kind==='weapon'){const slot=u.loadouts[loadoutIndex].slots[+el.dataset.slot];spec=meta.weapon.find(s=>s.key===key);get=()=>effective(slot).fields[key];set=v=>slot.overrides[key]=v;}
 else if(kind==='hardpoint'){const slot=u.loadouts[loadoutIndex].slots[+el.dataset.slot];spec={kind:'number'};get=()=>slot.hardpoint_cost;set=v=>slot.hardpoint_cost=v;}
 else{const l=u.loadouts[loadoutIndex];spec={kind:'number'};get=()=>l.magazines[key];set=v=>l.magazines[key]=v;}
 if(!spec)return;
 if(spec.kind!=='number'){openEditor('编辑字段',[{...spec,key}],{[key]:get()},v=>set(v[key]));return;}
 const input=document.createElement('input');input.type='number';input.step=key==='shots_per_salvo'?'1':'any';
 if(spec.min!=null)input.min=spec.min;
 if(spec.max!=null)input.max=spec.max;
 input.required=['shots_per_salvo','shot_interval_s','salvo_interval_s'].includes(key);
 input.className='inline-input';input.value=get()??'';if(key==='spawn_altitude_m'){input.placeholder='随巡航 '+fmt(u.fields.altitude_m);input.title='清空后跟随巡航高度';}el.replaceWith(input);input.focus();input.select();let done=false;
 function finish(save){if(done)return;
 if(save&&!input.checkValidity()){toast('数值无效，请检查字段范围和整数要求。',true);save=false;}
 done=true;if(save){set(input.value===''?null:Number(input.value));changed();}render();}
 input.addEventListener('keydown',e=>{if(e.key==='Enter')finish(true);if(e.key==='Escape')finish(false);});input.addEventListener('blur',()=>finish(true));
}
let saving=false;
async function save(){if(saving)return;
 try{
 saving=true;maps();doc.units.forEach(syncUnit);
 const snapshot=clone(doc);
 $('#save').disabled=true;
 const result=await post('/api/save',{document:snapshot,revision});
 revision=result.revision;initial=snapshot;
 if(JSON.stringify(snapshot)!==JSON.stringify(doc)){changed();toast('已保存前一版，仍有新修改');return;}
 dirty=false;$('#dirty').className='';$('#dirty').textContent='已保存';$('#status').textContent='本地草案已保存 · '+new Date().toLocaleTimeString();toast('已保存到 modern data/data/brainstorm_0553.json');}catch(e){toast(e.message,true);}finally{saving=false;$('#save').disabled=false;}}
async function report(){try{const r=await post('/api/validate',{document:doc});$('#reportBody').innerHTML=`<p>${r.valid?'结构检查通过':'结构检查未通过'} · ${r.counts?.units||0} 个平台 · ${r.counts?.weapons||0} 条武器</p>${r.errors.map(e=>`<p class="error">${esc(e)}</p>`).join('')}${r.checks.map(c=>`<section class="check-row ${c.passed?'':'fail'}"><strong>${c.passed?'PASS':'REVIEW'} · ${esc(c.name)}</strong><pre>${esc(JSON.stringify(c.detail,null,2))}</pre></section>`).join('')}${r.warnings.length?`<section class="check-row"><strong>待精校</strong>${r.warnings.map(w=>`<p>${esc(w)}</p>`).join('')}</section>`:''}`;$('#reportDialog').showModal();}catch(e){toast(e.message,true);}}
function showMechanisms(){
 $('#mechanismBody').innerHTML=`<button id="refreshMechanisms">刷新机制参考</button>${doc.mechanisms.map(m=>`<section class="ability"><h3>${esc(m.name)}</h3><p>${esc(m.note||'')}</p><button data-mechanism="${m.id}">编辑草案参数</button><button data-reference="${m.id}">采用参考参数</button>${m.id==='fpv'?fpvSummary(null,{}):paramsHTML(m.parameters)}<details><summary>来源与参考参数</summary><pre>${esc(JSON.stringify({sources:m.sources,reference:m.reference_parameters},null,2))}</pre></details></section>`).join('')}`;$('#mechanismDialog').showModal();
}
const weaponText=value=>String(value??'').normalize('NFKC').toLowerCase().replace(/[\s\-‐‑–—_/.·]/gu,'');
const targetNames={ground:'地面',helo:'直升机',air:'固定翼',ship:'舰艇'};
function weaponType(w){
 const f=w.fields,n=w.name;
 if(['smoke','illumination','firefighter'].includes(f.effect_kind)||/清障|灭火|照明|烟幕/.test(n))return '支援与特种弹';
 if(['SMALL_ARMS','HMG'].includes(f.damage_type))return '轻武器与机枪';
 if(f.datalink_mode==='direct_fire'&&f.ew_role==='defence')return '防空炮与近防炮';
 if(/近防炮|CIWS|高炮|防空(?:机)?炮|Phalanx|C-RAM.*炮/i.test(n))return '防空炮与近防炮';
 if(/舰炮|舰用炮|Mk ?4[56]/i.test(n))return '舰炮';
 if(/反舰|雄风|鱼叉|Harpoon|RGM-|AGM-84|YJ-/.test(n)||f.radar_asm||f.ship_max_m&&!f.ground_max_m&&!f.air_max_m)return '反舰导弹';
 if(/航弹|炸弹|JDAM|GBU-|投弹|投放|航空集束/.test(n)||f.datalink_mode==='guided_bomb')return '航空炸弹';
 if(/巡航|战斧|Tomahawk|JASSM|PrSM|ATACMS|弹道|高超音速|AGM-158|AKD-20|LRHW/i.test(n)||f.datalink_mode==='cruise_missile')return '巡航与战术导弹';
 if(f.guidance==='ANTI_RADIATION'||/反辐射|HARM|AARGM/i.test(n))return '反辐射导弹';
 if(/FPV|巡飞/i.test(n))return 'FPV 与巡飞弹';
 if(f.damage_type==='HEAT'&&/反坦克|红隼|AT4|SMAW|RPG|M72/.test(n))return '反装甲武器';
 if(/迫击|迫炮/.test(n))return '迫击炮';
 if(/火箭|GMLRS|Hydra|海德拉/.test(n))return '火箭弹';
 if(f.indirect||/榴弹炮|自行炮/.test(n))return '间接火炮';
 if(/AIM-|PL-\d|空空|空对空|天剑.*空射|MICA|AMRAAM.*空射/i.test(n)&&!/NASAMS|地射|陆射/.test(n))return '空空导弹';
 if(f.air_max_m&&!f.ground_max_m||/防空|拦截弹/.test(n))return '地空与舰空导弹';
 if(/机炮|自动炮|链炮|机关炮|转管|榴弹发射|\bM61|GAU-|M242|M230|XM813|XM913|Mk ?19|\b(20|23|25|30|35|40)\s*(mm|毫米)/i.test(n+' '+f.caliber))return '机炮与榴弹发射器';
 if(f.damage_type==='HEAT'&&(/导弹|反坦克|标枪|TOW|Javelin|Hellfire|红隼|AGM-|HJ-|AKD-|AT4|SMAW|RPG/i.test(n)||f.guidance!=='原版继承'))return '反装甲武器';
 if(f.damage_type==='KE'||/主炮|坦克炮|坦克|M256|榴霰|穿甲|直射|\b(76|90|100|105|115|120|125|130|140)\s*(mm|毫米)/i.test(n+' '+f.caliber))return '主炮与直射炮';
 if(f.guidance&&!['原版继承','UNGUIDED'].includes(f.guidance))return '其他制导武器';
 return '其他武器';
}
function weaponChoices(combine=false){
 const rows=[];
 const hosts=new Map();
 function add(w,source='',slot=null){
  const f=w.fields,type=weaponType(w);
  const targets=Object.keys(targetNames).filter(k=>f[k+'_max_m']>0);
  const text=[w.name,w.id,w.retail_name,w.retail_ammo_id,f.caliber,f.guidance,type,source,weaponMap[w.id].name].map(weaponText).join(' ');
  rows.push({w,type,targets,source,slot,text});
 }
 doc.weapons.forEach(w=>{add(w);hosts.set(w.id,rows[rows.length-1]);});
 for(const u of doc.units)for(const l of u.loadouts){
  const groups=combine?gunGroups(l):l.slots.map((_,i)=>[i]);
  for(const ids of groups){
   const s=l.slots[ids[0]];
   const source=[u.campaign?.code,u.base_name,l.name].filter(Boolean).join(' · ');
   if(ids.length>1||s.display_name||Object.keys(s.overrides||{}).length){
    add(effective(s),source,s);
    if(ids.length>1){
     const row=rows.at(-1);
     row.rounds=ids.map(i=>l.slots[i]);
     row.text+=' '+row.rounds.map(a=>weaponText(effective(a).name)).join(' ');
    }
   }else hosts.get(s.weapon_id).text+=' '+weaponText(source);
  }
 }
 return rows;
}
function weaponMatches(row,query,type,damage,target){
 return (!type||row.type===type)&&(!damage||row.w.fields.damage_type===damage||row.rounds?.some(s=>effective(s).fields.damage_type===damage))&&
  (!target||row.targets.includes(target))&&query.every(q=>row.text.includes(q));
}
function useWeapon(l,index,row,rounds){
 if(index<0&&row.rounds){
  const pool='g_'+crypto.randomUUID();
  l.magazines[pool]=rounds;
  row.rounds.forEach((source,i)=>{
   const s=clone(source);
   delete s.comment;
   delete s.turret;
   s.id='s_'+crypto.randomUUID();s.magazine=pool;s.hardpoint_cost=i===0?1:0;
   l.slots.push(s);
  });
  return;
 }
 const prev=l.slots[index],s=prev||{id:'s_'+crypto.randomUUID(),fire_on_move:false,hardpoint_cost:1};
 for(const key of ['live_ammo','live_tags','full_salvo','arc_deg','observer','sam_tier','sead_tier']){
  if(row.slot?.[key]!==undefined)s[key]=clone(row.slot[key]);else delete s[key];
 }
 s.weapon_id=row.w.id;
 s.overrides=clone(row.slot?.overrides||{});
 if(row.slot?.display_name)s.display_name=row.slot.display_name;else delete s.display_name;
 if(!prev){
  s.magazine=s.id;l.magazines[s.id]=rounds;l.slots.push(s);
  if(row.slot)s.fire_on_move=row.slot.fire_on_move;
 }
}
function pickWeapon(l,index){
 const rows=weaponChoices(index<0),prev=l.slots[index];
 const spec=(key,label,choices)=>({key,label,kind:'select',choices});
 const types=[...new Set(rows.map(r=>r.type))].sort((a,b)=>a.localeCompare(b,'zh'));
 const damage=[...new Set(rows.map(r=>r.w.fields.damage_type))].sort();
 const fields=[{key:'query',label:'搜索武器',kind:'text',placeholder:'名称、型号、口径、原版名或装备编号',wide:true},
  spec('source','来源',['全部来源','共享武器库','现有挂载覆盖','美台新增库']),
  spec('type','武器类型',['全部类型',...types]),spec('damage','伤害类型',['全部伤害',...damage]),
  spec('target','目标',['全部目标',...Object.values(targetNames)]),
  ...(prev?[]:[{key:'rounds',label:'独立弹仓携弹量',kind:'number',min:0,max:100000,step:1,required:true}]),
  {...spec('choice','匹配结果',[]),wide:true,required:true}];
 openEditor(prev?'重新绑定武器':'添加武器',fields,{rounds:8},v=>{
  const row=rows[v.choice];
  if(!row)throw Error('请先选择一件武器');
  useWeapon(l,index,row,v.rounds);
 },prev?'保留当前弹仓、携弹量、行进射击与挂点。重新绑定将替换当前武器的名称和数值覆盖。':'武器库提供基础值。选择现有挂载可一并复制该挂载的别名和数值调整。');
 const el=k=>$('#editForm [data-field="'+k+'"]');
 const query=el('query'),list=el('choice'),wrap=list.closest('label');
 query.type='search';query.autocomplete='off';
 query.closest('label').insertAdjacentHTML('afterend','<button type="button" class="weapon-reset">清除筛选</button>');
 wrap.insertAdjacentHTML('afterend','<div class="weapon-preview" role="status"></div>');
 const preview=$('#editForm .weapon-preview'),count=wrap.querySelector('.field-hint');
 list.size=7;list.className='weapon-results';
 function show(){
  const r=rows[list.value];
  if(!r){preview.textContent='没有匹配的武器，请修改关键词或清除筛选。';return;}
  const f=r.w.fields;
  const ranges=r.targets.map(k=>targetNames[k]+' '+fmt(f[k+'_max_m'])+' m');
  preview.textContent=[r.w.name,r.w.id,r.source||'共享武器库',r.type,f.damage_type,f.guidance,
   f.ap_rung?'AP '+f.ap_rung:'威力 '+fmt(f.physical),...ranges,
   r.rounds?'共仓添加 '+r.rounds.map(ammoLabel).join(' / '):''].filter(Boolean).join(' · ');
 }
 function filter(first=false){
  const old=list.value,term=query.value.trim(),words=term.split(/\s+/).map(weaponText).filter(Boolean);
  const target=Object.keys(targetNames)[el('target').selectedIndex-1];
  const library=[],mounts=[],source=el('source').selectedIndex;
  rows.forEach((r,i)=>{
   if((source===1&&r.slot)||(source===2&&!r.slot)||(source===3&&(r.slot||!r.w.id.startsWith('W_ST_'))))return;
   if(weaponMatches(r,words,types[el('type').selectedIndex-1],damage[el('damage').selectedIndex-1],target))
    (r.slot?mounts:library).push(i);
  });
  const prefix=weaponText(term);
  const rank=i=>(prefix&&!weaponText(rows[i].w.name).startsWith(prefix)?2:0)+(prefix&&rows[i].w.id.startsWith('W_ST_')?0:1);
  const group=(title,ids)=>ids.length?'<optgroup label="'+title+' · '+ids.length+'">'+ids.sort((a,b)=>rank(a)-rank(b)).map(i=>{
   const r=rows[i];return '<option value="'+i+'">'+esc([r.w.name,r.rounds?r.rounds.map(ammoLabel).join('/'):r.w.fields.damage_type,r.source||r.w.id].join('  ·  '))+'</option>';
  }).join('')+'</optgroup>':'';
  list.innerHTML=group('共享武器库',library)+group('现有挂载',mounts);
  const best=first&&prev?(mounts.find(i=>rows[i].slot===prev)??library.find(i=>rows[i].w.id===prev.weapon_id)):undefined;
  if(best!==undefined)list.value=String(best);
  else if(old&&[...library,...mounts].includes(+old))list.value=old;
  else list.selectedIndex=list.options.length?0:-1;
  count.textContent=list.options.length+' 条';
  $('#applyEdit').disabled=!list.options.length;
  show();
 }
 query.oninput=()=>filter();
 const filters=['source','type','damage','target'];
 for(const k of filters)el(k).onchange=()=>filter();
 list.onchange=show;
 list.ondblclick=e=>{if(e.target.tagName==='OPTION')$('#applyEdit').click();};
 query.onkeydown=e=>{if(!e.isComposing&&['Enter','ArrowDown'].includes(e.key)){e.preventDefault();list.focus();}};
 list.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();$('#applyEdit').click();}};
 $('#editForm .weapon-reset').onclick=()=>{
  query.value='';for(const k of filters)el(k).selectedIndex=0;
  filter();query.focus();
 };
 $('#editDialog').addEventListener('close',()=>{$('#applyEdit').disabled=false;},{once:true});
 filter(true);query.focus();
}
async function action(button){
 const u=current(),a=button.dataset.action,slotIndex=Number(button.dataset.slot),l=u.loadouts[loadoutIndex];
 if(a==='round'){
  const ids=gunGroups(l).find(g=>g.includes(slotIndex));
  modeSelection.set(l.slots[ids[0]],l.slots[slotIndex]);
  button.closest('.weapon-card').outerHTML=weaponGroup(ids,l,u);
  return;
 }
 if(a==='reset-ew'){network.aew=0;network.jammers.fill(0);network.protected=false;render();return;}
 if(a==='compare-unit'){toggleCompare(u.id);render();}
 if(a==='unit-fields')openEditor('全部平台字段',[{key:'unit_name',label:'单位名称',kind:'text'},...meta.unit.filter(s=>s.key!=='spawn_altitude_m'||fixedWing(u))],{...fieldsFor(u,l),unit_name:u.name},v=>{u.name=v.unit_name;delete v.unit_name;setFields(u,l,v);u.base_name=u.name.replace(/\s*⌖$/u,'');u.prototype=u.fields.prototype;},'原生时长与设计航程分别编辑。'+(fixedWing(u)?'出生高度留空时自动跟随巡航高度。':''));
 if(a==='rename-weapon')renameWeapon(l.slots[slotIndex]);
 if(a==='weapon-fields'){const slot=l.slots[slotIndex];openEditor(effective(slot).name,[{key:'mount_name',label:'本挂载名称（留空跟随武器库）',kind:'text',placeholder:weaponMap[slot.weapon_id].name},{key:'mount_fire_on_move',label:'挂载允许行进射击',kind:'boolean'},{key:'mount_rounds',label:'弹仓携弹量（共享弹仓会同步显示）',kind:'number',min:0,max:100000},...meta.weapon],{...effective(slot).fields,mount_name:slot.display_name||'',mount_fire_on_move:slot.fire_on_move,mount_rounds:l.magazines[slot.magazine]},v=>{setAlias(slot,v.mount_name);slot.fire_on_move=v.mount_fire_on_move;l.magazines[slot.magazine]=v.mount_rounds;delete v.mount_name;delete v.mount_fire_on_move;delete v.mount_rounds;slot.overrides=v;},'只覆盖当前挂载。AP显示值=矩阵等级×基础物理倍率；原始编码与伤害族须一致。');}
 if(a==='remove-slot'){
  const ids=gunGroups(l).find(g=>g.includes(slotIndex)),s=l.slots[slotIndex];
  if(hasNote(s)){
   if(ids.length>1)l.slots[ids[1]].comment=s.comment;
   else if(!confirm('移除此武器也会删除它的备注，继续吗？'))return;
  }
  l.slots.splice(slotIndex,1);changed();render();
 }
 if(a==='copy-loadout'){const copy=clone(l);copy.id='L_local_'+crypto.randomUUID();copy.name=l.name+'（副本）';for(const k of ['unit','price','equipment','serializer_id','smoke','armory_only'])delete copy[k];copy.status='draft';u.loadouts.push(copy);loadoutIndex=u.loadouts.length-1;changed();render();}
 if(a==='add-slot'||a==='rebind')pickWeapon(l,a==='rebind'?slotIndex:-1);
 if(a==='add-ability'){const id=$('#abilityAdd').value;if(id==='fpv')return editFPV(u);if(id){u.abilities.push({mechanism_id:id,enabled:true,overrides:{},status:'draft_attachment'});changed();render();}}
 if(a==='toggle-ability'){const ability=u.abilities[+button.dataset.ability];ability.enabled=!ability.enabled;changed();render();}
 if(a==='remove-ability'){u.abilities.splice(+button.dataset.ability,1);changed();render();}
 if(a==='edit-ability'){const ability=u.abilities[+button.dataset.ability],m=mechanismMap[ability.mechanism_id],p={...m.parameters,...ability.overrides};if(m.id==='fpv')return editFPV(u,ability);openEditor(m.name+' · 本单位覆盖',paramSpecs(p),p,v=>ability.overrides=v);}
}
async function start(){
 try{const response=await fetch('/api/bootstrap');const boot=await response.json();doc=boot.document;initial=clone(doc);meta=boot.schema;reference=boot.reference;revision=boot.revision;token=boot.token;maps();doc.units.forEach(syncUnit);initial=clone(doc);selected=doc.units.find(u=>u.name==='ZTZ-100')?.id||doc.units[0].id;renderCategories();render();$('#status').textContent='离线结构 '+(boot.report.valid?'通过':'需检查')+' · 0.55.3 · 七方名录';}catch(e){$('#title').textContent='本地数据载入失败';toast(e.message,true);}
}
function toggleCompare(id){
 if(compareIds.includes(id))compareIds=compareIds.filter(x=>x!==id);
 else if(compareIds.length<4)compareIds.push(id);
 else return toast('最多同时对比4个单位');
 $('#compareCount').textContent=compareIds.length;
}
function renderCompare(){
 const units=compareIds.map(id=>doc.units.find(u=>u.id===id)).filter(Boolean);units.forEach(syncUnit);
 if(!units.length){$('#compareBody').innerHTML='<div class="empty">在单位资料卡点击“加入对比”，可跨国家选择最多4个单位。</div>';return;}
 const only=$('#compareDifferences').checked;
 const show=v=>v===undefined?'—':Array.isArray(v)?v.join(' · '):typeof v==='object'&&v!==null?JSON.stringify(v):fmt(v);
 const equal=values=>new Set(values.map(v=>JSON.stringify(v??null))).size===1;
 const row=(label,values)=>only&&equal(values)?'':`<tr class="${equal(values)?'':'different'}"><th>${esc(label)}</th>${values.map(v=>`<td>${esc(show(v))}</td>`).join('')}</tr>`;
 const section=label=>`<tr class="compare-section"><th colspan="${units.length+1}">${esc(label)}</th></tr>`;
 const loads=units.map(u=>u.loadouts[Math.min(compareLoads[u.id]||0,u.loadouts.length-1)]);
 let rows=section('平台数据')+row('国家',units.map(u=>nations[u.country]))+row('分类',units.map(u=>cats[u.branch]))+row('平台类型',units.map(u=>u.domain))+row('标签',units.map(u=>u.tags));
 rows+=meta.unit.map(s=>row(s.label+(s.unit?' · '+s.unit:''),units.map((u,i)=>unitField(u,s.key,loads[i])))).join('');
 if(units.some(groundSquads))rows+=row('地面运兵 · 班',units.map(groundSquads));
 if(units.some(u=>u.recommended_transports||u.fields.squad_size))rows+=row('可购载具 / 草案搭配',units.map((u,i)=>rides(u,loads[i])));
 if(units.some(u=>u.fields.squad_size)){
  rows+=row('步兵防护档',units.map(u=>protection(u)?.level))+row('枪弹伤害倍率',units.map(u=>protection(u)?.small))+row('重机枪伤害倍率',units.map(u=>protection(u)?.hmg))+row('二三号并用',loads.map(l=>!!l.parallel_fire));
 }
 rows+=section('新机制');
 const ids=[...new Set(units.flatMap(u=>u.abilities.filter(a=>a.enabled).map(a=>a.mechanism_id)))];
 for(const id of ids){
  const m=mechanismMap[id],params=units.map(u=>{
   const a=u.abilities.find(a=>a.enabled&&a.mechanism_id===id);
   if(!a)return;
   return id==='fpv'?fpvValues(u,a.overrides):{...m.parameters,...a.overrides};
  });
  if(id==='fpv'){
   for(const s of meta.fpv||[])rows+=row('FPV · '+s.label+(s.unit?' '+s.unit:''),params.map((p,i)=>
    (s.group==='操控'&&units[i].class==='FPV'||s.group==='打击型'&&p?.variant==='recon')?undefined:p?.[s.key]));
  }else rows+=row(m.name,params);
 }

 rows+=section('所选载荷')+row('套装',loads.map(l=>l.name))+row('实装分数',loads.map(l=>l.price));
 const grouped=loads.map(gunGroups);
 for(let i=0;i<Math.max(...grouped.map(g=>g.length));i++){
  const groups=grouped.map((g,j)=>(g[i]||[]).map(n=>loads[j].slots[n]));
  rows+=section('武器位 '+(i+1))+row('携弹量',groups.map((g,j)=>g.length?loads[j].magazines[g[0].magazine]:undefined));
  for(let mode=0;mode<Math.max(...groups.map(g=>g.length));mode++){
  const slots=groups.map(g=>g[mode]),ws=slots.map(s=>s?effective(s):null);
  rows+=row(mode?'弹种 '+(mode+1):'武器',ws.map(w=>w?.name));
  rows+=row('Full Salvo',slots.map(s=>s?!!s.full_salvo:undefined))+row('SEAD 单侧角度',slots.map(s=>s?.arc_deg));
  rows+=meta.weapon.map(s=>row(s.label,ws.map(w=>w?.fields[s.key]))).join('');
  }
 }
 $('#compareBody').innerHTML=`<table class="compare-table"><thead><tr><th>字段 / 机制</th>${units.map(u=>`<th><div>${esc(u.name)}</div><small>${nations[u.country]}</small><button data-remove-compare="${u.id}" aria-label="移出对比 ${esc(u.name)}">移除</button><select data-compare-load="${u.id}" aria-label="对比挂载 ${esc(u.name)}">${u.loadouts.map((l,i)=>`<option value="${i}" ${i===(compareLoads[u.id]||0)?'selected':''}>${esc(l.name)}${l.price!=null?' · '+l.price+' 分':''}</option>`).join('')}</select></th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>`;
}
$('#compare').addEventListener('click',()=>{renderCompare();$('#compareDialog').showModal();});
$('#closeCompare').addEventListener('click',()=>$('#compareDialog').close());
$('#compareDifferences').addEventListener('change',renderCompare);
$('#clearCompare').addEventListener('click',()=>{compareIds=[];compareLoads={};renderCompare();render();});
$('#compareBody').addEventListener('change',e=>{if(e.target.dataset.compareLoad){compareLoads[e.target.dataset.compareLoad]=Number(e.target.value);renderCompare();}});
$('#compareBody').addEventListener('click',e=>{const b=e.target.closest('[data-remove-compare]');if(b){toggleCompare(b.dataset.removeCompare);renderCompare();render();}});
$('#categories').addEventListener('click',e=>{const b=e.target.closest('[data-cat]');if(b){category=b.dataset.cat;renderCategories();renderList();}});
document.querySelectorAll('[data-country]').forEach(b=>b.addEventListener('click',()=>{country=b.dataset.country;document.querySelectorAll('[data-country]').forEach(x=>x.classList.toggle('active',x===b));renderList();}));
$('#exportNotes').addEventListener('click',exportFeedback);
$('#notesOnly').addEventListener('change',renderList);
$('#content').addEventListener('input',e=>{
 const k=e.target.dataset.comment;
 if(k===undefined)return;
 const u=current(),target=k==='unit'?u:activeLoad(u).slots[Number(k)];
 const before=hasNote(target);
 if(e.target.value)target.comment=e.target.value;else delete target.comment;
 changed();
 if(before!==hasNote(target)){
  renderList();
  const choice=$('#loadoutSelect')?.selectedOptions[0];
  if(choice)choice.textContent=(annotated(activeLoad(u))?'● ':'')+choice.textContent.replace(/^● /,'');
 }
});
$('#search').addEventListener('input',renderList);$('#alternatives').addEventListener('change',renderList);$('#liveOnly').addEventListener('change',renderList);
$('#unitList').addEventListener('click',e=>{const b=e.target.closest('[data-unit]');if(b)selectUnit(b.dataset.unit);});
document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click',()=>{tab=b.dataset.tab;document.querySelectorAll('[data-tab]').forEach(x=>x.classList.toggle('active',x===b));render();}));
$('#content').addEventListener('dblclick',e=>{const el=e.target.closest('[data-edit]');if(el)inlineEdit(el);});
$('#content').addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.matches('[data-edit]'))inlineEdit(e.target);});
$('#content').addEventListener('change',e=>{
 if(e.target.id==='loadoutSelect'){loadoutIndex=+e.target.value;render();}
 if(e.target.id==='awacsPreview'){preview=e.target.checked;render();}
 if(e.target.id==='localEW'){network.protected=e.target.checked;render();}
 if(e.target.dataset.spectrum!==undefined)e.target.value=Math.max(0,Math.min(100,Number(e.target.value)||0));
});
$('#content').addEventListener('input',e=>{
 const key=e.target.dataset.spectrum;
 if(key===undefined)return;
 const v=Math.max(0,Math.min(100,Number(e.target.value)||0));
 if(key==='aew')network.aew=v;else network.jammers[+key]=v;
 // Preserve focus and tab order when entering multiple jammer strengths.
 const updated=document.createElement('div');
 updated.innerHTML=card(current());
 for(const selector of ['.spectrum-line:last-child','.stats-grid','.weapon-row']){
  const visible=$('#content '+selector),next=updated.querySelector(selector);
  if(visible&&next)visible.replaceWith(next);
 }
});
$('#content').addEventListener('click',e=>{const b=e.target.closest('[data-action]');if(b)action(b).catch(err=>toast(err.message,true));});
$('#applyEdit').addEventListener('click',()=>{
 if(!$('#editForm').reportValidity())return;
 try{editApply();$('#editDialog').close();}
 catch(e){$('#editNote').textContent=e.message;}
});
$('#editForm').addEventListener('input',e=>updateHint(e.target));
$('#editForm').addEventListener('submit',e=>e.preventDefault());
['closeEdit','cancelEdit'].forEach(id=>$('#'+id).addEventListener('click',()=>$('#editDialog').close()));
$('#closeReport').addEventListener('click',()=>$('#reportDialog').close());$('#closeMechanisms').addEventListener('click',()=>$('#mechanismDialog').close());
$('#save').addEventListener('click',save);$('#validate').addEventListener('click',report);$('#mechanisms').addEventListener('click',showMechanisms);
$('#undo').addEventListener('click',()=>{doc=clone(initial);dirty=false;$('#dirty').textContent='已保存';$('#dirty').className='';maps();render();toast('未保存编辑已撤销');});
$('#mechanismBody').addEventListener('click',async e=>{try{const b=e.target.closest('button');if(!b)return;if(b.dataset.mechanism){const m=mechanismMap[b.dataset.mechanism];if(m.id==='fpv')return editFPV(null);openEditor(m.name,paramSpecs(m.parameters),m.parameters,v=>{m.parameters=v;showMechanisms();});}if(b.dataset.reference){const m=mechanismMap[b.dataset.reference];m.parameters=clone(m.reference_parameters);changed();showMechanisms();}if(b.id==='refreshMechanisms'){const r=await post('/api/refresh-reference',{document:doc});doc.mechanisms=r.mechanisms;maps();changed();showMechanisms();toast(r.reference_mode==='bundled'?'已载入随包机制参考':'机制参考已刷新');}}catch(err){toast(err.message,true);}});
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();save();}});
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue='';}});
start();
