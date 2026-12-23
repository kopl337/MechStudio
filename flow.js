'use strict';

// Keep edits isolated from the current project until the user applies the draft.
function editFlow(steps, onApply, options = {}) {
  const modal = $('#dialog');
  const maxSteps = 32;
  const formats = {md:'Markdown · .md', docx:'Word · .docx', txt:'纯文本 · .txt'};
  const core = new Set(['design','route','analysis','report','cad','drawing','film','slides']);
  const tips = {
    design:['分析任务书中明确的约束和待确认项，提出机构方案并解释关键参数。','方案草图、输入输出关系与参数表；区分已知值和试选值。'],
    route:['按动力流向梳理传动件、运动副、分支与动作时序。','标出动力输入、传动路线、输出和各执行件运动形式。'],
    analysis:['整理输入运动、工作循环和工况，先做解析运动学与名义受力初算，再规划 Adams 运动仿真与 Abaqus/CalculiX 力学仿真。','交付运动采样、受力初算、假设和 CAE 任务卡；不得把解析初算写成真实求解。'],
    report:['列出工况，逐项给出选型依据、公式、代入值和校核结论。','单位一致，引用可回查，未核定项列入复核清单。'],
    cad:['按基准、参数、特征、装配关系和重建检查规划建模。','零件清单、参数表与装配顺序；标明需人工验证的操作。'],
    drawing:['逐张规划图幅、视图、基准、尺寸链和配合公差。','图纸目录与校审表；未确认公差不得作为加工要求。'],
    film:['制作视频演示：按装配、传动、问题、改进、整机运行、爆炸与复原编写分镜。','逐镜说明时长、视角和动作；风险示意不得写成实测。'],
    slides:['围绕创新点、关键计算和验证结果规划答辩内容。','每页给出论点、证据和建议配图，另列可能的答辩问题。'],
    control:['梳理传感器、执行器与 I/O，给出启停、急停、互锁、异常恢复和手自动切换逻辑。','交付 I/O 表、状态转换表与故障测试清单；安全回路需专项复核。'],
    opening:['提炼研究背景、目标、技术路线、计划进度和可行性。','交付开题大纲和里程碑表，标出未落实的实验条件。'],
    literature:['归纳已有方案、优缺点、适用场景和研究空白。只引用可核实的资料。','交付文献对比表，作者、题名、年份及来源可追溯。'],
    compare:['围绕约束提出结构不同的备选方案，解释评价指标及取舍。','给出方案对照表、淘汰依据和推荐理由。'],
    validation:['列出待验证假设、边界、测量方法、误差来源及通过条件。','每个设计目标都有验证方法；预测与实测分开。'],
    reliability:['识别主要失效形式、危害和监测措施，分析寿命与维护要求。','关键件风险表和验证计划；未量化的风险注明原因。'],
    innovation:['比较基准方案和改进方案，说明结构差异及预期效果。','创新点、可验证指标和待检索项分列，不宣称已获专利。'],
    thesis:['按学校要求组织论文结构，串联方案选择、设计计算和验证结论。','提交目录、各章写作要点、图表计划与参考资料清单。'],
  };
  const available = [...new Set(meta.skills || [])];
  const stock = new Map();
  const makePreset = type => preset(type, options.level).map(x => structuredClone(x));
  for (const group of [makePreset('course'),makePreset('thesis'),preset('thesis',5)]) {
    for (const item of group) if (!stock.has(item.id)) stock.set(item.id,item);
  }
  function normal(raw, imported=false) {
    if (!Array.isArray(raw)) throw Error('模板需包含 steps 步骤数组');
    if (imported && raw.length>maxSteps) throw Error(`每个流程最多 ${maxSteps} 步`);
    const ids = new Set();
    return raw.map((x,i)=>{
      if (!x || typeof x.name!=='string' || (imported && !x.name.trim())) throw Error(`第 ${i+1} 步缺少名称`);
      let id = x.id;
      if (typeof id!=='string' || (imported && !stock.has(id)) || ids.has(id)) id=uid();
      ids.add(id);
      const skills=Array.isArray(x.skills)?[...new Set(x.skills.filter(y=>typeof y==='string' && y.length<260))]:[];
      const values={id,name:x.name,enabled:x.enabled!==false,prompt:String(x.prompt||''),criteria:String(x.criteria||''),skills,
        format:Object.hasOwn(formats,x.format)?x.format:'md'};
      if (imported && (values.name.length>40 || values.prompt.length>4000 || values.criteria.length>1600)) throw Error(`第 ${i+1} 步内容过长，请缩短后重试`);
      return values;
    });
  }
  let draft=normal(steps),selected=draft.find(x=>x.id===options.current)?.id||draft[0]?.id;
  const original=JSON.stringify(draft), active=()=>draft.find(x=>x.id===selected), index=()=>draft.indexOf(active());
  let busy=false, dragId=null, undo=[];
  const root=dialog('自定义设计流程',`
    <div class="fe-tools">
      <select id="fe-template" aria-label="选择流程模板"></select>
      <button id="fe-load">套用模板</button><button id="fe-delete-template" hidden>删除模板</button>
      <div class="fe-spacer"></div>
      <button id="fe-in">导入 JSON</button><input id="fe-file" type="file" accept=".json" hidden>
      <button id="fe-out">导出 JSON</button>
      <button id="fe-save-as">存为模板</button>
    </div>
    <div id="fe-naming" hidden><input id="fe-title" placeholder="模板名称，如：机械设计课程 A 组" aria-label="模板名称" maxlength="40"><button id="fe-save-template">保存模板</button><button id="fe-hide">取消</button></div>
    <div class="fe-grid">
      <div class="fe-left">
        <div class="fe-caption"><strong>步骤顺序</strong><span id="fe-count"></span></div>
        <div class="fe-rows" aria-label="流程步骤"></div>
        <div class="fe-add"><select id="fe-type" aria-label="要插入的步骤类型"></select><button id="fe-add">＋ 插入</button></div>
      </div>
      <div class="fe-right"></div>
    </div>
    <div class="fe-footer"><button id="fe-undo">撤销</button><button id="fe-reset">还原编辑前</button><span class="fe-hint">拖动步骤可排序，取消勾选即可跳过。</span><div class="fe-spacer"></div><button id="fe-apply" class="primary">应用流程</button></div>`);
  modal.classList.add('flowEditor');
  const q=sel=>root.querySelector(sel), rows=q('.fe-rows'), right=q('.fe-right');
  function cleanup(){
    modal.classList.remove('flowEditor');
    modal.removeEventListener('cancel',guard);
    $('#close').removeEventListener('click',guard,true);
    modal.removeEventListener('close',cleanup);
  }
  function guard(e){
    if(busy || (JSON.stringify(draft)!==original && !confirm('放弃这次流程修改？已另存的模板不受影响。'))){e.preventDefault();e.stopImmediatePropagation()}
  }
  modal.addEventListener('cancel',guard);modal.addEventListener('close',cleanup);
  $('#close').addEventListener('click',guard,true);
  function checkpoint(){
    if(undo.length===40)undo.shift();
    undo.push({draft:structuredClone(draft),selected});q('#fe-undo').disabled=false;
  }
  function transact(fn){checkpoint();fn();paint()}
  function paint(){
    const count=draft.filter(t=>t.enabled).length;
    q('#fe-count').textContent=`启用 ${count} / ${draft.length}`;
    q('#fe-undo').disabled=!undo.length;
    const after=active()?'在选中步骤后插入':'插入首个步骤';
    q('#fe-add').title=after;
    rows.innerHTML=draft.map((step,i)=>`<div class="fe-line${step.enabled?'':' fe-off'}${step.id===selected?' fe-selected':''}" data-i="${i}" draggable="true">
        <span title="拖动排序" aria-hidden="true">⠿</span><input type="checkbox" aria-label="启用 ${esc(step.name)}" ${step.enabled?'checked':''}>
        <button class="fe-pick" aria-pressed="${step.id===selected}"><small>${String(i+1).padStart(2,'0')}</small><span>${esc(step.name)||'未命名'}</span></button>
        <button class="fe-up" title="上移" aria-label="上移" ${i===0?'disabled':''}>↑</button><button class="fe-down" title="下移" aria-label="下移" ${i===draft.length-1?'disabled':''}>↓</button></div>`).join('');
    for(const line of rows.children){
      const i=+line.dataset.i,step=draft[i];
      line.querySelector('.fe-pick').onclick=()=>{selected=step.id;paint()};
      line.querySelector('input').onchange=e=>transact(()=>{step.enabled=e.target.checked;selected=step.id});
      line.querySelector('.fe-up').onclick=()=>move(i,i-1);
      line.querySelector('.fe-down').onclick=()=>move(i,i+1);
      line.ondragstart=e=>{dragId=step.id;e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',step.name)};
      line.ondragend=()=>{dragId=null;clearDrag()};
      line.ondragover=e=>{
        if(!dragId)return;e.preventDefault();clearDrag();
        line.classList.add(draft.findIndex(t=>t.id===dragId)<i?'fe-below':'fe-above');
      };
      line.ondragleave=e=>{if(!line.contains(e.relatedTarget))clearDrag()};
      line.ondrop=e=>{e.preventDefault();clearDrag();const from=draft.findIndex(t=>t.id===dragId);dragId=null;move(from,i)};
    }
    if(!draft.length)rows.innerHTML='<p>从下方插入首个步骤，或套用上方模板。</p>';
    q('.fe-selected')?.scrollIntoView({block:'nearest'});
    editor();
  }
  function clearDrag(){for(const row of rows.children)row.classList.remove('fe-above','fe-below')}
  function move(from,to){
    if(from<0||to<0||to>=draft.length||from===to)return;
    transact(()=>{const [x]=draft.splice(from,1);draft.splice(to,0,x);selected=x.id});
  }
  function insert(raw){
    if(draft.length>=maxSteps)return toast(`最多添加 ${maxSteps} 步`);
    const [x]=normal([raw]);
    transact(()=>{draft.splice(index()+1,0,x);selected=x.id});
    q('#fe-name').focus();q('#fe-name').select();
  }
  function editor(){
    const step=active();right.scrollTop=0;
    if(!step){right.innerHTML='<p>选择左侧步骤，编辑指令、验收标准和技能。</p>';return}
    const source=stock.get(step.id), examples=tips[step.id];
    const possible=[...new Set([...available,...step.skills])];
    right.innerHTML=`<div class="fe-caption"><span class="fe-kind">${core.has(step.id)?'内置 · '+esc(source?.name||step.name):'文本任务'}${step.enabled?'':' · 已跳过'}</span>
        <button id="fe-copy" title="复制设置为独立文本任务，不重复绑定原生功能">复制为文本步骤</button><button id="fe-del">移除</button></div>
      <div class="fe-basics"><label>步骤名称<input id="fe-name" maxlength="40" value="${esc(step.name)}"></label><label>文本格式<select id="fe-format">${Object.entries(formats).map(([k,v])=>`<option value="${k}" ${step.format===k?'selected':''}>${v}</option>`).join('')}</select></label></div>
      ${core.has(step.id)?'<small class="fe-note">格式用于通用文本交付，不改变 CAD、图纸或视频等专用输出。</small>':''}
      <label>步骤提示词<textarea id="fe-prompt" maxlength="4000" rows="4" placeholder="${esc(examples?.[0]||'例如：从任务书提取约束，比较备选方案，列出取舍依据。')}">${esc(step.prompt)}</textarea></label>
      <label>交付物与验收标准<textarea id="fe-criteria" maxlength="1600" rows="3" placeholder="${esc(examples?.[1]||'写明需要的表格、计算过程、图纸范围和验收条件。')}">${esc(step.criteria)}</textarea></label>
      ${examples?'<button id="fe-suggest">填入建议指令与标准</button>':''}
      <div class="fe-skills"><strong>使用技能</strong><small>仅勾选本步骤需要的 Skill</small></div>
      <div class="fe-tags">${possible.map((k,i)=>`<label class="${available.includes(k)?'':'fe-missing'}"><input type="checkbox" data-skill="${i}" ${step.skills.includes(k)?'checked':''}>${esc(k)}${available.includes(k)?'':' · 未安装'}</label>`).join('')||'<small>尚无可用技能，可先在工作台的「技能库」中添加。</small>'}</div>`;
    for(const key of ['name','prompt','criteria','format']){
      const el=q('#fe-'+key);let recording=false;
      el.onblur=()=>recording=false;
      el.oninput=()=>{
        if(!recording){checkpoint();recording=true}
        step[key]=el.value;
        if(key==='name')q('.fe-selected .fe-pick span').textContent=step.name||'未命名';
      };
    }
    for(const box of right.querySelectorAll('[data-skill]'))box.onchange=()=>{
      checkpoint();step.skills=[...right.querySelectorAll('[data-skill]:checked')].map(e=>possible[+e.dataset.skill]);
    };
    if(examples)q('#fe-suggest').onclick=()=>{
      if((step.prompt||step.criteria)&&!confirm('替换本步骤已有的提示词和验收标准？'))return;
      transact(()=>{[step.prompt,step.criteria]=examples});
    };
    q('#fe-copy').onclick=()=>insert({...step,id:uid(),name:step.name.slice(0,35)+' · 副本',enabled:true,prompt:step.prompt||examples?.[0]||'',criteria:step.criteria||examples?.[1]||''});
    q('#fe-del').onclick=()=>transact(()=>{const pos=index();draft.splice(pos,1);selected=(draft[pos]||draft[pos-1])?.id});
  }
  const type=q('#fe-type');type.innerHTML='<option value="">自定义文本步骤</option>'+[...stock].map(([id,v])=>`<option value="${esc(id)}">${esc(v.name)}</option>`).join('');
  q('#fe-add').onclick=()=>{
    const id=type.value,existing=draft.find(t=>t.id===id);
    if(existing){
      if(existing.enabled){selected=id;paint();toast('此步骤已存在，可在右侧复制为文本步骤。');return}
      transact(()=>{const anchor=active();existing.enabled=true;if(anchor!==existing){draft.splice(draft.indexOf(existing),1);draft.splice(draft.indexOf(anchor)+1,0,existing)}selected=id});
    }else insert(id?{...stock.get(id),enabled:true}:{id:uid(),name:'新步骤',enabled:true});
    type.value='';
  };
  q('#fe-undo').onclick=()=>{const state=undo.pop();if(state){({draft,selected}=state);paint()}};
  q('#fe-reset').onclick=()=>transact(()=>{draft=JSON.parse(original);selected=draft[0]?.id});
  function ready(){
    if(!draft.some(t=>t.enabled)){toast('至少启用一个步骤');return false}
    const empty=draft.find(x=>!x.name.trim());
    if(empty){selected=empty.id;paint();q('#fe-name').focus();toast('请填写步骤名称');return false}
    return true;
  }
  const picker=q('#fe-template');
  function templates(name){
    picker.innerHTML='<optgroup label="内置模板"><option value="course">课程设计</option><option value="thesis">毕业设计</option></optgroup>';
    const saved=document.createElement('optgroup');saved.label='我的模板';
    for(const key of Object.keys(meta.templates||{}))saved.append(new Option(key,'user:'+key));
    if(saved.children.length)picker.append(saved);
    if(name)picker.value='user:'+name;
    q('#fe-delete-template').hidden=!picker.value.startsWith('user:');
  }
  picker.onchange=()=>q('#fe-delete-template').hidden=!picker.value.startsWith('user:');
  function replace(raw,label,imported=false){
    const list=normal(raw,imported);
    if(!list.length)throw Error('模板中没有可用步骤');
    if(draft.length&&!confirm(`用「${label}」替换当前流程草稿？原项目资料和历史不会删除，可撤销。`))return;
    transact(()=>{draft=list;selected=draft[0].id});
  }
  q('#fe-load').onclick=()=>{
    try{
      const key=picker.value;
      replace(key.startsWith('user:')?meta.templates[key.slice(5)]:makePreset(key),picker.selectedOptions[0].textContent);
    }catch(e){toast(e.message)}
  };
  q('#fe-save-as').onclick=()=>{
    if(!ready())return;
    q('#fe-naming').hidden=false;q('#fe-title').value=picker.value.startsWith('user:')?picker.value.slice(5):'';q('#fe-title').focus();
  };
  q('#fe-hide').onclick=()=>q('#fe-naming').hidden=true;
  async function dispatch(fn){
    if(busy)return;busy=true;root.inert=true;
    try{await fn()}catch(e){toast(e.message)}finally{busy=false;root.inert=false}
  }
  q('#fe-save-template').onclick=async()=>{
    const name=q('#fe-title').value.trim();if(!name)return toast('请填写模板名称');
    if(!ready())return;
    if(Object.hasOwn(meta.templates||{},name)&&!confirm('覆盖同名模板？'))return;
    await dispatch(async()=>{meta.templates=await api('templateSave',{name,steps:draft});templates(name);q('#fe-naming').hidden=true;toast('模板已存到本机。点击应用流程以更新当前项目。')});
  };
  q('#fe-delete-template').onclick=async()=>{
    const name=picker.value.slice(5);if(!name||!confirm(`删除本机模板「${name}」？不影响已有项目。`))return;
    await dispatch(async()=>{meta.templates=await api('templateDelete',{name});templates();toast('已删除模板')});
  };
  q('#fe-out').onclick=()=>{
    if(!ready())return;
    const a=document.createElement('a');a.download='MechStudio-流程模板.json';
    a.href=URL.createObjectURL(new Blob([JSON.stringify({version:1,steps:draft},null,2)],{type:'application/json'}));
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  };
  q('#fe-in').onclick=()=>q('#fe-file').click();
  q('#fe-file').onchange=async e=>{
    const file=e.target.files[0];e.target.value='';if(!file)return;
    if(file.size>1024*1024)return toast('流程模板文件需小于 1 MB');
    await dispatch(async()=>{
      try{
        const json=JSON.parse(await file.text());
        replace(Array.isArray(json)?json:json.steps,file.name,true);
      }catch(e){toast('无法导入：'+e.message)}
    });
  };
  q('#fe-apply').onclick=async()=>{
    if(!ready())return;
    const missing=draft.filter(t=>t.enabled).flatMap(t=>t.skills.filter(k=>!available.includes(k)));
    if(missing.length&&!confirm('部分技能未安装。移除缺失的勾选并应用流程？\n'+[...new Set(missing)].join('、')))return;
    const final=draft.map(x=>({...x,name:x.name.trim(),skills:x.skills.filter(k=>!x.enabled||available.includes(k))}));
    await dispatch(async()=>{await onApply(final);cleanup()});
  };
  templates();paint();
}
