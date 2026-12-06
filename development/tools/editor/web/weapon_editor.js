'use strict';
// Weapon edits travel with the unit draft. Library saves create independent,
// immutable snapshots and immediately advance the project revision.
let ammoRows=[], ammoChoice=null, ammoSerial=0, ammoTimer, resourceMount=null, saveKind='weapons';

function weaponEditable(w,s,value,unit) {
  return `<span class="editable" data-weapon-edit="${esc(w.key)}" data-weapon-field="${s.key}" tabindex="0" role="button" aria-label="编辑武器${esc(s.label)}，当前 ${esc(value)}" title="双击编辑${esc(s.label)}${s.help?' · '+esc(s.help):''}">${esc(fmt(value))}${unit?' '+esc(unit):''}</span>`;
}
function weaponActions(w) {
  return `<div class="weapon-actions"><small>${esc(w.weapon_subclass)} · ${esc(w.damage_type)} · 主目标 ${esc(w.primary_target)}<br>弹药：${esc(w.ammo_label||w.name)}</small><button data-ammo-edit="${esc(w.key)}">编辑弹药数据</button><button data-ammo-bind="${esc(w.key)}">重新设置弹药</button><button data-resource-save="weapons" data-mount="${esc(w.key)}">保存为新武器</button><button data-resource-save="ammo" data-mount="${esc(w.key)}">保存为新弹药</button></div>`;
}
function resourceSummary(d) {
  return `<small>${d.custom?'自定义 · 来源':'原版装备'}：${esc(clean(d.source_unit))} · ${esc(state.countries[d.country]||d.country)}</small><div class="resource-class">${esc(d.weapon_class)} / ${esc(d.weapon_subclass)}</div><small>可攻击：${esc((d.targets||[]).join(" / ")||"无")}</small><div class="donor-stats" title="分类按弹种和载具推定。威力为基础 AP / HE 指标，实际伤害取决于目标、装甲和距离；命中率未计经验等修正。">主目标 ${esc(d.primary_target)} · 威力 <b>${esc(d.primary_damage)}</b><br>准度 ${esc(d.precision)}</div>`;
}
function weaponEdit(key) {
  state.loadout.edit ||= {};
  return state.loadout.edit[key] ||= {weapon:{},ammo:{}};
}
async function changeWeapon(key, changes, group='weapon') {
  const before=clone(state.loadout), edit=weaponEdit(key);
  edit[group] ||= {};
  const other=group==='weapon'?'ammo':'weapon';edit[other] ||= {};
  for(const field of Object.keys(changes))delete edit[other][field];
  if(group==='weapon')for(const [field,target] of Object.entries({land_range:'target_ground',ship_range:'target_ship',helo:'target_helo',air:'target_air'}))if(field in changes)edit.ammo[target]=changes[field]>0;
  if(group==='ammo'&&('damage_type' in changes||'penetration' in changes))delete edit.weapon.ap;
  if(group==='weapon') {
    if('rate' in changes) for(const field of ['shot_interval','salvo_interval'])delete edit.weapon[field];
    if(['shot_interval','salvo_interval','salvo_shots','display_rounds'].some(k=>k in changes))delete edit.weapon.rate;
  }
  Object.assign(edit[group],changes);
  await previewLoadout(before);
  return JSON.stringify(state.loadout)!==JSON.stringify(before);
}
function beginWeaponEdit(el) {
  if(state.busy||el.querySelector('input'))return;
  const key=el.dataset.weaponEdit, field=el.dataset.weaponField, w=state.detail.weapons.find(w=>w.key===key), s=state.weaponFields.find(s=>s.key===field);
  if(!w||!s||w[field]==null)return;
  const input=document.createElement('input');input.className='inline-editor';input.type='number';input.value=w[field];input.min=s.min;input.max=s.max;input.step=s.step;input.setAttribute('aria-label','武器'+s.label);
  el.replaceChildren(input);input.focus();input.select();let ended=false;
  async function finish(cancel=false) {
    if(ended)return;const value=Number(input.value);
    if(!cancel&&(input.value.trim()===''||!Number.isFinite(value)||value<s.min||value>s.max||(s.integer&&!Number.isInteger(value)))){toast(s.label+'超出允许范围。',true);input.focus();return;}
    ended=true;
    if(cancel||value===w[field]){renderCard();return;}
    const viewport=$('cardViewport'), x=viewport.scrollLeft,y=viewport.scrollTop;
    await changeWeapon(key,{[field]:value});viewport.scrollLeft=x;viewport.scrollTop=y;
  }
  input.addEventListener('keydown',e=>{if(['Enter','Escape'].includes(e.key)){e.preventDefault();e.stopPropagation();finish(e.key==='Escape');}});
  input.addEventListener('blur',()=>finish());
}

document.body.insertAdjacentHTML('beforeend', `
<dialog id="ammoEditDialog" class="ammo-edit-dialog"><div class="dialog-heading"><div><small>AMMUNITION / CURRENT MOUNT</small><h2>编辑所使用弹药数据</h2></div><button class="icon-button" data-arsenal-close="ammoEditDialog" aria-label="关闭弹药编辑">×</button></div><p class="arsenal-note" id="ammoEditNote"></p><div id="ammoFields" class="ammo-field-grid"></div><div class="arsenal-footer"><span>修改进入当前单位草稿。保存单位后参与构建。</span><button id="ammoApply" class="primary">应用到武器草稿</button></div></dialog>
<dialog id="ammoSearchDialog" class="weapon-dialog"><div class="dialog-heading"><div><small>AMMUNITION / LIBRARY</small><h2>为武器重新设置弹药</h2></div><button class="icon-button" data-arsenal-close="ammoSearchDialog" aria-label="关闭弹药搜索">×</button></div><div class="weapon-browser"><section class="donor-list-panel"><div class="searchbox"><input id="ammoSearch" type="search" placeholder="弹药名称、分类、所属单位、国家、AP…" aria-label="搜索弹药"></div><div id="ammoCount" class="donor-meta"></div><div id="ammoList" class="donor-list"></div><button id="ammoMore" class="quiet" hidden>加载更多弹药</button></section><section class="donor-detail"><div id="ammoDetail">选择左侧弹药</div><p class="arsenal-note">红龙的弹药还包含射程、射速和瞄准数据。重新绑定会载入所选弹种的数据，保留当前挂载已有的显式编辑值。导弹模型和发射动作仍受单位现有素材限制。</p><button id="ammoBindConfirm" class="primary" disabled>使用所选弹药</button></section></div></dialog>
<dialog id="resourceSaveDialog" class="resource-save-dialog"><div class="dialog-heading"><h2 id="resourceSaveTitle">保存为新武器</h2><button class="icon-button" data-arsenal-close="resourceSaveDialog" aria-label="关闭另存">×</button></div><label class="resource-name">资源名称<input id="resourceName" type="text" maxlength="120" aria-label="新资源名称"></label><p class="arsenal-note">保存当前挂载的有效数据为独立副本，立即进入搜索库。单位草稿仍需点击“保存单位”。</p><button id="resourceSaveConfirm" class="primary">保存到资源库</button></dialog>`);

function openAmmoEdit(key) {
  if(state.busy)return;
  const w=state.detail.weapons.find(w=>w.key===key);if(!w)return;
  resourceMount=key;
  $('ammoEditNote').textContent=`${clean(w.name)} · 当前弹药 ${clean(w.ammo_label||w.name)}。飞行速度、加速度显示游戏引擎原始值；半径和散布按射程比例换算。无独立导弹模块的弹种不提供导弹加速度。`;
  const rangeKeys={target_ground:'land_range',target_ship:'ship_range',target_helo:'helo',target_air:'air'};
  $('ammoFields').innerHTML=state.ammoFields.filter(s=>!Object.values(rangeKeys).includes(s.key)).map(s=>{
    const v=w.ammo_values[s.key];
    if(s.kind==='checkbox'){
      const rk=rangeKeys[s.key],range=state.ammoFields.find(x=>x.key===rk);
      return `<div class="ammo-field ammo-target"><label><input data-ammo-field="${s.key}" type="checkbox" aria-label="${esc(s.label)}" ${v?'checked':''}> ${esc(s.label)}</label><label>对应射程 m <input data-ammo-field="${rk}" data-target-range="${s.key}" type="number" aria-label="弹药${esc(range.label)}" min="0" max="${range.max}" step="0.1" value="${w.ammo_values[rk]??0}" ${v?'':'disabled'}></label></div>`;
    }
    const control=s.kind==='select'?`<select data-ammo-field="${s.key}" aria-label="弹药${esc(s.label)}">${v==='OTHER'?'<option value="OTHER">其他原版类型（保留）</option>':''}${s.choices.map(([key,label])=>`<option value="${key}" ${key===v?'selected':''}>${esc(label)}</option>`).join('')}</select>`:`<input data-ammo-field="${s.key}" type="number" aria-label="弹药${esc(s.label)}" min="${s.min}" max="${s.max}" step="${s.step}" ${v==null?'disabled placeholder="无此机制 / 未显式设置"':`value="${v}"`}>`;
    return `<label class="ammo-field" title="${esc(s.help||'')}"><span>${esc(s.label)} <small>${esc(s.unit)}</small></span>${control}</label>`;
  }).join('');
  $('ammoEditDialog').showModal();
}
async function applyAmmoEdit() {
  if(state.busy)return;
  const w=state.detail.weapons.find(w=>w.key===resourceMount);if(!w)return;
  const changes={};
  for(const input of $('ammoFields').querySelectorAll('input:not(:disabled),select')) {
    const key=input.dataset.ammoField,s=state.ammoFields.find(s=>s.key===key),value=s.kind==='checkbox'?input.checked:s.kind==='select'?input.value:Number(input.value);
    if(s.kind==='number'&&(input.value.trim()===''||!Number.isFinite(value)||value<s.min||value>s.max||(s.integer&&!Number.isInteger(value)))){toast(s.label+'超出允许范围。',true);input.focus();return;}
    if(s.kind==='checkbox'&&value&&Number($('ammoFields').querySelector(`[data-target-range="${key}"]`).value)<=0){toast('启用目标需要填写大于零的对应射程。',true);return;}
    if(value!==w.ammo_values[key])changes[key]=value;
  }
  if(Object.keys(changes).length)await changeWeapon(resourceMount,changes,'ammo');
  $('ammoEditDialog').close();
}
async function searchAmmo(more=false) {
  const serial=++ammoSerial,query=$('ammoSearch').value,offset=more?ammoRows.length:0;
  if(!more)ammoRows=[];
  try {
    const data=await api('/api/ammo?q='+encodeURIComponent(query)+'&offset='+offset);if(serial!==ammoSerial)return;
    ammoRows.push(...data.rows);$('ammoCount').textContent=`${data.total} 种弹药 · 已显示 ${ammoRows.length} 种`;
    $('ammoList').innerHTML=ammoRows.map(d=>`<button class="donor-option ${ammoChoice?.key===d.key?'active':''}" data-ammo-key="${esc(d.key)}"><span class="country-code">${esc(d.country)}</span><span class="donor-copy"><strong>${esc(clean(d.name))}</strong>${resourceSummary(d)}<div class="donor-stats">射程 ${fmt(d.ground)} m · 初速 ${fmt(d.initial_speed)} 引擎值</div></span></button>`).join('')||'<div class="empty-list">没有匹配弹药</div>';
    $('ammoMore').hidden=ammoRows.length>=data.total;
  }catch(e){toast(e.message,true);}
}
async function openAmmoSearch(key) {
  if(state.busy)return;resourceMount=key;ammoChoice=null;$('ammoBindConfirm').disabled=true;$('ammoDetail').textContent='选择左侧弹药';$('ammoSearch').value='';$('ammoSearchDialog').showModal();await searchAmmo();$('ammoSearch').focus();
}
function selectAmmo(key) {
  const d=ammoRows.find(d=>d.key===key);if(!d)return;ammoChoice=d;
  $('ammoDetail').innerHTML=`<h3>${esc(clean(d.name))}</h3>${resourceSummary(d)}<div class="donor-specs">初速 <b>${fmt(d.initial_speed)}</b><br>导弹最高速度 <b>${fmt(d.max_speed)}</b><br>导弹加速度 <b>${fmt(d.acceleration)}</b><br>爆炸半径 <b>${fmt(d.blast_radius)} m</b><br>压制半径 <b>${fmt(d.suppress_radius)} m</b><br>射程 <b>${fmt(d.ground)} m</b></div>${d.owners?`<details><summary>原版装备单位（${d.owners.length}）</summary>${d.owners.map(o=>`<p>${esc(state.countries[o.country]||o.country)} · ${esc(clean(o.name))} #${o.unit}</p>`).join('')}</details>`:''}`;
  $('ammoBindConfirm').disabled=false;
  $('ammoList').querySelectorAll('[data-ammo-key]').forEach(el=>el.classList.toggle('active',el.dataset.ammoKey===key));
}
async function bindAmmo() {
  if(!ammoChoice||state.busy)return;
  const before=clone(state.loadout);weaponEdit(resourceMount).ammo_source=ammoChoice.key;
  await previewLoadout(before);$('ammoSearchDialog').close();
}
function openSaveResource(key,kind) {
  if(state.busy)return;
  const w=state.detail.weapons.find(w=>w.key===key);if(!w)return;
  resourceMount=key;saveKind=kind;$('resourceSaveTitle').textContent=kind==='ammo'?'保存为新弹药':'保存为新武器';$('resourceName').value=clean(kind==='ammo'?w.ammo_label||w.name:w.name)+' 自定义';$('resourceSaveDialog').showModal();$('resourceName').focus();$('resourceName').select();
}
async function saveResource() {
  if(state.busy)return;const name=$('resourceName').value.trim();if(!name){$('resourceName').focus();return;}
  state.busy=true;updateSaveState();$('resourceSaveConfirm').disabled=true;
  try {
    const result=await api('/api/library/'+saveKind,{...payload(),unit:state.selected,mount:resourceMount,name});state.revision=result.revision;state.changes=result.changes;updateSaveState();$('resourceSaveDialog').close();toast(`已保存“${result.name}”，可在${saveKind==='ammo'?'弹药':'新增武器'}搜索中找到。`);
  }catch(e){toast(e.message,true);}finally{state.busy=false;$('resourceSaveConfirm').disabled=false;updateSaveState();}
}
$('card').addEventListener('dblclick',e=>{const el=e.target.closest('[data-weapon-edit]');if(el)beginWeaponEdit(el);});
$('card').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.target.matches('input')){const el=e.target.closest('[data-weapon-edit]');if(el){e.preventDefault();beginWeaponEdit(el);}}});
$('card').addEventListener('click',e=>{const a=e.target.closest('[data-ammo-edit]'),b=e.target.closest('[data-ammo-bind]'),s=e.target.closest('[data-resource-save]');if(a)openAmmoEdit(a.dataset.ammoEdit);if(b)openAmmoSearch(b.dataset.ammoBind);if(s)openSaveResource(s.dataset.mount,s.dataset.resourceSave);});
document.querySelectorAll('[data-arsenal-close]').forEach(b=>b.addEventListener('click',()=>$(b.dataset.arsenalClose).close()));
$('ammoApply').addEventListener('click',applyAmmoEdit);
$('ammoFields').addEventListener('change',e=>{
  const key=e.target.dataset.ammoField;
  if(e.target.type==='checkbox'){
    const range=$('ammoFields').querySelector(`[data-target-range="${key}"]`);if(range)range.disabled=!e.target.checked;
  }
  if(key==='damage_type'){
    const p=$('ammoFields').querySelector('[data-ammo-field="penetration"]');p.disabled=!['KE','HEAT'].includes(e.target.value);if(!p.disabled&&!p.value)p.value=1;
  }
});
$('ammoSearch').addEventListener('input',()=>{clearTimeout(ammoTimer);ammoTimer=setTimeout(()=>searchAmmo(),180);});
$('ammoMore').addEventListener('click',()=>searchAmmo(true));
$('ammoList').addEventListener('click',e=>{const row=e.target.closest('[data-ammo-key]');if(row)selectAmmo(row.dataset.ammoKey);});
$('ammoBindConfirm').addEventListener('click',bindAmmo);
$('resourceSaveConfirm').addEventListener('click',saveResource);
