'use strict';
const typeName={course:'课程设计',thesis:'毕业设计'};
const modes={custom:'自由课题 · 不预设机构',...kinds};
const outputs=['任务追踪','方案比选','接口与时序','风险与验证','创新对照'];
const defaults={rpm:1440,power:1.5,target:120,ratio:12,eff:.9,service:1.3,torque:70,rated:150,z1:20,z2:80,module:2,width:25,bore:16,stroke:80,stops:6};
const catalog={
  opening:['开题与计划','提炼课题背景、目标与研究边界，编制周计划。','每项研究问题对应成果和时间节点。'],
  literature:['文献调研','根据所给材料梳理已有方案、局限和待查问题。不得杜撰引用。','标出文献出处和待核实论点。'],
  design:['总体方案与三维','从任务书提取约束，确定执行动作、机构组成、设计参数和未决问题。','需求与功能一一对应，列明假设。'],
  compare:['方案比选','比较不同机构路线的性能、成本、难点与可实现性。','说明方案淘汰依据、评价权重与证据。'],
  route:['机构运动简图','分解输入到执行端的传动路线与运动时序。','核对运动关系、方向与干涉风险。'],
  analysis:['运动与受力分析','整理输入运动、工作循环和工况；先做运动学与名义受力初算，再规划运动/力学 CAE 任务。','给出速度、加速度、行程、载荷或反力、边界条件和验证清单；初算不代表真实 FEA。'],
  report:['选型与说明书','基于任务工况选型与校核，列出公式、代入过程和资料来源。','核对单位、载荷、效率与安全余量。'],
  cad:['参数化建模','拆解零件、基准、关键尺寸与装配顺序。','列出重建、干涉与运动复核项。'],
  drawing:['二维图纸','确定所需图纸和主要视图、基准与尺寸链。','建立图号、比例、材料与公差清单。'],
  film:['视频演示','制作三维机构视频演示：正面运转、问题与改进、环绕、停稳、爆炸及复原示例。','每项改进说明风险、措施和验证方式。'],
  slides:['答辩 PPT','提炼课题目标、设计依据、创新点与关键校核结果。','答辩结论可追溯到证据。'],
  control:['电控设计','梳理驱动器、传感器、PLC I/O、状态机、急停、复位与互锁。','异常状态与复位条件逐项核对。'],
  reliability:['可靠性与维护','分析失效模式、工艺、装配和可维护性。','列出失效后果、预防措施、验证条件。'],
  innovation:['创新点对照','区分现有技术、差异特征和预期技术效果。','列出待检索内容，不宣称专利授权。'],
  validation:['试验与验证','制定仿真或试验计划，列出变量、边界条件和判定指标。','明确区分计算值、试验数据与待验证项。'],
  thesis:['毕业论文','按研究问题、方法、设计、验证与讨论组织章节。','图表、引用、结论和局限均有来源。']
};
function preset(type='course',level=3){
  const grad=type==='thesis';
  return [...(grad?['opening','literature']:[]),'design',...(level>=2?['compare']:[]),'route','analysis','report','control','cad',...(level>=4?['reliability']:[]),'drawing',...(grad?['validation']:[]),...(level>=5?['innovation']:[]),'film',...(grad?['thesis']:[]),'slides'].map(id=>{
    const [name,prompt,criteria]=catalog[id];
    const bindings={design:['machine','machine-skill'],analysis:['adams-evidence-mbd','abaqus','calculix-fem'],film:['machine-skill'],cad:['solidworks-automation','solidworks-vibecad'],drawing:['autocad-automation','solidworks-engineering-drawing'],slides:['pptx'],opening:['docx'],report:['docx'],thesis:['docx']};
    return {id,name,prompt,criteria,enabled:id!=='control',format:['opening','report','thesis'].includes(id)?'docx':'md',skills:meta.skills.filter(k=>(bindings[id]||[]).includes(k))};
  });
}
function levelsUI(selected){return `<div class="tiers">${meta.levels.map((l,j)=>`<button type="button" data-tier="${j+1}" aria-pressed="${selected===j+1}"><span>0${j+1} <i>${l.plans} 案</i></span><b>${esc(l.name)}</b><small>${esc(l.desc)}</small></button>`).join('')}</div>`}
function levelSummary(n){return `<strong>${meta.levels[n-1].plans} 套候选方案</strong>　首步配套表：${outputs.slice(0,n).join('、')}`}
function workspace(){ $('#landing').hidden=true;$('main').hidden=false;$('#landing').replaceChildren();$('#saved').textContent='已存本机';window.scrollTo(0,0) }
function cleanSteps(steps){return structuredClone(steps).map(t=>({...t,skills:t.skills.filter(x=>meta.skills.includes(x))}))}
async function landing(){
  resetLive();
  await save();$('#dialog').close();meta=await api('list');++rev;
  id=uid();s={p:{projectType:'course',level:2,kind:'custom',title:'',idea:'',requirements:'',improvements:[],drawings:[]},files:[],history:[],steps:preset('course',2),current:'design'};
  $('main').hidden=true;$('#stage').replaceChildren();$('#landing').hidden=false;$('#saved').textContent='';$('#msg').value='';window.scrollTo(0,0);
  const p=s.p;
  $('#landing').innerHTML=`<div class="intro"><div><small>MECH STUDIO　/　02</small><h1>机械设计工作台</h1></div><div class="typeTabs"><button data-type="course" aria-pressed="true">课程设计</button><button data-type="thesis" aria-pressed="false">毕业设计</button></div></div>
  <div class="desk"><section class="sheet"><div class="sect"><h3>01　定义课题</h3><small>PROJECT BRIEF</small></div>
  <div class="row"><label>课题名称<input id="subject" maxlength="80" placeholder="填写自己的课设或毕设题目"></label><label>建模方式<select id="mode">${option(modes,'custom')}</select></label></div>
  <label>设计思路<textarea rows="2" id="intent" placeholder="想实现什么动作？有哪些已有方案或限制？"></textarea></label>
  <div class="row"><button class="dropzone" id="briefUpload">＋ 任务书<small>拖入文件或点击多选</small></button><button class="dropzone" id="resources">＋ 教材与参考资料<small>拖入文件或点击多选</small></button><div id="startTemplate"></div></div><div id="startBatch" role="status" class="batch"></div><div id="initialFiles"></div>
  <div class="sect"><h3>02　选择机构复杂度</h3><small>DESIGN DEPTH</small></div><div id="choice"></div><div id="effect"></div>
  <div class="row"><label>额外要求（选填）<input id="constraints" placeholder="例如：总预算 2000 元，必须配电控"></label><label>制作总预算（元，选填）<input id="totalCost" inputmode="decimal" placeholder="自动识别或手动填写"></label></div><div id="budgetStart"></div>
  <small id="modeHint"></small></section>
  <section class="plan"><div class="sect"><h3>03　设计流程</h3><button id="editPlan">自定义流程</button></div>
  <select id="pickPlan" aria-label="流程模板"></select><div id="overview"></div><label><input type="checkbox" id="electric"> 加入电控设计</label><div id="startOutput" class="outbox"></div><button id="begin" class="primary">创建项目并进入工作台 →</button><small id="stepCount"></small></section></div>`;
  function plan(){
    $('#pickPlan').innerHTML='<option value="auto">按课题类型与复杂度推荐</option>'+Object.keys(meta.templates).map(n=>`<option value="t:${esc(n)}">${esc(n)}</option>`).join('')+(p.manualFlow?'<option value="mine" selected>已自定义的流程</option>':'');
    $('#overview').innerHTML=enabled().map((x,i)=>`<div><small>${String(i+1).padStart(2,'0')}</small>${esc(x.name)}</div>`).join('');
    $('#electric').checked=!!s.steps.find(t=>t.id==='control')?.enabled;
    $('#stepCount').textContent=`${enabled().length} 个启用步骤 · 可随时调整`;s.current=enabled()[0]?.id;
  }
  function update(){
    if(!p.manualFlow){const el=$('#electric').checked;s.steps=preset(p.projectType,p.level);s.steps.find(x=>x.id==='control').enabled=el}
    $('#choice').innerHTML=levelsUI(p.level);$('#effect').innerHTML=levelSummary(p.level);
    $$('#choice [data-tier]').forEach(b=>b.onclick=()=>{p.level=+b.dataset.tier;update()});
    $$('[data-type]').forEach(b=>b.setAttribute('aria-pressed',p.projectType===b.dataset.type));plan();
  }
  $$('[data-type]').forEach(b=>b.onclick=()=>{p.projectType=b.dataset.type;update()});
  $('#electric').onchange=e=>{let el=s.steps.find(x=>x.id==='control');if(!el){el=preset().find(x=>x.id==='control');s.steps.push(el)}el.enabled=e.target.checked;if(!enabled().length){el.enabled=true;toast('至少保留一个步骤')}plan()};
  $('#pickPlan').onchange=e=>{if(e.target.value==='mine')return;p.manualFlow=e.target.value!=='auto';if(p.manualFlow)s.steps=cleanSteps(meta.templates[e.target.value.slice(2)]);update()};
  $('#editPlan').onclick=()=>editFlow(s.steps,steps=>{p.manualFlow=true;s.steps=steps;$('#dialog').close();plan()},{level:p.level,current:s.current});
  $('#briefUpload').onclick=()=>$('#task').click();$('#resources').onclick=()=>$('#refs').click();
  dropOn($('#briefUpload'),files=>addFiles(files,true));dropOn($('#resources'),files=>addFiles(files,false));outputControl();
  setupBudget();
  templateControl();
  $('#mode').onchange=()=>{$('#modeHint').textContent=$('#mode').value==='custom'?'自由课题不套用任何机械模型。离线生成设计任务与核对表，接入模型后生成文稿；需要三维预览时可另选支持的机构。':'此模式提供参数化三维示意与工程输出。预置参数是试算值，需按任务书修改。'};$('#mode').onchange();
  $('#begin').onclick=async()=>{
    if(!$('#totalCost').reportValidity())return;
    p.title=$('#subject').value.trim();if(!p.title){$('#subject').focus();return toast('先填写课题名称')}
    p.idea=$('#intent').value.trim();p.requirements=$('#constraints').value.trim();p.kind=$('#mode').value;
    if(p.kind!=='custom')Object.assign(p,defaults);
    workspace();render();await save();
  };update();
}
function projectFields(p){
  outputControl();$('#workBatch').textContent=s.batchStatus||'';
  templateControl();
  paintBudget();
  $('#fields').innerHTML=`<label>${typeName[p.projectType]} · 课题名称<input id="title" maxlength="80" value="${esc(p.title)}"></label><button id="depth">L${p.level}　${esc(meta.levels[p.level-1].name)}　 ·　调整复杂度 ↗</button><label>建模方式<select id="kind">${option(modes,p.kind)}</select></label><label>设计思路<textarea id="idea" rows="2">${esc(p.idea)}</textarea></label><label>额外要求<input id="req" value="${esc(p.requirements)}"></label>`;
  $('#params').hidden=p.kind==='custom';
  for(const [field,key] of [['title','title'],['idea','idea'],['req','requirements']])$('#'+field).oninput=e=>{p[key]=e.target.value;$('#heading').textContent=p.title;dirty();if(p.kind==='custom'||field==='title')preview()};
  $('#req').onchange=()=>{let n=readBudget($('#req').value);if(n!==null&&n!==s.budget?.total&&confirm(`将项目制作总预算更新为 ${yuan(n)}？已有明细不变。`)){s.budget={total:n,rows:s.budget?.rows||[]};paintBudget();save()}};
  $('#kind').onchange=async e=>{const after={...p,kind:e.target.value,improvements:[]};if(p.kind==='custom')Object.assign(after,defaults);if(after.kind==='custom')for(const k in defaults)delete after[k];try{await markChanges(p,after);s.p=after;await save()}finally{render()}};
  $('#depth').onclick=()=>{
    let n=p.level;let c=dialog('调整机构复杂度',`<div id="changeLevel"></div><div id="effect"></div><label><input id="resetPlan" type="checkbox" ${p.manualFlow?'':'checked'}> 重新推荐流程（替换已编辑的步骤；取消勾选则保留现有流程）</label><p>只影响接下来生成的内容，历史版本不会被修改。</p>`);
    function pick(){ $('#changeLevel').innerHTML=levelsUI(n);$('#effect').innerHTML=levelSummary(n);$$('#changeLevel button').forEach(b=>b.onclick=()=>{n=+b.dataset.tier;pick()}) }pick();
    c.append(button('应用复杂度',async()=>{await markChanges(p,{...p,level:n});p.level=n;if($('#resetPlan').checked){let el=s.steps.find(t=>t.id==='control')?.enabled;s.steps=preset(p.projectType,n);s.steps.find(t=>t.id==='control').enabled=!!el;p.manualFlow=false;if(!current()?.enabled)s.current=enabled()[0].id}else p.manualFlow=true;return done()}));
  };
}
function briefView(){
  let {p}=s,t=current(),l=meta.levels[p.level-1];
  $('#stage').innerHTML=`<div class="brief"><small>${typeName[p.projectType]}　/　L${p.level}　${esc(l.name)}</small><h2>${esc(t.name)}</h2><p>${esc(t.prompt||'点击右侧「提示词 / Skill」设置本步要求。')}</p><h4>交付与验收</h4><p>${esc(t.criteria||'请在自定义流程内补充验收标准。')}</p><h4>本档设计检查项</h4>${l.checks.map(x=>`<div>◇　${esc(x)}</div>`).join('')}<h4>项目约束</h4><p>${esc([p.idea,p.requirements].filter(Boolean).join(' · ')||'尚未填写，按任务书补充。')}</p></div>`;
  $('#metrics').innerHTML=[['设计范围',typeName[p.projectType]],['目标方案',l.plans+' 套'],['交付格式',(t.format||'md').toUpperCase()],['已附资料',s.files.length+' 份']].map(([a,b])=>`<div><small>${a}</small><b>${esc(b)}</b></div>`).join('');
}
function templateControl(){
  const host=$('#startTemplate')||$('#projectTemplate'),info=s.reportTemplate;
  host.innerHTML=`<button class="chooseWord dropzone">${info?'替换':'＋'} 说明书模板<small>拖入或选择 1 份 DOC / DOCX</small></button><input hidden type="file" accept=".doc,.docx" class="wordInput"><div style="overflow-wrap:anywhere"></div>`;
  const input=host.querySelector('input');host.querySelector('button').onclick=()=>input.click();
  if(info){let line=host.querySelector('div');line.className='file';line.append(button('移除',()=>{delete s.reportTemplate;templateControl();save()}),info.name);line.append(document.createElement('br'),Object.assign(document.createElement('small'),{textContent:info.legacy?'旧版 DOC · 生成说明书时用本机 Word 或 LibreOffice 转换':info.marker?'正文将插入 {{正文}} 位置':'正文将在模板末尾另起一页'}))}
  input.onchange=()=>{const files=[...input.files];input.value='';uploadWord(files)};
  dropOn(host.querySelector('button'),uploadWord);
  async function uploadWord(files){
    if(files.length!==1)return toast('说明书模板只接收一份 DOC 或 DOCX 文件');
    const file=files[0],pid=id;
    if(file.size>64*1024**2)return toast('模板上限 64 MB');
    if(/\.doc$/i.test(file.name)&&!confirm('旧版 DOC 将在生成说明书时通过本机 Word 或 LibreOffice 转换。请只选择可信的学校模板。是否继续？'))return;
    if(!startImport())return;
    try{const item=await api('reportTemplate',{},file);if(pid!==id)return;s.reportTemplate=item;templateControl();await save();toast('模板已关联，仅用于本项目的说明书，原件不修改')}
    finally{endImport()}
  };
}
const yuan=n=>'¥'+(n/100).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
function fen(text){
  const value=text.normalize('NFKC').trim().replace(/^[¥￥]\s*/,'').replace(/元$/,'').trim();
  if(!/^(?:\d{1,9}|\d{1,3}(?:,\d{3}){1,2})(?:\.\d{1,2})?$/.test(value))return null;
  const [whole,decimal='']=value.replaceAll(',','').split('.');return +whole*100+Number(decimal.padEnd(2,'0'));
}
function readBudget(text){
  const matched=text.normalize('NFKC').match(/(?:总预算|制作预算|制作总费用|总费用|总经费|总成本|经费上限|预算|总共|总价|总金额|总花费|一共|最多花|预算金额|预算上限|花费)\s*(?:控制在|不得超过|不超过|不能超过|上限为|为|是|约|[:=])?\s*(?:人民币)?\s*[¥￥]?\s*((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?)(?![\d.])\s*(万)?(?:元|块|人民币|以内|左右|[,;。\s]|$)/);
  if(!matched)return null;
  let n=fen(matched[1]);if(n===null)return null;if(matched[2])n*=10000;return n<=99999999999?n:null;
}
function amounts(book){
  const a={paid:0,held:0,mine:0};for(const row of book.rows){a[row.state]+=row.amount;if(row.state==='held'&&row.step===s.current)a.mine+=row.amount}
  a.free=book.total-a.paid-a.held;return a;
}
function budgetText(book){const a=amounts(book);return `总额 ${yuan(book.total)}，已付 ${yuan(a.paid)}，预留 ${yuan(a.held)}，其中本步 ${yuan(a.mine)}，剩余可用 ${yuan(a.free)}`}
function meter(book){
  const a=amounts(book),scale=Math.max(book.total,a.paid+a.held,1),low=a.free<0;
  return `<div class="money" role="group" aria-label="${budgetText(book)}"><div><b style="color:${low?'#ac3823':'#096a5d'}">${low?'超出预算':'剩余可用'}　${yuan(Math.abs(a.free))}</b><span>总额 ${yuan(book.total)}</span></div><div class="track"><i style="width:${100*a.paid/scale}%"></i><i style="width:${100*a.held/scale}%"></i></div><div class="legend"><span>● 已付 ${yuan(a.paid)}</span><span>● 预留 ${yuan(a.held)}</span><span>${low?'请调整支出计划':a.free===0?'无新增额度':`可用 ${(100*a.free/scale).toFixed(1)}%`}</span></div></div>`;
}
function setupBudget(){
  const input=$('#totalCost'),extra=$('#constraints');let manual=false;
  function refresh(){const n=fen(input.value);input.setCustomValidity(input.value.trim()&&n===null?'请输入非负金额，最多 9 位整数、2 位小数':'');
    s.budget=n===null?null:{total:n,rows:[]};$('#budgetStart').innerHTML=s.budget?meter(s.budget)+'<small>制作费用，不含 API 费。立项后可分步记账与预留。模型以金额栏为准。</small>':''}
  extra.oninput=()=>{if(!manual){const n=readBudget(extra.value);input.value=n===null?'':String(n/100);refresh()}};
  input.oninput=()=>{manual=!!input.value.trim();refresh()};
}
function paintBudget(){
  const host=$('#budgetBar');const b=s.budget;
  host.innerHTML=b?meter(b)+`<div class="moneyActions"><small>本步预留 ${yuan(amounts(b).mine)} · 余额同步给模型</small><button id="ledger">记账 / 调整预算</button></div>`:'<button id="ledger">＋ 设置制作预算</button>';
  $('#ledger').onclick=openBudget;
}
function openBudget(){
  const draft=structuredClone(s.budget||{total:0,rows:[]});
  const host=dialog('制作预算 · 人民币',`<label>总预算（元）<input id="limitMoney" inputmode="decimal" value="${s.budget?draft.total/100:''}" placeholder="例如 2000"></label><div id="draftMeter"></div><p>剩余可用 = 总额 − 已付 − 预留。采购后把原预留转为已付，不要重复新增。模型建议不会自动扣款，API 调用费不计入。</p><div id="costRows"></div>
  <div class="row"><label>所属步骤<select id="costStep">${option(Object.fromEntries(s.steps.map(t=>[t.id,t.name])),s.current)}</select></label><label>类别<select id="costKind">${['材料','标准件','电机与传动','电控','加工','打印与装订','试验','其他'].map(x=>`<option>${x}</option>`).join('')}</select></label></div>
  <div class="row"><label>金额（元）<input id="costAmount" inputmode="decimal" placeholder="0.00"></label><label>状态<select id="costState"><option value="held">预留</option><option value="paid">已付</option></select></label></div>
  <label>备注（仅本机）<input id="costNote" maxlength="80" placeholder="例如：两块铝板，含运费"></label>
  <div class="row"><button id="addCost">＋ 加入明细</button><button id="cancelCost" hidden>取消编辑</button></div><div class="moneyActions"><button id="dropBudget">取消预算</button><button id="saveMoney" class="primary">保存预算与明细</button></div>`);
  let editing=null;const limit=$('#limitMoney');
  const draw=()=>{
    const n=fen(limit.value);draft.total=n??0;$('#draftMeter').innerHTML=n===null?'请输入有效总预算，最多两位小数':meter(draft);
    const list=$('#costRows');list.replaceChildren();
    for(const row of draft.rows){let el=document.createElement('div');el.className='item row';
      const name=s.steps.find(t=>t.id===row.step)?.name||row.name;
      el.innerHTML=`<b>${esc(row.category)} · ${row.state==='paid'?'已付':'预留'} ${yuan(row.amount)}<br><small>${esc(name)}　${esc(row.note)}</small></b>`;
      if(row.state==='held')el.append(button('转已付',()=>{row.state='paid';if(editing===row)reset();draw()}));
      el.append(button('编辑',()=>{editing=row;$('#costAmount').value=row.amount/100;$('#costNote').value=row.note;$('#costState').value=row.state;$('#costKind').value=row.category;$('#costStep').value=row.step;$('#addCost').textContent='更新明细';$('#cancelCost').hidden=false}),button('删除',()=>{draft.rows.splice(draft.rows.indexOf(row),1);if(editing===row)reset();draw()}));list.append(el)
    }
  };
  function reset(){editing=null;$('#costAmount').value=$('#costNote').value='';$('#addCost').textContent='＋ 加入明细';$('#cancelCost').hidden=true;$('#costStep').value=s.current}
  function add(){const amount=fen($('#costAmount').value);if(!amount){toast('请输入大于 0 的金额，最多两位小数');return false}
    const step=$('#costStep').value;if(!step){toast('请重新选择所属步骤');return false}
    const row={step,name:s.steps.find(t=>t.id===step).name,amount,state:$('#costState').value,category:$('#costKind').value,note:$('#costNote').value.trim()};
    if(editing)Object.assign(editing,row);else if(draft.rows.length<1000)draft.rows.push(row);else{toast('已达到 1000 笔上限');return false}
    reset();draw();return true;
  }
  async function commit(book){const old=s.budget;s.budget=book;try{await save();$('#dialog').close();paintBudget()}catch(e){s.budget=old;toast(e.message)}}
  $('#cancelCost').onclick=reset;limit.oninput=draw;$('#addCost').onclick=add;
  $('#dropBudget').onclick=()=>{if(confirm('停止跟踪并清空当前账本？已生成的历史快照不受影响。'))commit(null)};
  $('#saveMoney').onclick=()=>{if(fen(limit.value)===null)return toast('请填写有效总额');if((editing||$('#costAmount').value.trim())&&!add())return;commit(draft)};draw();
}
async function boot(){await landing();setInterval(()=>api('ping').catch(()=>{}),30000)}
boot();
