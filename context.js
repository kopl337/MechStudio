'use strict';
const limitsDefault={window:32768,output:4096,threshold:75,auto:true,retrieve:true};
const countLabel=n=>n.toLocaleString('zh-CN');
let ctxSeq=0,ctxTimer;
function contextFields(opts={}){
  const o={...limitsDefault,...opts};
  return `<details class="ctxSetup"><summary>上下文 · ${countLabel(o.window)} tokens</summary><div class="row">${[['window','模型总窗口',1024,10000000],['output','预留最大输出',128,1000000],['threshold','压缩阈值 %',25,95]].map(([k,n,min,max])=>`<label>${n}<input type="number" min="${min}" max="${max}" data-limit="${k}" value="${+o[k]}"></label>`).join('')}</div><label><input type="checkbox" data-limit="auto" ${o.auto?'checked':''}> 超过阈值自动整理历史</label><label><input type="checkbox" data-limit="retrieve" ${o.retrieve?'checked':''}> 按本步主题检索较早记录</label><small>请按服务商说明填写。另留 8% 输入余量；使用 max_tokens 控制输出。未配置时按 32,768 / 4,096 试算。</small></details>`
}
function readSettings(el){const opts={};for(const f of el.querySelectorAll('[data-limit]')){if(f.type==='checkbox')opts[f.dataset.limit]=f.checked;else{if(!f.value||!f.checkValidity())throw Error('请检查上下文窗口、输出与阈值');opts[f.dataset.limit]=f.valueAsNumber}}
  if(opts.output>=opts.window*.9)throw Error('输出预留应小于总窗口的 90%');return opts;
}
function contextOptions(){return config[shared?'all':s.current]?.context||limitsDefault}
function percent(r){return Math.round(r.used*1000/r.cap)/10}
function meterContext(r){
  const pct=percent(r),badge=r.blocked?'超限 · 已拦截':r.compressed?'已整理':pct>=r.settings.threshold?'偏高':'可用';
  return `<div class="ctxInfo"><b>上下文估算</b> <span>${countLabel(r.used)} / ${countLabel(r.cap)} tokens</span><span class="push"></span><b>${pct}% · ${badge}</b></div><div class="ctxRail"><i style="width:${Math.min(pct,100)}%;background:${r.blocked?'#bf5039':pct>=r.settings.threshold?'#e49b29':'#168678'}"></i></div>`;
}
function scheduleContext(){
  clearTimeout(ctxTimer);const seq=++ctxSeq;
  if(!s||!$('#landing').hidden||running)return;
  ctxTimer=setTimeout(async()=>{try{await contextCheck(false,seq)}catch(e){if(seq===ctxSeq&&$('#ctxMeter'))$('#ctxMeter').textContent='预检提示：'+e.message}},380);
}
async function contextCheck(explicit,seq=++ctxSeq){
  const state=s;const sid=s.current;
  const data=await api('context',{state:s,cfg:{context:contextOptions()},message:$('#msg').value,passwords:explicit?keysForStep(false):{}});
  if(s===state&&sid===s.current&&seq===ctxSeq&&$('#ctxMeter'))$('#ctxMeter').innerHTML=meterContext(data);
  return data;
}
function contextDetails(r){
  const h=s.history.findLast(x=>x.step===s.current&&x.context?.settings),actual=h?.context.actual;
  const panel=dialog('上下文组成 · '+current().name,`<div class="contextDetail">${meterContext(r)}
    <p>窗口 ${countLabel(r.settings.window)} − 输出 ${countLabel(r.settings.output)}，再留 8% 安全余量。${r.blocked?'超限，尚未发送。缩减整份文件、选页或输入后再试。':'此处是估算，不是实际账单。'}</p>
    ${Object.entries(r.groups).map(([k,n])=>`<div class="ctxPart"><span>${esc(k)}</span><b>${countLabel(n)}</b></div>`).join('')}
    <p>候选输入 ${countLabel(r.original)} → 预计发送 ${countLabel(r.used)}，节省约 ${countLabel(Math.max(0,r.original-r.used))} tokens。保留 ${r.versions.length} 条历史，排除 ${r.omitted} 条无关、过期或重复记录。</p>
    ${r.truncated.length?`<p>本次已缩短：${esc(r.truncated.join('、'))}。锁定要求、当前参数、当前指令及所选图片不会被裁掉。</p>`:''}
    <small>当前步骤上一次服务商用量：${actual?esc(JSON.stringify(actual)):'未提供'}。图片和整份文件的计量因供应商而异；估算可能偏高或偏低。</small>
    <details><summary>本次引用的历史版本</summary>${r.versions.map(v=>`<p>${esc(v)} · ${esc(s.history.find(h=>h.version===v)?.summary||'旧记录')}</p>`).join('')||'无'}</details>
    <details><summary>各步骤最近摘要与 Token 快照</summary>${s.steps.map(t=>{const v=s.history.findLast(h=>h.step===t.id);return v?`<p><b>${esc(t.name)} · ${esc(v.version)}</b><br>${esc(v.summary||'旧版本未整理')}<br><small>${v.context?.settings?'估算 '+v.context.used+' / '+v.context.cap+' · '+(v.context.compressed?'已压缩':'未压缩'):'离线或旧版本'}</small></p>`:''}).join('')}</details></div>`);
  panel.append(button('模型容量设置',()=>{$('#dialog').close();setTimeout(()=>$('#models').click(),50)}));
}
function drawContext(){
  const el=$('#contextBar');el.innerHTML=`<div id="ctxMeter">正在估算上下文…</div><div class="ctxBtns"><small>${online?'当前模型':'离线试算'} · 预留 ${countLabel(contextOptions().output)} 输出</small><span class="push"></span><button id="ctxDetails">查看组成</button><button id="compact">${s.compact?'恢复自动策略':'立即压缩'}</button><button id="memOpen">工程记忆 ${s.memory?.items?.length||0}</button><button id="bookOpen">教材检索</button></div>`;
  $('#memOpen').onclick=()=>openMemory();$('#bookOpen').onclick=async()=>{await save();await openBooks()};
  $('#ctxDetails').onclick=async()=>contextDetails(await contextCheck(true));
  $('#compact').onclick=async()=>{s.compact=!s.compact;await save();drawContext();contextDetails(await contextCheck(true))};
  const stale=enabled().filter(t=>s.stale?.includes(t.id));const panel=$('#staleList');panel.hidden=!stale.length;panel.replaceChildren();
  if(stale.length){panel.append('参数已变，请逐步复核：');for(const t of stale)panel.append(button(t.name,()=>{go(t.id);$('#run').scrollIntoView({block:'nearest'})}))}
  scheduleContext();
}
$('#pinText').onmousedown=e=>e.preventDefault();
$('#pinText').onclick=()=>{const sel=getSelection();if(!reply.contains(sel.anchorNode)||!reply.contains(sel.focusNode)||!sel.toString().trim())return toast('请先在回复中选中要记住的内容');openMemory(sel.toString())};
document.addEventListener('input',e=>{if(e.target.closest('main'))scheduleContext()});
$('#dialog').addEventListener('close',()=>scheduleContext());
