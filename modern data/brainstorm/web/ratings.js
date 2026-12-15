// Build 131544, TModernWarfareUnitRatioDescriptor #115160. The panel
// takes the first inclusive upper bound and clamps to the last category.
const ratings=(()=>{
 const grades=['Bad','Poor','Medium','Good','Very Good','Exceptional'];
 const rows=[
  ['optics','对地侦察',[40,60,80,120,170,220]],
  ['air_optics','对空侦察',[20,40,80,150,300,500]],
  ['sea_optics','对海侦察',[40,60,80,120,170,220]],
  ['stealth','隐蔽',[0.5,1,1.5,2,2.5,3]]
 ];
 const bounds=Object.fromEntries(rows.map(([k,,b])=>[k,b]));
 function index(key,v){
  if(v==null||!bounds[key])return -1;
  const i=bounds[key].findIndex(limit=>v<=limit);
  return i<0?grades.length-1:i;
 }
 function grade(key,v){return grades[index(key,v)]??'N/A';}
 function size(v){
  return v==null?'N/A':v<=-.1?'Very small':v<=-.05?'Small':v<.05?'Medium':v<.1?'Big':'Very big';
 }
 function interval(b,i){
  if(!i)return '≤ '+b[0];
  if(i===grades.length-1)return '> '+b[i-1];
  return '('+b[i-1]+', '+b[i]+']';
 }
 function table(f){
  const cells=(values,active)=>values.map((v,i)=>'<td'+(i===active?' class="rated"':'')+'>'+v+'</td>').join('');
  const head=grades.map(g=>'<th scope="col">'+g+'</th>').join('');
  const body=rows.map(([k,label,b])=>'<tr><th scope="row">'+label+'</th>'+
    cells(b.map((_,i)=>interval(b,i)),index(k,f[k]))+'</tr>').join('');
  const agility=cells(['—','—','—','800 m','350 m','250 m'],grades.indexOf(f.agility));
  return '<table class="grade-table"><thead><tr><th>面板等级</th>'+head+'</tr></thead><tbody>'+body+
   '<tr class="design-grade"><th scope="row">敏捷 · 草案</th>'+agility+'</tr></tbody></table>'+
   '<p>高亮为当前单位基础档位。(40, 60] 表示大于 40 且不超过 60。侦察按强度分级，最大距离单独以米计。</p>'+
   '<dl class="grade-notes">'+
   '<dt>固定翼敏捷</dt><dd>草案列出生成器的设计半径，— 表示未设对应值。游戏转弯半径越小越灵活，面板色阶由弱到强为 ≥700、400 至不足 700、200 至不足 400、&lt;200 m。调整半径不会改写手填档位。</dd>'+
   '<dt>体型修正</dt><dd>Very small ≤ −0.10　·　Small (−0.10, −0.05]　·　Medium (−0.05, 0.05)　·　Big [0.05, 0.10)　·　Very big ≥ 0.10</dd>'+
   '<dt>训练类型</dt><dd>reserve 民兵　·　regular 正规　·　shock 突击　·　elite 精英</dd>'+
   '<dt>经验等级</dt><dd>0 新兵　·　1 受训　·　2 熟练　·　3 老练　·　4 精英</dd>'+
   '<dt>草案规则</dt><dd>⌖ 标记要求对地强度 ≥ 170。普通固定翼基础对空强度上限 450。两项均沿用草案约束。</dd></dl>';
 }
 return {table,grade,size};
})();
