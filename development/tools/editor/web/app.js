'use strict';
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const clean = v => String(v ?? '').replace(/#\w+\s*/g, '').trim();
function originalUnitName(current, original) {
  const name = clean(original);
  return name && clean(current) !== name ? `<span class="original-unit-name">（原版：${esc(name)}）</span>` : '';
}
const clone = v => structuredClone(v);
const fmt = v => v==null ? '—' : typeof v === 'number' ? Number(v.toFixed(2)).toLocaleString('en-US', {maximumFractionDigits:2}) : clean(v);
const state = {category:'', country:'CHI', side:'', q:'', sort:'name', modifiedOnly:false, limit:120, selected:null, detail:null, saved:null, values:{}, loadout:{add:[],remove:[]}, busy:false, token:'', revision:'', fields:[], catalogue:[], changes:[], countries:{}, categories:{}, donor:null, donors:[], donorQuery:'', donorOffset:0, donorTotal:0, tab:'card'};
let toastTimer, searchTimer, donorTimer, donorSerial=0, unitSerial=0;

function toast(message, error=false) {
  clearTimeout(toastTimer);
  $('toast').textContent = message;
  $('toast').classList.toggle('error', error);
  $('toast').hidden = false;
  toastTimer = setTimeout(() => $('toast').hidden = true, error ? 17000 : 4500);
}
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json','X-RD-Token':state.token}, body:JSON.stringify(body)});
  const data = await r.json();
  if (!r.ok) throw Error(data.error || `请求失败 (${r.status})`);
  return data;
}
function dirty() {
  return state.saved && (JSON.stringify(state.values) !== JSON.stringify(state.saved.values) || JSON.stringify(state.loadout) !== JSON.stringify(state.saved.loadout));
}
function payload() {
  return {revision:state.revision, values:Object.fromEntries(Object.entries(state.values).filter(([,v]) => v !== null)), loadout:state.loadout};
}
function updateSaveState() {
  const changed = dirty();
  $('saveState').textContent = state.busy ? '处理中…' : changed ? '草稿未保存' : '已保存到配方';
  $('saveState').className = changed ? 'dirty' : 'saved';
  $('saveBtn').disabled = !changed || state.busy;
  $('undoBtn').disabled = !changed || state.busy;
  $('buildBtn').disabled = changed || state.busy || state.buildRunning;
  $('changeCount').textContent = state.changes.length;
}
function renderCategories() {
  $('categoryNav').innerHTML = [['','全部单位'], ...Object.entries(state.categories)].map(([k,v]) => `<button class="category-button ${state.category===k?'active':''}" data-category="${k}"><span>${v}</span><small>${k||'ALL UNITS'}</small></button>`).join('');
}
function filteredUnits() {
  const terms = state.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  return state.catalogue.filter(u => (!state.category || state.category === u.category) && (!state.country || state.country === u.country) && (!state.side || state.side === u.side) && (!state.modifiedOnly || u.modified) && terms.every(t => `${u.name} ${u.original} ${u.debug} ${u.id} ${state.countries[u.country]} ${u.country}`.toLowerCase().includes(t))).sort((a,b) => state.sort==='price' ? a.price-b.price || clean(a.name).localeCompare(clean(b.name)) : state.sort==='year' ? (b.year||0)-(a.year||0) : clean(a.name).localeCompare(clean(b.name)));
}
function renderList(keepScroll=false) {
  const list = $('unitList'), scroll = keepScroll ? list.scrollTop : 0;
  const rows = filteredUnits();
  $('resultsCount').textContent = `${rows.length} 个单位`;
  $('totalCount').textContent = state.catalogue.length.toLocaleString('en-US');
  list.innerHTML = rows.length ? rows.slice(0,state.limit).map(u => `<button class="unit-option ${u.id===state.selected?'selected':''}" role="option" aria-selected="${u.id===state.selected}" data-unit="${u.id}" title="${esc(u.original)} · #${u.id}"><span class="country-code ${u.side==='RED'?'red':''}">${esc(u.country)}</span><span class="unit-copy"><strong>${u.modified?'<i class="mod-dot"></i>':''}${esc(clean(u.name))}${originalUnitName(u.name,u.original)}</strong><small>${state.categories[u.category]} <span> / </span> ${u.year??'—'}${u.editor?' · 已编辑':''}</small></span><span class="unit-price">${fmt(u.price)}</span></button>`).join('') : '<div class="empty-list">没有匹配单位<br>调整分类、国家或搜索词</div>';
  if (rows.length > state.limit) list.insertAdjacentHTML('beforeend', `<button class="quiet" id="moreUnits" style="width:100%;margin:8px 0">继续显示 ${Math.min(120,rows.length-state.limit)} 个单位</button>`);
  list.scrollTop = scroll;
}
function resetFilters() { state.limit=120; renderList(); }
async function selectUnit(uid, force=false) {
  if (state.busy) return;
  if (!force && uid === state.selected) return;
  if (!force && dirty() && !confirm('当前单位有未保存草稿。放弃草稿并切换单位？')) return;
  const serial=++unitSerial;
  try {
    const d=await api(`/api/units/${uid}`);
    if(serial!==unitSerial) return;
    state.selected=uid; state.detail=d; state.saved=clone(d); state.values=clone(d.values); state.loadout=clone(d.loadout); state.revision=d.revision;
    renderList(true); renderCard(); updateSaveState();
    $('cardViewport').scrollTo(0,0);
    if(state.tab==='raw') await loadRaw();
  } catch(e) { toast(e.message,true); }
}
function editable(key, content, classes='') {
  const value = state.values[key], supported = value !== null && value !== undefined;
  const spec=state.fields.find(s=>s.key===key);
  const project=state.detail?.project[key], vanilla=state.detail?.vanilla[key];
  const title = supported ? `双击编辑${spec?.label||''} · 配方 ${fmt(project)} · 原版 ${fmt(vanilla)}${spec?.help?'\n'+spec.help:''}` : '该单位没有此项数据';
  return `<span class="${supported?'editable ':''}${supported&&value!==project?'changed ':''}${classes}" ${supported?`data-edit="${key}" tabindex="0" role="button" aria-label="编辑${esc(spec?.label)}，当前 ${esc(value)}"`:''} title="${esc(title)}">${content}</span>`;
}
function stat(key, label, unit) {
  const spec=state.fields.find(s=>s.key===key), v=state.values[key];
  if(unit===undefined) unit=spec?.unit||'';
  return `<div class="unit-stat"><label>${label||spec?.label}</label>${editable(key, v==null?'N/A':`${esc(key==='year'?String(v):fmt(v))}<small>${esc(unit)}</small>`, 'stat-value '+(v==null?'na':''))}</div>`;
}
function weaponStat(label, value, unit='', scale=100, orange=false, weapon=null, spec=null) {
  const missing = value==null;
  return `<div class="weapon-stat"><label>${label}</label><div class="weapon-measure"><div class="stat-bar"><i style="width:${missing?0:Math.min(100,Math.max(0,value/scale*100))}%"></i></div><strong class="${missing?'na':orange?'orange':''}">${weapon && !missing ? weaponEditable(weapon,spec,value,unit) : missing?'N/A':esc(fmt(value))+(unit?' '+esc(unit):'')}</strong></div></div>`;
}
function weaponCard(w, index) {
  return `<section class="weapon-card"><div class="weapon-head"><div class="weapon-title"><strong>${esc(clean(w.name))}</strong><button data-remove="${esc(w.key)}" title="移除此具体挂载" aria-label="移除 ${esc(clean(w.name))}">×</button></div><div class="weapon-type" title="${esc(w.type)}">${esc(clean(w.caliber||w.type))}${w.smoke?' / SMOKE':''}</div><div class="weapon-meta"><span>${w.rounds==null?'携弹量 —':fmt(w.rounds)+' 发'} · 挂点 ${w.turret+1}</span>${w.added?'<span class="new-tag">新增</span>':`<span>组 ${w.group??index}</span>`}</div></div>
    ${weaponActions(w)}${state.weaponFields.map(s=>weaponStat(s.label,w[s.key],s.unit,s.scale,s.orange,w,s)).join('')}<div class="weapon-foot">AMMO ${esc(w.ammo_id)} / MOUNT ${esc(w.mount_id)}</div></section>`;
}
function renderCard() {
  const d=state.detail;
  if(!d) return;
  const category=state.categories[d.category], country=state.countries[d.country];
  $('breadcrumb').textContent = `军械库 / ${country} / ${category}`;
  const ship=d.ship, width=Math.max(920,d.weapons.length*232);
  $('card').style.width=width+'px';
  $('card').style.setProperty('--viewport-width', $('cardViewport').clientWidth+'px');
  $('card').innerHTML=`<div class="card-head"><span class="country-code ${state.catalogue.find(u=>u.id===d.id)?.side==='RED'?'red':''}">${esc(d.country)}</span><div class="card-price">${editable('price',esc(fmt(state.values.price)))}<small>分</small></div><div class="card-title"><h1>${editable('name',esc(clean(state.values.name)))}${originalUnitName(state.values.name,d.vanilla.name)}</h1><small>${esc(country)} / ${esc(category)} &nbsp; · &nbsp; UNIT ${d.id}</small></div><div class="card-year"><small>服役年份</small>${editable('year',esc(state.values.year??'—'))}</div></div>
    <div class="sheet-toolbar"><div><strong>武器系统</strong><small>${d.weapons.length} 个具体挂载 · 横向滚动查看全部武器</small></div><button id="addWeaponBtn" ${!d.turrets.length?'disabled':''}>＋ 添加武器</button></div>
    <div class="weapon-rack">${d.weapons.length?d.weapons.map(weaponCard).join(''):'<div class="unarmed">未装备武器<br><small>可从原版单位复制武器到已有挂载位置</small></div>'}</div>
    <section class="unit-lower"><div class="vehicle-view"><img src="/portraits/${d.id}.webp" alt="${esc(clean(d.name))} 当前立绘"><div class="image-caption">${esc(country)} / ${esc(category)} &nbsp; · &nbsp; 当前单位立绘</div></div><div class="armor-panel"><h3 class="section-title">装甲 <span>ARMOR</span></h3>${[['fronts','正面'],['sides','侧面'],['rear','后部'],['top','顶部']].map(([side,label])=>{const key='armor_'+(side==='fronts'?'front':side);const v=state.values[key];return `<div class="armor-row"><span>${label}</span>${editable(key,v==null?'—':fmt(v),'armor-value')}</div>`}).join('')}</div></section>
    <section class="unit-stats"><div class="stat-column"><h3 class="section-title">生存能力 <span>SURVIVABILITY</span></h3>${stat('hp')}${stat('ecm')}${stat('stealth')}${stat('production_time')}</div><div class="stat-column"><h3 class="section-title">机动性能 <span>MOBILITY</span></h3>${stat('speed',ship?'航速':'越野 / 基础速度',ship?'kt':'km/h')}${stat('road_speed')}${stat('combat_speed',ship?'战斗航速':'战斗速度',ship?'kt':'km/h')}${stat('fuel')}</div><div class="stat-column"><h3 class="section-title">侦察与部署 <span>RECON & DEPLOYMENT</span></h3>${stat('optics')}${stat('air_optics')}${stat('packs')}${stat('year')}</div></section>
    <section class="availability"><h3 class="section-title">各熟练度可用数量 <span>AVAILABILITY</span></h3><div class="availability-row">${['新兵','受训','熟练','老练','精英'].map((label,i)=>`<div class="availability-cell"><label>${label}</label>${editable('available_'+i,fmt(state.values['available_'+i]),'stat-value')}<small>每张卡</small></div>`).join('')}</div></section>
    <div class="sheet-notes"><span>蓝色武器数值支持双击编辑。弹药参数、重新绑定及另存入口位于每栏上方。</span><button id="resetUnitBtn" title="保留现有 Mod 配方，清除该单位的编辑器修改">清除该单位编辑器修改</button></div>`;
  updateSaveState();
}
function beginEdit(el) {
  if(state.busy || el.querySelector('input')) return;
  const key=el.dataset.edit, spec=state.fields.find(s=>s.key===key), value=state.values[key];
  if(value==null || !spec) return;
  const input=document.createElement('input');
  input.className='inline-editor'; input.type=key==='name'?'text':'number'; input.value=value;
  input.setAttribute('aria-label',spec.label);
  if(key!=='name'){input.min=spec.min;input.max=spec.max;input.step=spec.step;}
  else input.maxLength=120;
  el.replaceChildren(input); input.focus(); input.select();
  let ended=false;
  function finish(cancel=false) {
    if(ended) return;
    let next=key==='name'?input.value.trim():Number(input.value);
    if(!cancel && (key==='name'?!next:input.value.trim()===''||!Number.isFinite(next)||next<spec.min||next>spec.max||(spec.integer&&!Number.isInteger(next)))) {toast(`${spec.label}输入无效${key==='name'?'':`，范围 ${spec.min}–${spec.max}${spec.integer?'，需填整数':''}`}。`,true);input.focus();return;}
    ended=true;
    if(!cancel) state.values[key]=next;
    const viewport=$('cardViewport'), x=viewport.scrollLeft,y=viewport.scrollTop;
    renderCard(); viewport.scrollLeft=x;viewport.scrollTop=y;
  }
  input.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();e.stopPropagation();finish();}if(e.key==='Escape'){e.preventDefault();e.stopPropagation();finish(true);}});
  input.addEventListener('blur',()=>finish());
}
async function saveUnit() {
  if(!dirty()||state.busy) return;
  state.busy=true;updateSaveState();
  try {
    const result=await api(`/api/units/${state.selected}`,payload());
    state.catalogue=result.catalogue;state.changes=result.changes;
    state.detail=result.detail;state.saved=clone(result.detail);state.values=clone(result.detail.values);state.loadout=clone(result.detail.loadout);state.revision=result.detail.revision;
    renderCard();renderList(true);toast('单位数据和武器配置已保存。');
  } catch(e) {toast(e.message,true);} finally {state.busy=false;updateSaveState();}
}
async function previewLoadout(before) {
  state.busy=true;updateSaveState();
  try {
    const d=await api(`/api/preview/${state.selected}`,payload());state.detail=d;renderCard();
  } catch(e) {state.loadout=before;toast(e.message,true);} finally {state.busy=false;updateSaveState();}
}
async function removeWeapon(key) {
  if(state.busy) return;
  const before=clone(state.loadout);
  if(key.startsWith('added:')) state.loadout.add=state.loadout.add.filter(x=>'added:'+x.id!==key);
  else if(!state.loadout.remove.includes(key)) state.loadout.remove.push(key);
  await previewLoadout(before);
}
async function loadRaw() {
  $('rawPanel').innerHTML='<div class="loading">读取详细数据…</div>';
  try {const d=await api(`/api/raw/${state.selected}`);$('rawPanel').innerHTML='<div class="raw-note">当前已保存配方的模块与原始字段。此面板先提供检视，后续可扩展隐藏字段、弹药、动作和模型挂点编辑。</div>'+`<details open><summary>单位描述符</summary><pre>${esc(JSON.stringify(d.unit,null,2))}</pre></details>`+(d.weapons||[]).map((w,i)=>`<details><summary>武器 ${i+1} · ${esc(clean(w.name))} · 挂载 / 弹药 / 命中规则</summary><pre>${esc(JSON.stringify(w,null,2))}</pre></details>`).join('')+d.modules.map(m=>`<details><summary>${esc(m.name)} · ${esc(m.type)} · ${esc(m.object)}</summary><pre>${esc(JSON.stringify(m.fields,null,2))}</pre></details>`).join('');}catch(e){$('rawPanel').textContent=e.message;}
}
function showTab(tab) {
  state.tab=tab;document.querySelectorAll('.tab').forEach(b=>b.classList.toggle('active',b.dataset.tab===tab));$('cardViewport').hidden=tab!=='card';$('rawPanel').hidden=tab!=='raw';if(tab==='raw')loadRaw();
}
async function searchDonors(more=false) {
  const serial=++donorSerial, query=$('weaponSearch').value;
  if(!more){state.donors=[];state.donorOffset=0;state.donorQuery=query;}
  try {
    const r=await api('/api/weapons?q='+encodeURIComponent(query)+'&offset='+state.donorOffset);
    if(serial!==donorSerial)return;
    state.donors.push(...r.rows);state.donorOffset=state.donors.length;state.donorTotal=r.total;renderDonors();
  }catch(e){toast(e.message,true);}
}
function renderDonors() {
  $('donorCount').textContent=`${state.donorTotal} 个武器条目 · 已显示 ${state.donors.length} 个`;
  $('donorList').innerHTML=state.donors.length?state.donors.map(d=>`<button class="donor-option ${state.donor?.key===d.key?'active':''}" data-donor="${esc(d.key)}"><span class="country-code">${esc(d.country)}</span><span class="donor-copy"><strong>${esc(clean(d.name))}</strong>${resourceSummary(d)}<div class="donor-stats">射程 ${d.ground==null?'—':fmt(d.ground)+' m'} / 命中 ${d.accuracy==null?'—':fmt(d.accuracy)+'%'} / 瞄准 ${d.aim==null?'—':fmt(d.aim)+'s'} · 挂点 ${d.turret+1}.${d.mount+1}</div></span></button>`).join(''):'<div class="empty-list">没有匹配的原版武器</div>';
  $('moreWeapons').hidden=state.donors.length>=state.donorTotal;
}
function selectDonor(key) {
  const d=state.donors.find(x=>x.key===key);if(!d)return;
  state.donor=d;renderDonors();
  $('donorDetail').className='';
  $('donorDetail').innerHTML=`<small>${d.custom?'自定义武器':'原版具体挂载'} / 独立复制</small><h3>${esc(clean(d.name))}</h3><div class="donor-source">${resourceSummary(d)}<br><small>UNIT ${d.source_id} / AMMO ${d.ammo_id}</small></div><div class="donor-specs">对地射程 <b>${d.ground==null?'—':fmt(d.ground)+' m'}</b><br>命中率 <b>${d.accuracy==null?'—':fmt(d.accuracy)+'%'}</b><br>射速 <b>${d.rate==null?'—':fmt(d.rate)+' 发/分'}</b><br>瞄准时间 <b>${d.aim==null?'—':fmt(d.aim)+' s'}</b></div>`;
  $('stockHelp').textContent=`每组 ${d.rounds??'—'} 发；按所选弹种计算携弹量。`;
  $('addWeaponConfirm').disabled=false;
}
async function openWeapons() {
  if(!state.detail?.turrets.length||state.busy)return;
  state.donor=null;state.donors=[];$('donorDetail').className='donor-placeholder';$('donorDetail').innerHTML='选择左侧武器<br><small>同名武器的不同原版挂载分别列出</small>';$('addWeaponConfirm').disabled=true;
  $('targetTurret').innerHTML=state.detail.turrets.map(t=>`<option value="${t.id}">${esc(t.name)} · ${esc(t.hint)}</option>`).join('');
  $('weaponStock').value=10;$('weaponSearch').value='';$('weaponDialog').showModal();await searchDonors();$('weaponSearch').focus();
}
async function confirmWeapon() {
  if(!state.donor||state.busy)return;
  const stock=Number($('weaponStock').value);
  if(!Number.isInteger(stock)||stock<1||stock>999){toast('弹药基数应为 1–999 的整数。',true);return;}
  const before=clone(state.loadout);
  const id=crypto.randomUUID().replaceAll('-','').slice(0,12);
  state.loadout.add.push({id,source:state.donor.key,turret:Number($('targetTurret').value),stock});
  $('weaponDialog').close();await previewLoadout(before);
}
function showChanges() {
  $('changesList').innerHTML=state.changes.length?state.changes.map(c=>`<div class="change-row"><b>${esc(clean(c.name))}</b><span>${esc(c.field)}</span><span>${esc(c.before)}</span><span>→</span><span class="after">${esc(c.after)}</span></div>`).join(''):'<div class="empty-list">尚无编辑器修改</div>';
  $('changesDialog').showModal();
}
async function build() {
  if(dirty()){toast('请先保存当前单位。',true);return;}
  try {
    await api('/api/build',{revision:state.revision});state.buildRunning=true;updateSaveState();$('buildBtn').textContent='正在构建…';$('footerStatus').textContent='正在生成并校验发布包';pollBuild();
  }catch(e){toast(e.message,true);}
}
async function pollBuild() {
  try{
    const b=await api('/api/build');
    if(b.state==='running'){setTimeout(pollBuild,1200);return;}
    state.buildRunning=false;$('buildBtn').textContent='构建发布包';updateSaveState();
    if(b.state==='done'){$('footerStatus').textContent='发布包已就绪 · 可打开控制器注入';toast(b.message+'\n'+b.output);}
    else{$('footerStatus').textContent='构建失败，开发配方已保留';toast(b.message||'构建失败',true);}
  }catch(e){state.buildRunning=false;updateSaveState();toast(e.message,true);}
}

$('categoryNav').addEventListener('click',e=>{const b=e.target.closest('[data-category]');if(!b)return;state.category=b.dataset.category;renderCategories();resetFilters();});
$('unitList').addEventListener('click',e=>{const b=e.target.closest('[data-unit]');if(b)selectUnit(Number(b.dataset.unit));if(e.target.id==='moreUnits'){state.limit+=120;renderList(true);}});
$('search').addEventListener('input',()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>{state.q=$('search').value;resetFilters();},100);});
for(const id of ['country','side','sort']) $(id).addEventListener('change',()=>{state[id]=$(id).value;resetFilters();});
$('modifiedOnly').addEventListener('change',()=>{state.modifiedOnly=$('modifiedOnly').checked;resetFilters();});
$('card').addEventListener('dblclick',e=>{const cell=e.target.closest('[data-edit]');if(cell)beginEdit(cell);});
$('card').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.target.matches('input')){const cell=e.target.closest('[data-edit]');if(cell){e.preventDefault();beginEdit(cell);}}});
$('card').addEventListener('click',async e=>{const remove=e.target.closest('[data-remove]');if(remove)await removeWeapon(remove.dataset.remove);if(e.target.id==='addWeaponBtn')openWeapons();if(e.target.id==='resetUnitBtn'&&!state.busy){if(!confirm('清除该单位的编辑器修改？现有 Mod 配方会保留，保存后生效。'))return;state.values=clone(state.detail.project);const before=clone(state.loadout);state.loadout={add:[],remove:[]};await previewLoadout(before);}});
$('saveBtn').addEventListener('click',saveUnit);
$('undoBtn').addEventListener('click',()=>{state.detail=clone(state.saved);state.values=clone(state.saved.values);state.loadout=clone(state.saved.loadout);renderCard();});
document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click',()=>showTab(b.dataset.tab)));
document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',()=>$(b.dataset.close).close()));
$('weaponSearch').addEventListener('input',()=>{clearTimeout(donorTimer);donorTimer=setTimeout(()=>searchDonors(),180);});
$('moreWeapons').addEventListener('click',()=>searchDonors(true));
$('donorList').addEventListener('click',e=>{const row=e.target.closest('[data-donor]');if(row)selectDonor(row.dataset.donor);});
$('addWeaponConfirm').addEventListener('click',confirmWeapon);
$('changesBtn').addEventListener('click',showChanges);
$('buildBtn').addEventListener('click',build);
$('controllerBtn').addEventListener('click',async()=>{try{await api('/api/controller',{});toast('控制器已打开。');}catch(e){toast(e.message,true);}});
window.addEventListener('beforeunload',e=>{if(dirty()){e.preventDefault();e.returnValue='';}});
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();document.activeElement?.blur();saveUnit();}if(e.key==='/'&&!e.target.matches('input,select')&&!document.querySelector('dialog[open]')){e.preventDefault();$('search').focus();}});
new ResizeObserver(()=>{$('card').style.setProperty('--viewport-width',$('cardViewport').clientWidth+'px');}).observe($('cardViewport'));

document.addEventListener('DOMContentLoaded',async function init(){
  try{
    const data=await api('/api/bootstrap');Object.assign(state,{token:data.token,revision:data.revision,fields:data.fields,weaponFields:data.weapon_fields,ammoFields:data.ammo_fields,catalogue:data.catalogue,changes:data.changes,countries:data.countries,categories:data.categories});
    const requested=Number(new URLSearchParams(location.search).get('unit'));
    const initial=state.catalogue.find(u=>u.id===requested)?.id||20067;
    state.country=state.catalogue.find(u=>u.id===initial)?.country||'CHI';
    $('country').innerHTML='<option value="">全部国家</option>'+Object.entries(data.countries).map(([k,v])=>`<option value="${k}">${v}</option>`).join('');$('country').value=state.country;
    renderCategories();renderList();await selectUnit(initial,true);
    if(data.build.state==='running'){state.buildRunning=true;updateSaveState();pollBuild();}
  }catch(e){$('card').innerHTML='<div class="loading">'+esc(e.message)+'</div>';toast(e.message,true);}
});
